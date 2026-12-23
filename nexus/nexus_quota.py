"""Read only Codex usage windows over the official stdio protocol (NX-218 extended)."""
from dataclasses import dataclass
import hashlib
import json
import os
import subprocess
import threading
import time


@dataclass(frozen=True)
class CodexWindow:
    duration_min: int
    used_pct: int | None
    remaining_pct: float | None
    reset_at: float | None
    state: str  # OBSERVED | EXHAUSTED | STALE | UNKNOWN


@dataclass(frozen=True)
class CodexQuotaObservation:
    ok: bool
    reason: str  # CHECKED | AUTH_REQUIRED | INCOMPLETE | OFFLINE | EXPIRED
    observed_at: float
    account_id: str  # Opaque SHA-256 prefix or "" if unverified
    identity_verified: bool
    limit_id: str
    windows: tuple[CodexWindow, ...]
    extra_domains: tuple[dict, ...] = ()
    capabilities: tuple[str, ...] = ()


def _opaque_identity(raw_id):
    if not isinstance(raw_id, str) or not raw_id.strip():
        return ''
    return 'acct-' + hashlib.sha256(raw_id.strip().encode('utf-8')).hexdigest()[:16]


def _parse_window_entry(w, now):
    if not isinstance(w, dict):
        return None
    duration = w.get('windowDurationMins')
    used = w.get('usedPercent')
    reset = w.get('resetsAt')
    if type(duration) is not int or duration < 1:
        return None
    if type(used) not in (int, float) or isinstance(used, bool) or not 0 <= used <= 100:
        return None
    if reset is not None and (type(reset) not in (int, float) or isinstance(reset, bool)):
        return None
    remaining = max(0.0, min(100.0, round(100.0 - float(used), 4)))
    if remaining == int(remaining):
        remaining = int(remaining)
    if reset is not None and float(reset) <= now:
        return CodexWindow(duration_min=duration, used_pct=int(used) if used == int(used) else None,
                           remaining_pct=None, reset_at=float(reset), state='STALE')
    state = 'EXHAUSTED' if remaining == 0 else 'OBSERVED'
    return CodexWindow(duration_min=duration, used_pct=int(used) if used == int(used) else None,
                       remaining_pct=remaining, reset_at=float(reset) if reset is not None else None,
                       state=state)


def parse_codex_rate_limits(payload, *, now=None, account_raw=None, capabilities=()):
    """Deterministic parser for official Codex app-server account/rateLimits/read responses."""
    stamp = time.time() if now is None else float(now)
    if not isinstance(payload, dict):
        return CodexQuotaObservation(False, 'INCOMPLETE', stamp, '', False, '', (), (), tuple(capabilities))
    err = payload.get('error')
    if isinstance(err, dict):
        code = str(err.get('code') or '').lower()
        msg = str(err.get('message') or '').lower()
        if any(k in msg or k in code for k in ('auth', 'login', 'unauthenticated', 'unauthorized', '401')):
            return CodexQuotaObservation(False, 'AUTH_REQUIRED', stamp, '', False, '', (), (), tuple(capabilities))
        return CodexQuotaObservation(False, 'INCOMPLETE', stamp, '', False, '', (), (), tuple(capabilities))

    result = payload.get('result') if isinstance(payload.get('result'), dict) else payload
    limits = result.get('rateLimits') if isinstance(result, dict) else None
    if not isinstance(limits, dict):
        return CodexQuotaObservation(False, 'INCOMPLETE', stamp, '', False, '', (), (), tuple(capabilities))

    limit_id = str(limits.get('limitId') or 'codex')
    # Extract opaque account identity only from explicit account metadata, never from raw tokens/emails.
    acct_source = account_raw
    if not acct_source and isinstance(result.get('account'), dict):
        acct_source = result['account'].get('id') or result['account'].get('accountId') or result['account'].get('subject')
    opaque = _opaque_identity(acct_source)
    verified = bool(opaque)

    windows = []
    seen_durations = set()
    for key in ('primary', 'secondary'):
        raw_w = limits.get(key)
        if raw_w is None:
            continue
        parsed = _parse_window_entry(raw_w, stamp)
        if parsed is None:
            return CodexQuotaObservation(False, 'INCOMPLETE', stamp, opaque, verified, limit_id, (), (), tuple(capabilities))
        if parsed.duration_min not in seen_durations:
            seen_durations.add(parsed.duration_min)
            windows.append(parsed)

    # Also support explicit array form if a newer Codex CLI version returns windows[]
    if not windows and isinstance(limits.get('windows'), list):
        for raw_w in limits['windows']:
            parsed = _parse_window_entry(raw_w, stamp)
            if parsed is None:
                return CodexQuotaObservation(False, 'INCOMPLETE', stamp, opaque, verified, limit_id, (), (), tuple(capabilities))
            if parsed.duration_min not in seen_durations:
                seen_durations.add(parsed.duration_min)
                windows.append(parsed)

    # Additional model-specific or feature-specific limit domains if present
    extras = []
    for extra_key in ('additionalRateLimits', 'modelRateLimits'):
        items = result.get(extra_key) if isinstance(result, dict) else None
        if isinstance(items, list):
            for item in items:
                if not isinstance(item, dict):
                    continue
                sub_id = str(item.get('limitId') or item.get('model') or '').strip()
                if not sub_id:
                    continue
                sub_wins = []
                for k in ('primary', 'secondary'):
                    pw = _parse_window_entry(item.get(k), stamp)
                    if pw is not None:
                        sub_wins.append(pw)
                if sub_wins:
                    extras.append({'limit_id': sub_id, 'windows': tuple(sub_wins)})

    if not windows:
        return CodexQuotaObservation(False, 'INCOMPLETE', stamp, opaque, verified, limit_id, (), tuple(extras), tuple(capabilities))

    if all(w.state == 'STALE' for w in windows):
        return CodexQuotaObservation(False, 'EXPIRED', stamp, opaque, verified, limit_id, tuple(windows), tuple(extras), tuple(capabilities))

    return CodexQuotaObservation(True, 'CHECKED', stamp, opaque, verified, limit_id, tuple(windows), tuple(extras), tuple(capabilities))


def _child_env_for_profile(base_env=None, profile_dir=None):
    """Build an isolated child environment without mutating os.environ."""
    env = dict(os.environ if base_env is None else base_env)
    if profile_dir:
        env['CODEX_HOME'] = str(profile_dir)
    return env


def _read_profile_account_id(profile_dir) -> str | None:
    """Read only the non-secret account_id from <profile_dir>/auth.json if present."""
    if not profile_dir:
        return None
    auth_path = os.path.join(str(profile_dir), 'auth.json')
    try:
        with open(auth_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(data, dict):
        return None
    tokens = data.get('tokens')
    acct = (tokens.get('account_id') if isinstance(tokens, dict) else None) or data.get('account_id')
    if isinstance(acct, str) and acct.strip():
        return acct.strip()
    return None


def read_codex_quota(exe, *, env=None, profile_dir=None, timeout=15, now=None):
    """Read structured Codex quota windows over official app-server stdio protocol."""
    stamp = time.time() if now is None else float(now)
    if not exe:
        return CodexQuotaObservation(False, 'OFFLINE', stamp, '', False, '', ())
    child_env = _child_env_for_profile(env, profile_dir)
    try:
        proc = subprocess.Popen(
            [exe, 'app-server'],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=child_env,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
        )
    except OSError:
        return CodexQuotaObservation(False, 'OFFLINE', stamp, '', False, '', ())

    timer = threading.Timer(timeout, proc.kill)
    timer.start()
    caps = ()
    account_raw = _read_profile_account_id(profile_dir)
    try:
        def request(**msg):
            proc.stdin.write(json.dumps(msg).encode('utf-8') + b'\n')
            proc.stdin.flush()

        request(id=1, method='initialize', params={'clientInfo': {'name': 'nexus', 'version': '1'}})
        for raw in proc.stdout:
            try:
                msg = json.loads(raw)
            except ValueError:
                continue
            if msg.get('id') == 1 and 'result' in msg:
                res1 = msg.get('result') or {}
                if isinstance(res1, dict) and isinstance(res1.get('capabilities'), dict):
                    caps = tuple(sorted(str(k) for k in res1['capabilities'].keys()))
                request(method='initialized')
                request(id=2, method='account/rateLimits/read', params={})
            elif msg.get('id') == 2:
                return parse_codex_rate_limits(msg, now=stamp, account_raw=account_raw, capabilities=caps)
        return CodexQuotaObservation(False, 'INCOMPLETE', stamp, '', False, '', (), (), caps)
    except (OSError, ValueError, TypeError, KeyError):
        return CodexQuotaObservation(False, 'OFFLINE', stamp, '', False, '', (), (), caps)
    finally:
        timer.cancel()
        try:
            proc.kill()
        except OSError:
            pass
        try:
            proc.wait(timeout=3)
        except subprocess.SubprocessError:
            pass


def read_limits(exe, *, env=None, profile_dir=None):
    """Backward-compatible wrapper returning {str(duration_min): [remaining_pct, reset_at]}."""
    obs = read_codex_quota(exe, env=env, profile_dir=profile_dir)
    if not obs.ok or obs.limit_id not in ('', 'codex'):
        return {}
    windows = {}
    for w in obs.windows:
        if w.state in ('OBSERVED', 'EXHAUSTED') and w.remaining_pct is not None:
            windows[str(w.duration_min)] = [w.remaining_pct, w.reset_at]
    return windows
