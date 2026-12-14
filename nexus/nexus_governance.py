"""NEXUS Operational Governance: Coordinator-first policy, competency matrix, preflight, and verifiable artifacts."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
import time
import uuid

# NX-03: Canonical Mission State Machine
MISSION_STATES = (
    'CREATED',
    'QUEUED',
    'PENDING_APPROVAL',
    'APPROVED',
    'DISPATCHED',
    'RUNNING',
    'RESULT_READY',
    'VALIDATING',
    'DELIVERED',
    'AWAITING_DECISION',
    'WAITING',
    'UNCERTAIN',
    'BLOCKED',
    'FAILED',
    'ACCEPTED',
    'REJECTED',
    'CANCELLED',
    'COMPLETED',
    'REPORTED',  # legacy alias treated as DELIVERED
)

TERMINAL_OR_DONE_STATES = ('RESULT_READY', 'DELIVERED', 'REPORTED', 'ACCEPTED', 'COMPLETED', 'CANCELLED')
ACTIVE_STATES = ('CREATED', 'QUEUED', 'PENDING_APPROVAL', 'APPROVED', 'DISPATCHED', 'RUNNING', 'VALIDATING', 'WAITING')

OPERATIONAL_CATEGORIES = (
    'READY',
    'RUNNING',
    'GENERATING',
    'WAITING',
    'BLOCKED',
    'UNCERTAIN',
    'FAILED',
    'RESULT_READY',
    'STANDBY',
    'STOPPED',
    'OFFLINE',
)

_STATE_TO_CATEGORY = {
    'CREATED': 'READY',
    'QUEUED': 'WAITING',
    'PENDING_APPROVAL': 'WAITING',
    'APPROVED': 'READY',
    'DISPATCHED': 'RUNNING',
    'RUNNING': 'RUNNING',
    'VALIDATING': 'RUNNING',
    'WAITING': 'WAITING',
    'AWAITING_DECISION': 'WAITING',
    'RESULT_READY': 'RESULT_READY',
    'DELIVERED': 'RESULT_READY',
    'REPORTED': 'STANDBY',
    'ACCEPTED': 'STANDBY',
    'COMPLETED': 'STANDBY',
    'BLOCKED': 'BLOCKED',
    'UNCERTAIN': 'UNCERTAIN',
    'FAILED': 'FAILED',
    'REJECTED': 'FAILED',
    'CANCELLED': 'STOPPED',
    'STOPPED': 'STOPPED',
    'STANDBY': 'STANDBY',
    'OFFLINE': 'OFFLINE',
}


def map_operational_state(
    raw_state: str | None,
    *,
    generating: bool = False,
    stop_requested: bool = False,
    connected: bool | None = None,
) -> str:
    """Map persisted SQLite/runtime state into canonical v0.10.1 presentation category."""
    if stop_requested:
        return 'WAITING'
    st = str(raw_state or '').strip().upper()
    if generating and st in ('DISPATCHED', 'RUNNING', 'APPROVED', ''):
        return 'GENERATING'
    if st in _STATE_TO_CATEGORY:
        cat = _STATE_TO_CATEGORY[st]
        if cat == 'STANDBY' and connected is False:
            return 'OFFLINE'
        return cat
    if connected is False:
        return 'OFFLINE'
    return 'STANDBY'

# NX-13: Competency matrix for executors
EXECUTOR_COMPETENCIES = {
    'CODEX_1': {'git_checks', 'run_tests', 'json_file_ops', 'artifact_verify', 'local_diag', 'simple_code_edit', 'complex_impl', 'local_cli'},
    'CODEX_2': {'git_checks', 'run_tests', 'json_file_ops', 'artifact_verify', 'local_diag', 'simple_code_edit', 'complex_impl', 'local_cli'},
    'NEMOTRON': {'git_checks', 'run_tests', 'json_file_ops', 'artifact_verify', 'local_diag', 'simple_code_edit', 'complex_impl', 'local_cli'},
    'OLLAMA_LOCAL': {'git_checks', 'run_tests', 'json_file_ops', 'artifact_verify', 'local_diag', 'simple_code_edit', 'local_cli'},
    'WORKER_GPT_I': {'complex_impl', 'simple_code_edit', 'json_file_ops', 'browser_chat'},
    'WORKER_GPT_II': {'documentation', 'json_file_ops', 'browser_chat'},
    'ARHITECT_I': {'architecture', 'browser_chat'},
    'ARHITECT_II': {'architecture', 'review', 'browser_chat'},
    'SECURITY': {'security_audit', 'review', 'browser_chat'},
    'DESIGNER': {'ui_ux', 'browser_chat'},
}

_INTER_AGENT_RE = re.compile(
    r'(?:solicit[aă]?|transmite\s+c[aă]tre|trimite\s+la|roag[aă]\s+pe|cere\s+de\s+la|implic[aă])\s+'
    r'(WORKER_GPT_I|WORKER_GPT_II|ARHITECT_I|ARHITECT_II|SECURITY|DESIGNER|CODEX_1|CODEX_2|NEMOTRON|OLLAMA_LOCAL)',
    re.IGNORECASE,
)

_COMPLEX_HINT_RE = re.compile(
    r'(arhitectur[aă]\s+complet[aă]|refactorizare\s+major[aă]|implementare\s+complex[aă]|only\s+codex|exclusiv\s+codex)',
    re.IGNORECASE,
)


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_text(text):
    return sha256_bytes(str(text or '').encode('utf-8'))


def validate_json_text(raw):
    return json.loads(raw)


def inventory_files(workspace, limit=200):
    root = Path(workspace).resolve()
    if not root.is_dir():
        return []
    out = []
    for p in sorted(root.iterdir()):
        if p.name in ('.git', '__pycache__', 'node_modules'):
            continue
        out.append({'name': p.name, 'is_dir': p.is_dir(), 'size': p.stat().st_size if p.is_file() else 0})
        if len(out) >= limit:
            break
    return out


def check_git_repo(workspace):
    root = Path(workspace).resolve()
    return (root / '.git').exists()


def is_coordinator_source(source):
    """NX-01 / NX-02: Only Coordinator or operator sources may authorize/submit missions."""
    src = str(source or '').strip().lower()
    if not src:
        return False
    allowed_prefixes = ('coordinator', 'bridge:', 'manual:', 'ui:', 'operator:')
    blocked_agents = ('worker_', 'arhitect_', 'security', 'designer', 'codex_', 'ollama_local')
    if any(src.startswith(b) for b in blocked_agents):
        return False
    return src.startswith(allowed_prefixes)


def detect_inter_agent_requests(response_text):
    """NX-02: Detect if a specialized agent asks for another agent; return list for Coordinator review."""
    found = []
    for m in _INTER_AGENT_RE.finditer(str(response_text or '')):
        target = m.group(1).upper()
        if target not in found:
            found.append(target)
    return found


def preflight_local_execution(mission, workspace, sandbox, available_tools=None, artifact_store=None):
    """NX-17 / NX-19: Deterministic preflight before launching local Codex or Ollama."""
    ws = Path(workspace).resolve() if workspace else None
    if not ws or not ws.is_dir():
        return False, f'Workspace invalid sau inexistent: {workspace}'

    prompt = str(mission.get('prompt') or '')
    low = prompt.lower()

    # Check git repo requirement
    needs_git = bool(re.search(r'\bgit\s+(status|log|diff|tag|commit|push|pull|branch|checkout)\b', low))
    if needs_git and not check_git_repo(ws):
        return False, f'Workspace-ul "{ws}" nu este un repository Git (.git lipsă).'

    # Check required CLI tools
    which_fn = (available_tools or {}).get('which') or shutil.which
    if needs_git and not which_fn('git'):
        return False, 'Instrument obligatoriu indisponibil: git'
    if re.search(r'\bgh\s+(api|pr|issue|release|repo|auth)\b', low) and not which_fn('gh'):
        return False, 'Instrument obligatoriu indisponibil: gh'
    if re.search(r'\bgitleaks\b', low) and not which_fn('gitleaks'):
        return False, 'Instrument obligatoriu indisponibil: gitleaks'

    # Check sandbox compatibility
    if sandbox not in ('workspace-write', 'full-pc') and re.search(r'\b(write_file|git\s+commit|git\s+push|git\s+tag\s+-a|gh\s+release\s+create)\b', low):
        return False, 'Permisiuni incompatibile: operațiunea necesită sandbox workspace-write sau full-pc.'

    # Check dependencies / required artifacts
    deps = mission.get('depends_on')
    if deps and artifact_store:
        if isinstance(deps, str):
            try:
                deps = json.loads(deps)
            except ValueError:
                deps = [deps]
        for dep in (deps or []):
            if str(dep).startswith('ART-'):
                ok, err = artifact_store.verify_artifact(dep)
                if not ok:
                    return False, f'Artefact obligatoriu indisponibil ({dep}): {err}'

    return True, 'OK'


def check_ollama_fallback_eligibility(mission, workspace, sandbox, initial_state_uncertain=False, available_tools=None, artifact_store=None):
    """NX-11 / NX-13: Determine if OLLAMA_LOCAL can safely take over a Codex mission."""
    if str(mission.get('agent') or '').upper() == 'NEMOTRON':
        return False, 'Mandatul NEMOTRON interzice substituirea automată a executantului.'
    if initial_state_uncertain:
        return False, 'Starea executorului inițial este incertă; necesită clarificare înaintea realocării.'
    prompt = str(mission.get('prompt') or '')
    if _COMPLEX_HINT_RE.search(prompt):
        return False, 'Misiunea necesită competențe avansate sau este marcată exclusiv Codex.'
    ok, reason = preflight_local_execution(
        mission, workspace, sandbox, available_tools=available_tools, artifact_store=artifact_store
    )
    if not ok:
        return False, f'Preflight OLLAMA_LOCAL eșuat: {reason}'
    return True, 'Eligibil pentru OLLAMA_LOCAL'


class ArtifactStore:
    """NX-07: Verifiable local artifact registry and transfer engine."""

    def __init__(self, db, root):
        self.db = db
        self.root = Path(root).resolve() / 'artifacts'
        self.root.mkdir(parents=True, exist_ok=True)
        self.db.executescript(
            '''
            CREATE TABLE IF NOT EXISTS artifacts (
                artifact_id TEXT PRIMARY KEY,
                mission_id TEXT NOT NULL,
                name TEXT NOT NULL,
                size_bytes INTEGER NOT NULL,
                sha256 TEXT NOT NULL,
                artifact_type TEXT NOT NULL,
                file_path TEXT NOT NULL,
                source_agent TEXT NOT NULL,
                recipient TEXT NOT NULL,
                git_baseline TEXT,
                transfer_status TEXT NOT NULL,
                created REAL NOT NULL,
                verified_at REAL
            );
            '''
        )

    def save_artifact(
        self,
        mission_id,
        name,
        content,
        *,
        artifact_type='report',
        source_agent='NEXUS',
        recipient='COORDONATOR',
        git_baseline=None,
    ):
        data = content.encode('utf-8') if isinstance(content, str) else bytes(content)
        digest = sha256_bytes(data)
        safe_name = re.sub(r'[^A-Za-z0-9._-]+', '_', name).strip('._') or 'artifact.txt'
        mdir = self.root / re.sub(r'[^A-Za-z0-9_-]+', '_', mission_id)
        mdir.mkdir(parents=True, exist_ok=True)
        fpath = mdir / safe_name
        if fpath.exists():
            try:
                if sha256_bytes(fpath.read_bytes()) != digest:
                    fpath = mdir / f"{fpath.stem}_{digest[:8]}{fpath.suffix}"
            except Exception:
                fpath = mdir / f"{fpath.stem}_{digest[:8]}{fpath.suffix}"
        temporary = mdir / f'.{safe_name}.{uuid.uuid4().hex}.tmp'
        try:
            temporary.write_bytes(data)
            if sha256_bytes(temporary.read_bytes()) != digest:
                raise ValueError('SHA-256 diferit înainte de înregistrarea artefactului.')
            temporary.replace(fpath)
        finally:
            temporary.unlink(missing_ok=True)

        art_id = f'ART-{mission_id}-{digest[:8]}'
        now = time.time()
        with self.db:
            self.db.execute(
                'INSERT INTO artifacts(artifact_id, mission_id, name, size_bytes, sha256, artifact_type, '
                'file_path, source_agent, recipient, git_baseline, transfer_status, created, verified_at) '
                'VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?) '
                'ON CONFLICT(artifact_id) DO UPDATE SET size_bytes=excluded.size_bytes, sha256=excluded.sha256, '
                'file_path=excluded.file_path, transfer_status=excluded.transfer_status, verified_at=excluded.verified_at',
                (
                    art_id,
                    mission_id,
                    safe_name,
                    len(data),
                    digest,
                    artifact_type,
                    str(fpath),
                    source_agent,
                    recipient,
                    git_baseline,
                    'VERIFIED',
                    now,
                    now,
                ),
            )
        return self.get(art_id)

    def get(self, artifact_id):
        row = self.db.execute('SELECT * FROM artifacts WHERE artifact_id=?', (artifact_id,)).fetchone()
        return dict(row) if row else None

    def list_for_mission(self, mission_id):
        rows = self.db.execute(
            'SELECT * FROM artifacts WHERE mission_id=? ORDER BY created DESC', (mission_id,)
        ).fetchall()
        return [dict(r) for r in rows]

    def list_all(self, limit=200):
        rows = self.db.execute('SELECT * FROM artifacts ORDER BY created DESC LIMIT ?', (int(limit),)).fetchall()
        return [dict(r) for r in rows]

    def verify_artifact(self, artifact_id):
        art = self.get(artifact_id)
        if not art:
            return False, 'Artefact inexistent în registru.'
        p = Path(art['file_path'])
        if not p.is_file():
            return False, f'Fișier lipsă pe disc: {p}'
        actual = sha256_bytes(p.read_bytes())
        if actual != art['sha256']:
            return False, f'SHA-256 diferit (așteptat {art["sha256"][:12]}, găsit {actual[:12]}).'
        return True, 'OK'

    def transfer_artifact(self, artifact_id, dest_dir, recipient):
        ok, err = self.verify_artifact(artifact_id)
        if not ok:
            raise ValueError(f'Transfer blocat: {err}')
        art = self.get(artifact_id)
        dest_root = Path(dest_dir).resolve()
        dest_root.mkdir(parents=True, exist_ok=True)
        dest_path = dest_root / art['name']
        if dest_path.exists():
            if not dest_path.is_file() or sha256_bytes(dest_path.read_bytes()) != art['sha256']:
                raise ValueError(f'La destinație există alt fișier cu același nume: {dest_path}')
        data = Path(art['file_path']).read_bytes()
        temporary = dest_root / f'.{art["name"]}.{uuid.uuid4().hex}.tmp'
        try:
            temporary.write_bytes(data)
            dest_sha = sha256_bytes(temporary.read_bytes())
            if dest_sha != art['sha256']:
                raise ValueError('Corupție la transfer: SHA-256 la destinație nu corespunde.')
            temporary.replace(dest_path)
        finally:
            temporary.unlink(missing_ok=True)
        dest_sha = sha256_bytes(dest_path.read_bytes())
        if dest_sha != art['sha256']:
            raise ValueError('Corupție la transfer: SHA-256 la destinație nu corespunde.')
        now = time.time()
        with self.db:
            self.db.execute(
                'UPDATE artifacts SET recipient=?, transfer_status=?, verified_at=? WHERE artifact_id=?',
                (recipient, 'DELIVERED_VERIFIED', now, artifact_id),
            )
        return {'artifact_id': artifact_id, 'dest_path': str(dest_path), 'sha256': dest_sha, 'recipient': recipient}
