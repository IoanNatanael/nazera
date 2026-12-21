"""Native Antigravity routing and typed host result boundary (M165)."""
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import time

from nexus_antigravity_quota import VERSION, SUPPORTED_VERSIONS, is_supported_version, Observation, balances, read_usage, unique_object, reject_constant

EXECUTOR = 'ANTIGRAVITY'
BLOCKER = 'AGY_FREE_ONLY_AND_NATIVE_AUTHORITY_UNVERIFIED'
MAX_STREAM = 512 * 1024
MAX_TEXT = 8192
SESSION = re.compile(r'[A-Za-z0-9_-]{1,128}\Z')


def enabled(store):
    return store.get_setting('antigravity_experimental', '0') == '1'


def _trusted_cli():
    # Use the same exact native executable identity for telemetry and launch.
    from nexus_antigravity_admission import native_cli, is_windows
    if not is_windows():
        return None
    try:
        return native_cli(os.environ)
    except (OSError,ValueError,TypeError,RuntimeError):
        return None


def limits_due(ap, now=None):
    now = time.monotonic() if now is None else now
    return (enabled(ap.store) and ap.independent_limits
            and now >= getattr(ap, '_next_antigravity_limits', 0))


def refresh_limits(ap):
    """Called only under the existing controller quota guard; no new scheduler."""
    if not limits_due(ap):
        return
    ap._next_antigravity_limits = time.monotonic() + 300
    path=_trusted_cli()
    obs = Observation(reason='AGY_NATIVE_IDENTITY_UNVERIFIED')
    ver_ok = False
    if path is not None:
        try:
            from nexus_antigravity_admission import native_environment, profile_settings
            home=Path.home()
            env=native_environment(os.environ,home)
            profile_settings(home)
            raw_ver=os.environ.get('NEXUS_AGY_QUOTA_VERSION')
            ver_ok = is_supported_version(raw_ver) if raw_ver else True
            ver=raw_ver if is_supported_version(raw_ver) else VERSION
            obs=read_usage(path,verified_version=ver,env=env,cwd=home)
        except Exception:
            obs=Observation(reason='AGY_QUOTA_READ_FAILED')
    ap._antigravity_quota = obs
    reg = getattr(ap, 'resource_registry', None)
    if reg is not None:
        try:
            reg.record_agy_observation(
                obs,
                version_ok=bool(ver_ok),
                hash_ok=(path is not None),
                authority_ok=bool(enabled(ap.store)),
                free_only=True,
                use_g1_credits=False,
                now=time.time(),
            )
        except Exception as exc:
            ap.store.log(None, 'TELEMETRY_SYNC_ERROR', type(exc).__name__)
    if obs.reason == 'OBSERVED':
        now = time.time()
        resets = [w.reset_at for w in obs.windows if not w.disabled and w.reset_at is not None and w.reset_at > now]
        if resets:
            ap._next_antigravity_limits = time.monotonic() + min(300, max(2, min(resets)-now+1))


def summary(ap, now=None):
    obs = getattr(ap, '_antigravity_quota', Observation())
    states = balances(obs, now=now)
    return ('Antigravity: Gemini ' + states['gemini'] + ' | 3p ' + states['3p']
            + ('; native trusted-user, verificare autoritate la execuție.' if enabled(ap.store)
               else '; execuție dezactivată.'))


def preflight(ap, mission, mode, required=False):
    """A reason means positively no launch; None requires standing native admission."""
    if not enabled(ap.store):
        return 'AGY_DISABLED'
    if required or mode != 'ENGINEERING':
        return 'AGY_SCOPE_UNSUPPORTED'
    if re.search(r'(?i)\b(?:no|f[aă]r[aă]|nu\s+realoca\s+(?:spre|la))\s+(?:antigravity|agy|gemini)\b', mission['prompt']):
        return 'AGY_EXCLUDED_BY_MANDATE'
    from nexus_opencode_host import mandate, HostBlocked
    try:
        spec = mandate(mission)
    except HostBlocked:
        return 'AGY_SOURCE_CONTRACT_UNAVAILABLE'
    if spec['delivery'] != 'LOCAL':
        return 'AGY_GIT_PUBLICATION_UNQUALIFIED'
    states = balances(getattr(ap, '_antigravity_quota', Observation()))
    if all(s == 'EXHAUSTED' for s in states.values()):
        return 'AGY_QUOTA_EXHAUSTED'
    if 'POSITIVE_BALANCE' not in states.values():
        return 'AGY_QUOTA_UNKNOWN'
    # The experimental toggle alone cannot admit; resolve standing native
    # authorization separately from the controller's existing quota owner.
    from nexus_antigravity_host import NativeAuthority, resolve_authority, evidence_root
    from threading import Event
    try:
        job = dict(mission_id=mission.get('id',''), scope=mission.get('scope'),
                   prompt=mission['prompt'], model='default', mode=mode,
                   executor=EXECUTOR, deadline=time.time()+3600)
        auth = resolve_authority(job, spec, Event())
        root=evidence_root()
        if not isinstance(auth, NativeAuthority) or root is None or auth.ready() is not True:
            return BLOCKER
        if auth.trust_mode=='NATIVE_TRUSTED_USER_V1' and root.parent!=Path(ap.store.root).resolve(strict=True):
            return BLOCKER
        if auth.expires <= time.time():
            return BLOCKER
        if states.get(auth.quota_family) != 'POSITIVE_BALANCE':
            return 'AGY_QUOTA_EXHAUSTED' if states.get(auth.quota_family) == 'EXHAUSTED' else 'AGY_QUOTA_UNKNOWN'
        if not spec['source_commit'] or not spec['tests'] or spec['refresh_source']:
            return 'AGY_SOURCE_CONTRACT_UNAVAILABLE'
        return None
    except Exception:
        return BLOCKER


def run_host(job, cancel):
    """Invoke native LOCAL host composition, with fail-closed admission."""
    from nexus_opencode_project import Result
    if job.get('executor') == EXECUTOR:
        from nexus_antigravity_host import execute
        return execute(job, cancel)
    stopped = cancel.is_set()
    return Result('CANCELLED' if stopped else 'BLOCKED', 'NONE',
                  not stopped, 'STOP_OR_PAUSE' if stopped else BLOCKER,
                  provider='antigravity', cli_version=VERSION,
                  evidence={'mission_id': job['mission_id'], 'attempt_id': job['attempt_id'],
                            'launch_started': False})


@dataclass(frozen=True)
class StreamEvidence:
    session_id: str = ''
    text: str = ''
    reason: str = 'AGY_STREAM_INCOMPLETE'
    terminal: bool = False


def parse_events(raw, *, exit_code=None, timed_out=False):
    """Offline observation of documented NDJSON. Never certify effects or success."""
    session, text, terminal, finished = '', '', False, False
    if type(raw) is not bytes or len(raw) > MAX_STREAM:
        return StreamEvidence(reason='AGY_STREAM_LIMIT')
    try:
        for line in raw.splitlines():
            event = json.loads(line.decode('utf-8'), object_pairs_hook=unique_object, parse_constant=reject_constant)
            kind = event['event']
            if finished or kind not in ('init', 'step_update', 'result'):
                raise ValueError('event order')
            data = event[kind]
            if type(data) is not dict:
                raise ValueError('event payload')
            sid = event.get('conversation_id', data.get('conversation_id'))
            if (not isinstance(sid, str) or not SESSION.fullmatch(sid)
                    or ('conversation_id' in data and data['conversation_id'] != sid)):
                raise ValueError('session')
            if kind == 'init':
                if session:
                    raise ValueError('duplicate init')
                session = sid
            elif not session or sid != session:
                raise ValueError('session mismatch')
            elif kind == 'step_update':
                if (data.get('state') not in ('ACTIVE', 'DONE') or type(data.get('step_index')) is not int
                        or data['step_index'] < 0 or data.get('step_type') not in ('user_input', 'agent_response', 'tool', 'checkpoint')):
                    raise ValueError('step')
                delta = data.get('text_delta', '')
                if type(delta) is not str:
                    raise ValueError('delta')
                text = (text + delta)[-MAX_TEXT:]
            else:
                if data.get('status') not in ('SUCCESS', 'ERROR') or type(data.get('response')) is not str:
                    raise ValueError('result')
                text = (data['response'] or text)[-MAX_TEXT:]
                terminal = data['status'] == 'SUCCESS'
                finished = True
        reason = ('AGY_TIMEOUT' if timed_out else 'AGY_NONZERO_OR_UNKNOWN_EXIT' if type(exit_code) is not int or exit_code != 0
                  else 'AGY_EFFECT_VALIDATION_REQUIRED' if terminal else 'AGY_STREAM_ERROR' if finished else 'AGY_STREAM_INCOMPLETE')
        return StreamEvidence(session, text, reason, terminal)
    except (ValueError, KeyError, TypeError, RecursionError):
        return StreamEvidence(session, text, 'AGY_STREAM_MALFORMED')


def recover_host(job, cancel):
    from nexus_antigravity_host import recover
    return recover(job, cancel)


def normalize_result(result, job):
    """Only a typed, exact, positively unlaunched block can authorize fallback.

    Verified native journal results can complete LOCAL observation. Terminal
    stream or purported CONFIRMED effects without a sealed receipt cannot.
    """
    from nexus_opencode_project import Result
    from nexus_redaction import redact_secrets
    identity = {'mission_id': job['mission_id'], 'attempt_id': job['attempt_id']}
    evidence = result.evidence if isinstance(result, Result) and type(result.evidence) is dict else {}
    exact = (isinstance(result, Result) and result.provider == 'antigravity'
             and all(evidence.get(k) == v for k, v in identity.items()))
    safe = (exact and result.status == 'BLOCKED' and result.effect == 'NONE' and result.fallback_safe is True
            and evidence.get('launch_started') is False
            and set(evidence) == {'mission_id', 'attempt_id', 'launch_started'}
            and result.reason_code in (BLOCKER,'AGY_FREE_ONLY_AND_CONTAINMENT_UNVERIFIED') and is_supported_version(result.cli_version)
            and type(result.calls) is int and result.calls == 0 and not result.commit)
    if safe:
        return result
    if (exact and result.status == 'CANCELLED' and result.effect == 'NONE'
            and result.fallback_safe is False and result.reason_code == 'STOP_OR_PAUSE'
            and is_supported_version(result.cli_version) and result.calls == 0 and not result.commit
            and set(evidence) == {'mission_id','attempt_id','launch_started'}
            and evidence['launch_started'] is False):
        return result
    if exact and job.get('executor') == EXECUTOR:
        from threading import Event
        try:
            verified = recover_host(job, Event())
            if (verified.evidence.get('recovery') in ('VERIFIED', 'PARTIAL')
                    and verified.status == result.status
                    and verified.effect == result.effect
                    and verified.reason_code == result.reason_code):
                return verified
        except Exception:
            pass
    sid = evidence.get('session_id')
    partial = evidence.get('text')
    if exact:
        if isinstance(sid, str) and SESSION.fullmatch(sid) and redact_secrets(sid) == sid:
            identity['session_id'] = sid
        if isinstance(partial, str):
            identity['text'] = redact_secrets(partial[-MAX_TEXT:])
    reason = 'AGY_EFFECT_VALIDATION_REQUIRED' if exact else 'AGY_RESULT_IDENTITY_UNKNOWN'
    if exact and result.reason_code in ('AGY_TIMEOUT', 'AGY_STREAM_MALFORMED', 'AGY_STREAM_ERROR',
                                        'AGY_STREAM_INCOMPLETE', 'AGY_NONZERO_OR_UNKNOWN_EXIT', 'AGY_STREAM_LIMIT',
                                        'STOP_OR_PAUSE', 'AGY_RESULT_PERSISTENCE_UNKNOWN'):
        reason = result.reason_code
    return Result('UNCERTAIN', 'UNKNOWN', False, reason,
                  provider='antigravity', cli_version=VERSION, evidence=identity)
