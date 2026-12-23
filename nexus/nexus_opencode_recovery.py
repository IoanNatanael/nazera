"""Read-only recovery of the existing host journal; no readiness or execution."""
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import os
import stat
from types import SimpleNamespace

from nexus_opencode_attempt import Attempt, MAX_BYTES, MAX_EVENTS
from nexus_opencode_project import ID, HEX, Result


def _read(path, limit):
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_mode & 0o077
            or info.st_uid != os.getuid() or info.st_size > limit):
        raise ValueError('unsafe journal file')
    return path.read_bytes()


def recover(job, config_path):
    # Import lazily to reuse the existing contract and formatter, without
    # loading provider readiness, credentials, policy programs, Git or CLI.
    from nexus_opencode_host import _json_file, _request, _summary, mandate, blocked, valid_repo
    evidence = {}
    def unknown(code):
        return blocked(code, effect='UNKNOWN', status='UNCERTAIN', **evidence)
    try:
        if not ID.fullmatch(job['mission_id']) or not ID.fullmatch(job['attempt_id']):
            return unknown('RECOVERY_ID_INVALID')
        _, raw = _json_file(config_path)
        if not valid_repo(raw.get('repo')):
            return unknown('RECOVERY_REPO_MISMATCH')
        root = Path(raw['evidence_root']).resolve(strict=True)
        workroot = Path(raw['workspace_root']).resolve()
        if not root.is_dir() or root.is_relative_to(workroot) or workroot.is_relative_to(root):
            return unknown('RECOVERY_ROOT_INVALID')
        journal = Attempt(root, job['mission_id'], job['attempt_id'])
        work = workroot / journal.key
        evidence.update(attempt_key=journal.key, evidence_path=str(journal.path), workspace_path=str(work))
        if not journal.path.exists():
            return unknown('RECOVERY_ATTEMPT_NOT_FOUND')
        info = journal.path.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            return unknown('RECOVERY_JOURNAL_UNTRUSTED')
        ident_raw = _read(journal.path/'identity.json', 65536)
        identity = json.loads(ident_raw)
        if job.get('mode', 'ENGINEERING') == 'TEXT':
            expected = hashlib.sha256(json.dumps(job, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
            if identity != {'mode':'TEXT','request_sha256':expected}:
                return unknown('RECOVERY_IDENTITY_CONFLICT')
        else:
            spec = mandate(dict(id=job['mission_id'], scope=job['scope'], prompt=job['prompt']))
            pin = identity['source_commit']
            if (not HEX.fullmatch(pin) or spec['source_commit'] not in ('',pin)
                    or identity.get('mission') != job['mission_id'] or identity.get('attempt') != job['attempt_id']
                    or identity.get('source') != spec['source_ref'] or identity.get('branch') != spec['work_branch']
                    or identity.get('delivery') != spec['delivery']):
                return unknown('RECOVERY_IDENTITY_CONFLICT')
            # M149 request hashes already bind the cap; recover even if host
            # settings changed since dispatch, without trusting the new cap.
            if not any(hashlib.sha256(repr(_request(job, SimpleNamespace(max_calls=cap), spec, work, pin)).encode()).hexdigest()
                       == identity.get('request_sha256') for cap in range(1,41)):
                return unknown('RECOVERY_IDENTITY_CONFLICT')
        if not (journal.path/'final.json').exists():
            return unknown('RECOVERY_ATTEMPT_INCOMPLETE')
        final_raw = _read(journal.path/'final.json', MAX_BYTES)
        saved = Result(**json.loads(final_raw))
        if saved.evidence.get('attempt_key') != journal.key or saved.status not in ('SUCCESS','FAILED','BLOCKED','CANCELLED','UNCERTAIN'):
            return unknown('RECOVERY_FINAL_INVALID')
        if job.get('model') not in (None,'','default',saved.model):
            return unknown('RECOVERY_IDENTITY_CONFLICT')
        seal_path = journal.path/'final.seal.json'
        sealed = seal_path.exists() or seal_path.is_symlink()
        if sealed:
            seal = json.loads(_read(seal_path, 4096))
            if seal != {'identity_sha256':hashlib.sha256(ident_raw).hexdigest(),
                        'final_sha256':hashlib.sha256(final_raw).hexdigest()}:
                return unknown('RECOVERY_FINAL_HASH_MISMATCH')
        events = journal.path/'events.jsonl'
        actual = _read(events, MAX_BYTES) if events.exists() or events.is_symlink() else b''
        if identity.get('mode') != 'TEXT':
            ev = saved.evidence
            if (ev.get('events_sha256') != (hashlib.sha256(actual).hexdigest() if actual else '')
                    or ev.get('event_count') != len(actual.splitlines()) or ev.get('evidence_bytes') != len(actual)
                    or len(actual.splitlines()) > MAX_EVENTS):
                return unknown('RECOVERY_EVENT_HASH_MISMATCH')
        elif actual:
            return unknown('RECOVERY_UNEXPECTED_EVENTS')
        result = _summary(None,journal,saved,work)
        if not sealed:
            # Preserve the existence and identity of legacy evidence, but do
            # not elevate unsealed final status or text to verified success.
            return unknown('RECOVERY_LEGACY_UNSEALED')
        return replace(result, fallback_safe=False, evidence=dict(result.evidence,
            recovery='VERIFIED' if result.effect != 'UNKNOWN' else 'PARTIAL', original_reason=result.reason_code,
            workspace_present=work.is_dir() and not work.is_symlink()))
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        return unknown('RECOVERY_EVIDENCE_UNAVAILABLE')
