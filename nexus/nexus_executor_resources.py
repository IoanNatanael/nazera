"""NX-218 per-domain executor quota registry, availability service, validator, and UI/Coordinator projection."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import threading
import time
from zoneinfo import ZoneInfo

SCHEMA_VERSION = 'executor_resources_v1'
REGISTRY_SETTING_KEY = 'executor_resources_registry_v1'
PROFILES_SETTING_KEY = 'codex_profiles_v1'
MAX_OBSERVATION_AGE_S = 660.0
DEFAULT_TTL_S = 300.0
LIMITED_TTL_S = 60.0

BUCHAREST = ZoneInfo('Europe/Bucharest')
PACIFIC = ZoneInfo('America/Los_Angeles')

_ISO_UTC_RE = re.compile(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$')
_DOMAIN_ID_RE = re.compile(r'^D[0-9]{1,4}$')
_GUARD_KEY_RE = re.compile(
    r'^(?:D[1-9][0-9]{0,5}'
    r'|codex:(?:acct|shared):[A-Za-z0-9._:-]{1,80}'
    r'|browser:[A-Za-z0-9._:-]{1,80}'
    r'|agy:local:(?:gemini|3p)'
    r'|ornith:local'
    r'|opencode:proj-[0-9a-f]{16}:[A-Za-z0-9_.-]{1,72})$'
)
_MODEL_RE = re.compile(r'^[A-Za-z0-9_.-]{1,72}$')
_EMAIL_RE = re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}')

_ALLOWED_STATES = frozenset(('READY', 'UNKNOWN', 'EXHAUSTED', 'STALE', 'BLOCKED', 'BUSY', 'UNCONFIGURED'))
_OPENCODE_STATES = _ALLOWED_STATES | frozenset(('LOCAL_ONLY',))
_ALLOWED_REASONS = frozenset((
    'CHECKED', 'AUTH_REQUIRED', 'LOCAL_LEDGER', 'EXPIRED', 'INCOMPLETE',
    'COOLDOWN', 'LIMIT_REACHED', 'POLICY', 'OFFLINE', 'CAPACITY',
))
_WINDOW_STATES = frozenset(('OBSERVED', 'DISABLED', 'UNKNOWN', 'EXHAUSTED', 'STALE'))
_METRICS = frozenset(('RPM', 'TPM', 'RPD', 'TPD'))
_METER_SOURCES = frozenset(('LOCAL_RESERVED', 'LOCAL_ESTIMATE', 'CONFIG_ONLY', 'PROVIDER'))
_TOKEN_BASES = frozenset(('INPUT', 'OUTPUT', 'TOTAL', 'PROVIDER_DEFINED'))
_ORNITH_ROLES = frozenset(('BRAIN', 'TOOLS', 'CODING'))
_CATALOG_REASONS = frozenset((
    'MODEL_UNVERIFIED', 'NO_SUPPORTED_METHOD', 'FREE_ONLY_UNVERIFIED',
    'PRODUCT_ONLY', 'QUOTA_MAPPING_UNKNOWN', 'PENDING_QUALIFICATION',
))


def iso_utc(ts: float) -> str:
    return datetime.fromtimestamp(float(ts), timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def format_bucharest(ts: float | str | None) -> str:
    if ts is None:
        return 'necunoscută'
    if isinstance(ts, str):
        try:
            dt = datetime.fromisoformat(ts.replace('Z', '+00:00')).astimezone(BUCHAREST)
        except ValueError:
            return 'necunoscută'
    else:
        dt = datetime.fromtimestamp(float(ts), timezone.utc).astimezone(BUCHAREST)
    return dt.strftime('%d.%m.%Y %H:%M %Z')


def next_pacific_midnight_utc(now: float) -> float:
    """Next calendar midnight in America/Los_Angeles (DST-aware)."""
    local_now = datetime.fromtimestamp(float(now), PACIFIC)
    next_day = local_now.date() + timedelta(days=1)
    midnight = datetime(next_day.year, next_day.month, next_day.day, 0, 0, 0, tzinfo=PACIFIC)
    return midnight.timestamp()


def safe_pct_from_fraction(fraction: float) -> int | float:
    """Convert [0, 1] fraction to [0, 100] without rounding tiny positive to 0 or incomplete to 100."""
    val = float(fraction) * 100.0
    if val <= 0.0:
        return 0
    if val >= 100.0:
        return 100
    rounded = round(val, 2)
    if rounded <= 0.0:
        return 0.01
    if rounded >= 100.0:
        return 99.99
    if rounded == int(rounded):
        return int(rounded)
    return rounded


def opaque_hash(prefix: str, value: str) -> str:
    return f'{prefix}-{hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]}'


def _is_int(v) -> bool:
    return type(v) is int


def _is_num(v) -> bool:
    return type(v) in (int, float) and math.isfinite(v)


def _valid_iso(v) -> bool:
    if not isinstance(v, str) or not _ISO_UTC_RE.fullmatch(v):
        return False
    try:
        datetime.fromisoformat(v.replace('Z', '+00:00'))
        return True
    except ValueError:
        return False


def _validate_window(w) -> None:
    if not isinstance(w, dict):
        raise ValueError('window must be object')
    allowed_keys = {'duration_min', 'state', 'remaining_pct', 'reset_at'}
    if set(w) - allowed_keys:
        raise ValueError(f'unexpected window keys: {set(w) - allowed_keys}')
    if not _is_int(w.get('duration_min')) or w['duration_min'] < 1:
        raise ValueError('invalid duration_min')
    st = w.get('state')
    if st not in _WINDOW_STATES:
        raise ValueError(f'invalid window state: {st}')
    if 'reset_at' in w and not _valid_iso(w['reset_at']):
        raise ValueError('invalid window reset_at')
    if st == 'OBSERVED':
        if 'remaining_pct' not in w or not _is_num(w['remaining_pct']) or not 0 <= w['remaining_pct'] <= 100:
            raise ValueError('OBSERVED window requires 0..100 remaining_pct')
    elif st == 'EXHAUSTED':
        if 'remaining_pct' in w and w['remaining_pct'] != 0:
            raise ValueError('EXHAUSTED window remaining_pct must be 0')
    else:
        if 'remaining_pct' in w:
            raise ValueError(f'{st} window must not include remaining_pct')


def _validate_meter(m) -> None:
    if not isinstance(m, dict):
        raise ValueError('meter must be object')
    allowed_keys = {'metric', 'source', 'used', 'limit', 'reset_at', 'token_basis'}
    if set(m) - allowed_keys:
        raise ValueError(f'unexpected meter keys: {set(m) - allowed_keys}')
    metric = m.get('metric')
    source = m.get('source')
    if metric not in _METRICS or source not in _METER_SOURCES:
        raise ValueError('invalid meter metric/source')
    if not _is_int(m.get('limit')) or m['limit'] < 0:
        raise ValueError('invalid meter limit')
    if 'reset_at' in m and not _valid_iso(m['reset_at']):
        raise ValueError('invalid meter reset_at')
    if source == 'CONFIG_ONLY':
        if 'used' in m:
            raise ValueError('CONFIG_ONLY meter must not include used')
    else:
        if not _is_int(m.get('used')) or m['used'] < 0:
            raise ValueError('non-CONFIG_ONLY meter requires non-negative integer used')
    if metric in ('TPM', 'TPD'):
        if m.get('token_basis') not in _TOKEN_BASES:
            raise ValueError('TPM/TPD meter requires valid token_basis')
    elif 'token_basis' in m and m['token_basis'] not in _TOKEN_BASES:
        raise ValueError('invalid token_basis')


def validate_executor_resources_v1(obj: dict, *, allow_synthetic: bool = False) -> dict:
    """Strict structural + semantic validator matching executor_resources_v1.schema.json."""
    if not isinstance(obj, dict):
        raise ValueError('payload must be object')
    if set(obj) - {'schema', 'mode', 'revision', 'as_of', 'domains', 'catalog'}:
        raise ValueError('unexpected top-level keys')
    if obj.get('schema') != SCHEMA_VERSION:
        raise ValueError('invalid schema')
    mode = obj.get('mode')
    if mode not in ('LIVE', 'SYNTHETIC'):
        raise ValueError('invalid mode')
    if mode == 'SYNTHETIC' and not allow_synthetic:
        raise ValueError('SYNTHETIC payload cannot be used in LIVE routes')
    if not _is_int(obj.get('revision')) or obj['revision'] < 0:
        raise ValueError('invalid revision')
    if not _valid_iso(obj.get('as_of')):
        raise ValueError('invalid as_of')

    # Never allow email addresses or local paths to leak into projection
    serialized = json.dumps(obj, ensure_ascii=False)
    if _EMAIL_RE.search(serialized):
        raise ValueError('PII/email detected in executor_resources_v1')

    domains = obj.get('domains')
    if not isinstance(domains, list) or not 1 <= len(domains) <= 64:
        raise ValueError('domains must be a non-empty list (1..64)')

    seen_domains = set()
    for d in domains:
        if not isinstance(d, dict):
            raise ValueError('domain entry must be object')
        svc = d.get('service')
        dom_id = d.get('domain')
        if not isinstance(dom_id, str) or not _DOMAIN_ID_RE.fullmatch(dom_id) or dom_id in seen_domains:
            raise ValueError(f'invalid or duplicate domain id: {dom_id}')
        seen_domains.add(dom_id)
        if not _valid_iso(d.get('observed_at')) or not _valid_iso(d.get('valid_until')):
            raise ValueError('invalid observed_at/valid_until')
        if 'recheck_at' in d and not _valid_iso(d['recheck_at']):
            raise ValueError('invalid recheck_at')
        if d.get('reason') not in _ALLOWED_REASONS:
            raise ValueError(f'invalid reason: {d.get("reason")}')
        ex = d.get('executors')
        if not isinstance(ex, list) or not ex or len(ex) != len(set(ex)):
            raise ValueError('invalid executors list')

        base_keys = {'service', 'executors', 'domain', 'state', 'reason', 'observed_at', 'valid_until', 'recheck_at'}
        st = d.get('state')
        if svc == 'codex':
            if set(d) - (base_keys | {'windows'}) or not all(x in ('CODEX_1', 'CODEX_2') for x in ex):
                raise ValueError('invalid codex domain keys/executors')
            if st not in _ALLOWED_STATES:
                raise ValueError('invalid codex state')
            wins = d.get('windows')
            if not isinstance(wins, list) or (st == 'READY' and not wins):
                raise ValueError('codex READY requires >=1 window')
            for w in wins:
                _validate_window(w)
        elif svc == 'agy':
            if set(d) - (base_keys | {'family', 'windows'}) or not all(x == 'ANTIGRAVITY' for x in ex):
                raise ValueError('invalid agy domain keys/executors')
            if st not in _ALLOWED_STATES or d.get('family') not in ('gemini', '3p'):
                raise ValueError('invalid agy state/family')
            wins = d.get('windows')
            if not isinstance(wins, list) or (st == 'READY' and not wins):
                raise ValueError('agy READY requires >=1 window')
            for w in wins:
                _validate_window(w)
        elif svc == 'opencode':
            if set(d) - (base_keys | {'model', 'counters'}) or not all(x == 'OPENCODE' for x in ex):
                raise ValueError('invalid opencode domain keys/executors')
            if st not in _OPENCODE_STATES or not isinstance(d.get('model'), str) or not _MODEL_RE.fullmatch(d['model']):
                raise ValueError('invalid opencode state/model')
            ctrs = d.get('counters')
            if not isinstance(ctrs, list) or (st in ('READY', 'LOCAL_ONLY') and not ctrs):
                raise ValueError('opencode READY/LOCAL_ONLY requires >=1 counter')
            for c in ctrs:
                _validate_meter(c)
        elif svc == 'ornith':
            if set(d) - (base_keys | {'slots_free', 'roles'}) or not all(x == 'ORNITH' for x in ex):
                raise ValueError('invalid ornith domain keys/executors')
            if st not in _ALLOWED_STATES:
                raise ValueError('invalid ornith state')
            if 'slots_free' in d and (not _is_int(d['slots_free']) or d['slots_free'] < 0):
                raise ValueError('invalid slots_free')
            roles = d.get('roles')
            if not isinstance(roles, list) or len(roles) != len(set(roles)) or not all(r in _ORNITH_ROLES for r in roles):
                raise ValueError('invalid ornith roles')
            if st == 'READY' and not roles:
                raise ValueError('ornith READY requires >=1 role')
        else:
            raise ValueError(f'unknown service: {svc}')

    if 'catalog' in obj:
        cat = obj['catalog']
        if not isinstance(cat, list) or len(cat) > 1:
            raise ValueError('catalog must be array of max 1 entry')
        for item in cat:
            req = {'service', 'label', 'source', 'eligible', 'reason', 'rpm', 'tpm', 'rpd'}
            if not isinstance(item, dict) or set(item) != req:
                raise ValueError('invalid catalog entry keys')
            if (item['service'] != 'opencode' or item['label'] != 'Antigravity'
                    or item['source'] != 'CONFIG_ONLY' or item['eligible'] is not False
                    or item['reason'] not in _CATALOG_REASONS
                    or not all(_is_int(item[k]) and item[k] >= 0 for k in ('rpm', 'tpm', 'rpd'))):
                raise ValueError('invalid catalog entry values')
    return obj


def _load_provider_limits(limits_path: Path | None = None) -> dict:
    p = limits_path or (Path(__file__).resolve().parent / 'config' / 'provider_limits.json')
    try:
        return json.loads(p.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def _normalize_codex_account_id(account_id: str) -> str:
    raw = str(account_id or '').strip()
    if not raw:
        return ''
    if re.fullmatch(r'(?:acct|codex)-[0-9a-f]{16}', raw):
        return raw
    return opaque_hash('codex', raw)


class ResourceRegistry:
    """Authoritative local per-domain consumption registry & availability service."""

    def __init__(self, store=None, *, clock=time.time, limits_path: Path | None = None):
        self.store = store
        self.clock = clock
        self.limits_path = limits_path
        self._lock = threading.RLock()
        self._domain_locks: dict[str, threading.RLock] = {}
        self._active_attempts: dict[str, dict[str, float]] = {}  # domain_key -> {attempt_id: ts}
        if store is None:
            self._state = self._load_state()
            return
        with store._lock:
            shared = getattr(store, '_executor_registry_owner', None)
            if shared is not None:
                self._state = shared._state
                self._lock = shared._lock
                self._domain_locks = shared._domain_locks
                self._active_attempts = shared._active_attempts
                return
            self._state = self._load_state()
            self._migrate_legacy_codex_if_needed()
            self._upgrade_accounts()
            store._executor_registry_owner = self

    def _upgrade_accounts(self):
        # Canonical per-account keys survive transitions between one and two profiles.
        def canonical(key):
            if key in ('codex:acct:local-CODEX_1', 'codex:acct:local-CODEX_2'):
                return key
            if key.startswith(('codex:shared:', 'codex:acct:')):
                return 'codex:acct:' + _normalize_codex_account_id(key.split(':', 2)[2])
            return key

        if self._state.get('account_schema') == 2:
            return
        for prof in self._state['codex_profiles'].values():
            prof['account_id'] = _normalize_codex_account_id(prof.get('account_id'))
            prof['identity_verified'] = False  # legacy settings alone could assert verification
        for entry in self._state['guard_bindings'].values():
            entry['domain'] = canonical(entry['domain'])
        for section in ('domain_ids', 'codex_domains'):
            records = self._state[section]
            for key in list(records):
                target = canonical(key)
                if target == key:
                    continue
                old = records.pop(key)
                if section == 'domain_ids':
                    records.setdefault(target, old)
                    continue
                other = records.get(target, {})
                merged = dict(max((old, other), key=lambda x: x.get('source_at', 0)))
                merged['blocked_until'] = max(x.get('blocked_until', 0) for x in (old, other))
                merged['last_limit_at'] = max(x.get('last_limit_at', 0) or
                    (x.get('source_at') or x.get('observed_at', 0) if x.get('limited') else 0)
                    for x in (old, other))
                records[target] = merged
        with self.store.db:
            for key, raw in list(self.store.db.execute("SELECT key,value FROM settings WHERE key LIKE 'guard_r1:codex:%'")):
                domain = key[len('guard_r1:'):]
                # Per-URL event caches carry the same account key plus a URL digest.
                if domain.count(':') == 3:
                    base, suffix = domain.rsplit(':', 1)
                    if canonical(base) != base:
                        event = json.loads(raw)
                        if 'domain' in event.get('event', {}):
                            event['event']['domain'] = canonical(base)
                        self.store.db.execute('INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)',
                            ('guard_r1:' + canonical(base) + ':' + suffix, json.dumps(event)))
                        self.store.db.execute('DELETE FROM settings WHERE key=?', (key,))
                    continue
                if domain.count(':') != 2 or canonical(domain) == domain:
                    continue
                target = 'guard_r1:' + canonical(domain)
                old = json.loads(raw)
                current = json.loads(self.store.get_setting(target, '{}'))
                if old.get('busy_until', 0) > current.get('busy_until', 0):
                    current, old = old, current
                for field in ('last_limit_at', 'retry', 'revision', 'evidence_at'):
                    current[field] = max(current.get(field, 0), old.get(field, 0))
                current['revision'] += 1
                self.store.db.execute('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)', (target, json.dumps(current)))
                self.store.db.execute('DELETE FROM settings WHERE key=?', (key,))
            self._state['account_schema'] = 2
            self.store.db.execute('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)',
                                  (REGISTRY_SETTING_KEY, json.dumps(self._state)))

    def _load_state(self) -> dict:
        default = {
            'revision': 0,
            'next_domain_num': 1,
            'domain_ids': {},  # canonical_key -> "D1"
            'guard_bindings': {},  # url_digest -> {'domain': canonical_key, 'domain_id': 'D1', ...}
            'codex_profiles': {
                'CODEX_1': {'configured': True, 'profile_dir': '', 'account_id': '', 'identity_verified': False, 'profile_rev': 1},
                'CODEX_2': {'configured': False, 'profile_dir': '', 'account_id': '', 'identity_verified': False, 'profile_rev': 0},
            },
            'codex_domains': {},     # domain_key -> observation dict
            'agy_domains': {},       # family ('gemini'|'3p') -> observation dict
            'opencode_domains': {},  # project_model_key -> observation dict
            'opencode_restrictions': {},  # project_model_key -> {'until': float, 'reason': str}
            'ornith_state': None,
        }
        if self.store is None:
            return default
        raw = self.store.get_setting(REGISTRY_SETTING_KEY)
        if not raw:
            return default
        try:
            loaded = json.loads(raw)
            if isinstance(loaded, dict):
                for k, v in default.items():
                    loaded.setdefault(k, v)
                return loaded
        except (ValueError, TypeError):
            pass
        return default

    @contextmanager
    def _state_lock(self):
        if self.store is not None:
            with self.store._lock:
                with self._lock:
                    yield
        else:
            with self._lock:
                yield

    def _save_state(self) -> None:
        if self.store is not None:
            self.store.set_setting(REGISTRY_SETTING_KEY, json.dumps(self._state, ensure_ascii=False))

    def _migrate_legacy_codex_if_needed(self) -> None:
        """Conservatively migrate legacy codex_limits_v1 to CODEX_1 only; never copy to CODEX_2."""
        if self.store is None or self._state['codex_domains']:
            return
        raw = self.store.get_setting('codex_limits_v1')
        if not raw:
            return
        try:
            old = json.loads(raw)
        except (ValueError, TypeError):
            return
        if not isinstance(old, dict):
            return
        now = float(self.clock())
        until = float(old.get('until') or 0)
        at = float(old.get('at') or now)
        limited = bool(old.get('limited')) or (until > now)
        windows = []
        for dur_s, pair in sorted((old.get('windows') or {}).items()):
            try:
                dur = int(dur_s)
                left, reset = pair[0], pair[1]
            except (ValueError, TypeError, IndexError):
                continue
            if reset is not None and float(reset) <= now:
                windows.append({'duration_min': dur, 'state': 'STALE', 'reset_at': iso_utc(float(reset))})
            elif left == 0:
                w = {'duration_min': dur, 'state': 'EXHAUSTED', 'remaining_pct': 0}
                if reset is not None:
                    w['reset_at'] = iso_utc(float(reset))
                windows.append(w)
            else:
                w = {'duration_min': dur, 'state': 'OBSERVED', 'remaining_pct': left}
                if reset is not None:
                    w['reset_at'] = iso_utc(float(reset))
                windows.append(w)
        key = self._codex_domain_key('CODEX_1')
        self._domain_id(key)
        self._state['codex_domains'][key] = {
            'observed_at': at,
            'valid_until': min(at + DEFAULT_TTL_S, until) if until > now else at + DEFAULT_TTL_S,
            'limited': limited,
            'blocked_until': until if until > now else 0.0,
            'windows': windows,
            'reason': 'LIMIT_REACHED' if limited else ('CHECKED' if windows else 'EXPIRED'),
            'profile_rev': self._state['codex_profiles']['CODEX_1']['profile_rev'],
            'migrated_legacy': True,
        }
        self._state['revision'] += 1
        self._save_state()

    def _domain_id(self, canonical_key: str) -> str:
        mapping = self._state['domain_ids']
        if canonical_key not in mapping:
            mapping[canonical_key] = f"D{self._state['next_domain_num']}"
            self._state['next_domain_num'] += 1
        return mapping[canonical_key]

    def domain_id(self, canonical_key: str) -> str:
        with self._state_lock():
            existed = canonical_key in self._state['domain_ids']
            dom_id = self._domain_id(canonical_key)
            if not existed:
                self._save_state()
            return dom_id

    def bind_guard_url(self, url: str, domain: str) -> dict:
        """Persistently bind a canonical URL digest to an opaque ResourceRegistry domain."""
        if not isinstance(url, str) or not url.strip():
            raise ValueError('unverified url')
        if not isinstance(domain, str) or not domain.strip():
            raise ValueError('unverified domain')
        if _EMAIL_RE.search(domain) or '://' in domain or any(ch.isspace() for ch in domain):
            raise ValueError('unverified domain')
        with self._state_lock():
            executor = None
            profile_rev = None
            canonical_domain = domain
            if domain in ('CODEX_1', 'CODEX_2'):
                prof = self._state['codex_profiles'][domain]
                if not prof.get('configured') or not prof.get('identity_verified'):
                    raise ValueError('unverified domain')
                executor = domain
                profile_rev = int(prof.get('profile_rev') or 0)
                canonical_domain = self._codex_domain_key(domain)
                if not re.fullmatch(r'codex:acct:(?:acct|codex)-[0-9a-f]{16}', canonical_domain):
                    raise ValueError('invalid account key')
            elif domain.startswith('codex:') or not _GUARD_KEY_RE.fullmatch(domain):
                raise ValueError('unverified domain')
            if canonical_domain.startswith('codex:unconfigured:'):
                raise ValueError('unverified domain')

            url_digest = hashlib.sha256(url.encode('utf-8')).hexdigest()
            bindings = self._state.setdefault('guard_bindings', {})
            existing = bindings.get(url_digest)
            if existing is not None:
                if existing.get('domain') != canonical_domain:
                    raise ValueError('domain switch denied')
                if executor is not None and existing.get('executor') != executor:
                    raise ValueError('domain switch denied')
                if profile_rev is not None and existing.get('profile_rev') != profile_rev:
                    raise ValueError('domain switch denied')
                return dict(existing)

            if re.fullmatch(r'D[1-9][0-9]{0,5}', canonical_domain):
                dom_id = canonical_domain
            else:
                dom_id = self._domain_id(canonical_domain)
            entry = {
                'domain': canonical_domain,
                'domain_id': dom_id,
            }
            if executor is not None:
                entry['executor'] = executor
                entry['profile_rev'] = profile_rev
            bindings[url_digest] = entry
            self._save_state()
            return dict(entry)

    def resolve_guard_binding(self, url: str) -> dict | None:
        """Return persisted opaque guard binding and whether it still matches live profile state."""
        if not isinstance(url, str) or not url:
            return None
        url_digest = hashlib.sha256(url.encode('utf-8')).hexdigest()
        with self._state_lock():
            entry = self._state.get('guard_bindings', {}).get(url_digest)
            if not isinstance(entry, dict):
                return None
            res = dict(entry)
            valid = True
            dom = str(res.get('domain') or '')
            ex = res.get('executor')
            if ex in ('CODEX_1', 'CODEX_2'):
                prof = self._state['codex_profiles'][ex]
                if (not prof.get('configured') or not prof.get('identity_verified')
                        or int(prof.get('profile_rev') or 0) != res.get('profile_rev')
                        or self._codex_domain_key(ex) != dom):
                    valid = False
            elif dom.startswith('codex:'):
                valid = False
            res['valid'] = valid
            return res

    def check_domain_read_only(self, domain: str, *, now: float | None = None) -> dict:
        """Pure read-only local check of domain eligibility in ResourceRegistry (no probes)."""
        stamp = float(self.clock() if now is None else now)
        with self._state_lock():
            if not isinstance(domain, str) or not domain:
                return {'known': False, 'eligible': False, 'reason': 'IDENTITY', 'blocked_until': 0.0}
            if domain.startswith('codex:'):
                matching_execs = [
                    ex for ex in ('CODEX_1', 'CODEX_2')
                    if self._state['codex_profiles'][ex].get('configured')
                    and self._codex_domain_key(ex) == domain
                ]
                if not matching_execs:
                    return {'known': True, 'eligible': False, 'reason': 'IDENTITY', 'blocked_until': 0.0}
                if not all(self._state['codex_profiles'][ex].get('identity_verified') for ex in matching_execs):
                    return {'known': True, 'eligible': False, 'reason': 'IDENTITY', 'blocked_until': 0.0}
                snap = self.codex_quota_snapshot(matching_execs[0], now=stamp)
                st = snap.get('state')
                record = self._state['codex_domains'].get(domain, {})
                observed = record.get('source_at')
                if (type(observed) not in (int, float) or not math.isfinite(observed)
                        or not 0 < observed <= stamp or not record.get('source_verified')):
                    observed = None
                if st == 'EXHAUSTED':
                    return {
                        'known': True,
                        'eligible': False,
                        'reason': 'EXHAUSTED',
                        'blocked_until': float(snap.get('until') or 0.0),
                        'observed_at': observed or 0.0,
                    }
                if st != 'READY' or observed is None:
                    return {
                        'known': True,
                        'eligible': False,
                        'reason': 'NO_EVIDENCE',
                        'blocked_until': 0.0,
                        'observed_at': observed or 0.0,
                    }
                return {
                    'known': True,
                    'eligible': True,
                    'reason': 'READY',
                    'blocked_until': 0.0,
                    'observed_at': observed or 0.0,
                }
            if domain.startswith('agy:local:'):
                fam = domain.split(':', 2)[2]
                rec = self._state.get('agy_domains', {}).get(fam)
                if not rec:
                    return {'known': True, 'eligible': False, 'reason': 'NO_EVIDENCE', 'blocked_until': 0.0}
                obs_at = float(rec.get('observed_at') or 0.0)
                st = rec.get('state')
                if st == 'EXHAUSTED':
                    return {'known': True, 'eligible': False, 'reason': 'EXHAUSTED', 'blocked_until': 0.0, 'observed_at': obs_at}
                if st != 'READY' or (stamp - obs_at) > MAX_OBSERVATION_AGE_S:
                    return {'known': True, 'eligible': False, 'reason': 'NO_EVIDENCE', 'blocked_until': 0.0, 'observed_at': obs_at}
                return {'known': True, 'eligible': True, 'reason': 'READY', 'blocked_until': 0.0, 'observed_at': obs_at}
            if domain == 'ornith:local':
                orn = self._state.get('ornith_state')
                if not orn or not orn.get('online') or orn.get('slots_free', 0) <= 0 or not orn.get('roles'):
                    return {'known': True, 'eligible': False, 'reason': 'NO_EVIDENCE', 'blocked_until': 0.0}
                obs_at = float(orn.get('observed_at') or 0.0)
                return {'known': True, 'eligible': True, 'reason': 'READY', 'blocked_until': 0.0, 'observed_at': obs_at}
            return {'known': False, 'eligible': False, 'reason': 'NO_EVIDENCE', 'blocked_until': 0.0}

    def _domain_lock(self, canonical_key: str) -> threading.RLock:
        with self._lock:
            lk = self._domain_locks.get(canonical_key)
            if lk is None:
                lk = threading.RLock()
                self._domain_locks[canonical_key] = lk
            return lk

    # --- Codex profile & domain management ---

    def configure_codex_profile(
        self,
        executor: str,
        profile_dir: str,
        *,
        account_id: str = '',
        identity_verified: bool = False,
        configured: bool = True,
    ) -> int:
        """Bind CODEX_1/CODEX_2 to a profile, bumping revision & invalidating cached balance."""
        if executor not in ('CODEX_1', 'CODEX_2'):
            raise ValueError('Invalid Codex executor')
        with self._state_lock():
            prof = self._state['codex_profiles'][executor]
            prof['configured'] = bool(configured)
            prof['profile_dir'] = str(profile_dir or '')
            prof['account_id'] = _normalize_codex_account_id(account_id)
            prof['identity_verified'] = bool(identity_verified and prof['account_id'])
            prof['profile_rev'] = int(prof.get('profile_rev', 0)) + 1
            self._state['revision'] += 1
            self._save_state()
            return prof['profile_rev']

    def codex_profile(self, executor: str) -> dict:
        if executor not in ('CODEX_1', 'CODEX_2'):
            raise ValueError('Invalid Codex executor')
        with self._state_lock():
            return dict(self._state['codex_profiles'][executor])

    def codex_domain_key(self, executor: str) -> str:
        if executor not in ('CODEX_1', 'CODEX_2'):
            raise ValueError('Invalid Codex executor')
        with self._state_lock():
            return self._codex_domain_key(executor)

    def codex_identity_uncertain(self):
        with self._state_lock():
            profiles = self._state['codex_profiles'].values()
            # The factory CODEX_1 placeholder has no account, directory or lease.
            return all(p.get('configured') and (p.get('profile_dir') or p.get('account_id')
                       or p.get('profile_rev', 0) > 1) for p in profiles) and any(
                not p.get('identity_verified') for p in profiles)

    def _quota_view(self, key):
        # Never merge account evidence or move leases. During uncertainty all
        # original buckets remain fenced, with only a conservative deadline visible.
        domains = self._state['codex_domains']
        if key != 'codex:identity-hold':
            return domains.get(key)
        until = max((d.get('blocked_until', 0) for d in domains.values()), default=0)
        if until > self.clock():
            return dict(limited=True, blocked_until=until, windows=[], ok=False,
                        reason='LIMIT_REACHED', valid_until=until, observed_at=self.clock())
        return None

    def _codex_domain_key(self, executor: str) -> str:
        p1 = self._state['codex_profiles']['CODEX_1']
        p2 = self._state['codex_profiles']['CODEX_2']
        prof = p1 if executor == 'CODEX_1' else p2
        if not prof.get('configured'):
            return f'codex:unconfigured:{executor}'
        # Shared domain if both configured AND (same verified account_id OR either lacks verified identity)
        if p1.get('configured') and p2.get('configured'):
            both_verified = bool(p1.get('identity_verified') and p2.get('identity_verified'))
            if not both_verified and self.codex_identity_uncertain():
                return 'codex:identity-hold'
            if p1.get('account_id') == p2.get('account_id'):
                acct = p1.get('account_id') or 'unverified-shared'
                return f'codex:acct:{acct}'
        acct = prof.get('account_id') or f'local-{executor}'
        return f'codex:acct:{acct}'

    def is_codex_shared_quota(self) -> bool:
        with self._state_lock():
            p1 = self._state['codex_profiles']['CODEX_1']
            p2 = self._state['codex_profiles']['CODEX_2']
            if not (p1.get('configured') and p2.get('configured')):
                return False
            return self._codex_domain_key('CODEX_1') == self._codex_domain_key('CODEX_2')

    def record_codex_observation(self, executor: str, obs, *, profile_rev: int | None = None, now: float | None = None) -> bool:
        """Store a CodexQuotaObservation for the executor's domain, rejecting stale profile/revision responses."""
        if executor not in ('CODEX_1', 'CODEX_2'):
            raise ValueError('Invalid Codex executor')
        stamp = float(self.clock() if now is None else now)
        with self._state_lock():
            prof = self._state['codex_profiles'][executor]
            if not prof.get('configured'):
                return False
            if profile_rev is not None and profile_rev != prof.get('profile_rev'):
                return False  # Reject late response from previous profile
            source = obs.observed_at
            if type(source) not in (int, float) or not math.isfinite(source) or not 0 < source <= stamp:
                return False
            verified = bool(obs.identity_verified and obs.account_id)
            account = _normalize_codex_account_id(obs.account_id) if verified else prof['account_id']
            key = 'codex:acct:' + account if account else self._codex_domain_key(executor)
            prev = self._state['codex_domains'].get(key, {})
            last = prev.get('last_source_at', prev.get('source_at', 0)) or 0
            limit = prev.get('last_limit_at', 0)
            if prev.get('limited') and not limit:
                limit = prev.get('source_at') or prev.get('observed_at', 0)
            exhausted_now = any(w.state == 'EXHAUSTED' for w in obs.windows)
            # A limit wins ties. A positive sample never supersedes a tied restriction.
            if source < last or (source == last and (not exhausted_now or source == limit)):
                return False
            if not exhausted_now and source <= limit:
                return False
            if verified and obs.ok:
                if account != prof['account_id']:
                    prof['profile_rev'] += 1
                prof.update(account_id=account, identity_verified=True)
            self._domain_id(key)
            # Never let a failed read erase an active block/cooldown
            if (not obs.ok or not verified) and not exhausted_now and (
                    prev.get('limited') or prev.get('blocked_until', 0) > stamp):
                prev['last_error'] = obs.reason
                prev['last_negative_poll_at'] = stamp
                prev['last_source_at'] = source
                self._state['codex_domains'][key] = prev
                self._state['revision'] += 1
                self._save_state()
                return True

            wins = []
            exhausted = False
            blocked_until = 0.0
            for w in obs.windows:
                entry = {'duration_min': w.duration_min, 'state': w.state}
                if w.state == 'OBSERVED':
                    entry['remaining_pct'] = w.remaining_pct
                elif w.state == 'EXHAUSTED':
                    entry['remaining_pct'] = 0
                    exhausted = True
                    if w.reset_at and w.reset_at > blocked_until:
                        blocked_until = float(w.reset_at)
                if w.reset_at is not None:
                    entry['reset_at'] = iso_utc(w.reset_at)
                wins.append(entry)

            if exhausted and blocked_until <= stamp:
                blocked_until = stamp + LIMITED_TTL_S

            ttl = LIMITED_TTL_S if exhausted else DEFAULT_TTL_S
            valid_until = stamp + ttl
            for w in obs.windows:
                if w.reset_at and w.reset_at > stamp:
                    valid_until = min(valid_until, float(w.reset_at))

            self._state['codex_domains'][key] = {
                'observed_at': stamp,
                'source_at': source,
                'last_source_at': source,
                'last_negative_poll_at': stamp if not (verified and obs.ok) else prev.get('last_negative_poll_at', 0),
                'last_limit_at': source if exhausted else limit,
                'source_verified': bool(verified and obs.ok),
                'valid_until': valid_until,
                'limited': exhausted,
                'blocked_until': blocked_until,
                'windows': wins,
                'reason': 'LIMIT_REACHED' if exhausted else obs.reason,
                'ok': bool(obs.ok and verified),
                'profile_rev': prof['profile_rev'],
                'writer_executor': executor,
                'extra_domains': [
                    {
                        'limit_id': ed['limit_id'],
                        'windows': [
                            {'duration_min': ew.duration_min, 'state': ew.state,
                             **({'remaining_pct': ew.remaining_pct} if ew.state == 'OBSERVED' else ({'remaining_pct': 0} if ew.state == 'EXHAUSTED' else {})),
                             **({'reset_at': iso_utc(ew.reset_at)} if ew.reset_at is not None else {})}
                            for ew in ed['windows']
                        ],
                    }
                    for ed in (obs.extra_domains or ())
                ],
            }
            self._state['revision'] += 1
            self._save_state()
            return True

    def codex_blocked_until(self, executor: str, now: float | None = None) -> float:
        stamp = float(self.clock() if now is None else now)
        with self._state_lock():
            key = self._codex_domain_key(executor)
            rec = self._quota_view(key) or {}
            until = float(rec.get('blocked_until') or 0.0)
            return until if until > stamp else 0.0

    def codex_quota_snapshot(self, executor: str, *, now: float | None = None) -> dict:
        """Return executor-specific quota state derived purely from its authoritative domain."""
        if executor not in ('CODEX_1', 'CODEX_2'):
            raise ValueError('Invalid Codex executor')
        stamp = float(self.clock() if now is None else now)
        with self._state_lock():
            prof = dict(self._state['codex_profiles'][executor])
            shared = self.is_codex_shared_quota()
            if not prof.get('configured'):
                return {
                    'executor': executor,
                    'configured': False,
                    'shared': False,
                    'state': 'UNCONFIGURED',
                    'reason': 'AUTH_REQUIRED',
                    'at': 0.0,
                    'until': 0.0,
                    'limited': False,
                    'windows': {},
                    'profile_dir': str(prof.get('profile_dir') or ''),
                    'profile_rev': int(prof.get('profile_rev') or 0),
                }
            key = self._codex_domain_key(executor)
            rec = self._quota_view(key)
            if not rec:
                return {
                    'executor': executor,
                    'configured': True,
                    'shared': shared,
                    'state': 'UNKNOWN',
                    'reason': 'INCOMPLETE',
                    'at': 0.0,
                    'until': 0.0,
                    'limited': False,
                    'windows': {},
                    'profile_dir': str(prof.get('profile_dir') or ''),
                    'profile_rev': int(prof.get('profile_rev') or 0),
                }
            windows_map = {}
            any_exhausted = False
            any_stale = False
            for w in rec.get('windows', ()):
                dur = str(w.get('duration_min'))
                ra = w.get('reset_at')
                rts = None
                if ra:
                    try:
                        rts = datetime.fromisoformat(str(ra).replace('Z', '+00:00')).timestamp()
                    except ValueError:
                        rts = None
                st = w.get('state')
                if st == 'EXHAUSTED':
                    any_exhausted = True
                    windows_map[dur] = [0, rts]
                elif st == 'OBSERVED' and 'remaining_pct' in w:
                    if rts is not None and rts <= stamp:
                        any_stale = True
                        windows_map[dur] = [w['remaining_pct'], rts]
                    else:
                        windows_map[dur] = [w['remaining_pct'], rts]
                elif st == 'STALE':
                    any_stale = True
                    if rts is not None:
                        windows_map[dur] = [w.get('remaining_pct'), rts]
            obs_at = float(rec.get('observed_at') or 0.0)
            until = float(rec.get('blocked_until') or 0.0)
            if until <= stamp:
                until = 0.0
            limited = bool(any_exhausted or until > stamp)
            age = stamp - obs_at if obs_at else float('inf')
            if limited:
                st, reason = 'EXHAUSTED', 'LIMIT_REACHED'
            elif age > MAX_OBSERVATION_AGE_S or any_stale:
                st, reason = 'STALE', 'EXPIRED'
            elif not rec.get('ok', True) or not windows_map:
                st, reason = 'UNKNOWN', str(rec.get('reason') or 'INCOMPLETE')
            else:
                st, reason = 'READY', 'CHECKED'
            return {
                'executor': executor,
                'configured': True,
                'shared': shared,
                'state': st,
                'reason': reason,
                'at': obs_at,
                'until': until,
                'limited': limited,
                'windows': windows_map,
                'profile_dir': str(prof.get('profile_dir') or ''),
                'profile_rev': int(prof.get('profile_rev') or 0),
                'account_id': str(prof.get('account_id') or ''),
                'identity_verified': bool(prof.get('identity_verified')),
            }

    def sync_codex_profiles_from_store(self, store) -> None:
        """Apply explicit official Codex profile settings without disturbing unchanged profiles."""
        if store is None:
            return
        with self._state_lock():
            for executor in ('CODEX_1', 'CODEX_2'):
                key = executor.lower()
                current = self._state['codex_profiles'][executor]
                directory = store.get_setting(key + '_profile_dir', None)
                account = store.get_setting(key + '_account_id', None)
                if directory is None and account is None:
                    continue
                if directory is None:
                    directory = current.get('profile_dir')
                if account is None and directory == current.get('profile_dir'):
                    continue  # identity established locally, no explicit override
                directory = str(directory or '').strip()
                account = str(account or '').strip() if directory else ''
                if (directory != current.get('profile_dir') or
                        _normalize_codex_account_id(account) != current.get('account_id') or
                        bool(directory) != current.get('configured')):
                    self.configure_codex_profile(executor, directory, account_id=account,
                                                 identity_verified=False, configured=bool(directory))


    def sync_opencode_from_store(
        self,
        store,
        *,
        project_id: str | None = None,
        now: float | None = None,
    ) -> list[str]:
        """Project local OpenCode Gemini quota & policy into ResourceRegistry without API probes."""
        import os as _os
        stamp = float(self.clock() if now is None else now)
        try:
            from aml.provider_budget import default_budget_path, gemini_quota_snapshot
            snap = gemini_quota_snapshot(default_budget_path(), stamp)
        except Exception as exc:
            if store is not None:
                store.log(None, 'TELEMETRY_SYNC_ERROR', type(exc).__name__)
            return []
        proj = str(
            project_id
            or _os.environ.get('GOOGLE_CLOUD_PROJECT')
            or _os.environ.get('GEMINI_PROJECT_ID')
            or (store.get_setting('gemini_project_id', '') if store is not None else '')
            or 'default'
        ).strip()
        consent = (store.get_setting('opencode_text_fallback', '0') == '1') if store is not None else False
        has_key = bool(_os.environ.get('GEMINI_API_KEY', '').strip())
        authority_ok = bool(consent and has_key)
        recorded = []
        for row in snap.get('models', ()):
            model = str(row.get('model') or '').strip()
            if not model or model == 'Antigravity':
                continue
            rpd_lim = int(row.get('rpd') or 0)
            rpm_lim = int(row.get('rpm') or 0)
            tpm_lim = int(row.get('tpm') or 0)
            used = row.get('used')
            rpm_used = row.get('calls_60s')
            tpm_used = row.get('estimated_tokens_60s')
            state = str(row.get('state') or '')
            # Preserve existing provider-verified or restriction states when no local ledger change occurred
            key = self.record_opencode_status(
                project_id=proj,
                model=model,
                rpm_limit=rpm_lim,
                tpm_limit=tpm_lim,
                rpd_limit=rpd_lim,
                rpm_used=rpm_used if isinstance(rpm_used, int) else None,
                tpm_used=tpm_used if isinstance(tpm_used, int) else None,
                rpd_used=used if isinstance(used, int) else None,
                provider_quota_verified=False,
                billing_enabled=False,
                authority_ok=authority_ok,
                probe_budget_ok=(state != 'DISABLED'),
                ledger_available=(used is not None),
                exhausted_today=(state in ('DAILY_LIMIT_OBSERVED', 'LOCAL_DAILY_LIMIT')),
                now=stamp,
            )
            recorded.append(key)
        return recorded

    # --- Antigravity native adapter ---

    def record_agy_observation(
        self,
        obs,
        *,
        version_ok: bool = True,
        hash_ok: bool = True,
        authority_ok: bool = True,
        free_only: bool = True,
        use_g1_credits: bool = False,
        now: float | None = None,
    ) -> None:
        """Store Antigravity native CLI usage per family ('gemini' and '3p'), independent of API 100 RPD."""
        stamp = float(self.clock() if now is None else now)
        policy_ok = bool(version_ok and hash_ok and authority_ok and free_only and not use_g1_credits)
        by_family: dict[str, list] = {'gemini': [], '3p': []}
        if obs is not None and getattr(obs, 'windows', None):
            for w in obs.windows:
                wid = str(getattr(w, 'id', ''))
                fam = 'gemini' if wid.startswith('gemini-') else ('3p' if wid.startswith('3p-') else '')
                if not fam:
                    continue
                dur = 300 if wid.endswith('-5h') else (10080 if wid.endswith('-weekly') else 0)
                if dur < 1:
                    continue
                if getattr(w, 'disabled', False):
                    by_family[fam].append({'duration_min': dur, 'state': 'DISABLED'})
                    continue
                frac = getattr(w, 'remaining_fraction', None)
                reset_at = getattr(w, 'reset_at', None)
                if reset_at is not None and float(reset_at) <= stamp:
                    by_family[fam].append({'duration_min': dur, 'state': 'STALE', 'reset_at': iso_utc(float(reset_at))})
                elif frac is None:
                    by_family[fam].append({'duration_min': dur, 'state': 'UNKNOWN'})
                else:
                    pct = safe_pct_from_fraction(frac)
                    entry = {'duration_min': dur, 'state': 'EXHAUSTED' if pct == 0 else 'OBSERVED', 'remaining_pct': pct}
                    if reset_at is not None:
                        entry['reset_at'] = iso_utc(float(reset_at))
                    by_family[fam].append(entry)

        obs_reason = getattr(obs, 'reason', 'INCOMPLETE') if obs is not None else 'OFFLINE'
        obs_at = float(getattr(obs, 'at', stamp) or stamp) if obs is not None else stamp

        with self._state_lock():
            for fam in ('gemini', '3p'):
                key = f'agy:local:{fam}'
                self._domain_id(key)
                wins = by_family[fam]
                if not policy_ok:
                    st = 'BLOCKED'
                    reason = 'POLICY' if (not free_only or use_g1_credits or not version_ok or not hash_ok) else 'AUTH_REQUIRED'
                elif obs_reason != 'OBSERVED' or not wins:
                    st = 'UNKNOWN'
                    reason = 'INCOMPLETE' if obs_reason != 'OFFLINE' else 'OFFLINE'
                elif any(w['state'] == 'EXHAUSTED' for w in wins):
                    st = 'EXHAUSTED'
                    reason = 'LIMIT_REACHED'
                elif all(w['state'] == 'DISABLED' for w in wins):
                    st = 'BLOCKED'
                    reason = 'POLICY'
                elif any(w['state'] in ('STALE', 'UNKNOWN') for w in wins):
                    st = 'STALE' if any(w['state'] == 'STALE' for w in wins) else 'UNKNOWN'
                    reason = 'EXPIRED' if st == 'STALE' else 'INCOMPLETE'
                else:
                    st = 'READY'
                    reason = 'CHECKED'
                self._state['agy_domains'][fam] = {
                    'family': fam,
                    'observed_at': obs_at,
                    'valid_until': obs_at + DEFAULT_TTL_S,
                    'state': st,
                    'reason': reason,
                    'windows': wins,
                    'policy_ok': policy_ok,
                    'free_only': bool(free_only),
                    'use_g1_credits': bool(use_g1_credits),
                }
            self._state['revision'] += 1
            self._save_state()

    # --- OpenCode WSL / Gemini API adapter ---

    def record_opencode_status(
        self,
        *,
        project_id: str,
        model: str,
        rpm_limit: int,
        tpm_limit: int,
        rpd_limit: int,
        rpm_used: int | None = None,
        tpm_used: int | None = None,
        rpd_used: int | None = None,
        tpd_limit: int | None = None,
        tpd_used: int | None = None,
        tpd_reset_at: float | None = None,
        tpd_source: str = 'LOCAL_ESTIMATE',
        tpd_token_basis: str = 'INPUT',
        provider_quota_verified: bool = False,
        billing_enabled: bool | None = False,
        authority_ok: bool = True,
        probe_budget_ok: bool = True,
        ledger_available: bool = True,
        exhausted_today: bool = False,
        now: float | None = None,
    ) -> str:
        """Record project+model OpenCode quota state (two API keys on same project share one domain)."""
        stamp = float(self.clock() if now is None else now)
        proj_key = opaque_hash('proj', project_id) if project_id else 'proj-unknown'
        key = f'opencode:{proj_key}:{model}'
        with self._state_lock():
            self._domain_id(key)
            counters = []
            # RPM
            if rpm_used is not None and ledger_available:
                counters.append({'metric': 'RPM', 'source': 'PROVIDER' if provider_quota_verified else 'LOCAL_RESERVED',
                                 'used': int(rpm_used), 'limit': int(rpm_limit)})
            else:
                counters.append({'metric': 'RPM', 'source': 'CONFIG_ONLY', 'limit': int(rpm_limit)})
            # TPM (INPUT token basis, LOCAL_ESTIMATE)
            if tpm_used is not None and ledger_available:
                counters.append({'metric': 'TPM', 'source': 'PROVIDER' if provider_quota_verified else 'LOCAL_ESTIMATE',
                                 'used': int(tpm_used), 'limit': int(tpm_limit), 'token_basis': 'INPUT'})
            else:
                counters.append({'metric': 'TPM', 'source': 'CONFIG_ONLY', 'limit': int(tpm_limit), 'token_basis': 'INPUT'})
            # RPD (resets at America/Los_Angeles midnight with DST)
            rpd_reset = iso_utc(next_pacific_midnight_utc(stamp))
            if rpd_used is not None and ledger_available:
                counters.append({'metric': 'RPD', 'source': 'PROVIDER' if provider_quota_verified else 'LOCAL_RESERVED',
                                 'used': int(rpd_used), 'limit': int(rpd_limit), 'reset_at': rpd_reset})
            else:
                counters.append({'metric': 'RPD', 'source': 'CONFIG_ONLY', 'limit': int(rpd_limit), 'reset_at': rpd_reset})
            # Optional TPD ONLY when explicit limit exists (never derived from TPM * 1440)
            if tpd_limit is not None:
                tpd_entry = {'metric': 'TPD', 'source': tpd_source if (tpd_used is not None and ledger_available) else 'CONFIG_ONLY',
                             'limit': int(tpd_limit), 'token_basis': tpd_token_basis}
                if tpd_used is not None and ledger_available and tpd_entry['source'] != 'CONFIG_ONLY':
                    tpd_entry['used'] = int(tpd_used)
                if tpd_reset_at is not None:
                    tpd_entry['reset_at'] = iso_utc(tpd_reset_at)
                counters.append(tpd_entry)

            self._state['opencode_domains'][key] = {
                'model': model,
                'project_key': proj_key,
                'observed_at': stamp,
                'valid_until': stamp + 60.0,
                'counters': counters,
                'rpm_limit': int(rpm_limit),
                'tpm_limit': int(tpm_limit),
                'rpd_limit': int(rpd_limit),
                'rpm_used': rpm_used,
                'tpm_used': tpm_used,
                'rpd_used': rpd_used,
                'provider_quota_verified': bool(provider_quota_verified),
                'billing_enabled': billing_enabled,
                'authority_ok': bool(authority_ok),
                'probe_budget_ok': bool(probe_budget_ok),
                'ledger_available': bool(ledger_available),
                'exhausted_today': bool(exhausted_today),
            }
            self._state['revision'] += 1
            self._save_state()
            return key

    def record_opencode_http_incident(
        self,
        *,
        project_id: str,
        model: str,
        http_status: int,
        retry_after_s: float | None = None,
        daily_exhausted: bool = False,
        now: float | None = None,
    ) -> None:
        """Apply 429 (Retry-After cooldown, not automatic daily exhaustion) or 503 (availability incident)."""
        stamp = float(self.clock() if now is None else now)
        proj_key = opaque_hash('proj', project_id) if project_id else 'proj-unknown'
        key = f'opencode:{proj_key}:{model}'
        with self._state_lock():
            if http_status == 429:
                wait_s = max(1.0, float(retry_after_s)) if retry_after_s is not None else 60.0
                self._state['opencode_restrictions'][key] = {
                    'until': stamp + wait_s,
                    'reason': 'LIMIT_REACHED' if daily_exhausted else 'COOLDOWN',
                    'state': 'EXHAUSTED' if daily_exhausted else 'BLOCKED',
                    'http_status': 429,
                }
                if daily_exhausted and key in self._state['opencode_domains']:
                    self._state['opencode_domains'][key]['exhausted_today'] = True
            elif http_status == 503:
                wait_s = max(1.0, float(retry_after_s)) if retry_after_s is not None else 60.0
                self._state['opencode_restrictions'][key] = {
                    'until': stamp + wait_s,
                    'reason': 'OFFLINE',
                    'state': 'UNKNOWN',
                    'http_status': 503,
                }
            self._state['revision'] += 1
            self._save_state()

    # --- Ornith local adapter ---

    def record_ornith_status(
        self,
        *,
        online: bool,
        backend: str = 'llama.cpp',
        model: str = 'ornith:9b',
        slots_free: int = 1,
        roles: tuple[str, ...] = ('BRAIN', 'TOOLS'),
        ram_mb: int | None = None,
        vram_mb: int | None = None,
        shared_gpu_backends: int = 1,
        now: float | None = None,
    ) -> None:
        stamp = float(self.clock() if now is None else now)
        with self._state_lock():
            self._domain_id('ornith:local')
            clean_roles = [r for r in roles if r in _ORNITH_ROLES]
            self._state['ornith_state'] = {
                'online': bool(online),
                'backend': str(backend),
                'model': str(model),
                'slots_free': max(0, int(slots_free)),
                'roles': clean_roles,
                'ram_mb': int(ram_mb) if ram_mb is not None else None,
                'vram_mb': int(vram_mb) if vram_mb is not None else None,
                'shared_gpu_backends': max(1, int(shared_gpu_backends)),
                'observed_at': stamp,
                'valid_until': stamp + 60.0,
            }
            self._state['revision'] += 1
            self._save_state()

    def sync_ornith_status(
        self,
        *,
        online: bool,
        backend: str = 'llama.cpp',
        model: str = 'ornith:9b',
        local_fallback_allowed: bool = True,
        now: float | None = None,
    ) -> None:
        """Project cached Ornith health and active admission slots into ResourceRegistry."""
        stamp = float(self.clock() if now is None else now)
        with self._domain_lock('ornith:local'):
            busy = len(self._active_attempts.get('ornith:local') or {})
        slots_free = 0 if (busy > 0 or not online or not local_fallback_allowed) else 1
        roles = ('BRAIN', 'TOOLS') if local_fallback_allowed else ()
        self.record_ornith_status(
            online=bool(online),
            backend=backend,
            model=model,
            slots_free=slots_free,
            roles=roles,
            now=stamp,
        )

    # --- Concurrent local admission guard ---

    def reserve_local_admission(
        self,
        domain_key: str,
        attempt_id: str,
        *,
        max_concurrent: int = 1,
        remaining_slots: int | None = None,
        stop_active: bool = False,
        pause_active: bool = False,
        authority_ok: bool = True,
        free_only_ok: bool = True,
        is_synthetic: bool = False,
    ) -> tuple[bool, str]:
        """Serialize concurrent admission per shared domain and deduplicate by attempt_id."""
        if is_synthetic:
            return False, 'SYNTHETIC_NOT_ALLOWED'
        if stop_active or pause_active:
            return False, 'STOP_OR_PAUSE'
        if not authority_ok or not free_only_ok:
            return False, 'POLICY'
        lk = self._domain_lock(domain_key)
        with self._state_lock(), lk:
            if domain_key.startswith('codex:') and (domain_key == 'codex:identity-hold'
                    or self.codex_identity_uncertain()):
                return False, 'IDENTITY'
            active = self._active_attempts.setdefault(domain_key, {})
            if attempt_id in active:
                return True, 'ALREADY_RESERVED'
            cap = max_concurrent if remaining_slots is None else min(max_concurrent, remaining_slots)
            if len(active) >= max(0, cap):
                return False, 'CAPACITY'
            active[attempt_id] = float(self.clock())
            return True, 'RESERVED'

    def has_local_admission(self, domain_key, attempt_id):
        with self._domain_lock(domain_key):
            return attempt_id in self._active_attempts.get(domain_key, {})

    def release_local_admission(self, domain_key: str, attempt_id: str) -> None:
        lk = self._domain_lock(domain_key)
        with lk:
            active = self._active_attempts.get(domain_key)
            if active:
                active.pop(attempt_id, None)

    # --- Unified Snapshot (Coordinator JSON + UI View share exact same revision) ---

    def build_snapshot(self, *, now: float | None = None, mode: str = 'LIVE', include_catalog: bool = True) -> dict:
        stamp = float(self.clock() if now is None else now)
        with self._state_lock():
            domains = []

            # 1. Codex domains (deduplicated if CODEX_1 and CODEX_2 share a domain)
            codex_groups: dict[str, list[str]] = {}
            for ex in ('CODEX_1', 'CODEX_2'):
                k = self._codex_domain_key(ex)
                codex_groups.setdefault(k, []).append(ex)

            for key, executors in codex_groups.items():
                dom_id = self._domain_id(key)
                if key.startswith('codex:unconfigured:'):
                    domains.append({
                        'domain': dom_id,
                        'service': 'codex',
                        'executors': executors,
                        'state': 'UNCONFIGURED',
                        'reason': 'AUTH_REQUIRED',
                        'observed_at': iso_utc(stamp),
                        'valid_until': iso_utc(stamp + DEFAULT_TTL_S),
                        'windows': [],
                    })
                    continue
                rec = self._quota_view(key)
                if not rec:
                    domains.append({
                        'domain': dom_id,
                        'service': 'codex',
                        'executors': executors,
                        'state': 'UNKNOWN',
                        'reason': 'INCOMPLETE',
                        'observed_at': iso_utc(stamp),
                        'valid_until': iso_utc(stamp + LIMITED_TTL_S),
                        'windows': [],
                    })
                    continue
                obs_at = float(rec.get('observed_at') or stamp)
                valid_until = float(rec.get('valid_until') or obs_at + DEFAULT_TTL_S)
                blocked_until = float(rec.get('blocked_until') or 0.0)
                age = stamp - obs_at
                # Re-evaluate window expirations against current clock (never auto-reset to 100%)
                wins = []
                any_exhausted = False
                any_stale = False
                for w in rec.get('windows', []):
                    wcopy = dict(w)
                    ra = wcopy.get('reset_at')
                    if ra:
                        try:
                            rts = datetime.fromisoformat(ra.replace('Z', '+00:00')).timestamp()
                            if rts <= stamp:
                                wcopy = {'duration_min': wcopy['duration_min'], 'state': 'STALE', 'reset_at': ra}
                                any_stale = True
                        except ValueError:
                            pass
                    if wcopy.get('state') == 'EXHAUSTED':
                        any_exhausted = True
                    elif wcopy.get('state') == 'STALE':
                        any_stale = True
                    wins.append(wcopy)

                if any_exhausted or blocked_until > stamp:
                    st, reason = 'EXHAUSTED', 'LIMIT_REACHED'
                elif age > MAX_OBSERVATION_AGE_S or any_stale:
                    st, reason = 'STALE', 'EXPIRED'
                elif not rec.get('ok', True) or not wins:
                    st, reason = 'UNKNOWN', rec.get('reason', 'INCOMPLETE')
                else:
                    st, reason = 'READY', 'CHECKED'

                entry = {
                    'domain': dom_id,
                    'service': 'codex',
                    'executors': executors,
                    'state': st,
                    'reason': reason,
                    'observed_at': iso_utc(obs_at),
                    'valid_until': iso_utc(valid_until),
                    'windows': wins,
                }
                if blocked_until > stamp:
                    entry['recheck_at'] = iso_utc(blocked_until)
                domains.append(entry)

            # 2. Antigravity domains (gemini and 3p strictly separate)
            for fam in ('gemini', '3p'):
                rec = self._state['agy_domains'].get(fam)
                if not rec:
                    continue
                dom_id = self._domain_id(f'agy:local:{fam}')
                obs_at = float(rec.get('observed_at') or stamp)
                age = stamp - obs_at
                st = rec['state']
                reason = rec['reason']
                wins = list(rec.get('windows', []))
                if st == 'READY' and age > MAX_OBSERVATION_AGE_S:
                    st, reason = 'STALE', 'EXPIRED'
                domains.append({
                    'domain': dom_id,
                    'service': 'agy',
                    'executors': ['ANTIGRAVITY'],
                    'domain': dom_id,
                    'state': st,
                    'reason': reason,
                    'observed_at': iso_utc(obs_at),
                    'valid_until': iso_utc(float(rec.get('valid_until') or obs_at + DEFAULT_TTL_S)),
                    'family': fam,
                    'windows': wins,
                })

            # 3. OpenCode domains
            for key, rec in sorted(self._state['opencode_domains'].items()):
                dom_id = self._domain_id(key)
                obs_at = float(rec.get('observed_at') or stamp)
                restr = self._state['opencode_restrictions'].get(key)
                active_restr = restr if (restr and float(restr.get('until') or 0) > stamp) else None
                if rec.get('billing_enabled') is not False:
                    st, reason = 'BLOCKED', 'POLICY'
                elif not rec.get('authority_ok', True):
                    st, reason = 'BLOCKED', 'AUTH_REQUIRED'
                elif not rec.get('probe_budget_ok', True):
                    st, reason = 'BLOCKED', 'POLICY'
                elif not rec.get('ledger_available', True):
                    st, reason = 'UNKNOWN', 'OFFLINE'
                elif rec.get('rpd_limit', 0) == 0 or rec.get('rpm_limit', 0) == 0 or rec.get('tpm_limit', 0) == 0:
                    st, reason = 'BLOCKED', 'POLICY'
                elif rec.get('exhausted_today') or (rec.get('rpd_used') is not None and rec['rpd_used'] >= rec['rpd_limit']):
                    st, reason = 'EXHAUSTED', 'LIMIT_REACHED'
                elif active_restr is not None:
                    st, reason = active_restr['state'], active_restr['reason']
                elif rec.get('rpm_used') is not None and rec['rpm_used'] >= rec['rpm_limit']:
                    st, reason = 'BLOCKED', 'COOLDOWN'
                elif rec.get('tpm_used') is not None and rec['tpm_used'] >= rec['tpm_limit']:
                    st, reason = 'BLOCKED', 'COOLDOWN'
                else:
                    st = 'READY' if rec.get('provider_quota_verified') else 'LOCAL_ONLY'
                    reason = 'CHECKED' if rec.get('provider_quota_verified') else 'LOCAL_LEDGER'
                entry = {
                    'domain': dom_id,
                    'service': 'opencode',
                    'executors': ['OPENCODE'],
                    'state': st,
                    'reason': reason,
                    'observed_at': iso_utc(obs_at),
                    'valid_until': iso_utc(float(rec.get('valid_until') or obs_at + 60.0)),
                    'model': rec['model'],
                    'counters': list(rec['counters']),
                }
                if active_restr is not None:
                    entry['recheck_at'] = iso_utc(float(active_restr['until']))
                domains.append(entry)

            # 4. Ornith local domain
            orn = self._state.get('ornith_state')
            if orn is not None:
                dom_id = self._domain_id('ornith:local')
                obs_at = float(orn.get('observed_at') or stamp)
                if not orn.get('online'):
                    st, reason = 'UNKNOWN', 'OFFLINE'
                elif orn.get('slots_free', 0) <= 0:
                    st, reason = 'BUSY', 'CAPACITY'
                elif not orn.get('roles'):
                    st, reason = 'BLOCKED', 'POLICY'
                else:
                    st, reason = 'READY', 'CHECKED'
                domains.append({
                    'domain': dom_id,
                    'service': 'ornith',
                    'executors': ['ORNITH'],
                    'state': st,
                    'reason': reason,
                    'observed_at': iso_utc(obs_at),
                    'valid_until': iso_utc(float(orn.get('valid_until') or obs_at + 60.0)),
                    'slots_free': int(orn.get('slots_free', 0)),
                    'roles': list(orn.get('roles', [])),
                })

            payload = {
                'schema': SCHEMA_VERSION,
                'mode': mode,
                'revision': int(self._state['revision']),
                'as_of': iso_utc(stamp),
                'domains': domains,
            }

            if include_catalog:
                lim = _load_provider_limits(self.limits_path).get('gemini', {}).get('Antigravity')
                if isinstance(lim, dict) and all(_is_int(lim.get(k)) for k in ('rpm', 'tpm', 'rpd')):
                    payload['catalog'] = [{
                        'service': 'opencode',
                        'label': 'Antigravity',
                        'source': 'CONFIG_ONLY',
                        'eligible': False,
                        'reason': 'QUOTA_MAPPING_UNKNOWN',
                        'rpm': int(lim['rpm']),
                        'tpm': int(lim['tpm']),
                        'rpd': int(lim['rpd']),
                    }]

            return validate_executor_resources_v1(payload, allow_synthetic=(mode == 'SYNTHETIC'))

    def format_coordinator_block(self, *, now: float | None = None) -> str:
        """Compact validated LIVE executor_resources_v1 JSON block for Coordinator reports."""
        snap = self.build_snapshot(now=now, mode='LIVE')
        return 'executor_resources_v1:\n' + json.dumps(snap, ensure_ascii=False, separators=(',', ':'))

    def format_ui_view(self, snapshot: dict | None = None, *, now: float | None = None) -> dict:
        """Build operator Resources UI rows directly from the exact same snapshot version."""
        snap = snapshot if snapshot is not None else self.build_snapshot(now=now, mode='LIVE')
        rows = []
        for d in snap['domains']:
            svc = d['service']
            if svc == 'codex':
                shared = len(d['executors']) > 1
                title = ('CODEX_1 + CODEX_2 · Cotă comună' if shared
                         else ('CODEX_1 · Principal' if d['executors'][0] == 'CODEX_1' else 'CODEX_2 · Secundar'))
                if d['state'] == 'UNCONFIGURED':
                    summary = 'Neautentificat'
                else:
                    parts = []
                    for w in d['windows']:
                        lbl = '5 h' if w['duration_min'] == 300 else ('7 zile' if w['duration_min'] == 10080 else f"{w['duration_min']} min")
                        if w['state'] in ('OBSERVED', 'EXHAUSTED') and 'remaining_pct' in w:
                            parts.append(f"{lbl} {w['remaining_pct']}% rămas")
                        else:
                            parts.append(f"{lbl} {w['state']}")
                    summary = ' · '.join(parts) or d['state']
                details = [
                    f"Resetare {w['duration_min']}m: {format_bucharest(w.get('reset_at'))}"
                    for w in d['windows']
                ] + [f"Ultima citire: {format_bucharest(d['observed_at'])}"]
                if shared:
                    details.append('Cotă comună · blocajul se propagă la ambele profiluri')
                rows.append({'domain': d['domain'], 'title': title, 'state': d['state'],
                             'summary': summary, 'details': details, 'shared_quota': shared})
            elif svc == 'agy':
                fam_lbl = 'Gemini' if d['family'] == 'gemini' else '3p'
                parts = []
                for w in d['windows']:
                    lbl = '5 h' if w['duration_min'] == 300 else ('săptămână' if w['duration_min'] == 10080 else f"{w['duration_min']} min")
                    if w['state'] in ('OBSERVED', 'EXHAUSTED') and 'remaining_pct' in w:
                        parts.append(f"{lbl} {w['remaining_pct']}% rămas")
                    else:
                        parts.append(f"{lbl} {w['state']}")
                details = [f"Resetare {w['duration_min']}m: {format_bucharest(w.get('reset_at'))}" for w in d['windows']]
                details.append(f"Ultima citire: {format_bucharest(d['observed_at'])}")
                rows.append({'domain': d['domain'], 'title': f'Antigravity · {fam_lbl}', 'state': d['state'],
                             'summary': ' · '.join(parts) or d['state'], 'details': details})
            elif svc == 'opencode':
                rpd = next((c for c in d['counters'] if c['metric'] == 'RPD'), None)
                if rpd and 'used' in rpd:
                    summary = f"Rezervat local {rpd['used']}/{rpd['limit']} cereri azi"
                elif rpd:
                    summary = f"Plafon configurat {rpd['limit']} cereri/zi"
                else:
                    summary = d['state']
                details = []
                for c in d['counters']:
                    if 'used' in c:
                        src_lbl = 'rezervat local' if c['source'] == 'LOCAL_RESERVED' else ('estimat' if c['source'] == 'LOCAL_ESTIMATE' else 'furnizor')
                        details.append(f"{c['metric']}: {c['used']}/{c['limit']} ({src_lbl})")
                    else:
                        details.append(f"{c['metric']}: plafon {c['limit']} (configurat)")
                    if c.get('reset_at'):
                        details.append(f"Resetare {c['metric']}: {format_bucharest(c['reset_at'])}")
                details.append(f"Ultima citire: {format_bucharest(d['observed_at'])}")
                rows.append({'domain': d['domain'], 'title': f"OpenCode · {d['model']}", 'state': d['state'],
                             'summary': summary, 'details': details})
            elif svc == 'ornith':
                summary = 'Local · liber' if d['state'] == 'READY' else f"Local · {d['state']}"
                details = [
                    f"Roluri calificate: {', '.join(d['roles']) or 'niciunul'}",
                    f"Sloturi libere: {d.get('slots_free', 0)}",
                    f"Ultima citire: {format_bucharest(d['observed_at'])}",
                ]
                rows.append({'domain': d['domain'], 'title': 'Ornith', 'state': d['state'],
                             'summary': summary, 'details': details})

        catalog_rows = []
        for c in snap.get('catalog', []):
            catalog_rows.append({
                'title': 'Antigravity · Google AI Studio',
                'summary': 'Plafon configurat · disponibilitate neverificată',
                'eligible': False,
                'reason': c['reason'],
                'details': [f"Plafon configurat: {c['rpm']} RPM · {c['tpm']} TPM · {c['rpd']} RPD",
                            'Nu reprezintă sold rămas și nu afectează CLI-ul local Antigravity.'],
            })

        return {
            'schema': snap['schema'],
            'revision': snap['revision'],
            'as_of_local': format_bucharest(snap['as_of']),
            'rows': rows,
            'opencode_catalog': catalog_rows,
        }


def load_executor_capabilities(path=None):
    """Read a standalone declaration. No runtime dispatch or implicit defaults."""
    def unique(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError('Duplicate capability key')
        return dict(pairs)

    path = Path(path) if path is not None else Path(__file__).with_name('config') / 'executor_capabilities.json'
    table = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique)
    if type(table) is not dict or set(table) != {'CODEX_1', 'CODEX_2', 'OPENCODE', 'ANTIGRAVITY', 'ORNITH'}:
        raise ValueError('Invalid executor set')
    for row in table.values():
        if type(row) is not dict or set(row) != {'scopes', 'sandbox', 'free_only', 'supports_git', 'max_concurrent'}:
            raise ValueError('Invalid fields')
        scopes = row['scopes']
        if (type(scopes) is not list or not scopes
                or any(s not in ('REVIEW', 'LOCAL', 'LOCAL_AND_GIT') for s in scopes)
                or len(scopes) != len(set(scopes))
                or row['sandbox'] not in ('read-only', 'workspace-write')
                or row['free_only'] is not True or type(row['supports_git']) is not bool
                or ('LOCAL_AND_GIT' in scopes and not row['supports_git'])
                or (row['sandbox'] == 'read-only' and scopes != ['REVIEW'])
                or type(row['max_concurrent']) is not int or row['max_concurrent'] < 1):
            raise ValueError('Invalid capabilities')
    return table
