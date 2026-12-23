"""NEXUS v0.9 — Mission queue, local Codex CLI runner, and 127.0.0.1 HTTP bridge."""
import base64
from collections import deque
import hashlib
import inspect
import json
import mimetypes
import os
import re
import shutil
import signal
import sqlite3
import subprocess
import tempfile
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit
from urllib.request import urlopen

import nexus_rotation
from aml.operational import normalize_screen_signals
from aml.operation_actions import coordinator_execution_paused, mission_retired, withdrawn_uncertain_authorized, visible_operational_issue, is_held, HOLD_PREFIX, REVIEW_PREFIX, review_requested, pending_review_notice, NOTICE_QUEUED_PREFIX, _version
from aml.stop_control import OperatorStop, stop_fenced, local_antigravity_stop_fenced

from nexus_governance import (
    ACTIVE_STATES,
    ArtifactStore,
    TERMINAL_OR_DONE_STATES,
    check_ollama_fallback_eligibility,
    detect_inter_agent_requests,
    is_coordinator_source,
    preflight_local_execution,
    sha256_text,
)
from nexus_redaction import redact_obj, redact_secrets
from nexus_local_agent import run_ollama_local_agent
from nexus_ollama import (
    COORDINATOR_PROTOCOL,
    DEFAULT_MODEL, ORCHESTRATOR_MODEL,
    SCOPES,
    WORKER_AGENTS,
    extract_missions,
    try_parse_json_missions,
)


def native_env():
    e = os.environ.copy()
    for key in list(e):
        if key.upper() in ('OPENAI_API_KEY', 'CODEX_API_KEY', 'OPENAI_BASE_URL', 'OPENAI_API_BASE', 'CODEX_BASE_URL'):
            e.pop(key)
    return e


def nemotron_child_env(workdir):
    """Optional, exact-repository Git trust for this CLI child only.

    The operator must set NEXUS_NEMOTRON_SAFE_GIT_DIR before starting NEXUS.
    No global Git config or wildcard safe.directory is written.
    """
    env = native_env()
    authorized = env.pop('NEXUS_NEMOTRON_SAFE_GIT_DIR', '').strip()
    if not authorized:
        return env
    target = Path(authorized).expanduser().resolve()
    workdir = Path(workdir).resolve()
    if target != workdir or not (target / '.git').is_dir():
        raise ValueError('Directorul Git autorizat pentru Nemotron trebuie să fie exact workspace-ul repository-ului.')
    try:
        count = int(env.get('GIT_CONFIG_COUNT', '0'))
    except ValueError as exc:
        raise ValueError('Configurația Git din mediu este invalidă.') from exc
    if count < 0 or count > 100 or any(
        env.get(f'GIT_CONFIG_KEY_{index}', '').lower() == 'safe.directory'
        for index in range(count)
    ):
        raise ValueError('Configurația Git din mediu este ambiguă; nu adaug o excepție safe.directory.')
    if f'GIT_CONFIG_KEY_{count}' in env or f'GIT_CONFIG_VALUE_{count}' in env:
        raise ValueError('Configurația Git din mediu este ambiguă; nu adaug o excepție safe.directory.')
    env.update({
        'GIT_CONFIG_COUNT': str(count + 1),
        f'GIT_CONFIG_KEY_{count}': 'safe.directory',
        f'GIT_CONFIG_VALUE_{count}': target.as_posix(),
    })
    return env


def find_codex(explicit=None, env=None, which=shutil.which, windows=None):
    env = os.environ if env is None else env
    windows = os.name == 'nt' if windows is None else windows

    def valid(p):
        p = Path(p).expanduser()
        return p.is_file() and (not windows or p.suffix.lower() == '.exe')

    if explicit:
        if not valid(explicit):
            raise ValueError('Calea Codex configurată nu este un executabil nativ existent.')
        return str(Path(explicit).expanduser().resolve())
    configured = env.get('CODEX_EXE')
    if configured:
        if not valid(configured):
            raise ValueError('CODEX_EXE este invalid.')
        return str(Path(configured).expanduser().resolve())
    candidate = which('codex.exe' if windows else 'codex')
    if candidate and valid(candidate):
        return str(Path(candidate).resolve())
    if windows and env.get('APPDATA'):
        base = Path(env['APPDATA']) / 'npm' / 'node_modules' / '@openai' / 'codex' / 'node_modules' / '@openai'
        candidates = [p for p in base.glob('codex-win32-*/vendor/*/bin/codex.exe') if valid(p)]
        if len(candidates) == 1:
            return str(candidates[0].resolve())
        if len(candidates) > 1:
            raise ValueError('Mai multe executabile Codex. Alege manual unul.')
    return None


def find_nemotron_launcher(config_dir=None):
    root = Path(config_dir or (Path.home() / '.config' / 'nvidia')).expanduser()
    python = root / 'gateway-venv' / 'Scripts' / 'python.exe'
    launcher = root / 'start_codex.py'
    if not python.is_file() or not launcher.is_file():
        raise RuntimeError('Launcherul Codex cu profil NVIDIA nu este configurat în .config/nvidia.')
    return str(python.resolve()), str(launcher.resolve())


def nemotron_gateway_ready(opener=None, timeout=1.0):
    open_url = opener or urlopen
    try:
        with open_url('http://127.0.0.1:4017/health/liveliness', timeout=timeout) as response:
            return response.status == 200
    except (OSError, TimeoutError):
        return False

VALID_AGENTS = (*WORKER_AGENTS, 'UNKNOWN', 'OPENCODE')
VALID_SANDBOXES = ('read-only', 'workspace-write', 'full-pc')
VALID_EFFORTS = ('low', 'medium', 'high', 'xhigh', 'minimal', 'none', 'max')
DEFAULT_NEMOTRON_MODEL = 'nvidia/nemotron-3.5-lightning-30b-a3b'


def nemotron_mission_sandbox(scope, configured):
    """Apply the narrower of mandate and operator policy to the actual CLI."""
    if scope != 'LOCAL_AND_GIT' or configured == 'read-only':
        return 'read-only'
    # Nemotron never inherits full-pc from the shared local executor setting.
    return 'workspace-write'


def nemotron_authorization_error(store):
    if store.get_setting('nemotron_data_transfer_approved', '0') != '1':
        return 'Transferul datelor către NVIDIA nu este autorizat în Setări → Nemotron.'
    if store.get_setting('nemotron_free_only_confirmed', '0') != '1':
        return 'Politica de cost FREE_ONLY nu este confirmată în Setări → Nemotron.'
    return ''


class OrchestratorStore:
    def __init__(self, root='orchestrator-data'):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._attempt_started: dict[str, tuple[str, float]] = {}
        self._browser_seen = {}  # attempt -> (last heartbeat, stage), never a result receipt
        self.db = sqlite3.connect(self.root / 'nexus_v09.sqlite3', timeout=10, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.executescript(
            '''
            CREATE TABLE IF NOT EXISTS missions (
                id TEXT PRIMARY KEY,
                agent TEXT NOT NULL,
                scope TEXT NOT NULL,
                model TEXT DEFAULT 'default',
                reasoning TEXT DEFAULT 'default',
                prompt TEXT NOT NULL,
                reason TEXT,
                state TEXT NOT NULL,
                source TEXT NOT NULL,
                response TEXT,
                session_id TEXT,
                error TEXT,
                created REAL NOT NULL,
                updated REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS events (
                seq INTEGER PRIMARY KEY,
                at REAL NOT NULL,
                mission TEXT,
                event TEXT NOT NULL,
                detail TEXT
            );
            CREATE TABLE IF NOT EXISTS local_chat_memory (
                mission_id TEXT NOT NULL,
                key TEXT NOT NULL,
                value TEXT NOT NULL,
                updated REAL NOT NULL,
                PRIMARY KEY(mission_id, key)
            );
            CREATE TABLE IF NOT EXISTS local_chat_feedback (
                mission_id TEXT NOT NULL,
                message_seq INTEGER NOT NULL,
                answer_sha256 TEXT NOT NULL,
                rating TEXT NOT NULL CHECK(rating IN ('positive','negative')),
                note TEXT NOT NULL,
                updated REAL NOT NULL,
                PRIMARY KEY(mission_id, message_seq)
            );
            CREATE TABLE IF NOT EXISTS mission_messages (
                seq INTEGER PRIMARY KEY,
                mission_id TEXT NOT NULL,
                at REAL NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL
            );
            '''
        )
        cols = {r['name'] for r in self.db.execute('PRAGMA table_info(missions)').fetchall()}
        migrations = {
            'model': "TEXT DEFAULT 'default'",
            'reasoning': "TEXT DEFAULT 'default'",
            'attempt_id': 'TEXT',
            'attempts': 'INTEGER DEFAULT 0',
            'requested_agent': 'TEXT',
            'actual_executor': 'TEXT',
            'prompt_hash': 'TEXT',
            'depends_on': 'TEXT',
            'dispatched_at': 'REAL',
            'completed_at': 'REAL',
            'elapsed_s': 'REAL',
            'result_msg_id': 'TEXT',
            'result_hash': 'TEXT',
            'result_attempt_id': 'TEXT',
            'summary': 'TEXT',
            'artifacts_json': 'TEXT',
            'reallocation_reason': 'TEXT',
            'coordinator_decision': 'TEXT',
            'pinned': 'INTEGER DEFAULT 0',
            'archived': 'INTEGER DEFAULT 0',
            'chat_mode': "TEXT DEFAULT 'agent'",
            'title': 'TEXT',
            'chat_draft': 'TEXT',
            'chat_workspace': 'TEXT',
            'chat_pc_root': 'TEXT',
            'chat_sandbox': 'TEXT',
        }
        for col, col_def in migrations.items():
            if col not in cols:
                self.db.execute(f'ALTER TABLE missions ADD COLUMN {col} {col_def}')
        self.artifacts = ArtifactStore(self.db, self.root)
        if os.environ.get('NEXUS_PRIMARY_CODEX_MANUAL', 'ALLOW').strip().upper() != 'ALLOW':
            self.set_setting('manual_codex_policy', 'DENY')

    def recover_after_restart(self):
        """NX-09: Mark any in-flight missions from a crashed run as BLOCKED/UNCERTAIN (never auto-redispatch)."""
        uncertain = []
        recovered = []
        now = time.time()
        with self._lock:
            with self.db:
                rows = self.db.execute(
                    "SELECT * FROM missions WHERE state IN ('DISPATCHED', 'RUNNING', 'VALIDATING')"
                ).fetchall()
                for r in rows:
                    mid = r['id']
                    exec_agent = r['actual_executor'] or r['agent']
                    resp_txt = str(r['response'] or '').strip()
                    if (
                        resp_txt and r['attempt_id'] and r['attempt_id'] == r['result_attempt_id']
                        and sha256_text(str(r['response'])) == r['result_hash']
                        and not local_antigravity_stop_fenced(self,dict(r))
                    ):
                        msg = f'Rezultat existent reconciliat ({exec_agent}) după repornire.'
                        self.db.execute(
                            "UPDATE missions SET state='RESULT_READY', error=NULL, updated=? WHERE id=?",
                            (now, mid),
                        )
                        self.db.execute(
                            'INSERT INTO events(at, mission, event, detail) VALUES(?,?,?,?)',
                            (now, mid, 'RECOVERED_RESULT_READY', msg),
                        )
                        recovered.append(mid)
                    else:
                        msg = f'Stare incertă ({exec_agent}) după întreruperea aplicației; necesită verificare înainte de reluare.'
                        self.db.execute(
                            "UPDATE missions SET state=?, error=?, updated=? WHERE id=?",
                            ('UNCERTAIN', msg, now, mid),
                        )
                        self.db.execute(
                            'INSERT INTO events(at, mission, event, detail) VALUES(?,?,?,?)',
                            (now, mid, 'RECOVERED_UNCERTAIN', msg),
                        )
                        uncertain.append(mid)
        return {'recovered': recovered, 'uncertain': uncertain}

    def close(self):
        with self._lock:
            self.db.close()

    def log(self, mission_id, event, detail=''):
        with self._lock:
            with self.db:
                self.db.execute(
                    'INSERT INTO events(at, mission, event, detail) VALUES(?,?,?,?)',
                    (time.time(), mission_id, event, (detail or '')[:1000]),
                )

    def get_setting(self, key, default=None):
        with self._lock:
            row = self.db.execute('SELECT value FROM settings WHERE key=?', (key,)).fetchone()
            return row['value'] if row else default

    def set_setting(self, key, value):
        with self._lock:
            with self.db:
                self.db.execute(
                    'INSERT INTO settings(key, value) VALUES(?, ?) '
                    'ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                    (key, str(value)),
                )

    def dynamic_agents(self):
        try:
            registry = json.loads(self.get_setting('dynamic_agent_registry', '{}'))
        except (ValueError, TypeError):
            registry = {}
        return registry if isinstance(registry, dict) else {}

    def save_dynamic_agents(self, registry):
        if not isinstance(registry, dict):
            raise ValueError('Registru agent invalid.')
        self.set_setting('dynamic_agent_registry', json.dumps(registry, ensure_ascii=False))

    def is_dynamic_agent_available(self, role):
        agent = self.dynamic_agents().get(role)
        return bool(isinstance(agent, dict) and agent.get('enabled') and agent.get('available')
                    and not agent.get('archived'))

    def is_dynamic_browser_agent(self, role):
        agent = self.dynamic_agents().get(role)
        return bool(isinstance(agent, dict) and agent.get('type') == 'ChatGPT Browser'
                    and self.is_dynamic_agent_available(role))

    def claim_send_intent(self, delivery_id, origin=None, *, report=None):
        """One persistent click permit per delivery, even across browser reloads."""
        with self._lock, self.db:
            changed = self.db.execute('INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)',
                                      ('delivery_intent:' + delivery_id, str(time.time())))
            granted = bool(changed.rowcount)
            if granted and origin:
                self.db.execute('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)', ('delivery_origin:' + delivery_id, origin))
            if granted and report is not None:
                if report.get('dialog_kind') == 'executor_status':
                    self.db.execute('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)',
                                    ('dialogue_quota_only_last', json.dumps(dict(id=delivery_id, at=time.time()))))
                if report.get('id')!=delivery_id:
                    raise ValueError('Identitate raport diferită.')
                from nexus_operational_directives import bind, read, write
                bind(self,report,origin)
                write(self,'delivery_authority:'+delivery_id,dict(origin=origin,
                    hash=self.get_setting('coordinator_last_hash',''),
                    seq=read(self,'coordinator_last_receipt').get('authority_seq',0)))
            return granted

    def get(self, mission_id):
        with self._lock:
            row = self.db.execute('SELECT * FROM missions WHERE id=?', (mission_id,)).fetchone()
            return dict(row) if row else None

    def list_missions(self, state=None, *, include_local_chat=True, include_archived=False):
        """Active/default inventory excludes archives; explicit history includes them."""
        with self._lock:
            conditions = []
            args = []
            if state:
                conditions.append('state=?')
                args.append(state)
            if not include_archived:
                conditions.append('COALESCE(archived,0)=0')
            where = (' WHERE ' + ' AND '.join(conditions)) if conditions else ''
            rows = self.db.execute(
                'SELECT * FROM missions' + where + ' ORDER BY created DESC, id', args
            ).fetchall()
            return [dict(r) for r in rows
                    if include_local_chat or r['source'] not in ('ui:local_chat', 'chat_ui')]

    def list_events(self, limit=100):
        with self._lock:
            rows = self.db.execute(
                'SELECT * FROM events ORDER BY seq DESC LIMIT ?',
                (int(limit),),
            ).fetchall()
            return [dict(r) for r in rows]

    def add_chat_msg(self, mission_id, role, content):
        with self._lock:
            with self.db:
                self.db.execute(
                    'INSERT INTO mission_messages(mission_id, at, role, content) VALUES(?,?,?,?)',
                    (mission_id, time.time(), role, str(content or '')),
                )

    def get_chat(self, mission_id, limit=200):
        with self._lock:
            rows = self.db.execute(
                'SELECT * FROM (SELECT * FROM mission_messages WHERE mission_id=? ORDER BY seq DESC LIMIT ?) ORDER BY seq ASC',
                (mission_id, int(limit)),
            ).fetchall()
            return [dict(r) for r in rows]

    def _require_local_memory_scope(self, mid):
        row = self.db.execute("SELECT source FROM missions WHERE id=?", (mid,)).fetchone()
        if not row or row["source"] != "ui:local_chat":
            raise ValueError("Memoria este disponibilă doar în conversațiile locale ale utilizatorului.")

    def bind_protected_workspace(self, mid, workspace):
        """Pin a local conversation to its first selected, validated workspace."""
        import os
        from nexus_protected_workspace import checked_root
        if not workspace:
            raise ValueError("Selectează explicit un director de proiect.")
        root = str(checked_root(workspace))
        with self._lock, self.db:
            self._require_local_memory_scope(mid)
            row = self.db.execute("SELECT chat_workspace FROM missions WHERE id=?", (mid,)).fetchone()
            old = row["chat_workspace"]
            if old:
                saved = str(checked_root(old))
                if os.path.normcase(saved) != os.path.normcase(root):
                    raise ValueError("Workspace-ul conversației este diferit de cel selectat. Creează o conversație nouă pentru alt director.")
            else:
                self.db.execute("UPDATE missions SET chat_workspace=? WHERE id=?", (root,mid))
        return root

    def select_chat_pc_root(self, mid, path):
        """Explicit desktop operator selection only; independent of the legacy workspace."""
        from nexus_protected_workspace import checked_root
        root = str(checked_root(path))
        with self._lock, self.db:
            self._require_local_memory_scope(mid)
            row = self.db.execute('SELECT archived FROM missions WHERE id=?', (mid,)).fetchone()
            if row['archived']:
                raise ValueError('Conversația este arhivată.')
            self.db.execute("UPDATE missions SET chat_pc_root=?, chat_mode='pc-files' WHERE id=?", (root, mid))
        return root

    def chat_file_scope(self, mid, mode, configured):
        if mode != 'pc-files':
            return self.bind_protected_workspace(mid, configured)
        from nexus_protected_workspace import checked_root
        with self._lock:
            self._require_local_memory_scope(mid)
            row = self.db.execute('SELECT chat_mode,chat_pc_root,archived FROM missions WHERE id=?', (mid,)).fetchone()
            if row['chat_mode'] != 'pc-files' or row['archived'] or not row['chat_pc_root']:
                raise ValueError('Selectează explicit un director pentru Acces PC.')
            return str(checked_root(row['chat_pc_root']))

    def list_local_memory(self, mid):
        with self._lock:
            self._require_local_memory_scope(mid)
            return [dict(r) for r in self.db.execute(
                "SELECT key,value,updated FROM local_chat_memory WHERE mission_id=? ORDER BY key", (mid,))]

    def set_local_memory(self, mid, key, value):
        from nexus_memory import memory_key, MAX_RECORDS, MAX_VALUE
        key = memory_key(key)
        if not isinstance(value, str) or not value.strip() or len(value) > MAX_VALUE:
            raise ValueError("Valoare de memorie invalidă.")
        with self._lock, self.db:
            self._require_local_memory_scope(mid)
            count = self.db.execute("SELECT COUNT(*) FROM local_chat_memory WHERE mission_id=? AND key<>?", (mid,key)).fetchone()[0]
            if count >= MAX_RECORDS:
                raise ValueError("Limita de intrări de memorie a fost atinsă; elimină o intrare.")
            self.db.execute("INSERT INTO local_chat_memory(mission_id,key,value,updated) VALUES(?,?,?,?) ON CONFLICT(mission_id,key) DO UPDATE SET value=excluded.value,updated=excluded.updated", (mid,key,value,time.time()))

    def delete_local_memory(self, mid, key):
        from nexus_memory import memory_key
        with self._lock, self.db:
            self._require_local_memory_scope(mid)
            return self.db.execute("DELETE FROM local_chat_memory WHERE mission_id=? AND key=?", (mid,memory_key(key))).rowcount > 0

    def set_chat_feedback(self, mid, seq, answer_sha256, rating, note=''):
        """Explicit UI feedback on an exact assistant message, not model training."""
        if type(seq) is not int or seq <= 0 or rating not in ('positive', 'negative'):
            raise ValueError('Evaluare invalidă.')
        if not isinstance(note, str) or len(note) > 1000:
            raise ValueError('Nota trebuie să aibă maximum 1000 de caractere.')
        with self._lock, self.db:
            self._require_local_memory_scope(mid)
            row = self.db.execute(
                'SELECT content FROM mission_messages WHERE mission_id=? AND seq=? AND role=?',
                (mid, seq, 'assistant')).fetchone()
            if not row or sha256_text(row['content']) != answer_sha256:
                raise ValueError('Răspunsul selectat nu mai corespunde evaluării.')
            count = self.db.execute('SELECT COUNT(*) FROM local_chat_feedback WHERE mission_id=? AND message_seq<>?', (mid, seq)).fetchone()[0]
            if count >= 200:
                raise ValueError('Limita de 200 evaluări per conversație a fost atinsă.')
            self.db.execute('INSERT INTO local_chat_feedback VALUES(?,?,?,?,?,?) '
                            'ON CONFLICT(mission_id,message_seq) DO UPDATE SET '
                            'answer_sha256=excluded.answer_sha256,rating=excluded.rating,note=excluded.note,updated=excluded.updated',
                            (mid, seq, answer_sha256, rating, note.strip(), time.time()))

    def list_chat_feedback(self, mid):
        with self._lock:
            self._require_local_memory_scope(mid)
            rows = self.db.execute(
                'SELECT f.message_seq,f.answer_sha256,f.rating,f.note,f.updated,m.content '
                'FROM local_chat_feedback f JOIN mission_messages m '
                'ON m.seq=f.message_seq AND m.mission_id=f.mission_id '
                'WHERE f.mission_id=? AND m.role=? ORDER BY f.message_seq DESC', (mid, 'assistant'))
            return [{k: row[k] for k in ('message_seq','answer_sha256','rating','note','updated')}
                    for row in rows if sha256_text(row['content']) == row['answer_sha256']]

    def delete_chat_feedback(self, mid, seq):
        with self._lock, self.db:
            self._require_local_memory_scope(mid)
            return self.db.execute('DELETE FROM local_chat_feedback WHERE mission_id=? AND message_seq=?', (mid,seq)).rowcount > 0

    def create_local_chat(self, mode, model, workspace=None, sandbox=None):
        """Explicit desktop operator action; not a Coordinator mission or auto-approved job."""
        if mode not in ('chat', 'agent'):
            raise ValueError('Mod chat invalid.')
        if mode == 'agent' and sandbox not in VALID_SANDBOXES:
            raise ValueError('Permisiuni invalide.')
        mid = ('CHAT-' if mode == 'chat' else 'TASK-') + uuid.uuid4().hex[:12]
        title = 'Conversație nouă' if mode == 'chat' else 'Task local nou'
        now = time.time()
        with self._lock, self.db:
            self.db.execute(
                'INSERT INTO missions(id,agent,scope,model,prompt,state,source,created,updated,chat_mode,title,chat_workspace,chat_sandbox,attempts) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (mid, 'OLLAMA_LOCAL', 'LOCAL_AND_GIT' if mode == 'agent' else 'CHAT_ONLY', model, title, 'CHAT_IDLE', 'ui:local_chat', now, now, mode, title, workspace if mode == 'agent' else None, sandbox if mode == 'agent' else None, 0),
            )
        return mid

    def set_chat_draft(self, mid, content):
        with self._lock, self.db:
            self.db.execute('UPDATE missions SET chat_draft=? WHERE id=?', (str(content), mid))

    def begin_local_chat_turn(self, mid, model, prompt):
        now = time.time()
        with self._lock, self.db:
            row = self.db.execute('SELECT * FROM missions WHERE id=?', (mid,)).fetchone()
            if not row or row['source'] != 'ui:local_chat' or row['state'] not in ('CHAT_IDLE', 'RESULT_READY', 'BLOCKED', 'FAILED'):
                raise ValueError('Conversație indisponibilă pentru execuție manuală.')
            if self.db.execute("SELECT 1 FROM missions WHERE state IN ('DISPATCHED','RUNNING','VALIDATING') AND (agent='OLLAMA_LOCAL' OR actual_executor='OLLAMA_LOCAL' OR source='ui:local_chat') LIMIT 1").fetchone():
                raise ValueError('Există deja o execuție locală activă.')
            attempt = int(row['attempts'] or 0) + 1
            self.db.execute("UPDATE missions SET state='DISPATCHED', attempts=?, attempt_id=?, model=?, actual_executor=?, dispatched_at=?, updated=?, error=NULL, response=NULL, result_hash=NULL, result_attempt_id=NULL, result_msg_id=NULL, completed_at=NULL WHERE id=?", (attempt, f'{mid}-ATT-{attempt}', model, 'OLLAMA_LOCAL', now, now, mid))
            self.db.execute('INSERT INTO mission_messages(mission_id,at,role,content) VALUES(?,?,?,?)', (mid, now, 'user', str(prompt)))
            self.db.execute('INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)', (now, mid, 'LOCAL_CHAT_STARTED', f'{model} / attempt {attempt}'))
        return attempt

    def finish_local_chat_turn(self, mid, response, error=None):
        now = time.time()
        with self._lock, self.db:
            row = self.db.execute('SELECT source,state FROM missions WHERE id=?', (mid,)).fetchone()
            if not row or row['source'] != 'ui:local_chat' or row['state'] != 'DISPATCHED':
                raise ValueError('Conversația nu are o execuție manuală activă.')
            state = 'BLOCKED' if error else 'RESULT_READY'
            self.db.execute('UPDATE missions SET state=?,response=?,error=?,completed_at=?,updated=? WHERE id=?', (state, str(response or ''), error, now, now, mid))
            self.db.execute('INSERT INTO mission_messages(mission_id,at,role,content) VALUES(?,?,?,?)', (mid, now, 'err' if error else 'assistant', str(error or response)))

    def set_mission_meta(self, mission_id, *, pinned=None, archived=None, chat_mode=None, title=None):
        with self._lock:
            row = self.get(mission_id)
            if archived is not None and row and row['source'] not in ('ui:local_chat','chat_ui'):
                if row['state'] == 'UNCERTAIN':
                    if archived:
                        self.archive_withdrawn_uncertain(mission_id)
                        archived = None
                    elif row.get('archived'):
                        raise ValueError('Misiunea UNCERTAIN retrasă nu poate fi reactivată prin metadate.')
                elif archived and row['state'] in ('DISPATCHED','RUNNING','VALIDATING'):
                    raise ValueError('Nu poți ascunde o execuție încă activă.')
            with self.db:
                if pinned is not None:
                    self.db.execute('UPDATE missions SET pinned=? WHERE id=?', (int(bool(pinned)), mission_id))
                if archived is not None:
                    self.db.execute('UPDATE missions SET archived=? WHERE id=?', (int(bool(archived)), mission_id))
                if chat_mode is not None:
                    self.db.execute('UPDATE missions SET chat_mode=? WHERE id=?', (chat_mode, mission_id))
                if title is not None:
                    self.db.execute('UPDATE missions SET title=? WHERE id=?', (str(title)[:120], mission_id))

    def add_missions(self, missions, source='coordinator', auto_approve=False, *, report_reply=None,
                     verified_deferred=False, reply_text=None, decision=None, decision_origin=None, decision_digest=None, live_directives=False, directive_turn=None, turn_check=None):
        if not is_coordinator_source(source):
            raise ValueError(
                f'NX-02: Sursa "{source}" nu este autorizată să emită misiuni. Doar Coordonatorul poate autoriza misiuni.'
            )
        added = []
        skipped = []
        now = time.time()
        with self._lock:
            with self.db:
                self.db.execute('BEGIN IMMEDIATE')
                if turn_check:
                    prior_result = turn_check(None)
                    if prior_result is not None:
                        return dict(prior_result, deduplicated=True)
                if report_reply:
                    receipt_key, response_hash = report_reply
                    receipt = self.get_setting(receipt_key)
                    if receipt:
                        if receipt != response_hash:
                            raise ValueError('Raportul are deja un alt răspuns înregistrat.')
                        return {'added': [], 'skipped': [], 'deduplicated': True}
                    rid = receipt_key.removeprefix('report_reply:')
                    if decision is not None and not verified_deferred:
                        from nexus_operational_directives import read
                        permit = read(self, 'delivery_authority:' + rid)
                        current = read(self, 'coordinator_last_receipt')
                        if permit:
                            if (permit.get('origin') != decision_origin
                                    or permit.get('seq') != current.get('authority_seq', 0)
                                    or permit.get('hash') != self.get_setting('coordinator_last_hash', '')):
                                raise ValueError('Stale report authority')
                        elif current.get('control_status') in ('STOP', 'PAUSE') and str(
                                decision.get('status', '')).upper() in ('CONTINUE', 'RESUME_EXISTING_WORK'):
                            raise ValueError('Missing resume authority')
                    if self.get_setting('deferred_report:' + rid) and not verified_deferred:
                        raise ValueError('Raport amânat: răspunsul tardiv necesită verificare, fără import automat.')
                    if verified_deferred:
                        # Under BEGIN IMMEDIATE, validate the original group BEFORE
                        # this very receipt can close/replace one of its members.
                        # Each final UPDATE still compares the original version.
                        if (not isinstance(verified_deferred, dict) or
                                json.loads(self.get_setting('deferred_report:' + rid, '{}')) != verified_deferred or
                                self.get_setting('deferred_reply:' + rid + ':' + response_hash) != reply_text or
                                not (self.held_report_current(verified_deferred,followup=True)
                                     or (rid.startswith('SYNC-') and verified_deferred.get('mission_ids')==[]))):
                            raise ValueError('Raportul sau dovezile s-au schimbat. Verifică din nou.')
                        if self.get_setting('coordinator_report_archive:' + rid):
                            raise ValueError('Raport arhivat înainte de reconciliere.')
                        if decision is not None:
                            from nexus_operational_directives import read
                            permit = read(self, 'delivery_authority:' + rid)
                            if (permit.get('origin') != decision_origin
                                    or permit.get('seq') != read(self, 'coordinator_last_receipt').get('authority_seq', 0)
                                    or permit.get('hash') != self.get_setting('coordinator_last_hash', '')):
                                raise ValueError('Autoritatea s-a schimbat înainte de reconciliere.')
                missions = list(missions)
                # One transaction for live dispositions, new mandates and receipt.
                if decision is not None:
                    if decision.get('outcome') == 'UNCERTAIN' and missions:
                        raise ValueError('Decizie contradictorie; grup respins.')
                    if not decision_origin or not decision_digest or not reply_text or sha256_text(reply_text) != decision_digest:
                        raise ValueError('Decizie fără proveniență și hash verificabile.')
                    if live_directives and source=='bridge:json_direct':
                        from nexus_operational_directives import apply
                        apply(self,reply_text,decision_digest,decision_origin,now,
                              valid_group=decision.get('outcome')!='UNCERTAIN',turn_id=directive_turn)
                    from nexus_continuity_supervisor import apply_dispositions
                    if decision.get('structured') and decision.get('outcome') != 'UNCERTAIN':
                        apply_dispositions(self,decision,decision_digest,decision_origin,now)
                        _auto_resolve_covered_deferred_replies(self, decision, missions, now)
                ids = [m['id'].casefold() for m in missions]
                if len(ids) != len(set(ids)) or any(mission_retired(self,m['id']) for m in missions):
                    raise ValueError('Grup duplicat sau ID retras; emite ID nou cu supersedes.')
                # Serialize cross-executor duplicate checks with the insertion.
                if any(m.get('delegated_by') == 'NEXUS' for m in missions):
                    previous = self.db.execute("SELECT id,prompt FROM missions WHERE source NOT IN ('ui:local_chat','chat_ui')")
                    known = [(row['id'].casefold(), ' '.join(row['prompt'].split())) for row in previous]
                    existing_ids = {row[0] for row in known}
                    existing_prompts = {row[1] for row in known}
                    for m in missions:
                        ident, task = m['id'].casefold(), ' '.join(m['prompt'].split())
                        if ident in existing_ids or task in existing_prompts:
                            raise ValueError('Delegare deja înregistrată. Verifică grupul.')
                        existing_ids.add(ident)
                        existing_prompts.add(task)
                for m in missions:
                    mid = m['id']
                    agent = m['agent']
                    scope = m['scope']
                    m_model = m.get('model', 'default') or 'default'
                    m_reasoning = m.get('reasoning', 'default') or 'default'
                    prompt = m['prompt']
                    reason = m.get('reason', '')
                    depends_on = m.get('depends_on')
                    if isinstance(depends_on, list):
                        depends_json = json.dumps(depends_on, ensure_ascii=False)
                    elif isinstance(depends_on, str) and depends_on.strip():
                        depends_json = depends_on.strip()
                    else:
                        depends_json = None

                    if agent not in VALID_AGENTS and not self.is_dynamic_agent_available(agent):
                        raise ValueError(f'Agent invalid: {agent}')
                    if scope not in SCOPES:
                        raise ValueError(f'Scope invalid: {scope}')
                    if agent.startswith('CODEX') or agent == 'OLLAMA_LOCAL':
                        scope = 'LOCAL_AND_GIT'

                    p_hash = sha256_text(f'{agent}|{scope}|{prompt.strip()}')

                    # NX-08: unchanged ID dedup; identical prompts are allowed
                    # only for a new, explicit and safe replacement lineage.
                    old = self.db.execute('SELECT * FROM missions WHERE lower(id)=lower(?)', (mid,)).fetchone()
                    if old and (old['id'] != mid or old['prompt_hash'] != p_hash):
                        raise ValueError('ID existent cu identitate diferită; grup respins.')
                    previous = m.get('supersedes')
                    ancestors = set()
                    if previous is not None and not old:
                        if (not isinstance(previous, str) or
                                not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,47}', previous) or
                                previous.casefold() == mid.casefold() or
                                (source.startswith('bridge:') and source != 'bridge:json_direct')):
                            raise ValueError('Înlocuirea necesită un mandat explicit, ID nou și supersedes valid.')
                        if self.get_setting('mission_replaced_by:' + previous):
                            raise ValueError('Misiunea anterioară are deja un mandat înlocuitor.')
                        # No replacement while a previous execution might still
                        # be active. A missing predecessor is recoverable, but
                        # never used as evidence that external effects stopped.
                        cursor = previous
                        while cursor:
                            if cursor in ancestors or cursor.casefold() == mid.casefold():
                                raise ValueError('Lanț de înlocuire circular.')
                            ancestors.add(cursor)
                            prior = self.get(cursor)
                            if prior and (prior['source'] in ('ui:local_chat', 'chat_ui') or
                                          (prior['state'] not in ('REPORTED', 'FAILED', 'BLOCKED', 'ACCEPTED', 'COMPLETED', 'DELIVERED', 'RESULT_READY')
                                           and not (prior['state'] == 'UNCERTAIN' and mission_retired(self, prior['id']))) or
                                          stop_fenced(self, prior)):
                                raise ValueError('Misiunea anterioară poate fi activă sau oprită explicit; nu relansa fără reconciliere.')
                            cursor = self.get_setting('mission_supersedes:' + cursor)
                    duplicates = self.db.execute(
                        'SELECT * FROM missions WHERE prompt_hash=? AND agent=?', (p_hash, agent)
                    ).fetchall()
                    dup = old or next((r for r in duplicates if r['id'] not in ancestors), None)
                    if dup:
                        self.db.execute(
                            'INSERT INTO events(at, mission, event, detail) VALUES(?,?,?,?)',
                            (now, dup['id'], 'DUPLICATE_PREVENTED', f'Cerere duplicată ignorată ({mid})'),
                        )
                        skipped.append(mid)
                        continue

                    state = 'APPROVED' if (auto_approve and agent != 'UNKNOWN') else 'PENDING_APPROVAL'
                    self.db.execute(
                        'INSERT INTO missions(id, agent, requested_agent, actual_executor, scope, model, reasoning, '
                        'prompt, prompt_hash, depends_on, reason, state, source, attempts, created, updated) '
                        'VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                        (
                            mid,
                            agent,
                            'NEXUS' if m.get('delegated_by') == 'NEXUS' else agent,
                            agent,
                            scope,
                            m_model,
                            m_reasoning,
                            prompt,
                            p_hash,
                            depends_json,
                            reason,
                            state,
                            source,
                            0,
                            now,
                            now,
                        ),
                    )
                    self.db.execute(
                        'INSERT INTO events(at, mission, event, detail) VALUES(?,?,?,?)',
                        (now, mid, 'IMPORTED', reason if m.get('delegated_by') == 'NEXUS' else f'{agent} ({source})'),
                    )
                    if previous is not None:
                        # Keep lineage separate from result receipt and preserve
                        # the original mission, state, evidence and attempt.
                        self.db.executemany('INSERT INTO settings(key,value) VALUES(?,?)',
                            [('mission_supersedes:' + mid, previous),
                             ('mission_replaced_by:' + previous, mid)])
                        self.db.execute('INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
                            (now, mid, 'MISSION_REPLACEMENT_IMPORTED', 'supersedes=' + previous))
                    added.append(mid)
                if decision is not None:
                    # Commit current authority and evidence together with import.
                    info=coordinator_receipt(self,{'missions':missions,'decision':decision},
                                             {'added':added,'skipped':skipped})
                    try:
                        old_receipt=json.loads(self.get_setting('coordinator_last_receipt','{}'))
                    except (TypeError,ValueError):
                        old_receipt={}
                    if not isinstance(old_receipt,dict):
                        old_receipt={}
                    control=old_receipt.get('control_status',old_receipt.get('status',''))
                    if not control and (old_receipt.get('status')=='STANDBY' or old_receipt.get('outcome')=='STANDBY'):
                        control='STANDBY'
                    complete=bool(old_receipt.get('roadmap_complete',
                                      old_receipt.get('outcome')=='ROADMAP_COMPLET'))
                    if decision.get('structured') and decision.get('outcome')!='UNCERTAIN':
                        status=str(decision.get('status') or '').upper()
                        if status in ('STOP','PAUSE','CONTINUE','RESUME_EXISTING_WORK'):
                            control=status
                        elif control not in ('STOP','PAUSE'):
                            if status=='STANDBY':
                                control='STANDBY'
                            elif missions and control=='STANDBY':
                                control='CONTINUE'
                            elif control=='STANDBY' and (
                                    status in ('NO_NEW_MISSIONS','ACTIVE','WAITING','WAITING_FOR_RESULTS',
                                               'AWAITING_DECISION','BLOCKED')
                                    or status.startswith(('WAITING','AWAITING','BLOCKED','RESUME'))):
                                control=''
                        if decision.get('outcome')=='ROADMAP_COMPLET':
                            complete=True
                        elif status in ('CONTINUE','RESUME_EXISTING_WORK') or missions:
                            complete=False
                    missing=set(old_receipt.get('pending_missing') or []) | set(info.get('pending_missing') or [])
                    info['pending_missing']=sorted(mid for mid in missing
                        if isinstance(mid,str) and not self.get(mid) and not mission_retired(self,mid))
                    rid=report_reply[0].removeprefix('report_reply:') if report_reply else ''
                    seq=old_receipt.get('authority_seq',0)
                    if type(seq) is not int or seq<0:
                        seq=0
                    if control in ('STOP','PAUSE','CONTINUE','RESUME_EXISTING_WORK'):
                        self.db.execute('INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
                                        (time.time(), None, 'GUARD_CONTROL', control))
                    payload=dict(info,receipt_hash=decision_digest,report_id=rid,
                                 control_status=control,roadmap_complete=complete,authority_seq=seq+1)
                    self.db.executemany('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                        [('coordinator_last_receipt',json.dumps(payload,ensure_ascii=False)),
                         ('coordinator_last_hash',decision_digest)])
                    self.db.execute('INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)',
                                    ('coordinator_decision:'+decision_digest,json.dumps(dict(origin=decision_origin,text=reply_text),ensure_ascii=False)))
                if report_reply:
                    if verified_deferred:
                        for mid,version in (verified_deferred.get('result_versions') or {}).items():
                            current = self.get(mid)
                            if current and current['state'] == 'UNCERTAIN' and current['updated'] == version:
                                # Receipt is not execution proof. Keep uncertainty
                                # and the version hold, as in the live ack path.
                                self.db.execute('INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
                                                (now, mid, 'UNCERTAIN_REPORTED', 'Răspuns reconciliat: ' + rid))
                                continue
                            changed = self.db.execute("UPDATE missions SET state='REPORTED', updated=? WHERE id=? AND updated=? AND state IN ('RESULT_READY','FAILED','BLOCKED','CANCELLED')",
                                                      (now, mid, version))
                            if changed.rowcount != 1:
                                raise ValueError('Versiune schimbată. Grupul nu a fost confirmat.')
                            self.db.execute('DELETE FROM settings WHERE key=?', ('report_hold:' + mid,))
                            self.db.execute('INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
                                            (now, mid, 'REPORTED', 'Răspuns reconciliat: ' + rid))
                        self.db.execute('INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
                                        (now, None, 'DEFERRED_REPLY_RECONCILED', rid))
                    self.db.execute('INSERT INTO settings(key, value) VALUES(?, ?)', report_reply)
                    if verified_deferred:
                        from nexus_operational_directives import release
                        release(self,verified_deferred,now)
                    if reply_text:
                        # Keep the actual reply accessible to Brain without replacing the latest
                        # operational decision with a historical one.
                        key = ('coordinator_recovered_reply' if verified_deferred else
                               'coordinator_operator_reply' if rid.startswith('OPMSG-') else 'coordinator_direct_reply')
                        self.db.execute('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)',
                                        (key, json.dumps(dict(id=rid, text=reply_text, at=now, digest=response_hash), ensure_ascii=False)))
                if turn_check:
                    turn_check(dict(added=added, skipped=skipped, receipt=payload))
        return {'added': added, 'skipped': skipped}

    def update_agent(self, mission_id, agent):
        if agent not in VALID_AGENTS and not self.is_dynamic_agent_available(agent):
            raise ValueError(f'Agent invalid: {agent}')
        with self._lock:
            with self.db:
                row = self.db.execute('SELECT * FROM missions WHERE id=?', (mission_id,)).fetchone()
                if not row:
                    raise ValueError('Misiune inexistentă.')
                scope = 'LOCAL_AND_GIT' if (agent.startswith('CODEX') or agent == 'OLLAMA_LOCAL') else row['scope']
                self.db.execute(
                    'UPDATE missions SET agent=?, scope=?, updated=? WHERE id=?',
                    (agent, scope, time.time(), mission_id),
                )
                self.db.execute(
                    'INSERT INTO events(at, mission, event, detail) VALUES(?,?,?,?)',
                    (time.time(), mission_id, 'REASSIGNED', agent),
                )

    def approve(self, mission_id, *, browser_retry=False):
        with self._lock:
            with self.db:
                self.db.execute('BEGIN IMMEDIATE')
                row = self.db.execute('SELECT * FROM missions WHERE id=?', (mission_id,)).fetchone()
                if not row:
                    raise ValueError('Misiune inexistentă.')
                if row['source'] in ('ui:local_chat', 'chat_ui'):
                    raise ValueError('Sesiunea locală nu este o misiune Autopilot.')
                if mission_retired(self,mission_id) or stop_fenced(self,row):
                    raise ValueError('Misiunea este retrasă, înlocuită sau oprită.')
                if row['agent'] == 'UNKNOWN':
                    raise ValueError('Atribuie un agent valid înainte de aprobare.')
                if row['agent']=='OPENCODE' and (browser_retry or int(row['attempts'] or 0)):
                    raise ValueError('OpenCode: încercarea existentă necesită reconciliere sau mandat nou.')
                allowed = ('DISPATCHED',) if browser_retry else ('PENDING_APPROVAL','FAILED','BLOCKED','CANCELLED','UNCERTAIN')
                if row['state'] not in allowed or (browser_retry and (
                    row['agent'].startswith('CODEX') or row['agent'] in ('OLLAMA_LOCAL', 'NEMOTRON')
                )):
                    raise ValueError(f"Misiunea nu poate fi aprobată din starea {row['state']}.")
                self.db.execute(
                    "UPDATE missions SET state='APPROVED', error=NULL, updated=? WHERE id=?",
                    (time.time(), mission_id),
                )
                self.db.execute(
                    'INSERT INTO events(at, mission, event, detail) VALUES(?,?,?,?)',
                    (time.time(), mission_id, 'APPROVED', row['agent']),
                )

    def approve_all(self):
        count = 0
        for row in self.list_missions('PENDING_APPROVAL', include_local_chat=False):
            if row['agent'] != 'UNKNOWN':
                self.approve(row['id'])
                count += 1
        return count

    def mark_dispatched(
        self, mission_id, detail='TRIMIS', actual_executor=None, reallocation_reason=None,
        *, allow_manual=False, replaces_attempt=None,
    ):
        now = time.time()
        with self._lock:
            with self.db:
                self.db.execute('BEGIN IMMEDIATE')
                row = self.db.execute('SELECT * FROM missions WHERE id=?', (mission_id,)).fetchone()
                if not row:
                    raise ValueError('Misiune inexistentă.')
                if row['source'] in ('ui:local_chat', 'chat_ui'):
                    raise ValueError('Sesiunea locală se pornește numai din Chat.')
                if coordinator_execution_paused(self) or mission_retired(self,mission_id) or stop_fenced(self,row) or is_held(self,row):
                    return None
                allowed = ('APPROVED', 'QUEUED')
                if allow_manual and row['agent'] != 'UNKNOWN':
                    allowed += ('PENDING_APPROVAL','FAILED','BLOCKED','CANCELLED')
                can_replace = replaces_attempt and row['state'] == 'DISPATCHED' and row['attempt_id'] == replaces_attempt
                if row['state'] not in allowed and not can_replace:
                    return None
                attempts = int(row['attempts'] or 0) + 1
                attempt_id = f'{mission_id}-ATT-{attempts}'
                executor = actual_executor or row['agent']
                self.db.execute(
                    "UPDATE missions SET state='DISPATCHED', attempt_id=?, attempts=?, actual_executor=?, "
                    "reallocation_reason=COALESCE(?, reallocation_reason), dispatched_at=?, error=NULL, "
                    "response=NULL, result_hash=NULL, result_attempt_id=NULL, result_msg_id=NULL, "
                    "completed_at=NULL, elapsed_s=NULL, updated=? WHERE id=?",
                    (attempt_id, attempts, executor, reallocation_reason, now, now, mission_id),
                )
                self.db.execute('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value', ('delivery_prompt_policy:' + attempt_id, 'github-v1'))
                self.db.execute(
                    'INSERT INTO events(at, mission, event, detail) VALUES(?,?,?,?)',
                    (now, mission_id, 'DISPATCHED', f'{attempt_id}: {detail}'),
                )
            self._attempt_started[mission_id] = (attempt_id, time.monotonic())
        return attempt_id

    def measured_attempt_duration(self, mission):
        """Use a persisted measurement or the current process's monotonic clock."""
        if mission.get('elapsed_s') is not None:
            return float(mission['elapsed_s'])
        with self._lock:
            started = self._attempt_started.get(mission['id'])
            if started and started[0] == mission.get('attempt_id'):
                return max(0.0, time.monotonic() - started[1])
        return None

    def accept_browser_result(
        self,
        mission_id,
        response,
        *,
        msg_id=None,
        prev_msg_id=None,
        conversation_url=None,
        expected_url=None,
        reconciliation_attempt=None,
        recovered_artifact_ids=None,
    ):
        """NX-05: Validate response identity before accepting from browser tab."""
        resp_text = str(response or '').strip()
        if not resp_text:
            raise ValueError('Răspuns gol respins.')
        with self._lock:
            row = self.db.execute('SELECT * FROM missions WHERE id=?', (mission_id,)).fetchone()
            if not row:
                raise ValueError('Misiune inexistentă.')
            if mission_retired(self, mission_id) or row['archived']:
                raise ValueError('Misiune retrasă sau arhivată: rezultatul tardiv nu reautorizează execuția.')
            if stop_fenced(self, row):
                raise ValueError('Stop individual: rezultatul necesită verificare manuală.')
            late = bool(reconciliation_attempt and row['state'] == 'UNCERTAIN' and row['attempt_id'] == reconciliation_attempt)
            if row['state'] not in ('DISPATCHED', 'RUNNING') and not late:
                raise ValueError(f"NX-05: Misiunea {mission_id} nu este în execuție (stare: {row['state']}).")
            if expected_url and conversation_url and _norm_url(expected_url) != _norm_url(conversation_url):
                self.log(mission_id, 'HISTORICAL_RESPONSE_REJECTED', 'URL conversație diferit de agentul responsabil')
                raise ValueError('NX-05: Conversația sursă nu corespunde agentului responsabil.')
            if msg_id and prev_msg_id and msg_id == prev_msg_id:
                self.log(mission_id, 'HISTORICAL_RESPONSE_REJECTED', f'ID mesaj neschimbat ({msg_id})')
                raise ValueError('NX-05: Răspuns istoric detectat (același message ID).')
            if msg_id:
                used = self.db.execute(
                    'SELECT id FROM missions WHERE result_msg_id=? AND id!=?', (msg_id, mission_id)
                ).fetchone()
                if used:
                    self.log(mission_id, 'HISTORICAL_RESPONSE_REJECTED', f'ID mesaj refolosit din {used["id"]}')
                    raise ValueError(f'NX-05: Răspuns istoric deja procesat la misiunea {used["id"]}.')
            r_hash = sha256_text(resp_text)
            dup_hash = self.db.execute(
                'SELECT id FROM missions WHERE result_hash=? AND agent=? AND id!=?',
                (r_hash, row['agent'], mission_id),
            ).fetchone()
            if dup_hash:
                self.log(mission_id, 'HISTORICAL_RESPONSE_REJECTED', f'Conținut identic cu misiunea anterioară {dup_hash["id"]}')
                raise ValueError(f'NX-05: Răspuns identic cu raportul istoric din {dup_hash["id"]}.')
            if recovered_artifact_ids is None:
                self.record_result(mission_id,resp_text,state='RESULT_READY',result_msg_id=msg_id)
            else:
                self.record_result(mission_id,resp_text,state='RESULT_READY',result_msg_id=msg_id,
                                   recovered_artifact_ids=recovered_artifact_ids)

    def can_reconcile_browser(self, mission):
        if (not mission or mission['state'] != 'UNCERTAIN'
                or mission.get('archived') or mission_retired(self, mission['id'])):
            return False
        agent = mission['agent']
        return bool((agent in WORKER_AGENTS or self.is_dynamic_browser_agent(agent)) and not agent.startswith('CODEX') and agent not in ('OLLAMA_LOCAL', 'NEMOTRON')
                    and mission.get('actual_executor') == agent and mission.get('attempt_id')
                    and mission.get('source') not in ('ui:local_chat', 'chat_ui')
                    and not stop_fenced(self, mission)
                    and self.get_setting('delivery_intent:' + mission['attempt_id'])
                    and self.get_setting('delivery_origin:' + mission['attempt_id']))

    def recovery_candidates(self, origin, limit=8):
        """Read only from persisted delivery origins, including former mapped tabs."""
        if not origin:
            return []
        with self._lock:
            rows=[m for m in self.list_missions('UNCERTAIN',include_local_chat=False)
                  if self.can_reconcile_browser(m)
                  and self.get_setting('delivery_origin:'+m['attempt_id'])==origin]
            rows.sort(key=lambda m:(m['created'],m['id']))
            if not rows:
                return []
            pages=getattr(self,'_worker_history_pages',{})
            self._worker_history_pages=pages
            now=time.monotonic()
            at,offset=pages.get(origin,(now,0))
            if now-at>=60:
                at,offset=now,(offset+limit)%len(rows)
            pages[origin]=(at,offset)
            offset%=len(rows)
            items=[]
            for m in (rows[offset:]+rows[:offset])[:limit]:
                from nexus_operational_directives import read
                capture=read(self,'recovery_file_attempt:'+m['attempt_id'])
                items.append(dict(id=m['id'],agent=m['agent'],attempt_id=m['attempt_id'],
                    prompt=browser_delivery_prompt(m,self),result_msg_id=m.get('result_msg_id'),
                    file_attempts=capture.get('count',0) if capture.get('msg_id')==m.get('result_msg_id') else 0,
                    verified_files=[dict(id=a['artifact_id'],name=a['name']) for a in self.recovered_artifacts(m,m.get('result_msg_id'))]))
            return items

    def original_recovery_origins(self, current_urls):
        """Known original NAZERA conversations with unresolved delivered turns.
        Only exact persisted origins, no guessing URLs or scanning unrelated chats.
        """
        mapped={_norm_url(u) for u in current_urls}
        projects=set()
        for u in mapped:
            try:
                projects.add(nexus_rotation.project(u))
            except (TypeError,ValueError):
                continue
        if not projects:
            return []
        with self._lock:
            origins={self.get_setting('delivery_origin:'+m['attempt_id'])
                     for m in self.list_missions('UNCERTAIN',include_local_chat=False)
                     if self.can_reconcile_browser(m)}
            for key,raw in self.db.execute("SELECT key,value FROM settings WHERE key LIKE 'deferred_report:%'"):
                rid=key.removeprefix('deferred_report:')
                if (rid.startswith(('REP-','SYNC-')) and self.get_setting('delivery_intent:'+rid)
                        and not self.get_setting('report_reply:'+rid)
                        and not self.get_setting('coordinator_report_archive:'+rid)):
                    origins.add(self.get_setting('delivery_origin:'+rid))
            candidates=[]
            for u in sorted(x for x in origins if x and x not in mapped):
                try:
                    if nexus_rotation.project(u) in projects and (self.recovery_candidates(u) or self.historical_reports(u)):
                        candidates.append(u)
                except (ValueError,TypeError):
                    continue
            return candidates[:32]

    def recovered_artifacts(self, row, msg_id):
        """Only verified bytes bound to this attempt and exact assistant turn."""
        result=[]
        for art in self.artifacts.list_for_mission(row['id']):
            try:
                proof=json.loads(self.get_setting('artifact_turn:'+row['attempt_id']+':'+art['artifact_id'],'{}'))
            except (TypeError,ValueError):
                continue
            if (isinstance(proof,dict) and proof.get('msg_id')==msg_id
                    and proof.get('origin')==self.get_setting('delivery_origin:'+row['attempt_id'])
                    and proof.get('sha256')==art['sha256']
                    and self.artifacts.verify_artifact(art['artifact_id'])[0]):
                result.append(art)
        return result

    def save_recovered_artifact(self, mission_id, attempt, origin, msg_id, prompt, agent, name, raw, digest):
        """Same ArtifactStore path; bind the verified local bytes under the store lock."""
        with self._lock:
            mission=self.get(mission_id)
            if (not self.can_reconcile_browser(mission) or mission['attempt_id']!=attempt
                    or mission.get('result_msg_id')!=msg_id or mission['agent']!=agent
                    or self.get_setting('delivery_origin:'+attempt)!=origin
                    or prompt!=browser_delivery_prompt(mission,self)):
                raise ValueError('Artefact istoric fără asociere cu tura recuperată.')
            if not raw or hashlib.sha256(raw).hexdigest()!=digest:
                raise ValueError('SHA-256 sau bytes de artefact invalid.')
            # Where a producer explicitly declared the hash, enforce it too.
            response=mission.get('response') or ''
            pos=response.find(name)
            nearby=response[pos:pos+240] if pos>=0 else ''
            declared=re.search(r'(?i)sha-?256[^\n]*\n?\s*([0-9a-f]{64})',nearby)
            if declared and declared.group(1).lower()!=digest:
                raise ValueError('SHA-256 nu corespunde celui declarat de producător.')
            existing=self.artifacts.get(f'ART-{mission_id}-{digest[:8]}')
            if existing and existing['sha256']!=digest:
                raise ValueError('ID artefact colizionat; păstrez dovada veche.')
            art=self.artifacts.save_artifact(mission_id,name,raw,
                artifact_type='zip' if name.lower().endswith('.zip') else 'file',
                source_agent=agent,recipient='NEXUS')
            if art['sha256']!=digest or not self.artifacts.verify_artifact(art['artifact_id'])[0]:
                raise ValueError('Artefact istoric neconfirmat după salvare.')
            self.set_setting('artifact_turn:'+attempt+':'+art['artifact_id'],
                             json.dumps(dict(msg_id=msg_id,origin=origin,sha256=digest)))
            return art

    def reconcile_browser_result(self, mission_id, attempt_id, prompt, response, *, msg_id, prev_msg_id, conversation_url, expected_url, artifact_pending=False, artifact_ids=None, artifact_errors=None, capture_finished=False):
        """Reconcile a late result and its verified local files; never execute another attempt."""
        with self._lock:
            row = self.get(mission_id)
            if not row or not attempt_id or row.get('attempt_id') != attempt_id:
                raise ValueError('Recuperare: încercarea nu mai este cea curentă.')
            if not expected_url or not conversation_url or _norm_url(expected_url) != _norm_url(conversation_url):
                raise ValueError('Recuperare: conversație diferită.')
            if prompt != browser_delivery_prompt(row, self) or not msg_id or msg_id == prev_msg_id or not str(response or '').strip():
                raise ValueError('Recuperare: dovezi de identitate insuficiente.')
            if row['state'] in ('RESULT_READY', 'REPORTED') and row.get('result_attempt_id') == attempt_id and row.get('result_msg_id') == msg_id and row.get('result_hash') == sha256_text(str(response).strip()):
                return False
            if not self.can_reconcile_browser(row):
                raise ValueError('Recuperare: misiunea nu este eligibilă.')
            bound_url = self.get_setting('delivery_origin:' + attempt_id)
            if not bound_url or bound_url != _norm_url(conversation_url):
                raise ValueError('Recuperare: conversația originală nu corespunde.')
            if row.get('result_msg_id') and row['result_msg_id'] != msg_id:
                raise ValueError('Recuperare: alt mesaj era deja asociat încercării.')
            if self.db.execute('SELECT 1 FROM missions WHERE result_msg_id=? AND id!=?',(msg_id,mission_id)).fetchone():
                raise ValueError('Recuperare: mesajul aparține altei misiuni.')
            response=str(response).strip()
            recovered=self.recovered_artifacts(row,msg_id)
            verified={art['artifact_id'] for art in recovered}
            if artifact_ids is not None and (not isinstance(artifact_ids,list) or
                    any(not isinstance(a,str) or a not in verified for a in artifact_ids)):
                raise ValueError('Recuperare: artefact fără dovadă de tură și hash.')
            # Promised ZIPs from a previous attempt never satisfy this result.
            missing=missing_promised_zips(self.artifacts,mission_id,response,allowed_ids=verified)
            from nexus_operational_directives import read
            capture_key='recovery_file_attempt:'+attempt_id
            capture=read(self,capture_key)
            response_digest=sha256_text(response)
            if capture.get('msg_id')!=msg_id or capture.get('response_hash')!=response_digest:
                capture={}
            if capture_finished:
                if not isinstance(artifact_errors,list) or any(not isinstance(x,str) for x in artifact_errors):
                    raise ValueError('Dovezi de transfer invalide.')
                artifact_pending=bool(artifact_pending or missing or artifact_errors or not artifact_ids)
                capture=dict(msg_id=msg_id,response_hash=response_digest,count=int(capture.get('count',0))+1,
                    errors=[redact_secrets(x)[:240] for x in artifact_errors[:20]],
                    artifact_ids=list(artifact_ids or []),complete=not artifact_pending,at=time.time())
                self.set_setting(capture_key,json.dumps(capture,ensure_ascii=False))
            elif capture.get('complete') and capture.get('artifact_ids') and set(capture['artifact_ids'])<=verified:
                # A crash after a verified capture but before the result commit
                # resumes the same outcome, never another download or execution.
                artifact_pending=False
            elif (str(row.get('error') or '').startswith('Recuperare parțială')
                    or (row.get('result_msg_id') and re.search(r'(?i)artefact|artifact|\bzip\b',str(row.get('error') or '')))):
                artifact_pending=True
            error=None
            if artifact_pending or missing:
                error='Recuperare parțială; transfer de artefact neconfirmat.'
                details=missing[:3]+list(capture.get('errors') or [])[:3]
                if details:
                    error+=' '+', '.join(details)
                if recovered:
                    error+=' Artefacte locale verificate: '+', '.join(a['name']+' / '+a['artifact_id'] for a in recovered)
                if row.get('result_hash')==sha256_text(response) and row.get('error')==error:
                    return False
            # Preserve the previous observed version even if the late result
            # replaces an incomplete capture. This does not reopen execution.
            if row.get('response') or row.get('error'):
                self.set_setting('late_evidence:'+attempt_id+':'+str(row['updated']),
                                 json.dumps(row,ensure_ascii=False))
            if error:
                self.record_result(mission_id,response,state='UNCERTAIN',error=error,result_msg_id=msg_id,
                                   recovered_artifact_ids=sorted(verified))
                self.log(mission_id,'LATE_PARTIAL_RESULT',attempt_id+': text recuperat; transfer neconfirmat.')
            else:
                self.accept_browser_result(mission_id,response,msg_id=msg_id,prev_msg_id=prev_msg_id,
                                           conversation_url=conversation_url,expected_url=expected_url,
                                           reconciliation_attempt=attempt_id,recovered_artifact_ids=sorted(verified))
                self.log(mission_id,'LATE_RESULT_RECONCILED',attempt_id+': text recuperat fără retransmitere.')
            return True

    def record_result(self, mission_id, response, session_id=None, state='RESULT_READY', error=None, result_msg_id=None,
                      recovered_artifact_ids=None):
        if state not in ('RESULT_READY', 'FAILED', 'BLOCKED', 'DELIVERED', 'UNCERTAIN', 'CANCELLED'):
            raise ValueError('Stare rezultat invalidă.')
        now = time.time()
        resp_text = str(response or '')
        r_hash = sha256_text(resp_text) if resp_text.strip() else None
        art_list = []
        with self._lock:
            row = self.db.execute('SELECT * FROM missions WHERE id=?', (mission_id,)).fetchone()
            if not row:
                raise ValueError('Misiune inexistentă.')
            if row['state']=='UNCERTAIN' and (row['archived'] or mission_retired(self,mission_id)):
                raise ValueError('Rezultat incert retras: păstrez dovada și starea istorică, fără actualizare.')
            elapsed_s = self.measured_attempt_duration(dict(row))
            executor = row['actual_executor'] or row['agent']
            if state == 'RESULT_READY' and resp_text.strip():
                art = self.artifacts.save_artifact(
                    mission_id,
                    f'{mission_id}_response.md',
                    resp_text,
                    artifact_type='report',
                    source_agent=executor,
                    recipient='COORDONATOR',
                )
                art_list = [art['artifact_id']]
                proposals = detect_inter_agent_requests(resp_text)
                if proposals:
                    self.log(
                        mission_id,
                        'INTER_AGENT_PROPOSAL',
                        f"Agentul a propus {', '.join(proposals)} — trimis Coordonatorului pentru decizie (fără auto-distribuire)",
                    )
            if recovered_artifact_ids is not None:
                art_list=list(dict.fromkeys(art_list+list(recovered_artifact_ids)))
            with self.db:
                self.db.execute(
                    'UPDATE missions SET state=?, response=?, result_hash=?, result_attempt_id=?, result_msg_id=COALESCE(?, result_msg_id), '
                    'artifacts_json=COALESCE(?, artifacts_json), session_id=COALESCE(?, session_id), '
                    'error=?, completed_at=?, elapsed_s=?, updated=? WHERE id=?',
                    (
                        state,
                        resp_text,
                        r_hash,
                        row['attempt_id'] if state == 'RESULT_READY' else None,
                        result_msg_id,
                        json.dumps(art_list) if art_list or recovered_artifact_ids is not None else None,
                        session_id,
                        error,
                        now,
                        elapsed_s,
                        now,
                        mission_id,
                    ),
                )
                self.db.execute(
                    'INSERT INTO events(at, mission, event, detail) VALUES(?,?,?,?)',
                    (now, mission_id, state, (error or f'{len(resp_text)} chars')[:300]),
                )
            self._attempt_started.pop(mission_id, None)
            self._browser_seen.pop(row['attempt_id'], None)
        try:
            generate_continuity_snapshot(self, role=row['agent'] if row else None)
        except Exception:
            pass

    def get_operational_stats(self):
        """NX-10: Real measured operational metrics from SQLite."""
        with self._lock:
            rows = [dict(r) for r in self.db.execute('SELECT * FROM missions').fetchall()]
            evs = [dict(r) for r in self.db.execute('SELECT event FROM events').fetchall()]
            arts = self.db.execute('SELECT COUNT(*) FROM artifacts').fetchone()[0]
        total = len(rows)
        attempts = sum(int(r.get('attempts') or 0) for r in rows)
        retries = sum(max(0, int(r.get('attempts') or 0) - 1) for r in rows)
        fallbacks = sum(1 for r in rows if r.get('reallocation_reason'))
        done = sum(1 for r in rows if r['state'] in TERMINAL_OR_DONE_STATES)
        blocked = sum(1 for r in rows if r['state'] in ('BLOCKED', 'FAILED') and not r.get('archived'))
        dups = sum(1 for e in evs if e['event'] == 'DUPLICATE_PREVENTED')
        durations = [
            float(r['completed_at']) - float(r['dispatched_at'])
            for r in rows
            if r.get('completed_at') and r.get('dispatched_at') and float(r['completed_at']) >= float(r['dispatched_at'])
        ]
        return {
            'unique_missions': total,
            'total_attempts': attempts,
            'retries': retries,
            'fallbacks': fallbacks,
            'duplicates_prevented': dups,
            'blocked_or_failed': blocked,
            'completion_rate': round((done / total) * 100.0, 1) if total else 0.0,
            'avg_duration_s': round(sum(durations) / len(durations), 1) if durations else 0.0,
            'artifacts_verified': arts,
        }

    def mark_reported(self, mission_ids, *, report_id=None, result_versions=None):
        now = time.time()
        with self._lock:
            with self.db:
                if report_id is not None:
                    self.db.execute('BEGIN IMMEDIATE')
                    active = json.loads(self.get_setting('pending_report_json') or '{}')
                    if (not self.get_setting('report_reply:' + report_id) or active.get('id') != report_id
                            or active.get('mission_ids') != mission_ids or active.get('result_versions') != result_versions
                            or (mission_ids and (not isinstance(result_versions, dict) or set(mission_ids) != set(result_versions)))):
                        raise ValueError('Confirmare fără dovadă sau raport schimbat. Verifică registrul.')
                outcomes={}
                for mid in mission_ids:
                    row=self.db.execute('SELECT state,updated,attempt_id,result_hash FROM missions WHERE id=?',(mid,)).fetchone()
                    if row and (result_versions is None or row['updated']==result_versions.get(mid)):
                        outcomes[mid]=dict(row)
                    if row and row['state'] == 'UNCERTAIN':
                        if result_versions is None or row['updated'] == result_versions.get(mid):
                            self.db.execute(
                                'INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                                (f'report_hold:{mid}', str(row['updated'])),
                            )
                            self.db.execute('INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
                                            (now, mid, 'UNCERTAIN_REPORTED', 'Coordonator informat; rezultat nevalidat.'))
                        continue
                    changed = self.db.execute(
                        "UPDATE missions SET state='REPORTED', updated=? WHERE id=? "
                        "AND state IN ('RESULT_READY', 'BLOCKED', 'FAILED', 'CANCELLED') "
                        "AND (? OR updated=?)",
                        (now, mid, result_versions is None, (result_versions or {}).get(mid)),
                    )
                    if not changed.rowcount:
                        continue
                    self.db.execute(
                        'INSERT INTO events(at, mission, event, detail) VALUES(?,?,?,?)',
                        (now, mid, 'REPORTED', 'Trimis la Coordonator'),
                    )
                if report_id is not None:
                    receipt = self.get_setting('report_reply:' + report_id)
                    if receipt:
                        # Keep a lightweight receipt even when the pending slot is reused.
                        if set(outcomes)==set(mission_ids):
                            from nexus_operational_directives import release
                            release(self,active,now)
                        summary = dict(id=report_id, mission_ids=list(mission_ids),
                                       result_versions=result_versions or {}, outcomes=outcomes,digest=receipt,at=now)
                        self.db.execute('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)',
                                        ('confirmed_report:' + report_id, json.dumps(summary)))
                    self.db.executemany(
                        'INSERT INTO settings(key, value) VALUES(?, ?) '
                        'ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                        [('pending_report_json', ''), ('last_acknowledged_report', report_id)],
                    )
        try:
            generate_continuity_snapshot(self, role='COORDONATOR')
        except Exception:
            pass

    def defer_report(self, report, reason, *, unsent_only=False):
        """Keep the complete unacknowledged report; do not mark any result delivered."""
        with self._lock, self.db:
            self.db.execute('BEGIN IMMEDIATE')
            if self.get_setting('report_reply:' + report['id']):
                return False
            if unsent_only and any(self.get_setting(key + report['id']) for key in
                                   ('delivery_intent:', 'delivery_observed:')):
                return False
            record = dict(report, deferred_at=time.time(), deferred_reason=reason)
            self.db.execute('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                            ('deferred_report:' + report['id'], json.dumps(record, ensure_ascii=False)))
            versions = report.get('result_versions')
            if versions is None:
                # Older databases may have no result_versions. Hold only results
                # whose last update predates the report; never suppress newer evidence.
                versions = {}
                for mid in report.get('mission_ids') or []:
                    row = self.db.execute('SELECT updated FROM missions WHERE id=?', (mid,)).fetchone()
                    if row and row['updated'] <= float(report.get('ts') or 0):
                        versions[mid] = row['updated']
            for mid, version in versions.items():
                self.db.execute('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                                (f'report_hold:{mid}', str(version)))
            self.db.execute("UPDATE settings SET value='' WHERE key='pending_report_json'")
            self.db.execute('INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
                            (time.time(), None, 'REPORT_DEFERRED', f"{report['id']}: {reason}"))
            return True

    def local_fallback_allowed(self):
        if self.get_setting('ollama_fallback', '1') != '1':
            return False
        return self.get_setting('local_fallback_night_off', '1') != '1' or 7 <= time.localtime().tm_hour < 22

    def held_report_current(self, report, *, followup=False):
        """Whole original group, never a partial or changed version."""
        ids = report.get('mission_ids')
        versions = report.get('result_versions')
        return bool(isinstance(ids, list) and ids and all(isinstance(m, str) and m for m in ids)
                    and isinstance(versions, dict) and len(ids) == len(set(ids)) and set(ids) == set(versions)
                    and all((row := self.get(mid)) and row['state'] in (('RESULT_READY','UNCERTAIN','BLOCKED','FAILED','CANCELLED') if followup else ('RESULT_READY',))
                            and row['updated'] == versions[mid] and self.report_held(row)
                    and not mission_retired(self,mid) and not row.get('archived') for mid in ids))

    def saved_reply_exists(self, rid, *, dismissed=False):
        prefix = ('dismissed_deferred_reply:' if dismissed else 'deferred_reply:') + rid + ':'
        with self._lock:
            return bool(self.db.execute("SELECT 1 FROM settings WHERE substr(key,1,?)=? LIMIT 1",
                                        (len(prefix), prefix)).fetchone())

    def historical_reports(self, origin, limit=4, *, target=None):
        """Read-only candidates for the mapped Coordinator. No permit, queue or inference."""
        items = []
        with self._lock:
            # A DOM marker is only a lookup hint. Apply the same eligibility
            # checks as the rotating scan without moving its page cursor.
            if target is not None:
                rows = self.db.execute("SELECT key,value FROM settings WHERE key=?",
                                       ('deferred_report:' + target,))
            else:
                rows = self.db.execute("SELECT key,value FROM settings WHERE key LIKE 'deferred_report:%' ORDER BY rowid DESC")
            for key, raw in rows:
                rid = key.removeprefix('deferred_report:')
                if (not rid.startswith(('REP-','SYNC-')) or self.get_setting('report_reply:'+rid)
                        or self.get_setting('coordinator_report_archive:'+rid)
                        or not self.get_setting('delivery_intent:' + rid)
                        or self.get_setting('delivery_origin:' + rid) != origin):
                    continue
                try:
                    rep = json.loads(raw)
                except (TypeError, ValueError):
                    continue
                if (not isinstance(rep, dict) or rep.get('id') != rid or not isinstance(rep.get('text'), str)
                        or not rep['text'].strip() or not (self.held_report_current(rep,followup=True)
                            or (rid.startswith('SYNC-') and rep.get('mission_ids')==[]))
                        or self.saved_reply_exists(rid, dismissed=True)):
                    continue
                # A watch-only observation may already have conserved the same answer
                # without proof of which report it followed. Verify via the exact turn.
                prefix = 'historical_reply:' + rid + ':'
                if self.db.execute("SELECT 1 FROM settings WHERE substr(key,1,?)=? LIMIT 1",
                                   (len(prefix), prefix)).fetchone():
                    continue
                items.append(dict(id=rid, prompt=rep['text']))
            if target is not None:
                return items
            # Check results first, while still rotating older SYNC turns.
            items.sort(key=lambda item: not item['id'].startswith('REP-'))
            # Keep each page stable long enough for the bridge's two-sample
            # check, but rotate absent turns so older reports cannot starve.
            pages=getattr(self,'_history_pages',{})
            self._history_pages=pages
            now=time.monotonic()
            at,offset=pages.get(origin,(now,0))
            if items and now-at>=60:
                at,offset=now,(offset+limit)%len(items)
            pages[origin]=(at,offset)
            if items:
                offset%=len(items)
                items=(items[offset:]+items[:offset])[:limit]
        return items

    def deferred_report_context(self, limit=5):
        with self._lock:
            rows = self.db.execute("SELECT value FROM settings WHERE key LIKE 'deferred_report:%'").fetchall()
        reports = []
        for row in rows:
            try:
                report = json.loads(row['value'])
                if report.get('mission_ids') and report.get('id'):
                    reports.append(report)
            except (TypeError, ValueError, AttributeError):
                continue
        reports.sort(key=lambda r: float(r.get('deferred_at') or 0), reverse=True)
        # Do not repeat report text or imply receipt. This is context only.
        lines = []
        for report in reports:
            if len(lines)>=limit:
                break
            if (self.get_setting('report_reply:' + report['id']) or self.get_setting('coordinator_report_archive:'+report['id'])
                    or not self.held_report_current(report,followup=True)):
                continue
            held = [mid for mid in report['mission_ids'] if (m := self.get(mid)) and not mission_retired(self,mid)]
            if held:
                lines.append(f"- {report['id']} / {', '.join(held)}: raport local neconfirmat; solicită verificarea lui explicită dacă este necesar.")
        return '\n'.join(lines)

    def report_held(self, mission):
        return self.get_setting(f"report_hold:{mission['id']}") == str(mission['updated'])

    def next_for_agent(self, agent, claim=False):
        with self._lock:
            if claim and coordinator_execution_paused(self):
                return None
            if claim and self.db.execute(
                "SELECT 1 FROM missions WHERE agent=? AND state IN ('DISPATCHED', 'RUNNING', 'VALIDATING') "
                "AND source NOT IN ('ui:local_chat','chat_ui') LIMIT 1", (agent,),
            ).fetchone():
                return None
            row = self.db.execute(
                "SELECT * FROM missions WHERE agent=? AND state='APPROVED' AND source NOT IN ('ui:local_chat','chat_ui') ORDER BY created ASC, id ASC",
                (agent,),
            ).fetchall()
            row = next((r for r in row if not mission_retired(self,r['id']) and not is_held(self,r)), None)
            if not row:
                return None
            item = dict(row)
            if claim:
                ready, reason, _ = required_artifacts_preflight(self.artifacts, item)
                if not ready:
                    self.log(item['id'], 'PREFLIGHT_FAILED', reason)
                    self.record_result(item['id'], '', state='BLOCKED', error=reason)
                    return None
                attempt = self.mark_dispatched(item['id'], 'Prezentat către worker browser')
                if not attempt:
                    return None
                item.update(state='DISPATCHED', attempt_id=attempt)
            return item

    def archive_withdrawn_uncertain(self, mission_id):
        """Archive, not delete, an irreversibly withdrawn UNCERTAIN attempt.

        Both the visibility bit and audit event are committed atomically. No
        state/result/attempt/artifact/report changes are permitted here.
        """
        with self._lock, self.db:
            self.db.execute('BEGIN IMMEDIATE')
            row = self.get(mission_id)
            if not withdrawn_uncertain_authorized(self, row):
                raise ValueError('UNCERTAIN fără retragere definitivă verificată de la Coordonator: arhivare refuzată.')
            if row.get('archived'):
                return False
            now = time.time()
            self.db.execute('UPDATE missions SET archived=1 WHERE id=? AND state=? AND COALESCE(archived,0)=0',
                            (mission_id, 'UNCERTAIN'))
            self.db.execute(
                'INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
                (now, mission_id, 'UNCERTAIN_WITHDRAWN_ARCHIVED',
                 'Arhivată administrativ; rezultat incert, fără confirmare sau relansare.')
            )
            return True

    def delete_mission(self, mission_id):
        with self._lock:
            row = self.get(mission_id)
            if row and row['state'] == 'UNCERTAIN':
                # Historical delete action becomes safe, metadata-only archive
                # solely for an authoritatively withdrawn UNCERTAIN attempt.
                return self.archive_withdrawn_uncertain(mission_id)
            with self.db:
                self.db.execute('BEGIN IMMEDIATE')
                row = self.db.execute('SELECT * FROM missions WHERE id=?', (mission_id,)).fetchone()
                if row and row['state'] in ('DISPATCHED','RUNNING','VALIDATING'):
                    raise ValueError('Nu poți șterge o execuție activă.')
                if row and row['source'] not in ('ui:local_chat','chat_ui'):
                    self.db.execute('INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)',
                                    ('mission_deleted:'+mission_id,json.dumps(dict(row),ensure_ascii=False)))
                self.db.execute('DELETE FROM local_chat_feedback WHERE mission_id=?', (mission_id,))
                self.db.execute('DELETE FROM missions WHERE id=?', (mission_id,))
                self.db.execute('DELETE FROM settings WHERE key IN (?,?)', (HOLD_PREFIX + mission_id, REVIEW_PREFIX + mission_id))
                self.db.execute(
                    'INSERT INTO events(at, mission, event, detail) VALUES(?,?,?,?)',
                    (time.time(), mission_id, 'DELETED', ''),
                )


def _extract_codex_output(stdout_bytes, out_file_path):
    session_id = None
    last_agent_msg = ''
    errors = []
    for raw_line in stdout_bytes.decode('utf-8', errors='replace').splitlines():
        line = raw_line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        ev_type = ev.get('type')
        if ev_type == 'thread.started' and isinstance(ev.get('thread_id'), str):
            session_id = ev['thread_id']
        elif ev_type in ('error', 'turn.failed'):
            error_value = ev.get('error')
            error_message = error_value.get('message') if isinstance(error_value, dict) else error_value
            msg = ev.get('message') or error_message or json.dumps(ev, ensure_ascii=False)
            errors.append(str(msg))
        elif ev_type == 'item.completed':
            item = ev.get('item', {})
            if isinstance(item, dict) and item.get('type') == 'agent_message' and isinstance(item.get('text'), str):
                last_agent_msg = item['text']

    file_text = ''
    if out_file_path.is_file():
        file_text = out_file_path.read_text(encoding='utf-8', errors='replace').strip()
    final_text = file_text or last_agent_msg.strip()
    return final_text, session_id, errors


def _codex_execution_started(stdout_bytes):
    """Distinguish a quota rejection from a turn that may have used tools.

    A thread ID alone is not evidence that a command or edit ran.
    Unknown or malformed events are conservative: do not replay.
    """
    for line in stdout_bytes.decode('utf-8', errors='replace').splitlines():
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except ValueError:
            return True
        if not isinstance(event, dict):
            return True
        kind = event.get('type')
        if kind in ('thread.started', 'turn.started', 'turn.failed', 'error'):
            continue
        if kind in ('item.started', 'item.updated', 'item.completed'):
            item = event.get('item')
            if isinstance(item, dict) and item.get('type') in ('reasoning', 'reasoning_summary'):
                continue
        return True
    return False


def _codex_event_for_trace(event):
    if not isinstance(event, dict):
        return None
    event_type = str(event.get('type') or '')
    payload = {'event_type': event_type}
    if event_type.startswith('item.'):
        item = event.get('item')
        if not isinstance(item, dict):
            return None
        item_type = str(item.get('type') or '')
        if item_type in ('reasoning', 'reasoning_summary'):
            return None
        payload.update({
            'item_type': item_type,
            'item_id': str(item.get('id') or '')[:120],
            'status': str(item.get('status') or '')[:80],
        })
        if item_type == 'agent_message':
            payload['text'] = redact_secrets(str(item.get('text') or ''))[:8000]
        for key in ('command', 'exit_code', 'aggregated_output', 'output', 'error'):
            value = item.get(key)
            if value is not None:
                payload[key] = redact_secrets(str(redact_obj(value)))[:4000]
        for key in ('arguments', 'input'):
            value = item.get(key)
            if value is not None:
                try:
                    rendered = json.dumps(redact_obj(value), ensure_ascii=False, default=str)
                except (TypeError, ValueError):
                    rendered = str(value)
                payload[key] = redact_secrets(rendered)[:4000]
        changes = item.get('changes')
        if isinstance(changes, list):
            payload['changes'] = [
                {'path': redact_secrets(str(change.get('path') or ''))[:500],
                 'kind': str(change.get('kind') or '')[:80]}
                for change in changes[:40] if isinstance(change, dict)
            ]
    else:
        for key in ('thread_id', 'model', 'status', 'message'):
            value = event.get(key)
            if value is not None:
                payload[key] = redact_secrets(str(value))[:1000]
        error = event.get('error')
        if isinstance(error, dict):
            payload['error'] = redact_secrets(str(error.get('message') or ''))[:2000]
        elif isinstance(error, str):
            payload['error'] = redact_secrets(error)[:2000]
        usage = event.get('usage')
        if isinstance(usage, dict):
            payload['usage'] = {
                key: value for key, value in usage.items()
                if key in ('input_tokens', 'output_tokens', 'total_tokens') and isinstance(value, (int, float))
            }
    return payload if len(payload) > 1 else None


def _emit_codex_events(stdout_bytes, callback):
    if callback is None:
        return []
    callback_errors = []
    for raw_line in stdout_bytes.decode('utf-8', errors='replace').splitlines():
        try:
            event = json.loads(raw_line)
        except ValueError:
            continue
        payload = _codex_event_for_trace(event)
        if payload is None:
            continue
        try:
            callback(payload)
        except Exception as exc:
            callback_errors.append(redact_secrets(str(exc))[:500])
    return callback_errors


def codex_session_telemetry(session_id, sessions_root=None):
    """Read only the exact CLI session's own metadata, never its conversation text."""
    if not isinstance(session_id, str) or not re.fullmatch(r'[0-9a-fA-F-]{36}', session_id):
        return {}
    root = Path(sessions_root or (Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex') / 'sessions'))
    if not root.is_dir():
        return {}
    files = list(root.rglob('*-' + session_id + '.jsonl'))
    if len(files) != 1:
        return {}
    observed = {}
    calls = None
    try:
        with files[0].open(encoding='utf-8') as stream:
            for line in stream:
                event = json.loads(line)
                kind = event.get('type')
                payload = event.get('payload') or {}
                if kind == 'session_meta':
                    observed['effective_provider'] = payload.get('model_provider') or None
                elif kind == 'turn_context':
                    observed['effective_model'] = payload.get('model') or None
                    observed['effective_reasoning'] = payload.get('effort') or None
                    policy = payload.get('sandbox_policy') or {}
                    observed['effective_sandbox'] = policy.get('type') if isinstance(policy, dict) else None
                    calls = 0  # Resume files can contain earlier turns.
                elif kind == 'response_item' and calls is not None and payload.get('type') == 'function_call':
                    calls += 1
    except (OSError, ValueError, TypeError):
        return {}
    if calls is not None:
        observed['observed_tool_calls'] = calls
    return observed


def codex_stdout_telemetry(stdout_bytes):
    """Fallback for CLI fixtures or a missing session file; count actual starts."""
    seen = set()
    model = None
    observed_events = False
    for line in stdout_bytes.decode('utf-8', errors='replace').splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        observed_events = True
        if event.get('type') == 'turn.started' and isinstance(event.get('model'), str):
            model = event['model']
        if event.get('type') == 'item.started' and isinstance(event.get('item'), dict):
            item = event['item']
            typ = str(item.get('type') or '')
            if 'call' in typ or typ in ('command_execution', 'file_change'):
                seen.add(str(item.get('id') or len(seen)))
    return {'effective_model': model, 'observed_tool_calls': len(seen) if observed_events else None}


def nemotron_execution_telemetry(store, mission):
    """Separate NEXUS configuration from CLI-observed facts, including old runs."""
    rows = store.get_chat(mission['id'], limit=200)
    configured, effective = {}, {}
    tool_rows = 0
    for row in rows:
        if row.get('role') == 'tool':
            tool_rows += 1
        if row.get('role') != 'telemetry':
            continue
        try:
            data = json.loads(row.get('content') or '{}')
        except ValueError:
            continue
        if not isinstance(data, dict):
            continue
        if data.get('executor') == 'NEMOTRON':
            configured.update({k: data.get(k) for k in ('provider', 'profile', 'configured_model', 'reasoning', 'configured_sandbox')})
        if data.get('telemetry_source') == 'Codex CLI session/JSONL':
            effective.update({k: data.get(k) for k in ('effective_provider', 'effective_model', 'effective_reasoning', 'effective_sandbox', 'observed_tool_calls')})
    # Historical runs predate the summary event. The exact session ID still
    # points to CLI-owned metadata; a self-reported final answer is never used.
    if mission.get('session_id'):
        session = codex_session_telemetry(mission['session_id'])
        for key, value in session.items():
            if value is not None:
                effective[key] = value
    if effective.get('observed_tool_calls') is None and tool_rows:
        effective['observed_tool_calls'] = tool_rows
    return {
        'configured_provider': configured.get('provider'),
        'configured_model': configured.get('configured_model'),
        'configured_reasoning': configured.get('reasoning'),
        'configured_sandbox': configured.get('configured_sandbox'),
        'effective_provider': effective.get('effective_provider'),
        'effective_model': effective.get('effective_model'),
        'effective_reasoning': effective.get('effective_reasoning'),
        'effective_sandbox': effective.get('effective_sandbox'),
        'observed_tool_calls': effective.get('observed_tool_calls'),
        'tool_call_limit': 'LIMIT_NOT_ENFORCED',
    }


def format_nemotron_execution_evidence(store, missions):
    lines = []
    for mission in missions:
        if (mission.get('actual_executor') or mission.get('agent')) != 'NEMOTRON':
            continue
        t = nemotron_execution_telemetry(store, mission)
        value = lambda key: str(t[key]) if t.get(key) is not None else 'neobservat'
        lines += [f"- {mission['id']} | configurat: furnizor={value('configured_provider')}, "
                  f"model={value('configured_model')}, reasoning={value('configured_reasoning')}, "
                  f"sandbox={value('configured_sandbox')}; observat CLI: furnizor={value('effective_provider')}, "
                  f"model={value('effective_model')}, reasoning={value('effective_reasoning')}, "
                  f"sandbox={value('effective_sandbox')}, apeluri instrumente={value('observed_tool_calls')}; "
                  "limită numerică=LIMIT_NOT_ENFORCED."]
    return '\n'.join(lines)


def persist_nemotron_event(store, mission_id, event, on_change=None):
    event_type = str(event.get('event_type') or '')
    item_type = str(event.get('item_type') or '')
    if event_type in ('error', 'turn.failed'):
        role = 'err'
    elif event_type == 'item.completed' and item_type == 'agent_message':
        role = 'cli_message'
    elif event_type == 'item.started' and (
        'call' in item_type or item_type in ('command_execution', 'file_change')
    ):
        role = 'tool'
    elif event_type == 'item.completed' and (
        'call' in item_type or item_type in ('command_execution', 'file_change')
    ):
        role = 'obs'
    else:
        role = 'telemetry'
    if role == 'tool':
        parts = [item_type or 'Instrument CLI']
        for key in ('command', 'arguments', 'input'):
            if event.get(key):
                parts.append(str(event[key]))
                break
        if event.get('changes'):
            parts.append(json.dumps(event['changes'], ensure_ascii=False))
        content = '\n'.join(parts)
    elif role == 'obs':
        content = str(event.get('aggregated_output') or event.get('output') or '')
        if event.get('exit_code') is not None:
            content += f"\nCod ieșire: {event['exit_code']}"
        if not content.strip():
            content = json.dumps(event, ensure_ascii=False, default=str)
    elif role == 'cli_message':
        content = str(event.get('text') or '')
    elif role == 'err':
        content = str(event.get('message') or event.get('error') or json.dumps(event, ensure_ascii=False))
    else:
        content = json.dumps(event, ensure_ascii=False, default=str)
    store.add_chat_msg(mission_id, role, redact_secrets(content)[:12000])
    if event.get('model'):
        store.add_chat_msg(mission_id, 'telemetry', json.dumps({
            'reported_model': event['model'],
            'model_source': 'Codex CLI event',
        }, ensure_ascii=False))
    if on_change:
        on_change()


def persist_nemotron_final_telemetry(store, mission_id, result):
    observed = result.get('effective_telemetry') or {}
    store.add_chat_msg(mission_id, 'telemetry', json.dumps({
        'telemetry_source': 'Codex CLI session/JSONL',
        **{key: observed.get(key) for key in (
            'effective_provider', 'effective_model', 'effective_reasoning',
            'effective_sandbox', 'observed_tool_calls')},
        'tool_call_limit': 'LIMIT_NOT_ENFORCED',
    }, ensure_ascii=False))


def _stop_codex_process(child, pid_file=None):
    if os.name != 'nt':
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        child.wait(timeout=5)
        return
    target_pid = None
    if pid_file is not None:
        try:
            raw_pid = Path(pid_file).read_text(encoding='ascii').strip()
            candidate = int(raw_pid)
            if candidate > 0:
                target_pid = candidate
        except (OSError, ValueError):
            pass
    if target_pid is None:
        child.kill()
        child.wait(timeout=5)
        return
    tree_error = None
    try:
        result = subprocess.run(
            ['taskkill', '/PID', str(target_pid), '/T', '/F'],
            capture_output=True, timeout=5, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        if result.returncode:
            try:
                child.wait(timeout=1)
                return
            except subprocess.TimeoutExpired:
                tree_error = f'taskkill a returnat codul {result.returncode}'
    except (OSError, subprocess.TimeoutExpired) as exc:
        tree_error = str(exc)
    if child.poll() is None:
        child.kill()
    child.wait(timeout=5)
    if tree_error:
        raise RuntimeError(f'Oprirea arborelui Codex nu a putut fi confirmată: {tree_error}')


_AUTOPILOT_CODEX = object()
CODEX_1_PERMANENTLY_BLOCKED = True


def manual_codex_allowed(store=None):
    """Operator setting inherited at launch. Unknown values deny manual dispatch."""
    return (os.environ.get('NEXUS_PRIMARY_CODEX_MANUAL', 'ALLOW').strip().upper() == 'ALLOW'
            and store is not None and store.get_setting('manual_codex_policy', 'DENY') == 'ALLOW')


def _codex_child_env(profile, workdir, codex_home=None):
    """Build an isolated child environment for Codex CLI without mutating os.environ."""
    if profile == 'nvidia':
        return nemotron_child_env(workdir)
    env = native_env()
    if codex_home:
        env['CODEX_HOME'] = str(Path(codex_home).resolve())
    return env


def _runner_accepts_kw(runner, kw_name):
    import inspect
    try:
        sig = inspect.signature(runner)
    except (TypeError, ValueError):
        return False
    return any(
        p.kind == inspect.Parameter.VAR_KEYWORD or p.name == kw_name
        for p in sig.parameters.values()
    )


def run_codex_mission(
    prompt,
    *,
    exe=None,
    workspace=None,
    sandbox='read-only',
    model=None,
    reasoning=None,
    output_schema=None,
    session_id=None,
    timeout=900,
    runner=subprocess.run,
    cancel_event=None,
    profile=None,
    event_callback=None,
    _dispatch=None,
    _reservation=None,
    executor="CODEX_1",
    profile_revision=None,
    policy_store=None,
    codex_home=None,
):
    """Execute a mission through Codex CLI, optionally using the configured NVIDIA profile or isolated CODEX_HOME."""
    from nexus_executor_resources import ResourceRegistry
    autonomous = _dispatch is _AUTOPILOT_CODEX
    if autonomous:
        if not _reservation or profile is not None:
            raise PermissionError('Missing Codex reservation')
        registry, domain, attempt = _reservation
        if not isinstance(registry, ResourceRegistry) or registry.store is not policy_store:
            raise PermissionError('Invalid registry')
    else:
        if _dispatch is not None or not manual_codex_allowed(policy_store):
            raise PermissionError('Manual Codex blocked by operator policy')
        registry = ResourceRegistry(policy_store)
    if profile != 'nvidia':
        if executor == 'CODEX_1' and CODEX_1_PERMANENTLY_BLOCKED:
            raise PermissionError('CODEX_1 este blocat permanent de operator; folosește CODEX_2.')
        if executor not in ('CODEX_1', 'CODEX_2') or policy_store is None:
            raise PermissionError('Invalid executor')
        registry.sync_codex_profiles_from_store(policy_store)
        selected = registry.codex_profile(executor)
        home = selected.get('profile_dir')
        if (not selected.get('configured') or not selected.get('identity_verified') or not home
                or (codex_home and Path(codex_home).resolve() != Path(home).resolve())
                or (profile_revision is not None and selected['profile_rev'] != profile_revision)
                or (autonomous and (profile_revision is None or domain != registry.codex_domain_key(executor)
                                    or not registry.has_local_admission(domain, attempt)))):
            raise PermissionError('Unverified or changed Codex identity')
        codex_home = home
    def launch(factory, *args, **kwargs):
        with policy_store._lock:
            if coordinator_execution_paused(policy_store) or (cancel_event and cancel_event.is_set()):
                raise PermissionError('Codex paused')
            if not autonomous and not manual_codex_allowed(policy_store):
                raise PermissionError('Codex reserved')
            if profile != 'nvidia':
                registry.sync_codex_profiles_from_store(policy_store)
                if registry.codex_identity_uncertain() or registry.codex_profile(executor) != selected or (autonomous and (
                        registry.codex_domain_key(executor) != domain or not registry.has_local_admission(domain, attempt))):
                    raise PermissionError('Codex profile changed')
            return factory(*args, **kwargs)

    if sandbox not in VALID_SANDBOXES:
        raise ValueError(f'Sandbox invalid: {sandbox}')
    if profile not in (None, 'nvidia'):
        raise ValueError('Profil Codex neacceptat.')
    effort = (reasoning or '').strip().lower() or 'default'
    if effort != 'default' and effort not in VALID_EFFORTS:
        raise ValueError(f'Reasoning invalid: {reasoning}')
    if profile == 'nvidia' and model and not re.fullmatch(r'[A-Za-z0-9._/-]{1,160}', model.strip()):
        raise ValueError('Identificatorul modelului Nemotron este invalid.')
    codex_exe = find_codex(exe)
    if not codex_exe:
        raise RuntimeError('Codex CLI nu a fost găsit pe sistem.')
    launcher = find_nemotron_launcher() if profile == 'nvidia' else None

    workdir = Path(workspace).resolve() if workspace else Path.cwd().resolve()
    if not workdir.is_dir():
        raise ValueError(f'Directorul workspace nu există: {workdir}')
    if codex_home is not None and str(codex_home).strip():
        resolved_home = Path(str(codex_home).strip()).resolve()
        if not resolved_home.is_dir():
            raise ValueError(f'Profilul CODEX_HOME nu există: {resolved_home}')
        codex_home_dir = str(resolved_home)
    else:
        codex_home_dir = None

    with tempfile.TemporaryDirectory(prefix='nexus-codex-') as tmp:
        out_path = Path(tmp) / 'last_message.txt'
        schema_path = Path(tmp) / 'output_schema.json'
        pid_path = Path(tmp) / 'codex.pid'
        codex_sandbox = 'danger-full-access' if sandbox == 'full-pc' else sandbox
        cli_args = ['--ask-for-approval', 'never', 'exec']
        if profile is None:
            cli_args += ['--ignore-user-config']
        cli_args += ['--sandbox', codex_sandbox, '--skip-git-repo-check', '--json']
        if profile is None:
            cli_args += ['-c', 'model_provider="openai"']
            if os.name == 'nt' and codex_sandbox in ('read-only', 'workspace-write'):
                cli_args += ['-c', 'windows.sandbox="elevated"']
        cli_args += ['--output-last-message', str(out_path)]
        args = [codex_exe, *cli_args] if profile is None else [launcher[0], launcher[1], *cli_args]
        if model and model.strip() and model.strip().lower() != 'default':
            args += ['--model', model.strip()]
        if effort != 'default':
            args += ['-c', 'model_reasoning_effort=' + json.dumps(effort)]
        if output_schema is not None:
            schema_path.write_text(json.dumps(output_schema), encoding='utf-8')
            args += ['--output-schema', str(schema_path)]
        if session_id:
            if not re.fullmatch(r'[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}', session_id):
                raise ValueError('Session ID Codex invalid.')
            args += ['resume', session_id]
        args.append('-')

        was_cancelled = False
        if runner is subprocess.run:
            cancelled = {
                'ok': False, 'cancelled': True, 'response': '', 'session_id': None,
                'error': 'Execuție Codex oprită de utilizator.',
            }
            if cancel_event is not None and cancel_event.is_set():
                return cancelled
            flags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            with tempfile.TemporaryFile() as stdin, tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
                stdin.write(prompt.encode('utf-8'))
                stdin.seek(0)
                child_env = _codex_child_env(profile, workdir, codex_home_dir)
                if profile == 'nvidia':
                    child_env['NEXUS_CODEX_PID_FILE'] = str(pid_path)
                with launch(subprocess.Popen,
                    args, cwd=workdir, stdin=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    env=child_env, creationflags=flags, start_new_session=os.name != 'nt',
                ) as child:
                    reader_errors = []

                    def drain(stream, sink, parse_events=False):
                        for line in iter(stream.readline, b''):
                            sink.write(line)
                            if parse_events:
                                try:
                                    event = json.loads(line.decode('utf-8', errors='replace'))
                                except ValueError:
                                    continue
                                payload = _codex_event_for_trace(event)
                                if payload is not None:
                                    try:
                                        event_callback(payload)
                                    except Exception as exc:
                                        reader_errors.append(redact_secrets(str(exc))[:500])

                    stdout_reader = threading.Thread(
                        target=drain, args=(child.stdout, stdout, event_callback is not None), daemon=True
                    )
                    stderr_reader = threading.Thread(target=drain, args=(child.stderr, stderr), daemon=True)
                    stdout_reader.start()
                    stderr_reader.start()
                    deadline = time.monotonic() + float(timeout)
                    was_timeout = False
                    while child.poll() is None:
                        if (cancel_event is not None and cancel_event.is_set()) or time.monotonic() >= deadline:
                            _stop_codex_process(child, pid_path if profile == 'nvidia' else None)
                            if cancel_event is not None and cancel_event.is_set():
                                was_cancelled = True
                            else:
                                was_timeout = True
                            break
                        if cancel_event is not None:
                            cancel_event.wait(min(0.1, max(0, deadline - time.monotonic())))
                        else:
                            time.sleep(0.1)
                    stdout_reader.join(timeout=5)
                    stderr_reader.join(timeout=5)
                    stdout.seek(0)
                    stderr.seek(0)
                    proc = subprocess.CompletedProcess(args, child.returncode, stdout.read(), stderr.read())
                    trace_errors = reader_errors
                    if was_timeout:
                        raise subprocess.TimeoutExpired(args, timeout)
        else:
            proc = launch(runner,
                args,
                input=prompt.encode('utf-8'),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=str(workdir),
                timeout=timeout,
                check=False,
                shell=False,
                env=_codex_child_env(profile, workdir, codex_home_dir),
            )
            trace_errors = _emit_codex_events(proc.stdout or b'', event_callback)
        final_text, found_session, errors = _extract_codex_output(proc.stdout or b'', out_path)
        effective = codex_stdout_telemetry(proc.stdout or b'') if profile == 'nvidia' else {}
        if profile == 'nvidia' and found_session:
            effective.update({k: v for k, v in codex_session_telemetry(found_session).items() if v is not None})
        if profile == 'nvidia':
            effective['tool_call_limit'] = 'LIMIT_NOT_ENFORCED'
        stderr_text = redact_secrets((proc.stderr or b'').decode('utf-8', errors='replace').strip())
        trace_error = '; '.join(trace_errors[:3]) if trace_errors else None
        if was_cancelled:
            return {
                **cancelled,
                'response': final_text,
                'session_id': found_session,
                'trace_error': trace_error,
                'effective_telemetry': effective,
            }
        if proc.returncode != 0 or not final_text:
            err_msg = redact_secrets('; '.join(errors) or stderr_text or f'Codex CLI exit code {proc.returncode}')
            return {
                'ok': False,
                'response': final_text,
                'session_id': found_session,
                'error': err_msg[:1500],
                'execution_started': bool(trace_errors) or _codex_execution_started(proc.stdout or b''),
                'trace_error': trace_error,
                'effective_telemetry': effective,
            }
        return {
            'ok': True,
            'response': final_text,
            'session_id': found_session,
            'error': None,
            'trace_error': trace_error,
            'effective_telemetry': effective,
        }


_QUOTA_RE = re.compile(
    r'(insufficient[_\s-]*quota|quota[_\s-]*(exceeded|exhausted)|exceeded your current quota|'
    r'usage[_\s-]*limit|out of (usage|credits)|no credits left|credit balance depleted)',
    re.IGNORECASE,
)


def is_codex_quota_error(error_text):
    return bool(error_text and _QUOTA_RE.search(str(error_text)))


def is_codex_unavailable_error(error_text):
    """Recognize executor availability errors, not arbitrary task failures."""
    return is_codex_quota_error(error_text) or bool(re.search(
        r'(?i)\b(?:not logged in|authentication required|login required|'
        r'not authenticated|invalid api key|service unavailable|'
        r'connection refused|network is unreachable|model not available|'
        r'rate limit exceeded|(?:http|status(?: code)?)\s*[:=]?\s*(?:401|403|429|502|503|504))\b',
        str(error_text or '')))


ROLE_BRIEFS = {
    'COORDONATOR': 'Strategul și autoritatea centrală Project Control pentru proiectul NAZERA. Primește rapoartele de la NEXUS, decide pașii următori, emite misiuni JSON și acceptă/respinge rezultatele.',
    'KNOWLEDGE': 'Responsabil de referințe, documentație și trasabilitatea dovezilor. Nu schimbi politica proiectului.',
    'WORKER_GPT_I': 'Implementator tehnic principal (cod, patch-uri, teste). Execută exclusiv mandatul primit și livrează în GitHub autorizat, cu commit și căi.',
    'WORKER_GPT_II': 'Implementator tehnic secundar și documentație (specificații, rapoarte, cod auxiliar). Execută exclusiv mandatul primit și livrează în GitHub autorizat, cu commit și căi.',
    'SECURITY': 'Auditor independent de securitate și conformitate contractuală. Verifică riscuri, limite și dovezi fără a modifica repository-ul decât la mandat explicit.',
    'ARHITECT_I': 'Arhitect principal — proiectare tehnică, specificații și contracte de integrare.',
    'ARHITECT_II': 'Arhitect de calificare și review independent — evaluează implementările față de cerințe și identifică deficiențe.',
    'DESIGNER': 'Designer UI/UX — arhitectură vizuală, layout și specificații de interfață.',
    'OLLAMA_LOCAL': 'Identitate istorică/runtime intern Ornith; nu este executant independent.',
    'NEMOTRON': 'Executant retras; identitate conservată exclusiv pentru istoricul misiunilor.',
    'OPENCODE': 'Prima rezervă Codex, în limitele autorizării locale OpenCode.',
    'ORNITH': 'Ultima rezervă locală după OpenCode.',
}


def generate_continuity_snapshot(store, desk=None, role=None):
    """Build deterministic continuity/role-brief snapshot (Markdown) for Coordinator or worker roles."""
    cont_dir = Path(store.root) / 'continuity'
    cont_dir.mkdir(parents=True, exist_ok=True)
    missions = store.list_missions(include_local_chat=False)
    role_key = str(role or 'GLOBAL').strip().upper()

    with store._lock:
        arts = [
            dict(r)
            for r in store.db.execute(
                'SELECT artifact_id, mission_id, name, size_bytes, sha256, source_agent, transfer_status '
                'FROM artifacts ORDER BY created DESC LIMIT 20'
            ).fetchall()
        ]

    lines = [
        f'# NEXUS Brief & Continuity — {role_key}',
        f'Generat: {time.strftime("%Y-%m-%d %H:%M:%S")}',
        '',
    ]

    if role_key in ('GLOBAL', 'COORDONATOR'):
        counts = {}
        for m in missions:
            st = m.get('state', 'UNKNOWN')
            counts[st] = counts.get(st, 0) + 1
        summary_parts = [f'{k}={v}' for k, v in sorted(counts.items())]
        lines.extend([
            '## 1. Overall Proiect & Echipă (cine e, la ce lucrează)',
            f'Total misiuni înregistrate: {len(missions)} ({", ".join(summary_parts) or "niciuna"})',
            '',
        ])
        for ag_key, ag_desc in ROLE_BRIEFS.items():
            if ag_key == 'COORDONATOR':
                continue
            ag_missions = [m for m in missions if (m.get('actual_executor') or m.get('agent') or '').upper() == ag_key]
            if ag_missions:
                latest = ag_missions[0]
                p_head = (latest.get('prompt') or '').replace('\n', ' ').strip()[:110]
                lines.append(f'- **{ag_key}** ({ag_desc})')
                lines.append(f'  - Ultima misiune: **{latest.get("id")}** [`{latest.get("state")}`] — {p_head}')
            else:
                lines.append(f'- **{ag_key}** ({ag_desc}) — fără misiuni încă.')

        pending_or_active = [
            m for m in missions
            if m.get('state') in ('APPROVED', 'DISPATCHED', 'RUNNING', 'VALIDATING', 'RESULT_READY', 'BLOCKED', 'FAILED', 'UNCERTAIN')
        ]
        recent_reported = [m for m in missions if m.get('state') == 'REPORTED'][:8]
        lines.extend(['', '## 2. Misiuni active / neterminate și ultimele raportate'])
        if not pending_or_active and not recent_reported:
            lines.append('Nicio misiune înregistrată.')
        for m in pending_or_active + recent_reported:
            mid = m.get('id', '')
            ag = m.get('actual_executor') or m.get('agent', '')
            st = m.get('state', '')
            prompt_head = (m.get('prompt') or '').replace('\n', ' ').strip()[:130]
            lines.append(f'- **{mid}** ({ag}) — `{st}` | {prompt_head}')
            if m.get('error'):
                lines.append(f'  - Blocaj/Eroare: {(m.get("error") or "")[:220]}')

        lines.extend(['', '## 3. Artefacte recente (cu SHA-256)'])
        if not arts:
            lines.append('Niciun artefact înregistrat.')
        for a in arts[:15]:
            lines.append(
                f"- `{a['name']}` ({a['size_bytes']} B, {a['mission_id']}, {a['source_agent']}, {a['transfer_status']}) — SHA-256: `{a['sha256']}`"
            )

        lines.extend([
            '',
            '## 4. Cum lucrează COORDONATORUL (Protocol NEXUS)',
            'Preia starea echipei de mai sus și continuă coordonarea fără a repeta misiunile deja `REPORTED`.',
            '',
            COORDINATOR_PROTOCOL,
        ])
    else:
        brief = ROLE_BRIEFS.get(role_key, f'Agent specializat {role_key} în echipa NEXUS.')
        active_for_role = [
            m for m in missions
            if (m.get('agent') or '').upper() == role_key
            and m.get('state') in ('APPROVED', 'DISPATCHED', 'RUNNING', 'VALIDATING', 'RESULT_READY', 'BLOCKED', 'FAILED', 'UNCERTAIN')
        ]
        lines.extend([
            '## 1. Identitate & Rol',
            f'Ești **{role_key}**: {brief}',
            '',
            '## 2. Reguli de lucru în NEXUS',
            '- Execută exclusiv mandatul primit de la COORDONATOR prin NEXUS (fără comunicare directă către alți agenți).',
            '- Începe răspunsul cu ID-ul misiunii și încheie cu `STANDBY` după predare.',
            '- Livrările operaționale NAZERA se publică exclusiv în repository-ul GitHub autorizat, cu branch, commit și căi verificabile. Nu utiliza atașamente din chat, Google Drive sau Canvas drept livrare finală. Dacă publicarea sau accesul destinatarului nu poate fi confirmat, declară BLOCKED_ARTIFACT_DELIVERY. Nu acorda permisiuni suplimentare, nu face merge neautorizat. Patch-urile ZIP pentru dezvoltarea NEXUS, în afara fluxului operațional NAZERA, rămân permise cu aprobarea operatorului.',
            '- Nu inventa rezultate sau verificări neefectuate; dacă lipsește o resursă, declară `BLOCKED`.',
            '',
            '## 3. Mandat activ / blocat curent',
        ])
        if active_for_role:
            for m in active_for_role[:5]:
                prompt_head = (m.get('prompt') or '').replace('\n', ' ').strip()[:180]
                lines.append(f'- **{m.get("id")}** — `{m.get("state")}` | {prompt_head}')
                if m.get('error'):
                    lines.append(f'  - Blocaj/Eroare: {(m.get("error") or "")[:240]}')
        else:
            lines.extend([
                'Nu există acum un mandat activ pentru rolul tău. Nu rămâne în STANDBY fără să comunici:',
                '- Verifică mesajele și conversațiile NEXUS disponibile pentru rolul tău, inclusiv instrucțiunile noi ale COORDONATORULUI și răspunsurile la predările anterioare.',
                '- Dacă nu găsești o misiune atribuită și autorizată, trimite COORDONATORULUI, prin canalul de chat/comunicare NEXUS disponibil, un mesaj scurt cu rolul tău, ce ai terminat, ce este blocat și solicitarea unei următoare misiuni concrete.',
                '- Dacă acel canal nu este disponibil, spune clar că nu poți contacta COORDONATORUL și indică ce canal sau acces lipsește; nu pretinde că ai trimis mesajul.',
                '- Nu inventa sarcini, nu te auto-atribui muncă și nu începe acțiuni care cer autorizare. Poți propune pași mici și utili, dar cere COORDONATORULUI să confirme/atribuie următoarea misiune.',
            ])

        lines.extend([
            '',
            '## 5. Continuitate și comunicare proactivă',
            '- La pornire sau după încheierea unei misiuni, consultă mai întâi conversațiile NEXUS și mesajele COORDONATORULUI accesibile rolului tău; evită să ceri din nou informații deja prezente în chat.',
            '- Păstrează comunicarea concisă și verificabilă: confirmă primirea, rezumă progresul, separă ce ai verificat de ce ți s-a raportat și formulează explicit blocajele.',
            '- Când nu există lucru atribuit, cere următorul mandat COORDONATORULUI prin chat-ul NEXUS. Nu considera lipsa unei misiuni drept permisiune de a modifica roadmapul sau de a schimba propriul rol.',
            '- După predare, rămâi disponibil și urmărește răspunsul COORDONATORULUI; dacă NEXUS nu poate livra/recepționa mesaje, raportează problema de comunicare în loc să simulezi un răspuns.',
        ])

        role_arts = [a for a in arts if (a.get('source_agent') or '').upper() == role_key][:3]
        if role_arts:
            lines.extend(['', '## 4. Ultimele tale artefacte'])
            for a in role_arts:
                lines.append(f"- `{a['name']}` ({a['mission_id']}) — SHA-256: `{a['sha256']}`")

    text = '\n'.join(lines) + '\n'
    template_role = 'COORDONATOR' if role_key in ('GLOBAL', 'COORDONATOR') else role_key
    prompt_file = Path(__file__).resolve().parent / 'config' / 'continuity_prompts' / f'{template_role}.txt'
    if prompt_file.is_file():
        try:
            prompt_body = prompt_file.read_text(encoding='utf-8').strip()
            if prompt_body:
                text = (
                    text
                    + f'\n## Prompt oficial de continuitate ({template_role})\n'
                    + prompt_body
                    + '\n'
                )
        except Exception:
            pass
    text += '\n## Politica operațională curentă (precedență față de șabloanele istorice)\n' + GITHUB_DELIVERY_RULE + '\n'
    target_path = cont_dir / f'CONTINUITY_{role_key}.md'
    target_path.write_text(text, encoding='utf-8')
    if role_key != 'GLOBAL':
        (cont_dir / 'CONTINUITY_GLOBAL.md').write_text(text, encoding='utf-8') if not (cont_dir / 'CONTINUITY_GLOBAL.md').exists() else None
    return target_path, text


def coordinator_receipt(store, extracted, result):
    """Describe the received decision without turning references into new work."""
    decision = dict(extracted.get('decision') or {})
    pending_ids = decision.get('pending_ids', [])
    records = [(mid, store.get(mid)) for mid in pending_ids]
    missing = [mid for mid, record in records if record is None]
    existing = [{'id': mid, 'state': record['state']}
                for mid, record in records if record is not None]
    parsed = len(extracted.get('missions', []))
    added = result.get('added', [])
    skipped = result.get('skipped', [])
    outcome = decision.get('outcome', 'NO_NEW_MISSIONS')
    blocked_executor = decision.get('blocked_executor')
    if isinstance(blocked_executor, dict) and not parsed and outcome == 'UNCERTAIN':
        outcome = 'BLOCKED'
    if parsed:
        if outcome != 'UNCERTAIN':
            outcome = 'MISSIONS_RECEIVED' if added else 'ALREADY_REGISTERED'
        message = f'{len(added)} noi · {len(skipped)} existente'
        if outcome == 'UNCERTAIN':
            message += ' · decizie contradictorie'
    elif outcome == 'REPLY_RECEIVED':
        message = 'Răspuns primit · conversație fără mandat nou'
    elif outcome == 'ROADMAP_COMPLET':
        message = 'Coordonator: finalizare explicită a roadmapului'
    elif outcome == 'BLOCKED':
        message = ('BLOCKED_EXECUTOR · niciun executant autorizat disponibil'
                   if blocked_executor else 'Coordonator: blocat · verifică motivul')
    elif outcome == 'RESUME_EXISTING_WORK':
        message = 'Reluare: nicio misiune nouă'
    elif outcome == 'UNCERTAIN':
        message = 'Decizie incertă · verificare necesară'
    elif outcome in ('WAITING', 'STANDBY'):
        message = 'Coordonator: așteptare · 0 misiuni noi'
    else:
        message = 'Mesaj recepționat · 0 misiuni noi'
    if missing:
        message += ' · lipsesc din registru: ' + ', '.join(missing)
    elif existing:
        message += ' · în registru: ' + ', '.join(r['id'] for r in existing)
    receipt = {'outcome': outcome, 'status': 'BLOCKED_EXECUTOR' if blocked_executor else decision.get('status', ''),
               'reason': decision.get('reason', ''), 'pending_existing': existing,
               'pending_missing': missing, 'blocker': decision.get('blocker'),
               'next_mission': decision.get('next_mission'), 'message': message}
    if blocked_executor:
        receipt['blocked_executor'] = blocked_executor
    return receipt


class AutopilotController:
    """Autonomous loop: runs Codex CLI missions with Coordinator-specified model/reasoning and prepares reports."""

    def __init__(
        self,
        store,
        on_status=None,
        on_change=None,
        codex_runner=run_codex_mission,
        local_agent_runner=run_ollama_local_agent,
        codex_cooldown_seconds=1800,
        available_tools=None,
        aml_controller=None,
        background=True,
    ):
        self.store = store
        self.on_status = on_status or (lambda msg: None)
        self.on_change = on_change or (lambda: None)
        self.codex_runner = codex_runner
        self.local_agent_runner = local_agent_runner
        self.codex_cooldown_seconds = int(codex_cooldown_seconds)
        self.available_tools = available_tools
        self.aml_controller = aml_controller
        self._background = background
        try:
            self.quota = json.loads(self.store.get_setting('codex_limits_v1') or '{}')
            self.codex_blocked_until = float(self.quota.get('until',0))
        except (ValueError,TypeError,AttributeError):
            self.quota, self.codex_blocked_until = {}, 0
        self.independent_limits = False
        self._limits_guard = threading.Lock()
        self._next_limits = 0
        self.codex_block_reason = 'Cotă Codex epuizată' if self.quota.get('limited') else ''
        from nexus_executor_resources import ResourceRegistry
        self.resource_registry = ResourceRegistry(self.store)
        self.enabled = False
        self.roadmap_completed = False
        self.status_text = 'Oprit'
        self.last_decision = 'Oprit'
        self.pending_report = None  # {'id': str, 'text': str, 'mission_ids': list[str]}
        self.pending_report_ts = 0.0
        self._report_observation = None
        self.report_load_error = ''
        try:
            saved_rep = self.store.get_setting('pending_report_json', None)
            if saved_rep:
                rep_obj = json.loads(saved_rep)
                if (not isinstance(rep_obj, dict) or not isinstance(rep_obj.get('id'), str)
                        or not rep_obj['id'] or not isinstance(rep_obj.get('text'), str)
                        or not rep_obj['text'].strip() or not isinstance(rep_obj.get('mission_ids'), list)
                        or not all(isinstance(mid, str) and mid for mid in rep_obj['mission_ids'])
                        or not isinstance(rep_obj.get('result_versions', {}), dict)):
                    raise ValueError('invalid pending report')
                self.pending_report_ts = float(rep_obj.get('ts') or time.time())
                self.pending_report = rep_obj
        except (ValueError, TypeError, OverflowError, sqlite3.Error):
            self.report_load_error = 'Raport în curs ilizibil. Am oprit Autopilotul și am păstrat registrul. Este necesară verificarea operatorului.'
            self.status_text = self.last_decision = self.report_load_error
        self.empty_nudge_count = 0
        self.max_empty_nudges = 1
        self._lock = threading.Lock()
        self._step_cancel = None
        self._step_claim = None
        self._local_mission_controls: dict[str, dict[str, Any]] = {}
        self._stop_ev = threading.Event()
        self._thread = None

    def _active_local_control(self, mission_id: str, attempt_id: str | None):
        mission = self.store.get(mission_id)
        if (
            not mission
            or mission.get("state") not in ("DISPATCHED", "RUNNING")
            or (mission.get("actual_executor") or mission.get("agent")) not in ("OLLAMA_LOCAL", "NEMOTRON", "OPENCODE", "ANTIGRAVITY")
            or (attempt_id and mission.get("attempt_id") != attempt_id)
        ):
            return None
        with self._lock:
            control = self._local_mission_controls.get(mission_id)
            if not control or control.get("attempt_id") != mission.get("attempt_id"):
                return None
            return control

    def local_mission_control_snapshot(self, mission_id: str) -> dict[str, Any]:
        with self._lock:
            control = self._local_mission_controls.get(mission_id)
            if not control:
                return {"active": False, "paused": False, "stop_requested": False, "attempt_id": ""}
            return {
                "active": True,
                "paused": control["pause_event"].is_set(),
                "stop_requested": control["cancel_event"].is_set(),
                "attempt_id": control["attempt_id"],
                "started_at": control["started_at"],
                "supports_pause": bool(control.get("supports_pause", True)),
                "supports_intervention": bool(control.get("supports_intervention", True)),
                "supports_stop": bool(control.get("supports_stop", True)),
            }

    def pause_local_mission(self, mission_id: str, attempt_id: str) -> dict[str, Any]:
        control = self._active_local_control(mission_id, attempt_id)
        if control is None:
            return {"ok": False, "status": "STALE", "message": "Execuția locală nu mai este activă; nicio modificare."}
        if not control.get("supports_pause", True):
            return {"ok": False, "status": "UNSUPPORTED", "message": "CLI-ul Nemotron nu expune pauză sigură la punct intermediar."}
        with self._lock:
            if self._local_mission_controls.get(mission_id) is not control:
                return {"ok": False, "status": "STALE", "message": "Execuția locală s-a încheiat; nicio modificare."}
            # AGY terminal pause must be durable before its volatile signal.
            # The same store lock serializes the final result promotion.
            if control.get("executor") == "ANTIGRAVITY":
                with self.store._lock:
                    row = self.store.get(mission_id)
                    if (not row or row['attempt_id'] != control['attempt_id']
                            or row['state'] not in ('DISPATCHED','RUNNING')):
                        return {"ok": False, "status": "STALE", "message": "Execuția locală s-a încheiat."}
                    self.store.log(mission_id, "LOCAL_MISSION_PAUSE_REQUESTED", control['attempt_id'])
                    control["pause_event"].set()
                    control["cancel_event"].set()
            else:
                control["pause_event"].set()
                if control.get("terminal_pause"):
                    control["cancel_event"].set()
        if control.get("executor") != "ANTIGRAVITY":
            self.store.log(mission_id, "LOCAL_MISSION_PAUSE_REQUESTED", attempt_id)
        if control.get("terminal_pause"):
            if control.get("executor") == "ANTIGRAVITY":
                return {"ok": True, "status": "PAUSE_REQUESTED", "message": "Antigravity: oprire solicitată; efectele necesită reconciliere."}
            return {"ok": True, "status": "PAUSE_REQUESTED", "message": "OpenCode: oprire sigură solicitată; dovezile se păstrează. Reluarea necesită reconciliere."}
        return {"ok": True, "status": "PAUSE_REQUESTED", "message": "Pauza va fi aplicată la următorul punct sigur."}

    def continue_local_mission(self, mission_id: str, attempt_id: str) -> dict[str, Any]:
        control = self._active_local_control(mission_id, attempt_id)
        if control is None:
            return {"ok": False, "status": "STALE", "message": "Execuția locală nu mai este activă; nicio modificare."}
        if control.get("terminal_pause"):
            if control.get("executor") == "ANTIGRAVITY":
                return {"ok": False, "status": "UNSUPPORTED", "message": "Antigravity nu reia automat o încercare oprită; Coordonatorul reconciliază efectele."}
            return {"ok": False, "status": "UNSUPPORTED", "message": "OpenCode nu reia automat o încercare oprită; Coordonatorul reconciliază efectele."}
        if not control.get("supports_pause", True):
            return {"ok": False, "status": "UNSUPPORTED", "message": "CLI-ul Nemotron nu expune pauză sigură la punct intermediar."}
        with self._lock:
            if self._local_mission_controls.get(mission_id) is not control:
                return {"ok": False, "status": "STALE", "message": "Execuția locală s-a încheiat; nicio modificare."}
            control["pause_event"].clear()
        self.store.log(mission_id, "LOCAL_MISSION_CONTINUE_REQUESTED", attempt_id)
        return {"ok": True, "status": "CONTINUE_REQUESTED", "message": "Execuția locală continuă cu progresul confirmat păstrat."}

    def stop_local_mission(self, mission_id: str, attempt_id: str) -> dict[str, Any]:
        control = self._active_local_control(mission_id, attempt_id)
        if control is None:
            return {"ok": False, "status": "STALE", "message": "Execuția locală nu mai este activă; nicio modificare."}
        if not control.get("supports_stop", True):
            return {"ok": False, "status": "UNSUPPORTED", "message": "Oprirea individuală nu este disponibilă pentru această execuție."}
        with self._lock:
            if self._local_mission_controls.get(mission_id) is not control:
                return {"ok": False, "status": "STALE", "message": "Execuția locală s-a încheiat; nicio modificare."}
            if control.get("executor") == "ANTIGRAVITY":
                with self.store._lock:
                    row = self.store.get(mission_id)
                    if (not row or row['attempt_id'] != control['attempt_id']
                            or row['state'] not in ('DISPATCHED','RUNNING')):
                        return {"ok": False, "status": "STALE", "message": "Execuția locală s-a încheiat."}
                    self.store.log(mission_id, "LOCAL_MISSION_STOP_REQUESTED", control['attempt_id'])
                    control["cancel_event"].set()
            else:
                control["cancel_event"].set()
        if control.get("executor") != "ANTIGRAVITY":
            self.store.log(mission_id, "LOCAL_MISSION_STOP_REQUESTED", attempt_id)
        return {"ok": True, "status": "STOP_REQUESTED", "message": "Oprire solicitată la următorul punct sigur; confirmarea efectelor rămâne în așteptare."}

    def queue_local_intervention(self, mission_id: str, attempt_id: str, text: str) -> dict[str, Any]:
        control = self._active_local_control(mission_id, attempt_id)
        if control is None:
            return {"ok": False, "status": "STALE", "message": "Execuția locală nu mai este activă; intervenția nu a fost trimisă."}
        if not control.get("supports_intervention", True):
            return {"ok": False, "status": "UNSUPPORTED", "message": "CLI-ul Nemotron nu acceptă intervenții în timpul execuției."}
        with self._lock:
            if (self._local_mission_controls.get(mission_id) is not control
                    or control.get("attempt_id") != attempt_id or len(control["interventions"]) >= 10):
                return {"ok": False, "status": "LIMIT", "message": "Intervenția nu a fost pusă în coadă; limita sau execuția s-a schimbat."}
            control["interventions"].append(text)
        self.store.log(mission_id, "LOCAL_MISSION_INTERVENTION_QUEUED", attempt_id)
        return {"ok": True, "status": "QUEUED", "message": "Intervenția va ajunge la executant la următorul punct sigur; mandatul și permisiunile rămân neschimbate."}

    def _take_local_interventions(self, mission_id: str, attempt_id: str) -> list[str]:
        with self._lock:
            control = self._local_mission_controls.get(mission_id)
            if not control or control.get("attempt_id") != attempt_id:
                return []
            messages = list(control["interventions"])
            control["interventions"].clear()
            return messages

    def _finish_local_mission_control(self, mission_id: str, control: dict[str, Any]) -> None:
        with self._lock:
            if self._local_mission_controls.get(mission_id) is not control:
                return
            undelivered = list(control["interventions"])
            control["interventions"].clear()
            self._local_mission_controls.pop(mission_id, None)
        for message in undelivered:
            self.store.add_chat_msg(mission_id, "operator_undelivered", message)
            self.store.log(mission_id, "LOCAL_MISSION_INTERVENTION_NOT_DELIVERED", control["attempt_id"])
        if undelivered:
            self.on_change()

    def _quota_update(
        self,
        limited,
        windows=None,
        *,
        observed_from=None,
        executor='CODEX_1',
        account_id='',
        identity_verified=False,
        profile_rev=None,
        observation=None,
    ):
        if executor not in ('CODEX_1', 'CODEX_2'):
            raise ValueError('Executor Codex invalid')
        with self._lock:
            now = time.time()
            reg = getattr(self, 'resource_registry', None)
            if observation is not None:
                obs = observation
            else:
                from nexus_quota import CodexQuotaObservation, CodexWindow
                parsed_wins = []
                for dur_s, pair in sorted((windows or {}).items()):
                    dur = int(dur_s)
                    left, reset = pair[0], pair[1]
                    st = 'EXHAUSTED' if not left else 'OBSERVED'
                    parsed_wins.append(CodexWindow(
                        duration_min=dur,
                        used_pct=int(100 - left) if type(left) in (int, float) else None,
                        remaining_pct=left,
                        reset_at=float(reset) if reset is not None else None,
                        state=st,
                    ))
                obs = CodexQuotaObservation(
                    ok=bool(parsed_wins),
                    reason='LIMIT_REACHED' if limited else ('CHECKED' if parsed_wins else 'INCOMPLETE'),
                    observed_at=now,
                    account_id=str(account_id or ''),
                    identity_verified=bool(identity_verified and account_id),
                    limit_id='codex',
                    windows=tuple(parsed_wins),
                )
            if executor == 'CODEX_1' and observed_from is not None and (
                    self.quota.get('at', 0) > observed_from or
                    (not limited and not self.quota.get('limited') and self.codex_blocked_until > now)):
                return False
            if reg is not None:
                try:
                    accepted = reg.record_codex_observation(executor, obs, profile_rev=profile_rev, now=now)
                except Exception:
                    accepted = False
                if not accepted:
                    return False
                shared = reg.is_codex_shared_quota()
                touches_legacy = (executor == 'CODEX_1') or shared
                until = reg.codex_blocked_until(executor, now) if (limited or getattr(obs, 'windows', ())) else 0.0
            else:
                touches_legacy = (executor == 'CODEX_1')
                until = max((reset or now + self.codex_cooldown_seconds
                             for left, reset in (windows or {}).values() if not left),
                            default=now + self.codex_cooldown_seconds) if limited else 0.0
            if not until and limited:
                until = max((reset or now + self.codex_cooldown_seconds
                             for left, reset in (windows or {}).values() if not left),
                            default=now + self.codex_cooldown_seconds)
            if touches_legacy:
                self.codex_blocked_until = until
                self.codex_block_reason = 'Cotă Codex epuizată' if limited else ''
                # Quota is local telemetry, not a standalone Coordinator message.
                state = dict(limited=bool(limited), windows=windows or {}, at=now, until=until)
                self.store.set_setting('codex_limits_v1', json.dumps(state))
                self.quota = state
            return True

    def limits_due(self):
        from nexus_antigravity_executor import limits_due as agy_limits_due
        return not self._limits_guard.locked() and (time.monotonic() >= self._next_limits or agy_limits_due(self))

    def _check_limits(self):
        if not self._limits_guard.acquire(False):
            return
        try:
            from nexus_antigravity_executor import enabled as agy_enabled, refresh_limits as refresh_agy_limits
            if not agy_enabled(self.store) or time.monotonic() >= self._next_limits:
                self._refresh_limits()
            refresh_agy_limits(self)
        finally:
            self._limits_guard.release()

    def _refresh_limits(self):
        reg = getattr(self, 'resource_registry', None)
        if reg is not None:
            reg.sync_codex_profiles_from_store(self.store)
            try:
                reg.sync_opencode_from_store(self.store)
            except Exception as exc:
                self.store.log(None, "TELEMETRY_SYNC_ERROR", type(exc).__name__)
        c1_blocked = (reg.codex_blocked_until('CODEX_1') if reg is not None else self.codex_blocked_until)
        c1_prof = reg.codex_profile('CODEX_1') if reg is not None else {'configured': True, 'profile_dir': ''}
        c2_prof = reg.codex_profile('CODEX_2') if reg is not None else {'configured': False, 'profile_dir': ''}
        same_dir = (
            str(c1_prof.get('profile_dir') or '').strip() == str(c2_prof.get('profile_dir') or '').strip()
            and bool(str(c1_prof.get('profile_dir') or '').strip() or not c2_prof.get('profile_dir'))
        )
        c2_distinct_check = bool(c2_prof.get('configured')) and not (
            (reg is not None and reg.codex_profile('CODEX_1').get('identity_verified') and c2_prof.get('identity_verified') and reg.is_codex_shared_quota())
            or same_dir
        )
        c2_blocked = reg.codex_blocked_until('CODEX_2') if (reg is not None and c2_prof.get('configured')) else 0.0
        if c1_blocked > time.time() and (not c2_distinct_check or c2_blocked > time.time()):
            min_rem = min(b for b in (c1_blocked, c2_blocked) if b > time.time())
            self._next_limits = time.monotonic() + min(300, max(1, min_rem - time.time()))
            return
        if self.independent_limits and self.codex_runner is run_codex_mission and time.monotonic() >= self._next_limits:
            started = time.time()
            self._next_limits = time.monotonic() + 300
            try:
                import nexus_quota as _nq
                exe = find_codex()
                next_interval = 300.0
                for cx in ('CODEX_1', 'CODEX_2'):
                    if cx == 'CODEX_1' and CODEX_1_PERMANENTLY_BLOCKED:
                        continue
                    prof = reg.codex_profile(cx) if reg is not None else {'configured': cx == 'CODEX_1', 'profile_dir': '', 'profile_rev': 1}
                    if not prof.get('configured'):
                        continue
                    if cx == 'CODEX_2' and not c2_distinct_check:
                        continue
                    if cx == 'CODEX_1' and c1_blocked > time.time():
                        continue
                    if cx == 'CODEX_2' and c2_blocked > time.time():
                        continue
                    prof_dir = str(prof.get('profile_dir') or '') or None
                    prof_rev = int(prof.get('profile_rev') or 0) or None
                    obs = None
                    windows = {}
                    # Respect test monkeypatches on nexus_quota.read_limits cleanly
                    if getattr(_nq.read_limits, '__module__', '') != 'nexus_quota':
                        windows = _nq.read_limits(exe) if exe else {}
                    elif exe:
                        obs = _nq.read_codex_quota(exe, profile_dir=prof_dir, now=time.time())
                        if obs.ok and obs.limit_id in ('', 'codex'):
                            for w in obs.windows:
                                if w.state in ('OBSERVED', 'EXHAUSTED') and w.remaining_pct is not None:
                                    windows[str(w.duration_min)] = [w.remaining_pct, w.reset_at]
                    if cx == 'CODEX_1' and self.quota.get('at', 0) > started:
                        continue
                    any_zero = any(left == 0 for left, _reset in windows.values())
                    if any_zero or len(windows) == 2 or (obs is not None and not obs.ok):
                        self._quota_update(
                            any_zero, windows, observed_from=started, executor=cx,
                            account_id=obs.account_id if obs is not None else '',
                            identity_verified=obs.identity_verified if obs is not None else False,
                            profile_rev=prof_rev, observation=obs,
                        )
                        if windows:
                            next_interval = min(next_interval, 60.0 if any_zero else 300.0)
                            resets = [reset for _, reset in windows.values() if reset]
                            if resets:
                                next_interval = min(next_interval, max(2.0, min(resets) - time.time() + 1.0))
                self._next_limits = time.monotonic() + next_interval
            except Exception as exc:
                self.store.log(None, 'CODEX_LIMITS_UNKNOWN', type(exc).__name__)
    def quota_label(self):
        q = self.quota
        if time.time() - q.get('at',0) > 660:
            return 'Se verifică limitele…' if not q and not self._next_limits else 'Cotă neactualizată · reverificare automată'
        parts = []
        for key, label in [('300', '5 h'), ('10080', '7 zile')]:
            if key not in q.get('windows', {}):
                continue
            left, reset = q['windows'][key]
            if reset and reset <= time.time():
                parts.append(label + ' · aștept actualizarea cotei')
                continue
            when = time.strftime('%d.%m.%Y %H:%M:%S %z', time.localtime(reset)) if reset else 'necunoscută'
            parts.append(f'{label} · {left}% rămas · resetare {when}')
        return ' | '.join(parts) or ('Cotă epuizată' if q.get('limited') else 'Execuție reușită')

    def reset_codex_block(self):
        with self._lock:
            self.codex_blocked_until = 0.0
            self.codex_block_reason = ''
            self._next_limits = 0
            self.quota['until'] = 0
            self.store.set_setting('codex_limits_v1', json.dumps(self.quota))
        self.store.log(None, 'CODEX_UNBLOCKED', 'Blocaj Codex resetat manual')
        self._set_status('Blocaj Codex resetat.')
        self.on_change()

    def set_enabled(self, flag):
        if flag and self.report_load_error:
            self._set_status(self.report_load_error)
            return
        # Finish a committed receipt before a restarted bridge can see
        # the pending delivery. Observation alone is never an ACK.
        pending = self.pending_report
        if flag and pending and self.store.get_setting('report_reply:' + pending['id']):
            self.ack_report(pending['id'])
        with self._lock:
            self.enabled = bool(flag)
            if self.enabled:
                self.empty_nudge_count = 0
                self.roadmap_completed = False
                self._started_at = time.time()
            elif self._step_cancel is not None:
                self._step_cancel.set()
            self.status_text = 'Autopilot ACTIV — aștept misiuni...' if self.enabled else 'Autopilot oprit'
            if self.enabled and self._background and (self._thread is None or not self._thread.is_alive()):
                self._stop_ev.clear()
                self._thread = threading.Thread(target=self._loop, daemon=True)
                self._thread.start()
        self.on_status(self.status_text)

    def stop(self):
        self._stop_ev.set()
        self.set_enabled(False)
        if self._thread is not None and self._thread is not threading.current_thread():
            self._thread.join()

    def _set_status(self, msg):
        with self._lock:
            changed = (msg != self.status_text)
            self.status_text = msg
            self.last_decision = msg
        if changed:
            self.on_status(msg)

    def _queue_report(self, report_id, text, mission_ids, *, result_versions=None):
        """Called with the controller lock held. Publish only after SQLite commits."""
        if self.pending_report is not None or self.report_load_error:
            return False
        stamp = time.time()
        if mission_ids and result_versions is not None:
            # Report local file verification separately from receipt and Git
            # publication. No claim that bytes reached the Coordinator.
            from nexus_ollama import private_conversation
            recovered_lines=[]
            for mid in mission_ids:
                row=self.store.get(mid)
                if not row or private_conversation(row) or not row.get('attempt_id') or not row.get('result_msg_id'):
                    continue
                try:
                    for art in self.store.recovered_artifacts(row,row['result_msg_id']):
                        recovered_lines.append(f"- {mid} / {row['attempt_id']} / {art['name']} / {art['artifact_id']} / "
                                               f"{art['size_bytes']} B / SHA-256 {art['sha256']}")
                except (OSError,ValueError,TypeError):
                    recovered_lines.append(f"- {mid}: verificarea locală a artefactelor recuperate este incompletă.")
            if recovered_lines:
                text+='\n\nArtefacte recuperate — bytes verificați local; transferul la Coordonator/Git nu este confirmat:\n'+'\n'.join(recovered_lines)
        report = {'id':report_id,'text':text,'mission_ids':mission_ids,'ts':stamp,
                  'authority_hash':self.store.get_setting('coordinator_last_hash','')}
        if result_versions is not None:
            report['result_versions'] = result_versions
        from nexus_operational_directives import outbound_allowed
        if not outbound_allowed(self.store,report):
            return False
        self.store.set_setting('pending_report_json', json.dumps(report, ensure_ascii=False))
        self.pending_report = report
        self.pending_report_ts = report['ts']
        return True

    def ack_report(self, report_id):
        if not report_id or not self.store.get_setting('report_reply:' + report_id):
            return False
        with self._lock:
            if not self.pending_report or self.pending_report['id'] != report_id:
                return bool(self.store.get_setting('confirmed_report:'+report_id)
                            or self.store.get_setting('deferred_report:'+report_id)
                            or report_id==self.store.get_setting('last_acknowledged_report'))
            self.store.mark_reported(
                self.pending_report['mission_ids'], report_id=report_id,
                result_versions=self.pending_report.get('result_versions'),
            )
            self.pending_report = None
            self.pending_report_ts = 0.0
        self.on_change()
        return True

    def defer_pending_report(self, report_id, reason, *, unsent_only=False):
        with self._lock:
            if not self.pending_report or self.pending_report['id'] != report_id:
                return bool(self.store.get_setting('deferred_report:' + report_id))
            # A committed reply must be acknowledged normally, not deferred.
            if self.store.get_setting('report_reply:' + report_id):
                return False
            if not self.store.defer_report(self.pending_report, reason, unsent_only=unsent_only):
                return False
            self.pending_report = None
            self.pending_report_ts = 0.0
        self._set_status(f'Raport {report_id} păstrat pentru verificare; monitorizez Coordonatorul.')
        self.on_change()
        return True

    def note_report_observation(self, report_id, stage):
        with self._lock:
            if self.pending_report and self.pending_report['id'] == report_id:
                self._report_observation = (report_id, time.time(), stage)

    def supervise_pending_report(self, now):
        with self._lock:
            report = dict(self.pending_report) if self.pending_report else None
            observation = self._report_observation
        if not report:
            return
        rid = report['id']
        if self.store.get_setting('report_reply:' + rid):
            self.ack_report(rid)
            return
        from nexus_operational_directives import outbound_allowed
        if not outbound_allowed(self.store,report):
            self.defer_pending_report(rid,'DIRECTIVE_QUIET: comunicare suspendată; mesaj conservat.')
            return
        from nexus_continuity_supervisor import explicit_standby
        if (rid.startswith('SYNC-') and not report.get('operator_requested')
                and not self.store.get_setting('delivery_intent:'+rid) and explicit_standby(self.store)):
            self.defer_pending_report(rid,'STANDBY: consultare automată conservată.')
            return
        if report.get('dialog_kind') in ('operational_status', 'executor_status'):
            from nexus_operational_requests import result_waiting
            if result_waiting(self.store):
                if self.defer_pending_report(rid, 'Prioritate raport de misiune.', unsent_only=True):
                    return
        # Old quota-only messages may remain on disk after an update. Never
        # send one that has not obtained its original delivery intent.
        if (rid.startswith('CODEX-QUOTA-') and not report.get('mission_ids')
                and not self.store.get_setting('delivery_intent:' + rid)):
            self.defer_pending_report(rid, 'Notificare cotă veche; înlocuită de informarea periodică.')
            return
        # A queued report may outlive deletion, reapproval, or a new result.
        # Never pass stale versions off as current coordinator input.
        versions = report.get('result_versions') or {}
        for mid in report.get('mission_ids') or []:
            mission = self.store.get(mid)
            if (not mission or mission_retired(self.store,mid) or mission.get('archived')
                    or mid not in versions or mission['updated'] != versions[mid]):
                self.defer_pending_report(rid, f'Rezultatul {mid} a fost șters sau modificat; raportul vechi rămâne neconfirmat.')
                return
        if report.get('recovery_only') and not self.store.get_setting('delivery_intent:' + rid):
            self.defer_pending_report(rid, 'Lipsește intenția inițială. Recuperare oprită fără trimitere.')
            return
        if report.get('review_target'):
            target = self.store.get(report['review_target'])
            if not target or mission_retired(self.store,target['id']) or _version(target) != report.get('review_revision'):
                self.defer_pending_report(rid, 'Ținta notificării nu mai corespunde versiunii autorizate.')
                return
        # Once a newer Coordinator decision (e.g. via GitHub or another turn) advances
        # coordinator_last_hash / authority_seq, this report's delivery_authority is permanently
        # stale and /api/coordinator/ingest will reject it with "Stale report authority".
        # Defer it immediately (without fake ACK) so ready results are never blocked for 2h.
        from nexus_operational_directives import read as _read_dir
        permit = _read_dir(self.store, 'delivery_authority:' + rid)
        if permit:
            current = _read_dir(self.store, 'coordinator_last_receipt')
            if (permit.get('seq') != current.get('authority_seq', 0)
                    or permit.get('hash') != self.store.get_setting('coordinator_last_hash', '')):
                self.defer_pending_report(rid, 'Autoritate expirată (decizie mai nouă aplicată); raport conservat, eliberez canalul.')
                return
        created = float(report.get('ts') or now)
        raw_intent = self.store.get_setting('delivery_intent:' + rid)
        try:
            intent = float(raw_intent or 0)
        except (ValueError, TypeError):
            intent = 0
        seen = max(created, intent)
        stage = ''
        if observation and observation[0] == rid:
            seen = max(seen, observation[1])
            stage = observation[2]
        # Never expire based on age alone while the browser confirms generation.
        # No heartbeat is uncertainty, not a completion signal.
        grace = 600 if stage == 'GENERATION_ACTIVE' or intent else 180
        absolute = bool(intent and now - max(created, intent) > 7500)
        if absolute or now - seen > grace:
            reason = 'Limită de observare raport; dovada livrării lipsește' if absolute else f'Raport fără progres observabil >{grace}s; păstrat, nu confirmat'
            self.defer_pending_report(rid, reason)

    def queue_priority_review(self):
        """Bounded, deterministic report scheduling. No new mandate or AML text.

        Can run while a local execution is active. Uses the same report channel,
        no extra privileges and no replay of a conserved report.
        """
        with self._lock, self.store._lock:
            if not self.enabled or self.pending_report is not None or self.report_load_error:
                return False
            issues = [m for state in ('UNCERTAIN','BLOCKED','FAILED')
                      for m in self.store.list_missions(state, include_local_chat=False)]
            priority = [m for m in issues if not self.store.report_held(m)
                        and visible_operational_issue(self.store,m)
                        and (m['state'] == 'UNCERTAIN' or review_requested(self.store,m))]
            priority.sort(key=lambda m:(not review_requested(self.store,m),m['updated'],m['id']))
            if priority:
                # Preserve the report's evidence and exact revision; never turn a
                # diagnosis into a completion claim. Existing structured reply policy applies.
                from nexus_ollama import format_raw_report
                ready = priority[:16]
                active = [m for state in ACTIVE_STATES for m in self.store.list_missions(state, include_local_chat=False)]
                text = ('ATENȚIE: raport prioritar de incident. UNCERTAIN = rezultat nevalidat; '
                        'nu retransmite automat o încercare incertă. Verifică și decide explicit.\n\n' + format_raw_report(ready))
                if active:
                    text += '\n\nMisiuni încă nefinalizate (nu le retransmite):\n' + '\n'.join(f"- {m['id']} / {m['agent']} / {m['state']}" for m in active)
                versions = {m['id']:m['updated'] for m in ready}
                rid = 'REP-'+uuid.uuid4().hex
                if not self._queue_report(rid,text,list(versions),result_versions=versions):
                    return False
                self.store.log(None,'PRIORITY_REVIEW_QUEUED',f'{rid}: {len(ready)} incidente; rezultat nevalidat.')
            else:
                # A held report is never reopened or acknowledged by a new reply.
                # Only a separate, explicitly authorized metadata-only notice is allowed.
                from nexus_operational_directives import outbound_allowed
                if not outbound_allowed(self.store):
                    return False
                row = next((m for m in issues if pending_review_notice(self.store,m)),None)
                if row is None:
                    return False
                rid = 'REVIEW-'+uuid.uuid4().hex
                mid = row['id']
                text = (f'Notificare de verificare autorizată de operator: {mid} / {row["agent"]} / {row["state"]}. '
                        'Raportul anterior este păstrat; livrarea sau rezultatul nu sunt confirmate. '
                        'Nu retransmite și nu executa din nou misiunea. Solicită numai o decizie documentară de verificare. '
                        'Răspunde explicit cu JSON de decizie și missions: [].')
                report = {'id':rid,'text':text,'mission_ids':[],'ts':time.time(),
                          'review_target':mid,'review_revision':_version(row)}
                # Commit the notice and dedup marker together; restart cannot resend
                # the same authorization as a different notice.
                with self.store.db:
                    self.store.db.executemany('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                        [('pending_report_json',json.dumps(report,ensure_ascii=False)),(NOTICE_QUEUED_PREFIX+mid,json.dumps(_version(row)))])
                    self.store.db.execute('INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
                        (time.time(),mid,'REVIEW_NOTICE_QUEUED',rid))
                self.pending_report = report
                self.pending_report_ts = report['ts']
        self.on_change()
        return True

    def step_once(self):
        """Execute at most one step, even when requested by concurrent callers."""
        with self._lock:
            if not self.enabled or self._step_cancel is not None or self.report_load_error:
                return
            cancel_event = self._step_cancel = threading.Event()
        try:
            if not self.independent_limits:
                self._check_limits()
            if not cancel_event.is_set():
                try:
                    from nexus_github_missions import poll_github_missions
                    poll_github_missions(self)
                except Exception:
                    pass
                self._run_step(cancel_event)
        except Exception as exc:
            # A local step can fail between claiming a mission and entering the
            # executor. Isolate only this attempt, without erasing any evidence.
            if self._step_claim:
                mid, attempt = self._step_claim
                self._recover_interrupted_step(mid, attempt, type(exc).__name__)
            raise
        finally:
            with self._lock:
                self._step_claim = None
                self._step_cancel = None

    def _recover_interrupted_step(self, mid, attempt, reason):
        with self.store._lock, self.store.db:
            self.store.db.execute('BEGIN IMMEDIATE')
            row = self.store.get(mid)
            if (not row or not attempt or row['attempt_id'] != attempt or
                    row['state'] not in ('DISPATCHED', 'RUNNING', 'VALIDATING')):
                return
            verified = (str(row['response'] or '').strip() and row['result_attempt_id'] == attempt
                        and row['result_hash'] == sha256_text(row['response'])
                        and not local_antigravity_stop_fenced(self.store,row))
            state = 'RESULT_READY' if verified else 'UNCERTAIN'
            detail = (f'{reason} în pasul local {attempt}. ' +
                      ('Rezultat existent verificat.' if verified else 'Verificare necesară înainte de orice reluare.'))
            now = time.time()
            self.store.db.execute('UPDATE missions SET state=?,error=?,updated=? WHERE id=? AND attempt_id=?',
                                  (state, None if verified else detail, now, mid, attempt))
            self.store.db.execute('INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
                                  (now, mid, 'RECOVERED_RESULT_READY' if verified else 'RECOVERED_UNCERTAIN', detail))
        self.on_change()

    def supervise_browser_workers(self, now=None):
        """Observe stalled browser attempts even while a local runner is busy."""
        if not self.enabled:
            return
        now = time.time() if now is None else now
        for dm in self.store.list_missions('DISPATCHED', include_local_chat=False):
            if not (dm['agent'].startswith('CODEX') or dm['agent'] in ('OLLAMA_LOCAL', 'NEMOTRON','OPENCODE')):
                with self.store._lock:
                    current = self.store.get(dm['id'])
                    if not current or current['state'] != 'DISPATCHED' or current['attempt_id'] != dm['attempt_id']:
                        continue
                    bound = self.store.get_setting('delivery_protocol:' + str(current['attempt_id']))
                    if (bound and not self.store.get_setting('delivery_intent:' + str(current['attempt_id']))
                            and nexus_rotation.pending(self.store, dm['agent'], bound)
                            and now - current['updated'] < 600):
                        continue
                    started = float(current.get('dispatched_at') or current['updated'])
                    seen, stage = self.store._browser_seen.get(current['attempt_id'], (started, 'CLAIMED'))
                    grace = 600 if stage == 'GENERATION_ACTIVE' else 180
                    if now - started <= 7500 and now - seen <= grace:
                        continue
                    msg = ('Limită absolută de observare >125 min' if now - started > 7500 else
                           f'Heartbeat browser absent >{grace}s (ultima stare {stage})')
                    msg += '; rezultat incert, fără retransmitere automată.'
                    self.store.record_result(dm['id'], '', state='UNCERTAIN', error=msg)
                    self.store.log(dm['id'], 'DISPATCHED_TIMEOUT', msg)
                self.on_change()

    def recover_saved_engineering(self, *, now=None):
        """Read-only periodic recovery; never claim or launch an executor."""
        from nexus_engineering import reconcile_saved_attempt, record_dispatch_result
        now=time.monotonic() if now is None else now
        with self._lock:
            if not self.enabled or now<getattr(self,'_engineering_recovery_next',0):
                return 0
            self._engineering_recovery_next=now+60
        rows=[m for m in self.store.list_missions('UNCERTAIN',include_local_chat=False)
              if not mission_retired(self.store,m['id'])
              and m.get('actual_executor') in ('OPENCODE','ANTIGRAVITY') and m.get('attempt_id')]
        if not rows:
            return 0
        # Rotate a bounded batch so absent journal evidence does not starve
        # other attempts. Local saved results work even during quiet/PAUSE.
        rows.sort(key=lambda m:(m['created'],m['id']))
        offset=getattr(self,'_engineering_recovery_offset',0)%len(rows)
        batch=(rows[offset:]+rows[:offset])[:4]
        self._engineering_recovery_offset=(offset+len(batch))%len(rows)
        class ReadCancel:
            def is_set(inner):
                return not self.enabled or self._stop_ev.is_set()
        changed=0
        for row in batch:
            if not self.enabled:
                break
            result=reconcile_saved_attempt(self,row,ReadCancel())
            if result is not None:
                if row['actual_executor']=='ANTIGRAVITY':
                    changed+=bool(record_dispatch_result(self,row['id'],row['attempt_id'],result,recovery=True,executor='ANTIGRAVITY'))
                else:
                    changed+=bool(record_dispatch_result(self,row['id'],row['attempt_id'],result,recovery=True))
                continue
            with self.store._lock:
                current=self.store.get(row['id'])
                if (not current or current['attempt_id']!=row['attempt_id'] or current['state']!='UNCERTAIN'
                        or current.get('response') or mission_retired(self.store,row['id'])):
                    continue
                name='Antigravity' if row['actual_executor']=='ANTIGRAVITY' else 'OpenCode'
                note=f'Dovada finală a încercării {name} lipsește sau nu este verificabilă; păstrez UNCERTAIN, fără reexecuție.'
                if note not in (current.get('error') or ''):
                    self.store.record_result(row['id'],'',state='UNCERTAIN',
                        error=((current.get('error') or '')+' '+note).strip())
                    changed+=1
        return changed

    def _run_step(self, cancel_event):
        now = time.time()
        self.recover_saved_engineering()
        self.supervise_pending_report(now)
        self.supervise_browser_workers(now)
        if self.queue_priority_review():
            self._set_status("Incident prioritar pregătit pentru Coordonator; celelalte misiuni rămân eligibile.")
            return

        # 1. Check approved local missions
        approved = [] if coordinator_execution_paused(self.store) else self.store.list_missions('APPROVED',include_local_chat=False)
        local_missions = []
        for m in approved:
            if mission_retired(self.store,m['id']) or stop_fenced(self.store,m) or is_held(self.store,m):
                continue
            dynamic = self.store.dynamic_agents().get(m['agent'])
            dynamic_local = isinstance(dynamic, dict) and dynamic.get('type') in ('Codex CLI', 'Ollama')
            if m['agent'] in ('OLLAMA_LOCAL', 'NEMOTRON','OPENCODE') or m['agent'].startswith('CODEX') or dynamic_local:
                local_missions.append(m)
        if local_missions and not self.pending_report:
            from nexus_operational_requests import result_waiting
            if result_waiting(self.store):
                self._queue_results(cancel_event, now)
                if cancel_event.is_set() or coordinator_execution_paused(self.store):
                    return
        if local_missions:
            m = local_missions[0]
            mid = m['id']
            # Legacy executor identities remain readable for historical evidence,
            # but are no longer independent execution routes.
            dynamic_agent = self.store.dynamic_agents().get(m['agent'])
            if m['agent'] in ('NEMOTRON', 'OLLAMA_LOCAL') or (
                    isinstance(dynamic_agent, dict) and dynamic_agent.get('type') == 'Ollama'):
                reason = ('EXECUTOR_RETIRED: ' + m['agent'] +
                          ' nu mai este executant independent. Ordine: Codex → OpenCode → Ornith. '
                          'Solicită mandat nou eligibil; nu realoca implicit.')
                self.store.log(mid, 'EXECUTOR_RETIRED', reason)
                self.store.record_result(mid, '', state='BLOCKED', error=reason)
                self._set_status(reason)
                self.on_change()
                return
            if m['agent']=='OPENCODE':
                from nexus_engineering import dispatch, record_dispatch_result
                if not cancel_event.is_set():
                    attempt, outcome = dispatch(self,m,cancel_event)
                    if attempt:
                        record_dispatch_result(self,mid,attempt,outcome)
                return
            if re.search(r'(?i)\b(?:only|exclusiv|doar)\s+(?:opencode|gemini|ornith|antigravity|agy)\b', m['prompt']):
                self.store.record_result(mid, '', state='BLOCKED', error='COORDINATOR_EXECUTOR_CONFLICT')
                self.on_change()
                return
            # One mission route: Codex → OpenCode → Ornith. Legacy primary/
            # secondary provider presets do not participate in dispatch.
            ollama_model = 'ornith:9b'
            ws = self.store.get_setting('codex_workspace', str(Path.cwd().resolve()))
            sb = self.store.get_setting('codex_sandbox', 'workspace-write')
            if cancel_event.is_set():
                return
            delegated = m.get('requested_agent') == 'NEXUS'
            ready, artifact_reason, required = required_artifacts_preflight(self.store.artifacts, m)
            if not ready:
                self.store.log(mid, 'PREFLIGHT_FAILED', artifact_reason)
                self.store.record_result(mid, '', state='BLOCKED', error=artifact_reason)
                self._set_status(f'Blocat preflight [{mid}]: {artifact_reason}')
                self.on_change()
                return
            attempt_id = self.store.mark_dispatched(mid, 'Autopilot', actual_executor=m['agent'])
            if not attempt_id:
                return

            self._step_claim = (mid, attempt_id)
            m = dict(m, attempt_id=attempt_id)
            execution_prompt = operational_delivery_prompt(m, self.store)


            def _run_ornith(reallocation_reason):
                if cancel_event.is_set():
                    self.store.record_result(mid, '', state='CANCELLED', error='Oprit de utilizator')
                    self.on_change()
                    return
                reassigned = self.store.mark_dispatched(
                    mid, 'Ornith 9B · ultima rezervă', actual_executor='OLLAMA_LOCAL',
                    reallocation_reason=reallocation_reason, replaces_attempt=attempt_id,
                )
                if not reassigned:
                    return
                self._step_claim = (mid, reassigned)
                self.store.add_chat_msg(mid, 'coord', execution_prompt)
                self._set_status(f'Ornith 9B: {mid} ({ollama_model})...')
                self.on_change()
                dispatched = self.store.get(mid) or {}
                run_attempt_id = str(dispatched.get('attempt_id') or '')
                mission_control = {
                    'attempt_id': run_attempt_id,
                    'pause_event': threading.Event(),
                    'cancel_event': cancel_event,
                    'interventions': [],
                    'started_at': time.time(),
                }
                with self._lock:
                    self._local_mission_controls[mid] = mission_control
                reg = getattr(self, 'resource_registry', None)
                ornith_admitted = False
                if reg is not None:
                    ok_adm, adm_err = reg.reserve_local_admission(
                        'ornith:local', run_attempt_id, max_concurrent=1,
                        stop_active=cancel_event.is_set(),
                        pause_active=coordinator_execution_paused(self.store),
                    )
                    if not ok_adm:
                        self.store.record_result(mid, '', state='BLOCKED', error=f'Ornith rezervare refuzată: {adm_err}')
                        self.on_change()
                        self._finish_local_mission_control(mid, mission_control)
                        return
                    ornith_admitted = True
                    reg.sync_ornith_status(online=True, backend='ollama', model=ollama_model,
                                           local_fallback_allowed=self.store.local_fallback_allowed())
                try:
                    mission_step_cap = int(self.store.get_setting('ollama_mission_max_steps', '200'))
                    mission_timeout = int(self.store.get_setting('ollama_mission_timeout_seconds', '3600'))
                    mission_context_cap = int(self.store.get_setting('ollama_mission_context_cap', '65536'))
                    effective_reasoning = 'medium'

                    def _trace(role, content):
                        self.store.add_chat_msg(mid, role, content)
                        self.on_change()

                    def _telemetry(info):
                        data = dict(info) if isinstance(info, dict) else {'value': str(info)}
                        data.setdefault('model', ollama_model)
                        data.setdefault('reasoning', effective_reasoning)
                        _trace('telemetry', json.dumps(data, ensure_ascii=False, default=str))

                    def _progress(step, context_level, records, completed_steps):
                        last = records[-1] if records else {}
                        _trace('progress', json.dumps({
                            'step': step,
                            'context_level': context_level,
                            'evidence_count': len(records),
                            'completed_steps': len(completed_steps),
                            'last_tool': str(last.get('tool') or ''),
                            'last_tool_ok': last.get('ok'),
                        }, ensure_ascii=False))

                    operator_message_provider = lambda: self._take_local_interventions(mid, run_attempt_id)
                    if self.aml_controller is not None and self.store.get_setting('aml_enabled', '1') == '1':
                        ares = self.aml_controller.run_supervised_local_mission(
                            mission_id=mid,
                            prompt=execution_prompt,
                            evidence_prompt=m['prompt'],
                            workspace=ws,
                            sandbox=sb,
                            local_agent_runner=self.local_agent_runner,
                            model=ollama_model,
                            reasoning=effective_reasoning,
                            mission_execution=True,
                            max_mission_steps=mission_step_cap,
                            max_duration_seconds=mission_timeout,
                            max_context_tokens=mission_context_cap,
                            pause_event=mission_control['pause_event'],
                            operator_message_provider=operator_message_provider,
                            on_step=lambda st, tl, arg: self._set_status(
                                f'Ornith AML [{mid}] pas {st}: {tl} {str(arg)[:40]}'
                            ),
                            on_trace=_trace,
                            on_telemetry=_telemetry,
                            on_progress=_progress,
                            cancel_event=cancel_event,
                        )
                    else:
                        runner_kwargs = {
                            'workspace': ws,
                            'sandbox': sb,
                            'model': ollama_model,
                            'reasoning': effective_reasoning,
                            'mission_execution': True,
                            'mission_requirements_prompt': m['prompt'],
                            'max_mission_steps': mission_step_cap,
                            'max_duration_seconds': mission_timeout,
                            'max_context_tokens': mission_context_cap,
                            'on_step': lambda st, tl, arg: self._set_status(
                                f'Ornith [{mid}] pas {st}: {tl} {str(arg)[:40]}'
                            ),
                            'pause_event': mission_control['pause_event'],
                            'operator_message_provider': operator_message_provider,
                            'on_trace': _trace,
                            'on_telemetry': _telemetry,
                            'on_progress': _progress,
                            'cancel_event': cancel_event,
                        }
                        runner_params = inspect.signature(self.local_agent_runner).parameters
                        if not any(param.kind == inspect.Parameter.VAR_KEYWORD for param in runner_params.values()):
                            runner_kwargs = {key: value for key, value in runner_kwargs.items() if key in runner_params}
                        ares = self.local_agent_runner(execution_prompt, **runner_kwargs)
                    prop = ares.get('aml_handoff_proposal')
                    if prop is not None:
                        self.store.log(mid, 'AML_HANDOFF_PROPOSED', f'{prop.from_model} -> {prop.to_model} | {prop.reason[:180]}')
                    if cancel_event.is_set() or ares.get('cancelled'):
                        self.store.record_result(mid, ares.get('response', ''), state='CANCELLED', error='Oprit de utilizator')
                    elif ares['ok']:
                        self.store.record_result(mid, ares['response'], state='RESULT_READY')
                    else:
                        if ares.get('error'):
                            self.store.add_chat_msg(mid, 'err', ares['error'])
                        self.store.record_result(mid, ares.get('response', ''), state='BLOCKED' if ares.get('state') == 'BLOCKED' else 'FAILED', error=ares.get('error'))
                except Exception as exc:
                    self.store.add_chat_msg(mid, 'err', str(exc))
                    self.store.record_result(mid, '', state='FAILED', error=str(exc))
                if reg is not None and ornith_admitted:
                    reg.release_local_admission('ornith:local', run_attempt_id)
                    reg.sync_ornith_status(online=True, backend='ollama', model=ollama_model,
                                           local_fallback_allowed=self.store.local_fallback_allowed())
                self.on_change()
                self._finish_local_mission_control(mid, mission_control)

            def _try_codex_fallback(reason_msg):
                nonlocal attempt_id
                if cancel_event.is_set():
                    self.store.record_result(mid, '', state='CANCELLED', error='Oprit de utilizator')
                    self.on_change()
                    return
                if delegated or re.search(r'(?i)\b(?:only\s+codex|exclusiv\s+codex|doar\s+codex)\b', m['prompt']):
                    self.store.log(mid, 'FALLBACK_INELIGIBLE', 'Mandatul restricționează explicit executanții; schimbarea necesită o nouă decizie.')
                    self.store.record_result(mid, '', state='BLOCKED', error=reason_msg)
                    self.on_change()
                    return
                # OpenCode has its own source/authority preflight; no snapshot gate.
                from nexus_engineering import dispatch as dispatch_engineering, record_dispatch_result, execution_mode
                reason_msg = redact_secrets(str(reason_msg))[:600]
                self.store.log(mid, 'CODEX_UNAVAILABLE', reason_msg)
                self.store.add_chat_msg(mid, 'err', 'Codex indisponibil: ' + reason_msg)
                local_task = execution_mode(m, required=bool(required))=='ENGINEERING'
                if re.search(r'(?i)\b(?:no\s+(?:opencode|gemini)|f[aă]r[aă]\s+(?:opencode|gemini)|nu\s+realoca\s+(?:spre|la)\s+(?:opencode|gemini))\b',m['prompt']):
                    op_reason='OPENCODE_EXCLUDED_BY_MANDATE'
                elif not local_task and self.store.get_setting('opencode_text_fallback','0')!='1':
                    op_reason='NOT_AUTHORIZED: OpenCode text-only disabled.'
                else:
                    replacement,outcome=dispatch_engineering(
                        self,m,cancel_event,replaces_attempt=attempt_id,
                        reallocation_reason='Codex indisponibil: '+reason_msg,
                        mode='ENGINEERING' if local_task else 'TEXT')
                    if not replacement:
                        return
                    attempt_id=replacement
                    if not (outcome.status=='BLOCKED' and outcome.effect=='NONE' and outcome.fallback_safe):
                        record_dispatch_result(self,mid,attempt_id,outcome)
                        return
                    op_reason=outcome.reason_code
                if cancel_event.is_set():
                    self.store.record_result(mid, '', state='CANCELLED', error='Oprit de utilizator')
                    self.on_change()
                    return
                # Record the exact reason BEFORE considering Antigravity / Ornith.
                op_reason = redact_secrets(op_reason or 'NO_USABLE_RESULT: fără rezultat OpenCode.')[:900]
                self.store.log(mid, 'OPENCODE_FALLBACK_FAILED', op_reason)
                self.store.add_chat_msg(mid, 'err', 'OpenCode indisponibil: ' + op_reason)
                self._set_status(f'OpenCode indisponibil [{mid}]: {op_reason}')
                self.on_change()
                chain_prefix='Codex: '+reason_msg+' | OpenCode: '+op_reason
                agy_reason=''
                from nexus_antigravity_executor import enabled as agy_enabled, preflight as agy_preflight
                if agy_enabled(self.store):
                    agy_reason=agy_preflight(self,m,'ENGINEERING' if local_task else 'TEXT',required=bool(required))
                    if agy_reason is None:
                        replacement,outcome=dispatch_engineering(
                            self,m,cancel_event,replaces_attempt=attempt_id,executor='ANTIGRAVITY',
                            reallocation_reason=chain_prefix,mode='ENGINEERING')
                        if replacement:
                            attempt_id=replacement
                        if not (outcome.status=='BLOCKED' and outcome.effect=='NONE' and outcome.fallback_safe):
                            if replacement:
                                record_dispatch_result(self,mid,attempt_id,outcome,executor='ANTIGRAVITY')
                            return
                        agy_reason=outcome.reason_code
                    self.store.log(mid,'AGY_FALLBACK_SKIPPED',agy_reason)
                    self.store.add_chat_msg(mid,'err','Antigravity indisponibil: '+agy_reason)
                chain=chain_prefix+(' | Antigravity: '+agy_reason if agy_reason else '')
                if local_task:
                    # Current Ornith lacks the exact pinned-source/branch
                    # broker. It is not a compatible replacement here.
                    self.store.log(mid,'FALLBACK_INELIGIBLE','ORNITH_SOURCE_CONTRACT_UNSUPPORTED: '+op_reason)
                    self.store.record_result(mid,'',state='BLOCKED',
                                             error=chain+' | Ornith: pinned engineering scope unsupported.')
                    self.on_change()
                    return
                if cancel_event.is_set():
                    self.store.record_result(mid, '', state='CANCELLED', error='Oprit de utilizator')
                    self.on_change()
                    return
                if required or not self.store.local_fallback_allowed() or re.search(
                        r'(?i)\b(?:no\s+(?:ollama|ornith)|f[aă]r[aă]\s+(?:ollama|ornith)|nu\s+realoca\s+(?:spre|la)\s+(?:ollama|ornith))\b', m['prompt']):
                    full_error = chain + ' | Ornith: rezervă locală dezactivată sau interzisă prin mandat.'
                    self.store.record_result(mid, '', state='BLOCKED', error=full_error)
                    self.on_change()
                    return
                elig, elig_reason = check_ollama_fallback_eligibility(
                    m, ws, sb, initial_state_uncertain=False,
                    available_tools=self.available_tools, artifact_store=self.store.artifacts)
                if not elig:
                    self.store.log(mid, 'FALLBACK_INELIGIBLE', elig_reason)
                    full_error = chain + ' | Ornith: ' + elig_reason
                    self.store.record_result(mid, '', state='BLOCKED', error=full_error)
                    self.on_change()
                    return
                self.store.log(mid, 'CODEX_FALLBACK_OLLAMA', chain)
                _run_ornith(chain)

            target_executor = m['agent'] if m['agent'] in ('CODEX_1', 'CODEX_2') else 'CODEX_1'
            if target_executor == 'CODEX_1' and CODEX_1_PERMANENTLY_BLOCKED:
                self.store.log(mid, 'CODEX_1_BLOCKED', 'CODEX_1 este blocat permanent de operator; folosește CODEX_2.')
                _try_codex_fallback('CODEX_1 blocat permanent de operator; folosește CODEX_2.')
                return
            reg = getattr(self, 'resource_registry', None)
            if reg is not None:
                reg.sync_codex_profiles_from_store(self.store)
                prof = reg.codex_profile(target_executor)
                if not prof.get('configured'):
                    self.store.log(mid, 'CODEX_PROFILE_UNCONFIGURED', f'{target_executor}: profil neconfigurat (AUTH_REQUIRED)')
                    _try_codex_fallback(f'{target_executor} neconfigurat / neautentificat (AUTH_REQUIRED)')
                    return
                prof_dir = str(prof.get('profile_dir') or '').strip()
                prof_rev = int(prof.get('profile_rev') or 0)
                dom_key = reg.codex_domain_key(target_executor)
                shared_quota = reg.is_codex_shared_quota()
                blocked_until = reg.codex_blocked_until(target_executor)
                if target_executor == 'CODEX_1' or shared_quota:
                    blocked_until = max(blocked_until, float(self.codex_blocked_until or 0))
            else:
                prof_dir = ''
                prof_rev = None
                dom_key = 'codex:1'
                blocked_until = float(self.codex_blocked_until or 0)

            if time.time() < blocked_until:
                _try_codex_fallback(self.codex_block_reason or 'Codex fără credite / limită de utilizare atinsă')
                return

            for art in required:
                if art['name'].lower().endswith('.zip'):
                    try:
                        self.store.artifacts.transfer_artifact(art['artifact_id'], ws, m['agent'])
                    except (OSError, ValueError) as exc:
                        reason = f'Transfer obligatoriu eșuat: {exc}'
                        self.store.log(mid, 'PREFLIGHT_FAILED', reason)
                        self.store.record_result(mid, '', state='BLOCKED', error=reason)
                        self._set_status(f'Blocat preflight [{mid}]: {reason}')
                        self.on_change()
                        return
            # NX-17: Mandatory preflight before Codex, not an OpenCode gate.
            pre_ok, pre_reason = preflight_local_execution(
                m, ws, sb, available_tools=self.available_tools, artifact_store=self.store.artifacts
            )
            if not pre_ok:
                if not required and (pre_reason.startswith('Workspace invalid') or
                                     pre_reason.startswith('Instrument obligatoriu indisponibil')):
                    _try_codex_fallback(pre_reason)
                    return
                self.store.log(mid, 'PREFLIGHT_FAILED', pre_reason)
                self.store.record_result(mid, '', state='BLOCKED', error=f'Preflight eșuat: {pre_reason}')
                self._set_status(f'Blocat preflight [{mid}]: {pre_reason}')
                self.on_change()
                return
            default_cm = self.store.get_setting('codex_model', 'default')
            default_cr = self.store.get_setting('codex_reasoning', 'default')
            m_model = m.get('model') if (m.get('model') and m.get('model') != 'default') else default_cm
            m_reason = m.get('reasoning') if (m.get('reasoning') and m.get('reasoning') != 'default') else default_cr

            if reg is not None:
                admitted, adm_reason = reg.reserve_local_admission(
                    dom_key, attempt_id, max_concurrent=1,
                    stop_active=cancel_event.is_set(),
                    pause_active=coordinator_execution_paused(self.store),
                )
                if not admitted:
                    _try_codex_fallback(f'{target_executor} admisie blocată: {adm_reason}')
                    return

            self.store.log(mid, 'CODEX_STARTED', f'Autopilot Codex ({target_executor}: {m_model}/{m_reason})')
            self._set_status(f'Codex CLI execută {mid} ({m_model}, reasoning={m_reason})...')
            self.on_change()
            try:
                codex_kwargs = {
                    'workspace': ws,
                    'sandbox': sb,
                    'model': m_model,
                    'reasoning': m_reason,
                    'cancel_event': cancel_event,
                }
                if self.codex_runner is run_codex_mission:
                    codex_kwargs.update(_dispatch=_AUTOPILOT_CODEX, policy_store=self.store,
                                        executor=target_executor, profile_revision=prof_rev,
                                        _reservation=(reg, dom_key, attempt_id))
                if prof_dir or _runner_accepts_kw(self.codex_runner, 'codex_home'):
                    codex_kwargs['codex_home'] = prof_dir or None
                res = self.codex_runner(execution_prompt, **codex_kwargs)
                if reg is not None and prof_rev is not None and reg.codex_profile(target_executor).get('profile_rev') != prof_rev:
                    self.store.record_result(
                        mid, res.get('response', ''), session_id=None, state='UNCERTAIN',
                        error=f'Profilul {target_executor} a fost schimbat în timpul execuției; rezultat respins.',
                    )
                elif cancel_event.is_set() or res.get('cancelled'):
                    self.store.record_result(mid, res.get('response', ''), state='CANCELLED', error=res.get('error'))
                elif res['ok']:
                    self.store.record_result(mid, res['response'], session_id=res['session_id'], state='RESULT_READY')
                    if self.quota.get('limited'):
                        self._next_limits = 0
                elif is_codex_unavailable_error(res['error']):
                    if is_codex_quota_error(res['error']):
                        self._quota_update(True, executor=target_executor, profile_rev=prof_rev)
                        self._next_limits = time.monotonic() + 60
                    # A failed executor is only replaceable before possible
                    # mission effects. A partial result is sent for reconciliation.
                    if res.get('response') or res.get('execution_started') is not False:
                        self.store.record_result(mid, res.get('response', ''), session_id=res.get('session_id'),
                                                 state='UNCERTAIN', error='Codex indisponibil după începerea execuției; ' + redact_secrets(str(res['error'])))
                    else:
                        _try_codex_fallback(res['error'])
                        return
                else:
                    self.store.record_result(
                        mid, res['response'], session_id=res['session_id'], state='FAILED', error=res['error']
                    )
            except Exception as exc:
                err_str = str(exc)
                if cancel_event.is_set():
                    self.store.record_result(mid, '', state='CANCELLED', error='Oprit de utilizator.')
                elif is_codex_quota_error(err_str):
                    self._quota_update(True, executor=target_executor, profile_rev=prof_rev)
                    self._next_limits = time.monotonic() + 60
                    # Exceptions lack a reliable completion/side-effect boundary.
                    self.store.record_result(mid, '', state='UNCERTAIN', error=redact_secrets(err_str))
                elif err_str == 'Codex CLI nu a fost găsit pe sistem.':
                    # Proven pre-launch failure; unlike arbitrary execution
                    # errors, it cannot have modified the workspace.
                    _try_codex_fallback(err_str)
                    return
                else:
                    self.store.record_result(mid, '', state='FAILED', error=err_str)
            finally:
                if reg is not None:
                    reg.release_local_admission(dom_key, attempt_id)
            self.on_change()
            return

        # 2. Publish the available revisions through the shared delivery slot.
        with self._lock:
            has_pending_report = self.pending_report is not None
        if has_pending_report:
            current = self.pending_report or {}
            rid = current.get('id', '')
            if rid.startswith('DLG-'):
                self._set_status('Consultare către Coordonator · aștept răspunsul. Urmărește discuția în Dialog.')
            elif current.get('recovery_only'):
                self._set_status(f'Verific tura originală {rid}, fără retrimitere. Aștept dovada răspunsului.')
            elif self.store.get_setting('delivery_observed:' + rid):
                self._set_status(f'Raport {rid} observat în conversație. Aștept răspunsul final.')
            elif self.store.get_setting('delivery_intent:' + rid):
                self._set_status(f'Transmitere inițiată pentru {rid}. Mesaj încă neconfirmat.')
            else:
                self._set_status('Raport pregătit — aștept trimiterea în tabul Coordonator...')
            return

        self._queue_results(cancel_event, now)

    def _queue_results(self, cancel_event, now):
        ready = (
            self.store.list_missions('RESULT_READY', include_local_chat=False)
            + self.store.list_missions('FAILED', include_local_chat=False)
            + self.store.list_missions('BLOCKED', include_local_chat=False)
            + self.store.list_missions('CANCELLED', include_local_chat=False)
            + self.store.list_missions('UNCERTAIN', include_local_chat=False)
        )
        ready = [m for m in ready if not self.store.report_held(m)
                 and visible_operational_issue(self.store,m)]
        in_progress = []
        for st in ACTIVE_STATES:
            in_progress.extend(self.store.list_missions(st, include_local_chat=False))
        # Group all revisions available now. Other workers may still be busy.
        if ready:
            self._set_status('Pregătesc raportul către Coordonator...')
            # One deterministic report for every executor. Do not spend a
            # second inference call rewriting or duplicating mission evidence.
            from nexus_ollama import format_raw_report
            report_text = format_raw_report(ready)
            if any(m['state'] == 'UNCERTAIN' for m in ready):
                report_text = ('ATENȚIE: UNCERTAIN = rezultat nevalidat. Nu considera misiunea finalizată; '
                               'decide verificarea sau o misiune distinctă, fără retransmitere oarbă.\n\n'
                               + report_text)
            from nexus_ollama import private_conversation
            routes = [f"- {r['id']} / {r.get('actual_executor') or r['agent']}: "
                      + redact_secrets(str(r['reallocation_reason']))
                      for r in ready if r.get('reallocation_reason') and not private_conversation(r)]
            if routes:
                report_text += '\n\nRealocări și motive observate (nu sunt dovezi de succes):\n' + '\n'.join(routes)
            nemotron_evidence = format_nemotron_execution_evidence(self.store, [r for r in ready if not private_conversation(r)])
            if nemotron_evidence:
                report_text += '\n\nTelemetrie executant NEMOTRON (configurat versus observat):\n' + nemotron_evidence
            if in_progress:
                report_text += '\n\nMisiuni încă nefinalizate (nu le retransmite și nu le considera finalizate):\n' + '\n'.join(
                    f"- {m['id']} / {m['agent']} / {m['state']}" for m in in_progress)
            if (self.store.get_setting('nexus_dialog_mode', 'local') in ('local', 'rules')
                    and self.store.get_setting('auto_sync_coordinator', '1') == '1'
                    and any(m['state'] in ('BLOCKED','FAILED') for m in ready)):
                from aml.coordination import PLAN
                report_text += ('\n\nNEXUS propune să izolăm cauza înaintea unei noi încercări. '
                                'Pot selecta un executant pentru o verificare suplimentară. ' + PLAN)
            rep_id = 'REP-' + uuid.uuid4().hex
            with self._lock:
                versions = {m['id']: m['updated'] for m in ready}
                if cancel_event.is_set() or not self._queue_report(rep_id, report_text, list(versions), result_versions=versions):
                    return
            self.store.log(None, 'REPORT_QUEUED', f'{rep_id} ({len(ready)} misiuni)')
            self._set_status('Raport pregătit pentru Coordonator. Aștept browserul...')
            self.on_change()
        else:
            from nexus_continuity_supervisor import queue_operational_continuity
            if queue_operational_continuity(self, now):
                return
            uncertain_missions = [m for m in self.store.list_missions('UNCERTAIN',include_local_chat=False)
                                  if not mission_retired(self.store,m['id'])]
            from nexus_operational_directives import quiet
            if quiet(self.store):
                self._set_status('Comunicare suspendată: aștept raport cu primire confirmată. '
                    + (f'{len(in_progress)} misiuni active; verificarea continuă.' if in_progress else
                       'Nicio execuție activă; niciun raport eligibil disponibil. Verificarea locală continuă.')+
                    (' Dovezi neconfirmate: '+', '.join(m['id'] for m in uncertain_missions[:6])+'.' if uncertain_missions else ''))
            elif in_progress:
                self._set_status(f'Autopilot ACTIV — {len(in_progress)} misiuni în desfășurare...')
            elif uncertain_missions:
                self._set_status(
                    f'{len(uncertain_missions)} rezultate UNCERTAIN: '+', '.join(m['id'] for m in uncertain_missions[:6])+
                    '. Verific originalele accesibile; dacă lipsesc, păstrez dovezile și cer înlocuire când comunicarea permite.'
                )
            elif any(self.store.report_held(m) and not mission_retired(self.store, m['id'])
                     for m in self.store.list_missions('RESULT_READY', include_local_chat=False)):
                self._set_status('Rapoarte neconfirmate. Verific istoricul și urmăresc deciziile Coordonatorului.')
            elif self.roadmap_completed:
                self._set_status('ROADMAP COMPLET — sistem în STANDBY.')
            else:
                last = {}
                try:
                    last = json.loads(self.store.get_setting('coordinator_last_receipt', '{}'))
                    if not isinstance(last, dict):
                        last = {}
                    outcome = last.get('outcome')
                    msg = last.get('message') if outcome in (
                        'BLOCKED', 'WAITING', 'STANDBY', 'RESUME_EXISTING_WORK', 'UNCERTAIN',
                        'NO_NEW_MISSIONS', 'REPLY_RECEIVED'
                    ) else None
                except (ValueError, TypeError, AttributeError):
                    msg = None
                self._set_status(msg or 'Autopilot ACTIV — STANDBY (aștept decizia Coordonatorului)...')

    def maybe_queue_standby_nudge(self, raw_text):
        """Compatibility entry point; no independent operational decision."""
        from nexus_continuity_supervisor import queue_operational_continuity
        return queue_operational_continuity(self)

    def _verified_resolved_artifact_blocker(self, last_receipt):
        blocker = last_receipt.get('blocker') if isinstance(last_receipt, dict) else None
        next_mission = last_receipt.get('next_mission') if isinstance(last_receipt, dict) else None
        if isinstance(blocker, dict):
            if (not isinstance(next_mission, dict)
                    or str(blocker.get('type') or '').upper() != 'ARTIFACT_TRANSFER'
                    or str(blocker.get('status') or '').upper() != 'UNRESOLVED'
                    or blocker.get('automatic_retry') is not False):
                return None
        else:
            legacy = self._legacy_blocked_artifact(last_receipt)
            if legacy is None:
                return None
            blocker = legacy['blocker']
            next_mission = legacy['next_mission']

        filename = str(blocker.get('filename') or '').strip()
        expected_size = blocker.get('bytes')
        expected_sha = str(blocker.get('sha256') or '').strip().lower()
        recipient = str(next_mission.get('agent') or '').strip()
        if (not filename or Path(filename).name != filename or type(expected_size) is not int
                or expected_size <= 0 or not re.fullmatch(r'[0-9a-f]{64}', expected_sha)):
            return None
        if not recipient:
            return None

        for artifact in self.store.artifacts.list_all(limit=1000):
            if (artifact.get('name') != filename
                    or artifact.get('size_bytes') != expected_size
                    or str(artifact.get('sha256') or '').lower() != expected_sha
                    or artifact.get('recipient') != recipient
                    or artifact.get('transfer_status') != 'DELIVERED_VERIFIED'):
                continue
            verified, reason = self.store.artifacts.verify_artifact(artifact['artifact_id'])
            if verified:
                return {'blocker': blocker, 'next_mission': next_mission, 'artifact': artifact}
            self.store.log(
                None,
                'COORD_BLOCKER_ARTIFACT_VERIFY_FAILED',
                f"{blocker.get('id')}: {artifact.get('artifact_id')} — {reason}",
            )
        return None

    def _legacy_blocked_artifact(self, last_receipt):
        """Recover verifiable transfer details from pre-metadata receipts without authorizing a retry."""
        receipt_context = ' '.join(
            str(last_receipt.get(key) or '') for key in ('reason', 'message')
        ).lower()
        if not receipt_context:
            return None
        with self.store._lock:
            rows = self.store.db.execute(
                "SELECT * FROM missions WHERE state='REPORTED' "
                "AND (error LIKE '%BLOCKED_ARTIFACT_TRANSFER%' OR response LIKE '%BLOCKED_ARTIFACT_TRANSFER%') "
                "ORDER BY updated DESC LIMIT 20"
            ).fetchall()
        for raw in rows:
            mission = dict(raw)
            prompt = str(mission.get('prompt') or '')
            ref = re.search(r'(?im)^\s*[-*]?\s*referin(?:ta|ță|ţă)\s*:\s*(ART-[A-Za-z0-9_-]+)\.?\s*$', prompt)
            name = re.search(r'(?im)^\s*[-*]?\s*(?:fisier|fișier|file)\s*:\s*([^\r\n]+?)\s*$', prompt)
            size = re.search(r'(?im)^\s*[-*]?\s*dimensiune\s*:\s*(\d+)\s*bytes\.?\s*$', prompt)
            digest = re.search(r'(?im)^\s*[-*]?\s*sha-?256\s*:\s*([0-9a-f]{64})\.?\s*$', prompt)
            if not (ref and name and size and digest):
                continue
            filename = Path(name.group(1).strip().strip('"\'').rstrip('.')).name
            expected_size = int(size.group(1))
            expected_sha = digest.group(1).lower()
            source_mission = re.match(r'ART-((?:M|NX|NZ)-\d+)-', ref.group(1))
            if (not filename or filename not in prompt
                    or (source_mission and source_mission.group(1).lower() not in receipt_context)):
                continue
            blocker = {
                'id': f'LEGACY-{mission["id"]}',
                'status': 'UNRESOLVED',
                'type': 'ARTIFACT_TRANSFER',
                'artifact_id': ref.group(1),
                'filename': filename,
                'bytes': expected_size,
                'sha256': expected_sha,
                'automatic_retry': None,
                'required_action': str(mission.get('error') or mission.get('response') or '')[:500],
            }
            next_mission = {}
            agent = str(mission.get('actual_executor') or mission.get('agent') or '')
            for artifact in self.store.artifacts.list_all(limit=1000):
                if (artifact.get('name') == filename
                        and artifact.get('size_bytes') == expected_size
                        and str(artifact.get('sha256') or '').lower() == expected_sha
                        and artifact.get('recipient') == agent
                        and artifact.get('transfer_status') == 'DELIVERED_VERIFIED'):
                    next_mission = {'agent': agent}
                    return {'blocker': blocker, 'next_mission': next_mission}
        return None

    def maybe_queue_coordinator_sync(self, last_receipt, *, operator_requested=False):
        """Compatibility entry point; the durable receipt is authoritative."""
        from nexus_continuity_supervisor import queue_operational_continuity
        return queue_operational_continuity(self, operator_requested=operator_requested)

    def queue_operator_coordinator_message(self, message: str):
        """Queue an explicit operator directive directly to the Coordinator tab without altering active missions."""
        clean = str(message or '').strip()
        if not clean:
            return False, 'Mesajul către Coordonator este gol.'
        if len(clean) > 4000:
            return False, 'Mesajul depășește limita de 4.000 de caractere.'
        if not self.enabled:
            return False, 'Autopilot este oprit. Pornește Autopilotul pentru a transmite mesajul în tabul COORDONATOR.'
        with self._lock:
            if self.pending_report is not None:
                return False, f"Există deja un raport în așteptare ({self.pending_report.get('id')}); așteaptă livrarea lui sau amână-l înainte de un nou mesaj."
            rep_id = 'OPMSG-' + uuid.uuid4().hex
            text = (
                'Mesaj direct de la OPERATOR (prin NEXUS Brain Direct):\n'
                + clean
                + '\n\nDacă schimbi planul sau emiți misiuni noi, răspunde cu bloc JSON valid {"missions": [...]}.'
            )
            if not self._queue_report(rep_id, text, []):
                return False, 'Nu am putut pune mesajul în coadă.'
        self.store.log(None, 'OPERATOR_COORD_MSG', f'{rep_id}: {clean[:220]}')
        self._set_status(f'Mesaj operator pus în coadă către COORDONATOR ({rep_id})...')
        self.on_change()
        return True, f'Mesaj pus în coadă către tabul COORDONATOR ({rep_id}). Livrare încă neconfirmată.'

    def reset_empty_nudge(self):
        with self._lock:
            self.empty_nudge_count = 0
        self.store.set_setting('coord_sync_streak', '0')
        self.store.set_setting('last_coord_sync_key', '')

    def _loop(self):
        while not self._stop_ev.is_set():
            if self.enabled:
                try:
                    self.step_once()
                except Exception as exc:
                    self._set_status(f'Eroare Autopilot: {exc}')
            self._stop_ev.wait(2.0)


GITHUB_DELIVERY_RULE = 'Livrările operaționale NAZERA se publică exclusiv în repository-ul GitHub autorizat, cu branch, commit și căi verificabile. Nu utiliza atașamente din chat, Google Drive sau Canvas drept livrare finală. Dacă publicarea sau accesul destinatarului nu poate fi confirmat, declară BLOCKED_ARTIFACT_DELIVERY. Nu acorda permisiuni suplimentare, nu face merge neautorizat. Patch-urile ZIP pentru dezvoltarea NEXUS, în afara fluxului operațional NAZERA, rămân permise cu aprobarea operatorului.'


def operational_delivery_prompt(mission, store):
    text = str(mission.get('prompt') or '')
    attempt = mission.get('attempt_id')
    if attempt and store.get_setting('delivery_prompt_policy:' + attempt) == 'github-v1':
        text += '\n\n[NEXUS GITHUB DELIVERY RULE]: ' + GITHUB_DELIVERY_RULE + ' Respectă scope-ul: dacă mandatul este read-only, nu publica și nu modifica fișiere; raportează blocajul sau predă constatările inline, fără a declara un artefact publicat.'
    return text


def browser_delivery_prompt(mission, store=None):
    text = str(mission.get('prompt') or '')
    attempt = mission.get('attempt_id')
    if store is not None and attempt and store.get_setting('delivery_prompt_policy:' + attempt) == 'github-v1':
        return operational_delivery_prompt(mission, store)
    # Historical prompt identity is immutable, including late-result recovery.
    if 'NEXUS DELIVERABLE RULE' not in text:
        text += '\n\n[NEXUS DELIVERABLE RULE]: Dacă livrezi fișiere, cod sau documente, oferă-le ca arhivă .zip sau fișiere descărcabile direct (cu SHA-256), NU în panouri Canvas/Document.'
    return text


def promised_zip_names(response):
    """Find ZIPs offered as downloads in plain text and Markdown links."""
    text = response or ''
    names = []
    for match in re.finditer(r'(?i)([\w.-]+\.zip)(?=\W|$)', text):
        before = text[max(text.rfind('\n', 0, match.start()) + 1, match.start() - 90):match.start()].lower()
        after = text[match.end():min(text.find('\n', match.end()) if '\n' in text[match.end():] else len(text), match.end() + 55)].lower()
        if (re.search(r'desc\S*rc\S*|download|disponibil(?:ă|a)?\s+pentru\s+desc\S*rc', before)
                or re.search(r'(?:este\s+)?disponibil(?:ă|a)?\s+pentru\s+desc\S*rc', after)
                or re.search(r'\]\([^)]*$', before)):
            names.append(match.group(1))
    return list(dict.fromkeys(names))


def missing_promised_zips(artifacts, mission_id, response, *, allowed_ids=None):
    """A registry row alone does not establish a completed transfer."""
    promised = promised_zip_names(response)
    saved = [a for a in artifacts.list_for_mission(mission_id)
             if allowed_ids is None or a['artifact_id'] in allowed_ids]
    missing = []
    for name in promised:
        candidates = [art for art in saved if art['name'].lower() == name.lower()]
        if not candidates:
            missing.append(f'{name}: absent din registru')
        else:
            pos = (response or '').find(name)
            nearby = (response or '')[pos:pos + 240] if pos >= 0 else ''
            declared = re.search(r'(?i)sha-?256[^\n]*\n?\s*([0-9a-f]{64})', nearby)
            matching = [a for a in candidates if not declared or a['sha256'].lower() == declared.group(1).lower()]
            verified = [artifacts.verify_artifact(a['artifact_id']) for a in matching]
            if not any(ok for ok, _ in verified):
                reason = (verified[0][1] if verified else 'SHA-256 diferit de cel declarat de producător')
                missing.append(f'{name}: {reason}')
    return missing


def required_artifacts_preflight(artifacts, mission):
    """Check explicit input files and artifact IDs before an executor starts."""
    prompt = str(mission.get('prompt') or '')
    names = re.findall(r'(?im)^\s*[-*]?\s*(?:fisier|fișier|file)\s*:\s*([^\s,;]+\.zip)\b', prompt)
    deps = mission.get('depends_on') or []
    if isinstance(deps, str):
        try:
            deps = json.loads(deps)
        except ValueError:
            deps = [deps]
    ids = [str(d) for d in deps if str(d).startswith('ART-')]
    ids += re.findall(r'(?im)^\s*[-*]?\s*referin(?:ta|ță|ţă)\s*:\s*(ART-[\w-]+)', prompt)
    source_ids = {m.group(1) for aid in ids if (m := re.match(r'ART-((?:M|NX|NZ)-\d+)-', aid))}
    verified = []
    for name in names:
        matches = [a for a in artifacts.list_all(limit=1000)
                   if a['name'].lower() == Path(name).name.lower()
                   and (not source_ids or a['mission_id'] in source_ids)]
        if not matches:
            return False, f'Artefact obligatoriu lipsă: {name}', []
        pos = prompt.lower().find(name.lower())
        details = prompt[pos:pos + 240] if pos >= 0 else ''
        expected_size = re.search(r'(?i)dimensiune\s*:\s*(\d+)\s*bytes', details)
        expected_sha = re.search(r'(?i)sha-?256\s*:\s*([0-9a-f]{64})', details)
        matching = [a for a in matches
                    if (not expected_size or a['size_bytes'] == int(expected_size.group(1)))
                    and (not expected_sha or a['sha256'].lower() == expected_sha.group(1).lower())]
        if not matching:
            return False, f'Identitate diferită pentru {name}', []
        valid = [(a, artifacts.verify_artifact(a['artifact_id'])) for a in matching]
        art = next((a for a, (ok, _) in valid if ok), None)
        if not art:
            return False, f'Artefact obligatoriu invalid: {name}: {valid[0][1][1]}', []
        verified.append(art)
    for aid in ids:
        art = artifacts.get(aid)
        # A report reference may accompany a named ZIP; the ZIP is the input.
        if art and names and not art['name'].lower().endswith('.zip'):
            continue
        ok, reason = artifacts.verify_artifact(aid)
        if not ok:
            return False, f'Artefact obligatoriu invalid: {aid}: {reason}', []
        verified.append(art)
    return True, 'OK', verified


def _looks_like_partial_json(text):
    """Detect truncated/unclosed JSON fragments so partial captures never mask complete replies."""
    s = str(text or '').strip()
    if not s:
        return False
    if s.count('```') % 2 == 1:
        return True
    if re.match(r'^\s*[\}\]]', s) or re.match(r'^\s*"[A-Za-z0-9_.-]{1,48}"\s*:', s):
        return True
    blocks = re.findall(r'```(?:json)?\s*([\s\S]*?)```', s, re.I)
    has_signal = bool(
        blocks
        or re.search(r'(?:^|\n)\s*\{', s)
        or re.search(r'"(?:missions|pending_missions|status|reasoning|mission_dispositions|report_dispositions|operational_directives)"\s*:', s)
    )
    if not has_signal:
        return False
    for raw in (blocks if blocks else [s]):
        t = str(raw or '').strip()
        if not t:
            continue
        if re.match(r'^\s*[\}\]]', t) or re.match(r'^\s*"[A-Za-z0-9_.-]{1,48}"\s*:', t):
            return True
        curly = 0
        square = 0
        in_str = False
        esc = False
        started = False
        for ch in t:
            if in_str:
                if esc:
                    esc = False
                elif ch == '\\':
                    esc = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
                continue
            if ch == '{':
                curly += 1
                started = True
            elif ch == '}':
                curly -= 1
                if curly < 0:
                    return True
            elif ch == '[':
                square += 1
                started = True
            elif ch == ']':
                square -= 1
                if square < 0:
                    return True
        if in_str or curly != 0 or square != 0:
            return True
        if not started and re.search(r'"(?:missions|pending_missions|status|reasoning)"\s*:', t):
            return True
    return False


def _auto_resolve_covered_deferred_replies(store, decision, missions, now):
    """Archive stale deferred_reply alerts once a newer valid Coordinator turn covers or archives them.

    Never writes report_reply:<rid> (archiving never fabricates delivery receipt).
    """
    if not isinstance(decision, dict) or not decision.get('structured') or decision.get('outcome') == 'UNCERTAIN':
        return
    covered_mids = {m['id'] for m in (missions or []) if isinstance(m, dict) and m.get('id')}
    covered_mids.update(mid for mid in (decision.get('pending_ids') or []) if isinstance(mid, str) and mid)
    covered_mids.update(
        d['id'] for d in (decision.get('mission_dispositions') or [])
        if isinstance(d, dict) and isinstance(d.get('id'), str) and d.get('id')
    )
    archived_rids = {
        d['id'] for d in (decision.get('report_dispositions') or [])
        if isinstance(d, dict) and isinstance(d.get('id'), str) and d.get('id')
    }
    valid_agents = set(store.dynamic_agents())
    rows = store.db.execute("SELECT key, value FROM settings WHERE key LIKE 'deferred_reply:%'").fetchall()
    for row in rows:
        key = row['key']
        val = row['value']
        rest = key.removeprefix('deferred_reply:')
        if ':' not in rest:
            continue
        rid, digest = rest.rsplit(':', 1)
        if not rid or not digest or store.get_setting('report_reply:' + rid):
            continue
        is_archived = rid in archived_rids or bool(store.get_setting('coordinator_report_archive:' + rid))
        raw_rep = store.get_setting('deferred_report:' + rid)
        try:
            rep = json.loads(raw_rep) if raw_rep else None
        except (ValueError, TypeError):
            rep = None
        if not is_archived:
            if not isinstance(rep, dict) or not rep.get('mission_ids'):
                continue
            mids = [mid for mid in rep['mission_ids'] if isinstance(mid, str) and mid]
            if not mids:
                continue
            # Do not discard valid unimported mandates unless retired/covered
            parsed = try_parse_json_missions(val, valid_agents=valid_agents)
            if parsed and parsed.get('missions'):
                unimported = [
                    m['id'] for m in parsed['missions']
                    if store.get(m['id']) is None and not mission_retired(store, m['id']) and m['id'] not in covered_mids
                ]
                if unimported:
                    continue
            all_covered = all(
                (mid in covered_mids)
                or mission_retired(store, mid)
                or ((m := store.get(mid)) is not None and m.get('state') in ('REPORTED', 'ACCEPTED', 'COMPLETED', 'DELIVERED', 'CANCELLED'))
                for mid in mids
            )
            if not all_covered:
                continue
            # Only auto-resolve if the deferred report is no longer waiting on the exact original RESULT_READY hold,
            # OR the newer Coordinator decision explicitly mentioned all its mission IDs.
            if store.held_report_current(rep, followup=True) and not set(mids).issubset(covered_mids):
                continue
        dst_key = f'dismissed_deferred_reply:{rid}:{digest}'
        if not store.get_setting(dst_key):
            store.db.execute('INSERT INTO settings(key,value) VALUES(?,?)', (dst_key, val))
        store.db.execute('DELETE FROM settings WHERE key=?', (key,))
        store.db.execute(
            'INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
            (now, None, 'DEFERRED_REPLY_AUTO_RESOLVED',
             f'{rid}: alertă curățată automat după decizia Coordonatorului (arhivată fără fals ACK).'),
        )


def _norm_url(u):
    return (u or '').split('?')[0].split('#')[0].rstrip('/')


def reconcile_deferred_reply(store, desk, report_id, response_hash, conversation_url,
                             *, operator_verified=False, auto_approve=False, historical=False):
    """Recover a conserved reply only after binding it to the original report."""
    origin = _norm_url(conversation_url)
    coordinator = _norm_url(_read_team_mapping(desk).get('COORDONATOR'))
    if not origin or (origin!=coordinator and not (historical
            and store.get_setting('delivery_origin:'+report_id)==origin
            and store.get_setting('historical_reply:'+report_id+':'+response_hash))):
        raise ValueError('Conversația Coordonatorului nu este cea înregistrată.')
    with store._lock:
        raw = store.get_setting('deferred_report:' + report_id)
        key = 'deferred_reply:' + report_id + ':' + response_hash
        text = store.get_setting(key)
        if store.get_setting('coordinator_report_archive:'+report_id):
            raise ValueError('Raport arhivat; dovezi conservate, fără import.')
        if not raw or not text or hashlib.sha256(text.encode('utf-8')).hexdigest() != response_hash:
            raise ValueError('Raportul sau răspunsul conservat nu corespunde hash-ului.')
        report = json.loads(raw)
        if not isinstance(report,dict) or report.get('id')!=report_id or not (
                report.get('mission_ids') or report_id.startswith('SYNC-') and report.get('mission_ids')==[]):
            raise ValueError('Raportul nu oferă context suficient pentru reconciliere.')
        if not store.get_setting('delivery_intent:' + report_id) or store.get_setting('delivery_origin:' + report_id) != origin:
            raise ValueError('Proveniența livrării raportului nu poate fi verificată.')
        saved_origin = store.get_setting('deferred_reply_origin:' + report_id + ':' + response_hash)
        if saved_origin != origin and not (not saved_origin and operator_verified):
            raise ValueError('Proveniența răspunsului necesită verificarea explicită a operatorului.')
        receipt_key = 'report_reply:' + report_id
        receipt = store.get_setting(receipt_key)
        if receipt:
            if receipt != response_hash:
                raise ValueError('Raportul are deja un alt răspuns înregistrat.')
            return {'added': [], 'skipped': [], 'deduplicated': True}
        if not (store.held_report_current(report,followup=True) or
                report_id.startswith('SYNC-') and report.get('mission_ids')==[]):
            raise ValueError('Rezultatul raportat s-a schimbat sau grupul nu mai este reținut integral.')
        if not operator_verified and store.saved_reply_exists(report_id, dismissed=True):
            raise ValueError('Există un răspuns închis anterior. Verifică manual istoricul.')
        prefix = 'deferred_reply:' + report_id + ':'
        if not operator_verified and store.db.execute(
                "SELECT 1 FROM settings WHERE substr(key,1,?)=? AND key<>? LIMIT 1",
                (len(prefix), prefix, key)).fetchone():
            raise ValueError('Există mai multe răspunsuri. Operatorul trebuie să verifice tura corectă.')
        from nexus_operational_directives import parse, read
        historical=historical or bool(store.get_setting('historical_reply:'+report_id+':'+response_hash))
        exact_turn=bool(historical and saved_origin==origin and
                        store.get_setting('historical_reply:'+report_id+':'+response_hash))
        sent_authority=read(store,'delivery_authority:'+report_id)
        current_seq=read(store,'coordinator_last_receipt').get('authority_seq',0)
        directive_current=bool(origin==coordinator and exact_turn and sent_authority.get('origin')==origin
            and type(sent_authority.get('seq')) is int
            and sent_authority['seq']==current_seq
            and sent_authority.get('hash')==store.get_setting('coordinator_last_hash',''))
        commands,unclear_directive=parse(text)
        extracted = try_parse_json_missions(text, valid_agents=set(store.dynamic_agents()),
                                            expected_report=report)
        if not extracted and exact_turn and (commands or unclear_directive) and not text.lstrip().startswith(('{','```')):
            # An exact reply establishes receipt, but only unchanged authority
            # at the original send permit may change communication policy.
            extracted={'missions':[],'decision':{'outcome':'REPLY_RECEIVED','structured':False}}
        if not extracted:
            # Natural discussion can establish receipt, never execution authority.
            if re.search(r'[{}\[\]]|```|\bmissions\s*:', text, re.I):
                raise ValueError('JSON incomplet sau nevalid. Cere o decizie corectată.')
            explicit = re.fullmatch(r'(?:am primit(?: raportul| rezultatele)?|confirm primirea(?: raportului| rezultatelor)?|recepționat|receptionat|received|acknowledged)[.!]?', text.strip(), re.I)
            if not (operator_verified or explicit):
                raise ValueError('Răspuns liber conservat. Confirmă manual asocierea cu raportul.')
            extracted = {'missions': [], 'decision': {'outcome': 'NO_NEW_MISSIONS'}}
        if extracted.get('decision', {}).get('outcome') == 'UNCERTAIN':
            raise ValueError('Decizia Coordonatorului este contradictorie sau incertă.')
        historical = historical or bool(store.get_setting('historical_reply:' + report_id + ':' + response_hash))
        # Original turn plus unchanged authority baseline makes a late
        # decision current. Without it, existing missing-ID checks still apply.
        baseline_current=directive_current
        if historical and not operator_verified and store.get_setting('auto_sync_coordinator', '1') != '1':
            raise ValueError('Sincronizarea automată este oprită. Răspuns păstrat.')
        if historical and extracted['missions'] and coordinator_execution_paused(store):
            raise ValueError('STOP/PAUSE: mandat istoric conservat, fără import nou.')
        current_historical=baseline_current
        if origin!=coordinator and extracted['missions']:
            raise ValueError('Mandate din conversația anterioară conservate; nu acordă autoritate nouă.')
        if historical and extracted['missions'] and not operator_verified and not baseline_current:
            # Exact historical DOM turn proof alone is not enough: the latest
            # Coordinator decision must explicitly still request these IDs.
            try:
                last = json.loads(store.get_setting('coordinator_last_receipt', '{}'))
            except (TypeError, ValueError):
                last = {}
            ids = {m['id'] for m in extracted['missions']}
            current_historical = bool(
                auto_approve and saved_origin == origin
                and store.get_setting('historical_reply:' + report_id + ':' + response_hash)
                and isinstance(last, dict)
                and last.get('receipt_hash') == store.get_setting('coordinator_last_hash')
                and last.get('receipt_hash')
                and last.get('status') in ('CONTINUE', 'WAITING', 'RESUME_EXISTING_WORK')
                and last.get('outcome') not in ('UNCERTAIN', 'BLOCKED', 'ROADMAP_COMPLET')
                and ids <= set(last.get('pending_missing') or [])
                and all(store.get(mid) is None and not mission_retired(store,mid)
                        for mid in ids))
            if not current_historical:
                raise ValueError('Mandate istorice conservate. Relevanța actuală nu este confirmată; solicită înlocuire.')
        result = store.add_missions(extracted['missions'], source='bridge:json_direct',
                                    auto_approve=auto_approve and bool(saved_origin) and (not historical or current_historical),
                                    report_reply=(receipt_key,response_hash),verified_deferred=report,reply_text=text,
                                    decision=(extracted['decision'] if (directive_current and (commands or unclear_directive))
                                              or (baseline_current and extracted['decision'].get('structured')) else None),
                                    decision_origin=origin,decision_digest=response_hash,
                                    live_directives=directive_current, directive_turn='report:'+report_id)
        result['decision'] = coordinator_receipt(store, extracted, result)
        return result


def _resolve_mission_attachments(store, mission):
    """Resolve verified ArtifactStore attachments from depends_on (ART-* or mission IDs) and prompt mentions."""
    seen = set()
    atts = []

    def _add_art(art):
        if not art or art['artifact_id'] in seen:
            return
        ok, _ = store.artifacts.verify_artifact(art['artifact_id'])
        if ok:
            seen.add(art['artifact_id'])
            atts.append({'artifact_id': art['artifact_id'], 'name': art['name'], 'sha256': art['sha256']})

    deps = mission.get('depends_on')
    if deps:
        try:
            dep_list = json.loads(deps) if isinstance(deps, str) else deps
        except ValueError:
            dep_list = []
        for dep_id in (dep_list or []):
            dep_s = str(dep_id).strip()
            if dep_s.startswith('ART-'):
                _add_art(store.artifacts.get(dep_s))
            elif dep_s:
                for art in store.artifacts.list_for_mission(dep_s):
                    _add_art(art)

    prompt_txt = str(mission.get('prompt') or '')
    if prompt_txt:
        for art in store.artifacts.list_all(limit=100):
            if art['artifact_id'] in prompt_txt or (art.get('name') and art['name'] in prompt_txt):
                _add_art(art)
    return atts


def _read_team_mapping(desk):
    if not desk:
        return {}
    db_path = Path(desk.root) / 'handoff.sqlite3'
    if not db_path.is_file():
        return {}
    conn = sqlite3.connect(str(db_path), timeout=5)
    try:
        conn.row_factory = sqlite3.Row
        return {r['role']: r['url'] for r in conn.execute('SELECT role, url FROM agents')}
    finally:
        conn.close()


class _BridgeHTTPServer(ThreadingHTTPServer):
    daemon_threads = False

    def get_request(self):
        conn, address = super().get_request()
        conn.settimeout(10)
        return conn, address


class LocalBridgeServer:
    """Localhost-only HTTP bridge (127.0.0.1) for optional browser extension integration."""

    def __init__(self, store, desk=None, port=8765, on_change=None, get_model=None, autopilot=None):
        self.store = store
        self.desk = desk
        self.port = int(port)
        self.on_change = on_change
        self.get_model = get_model or (lambda: ORCHESTRATOR_MODEL)
        self.autopilot = autopilot
        if autopilot is not None:
            autopilot._bridge = self
        from nexus_guard_r1 import DomainGuard
        from nexus_executor_resources import ResourceRegistry
        reg = getattr(autopilot, 'resource_registry', None) if autopilot is not None else None
        if reg is None:
            reg = ResourceRegistry(store)
        self.guard = DomainGuard(store, registry=reg)
        if store.get_setting('guard_live_observer', '0') == '1':
            def _live_observer(url, domain):
                if self.guard._resolve_domain(url) != domain:
                    return None
                now_ts = self.guard.clock()
                if domain == 'D1':
                    try:
                        cl = json.loads(store.get_setting('codex_limits_v1', '{}') or '{}')
                    except Exception:
                        cl = {}
                    until = float(cl.get('until') or 0.0)
                    if cl.get('limited') is True or (until and until > now_ts):
                        return None
                reg_chk = reg.check_domain_read_only(domain, now=now_ts) if reg is not None else {'known': False}
                if reg_chk.get('known') and not reg_chk.get('eligible'):
                    return None
                return {'url': url, 'domain': domain, 'available': True, 'at': now_ts}
            self.guard.observer = _live_observer
        self._last_coord_hash = None
        self.dialogue = None
        self.tab_polls = {}
        self._coord_channel = {'available': False, 'stage': 'OFFLINE', 'url': '', 'poll_ts': 0.0, 'available_since': 0.0}
        # Ephemeral diagnostics only. A scan never creates a send intent or receipt.
        self._scan_request = None
        self._scan_status = {}
        self._scan_client = None
        self.delivery_seen = {}
        self.capture_telemetry = {}
        self.operator_stop = OperatorStop(store, lambda: _read_team_mapping(self.desk))
        self.live_previews = {}  # ephemeral, never a result or input to AML
        self.trace = deque(maxlen=150)
        self._trace_lock = threading.Lock()
        self._server = None
        self._thread = None

    def request_history_scan(self, url):
        origin = _norm_url(url)
        if not origin or origin != _norm_url(_read_team_mapping(self.desk).get('COORDONATOR', '')):
            raise ValueError('Conversația Coordonatorului nu este asociată.')
        if not self.autopilot or not self.autopilot.enabled or self.autopilot.pending_report:
            raise ValueError('Este necesar Autopilot activ cu canalul de raportare liber.')
        count = len(self.store.historical_reports(origin))
        if count:
            with self._trace_lock:
                self._scan_status.clear()
                self._scan_request = (origin, time.monotonic() + 35)
        return count

    def _history_poll(self, origin, qs, active):
        # Called only by the mapped Coordinator on a regular poll. Accept no
        # response text or decisions here. Ingest still validates actual replies.
        now = time.monotonic()
        version = qs.get('bridge_version', [''])[0]
        if not re.fullmatch(r'\d{1,3}(?:\.\d{1,3}){2,3}', version):
            version = ''
        codes = {}
        if active and version:
            raw = qs.get('report_checks', [''])[0]
            for part in raw[:420].split(',')[:4]:
                rid, _, reason = part.partition(':')
                if (re.fullmatch(r'(?:REP|SYNC)-[a-zA-Z0-9_-]{1,64}',rid)
                        and reason in {'NOT_VISIBLE', 'PROMPT_MISMATCH', 'DUPLICATE', 'NO_REPLY',
                                       'MULTIPLE_REPLIES', 'NO_ID', 'NO_COPY', 'FILES', 'BUSY',
                                       'STABILIZING', 'REJECTED'}
                        and self.store.get_setting('delivery_origin:' + rid) == origin):
                    codes[rid] = (now, reason)
        with self._trace_lock:
            if not active or not self._scan_client or self._scan_client[0:2] != (origin, version):
                self._scan_status.clear()
            self._scan_client = (origin, version, now, qs.get('observe') == ['1'])
            if codes:
                self._scan_status.update(codes)
                self._scan_status = dict(list(self._scan_status.items())[-12:])
            if self._scan_request:
                target, expires = self._scan_request
                if not active or origin != target or now >= expires:
                    self._scan_request = None
                elif version and qs.get('observe') != ['1'] and not self.autopilot.pending_report:
                    self._scan_request = None
                    return True
        return False

    def report_scan_status(self, url, rid):
        with self._trace_lock:
            now = time.monotonic()
            client = self._scan_client
            if not client or client[0] != _norm_url(url) or now - client[2] > 45:
                return 'OFFLINE'
            if not client[1]:
                return 'OLD_BRIDGE'
            if client[3]:
                return 'BUSY'
            ts, code = self._scan_status.get(rid, (0, 'WAITING'))
            return code if now - ts <= 100 else 'WAITING'

    def record_trace(self, source, detail, *, agent='', mission_id='', mission_ids=(), delivery_id=''):
        with self._trace_lock:
            if delivery_id and any(t.get('delivery_id') == delivery_id and t['source'] == source for t in self.trace):
                return
            self.trace.append({
                'ts': time.time(), 'source': str(source), 'detail': str(detail), 'agent': agent,
                'mission_id': mission_id, 'mission_ids': tuple(mission_ids), 'delivery_id': delivery_id,
            })

    def get_trace(self, limit=100):
        with self._trace_lock:
            items = list(self.trace)
        return list(reversed(items[-limit:]))

    def start(self):
        if self._server:
            return
        bridge = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                return

            def _trusted_origin(self):
                origins = self.headers.get_all('Origin') or []
                if self.client_address[0] not in ('127.0.0.1', '::1'):
                    return False
                if self.headers.get_all('Host') not in ([f'127.0.0.1:{bridge.port}'], [f'localhost:{bridge.port}']):
                    return False
                if not origins:
                    return self.headers.get('Sec-Fetch-Site') not in ('cross-site', 'same-site')
                raw_ids = os.environ.get('NEXUS_BRIDGE_EXTENSION_ID', '') or bridge.store.get_setting('bridge_extension_ids', '')
                allowed_exts = {eid.strip() for eid in str(raw_ids).split(',') if re.fullmatch('[a-p]{32}', eid.strip())}
                return len(origins) == 1 and (
                    origins[0] == f'http://127.0.0.1:{bridge.port}' or
                    any(origins[0] == 'chrome-extension://' + eid for eid in allowed_exts))

            def _turn(self, body, register=False, result=None):
                store = bridge.store
                url = _norm_url(body.get('conversation_url'))
                user = body.get('user_msg_id')
                assistant = body.get('msg_id')
                def valid(value):
                    return isinstance(value, str) and re.fullmatch('[a-zA-Z0-9._:~-]{1,180}', value)

                with store._lock:
                    if (not url or url != _norm_url(_read_team_mapping(bridge.desk).get('COORDONATOR'))
                            or not valid(user) or body.get('source_delivery') or body.get('report_id')):
                        raise ValueError('Tură independentă neidentificată.')
                    key = 'control_turn'
                    used = 'control_seen:' + hashlib.sha256((url+'|'+user).encode()).hexdigest()
                    prior = json.loads(store.get_setting(key, '{}'))
                    now = time.time()
                    authority = store.get_setting('coordinator_last_receipt', '')
                    signature = hashlib.sha256((authority or '').encode()).hexdigest()
                    if register:
                        request = body.get('request_id')
                        if request is not None and not valid(request):
                            raise ValueError('Invalid request ID')
                        if (request and request == prior.get('request') and not assistant
                                and body.get('phase') == 'pending_user' and prior.get('user') == user
                                and prior.get('url') == url and prior.get('authority') == signature
                                and 0 <= now-prior['at'] <= 30):
                            return prior['witness']
                        if store.get_setting(used) or assistant or body.get('phase') != 'pending_user':
                            raise ValueError('Tură veche sau deja finalizată.')
                        turn = dict(user=user, url=url, request=request, at=now, witness=uuid.uuid4().hex, authority=signature)
                        with store.db:
                            store.db.executemany('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)',
                                                 [(used, '1'), (key, json.dumps(turn))])
                        return turn['witness']
                    fingerprint = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
                    receipt_key = 'control_commit:' + fingerprint
                    saved = store.get_setting(receipt_key)
                    if saved:
                        return json.loads(saved)
                    if (not valid(assistant) or assistant == user or prior.get('user') != user
                            or prior.get('url') != url or (result is None and prior.get('authority') != signature)
                            or prior.get('witness') != body.get('witness')
                            or not 0 <= now-prior['at'] <= 300
                            or body.get('completion') not in ('copy', 'feedback')):
                        raise ValueError('Tură neconfirmată. Verificare operator necesară.')
                    seen = 'control_seen:' + hashlib.sha256((url+'|'+assistant).encode()).hexdigest()
                    if store.get_setting(seen):
                        raise ValueError('Răspuns vechi.')
                    if result is not None:
                        # The caller owns BEGIN IMMEDIATE. Never nest a connection context here.
                        store.db.executemany('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)',
                                             [(seen, '1'), (key, '{}'), (receipt_key, json.dumps(result))])

            def _cors(self):
                origin = self.headers.get('Origin', '')
                if origin and self._trusted_origin():
                    self.send_header('Access-Control-Allow-Origin', origin)
                    self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
                    self.send_header('Access-Control-Allow-Headers', 'Content-Type')
                    self.send_header('Access-Control-Allow-Private-Network', 'true')

            def _send_json(self, code, obj):
                data = json.dumps(obj, ensure_ascii=False).encode('utf-8')
                self.send_response(code)
                self._cors()
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _read_json(self):
                length = int(self.headers.get('Content-Length', '0') or '0')
                if length <= 0 or length > 2 * 1024 * 1024:
                    raise ValueError('Payload invalid sau prea mare.')
                raw = self.rfile.read(length).decode('utf-8')
                return json.loads(raw)

            def do_OPTIONS(self):
                if not self._trusted_origin():
                    return self._send_json(403, {'ok': False, 'error': 'Origin denied'})
                self.send_response(204)
                self._cors()
                self.end_headers()

            def do_GET(self):
                if not self._trusted_origin():
                    return self._send_json(403, {'ok': False, 'error': 'Origin denied'})
                parsed = urlsplit(self.path)
                if parsed.path == '/api/status':
                    missions = bridge.store.list_missions()
                    team = _read_team_mapping(bridge.desk)
                    self._send_json(
                        200,
                        {
                            'ok': True,
                            'model': bridge.get_model(),
                            'missions_count': len(missions),
                            'team': team,
                        },
                    )
                    return
                if parsed.path.startswith('/api/artifact/'):
                    art_id = parsed.path.split('/api/artifact/', 1)[1].strip()
                    ok, err = bridge.store.artifacts.verify_artifact(art_id)
                    if not ok:
                        self._send_json(404, {'ok': False, 'error': err})
                        return
                    art = bridge.store.artifacts.get(art_id)
                    raw_bytes = Path(art['file_path']).read_bytes()
                    mime, _ = mimetypes.guess_type(art['name'])
                    self._send_json(
                        200,
                        {
                            'ok': True,
                            'artifact_id': art['artifact_id'],
                            'name': art['name'],
                            'sha256': art['sha256'],
                            'size_bytes': art['size_bytes'],
                            'mime': mime or 'application/octet-stream',
                            'content_b64': base64.b64encode(raw_bytes).decode('ascii'),
                        },
                    )
                    return
                if parsed.path == '/api/chat/continuity':
                    qs = parse_qs(parsed.query)
                    role = str(qs.get('role', ['COORDONATOR'])[0] or 'COORDONATOR').strip()
                    snap_path, snap_txt = generate_continuity_snapshot(bridge.store, desk=bridge.desk, role=role)
                    self._send_json(200, {'ok': True, 'role': role, 'snapshot_path': str(snap_path), 'snapshot_text': snap_txt})
                    return
                if parsed.path == '/api/autopilot/poll':
                    qs = parse_qs(parsed.query)
                    tab_url = _norm_url(qs.get('url', [''])[0])
                    team = _read_team_mapping(bridge.desk)
                    role = None
                    for r, u in team.items():
                        if _norm_url(u) == tab_url and tab_url:
                            role = r
                            break
                    auto_on = bool(bridge.autopilot and bridge.autopilot.enabled)
                    is_hb = (qs.get('heartbeat', ['0'])[0] == '1')
                    hb_stage = str(qs.get('stage', [''])[0] or '').strip()
                    hb_mid = str(qs.get('mission_id', [''])[0] or '').strip()
                    payload = {'ok': True, 'autopilot': auto_on, 'role': role, 'action': 'idle'}
                    payload['control_paused'] = coordinator_execution_paused(bridge.store)
                    payload['live_preview'] = bool(role and auto_on and bridge.store.get_setting('brain_live_preview', '0') == '1')
                    browser_worker = (
                        role in WORKER_AGENTS or bridge.store.is_dynamic_browser_agent(role)
                    ) and not role.startswith('CODEX') and role not in ('OLLAMA_LOCAL', 'NEMOTRON')
                    resume_attempt = qs.get('resume_attempt', [''])[0]
                    active = []
                    scan_requested = (not is_hb and role == 'COORDONATOR'
                                      and bridge._history_poll(tab_url, qs, auto_on))
                    if browser_worker:
                        active = [
                            m for m in bridge.store.list_missions('DISPATCHED', include_local_chat=False)
                            if m['agent'] == role and not mission_retired(bridge.store,m['id'])
                        ]
                        if active:
                            payload['dispatched_mission_id'] = active[0]['id']
                            payload['dispatched_attempt_id'] = active[0]['attempt_id']
                    rotating = (qs.get('chat_limit') == ['1'] or nexus_rotation.pending(bridge.store, role, tab_url))
                    from nexus_operational_directives import quiet, outbound_allowed
                    quiet_blocked = bool(
                        role == 'COORDONATOR' and quiet(bridge.store)
                        and not nexus_rotation._coordinator_quiet_report_ready(bridge)
                    )
                    payload['coordinator_quiet'] = quiet_blocked
                    recovery_poll=qs.get('recovery_only')==['1']
                    gate = {'allowed': False}
                    if role and (not is_hb or 'caps' in qs):
                        fields = {k: v[0] for k, v in qs.items() if len(v) == 1}
                        gate = bridge.guard.check(tab_url, fields)
                    payload['guard'] = gate
                    if not gate['allowed']:
                        qs['observe'] = ['1']
                        qs['guard_hold'] = ['1']
                    if recovery_poll:
                        if auto_on:
                            payload['action']='recover_original'
                            payload['recoverable']=bridge.store.recovery_candidates(tab_url)
                            payload['historical_reports']=bridge.store.historical_reports(tab_url)
                    elif rotating and not quiet_blocked:
                        payload['action'] = 'rotation_pending'
                    elif is_hb:
                        payload['action'] = 'heartbeat'
                        hb_delivery = qs.get('delivery_id', [''])[0]
                        if hb_delivery and any(m['id'] == hb_mid and m['attempt_id'] == hb_delivery for m in active):
                            with bridge._trace_lock:
                                bridge.delivery_seen[hb_delivery] = time.time()
                            with bridge.store._lock:
                                bridge.store._browser_seen[hb_delivery] = (time.time(), hb_stage)
                        if role == 'COORDONATOR' and bridge.autopilot and hb_delivery and hb_delivery == hb_mid:
                            bridge.autopilot.note_report_observation(hb_delivery, hb_stage)
                            if hb_stage == 'PROMPT_OBSERVED':
                                observed_key = 'delivery_observed:' + hb_delivery
                                if not bridge.store.get_setting(observed_key):
                                    bridge.store.set_setting(observed_key, json.dumps({
                                        'at': time.time(),
                                        'stage': hb_stage,
                                        'conversation_url': _norm_url(tab_url),
                                    }, ensure_ascii=False))
                                    bridge.store.log(
                                        None, 'REPORT_MESSAGE_OBSERVED',
                                        f'{hb_delivery}: prompt observat în conversația Coordonatorului.',
                                    )
                        if hb_stage.startswith('ERR:'):
                            bridge.store.log(hb_mid or None, 'BRIDGE_SEND_ERR', f'{role or "TAB"}: {hb_stage[4:]}')
                        if hb_stage == 'PROMPT_OBSERVED' and role:
                            delivery = qs.get('delivery_id', [''])[0]
                            rep = bridge.autopilot.pending_report if bridge.autopilot and role == 'COORDONATOR' else None
                            worker_match = any(m['id'] == hb_mid and m['attempt_id'] == delivery for m in active)
                            if delivery and worker_match:
                                bridge.record_trace(
                                    hb_stage, 'Promptul misiunii a fost observat în conversație.',
                                    agent=role, mission_id=hb_mid, delivery_id=delivery,
                                )
                            elif delivery and rep and rep['id'] == hb_mid == delivery:
                                bridge.record_trace(
                                    hb_stage, 'Raportul a fost observat în conversația Coordonatorului.',
                                    agent=role, mission_ids=rep.get('mission_ids') or (), delivery_id=delivery,
                                )
                    elif auto_on and role == 'COORDONATOR':
                        rep = bridge.autopilot.pending_report
                        if (rep and rep['id'].startswith('CODEX-QUOTA-') and not rep.get('mission_ids')
                                and not bridge.store.get_setting('delivery_intent:' + rep['id'])):
                            bridge.autopilot.defer_pending_report(rep['id'], 'Notificare cotă veche; înlocuită de informarea periodică.')
                            rep = None
                        if (rep and rep['id'].startswith('DLG-')
                                and not bridge.store.get_setting('delivery_intent:' + rep['id'])
                                and (not bridge.dialogue or not bridge.dialogue.current(rep, tab_url))):
                            bridge.autopilot.defer_pending_report(rep['id'], 'Consultare oprită înainte de trimitere. Context schimbat.')
                            rep = None
                        from nexus_continuity_supervisor import explicit_standby
                        if rep and (not outbound_allowed(bridge.store,rep) or (
                                rep['id'].startswith('SYNC-') and not rep.get('operator_requested')
                                and not bridge.store.get_setting('delivery_intent:'+rep['id'])
                                and explicit_standby(bridge.store))):
                            bridge.autopilot.supervise_pending_report(time.time())
                            rep = None
                        # A guard hold can only reduce dispatch. Keep saved replies,
                        # original-turn reconciliation and mission evidence available.
                        if (rep and qs.get('guard_hold') == ['1'] and not rep.get('recovery_only')
                                and not bridge.store.get_setting('delivery_intent:' + rep['id'])
                                and not bridge.store.get_setting('report_reply:' + rep['id'])):
                            # Older clients have no guard_standby receiver.
                            from nexus_guard_r1 import CAPS, VERSION as GUARD_VERSION
                            current = qs.get('caps') == [CAPS] and qs.get('bridge_version') == [GUARD_VERSION]
                            payload.update(action='guard_standby' if current else 'watch_coordinator')
                        elif rep:
                            payload['recovery_only'] = bool(rep.get('recovery_only'))
                            saved = bool(bridge.store.get_setting('report_reply:' + rep['id']))
                            payload.update({'action': 'send_report', 'report_id': rep['id'], 'text': rep['text'], 'reply_saved': saved, 'intent_saved': bool(bridge.store.get_setting('delivery_intent:' + rep['id']))})
                            bridge.record_trace('BRIDGE_DISPATCH', f"COORDONATOR <- send_report {rep['id']} ({', '.join(rep.get('mission_ids') or [])})", agent='COORDONATOR', mission_ids=rep.get('mission_ids') or ())
                        else:
                            payload.update({'action': 'watch_coordinator'})
                            if (scan_requested or qs.get('scan_reports') == ['1']) and qs.get('observe') != ['1']:
                                payload['historical_reports'] = bridge.store.historical_reports(tab_url)
                    elif auto_on and browser_worker:
                        observe = qs.get('observe', ['0'])[0] == '1'
                        recover_active = qs.get('recover_active', ['0'])[0] == '1'
                        protocol = qs.get('protocol', [''])[0]
                        def proven_not_clicked(m):
                            return bool(protocol == '0912' and m and bridge.store.get_setting('delivery_protocol:' + m['attempt_id']) == tab_url
                                        and not bridge.store.get_setting('delivery_intent:' + m['attempt_id']))
                        nxt = next((m for m in active if m['attempt_id'] == resume_attempt), None)
                        recovery_only = False
                        if nxt is not None and observe and not recover_active:
                            nxt = None
                        if nxt is None and active and recover_active:
                            candidate = active[0]
                            aid = candidate['attempt_id']
                            with bridge._trace_lock:
                                seen = bridge.delivery_seen.get(aid, candidate.get('dispatched_at') or candidate['updated'])
                                if time.time() - seen >= 45:
                                    nxt = candidate
                                    recovery_only = not proven_not_clicked(candidate)
                                    bridge.delivery_seen[aid] = time.time()
                        if not active and not observe and gate['allowed']:
                            nxt = bridge.store.next_for_agent(role, claim=True)
                            if nxt and protocol == '0912':
                                bridge.store.set_setting('delivery_protocol:' + nxt['attempt_id'], tab_url)
                        # A positively unclicked attempt waits for an available composer.
                        if nxt and observe and not recovery_only and not bridge.store.get_setting('delivery_intent:' + nxt['attempt_id']):
                            with bridge.store._lock:
                                stage = 'GENERATION_ACTIVE' if hb_stage == 'GENERATION_ACTIVE' else 'WAITING_UI_READY'
                                bridge.store._browser_seen[nxt['attempt_id']] = (time.time(), stage)
                            nxt = None
                        if nxt:
                            with bridge._trace_lock:
                                bridge.delivery_seen[nxt['attempt_id']] = time.time()
                            with bridge.store._lock:
                                bridge.store._browser_seen[nxt['attempt_id']] = (time.time(), 'CLAIMED')
                            if bridge.on_change:
                                bridge.on_change()
                            atts = _resolve_mission_attachments(bridge.store, nxt)
                            p_txt = browser_delivery_prompt(nxt, bridge.store)
                            payload.update({'action': 'send_prompt', 'mission_id': nxt['id'], 'attempt_id': nxt['attempt_id'], 'prompt': p_txt, 'attachments': atts, 'recovery_only': recovery_only or bool(bridge.store.get_setting('delivery_intent:' + nxt['attempt_id']))})
                            bridge.record_trace('BRIDGE_DISPATCH', f"{role} <- send_prompt {nxt['id']} ({len(atts)} atașamente)", agent=role, mission_id=nxt['id'])
                    # Old mapped tabs are recovery-only, never given a role or dispatch.
                    if auto_on and not is_hb and hb_stage!='GENERATION_ACTIVE' and not recovery_poll:
                        if role and qs.get('scan_reports')==['1']:
                            payload['recovery_origins']=bridge.store.original_recovery_origins(team.values())
                        if not role or browser_worker:
                            payload['recoverable']=bridge.store.recovery_candidates(tab_url)
                        if not role:
                            payload['historical_reports']=bridge.store.historical_reports(tab_url)
                            if payload.get('recoverable') or payload.get('historical_reports'):
                                payload['action']='recover_original'
                        elif (role=='COORDONATOR' and qs.get('observe')!=['1']
                                and not bridge.autopilot.pending_report
                                and (scan_requested or qs.get('scan_reports')==['1'])):
                            payload['historical_reports']=bridge.store.historical_reports(tab_url)
                        if role == 'COORDONATOR' and qs.get('observe') != ['1'] and not rotating:
                            target = qs.get('history_target', [''])[0]
                            if (re.fullmatch(r'(?:REP|SYNC)-[A-Za-z0-9_-]{1,64}', target)
                                    and bridge.store.get_setting('auto_sync_coordinator', '1') == '1'):
                                matches = bridge.store.historical_reports(tab_url, target=target)
                                if matches:
                                    others = payload.get('historical_reports', [])
                                    # Keep the regular page intact so a continuously
                                    # visible but invalid target cannot starve item 4.
                                    payload['historical_reports'] = matches + [
                                        r for r in others if r['id'] != target]
                    raw_diag = qs.get('ui_diag', [''])[0]
                    try:
                        screen_signals = normalize_screen_signals(json.loads(raw_diag)) if role and 0 < len(raw_diag) <= 512 else {}
                    except (ValueError, TypeError):
                        screen_signals = {}
                    # The normal poll may claim a new mission AFTER the UI observation.
                    # Only a heartbeat tied to the current attempt links evidence to a mission.
                    observed_attempt = qs.get('delivery_id', [''])[0]
                    screen_mid = hb_mid if is_hb and observed_attempt and any(
                        m['id'] == hb_mid and m['attempt_id'] == observed_attempt for m in active
                    ) else ''
                    with bridge._trace_lock:
                        now_poll = time.time()
                        bridge.tab_polls[role or 'UNMAPPED'] = {
                            'ts': now_poll,
                            'action': payload.get('action', 'idle'),
                            'stage': hb_stage,
                            'screen_signals': screen_signals,
                            'screen_mission_id': screen_mid,
                            'screen_attempt_id': observed_attempt if screen_mid else '',
                            'mission_id': hb_mid or payload.get('mission_id') or payload.get('dispatched_mission_id') or payload.get('report_id') or '',
                            'url': tab_url,
                        }
                        if role == 'COORDONATOR':
                            avail_now = (hb_stage in ('', 'IDLE') and not rotating and qs.get('observe') != ['1'])
                            prev_ch = getattr(bridge, '_coord_channel', {})
                            avail_since = float(prev_ch.get('available_since') or 0.0)
                            norm_tab = _norm_url(tab_url)
                            if avail_now and (not prev_ch.get('available') or prev_ch.get('url') != norm_tab):
                                avail_since = now_poll
                            bridge._coord_channel = {
                                'available': avail_now,
                                'stage': 'ROTATING' if rotating else (hb_stage or 'IDLE'),
                                'url': norm_tab,
                                'poll_ts': now_poll,
                                'available_since': avail_since if avail_now else 0.0,
                            }
                    bridge.operator_stop.expire()
                    if screen_mid and screen_signals.get('generating') is True and not screen_signals.get('dialog'):
                        offer = bridge.operator_stop.offer(screen_mid, observed_attempt, tab_url)
                        if offer:
                            payload['operator_stop'] = offer
                    self._send_json(200, payload)
                    return
                if parsed.path == '/api/worker/next':
                    qs = parse_qs(parsed.query)
                    agent = (qs.get('agent', [''])[0] or '').strip().upper()
                    claim = (qs.get('claim', ['0'])[0] == '1')
                    if agent not in WORKER_AGENTS and not bridge.store.is_dynamic_browser_agent(agent):
                        self._send_json(400, {'ok': False, 'error': 'Agent invalid'})
                        return
                    nxt = bridge.store.next_for_agent(agent, claim=claim)
                    if nxt and claim and bridge.on_change:
                        bridge.on_change()
                    self._send_json(200, {'ok': True, 'mission': nxt})
                    return
                self._send_json(404, {'ok': False, 'error': 'Not found'})

            def do_POST(self):
                if not self._trusted_origin():
                    return self._send_json(403, {'ok': False, 'error': 'Origin denied'})
                parsed = urlsplit(self.path)
                try:
                    body = self._read_json()
                    if parsed.path == '/api/coordinator/reconcile_deferred':
                        if self.client_address[0] not in ('127.0.0.1', '::1') or self.headers.get('Origin'):
                            raise ValueError('Reconcilierea operatorului este permisă numai local.')
                        if body.get('confirm') != 'VERIFICAT':
                            raise ValueError('Confirmarea explicită VERIFICAT este necesară.')
                        result = reconcile_deferred_reply(
                            bridge.store, bridge.desk, str(body.get('report_id') or ''),
                            str(body.get('response_hash') or ''), body.get('conversation_url'),
                            operator_verified=True)
                        report_id = str(body.get('report_id') or '')
                        if (
                            bridge.autopilot and bridge.autopilot.pending_report
                            and bridge.autopilot.pending_report.get('id') == report_id
                        ):
                            bridge.autopilot.ack_report(report_id)
                        if bridge.on_change:
                            bridge.on_change()
                        self._send_json(200, {'ok': True, 'reconciled': True, **result})
                        return
                    if parsed.path == '/api/coordinator/local_hold':
                        status = body.get('status')
                        if (self.headers.get('Origin') or body.get('confirm') != 'VERIFICAT'
                                or status not in ('STOP', 'PAUSE')):
                            raise ValueError('Local operator confirmation required')
                        store = bridge.store
                        with store._lock, store.db:
                            store.db.execute('BEGIN IMMEDIATE')
                            old = json.loads(store.get_setting('coordinator_last_receipt', '{}'))
                            if old.get('control_status') == 'STOP':
                                status = 'STOP'
                            old.update(control_status=status, authority_seq=old.get('authority_seq', 0)+1)
                            store.db.executemany('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)',
                                [('coordinator_last_receipt', json.dumps(old)), ('control_turn', '{}')])
                            store.db.execute('INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
                                             (time.time(), None, 'GUARD_CONTROL', status))
                        return self._send_json(200, dict(ok=True, status=status))
                    if parsed.path == '/api/coordinator/turn':
                        return self._send_json(200, {'ok': True, 'witness': self._turn(body, True)})
                    if parsed.path == '/api/coordinator/ingest':
                        text = str(body.get('text', '')).strip()
                        if not text:
                            raise ValueError('Textul de la Coordonator este gol.')
                        coord_url = _read_team_mapping(bridge.desk).get('COORDONATOR')
                        origin_url = body.get('conversation_url')
                        if origin_url and (not coord_url or _norm_url(origin_url) != _norm_url(coord_url)):
                            rid=str(body.get('report_id') or '').strip()
                            if not (body.get('historical') is True and rid
                                    and bridge.store.get_setting('delivery_origin:'+rid)==_norm_url(origin_url)
                                    and bridge.store.get_setting('deferred_report:'+rid)):
                                raise ValueError('Conversația nu este Coordonatorul înregistrat.')
                        h = hashlib.sha256(text.encode('utf-8')).hexdigest()
                        report_id = str(body.get('report_id') or '').strip()
                        receipt_key = f'report_reply:{report_id}' if report_id else None
                        receipt = bridge.store.get_setting(receipt_key) if receipt_key else None
                        source_delivery = report_id or str(body.get('source_delivery') or '')
                        historical = body.get('historical') is True
                        if historical:
                            raw = bridge.store.get_setting('deferred_report:' + report_id)
                            if (not bridge.autopilot or not bridge.autopilot.enabled or not origin_url
                                    or not raw or not report_id.startswith(('REP-','SYNC-'))
                                    or body.get('source_delivery', report_id) != report_id
                                    or not isinstance(body.get('msg_id'), str) or not body['msg_id'].strip()
                                    or len(body['msg_id']) > 180 or body['msg_id'] == body.get('prev_msg_id')
                                    or not body.get('prompt') or json.loads(raw).get('text') != body['prompt']
                                    or bridge.store.get_setting('delivery_origin:' + report_id) != _norm_url(origin_url)
                                    or not bridge.store.get_setting('delivery_intent:' + report_id)):
                                raise ValueError('Tura istorică nu corespunde raportului original.')
                        if not report_id and source_delivery and bridge.store.get_setting('report_reply:' + source_delivery):
                            self._send_json(200, {'ok': True, 'deduplicated': True, 'added': [], 'skipped': [],
                                'decision': {'message': 'Tură deja înregistrată. Niciun import nou.'}})
                            return
                        if source_delivery and not receipt and bridge.store.get_setting('deferred_report:' + source_delivery):
                            if bridge.store.saved_reply_exists(source_delivery, dismissed=True):
                                self._send_json(200, {'ok': False, 'deferred_reply': True, 'error': 'Răspuns închis anterior. Verifică manual istoricul.'})
                                return
                            if not historical and _looks_like_partial_json(text):
                                bridge.store.log(None, 'DEFERRED_REPLY_PARTIAL_IGNORED', source_delivery + ': fragment JSON incomplet ignorat')
                                self._send_json(200, {'ok': False, 'deferred_reply': True, 'partial_ignored': True,
                                    'report_id': source_delivery, 'response_hash': h,
                                    'error': 'Captură JSON incompletă ignorată; aștept răspunsul complet.'})
                                return
                            # All three evidence fields must survive together. A
                            # lone historical marker would hide a recoverable turn.
                            suffix=source_delivery+':'+h
                            evidence=[('deferred_reply:'+suffix,text)]
                            if report_id == source_delivery and origin_url and (_norm_url(origin_url)==_norm_url(coord_url)
                                    or historical and bridge.store.get_setting('delivery_origin:'+report_id)==_norm_url(origin_url)):
                                evidence.append(('deferred_reply_origin:'+suffix,_norm_url(origin_url)))
                            if historical:
                                evidence.append(('historical_reply:'+suffix,str(body['msg_id'])[:180]))
                            with bridge.store._lock,bridge.store.db:
                                if historical and report_id == source_delivery:
                                    valid_agents = set(bridge.store.dynamic_agents())
                                    if try_parse_json_missions(text, valid_agents=valid_agents) is not None:
                                        prefix = 'deferred_reply:' + source_delivery + ':'
                                        prior_rows = bridge.store.db.execute(
                                            "SELECT key, value FROM settings WHERE substr(key,1,?)=? AND key<>?",
                                            (len(prefix), prefix, 'deferred_reply:' + suffix),
                                        ).fetchall()
                                        msg_id_val = str(body['msg_id'])[:180]
                                        for prow in prior_rows:
                                            old_h = prow['key'].removeprefix(prefix)
                                            old_hist = bridge.store.get_setting('historical_reply:' + source_delivery + ':' + old_h)
                                            if old_hist and old_hist != msg_id_val:
                                                continue
                                            if try_parse_json_missions(prow['value'], valid_agents=valid_agents) is None:
                                                old_sfx = source_delivery + ':' + old_h
                                                bridge.store.db.execute(
                                                    'INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)',
                                                    ('superseded_deferred_reply:' + old_sfx, prow['value']),
                                                )
                                                bridge.store.db.executemany(
                                                    'DELETE FROM settings WHERE key=?',
                                                    [('deferred_reply:' + old_sfx,),
                                                     ('deferred_reply_origin:' + old_sfx,),
                                                     ('historical_reply:' + old_sfx,)],
                                                )
                                                bridge.store.db.execute(
                                                    'INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
                                                    (time.time(), None, 'DEFERRED_REPLY_PROMOTED',
                                                     f'{source_delivery}: captura completă a înlocuit fragmentul anterior ({old_h[:8]} -> {h[:8]})'),
                                                )
                                bridge.store.db.executemany('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)',evidence)
                            try:
                                if not report_id or not historical:
                                    raise ValueError('Răspuns conservat; aștept verificarea automată a turei exacte.')
                                result = reconcile_deferred_reply(bridge.store, bridge.desk, source_delivery, h,
                                    origin_url, auto_approve=bool(bridge.autopilot and bridge.autopilot.enabled), historical=historical)
                            except (ValueError, KeyError, TypeError) as exc:
                                reason = str(exc)[:240] if isinstance(exc, ValueError) and not isinstance(exc, json.JSONDecodeError) else 'Date invalide. Verifică raportul conservat.'
                                if report_id and bridge.autopilot and (bridge.autopilot.pending_report or {}).get('id') == report_id:
                                    bridge.autopilot.defer_pending_report(report_id, reason)
                                if report_id:
                                    bridge.store.log(None, 'DEFERRED_REPLY_REVIEW', report_id + ': ' + reason)
                                if bridge.on_change:
                                    bridge.on_change()
                                self._send_json(200, {'ok': False, 'deferred_reply': True,
                                    'report_id': source_delivery, 'response_hash': h,
                                    'error': 'Răspuns tardiv păstrat. ' + reason})
                                return
                            if (
                                bridge.autopilot and bridge.autopilot.pending_report
                                and bridge.autopilot.pending_report.get('id') == source_delivery
                            ):
                                bridge.autopilot.ack_report(source_delivery)
                            if bridge.on_change:
                                bridge.on_change()
                            self._send_json(200, {'ok': True, 'reconciled': True, **result})
                            return
                        # A distinct operator review notice is diagnostic only. Its
                        # response is never a new mandate or a roadmap decision.
                        if source_delivery.startswith('REVIEW-'):
                            rid = source_delivery
                            ap = bridge.autopilot
                            if not ap or not origin_url or _norm_url(origin_url) != _norm_url(coord_url):
                                raise ValueError('Răspunsul de verificare necesită conversația Coordonatorului.')
                            with ap._lock, bridge.store._lock:
                                old = bridge.store.get_setting('report_reply:'+rid)
                                rep = ap.pending_report
                                if old and old != h:
                                    bridge.store.set_setting('deferred_reply:'+rid+':'+h,text)
                                    self._send_json(200, {'ok':False,'deferred_reply':True,'error':'Răspuns ulterior păstrat; fără import de mandate.'})
                                    return
                                if not old:
                                    if (not rep or rep['id'] != rid or not rep.get('review_target') or
                                            not bridge.store.get_setting('delivery_intent:'+rid) or
                                            bridge.store.get_setting('delivery_origin:'+rid) != _norm_url(origin_url)):
                                        raise ValueError('Notificarea de verificare nu are o livrare autorizată.')
                                    with bridge.store.db:
                                        bridge.store.db.executemany('INSERT INTO settings(key,value) VALUES(?,?)',
                                            [('report_reply:'+rid,h),('review_reply_text:'+rid,text)])
                                        bridge.store.db.execute('INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
                                            (time.time(),rep['review_target'],'REVIEW_NOTICE_REPLY',text[:1200]))
                            if bridge.on_change:
                                bridge.on_change()
                            self._send_json(200,{'ok':True,'parsed':0,'added':[],'skipped':[],'deduplicated':bool(old),
                                'decision':{'message':'Răspuns de verificare păstrat; nicio misiune importată.','reason':'Notificare separată; raportul anterior rămâne neconfirmat.'}})
                            return
                        if report_id and not receipt:
                            active_report = getattr(bridge.autopilot, 'pending_report', None) or {}
                            if active_report.get('id') != report_id:
                                raise ValueError('Raportul nu este în așteptare.')
                            if active_report.get('mission_ids') or report_id.startswith(('OPMSG-', 'DLG-', 'SYNC-')):
                                if (not origin_url or not bridge.store.get_setting('delivery_intent:' + report_id)
                                        or bridge.store.get_setting('delivery_origin:' + report_id) != _norm_url(origin_url)):
                                    raise ValueError('Lipsește legătura cu tura raportului. Nu confirm livrarea.')
                                versions = active_report.get('result_versions') or {}
                                if any(not (m := bridge.store.get(mid)) or m['updated'] != versions.get(mid)
                                       for mid in active_report.get('mission_ids') or []):
                                    bridge.autopilot.defer_pending_report(report_id, 'Rezultate modificate înainte de răspuns.')
                                    raise ValueError('Rezultate modificate. Verificare manuală necesară.')
                        if receipt and receipt != h:
                            raise ValueError('Raportul are deja un alt răspuns înregistrat.')
                        if not report_id and origin_url:
                            saved = self._turn(body)
                            if saved:
                                return self._send_json(200, dict(ok=True, deduplicated=True,
                                    added=saved['added'], skipped=saved['skipped'], decision=saved['receipt']))
                        # Unmapped diagnostic traffic must not consume the
                        # deduplication identity of a later authorized turn.
                        if receipt == h:
                            previous = try_parse_json_missions(text) or {'missions': []}
                            info = coordinator_receipt(bridge.store, previous, {
                                'added': [], 'skipped': [m['id'] for m in previous['missions']]
                            })
                            self._send_json(200, {'ok': True, 'parsed': len(previous['missions']),
                                                  'added': [], 'skipped': [], 'deduplicated': True,
                                                  'decision': info})
                            return
                        auto_approve = bool(body.get('auto_approve', False)) or bool(bridge.autopilot and bridge.autopilot.enabled)
                        dialog = bridge.dialogue
                        live = bool(dialog and origin_url and _norm_url(origin_url) == _norm_url(coord_url)
                                    and not historical and dialog.enabled())
                        if body.get('structured_only') or report_id or origin_url:
                            extracted = None
                            if live and '"executors"' in text and '"NEXUS"' in text:
                                from aml.delegation import resolve_delegations
                                extracted = resolve_delegations(text, store=bridge.store,
                                                                available=dialog.b.dialogue_executors())
                            if extracted is None:
                                extracted = try_parse_json_missions(text, valid_agents=set(bridge.store.dynamic_agents()))
                            if extracted is None:
                                # A browser watch is not authority to infer a mandate from prose.
                                # Preserve the exact response and return a receipt, not a blocking model call.
                                bridge.store.set_setting('coordinator_unstructured:' + h, text)
                                extracted = {'missions': [], 'source': 'json_direct', 'decision': {
                                    'outcome': 'UNCERTAIN', 'structured': False,
                                    'reason': 'Răspuns fără JSON de mandate; cere Coordonatorului o decizie explicită.',
                                }}
                                from aml.coordination import plain
                                conversational = live and plain(text) and (
                                    report_id.startswith('DLG-') or
                                    not report_id and not re.search(r'\bjson\b|\bmissions\b', text, re.I))
                                if conversational or (report_id.startswith(('OPMSG-', 'REP-')) and plain(text)
                                                      and not re.search(r'[\[\]]', text)):
                                    extracted['decision'] = {'outcome': 'REPLY_RECEIVED', 'structured': False,
                                                              'reason': 'Text liber păstrat. Nicio decizie executabilă.'}
                        else:
                            extracted = try_parse_json_missions(text, valid_agents=set(bridge.store.dynamic_agents()))
                            if extracted is None:
                                bridge.store.set_setting('coordinator_unstructured:'+h,text)
                                extracted = {'missions': [], 'source': 'json_direct', 'decision': {
                                    'outcome': 'UNCERTAIN', 'structured': False,
                                    'reason': 'Răspuns fără mandat JSON valid.'}}
                        from nexus_operational_directives import parse
                        commands, unclear_directive = parse(text)
                        msgid=body.get('msg_id')
                        directive_turn=('report:'+report_id if report_id else
                            'msg:'+msgid if isinstance(msgid,str) and re.fullmatch(r'[A-Za-z0-9_-]{1,180}',msgid) else None)
                        directive_live = bool(origin_url and coord_url and
                            _norm_url(origin_url)==_norm_url(coord_url) and not historical
                            and (not source_delivery or (report_id and
                                bridge.store.get_setting('delivery_intent:'+report_id)
                                and bridge.store.get_setting('delivery_origin:'+report_id)==_norm_url(origin_url))))
                        if directive_live and (commands or unclear_directive) and not extracted['missions']:
                            if not extracted.get('decision',{}).get('structured') and not text.lstrip().startswith(('{','```')):
                                extracted['decision'] = dict(outcome='REPLY_RECEIVED',structured=False,
                                    reason='Instrucțiune operațională directă conservată.')
                            elif commands and not extracted.get('decision',{}).get('structured'):
                                try:
                                    obj=json.loads(text.strip())
                                except ValueError:
                                    obj={}
                                if isinstance(obj,dict) and set(obj)=={'operational_directives'}:
                                    extracted['decision']=dict(outcome='REPLY_RECEIVED',structured=False,
                                        reason='Instrucțiune operațională structurată conservată.')
                        # Legacy unmapped ingress can describe a decision, not
                        # import authority or mutate the live Coordinator state.
                        if not origin_url:
                            info=coordinator_receipt(bridge.store,extracted,{'added':[],'skipped':[]})
                            bridge.store.set_setting('coordinator_legacy_receipt',json.dumps(
                                dict(info,receipt_hash=h,report_id=''),ensure_ascii=False))
                            self._send_json(200,{'ok':True,'parsed':len(extracted['missions']),
                                'added':[],'skipped':[],'decision':info,'diagnostic_only':True})
                            return
                        # Retain a rejected delegated mandate independently of its
                        # receipt and subsequent Coordinator turns. This is evidence,
                        # never a dispatch or authorization to change executors.
                        blocked_executor = extracted.get('decision', {}).get('blocked_executor')
                        if live and isinstance(blocked_executor, dict):
                            from nexus_continuity_supervisor import remember_blocked_delegation
                            # Existing observations only; do not launch a new probe.
                            if any(x.startswith('CODEX_') for x in blocked_executor.get('requested', [])):
                                until = getattr(bridge.autopilot, 'codex_blocked_until', 0)
                                if isinstance(until, (int, float)) and until > time.time():
                                    blocked_executor['codex_detail'] = 'Cooldown Codex activ până la ' + time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(until))
                                elif not any(x.startswith('CODEX_') for x in blocked_executor.get('available', [])):
                                    blocked_executor['codex_detail'] = 'Codex nu apare în setul eligibil; cauza individuală este UNKNOWN.'
                            remember_blocked_delegation(bridge.store, blocked_executor, h, text,
                                                        _norm_url(origin_url))
                        # Contradictory status must not silently approve new work.
                        if extracted.get('decision', {}).get('outcome') == 'UNCERTAIN':
                            auto_approve = False
                            if report_id.startswith('REP-') and not receipt:
                                reason = ('BLOCKED_EXECUTOR: mandat delegat fără executant autorizat disponibil; raportul anterior rămâne neconfirmat.'
                                          if blocked_executor else 'Decizie contradictorie sau JSON invalid. Verifică răspunsul înainte de confirmare.')
                                if bridge.autopilot.defer_pending_report(report_id, reason):
                                    bridge.store.set_setting('deferred_reply:' + report_id + ':' + h, text)
                                    bridge.store.set_setting('deferred_reply_origin:' + report_id + ':' + h, _norm_url(origin_url))
                                    bridge.store.log(None, 'DEFERRED_REPLY_REVIEW', report_id + ': ' + reason)
                                    if bridge.on_change:
                                        bridge.on_change()
                                self._send_json(200, {'ok': False, 'deferred_reply': True, 'error': reason})
                                return
                        if extracted.get('decision',{}).get('outcome') == 'UNCERTAIN':
                            extracted['missions'] = []
                        # Persist a read-only direct request before the receipt/import commit.
                        # A crash after the receipt must not erase a separate question to NEXUS.
                        if live and extracted.get('decision', {}).get('outcome') != 'UNCERTAIN':
                            from nexus_operational_requests import operational_request_types
                            if operational_request_types(text):
                                dialog.observe(text, h, _norm_url(origin_url),
                                               active_report if report_id else None, 'REPLY_RECEIVED')
                        res = bridge.store.add_missions(
                            extracted['missions'],
                            source=f"bridge:{extracted['source']}",
                            auto_approve=auto_approve,
                            report_reply=(receipt_key, h) if receipt_key else None, reply_text=text,
                            decision=(extracted.get('decision') if
                                      origin_url and _norm_url(origin_url)==_norm_url(coord_url)
                                      and not historical else None),
                            decision_origin=_norm_url(origin_url), decision_digest=h, live_directives=directive_live, directive_turn=directive_turn,
                            turn_check=None if report_id else lambda result: self._turn(body, result=result),
                        )
                        if res.get('receipt'):
                            return self._send_json(200, dict(ok=True, deduplicated=True,
                                added=res['added'], skipped=res['skipped'], decision=res['receipt']))
                        info = coordinator_receipt(bridge.store, extracted, res)
                        if res.get('deduplicated'):
                            self._send_json(200, {'ok': True, 'parsed': len(extracted['missions']),
                                                  **res, 'decision': info})
                            return
                        n_parsed = len(extracted['missions'])
                        receipt_payload = dict(info, receipt_hash=h, report_id=report_id)
                        if n_parsed == 0:
                            if info['outcome'] in ('WAITING', 'STANDBY', 'RESUME_EXISTING_WORK', 'ROADMAP_COMPLET') and not info.get('pending_missing'):
                                bridge.store.set_setting('coord_sync_streak', '0')
                            bridge.store.log(None, 'COORD_STANDBY', info['message'] +
                                             ((' · ' + info['reason']) if info['reason'] else ''))
                            if bridge.autopilot and bridge.autopilot.enabled:
                                if info['outcome'] == 'ROADMAP_COMPLET':
                                    bridge.autopilot.roadmap_completed = True
                                bridge.autopilot._set_status(info['message'])
                        else:
                            if res['added']:
                                if bridge.autopilot:
                                    bridge.autopilot.reset_empty_nudge()
                                else:
                                    bridge.store.set_setting('coord_sync_streak', '0')
                                    bridge.store.set_setting('last_coord_sync_key', '')
                            elif bridge.autopilot:
                                bridge.autopilot.empty_nudge_count = 0
                            bridge.store.log(None, 'COORD_INGEST', info['message'])
                        bridge._last_coord_hash = h
                        if live:
                            dialog.observe(text, h, _norm_url(origin_url), active_report if report_id else None, info['outcome'])
                        if bridge.on_change:
                            bridge.on_change()
                        self._send_json(
                            200,
                            {
                                'ok': True,
                                'parsed': len(extracted['missions']),
                                'added': res['added'],
                                'skipped': res['skipped'],
                                'source': extracted['source'],
                                'decision': info,
                            },
                        )
                        return
                    if parsed.path == '/api/artifact/ingest':
                        mid = str(body.get('mission_id', '')).strip()
                        name = Path(str(body.get('name', '')).strip()).name
                        b64 = str(body.get('content_b64', '')).strip()
                        if not mid or not name or not b64:
                            raise ValueError('mission_id, name și content_b64 sunt obligatorii.')
                        mission = bridge.store.get(mid)
                        attempt = str(body.get('attempt_id') or '')
                        origin = _norm_url(body.get('conversation_url'))
                        expected_origin = _norm_url(_read_team_mapping(bridge.desk).get(mission['agent'])) if mission else ''
                        historical=body.get('historical') is True
                        if historical:
                            if not bridge.autopilot or not bridge.autopilot.enabled:
                                raise ValueError('Autopilot oprit.')
                            art=bridge.store.save_recovered_artifact(mid,attempt,origin,body.get('msg_id'),
                                body.get('prompt'),body.get('source_agent'),name,
                                base64.b64decode(b64,validate=True),str(body.get('sha256') or '').lower())
                            if bridge.on_change:
                                bridge.on_change()
                            self._send_json(200,{'ok':True,**art})
                            return
                        if (not mission or mission['state'] not in ('DISPATCHED', 'RUNNING')
                                or not attempt or attempt != mission['attempt_id']
                                or not expected_origin or origin != expected_origin
                                or body.get('source_agent') != mission['agent']):
                            raise ValueError('Proveniența sau încercarea artefactului nu corespunde misiunii active.')
                        raw_bytes = base64.b64decode(b64, validate=True)
                        exp_sha = str(body.get('sha256', '')).strip().lower()
                        actual_sha = hashlib.sha256(raw_bytes).hexdigest()
                        if exp_sha and actual_sha != exp_sha:
                            raise ValueError(f'SHA-256 mismatch la ingestie ({actual_sha} != {exp_sha}).')
                        art = bridge.store.artifacts.save_artifact(
                            mission_id=mid,
                            name=name,
                            content=raw_bytes,
                            artifact_type='zip' if name.lower().endswith('.zip') else 'file',
                            source_agent=str(body.get('source_agent') or 'BROWSER'),
                            recipient=str(body.get('target_agent') or 'NEXUS'),
                        )
                        verified, verify_reason = bridge.store.artifacts.verify_artifact(art['artifact_id'])
                        if not verified:
                            raise ValueError(f'Artefact salvat dar invalid: {verify_reason}')
                        copy_dir = str(body.get('copy_to_dir') or '').strip()
                        if copy_dir and Path(copy_dir).is_dir():
                            (Path(copy_dir) / name).write_bytes(raw_bytes)
                        bridge.store.log(mid, 'ARTIFACT_INGEST', f"Artefact preluat: {name} ({art['size_bytes']} B, {art['artifact_id']})")
                        if bridge.on_change:
                            bridge.on_change()
                        self._send_json(200, {'ok': True, **art})
                        return
                    if parsed.path in ('/api/brain/stop_claim', '/api/brain/stop_ack'):
                        args = (body.get('mission_id'), body.get('attempt_id'), body.get('conversation_url'), body.get('request_id'))
                        if not all(isinstance(v, str) and 0 < len(v) <= 2048 for v in args):
                            raise ValueError('Identitate stop invalidă.')
                        mid, aid, url, rid = args
                        if parsed.path.endswith('stop_claim'):
                            ok = bridge.operator_stop.claim(mid, aid, _norm_url(url), rid)
                        else:
                            ok = bridge.operator_stop.acknowledge(mid, aid, _norm_url(url), rid, body.get('outcome'))
                        if ok and bridge.on_change:
                            bridge.on_change()
                        self._send_json(200 if ok else 400, {'ok': ok})
                        return
                    if parsed.path == '/api/brain/live_preview':
                        # Display-only telemetry. No result, state transition, or send authorization.
                        mid = body.get('mission_id')
                        aid = body.get('attempt_id')
                        msgid = body.get('msg_id')
                        text = body.get('text')
                        url = body.get('conversation_url')
                        if not all(isinstance(v, str) and 0 < len(v) <= lim for v, lim in
                                   ((mid, 64), (aid, 100), (msgid, 128), (text, 2000), (url, 2048))):
                            raise ValueError('Observație preview invalidă.')
                        team = _read_team_mapping(bridge.desk)
                        m = bridge.store.get(mid)
                        if (not bridge.autopilot or not bridge.autopilot.enabled or
                            bridge.store.get_setting('brain_live_preview', '0') != '1' or
                            not m or m['state'] != 'DISPATCHED' or m['attempt_id'] != aid or
                            (m['agent'] not in WORKER_AGENTS and not bridge.store.is_dynamic_browser_agent(m['agent'])) or m['agent'].startswith('CODEX') or
                            m['agent'] in ('OLLAMA_LOCAL', 'NEMOTRON') or not team.get(m['agent']) or _norm_url(team.get(m['agent'])) != _norm_url(url) or
                            bridge.store.get_setting('delivery_origin:' + aid) != _norm_url(url) or
                            not bridge.store.get_setting('delivery_intent:' + aid)):
                            raise ValueError('Preview indisponibil pentru această încercare.')
                        with bridge._trace_lock:
                            now = time.time()
                            bridge.live_previews = {k:v for k,v in bridge.live_previews.items() if now-v['at'] < 30}
                            old = bridge.live_previews.get(mid)
                            if not old or old['attempt_id'] != aid or now-old['at'] >= 2:
                                bridge.live_previews[mid] = {'attempt_id': aid, 'msg_id': msgid, 'text': text, 'at': now}
                            if len(bridge.live_previews) > 16:
                                bridge.live_previews.pop(min(bridge.live_previews, key=lambda k: bridge.live_previews[k]['at']), None)
                        self._send_json(200, {'ok': True})
                        return
                    if parsed.path == '/api/autopilot/send_intent':
                        did = str(body.get('delivery_id') or '').strip()
                        mid = str(body.get('mission_id') or '').strip()
                        url = _norm_url(body.get('conversation_url'))
                        team = _read_team_mapping(bridge.desk)
                        ap = bridge.autopilot
                        if not did or not url or not ap:
                            raise ValueError('Intenție de trimitere invalidă.')
                        with ap._lock:
                            if not ap.enabled:
                                raise ValueError('Autopilot oprit; nu se trimite.')
                            from nexus_operational_directives import read as _read_dir
                            if coordinator_execution_paused(bridge.store) or str(_read_dir(bridge.store, 'coordinator_last_receipt').get('control_status') or '').upper() in ('STOP', 'PAUSE'):
                                raise ValueError('Autopilot oprit (STOP/PAUSE); nu se trimite.')
                            for role, mapped in team.items():
                                if _norm_url(mapped) == url and nexus_rotation.pending(bridge.store, role, url):
                                    raise ValueError('Transferul rolului este în curs. Nu trimit în conversația veche.')
                            with bridge.store._lock:
                                if mid == did and ap.pending_report and ap.pending_report['id'] == did:
                                    target_id = ap.pending_report.get('review_target')
                                    if target_id:
                                        target = bridge.store.get(target_id)
                                        if not target or _version(target) != ap.pending_report.get('review_revision'):
                                            raise ValueError('Notificarea de verificare nu mai corespunde țintei autorizate.')
                                    report = ap.pending_report
                                    from nexus_operational_directives import outbound_allowed
                                    if not outbound_allowed(bridge.store,report):
                                        raise ValueError('Comunicare suspendată până la raport.')
                                    from nexus_continuity_supervisor import explicit_standby
                                    if did.startswith('SYNC-') and not report.get('operator_requested') and explicit_standby(bridge.store):
                                        raise ValueError('Coordonatorul a cerut STANDBY; nu inițiez consultare automată.')
                                    if did.startswith('DLG-') and (not bridge.dialogue or not bridge.dialogue.current(report, url)):
                                        raise ValueError('Consultarea a expirat sau situația s-a schimbat.')
                                    versions = report.get('result_versions') or {}
                                    valid = (not report.get('recovery_only') and _norm_url(team.get('COORDONATOR')) == url and
                                             all((m := bridge.store.get(rmid)) and versions.get(rmid) == m['updated']
                                                 for rmid in report.get('mission_ids') or []))
                                else:
                                    m = bridge.store.get(mid)
                                    valid = bool(m and not coordinator_execution_paused(bridge.store)
                                                  and not mission_retired(bridge.store,mid) and not stop_fenced(bridge.store,m)
                                                  and m['state']=='DISPATCHED' and m['attempt_id']==did
                                                 and (m['agent'] in WORKER_AGENTS or bridge.store.is_dynamic_browser_agent(m['agent'])) and not m['agent'].startswith('CODEX')
                                                 and m['agent'] not in ('OLLAMA_LOCAL', 'NEMOTRON') and _norm_url(team.get(m['agent'])) == url)
                                if not valid:
                                    raise ValueError('Intenția nu corespunde unei livrări active din conversația înregistrată.')
                                original_url = bridge.store.get_setting('delivery_protocol:' + did)
                                if original_url and original_url != url:
                                    raise ValueError('Conversația inițială a livrării nu corespunde.')
                                gate = bridge.guard.check(url, body.get('guard') or {}, attempt=did)
                                if not gate['allowed']:
                                    bridge.store.log(mid or None, 'SEND_INTENT_DENIED', f'{did}: guard={gate.get("reason")}')
                                    self._send_json(200, dict(ok=True, granted=False, guard=gate))
                                    return
                                granted = bridge.store.claim_send_intent(did,url,
                                    report=ap.pending_report if mid==did and ap.pending_report and ap.pending_report['id']==did else None)
                        self._send_json(200, {'ok': True, 'granted': granted, 'guard': gate})
                        return
                    if parsed.path == '/api/autopilot/report_defer':
                        rep_id = str(body.get('report_id') or '').strip()
                        coord_url = _read_team_mapping(bridge.desk).get('COORDONATOR')
                        if not rep_id or not coord_url or _norm_url(body.get('conversation_url') or '') != _norm_url(coord_url):
                            raise ValueError('Amânare permisă numai din conversația Coordonatorului.')
                        reason = str(body.get('reason') or 'Stare incertă')[:500]
                        ok = bool(bridge.autopilot and bridge.autopilot.defer_pending_report(rep_id, reason))
                        self._send_json(200, {'ok': ok})
                        return
                    if parsed.path == '/api/autopilot/report_ack':
                        rep_id = str(body.get('report_id', '')).strip()
                        receipt_ok = bool(bridge.store.get_setting(f'report_reply:{rep_id}'))
                        pending = bridge.autopilot.pending_report if bridge.autopilot else None
                        report_mids = pending['mission_ids'] if pending and pending['id'] == rep_id else ()
                        ok = bool(receipt_ok and bridge.autopilot and bridge.autopilot.ack_report(rep_id))
                        bridge.record_trace('REPORT_ACK', f"{rep_id} -> ok={ok}", agent='COORDONATOR', mission_ids=report_mids)
                        self._send_json(200, {'ok': ok})
                        return
                    if parsed.path == '/api/worker/recover_result':
                        mid = str(body.get('id') or '').strip()
                        attempt = str(body.get('attempt_id') or '').strip()
                        if not bridge.autopilot or not bridge.autopilot.enabled:
                            raise ValueError('Autopilot oprit.')
                        with bridge.store._lock:
                            mission = bridge.store.get(mid)
                            expected = bridge.store.get_setting('delivery_origin:'+attempt) if mission else None
                            changed = bridge.store.reconcile_browser_result(mid, attempt, body.get('prompt'),
                                body.get('response'), msg_id=body.get('msg_id'), prev_msg_id=body.get('prev_msg_id'),
                                conversation_url=body.get('conversation_url'),expected_url=expected,
                                artifact_pending=body.get('artifact_pending') is True,
                                artifact_ids=body.get('artifact_ids'),artifact_errors=body.get('artifact_errors'),
                                capture_finished=body.get('capture_finished') is True)
                        if changed and bridge.on_change:
                            bridge.on_change()
                        self._send_json(200,{'ok':True,'id':mid,'deduplicated':not changed,
                                             'uncertain':bridge.store.get(mid)['state']=='UNCERTAIN'})
                        return
                    if parsed.path == '/api/worker/result':
                        mid = str(body.get('id', '')).strip()
                        response = str(body.get('response', '')).strip()
                        if not mid or not response:
                            raise ValueError('ID și response sunt obligatorii.')
                        team = _read_team_mapping(bridge.desk)
                        with bridge.store._lock:
                            mission = bridge.store.get(mid)
                            attempt = body.get('attempt_id')
                            exp_url = team.get(mission['agent']) if mission else None
                            url = body.get('conversation_url')
                            if exp_url and (not url or _norm_url(url) != _norm_url(exp_url)):
                                raise ValueError('Conversația sursă nu corespunde agentului responsabil.')
                            if exp_url and not attempt:
                                raise ValueError('Identificatorul încercării este obligatoriu pentru workerul înregistrat.')
                            if mission and mission_retired(bridge.store,mid):
                                raise ValueError('Misiune retrasă: răspunsul nu mai poate reactiva încercarea.')
                            if mission and stop_fenced(bridge.store, mission):
                                raise ValueError('Stop individual: rezultatul necesită verificare manuală.')
                            if (mission and attempt and attempt == mission['attempt_id']
                                and mission['state'] in ('RESULT_READY', 'REPORTED', 'UNCERTAIN')
                                and mission.get('result_hash') == sha256_text(response)
                                and mission.get('result_msg_id') == body.get('msg_id')):
                                self._send_json(200, {'ok': True, 'id': mid, 'uncertain': mission['state'] == 'UNCERTAIN', 'deduplicated': True})
                                return
                            if not mission or mission['state'] not in ('DISPATCHED', 'RUNNING'):
                                raise ValueError('Misiunea nu mai este în execuție.')
                            if attempt and attempt != mission['attempt_id']:
                                raise ValueError('Rezultatul aparține altei încercări.')
                            is_uncertain = bool(body.get('uncertain'))
                            uncertain_reason = str(body.get('uncertain_reason') or '').strip()
                            art_errors = body.get('artifact_errors') or []
                            # A worker may describe a downloadable ZIP even when the browser
                            # bridge found no download control. Never report that as delivered.
                            missing_zips = missing_promised_zips(bridge.store.artifacts, mid, response)
                            if missing_zips:
                                art_errors = list(art_errors) + missing_zips
                            if art_errors and not uncertain_reason:
                                is_uncertain = True
                                uncertain_reason = f"Descărcare artefact incompletă: {', '.join(str(e) for e in art_errors[:3])}"
                            if body.get('capture_telemetry'):
                                with bridge._trace_lock:
                                    bridge.capture_telemetry[mid] = dict(body.get('capture_telemetry'))
                            if is_uncertain:
                                if body.get('msg_id') and body['msg_id'] == body.get('prev_msg_id'):
                                    raise ValueError('Răspuns istoric respins inclusiv pentru captură incertă.')
                                bridge.store.record_result(
                                    mid,
                                    response,
                                    state='UNCERTAIN',
                                    error=uncertain_reason or 'Semnale insuficiente de finalizare; necesită verificare operator.',
                                    result_msg_id=body.get('msg_id'),
                                )
                                bridge.store.log(mid, 'RESPONSE_CAPTURE_UNCERTAIN', uncertain_reason or 'Semnale insuficiente')
                                bridge.record_trace('CAPTURE_UNCERTAIN', f"{mid} ({mission['agent'] if mission else '?'}) -> {uncertain_reason}", agent=mission['agent'], mission_id=mid)
                            else:
                                bridge.store.accept_browser_result(
                                    mid,
                                    response,
                                    msg_id=body.get('msg_id'),
                                    prev_msg_id=body.get('prev_msg_id'),
                                    conversation_url=body.get('conversation_url'),
                                    expected_url=exp_url,
                                )
                                bridge.record_trace('WORKER_RESULT', f"{mid} ({mission['agent'] if mission else '?'}) -> {len(response)} caractere", agent=mission['agent'], mission_id=mid)
                        if bridge.on_change:
                            bridge.on_change()
                        self._send_json(200, {'ok': True, 'id': mid, 'uncertain': is_uncertain})
                        return
                    if parsed.path == '/api/worker/requeue':
                        mid = str(body.get('id', '')).strip()
                        err = str(body.get('error', '')).strip()
                        bridge.record_trace('WORKER_REQUEUE', f"{mid or '?'} -> {err or 'retry'}", mission_id=mid)
                        with bridge.store._lock:
                            if mid:
                                m = bridge.store.get(mid)
                                attempt = body.get('attempt_id')
                                origin = body.get('conversation_url')
                                if origin and m and _norm_url(origin) != _norm_url(_read_team_mapping(bridge.desk).get(m['agent'])):
                                    raise ValueError('Conversație worker diferită.')
                                if m and (m.get('archived') or mission_retired(bridge.store,mid)):
                                    self._send_json(200, {'ok': True, 'id': mid, 'uncertain': True, 'retired': True})
                                    return
                                if not m or m['state'] not in ('DISPATCHED', 'UNCERTAIN') or (attempt and attempt != m['attempt_id']):
                                    raise ValueError('Misiunea nu mai poate fi reprogramată din această încercare.')
                                if stop_fenced(bridge.store, m):
                                    self._send_json(200, {'ok': True, 'id': mid, 'uncertain': True})
                                    return
                                permit_exists = bool(m.get('attempt_id') and bridge.store.get_setting('delivery_intent:' + m['attempt_id']))
                                ambiguous = permit_exists or any(k in err.lower() for k in ('timeout', 'idle', 'uncertain', 'incert'))
                                if m and (m.get('state') == 'UNCERTAIN' or ambiguous):
                                    msg = f"Stare incertă ({err or 'timeout'}) — retransmitere blocată pentru prevenirea duplicării; verifică chatul."
                                    bridge.store.record_result(mid, m.get('response') or '', state='UNCERTAIN', error=msg)
                                    if isinstance(body.get('capture_telemetry'), dict) and body.get('capture_telemetry'):
                                        with bridge._trace_lock:
                                            bridge.capture_telemetry[mid] = dict(body['capture_telemetry'])
                                    bridge.store.log(mid, 'REQUEUE_BLOCKED_UNCERTAIN', msg)
                                elif m and int(m.get('attempts') or 0) >= 3:
                                    msg = f"Browser worker oprit după {m.get('attempts')} încercări: {err or 'timeout'}"
                                    bridge.store.record_result(mid, '', state='BLOCKED', error=msg)
                                    bridge.store.log(mid, 'REQUEUE_LIMIT_BLOCKED', msg)
                                else:
                                    bridge.store.approve(mid, browser_retry=True)
                                    bridge.store.log(mid, 'REQUEUED', err or 'Browser worker retry')
                        if mid:
                            if bridge.on_change:
                                bridge.on_change()
                        self._send_json(200, {'ok': True, 'id': mid})
                        return
                    if parsed.path == '/api/chat/limit_reached':
                        result = nexus_rotation.begin(bridge, body, ROLE_BRIEFS, generate_continuity_snapshot)
                        self._send_json(200, result)
                        return
                    if parsed.path in ('/api/chat/rotation_context','/api/chat/rotation_intent'):
                        self._send_json(200, nexus_rotation.context(bridge, body, claim=parsed.path.endswith('_intent')))
                        return
                    if parsed.path == '/api/chat/rotate_new':
                        self._send_json(200, nexus_rotation.finish(bridge, body))
                        return
                    self._send_json(404, {'ok': False, 'error': 'Not found'})
                except Exception as exc:
                    if parsed.path == '/api/autopilot/send_intent':
                        # Record the actual rejection, without payload, prompt, or conversation URL.
                        reason = str(exc) if isinstance(exc, ValueError) else 'Eroare internă la validarea intenției.'
                        known = ('Intenție de trimitere invalidă.', 'Autopilot oprit; nu se trimite.',
                                 'Intenția nu corespunde unei livrări active din conversația înregistrată.',
                                 'Conversația inițială a livrării nu corespunde.')
                        bridge.record_trace('SEND_INTENT_REJECTED', reason if reason in known else 'Validare intenție eșuată.')
                    self._send_json(400, {'ok': False, 'error': str(exc)})

        self._server = _BridgeHTTPServer(('127.0.0.1', self.port), Handler)
        self.port = self._server.server_address[1]
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def stop(self):
        if self._server:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
            self._thread = None
