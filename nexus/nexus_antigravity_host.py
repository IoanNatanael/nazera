"""M165 native LOCAL composition. Real native authority is not yet qualified."""
from dataclasses import dataclass, replace
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import stat
import time

from nexus_antigravity_native import headless_argv, run_windows
from nexus_antigravity_quota import VERSION, is_supported_version
from nexus_opencode_attempt import Attempt, MAX_BYTES, MAX_EVENTS
from nexus_opencode_project import ID, HEX, Result
from nexus_opencode_workspace import prepare_clone


@dataclass(frozen=True)
class NativeAuthority:
    # Trusted host-only capability; never constructed from a mission or toggle.
    mirror: Path
    workspace_root: Path
    exe: Path
    git_exe: Path
    model: str
    effort: str
    quota_family: str
    env: dict
    git_env: dict
    expires: float
    ready: object
    data_clearance: object
    evidence_allowed: object
    launch_check: object = None
    trust_mode: str = 'SYNTHETIC_OR_LEGACY'


def admission_diagnostics(job=None, spec=None, quota=None):
    from nexus_antigravity_admission import inspect_native
    return inspect_native(spec=spec, deadline=job.get('deadline') if job else None, quota=quota)


def resolve_authority(job, spec, cancel):
    from nexus_antigravity_admission import load_native_binding
    return load_native_binding(job,spec,cancel)


def evidence_root():
    from nexus_antigravity_admission import recovery_root
    return recovery_root()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def job_hash(job):
    return digest(json.dumps(job, sort_keys=True, separators=(',', ':'),
                             ensure_ascii=False, allow_nan=False).encode('utf-8'))


def identity(job):
    return dict(mission_id=job['mission_id'], attempt_id=job['attempt_id'])


def result(job, status, effect, reason, *, fallback=False, model='', **evidence):
    return Result(status, effect, fallback, reason, model=model, cli_version=VERSION,
                  provider='antigravity', evidence=dict(identity(job), **evidence))


def spec_for(job):
    from nexus_opencode_host import mandate
    if (job.get('executor') != 'ANTIGRAVITY' or job.get('mode') != 'ENGINEERING'
            or not ID.fullmatch(job['mission_id']) or not ID.fullmatch(job['attempt_id'])
            or type(job['deadline']) not in (int, float) or not math.isfinite(job['deadline'])):
        raise ValueError('invalid native job')
    return mandate(dict(id=job['mission_id'], scope=job['scope'], prompt=job['prompt']))


def _safe_info(path, directory=False):
    info = path.lstat()
    if (getattr(info, 'st_file_attributes', 0) & 0x400
            or (not stat.S_ISDIR(info.st_mode) if directory else
                (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1))):
        raise ValueError('unsafe native path')
    return info


def _directory(path):
    path = Path(path).absolute()
    for part in (path, *path.parents):
        _safe_info(part, True)
    if path.resolve(strict=True) != path:
        raise ValueError('redirected directory')
    return path


def _read(path, limit):
    info = _safe_info(path)
    if info.st_size > limit:
        raise ValueError('evidence size')
    with path.open('rb') as f:
        data = f.read(limit + 1)
    if len(data) != info.st_size:
        raise ValueError('evidence changed')
    return data


def snapshot(root, cancel):
    """Host file hashes; never execute Git in a model-mutated checkout."""
    root = _directory(root)
    files, meta = {}, {}
    total = count = 0
    def fail(error):
        raise error
    for folder, dirs, names in os.walk(root, followlinks=False, onerror=fail):
        if cancel.is_set():
            raise ValueError('cancelled')
        for name in dirs + names:
            path = Path(folder) / name
            is_dir = name in dirs
            info = _safe_info(path, is_dir)
            count += 1
            if count > 20000:
                raise ValueError('tree size')
            if is_dir:
                continue
            rel = path.relative_to(root).as_posix()
            if rel.startswith('.git/'):
                # LOCAL has no commit/publication; ordinary Git status/add can
                # change the index/objects. Other metadata must remain exact.
                if rel == '.git/index' or rel.startswith(('.git/objects/', '.git/logs/')):
                    continue
                target = meta
            else:
                target = files
            total += info.st_size
            if total > 256_000_000:
                raise ValueError('tree bytes')
            target[rel] = digest(_read(path, info.st_size))
    if '.git/HEAD' not in meta or '.git/config' not in meta:
        raise ValueError('missing Git identity')
    return files, meta


def test_argv(cmd, auth, work):
    name = shutil.which(cmd[0], path=auth.env.get('PATH', ''))
    if not name:
        raise ValueError('test executable unavailable')
    path = Path(name).resolve(strict=True)
    if path.is_relative_to(work) or (os.name == 'nt' and path.suffix.lower() != '.exe'):
        raise ValueError('test executable not trusted')
    return [str(path), *cmd[1:]]


def recover(job, cancel):
    """Read-only exact journal recovery even after expiry; no agent or Git."""
    unknown = lambda code: result(job, 'UNCERTAIN', 'UNKNOWN', code)
    try:
        if cancel.is_set():
            return unknown('STOP_OR_PAUSE')
        spec_for(job)
        journal = Attempt(_directory(evidence_root()), job['mission_id'], job['attempt_id'])
        _directory(journal.path)
        raw_id = _read(journal.path/'identity.json', 65536)
        if json.loads(raw_id) != dict(identity(job), executor='ANTIGRAVITY', job_sha256=job_hash(job)):
            return unknown('AGY_RECOVERY_IDENTITY_CONFLICT')
        raw_final = _read(journal.path/'final.json', MAX_BYTES)
        seal = json.loads(_read(journal.path/'final.seal.json', 4096))
        if seal != dict(identity_sha256=digest(raw_id), final_sha256=digest(raw_final)):
            return unknown('AGY_RECOVERY_HASH_MISMATCH')
        saved = Result(**json.loads(raw_final))
        ev = saved.evidence
        if (saved.provider != 'antigravity' or not is_supported_version(saved.cli_version)
                or saved.fallback_safe or saved.commit or saved.calls != 0
                or not all(ev.get(k) == v for k,v in identity(job).items())
                or ev.get('attempt_key') != journal.key
                or (saved.status, saved.effect) not in (('SUCCESS','CONFIRMED'), ('UNCERTAIN','UNKNOWN'))):
            return unknown('AGY_RECOVERY_INVALID')
        ep = journal.path/'events.jsonl'
        events = _read(ep, MAX_BYTES) if ep.exists() or ep.is_symlink() else b''
        if (ev.get('event_count') != len(events.splitlines()) or len(events.splitlines()) > MAX_EVENTS
                or ev.get('evidence_bytes') != len(events)
                or ev.get('events_sha256') != (digest(events) if events else '')):
            return unknown('AGY_RECOVERY_EVENT_HASH_MISMATCH')
        if saved.status == 'SUCCESS' and (saved.reason_code != 'AGY_LOCAL_EXECUTION_OBSERVED'
                or ev.get('validation') != 'HOST_FILE_HASHES_AND_TESTS'
                or not ev.get('changed_files') or not ev.get('final')
                or any(type(rc) is not int or rc != 0 for rc in ev['final'])):
            return unknown('AGY_RECOVERY_INVALID')
        return replace(saved, evidence=dict(ev, recovery='VERIFIED' if saved.effect == 'CONFIRMED' else 'PARTIAL'))
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return unknown('AGY_RECOVERY_UNAVAILABLE')


def execute(job, cancel):
    from nexus_antigravity_executor import BLOCKER, parse_events
    from nexus_redaction import redact_secrets
    # An existing attempt is historical evidence, even if authority is gone.
    try:
        root = evidence_root()
        if root is not None and (root.exists() or root.is_symlink()):
            journal = Attempt(_directory(root), job['mission_id'], job['attempt_id'])
            if journal.path.exists() or journal.path.is_symlink():
                return recover(job, cancel)
        spec = spec_for(job)
    except (OSError, ValueError, TypeError, KeyError):
        return result(job,'UNCERTAIN','UNKNOWN','AGY_HOST_IDENTITY_UNKNOWN')
    if cancel.is_set():
        return result(job,'CANCELLED','NONE','STOP_OR_PAUSE',launch_started=False)
    auth = resolve_authority(job, spec, cancel)
    if cancel.is_set():
        return result(job,'CANCELLED','NONE','STOP_OR_PAUSE',launch_started=False)
    if auth is None or root is None:
        return result(job,'BLOCKED','NONE',BLOCKER,fallback=True,launch_started=False)
    claimed = started = False
    deadline = None
    ev = {}
    model = ''
    try:
        if (not isinstance(auth, NativeAuthority) or spec['delivery'] != 'LOCAL'
                or auth.quota_family not in ('gemini','3p')
                or spec['refresh_source'] or not HEX.fullmatch(spec['source_commit'])
                or not spec['tests']):
            raise ValueError('native authority/source contract')
        deadline = min(auth.expires, job['deadline'])
        if not math.isfinite(deadline) or deadline <= time.time() or auth.ready() is not True:
            raise ValueError('authority unavailable')
        if job.get('model') not in ('default', '', None, auth.model):
            raise ValueError('explicit model mismatch')
        model = auth.model
        root, workroot, mirror = map(_directory, (root, auth.workspace_root, auth.mirror))
        roots = (root, workroot, mirror)
        if len(set(roots)) != 3 or any(a.is_relative_to(b) for a in roots for b in roots if a != b):
            raise ValueError('overlapping roots')
        for exe in (auth.exe, auth.git_exe):
            if not exe.is_absolute() or any(exe.is_relative_to(r) for r in roots):
                raise ValueError('untrusted executable location')
        class Fence:
            def is_set(self):
                return cancel.is_set() or time.time() >= deadline or auth.ready() is not True
        fence = Fence()
        journal = Attempt(root, job['mission_id'], job['attempt_id'])
        work = workroot / journal.key
        if not journal.claim(dict(identity(job), executor='ANTIGRAVITY', job_sha256=job_hash(job))):
            return recover(job, cancel)
        claimed = True
        if auth.trust_mode=='NATIVE_TRUSTED_USER_V1':
            ev.update(trust_mode=auth.trust_mode,integrity_scope='HOST_OBSERVED_SAME_USER')
        def record(event):
            if not journal.record(event, auth.evidence_allowed):
                raise ValueError('evidence policy')
        receipt = {}
        prepare_clone(mirror, work, spec['work_branch'], spec['source_commit'],
                      deadline=deadline, cancel=fence, data_clearance=auth.data_clearance,
                      source_branch=spec['source_ref'], requested_path=spec['source_path'] or None,
                      expected_blob=spec['source_blob'] or None, receipt=receipt,
                      git_exe=auth.git_exe, git_env=auth.git_env)
        record(dict(kind='source', **receipt))
        before, metadata = snapshot(work, fence)
        commands = [test_argv(cmd, auth, work) for cmd in spec['tests']]
        ev.update(source_commit=spec['source_commit'], work_branch=spec['work_branch'],
                  baseline=[], final=[])
        def tests(phase):
            for argv in commands:
                if fence.is_set():
                    raise ValueError('cancelled')
                obs = run_windows(argv, workspace=work, env=auth.env, deadline=deadline, cancel=fence)
                if (not obs.started or not obs.tree_stopped or
                        obs.reason != 'AGY_NATIVE_EXIT_OBSERVED' or type(obs.exit_code) is not int):
                    raise ValueError('test outcome unknown')
                ev[phase].append(obs.exit_code)
                record(dict(kind='test', phase=phase, exit=obs.exit_code,
                            stdout_sha256=digest(obs.stdout), stderr_bytes=obs.stderr_bytes))
        tests('baseline')
        if snapshot(work, fence) != (before, metadata) or fence.is_set():
            raise ValueError('baseline modified workspace or stopped')
        if auth.launch_check is not None and auth.launch_check() is not True:
            raise ValueError('native admission changed before launch')
        if fence.is_set():
            raise ValueError('cancelled')
        prompt=job['prompt']
        if auth.trust_mode=='NATIVE_TRUSTED_USER_V1':
            prompt += ('\n\nNEXUS standing LOCAL authority: work only on the prepared project. '
                       'Ordinary edits, tests and dependency work are authorized within the project. '
                       'No elevation, external/private data access or export, credentials, paid APIs, '
                       'remote publication, protected refs, or changes to NEXUS controls/evidence. '
                       'Report a denied tool or missing permission as a blocker; do not bypass it.')
        argv = headless_argv(auth.exe, prompt, auth.model, auth.effort,
                            min(3600, int(deadline-time.time())))
        record(dict(kind='launch_intent'))
        started = True
        obs = run_windows(argv, workspace=work, env=auth.env, deadline=deadline, cancel=fence)
        started = obs.started
        stream = parse_events(obs.stdout, exit_code=obs.exit_code, timed_out=obs.reason=='AGY_TIMEOUT')
        ev.update(launch_started=started, native_reason=obs.reason, stream_reason=stream.reason,
                  tree_stopped=obs.tree_stopped)
        if stream.session_id and redact_secrets(stream.session_id) == stream.session_id:
            ev['session_id'] = stream.session_id
        text = redact_secrets(stream.text)
        if text and auth.evidence_allowed(text) is True:
            ev['text'] = text
        record(dict(kind='cli_exit', **{k:v for k,v in ev.items() if k not in ('baseline','final')}))
        if (not started or not obs.tree_stopped or obs.reason != 'AGY_NATIVE_EXIT_OBSERVED'
                or stream.reason != 'AGY_EFFECT_VALIDATION_REQUIRED' or fence.is_set()):
            raise ValueError('native outcome incomplete')
        after, final_meta = snapshot(work, fence)
        if metadata != final_meta:
            raise ValueError('Git metadata changed')
        paths = sorted(p for p in before.keys() | after.keys() if before.get(p) != after.get(p))
        if not paths or (spec['source_path'] and spec['source_path'] not in paths):
            raise ValueError('no verified requested change')
        delta = [[p,before.get(p),after.get(p)] for p in paths]
        if auth.evidence_allowed(json.dumps(delta, ensure_ascii=False)) is not True:
            raise ValueError('delta withheld')
        ev.update(changed_files=len(paths), diff_sha256=digest(json.dumps(delta,ensure_ascii=False).encode()),
                  file_changes=delta)
        record(dict(kind='delta', file_changes=delta, sha256=ev['diff_sha256']))
        tests('final')
        if any(ev['final']) or snapshot(work, fence) != (after, final_meta) or fence.is_set():
            raise ValueError('final validation failed')
        ev['validation'] = 'HOST_FILE_HASHES_AND_TESTS'
        status,effect,reason = 'SUCCESS','CONFIRMED','AGY_LOCAL_EXECUTION_OBSERVED'
    except Exception:
        status,effect = 'UNCERTAIN','UNKNOWN'
        reason = ('STOP_OR_PAUSE' if cancel.is_set() else
                  'AGY_TIMEOUT' if deadline is not None and time.time() >= deadline else
                  ev.get('native_reason', 'AGY_EFFECT_VALIDATION_REQUIRED'))
        if reason == 'AGY_NATIVE_EXIT_OBSERVED':
            reason = ev.get('stream_reason', 'AGY_EFFECT_VALIDATION_REQUIRED')
        ev['launch_started'] = started
    if not claimed:
        return result(job,'UNCERTAIN','UNKNOWN','AGY_HOST_IDENTITY_UNKNOWN',launch_started=started)
    try:
        ev.update(journal.evidence())
        if auth.evidence_allowed(json.dumps(ev,ensure_ascii=False)) is not True:
            ev = dict(journal.evidence(), launch_started=started)
            status,effect,reason = 'UNCERTAIN','UNKNOWN','AGY_EVIDENCE_WITHHELD'
        final = result(job,status,effect,reason,model=model,**ev)
        journal.finish(final)
        return final
    except Exception:
        return result(job,'UNCERTAIN','UNKNOWN','AGY_RESULT_PERSISTENCE_UNKNOWN',launch_started=started)
