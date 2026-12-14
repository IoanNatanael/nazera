"""NICE 0.4: human-reviewed single-file replacement, backup and restoration.
Not an OS sandbox. Requires a trusted, quiescent local workspace and journal.
No shell, deletion, directory creation in the workspace, or model-side apply.
"""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile
import threading
import time
import uuid

from nexus_protected_workspace import (checked_root, checked_target, _check_stat,
                                       preview_change, MAX_PREVIEW_BYTES, _TEXT)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def identity(st):
    if not st.st_ino:
        raise ValueError('Identitatea fișierului nu este disponibilă.')
    return (st.st_dev, st.st_ino)


def read_snapshot(root, relative):
    root = checked_root(root)
    target = checked_target(root, relative)
    st = _check_stat(target)
    if (target.suffix.lower() not in _TEXT or not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or
            st.st_mode & (stat.S_ISUID | stat.S_ISGID | stat.S_ISVTX) or
            st.st_size > MAX_PREVIEW_BYTES or not st.st_mode & stat.S_IWUSR or
            getattr(st, 'st_file_attributes', 0) & 7):
        raise ValueError('Fișierul nu este eligibil: tip, dimensiune, hardlink sau atribute protejate.')
    with target.open('rb') as f:
        opened = os.fstat(f.fileno())
        if identity(opened) != identity(st):
            raise ValueError('Identitatea fișierului s-a schimbat.')
        data = f.read(MAX_PREVIEW_BYTES + 1)
        after = os.fstat(f.fileno())
    if (len(data) > MAX_PREVIEW_BYTES or b'\x00' in data or
            (opened.st_size, opened.st_mtime_ns) != (after.st_size, after.st_mtime_ns) or
            (identity(_check_stat(target)), _check_stat(target).st_mtime_ns) != (identity(st), st.st_mtime_ns)):
        raise ValueError('Fișierul s-a schimbat sau nu este text eligibil.')
    data.decode('utf-8', errors='strict')
    return target, data, (identity(_check_stat(root)), identity(_check_stat(target.parent)), identity(st), stat.S_IMODE(st.st_mode), st.st_mtime_ns)


@dataclass(frozen=True)
class Proposal:
    id: str
    mid: str
    root: str
    relative: str
    original: bytes
    proposed: bytes
    snapshot: tuple
    diff: str
    created: float

    def display(self):
        return {'id': self.id, 'root': self.root, 'path': self.relative,
                'original_sha256': digest(self.original), 'proposed_sha256': digest(self.proposed),
                'diff': self.diff, 'original': self.original.decode('utf-8'),
                'proposed': self.proposed.decode('utf-8')}


def capture_proposal(mid, root, relative, content, preview):
    # Model text is never authority; compare it to the actual tool observation.
    if preview.get('operation') != 'replace' or preview.get('diff_truncated') or preview.get('status') != 'PREVIEW_ONLY':
        raise ValueError('Numai înlocuirea unui fișier text existent, cu diff complet, este aplicabilă.')
    actual = preview_change(root, relative, content)
    if actual != preview:
        raise ValueError('Previzualizarea nu mai corespunde fișierului.')
    target, old, snap = read_snapshot(root, relative)
    new = content.encode('utf-8')
    if digest(old) != preview['original_sha256'] or digest(new) != preview['proposed_sha256']:
        raise ValueError('Hashuri diferite de previzualizare.')
    return Proposal(uuid.uuid4().hex, mid, str(checked_root(root)), target.relative_to(checked_root(root)).as_posix(),
                    old, new, snap, preview['diff'], time.time())


def eligible_for_approval(candidates, result, reasoning, *, cancelled=False):
    """Fail closed if the reviewed evidence does not describe the exact staged bytes."""
    if (cancelled or result.get('cancelled') or str(reasoning).lower() != 'high' or
            len(candidates) != 1 or candidates[0] is None or
            result.get('state') != 'BLOCKED' or result.get('review_status') != 'reviewed'):
        return False
    p = candidates[0]
    records = result.get('evidence_records') or []
    if not records or not all(r.get('ok') for r in records): return False
    previews = [r for r in records if r.get('tool') == 'preview_file_change']
    if len(previews) != 1: return False
    try:
        r = previews[0]
        payload = r['payload']
        obs = json.loads(payload)
        return (digest(payload.encode('utf-8')) == r['sha256'] and
                str(obs['path']).replace('\\', '/') == p.relative and
                obs['status'] == 'PREVIEW_ONLY' and obs['applied'] is False and
                obs['operation'] == 'replace' and obs['diff_truncated'] is False and
                obs['original_sha256'] == digest(p.original) and
                obs['proposed_sha256'] == digest(p.proposed) and obs['diff'] == p.diff)
    except (ValueError, KeyError, TypeError, AttributeError):
        return False


def _sync_dir(path):
    if os.name == 'posix':
        fd = os.open(path, os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0))
        try: os.fsync(fd)
        finally: os.close(fd)


def _durable_write(path, data):
    with path.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def _record(folder, meta):
    tmp = folder / ('meta-' + uuid.uuid4().hex + '.tmp')
    try:
        _durable_write(tmp, json.dumps(meta, ensure_ascii=False, indent=2).encode('utf-8'))
        os.replace(tmp, folder / 'manifest.json')
        _sync_dir(folder)
    finally:
        if tmp.exists(): tmp.unlink()


def _replace(root, relative, old, new, expected):
    target, actual, snapshot = read_snapshot(root, relative)
    if actual != old or snapshot != expected:
        raise ValueError('Fișierul sau directorul s-a schimbat; solicită o propunere nouă.')
    fd, temp = tempfile.mkstemp(prefix='.nice-', suffix='.tmp', dir=target.parent)
    temp = Path(temp)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(new)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(temp, expected[3])
        # Repeat checks immediately before atomic replacement. No protection
        # against a concurrent hostile process after this check is claimed.
        _, actual, snapshot = read_snapshot(root, relative)
        if actual != old or snapshot != expected:
            raise ValueError('Ținta s-a schimbat înainte de scriere.')
        os.replace(temp, target)
        _sync_dir(target.parent)
        _, after, observed = read_snapshot(root, relative)
        if after != new or observed[:2] != expected[:2] or observed[3] != expected[3]:
            raise RuntimeError('Verificarea după scriere a eșuat; păstrează backup-ul.')
        return observed
    finally:
        if temp.exists(): temp.unlink()


class ControlledFiles:
    """Desktop-only approval boundary. Pending proposals are one-shot and in RAM."""
    def __init__(self, journal):
        self.journal = Path(journal).absolute()
        self.pending = {}
        self.lock = threading.RLock()

    def clear(self, mid):
        with self.lock: self.pending.pop(mid, None)

    def stage(self, proposal):
        with self.lock: self.pending[proposal.mid] = proposal

    def get(self, mid):
        with self.lock:
            p = self.pending.get(mid)
            return p.display() if p else None

    def _folder(self, op_id):
        if not isinstance(op_id, str) or len(op_id) != 32 or any(c not in '0123456789abcdef' for c in op_id):
            raise ValueError('Identificator invalid.')
        return self.journal / op_id

    def _journal_scope(self, root):
        root = checked_root(root)
        # Never put backups inside the workspace being edited.
        if self.journal == root or root in self.journal.parents or self.journal in root.parents:
            raise ValueError('Workspace-ul trebuie separat de directorul jurnalului NICE.')
        for p in (*reversed(self.journal.parent.parents), self.journal.parent):
            _check_stat(p)
        self.journal.mkdir(mode=0o700, exist_ok=True)
        if not stat.S_ISDIR(_check_stat(self.journal).st_mode):
            raise ValueError('Jurnal invalid.')

    def apply(self, mid, op_id, root, *, confirmed=False):
        if confirmed is not True: raise ValueError('Aprobarea explicită este necesară.')
        with self.lock:
            p = self.pending.get(mid)
            if not p or p.id != op_id: raise ValueError('Propunere absentă sau expirată.')
            self.pending.pop(mid)
            if str(checked_root(root)) != p.root or time.time()-p.created > 1800:
                raise ValueError('Workspace schimbat sau propunere expirată (30 min).')
            target, current, snapshot = read_snapshot(p.root, p.relative)
            if current != p.original or snapshot != p.snapshot:
                raise ValueError('Fișierul s-a schimbat după previzualizare.')
            self._journal_scope(root)
            folder = self._folder(op_id)
            folder.mkdir(mode=0o700)
            _sync_dir(self.journal)
            _durable_write(folder/'original.bin', p.original)
            if (folder/'original.bin').read_bytes() != p.original:
                raise RuntimeError('Backup-ul nu corespunde originalului; scrierea este refuzată.')
            meta = {'id': op_id, 'mid': mid, 'root': p.root, 'path': p.relative,
                    'before': digest(p.original), 'after': digest(p.proposed), 'state': 'PREPARED', 'created': time.time()}
            _record(folder, meta)
            try:
                observed = _replace(p.root, p.relative, p.original, p.proposed, p.snapshot)
                meta.update(state='APPLIED', snapshot=observed)
                _record(folder, meta)
            except Exception as exc:
                # PREPARED is never blindly replayed. Keep backup and state for operator inspection.
                raise RuntimeError(f'Aplicare neconfirmată: {exc}. Backup: {folder}') from exc
            return dict(meta, backup=str(folder/'original.bin'))

    def _load_record(self, folder):
        if not stat.S_ISDIR(_check_stat(folder).st_mode):
            raise ValueError('Director de jurnal invalid.')
        manifest = folder/'manifest.json'
        st = _check_stat(manifest)
        if not stat.S_ISREG(st.st_mode) or st.st_size > 16384:
            raise ValueError('Manifest invalid.')
        meta = json.loads(manifest.read_text(encoding='utf-8'))
        if not isinstance(meta, dict) or meta.get('id') != folder.name:
            raise ValueError('Identitate manifest invalidă.')
        if not all(isinstance(meta.get(k), str) and meta[k] for k in ('mid','root','path','before','after','state')):
            raise ValueError('Manifest incomplet.')
        if not all(len(meta[k]) == 64 and all(c in '0123456789abcdef' for c in meta[k]) for k in ('before','after')):
            raise ValueError('Hashuri manifest invalide.')
        if meta['state'] not in ('PREPARED','APPLIED','RESTORING','RESTORED') or not isinstance(meta.get('created'), (float,int)):
            raise ValueError('Stare manifest invalidă.')
        if meta['state'] == 'APPLIED':
            snap = meta.get('snapshot')
            if not isinstance(snap,list) or len(snap) != 5 or not all(isinstance(x,list) and len(x)==2 and all(type(i) is int for i in x) for x in snap[:3]) or not all(type(x) is int for x in snap[3:]):
                raise ValueError('Identitatea salvată nu este validă.')
        return meta

    def records(self, mid):
        with self.lock:
            if not self.journal.exists(): return []
            for part in (*reversed(self.journal.parents), self.journal):
                _check_stat(part)
            result = []
            for folder in self.journal.iterdir():
                try:
                    if self._folder(folder.name) != folder: continue
                    meta = self._load_record(folder)
                    if meta['mid'] == mid:
                        result.append(dict(meta, backup=str(folder/'original.bin')))
                except (OSError, ValueError, KeyError, TypeError): continue
            return sorted(result, key=lambda x:x['created'], reverse=True)

    def restore(self, mid, op_id, root, *, confirmed=False):
        if confirmed is not True: raise ValueError('Confirmarea explicită este necesară.')
        with self.lock:
            self._journal_scope(root)
            folder = self._folder(op_id)
            meta = self._load_record(folder)
            if meta['id'] != op_id or meta['mid'] != mid or meta['root'] != str(checked_root(root)) or meta['state'] != 'APPLIED':
                raise ValueError('Restaurare neeligibilă pentru această conversație și workspace.')
            backup = folder/'original.bin'
            if not stat.S_ISREG(_check_stat(backup).st_mode) or _check_stat(backup).st_size > MAX_PREVIEW_BYTES: raise ValueError('Backup invalid.')
            old = backup.read_bytes()
            _, current, snapshot = read_snapshot(root, meta['path'])
            saved = tuple(tuple(x) if isinstance(x,list) else x for x in meta['snapshot'])
            if digest(old) != meta['before'] or digest(current) != meta['after'] or snapshot != saved:
                raise ValueError('Backup sau fișier modificat ulterior; restaurarea a fost refuzată.')
            meta['state'] = 'RESTORING'
            _record(folder, meta)
            try:
                _replace(root, meta['path'], current, old, snapshot)
                meta['state'] = 'RESTORED'
                _record(folder, meta)
            except Exception as exc:
                raise RuntimeError(f'Restaurare neconfirmată: {exc}. Backup: {folder}') from exc
            return dict(meta, backup=str(backup))
