"""Dormant, read-only Antigravity 1.5.32 quota preflight; never execution authority."""
from dataclasses import dataclass
from datetime import datetime
import json
import math
import os
from pathlib import Path
import queue
import re
import subprocess
import threading
import time

VERSION = '1.5.32'
SUPPORTED_VERSIONS = frozenset({'1.5.32', '1.6.1'})
STALE_SECONDS = 660  # same freshness convention as existing Codex display


def is_supported_version(version):
    return type(version) is str and version in SUPPORTED_VERSIONS
MAX_BYTES = 256 * 1024
FAMILIES = ('gemini', '3p')
EXPECTED = {frozenset((f+'-weekly', f+'-5h')) for f in FAMILIES}


@dataclass(frozen=True)
class Window:
    id: str
    disabled: bool
    remaining_fraction: float
    reset_at: float | None


@dataclass(frozen=True)
class Observation:
    at: float | None = None
    windows: tuple[Window, ...] = ()
    reason: str = 'UNKNOWN'
    # Quota evidence cannot establish plan, billing policy or execution authority.
    billing: str = 'UNKNOWN'


def number(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def utc_timestamp(value):
    if not isinstance(value, str) or not re.fullmatch(
            r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|\+00:00)', value):
        raise ValueError('UTC timestamp required')
    return datetime.fromisoformat(value.replace('Z', '+00:00')).timestamp()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key')
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError('Nonfinite JSON number')


def parse_usage(raw, *, observed_at):
    """Strictly recognize the four known bucket IDs in their two groups.

    Group labels and other metadata are not evidence of balance or billing.
    No partial positive result survives an invalid or unknown bucket/group.
    """
    if type(raw) is not bytes or len(raw) > MAX_BYTES:
        return Observation(reason='OUTPUT_LIMIT_OR_TYPE')
    if not number(observed_at) or observed_at <= 0:
        return Observation(reason='INVALID_OBSERVATION_TIME')
    try:
        root = json.loads(raw.decode('utf-8'), object_pairs_hook=unique_object,
                          parse_constant=reject_constant)
        if root['status'] != 'SUCCESS' or root['command']['name'] != 'usage':
            raise ValueError('Unexpected command status')
        groups = root['command']['data']['groups']
        if type(groups) is not list or len(groups) != 2:
            raise ValueError('Unexpected groups')
        seen, windows, families = set(), [], set()
        for group in groups:
            buckets = group['buckets']
            if type(buckets) is not list or len(buckets) != 2:
                raise ValueError('Unexpected buckets')
            ids = set()
            for bucket in buckets:
                ident = bucket['id']
                fraction = bucket['remaining_fraction']
                disabled = bucket.get('disabled', False)
                if (type(ident) is not str or ident in seen or type(disabled) is not bool
                        or not number(fraction) or not 0 <= fraction <= 1):
                    raise ValueError('Invalid bucket')
                if 'reset_time' in bucket and bucket['reset_time'] is None:
                    raise ValueError('Null reset_time not permitted')
                reset = bucket.get('reset_time')
                reset_at = utc_timestamp(reset) if reset is not None else None
                if not disabled and (
                    (reset_at is None and float(fraction) != 1.0)
                    or (reset_at is not None and reset_at <= 0)
                ):
                    raise ValueError('Enabled window requires reset')
                seen.add(ident)
                ids.add(ident)
                windows.append(Window(ident, disabled, float(fraction), reset_at))
            family = frozenset(ids)
            if family not in EXPECTED or family in families:
                raise ValueError('Unknown or duplicate group')
            families.add(family)
        if families != EXPECTED:
            raise ValueError('Missing group')
        return Observation(float(observed_at), tuple(sorted(windows, key=lambda w: w.id)), 'OBSERVED')
    except (ValueError, KeyError, TypeError, AttributeError, OverflowError, OSError, RecursionError):
        return Observation(reason='INVALID_USAGE')


def balances(observation, *, now=None):
    """Re-evaluate on every use. Positive balance is NOT permission to run."""
    now = time.time() if now is None else now
    unknown = {f: 'UNKNOWN' for f in FAMILIES}
    if (not isinstance(observation, Observation) or observation.reason != 'OBSERVED'
            or not number(now) or not number(observation.at)
            or not 0 <= now-observation.at <= STALE_SECONDS):
        return unknown
    for family in FAMILIES:
        relevant = [w for w in observation.windows if w.id in (family+'-weekly', family+'-5h')]
        if len(relevant) != 2 or {w.id for w in relevant} != {family+'-weekly', family+'-5h'}:
            continue
        active = [w for w in relevant if not w.disabled]
        # A disabled weekly cap is not proof of available quota.
        if not active or not any(w.id == family+'-weekly' for w in active):
            continue
        if any(w.reset_at is not None and w.reset_at > now and w.remaining_fraction == 0 for w in active):
            unknown[family] = 'EXHAUSTED'
        elif all(
            (w.reset_at is None and w.remaining_fraction == 1.0)
            or (w.reset_at is not None and w.reset_at > now and w.remaining_fraction > 0)
            for w in active
        ):
            unknown[family] = 'POSITIVE_BALANCE'
    return unknown


def read_usage(exe, *, verified_version, timeout=15, env=None, cwd=None):
    """One explicit read, never scheduled here. Caller verifies trusted native CLI/version.

    No shell, prompt, model selection, credentials logging, retry or persistence.
    Limit retained stdout to MAX_BYTES+1; discard stderr. Direct child only.
    """
    if not is_supported_version(verified_version):
        return Observation(reason='UNVERIFIED_VERSION')
    if not number(timeout) or not 0 < timeout <= 15:
        return Observation(reason='INVALID_TIMEOUT')
    try:
        path = Path(exe)
        if not path.is_absolute():
            raise ValueError('Absolute trusted path required')
        path = path.resolve(strict=True)
        if not path.is_file() or path.name.lower() not in ('agy', 'agy.exe') or (os.name == 'nt' and path.suffix.lower() != '.exe'):
            raise ValueError('Native agy required')
    except (TypeError, ValueError, OSError, RuntimeError):
        return Observation(reason='INVALID_EXECUTABLE')
    started = time.monotonic()
    try:
        proc = subprocess.Popen([str(path), 'usage', '--json'], stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0), env=env, cwd=cwd)
    except OSError:
        return Observation(reason='LAUNCH_FAILED')
    output = queue.Queue(maxsize=1)

    def drain():
        try:
            with proc.stdout as pipe:
                data = bytearray()
                while len(data) <= MAX_BYTES:
                    chunk = pipe.read(min(8192, MAX_BYTES+1-len(data)))
                    if not chunk:
                        break
                    data.extend(chunk)
                output.put(bytes(data))
        except (OSError, ValueError):
            output.put(None)

    reader = threading.Thread(target=drain, daemon=True)
    try:
        reader.start()
        raw = output.get(timeout=max(0, timeout-(time.monotonic()-started)))
        if raw is None:
            return Observation(reason='READ_FAILED')
        if len(raw) > MAX_BYTES:
            return Observation(reason='OUTPUT_LIMIT_OR_TYPE')
        if proc.wait(timeout=max(0, timeout-(time.monotonic()-started))) != 0:
            return Observation(reason='NONZERO_EXIT')
        return parse_usage(raw, observed_at=time.time())
    except (queue.Empty, subprocess.TimeoutExpired):
        return Observation(reason='TIMEOUT')
    except (OSError, RuntimeError):
        return Observation(reason='READ_FAILED')
    finally:
        if proc.poll() is None:
            try:
                proc.kill()
            except OSError:
                pass
        try:
            proc.wait(timeout=1)
        except (OSError, subprocess.TimeoutExpired):
            pass
        if reader.ident is None:
            proc.stdout.close()
        else:
            reader.join(timeout=0.1)
