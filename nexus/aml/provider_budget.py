"""Local attempt limits shared by OpenCode and explicitly authorized probes."""
from __future__ import annotations

from contextlib import closing
from pathlib import Path
import json
import sqlite3
import time

WINDOW_SECONDS = 3600
MAX_BATCH = 20


def default_budget_path() -> Path:
    from nexus_paths import resolve_user_data_root
    return resolve_user_data_root() / 'aml-data' / 'provider_probe_budget.sqlite3'


def _valid(remaining, reserve):
    return (type(remaining) is int and type(reserve) is int
            and 0 <= reserve <= remaining <= 10**9)


def _result(status, **extra):
    return {'status': status, 'provider_quota_verified': False,
            'billing_verified': False, 'scope': 'MANUAL_SYNTHETIC_PROBES_ONLY', **extra}


LIMITS_PATH = Path(__file__).resolve().parents[1] / 'config' / 'provider_limits.json'
from datetime import datetime
from zoneinfo import ZoneInfo
from tempfile import NamedTemporaryFile

PACIFIC = ZoneInfo('America/Los_Angeles')
PROBE_NAMES = {
    'gemini-4-hydrogen': 'Gemini 4 Hydrogen',
    'gemini-3.8-flash': 'Gemini 3.8 Flash',
    'gemini-3.5-flash-lite': 'Gemini 3.5 Flash Lite',
    'gemini-3.1-flash-lite': 'Gemini 3.1 Flash Lite',
}


def provider_for_model(model: str) -> str:
    if model in ('nemotron',) or model.startswith(('nvidia/', 'poolside/')):
        return 'nvidia'
    if model in ('openai/gpt-oss-120b', 'qwen/qwen3.8-27b'):
        return 'groq'
    return 'gemini'


def day_start(now):
    return datetime.fromtimestamp(now, PACIFIC).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()


def save_rpd(values):
    policy = limits()
    for name, value in values.items():
        if name not in (*PROBE_NAMES.values(), 'Antigravity') or type(value) is not int or value < 0:
            raise ValueError('invalid RPD')
        policy['gemini'][name]['rpd'] = value
    with NamedTemporaryFile('w', encoding='utf8', dir=LIMITS_PATH.parent, delete=False) as out:
        json.dump(policy, out, ensure_ascii=False, indent=2)
        out.write('\n')
    Path(out.name).replace(LIMITS_PATH)


def usage(path, now):
    from nexus_ledger_bridge import require_native_ledger
    require_native_ledger(path)
    if not Path(path).exists():
        return {}, set()
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro', uri=True, timeout=.2)) as db:
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        totals = {}
        exhausted = set()
        if 'local_attempts' in tables:
            totals = dict(db.execute(
                "SELECT model,count(*) FROM local_attempts WHERE provider='gemini' AND ts>=? GROUP BY model",
                (day_start(now),)))
        if 'gemini_exhausted' in tables:
            exhausted = {row[0] for row in db.execute(
                'SELECT model FROM gemini_exhausted WHERE ts>=?', (day_start(now),))}
        return totals, exhausted



def gemini_quota_snapshot(path, now):
    """Read the same configured limits and ledger used by reserve_route.

    Counts are local reserved attempts, not Google's remaining project quota.
    No database creation, reservation, pruning or provider request.
    """
    from nexus_ledger_bridge import require_native_ledger
    require_native_ledger(path)
    from datetime import timedelta
    policy = limits()['gemini']
    start = day_start(now)
    reset = datetime.fromtimestamp(now, PACIFIC).date() + timedelta(days=1)
    reset_at = datetime.combine(reset, datetime.min.time(), tzinfo=PACIFIC).timestamp()
    totals, exhausted, minute = {}, set(), {}
    ledger = 'MISSING'
    if Path(path).exists():
        with closing(sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro', uri=True, timeout=.2)) as db:
            db.execute('BEGIN')
            tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if 'local_attempts' in tables:
                totals = dict(db.execute(
                    "SELECT model,count(*) FROM local_attempts WHERE provider='gemini' AND ts>=? AND ts<=? GROUP BY model",
                    (start, now)))
                minute = {model: (calls, tokens) for model, calls, tokens in db.execute(
                    "SELECT model,count(*),coalesce(sum(tokens),0) FROM local_attempts WHERE provider='gemini' AND ts>? AND ts<=? GROUP BY model",
                    (now-60, now))}
                ledger = 'OBSERVED'
            else:
                ledger = 'NO_ATTEMPT_TABLE'
            if 'gemini_exhausted' in tables:
                exhausted = {row[0] for row in db.execute(
                    'SELECT model FROM gemini_exhausted WHERE ts>=? AND ts<=?', (start, now))}
    rows = []
    for model, name in PROBE_NAMES.items():
        cap = policy[name]
        used = totals.get(model, 0) if ledger == 'OBSERVED' else None
        calls, tokens = minute.get(model, (0, 0)) if ledger == 'OBSERVED' else (None, None)
        remaining = max(0, cap['rpd'] - used) if used is not None else None
        if not cap['rpd'] or not cap['rpm'] or not cap['tpm']:
            state = 'DISABLED'
        elif model in exhausted:
            state = 'DAILY_LIMIT_OBSERVED'
        elif remaining == 0:
            state = 'LOCAL_DAILY_LIMIT'
        elif calls is not None and calls >= cap['rpm']:
            state = 'LOCAL_RPM_LIMIT'
        elif tokens is not None and tokens >= cap['tpm']:
            state = 'LOCAL_TPM_LIMIT'
        elif used is None:
            state = 'UNKNOWN'
        else:
            state = 'LOCAL_HEADROOM'
        rows.append(dict(model=model, name=name, used=used, remaining=remaining,
                         rpd=cap['rpd'], rpm=cap['rpm'], tpm=cap['tpm'],
                         calls_60s=calls, estimated_tokens_60s=tokens, state=state))
    return dict(models=rows, ledger=ledger, reset_at=reset_at,
                provider_quota_verified=False)


def cooldown_until(path, model):
    """Use existing budget DB; no new authority or provider ledger."""
    from nexus_ledger_bridge import require_native_ledger
    require_native_ledger(path)
    if not Path(path).exists():
        return 0
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True,timeout=.2)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='opencode_cooldown'").fetchone():
            return 0
        row=db.execute('SELECT until FROM opencode_cooldown WHERE model=?',(model,)).fetchone()
        return float(row[0]) if row else 0


def observe_cooldown(budget, model, seconds):
    with closing(budget._connect(create=True)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS opencode_cooldown(model TEXT PRIMARY KEY, until REAL NOT NULL)')
        db.execute('INSERT INTO opencode_cooldown VALUES(?,?) ON CONFLICT(model) DO UPDATE SET until=max(until,excluded.until)',
                   (model,budget.clock()+seconds))


def mark_daily_limit(budget, model):
    with closing(budget._connect()) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS gemini_exhausted(model TEXT PRIMARY KEY, ts REAL)')
        db.execute('INSERT OR REPLACE INTO gemini_exhausted VALUES(?,?)', (model, budget.clock()))


def limits():
    policy = json.loads(LIMITS_PATH.read_text(encoding='utf-8'))
    for provider in ('groq','openrouter','cohere','cloudflare'):
        n = policy['daily_attempts'][provider]
        if type(n) is not int or n < 0:
            raise ValueError('invalid daily attempts')
    for name in PROBE_NAMES.values():
        for key in ('rpm','tpm','rpd'):
            n = policy['gemini'][name][key]
            if type(n) is not int or n < 0:
                raise ValueError('invalid Gemini limit')
    return policy


def _claim(conn, now, provider, model='', tokens=0):
    """Call inside BEGIN IMMEDIATE. Count attempts even on transport errors."""
    policy = limits()
    if provider == 'gemini':
        cap = policy['gemini'][PROBE_NAMES[model]]
        if type(tokens) is not int or tokens <= 0:
            return 'TOKEN_ESTIMATE_REQUIRED'
    else:
        if provider not in ('groq','openrouter','cohere','cloudflare','nvidia'):
            raise ValueError('unknown provider')
        cap = {'rpd':policy['daily_attempts'][provider]}
        model = ''
    conn.execute('CREATE TABLE IF NOT EXISTS local_attempts(provider TEXT,model TEXT,ts REAL,tokens INTEGER)')
    conn.execute('DELETE FROM local_attempts WHERE ts<?',(now-26*3600,))
    start = now-86400
    if provider == 'gemini':
        start = day_start(now)
        conn.execute('CREATE TABLE IF NOT EXISTS gemini_exhausted(model TEXT PRIMARY KEY, ts REAL)')
        if conn.execute('SELECT 1 FROM gemini_exhausted WHERE model=? AND ts>=?', (model,start)).fetchone():
            return 'DAILY_LIMIT'
    day, minute, total = conn.execute(
        'SELECT count(*) FILTER(WHERE ts>=?),count(*) FILTER(WHERE ts>?),coalesce(sum(tokens) FILTER(WHERE ts>?),0) '
        'FROM local_attempts WHERE provider=? AND model=?',(start,now-60,now-60,provider,model)).fetchone()
    if cap['rpd'] is not None and day >= cap['rpd']:
        return 'DAILY_LIMIT'
    if provider == 'gemini':
        if minute >= cap['rpm']:
            return 'RPM_LIMIT'
        if total + tokens > cap['tpm']:
            return 'TPM_LIMIT'
    conn.execute('INSERT INTO local_attempts VALUES(?,?,?,?)',(provider,model,now,tokens))
    return None


def agent_call(budget,job,model,tokens,remaining,reserve,cap=20):
    provider = provider_for_model(model)
    with closing(budget._connect(create=True)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE IF NOT EXISTS nx_agent_calls(job TEXT,model TEXT,ts REAL)')
        used=db.execute('SELECT count(*) FROM nx_agent_calls WHERE job=?',(job,)).fetchone()[0]
        if used>=cap or (provider=='gemini' and (remaining-used<=reserve or reserve<0)):
            return 'AGENT_LIMIT'
        now=budget.clock()
        blocked=_claim(db,now,provider,model,tokens)
        if blocked: return blocked
        db.execute('INSERT INTO nx_agent_calls VALUES(?,?,?)',(job,model,now))
        return 'ATTEMPT_RESERVED'


class ProbeBudget:
    """One shared local allowance. Reservations count even on ambiguous failures."""

    def __init__(self, path, *, clock=time.time):
        self.path = Path(path)
        self.clock = clock

    def _connect(self, *, create=False):
        from nexus_ledger_bridge import require_native_ledger
        require_native_ledger(self.path)
        if create:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            return sqlite3.connect(str(self.path), timeout=2)
        return sqlite3.connect(self.path.resolve().as_uri() + '?mode=rw', uri=True, timeout=2)

    def _read(self, conn):
        row = conn.execute('SELECT id, created, expires, allowance, used, reserve FROM probe_budget ORDER BY id DESC LIMIT 1').fetchone()
        if row is None:
            return None
        i, created, expires, allowance, used, reserve = row
        if (type(i) is not int or type(created) is not int or type(expires) is not int
                or any(type(x) is not int for x in (allowance, used, reserve))
                or expires != created + WINDOW_SECONDS or not 0 <= allowance <= MAX_BATCH
                or not 0 <= used <= allowance or not 0 <= reserve <= 10**9):
            raise ValueError('invalid ledger state')
        return row

    def authorize(self, *, confirmed_free_project=False, remaining=None, reserve=None, limit=None):
        if confirmed_free_project is not True:
            return _result('FREE_PROJECT_CONFIRMATION_REQUIRED')
        if not _valid(remaining, reserve) or type(limit) is not int or not 1 <= limit <= MAX_BATCH or remaining - reserve < limit:
            return _result('INVALID_OR_RESERVED_BUDGET')
        try:
            with closing(self._connect(create=True)) as conn, conn:
                conn.execute('BEGIN IMMEDIATE')
                conn.execute('''CREATE TABLE IF NOT EXISTS probe_budget (
                    id INTEGER PRIMARY KEY, created INTEGER NOT NULL, expires INTEGER NOT NULL,
                    allowance INTEGER NOT NULL, used INTEGER NOT NULL, reserve INTEGER NOT NULL)''')
                now = int(self.clock())
                row = self._read(conn)
                if row and now < row[2]:
                    return _result('ACTIVE_BUDGET_EXISTS')
                conn.execute('INSERT INTO probe_budget(created,expires,allowance,used,reserve) VALUES (?,?,?,?,?)',
                             (now, now + WINDOW_SECONDS, limit, 0, reserve))
                return _result('BUDGET_AUTHORIZED', allowance=limit, used=0, reserve=reserve, expires_at=now+WINDOW_SECONDS)
        except (sqlite3.Error, OSError, ValueError, TypeError, OverflowError, KeyError):
            return _result('BUDGET_UNAVAILABLE')

    def status(self):
        if not self.path.is_file():
            return _result('BUDGET_REQUIRED')
        try:
            from nexus_ledger_bridge import require_native_ledger
            require_native_ledger(self.path)
            with closing(sqlite3.connect(self.path.resolve().as_uri() + '?mode=ro', uri=True, timeout=2)) as conn:
                row = self._read(conn)
                if row is None:
                    return _result('BUDGET_REQUIRED')
                _, created, expires, allowance, used, reserve = row
                now = int(self.clock())
                state = ('BUDGET_EXPIRED' if not created <= now < expires else
                         'BUDGET_EXHAUSTED' if used >= allowance else 'BUDGET_AVAILABLE')
                return _result(state, allowance=allowance, used=used, remaining_local=allowance-used,
                               reserve=reserve, expires_at=expires)
        except (sqlite3.Error, OSError, ValueError, TypeError, OverflowError, KeyError):
            return _result('BUDGET_UNAVAILABLE')

    def reserve_cloud_attempt(self, provider):
        """Local counter only. Never grants execution or billing approval."""
        try:
            with closing(self._connect(create=True)) as conn, conn:
                conn.execute('BEGIN IMMEDIATE')
                return _result(_claim(conn,self.clock(),provider) or 'ATTEMPT_RESERVED')
        except (sqlite3.Error,OSError,ValueError,TypeError,KeyError):
            return _result('BUDGET_UNAVAILABLE')

    def reserve_attempt(self, *, remaining=None, reserve=None, model=None, tokens=0):
        if not _valid(remaining, reserve):
            return _result('QUOTA_UNKNOWN_OR_RESERVED')
        if not self.path.is_file():
            return _result('BUDGET_REQUIRED')
        try:
            with closing(self._connect()) as conn, conn:
                conn.execute('BEGIN IMMEDIATE')
                row = self._read(conn)
                if row is None:
                    return _result('BUDGET_REQUIRED')
                i, created, expires, allowance, used, saved_reserve = row
                if not created <= int(self.clock()) < expires:
                    return _result('BUDGET_EXPIRED')
                effective_reserve = max(reserve, saved_reserve)
                if used >= allowance:
                    return _result('BUDGET_EXHAUSTED')
                # A lower quota declaration permanently tightens this batch.
                allowance = min(allowance, used + max(0, remaining-effective_reserve))
                conn.execute('UPDATE probe_budget SET allowance=?,reserve=? WHERE id=?',
                             (allowance,effective_reserve,i))
                if used >= allowance:
                    return _result('QUOTA_UNKNOWN_OR_RESERVED')
                if model is not None:
                    blocked = _claim(conn,self.clock(),'gemini',model,tokens)
                    if blocked:
                        return _result(blocked)
                conn.execute('UPDATE probe_budget SET used=used+1 WHERE id=?', (i,))
                return _result('ATTEMPT_RESERVED', allowance=allowance, used=used+1,
                               remaining_local=allowance-used-1, reserve=max(reserve,saved_reserve))
        except (sqlite3.Error, OSError, ValueError, TypeError, OverflowError, KeyError):
            return _result('BUDGET_UNAVAILABLE')
