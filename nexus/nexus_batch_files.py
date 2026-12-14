"""NICE 0.7: small, explicitly approved local text-file batches.

No new model tools, shell, network, rename or arbitrary deletion. Use only a
trusted, quiescent local workspace and journal. Compensation is best effort;
this is not an OS sandbox, cross-process lock or crash-atomic transaction.
"""
from dataclasses import dataclass
import ast
import os
from pathlib import Path
import stat
import tempfile
import time
import uuid

from nexus_controlled_files import (
    ControlledFiles, Proposal, capture_proposal, eligible_for_approval,
    read_snapshot, identity, digest, _record, _sync_dir, _durable_write, _replace,
)
from nexus_protected_workspace import (
    checked_root, checked_target, _check_stat, preview_change, MAX_PREVIEW_BYTES, _TEXT,
)
from nexus_adaptive import strict_json

MAX_FILES = 4
MAX_TOTAL_BYTES = 128 * 1024  # original + proposed combined
MAX_REVIEW_BYTES = 7000  # same cap as existing HIGH review


def _missing(root, relative):
    root = checked_root(root)
    target = checked_target(root, relative, allow_missing=True)
    if target.suffix.lower() not in _TEXT:
        raise ValueError('Tip de fișier text neacceptat.')
    try:
        target.lstat()
    except FileNotFoundError:
        pass
    else:
        raise ValueError('Ținta de creare există deja.')
    # Conservative case-insensitive alias check, even on POSIX.
    if any(p.name.casefold() == target.name.casefold() for p in target.parent.iterdir()):
        raise ValueError('Nume existent sau ambiguu în director.')
    return target, (identity(_check_stat(root)), identity(_check_stat(target.parent)))


@dataclass(frozen=True)
class CreateProposal:
    id: str
    mid: str
    root: str
    relative: str
    original: None
    proposed: bytes
    snapshot: tuple
    diff: str
    created: float

    def display(self):
        return {'id': self.id, 'root': self.root, 'path': self.relative,
                'operation': 'create', 'original_sha256': None,
                'proposed_sha256': digest(self.proposed), 'diff': self.diff,
                'original': '', 'proposed': self.proposed.decode('utf-8')}


def _validate_text(relative, data):
    """Parse supported formats without executing/importing code or resolving dependencies."""
    if not isinstance(data, bytes) or len(data)>MAX_PREVIEW_BYTES or b'\x00' in data:
        raise ValueError('Conținut text invalid sau prea mare.')
    text=data.decode('utf-8',errors='strict')
    suffix=Path(relative).suffix.lower()
    try:
        if suffix=='.py':
            ast.parse(text,filename=relative)
            # Parser alone misses invalid contexts (e.g. top-level return).
            compile(text, relative, 'exec', dont_inherit=True)
        elif suffix=='.json':
            strict_json(text)
    except (SyntaxError,ValueError,RecursionError) as exc:
        raise ValueError(f'Validarea sintactică a eșuat pentru {relative}: {exc}') from exc


def capture_candidate(mid, root, relative, content, preview):
    _validate_text(relative,content.encode('utf-8'))
    if preview.get('operation') != 'create':
        return capture_proposal(mid, root, relative, content, preview)
    if (preview.get('status') != 'PREVIEW_ONLY' or preview.get('applied') is not False
            or preview.get('diff_truncated') is not False or preview_change(root, relative, content) != preview):
        raise ValueError('Previzualizare de creare nevalidă.')
    root = checked_root(root)
    target, snapshot = _missing(root, relative)
    proposed = content.encode('utf-8')
    return CreateProposal(uuid.uuid4().hex, mid, str(root), target.relative_to(root).as_posix(),
                          None, proposed, snapshot, preview['diff'], time.time())


@dataclass(frozen=True)
class BatchProposal:
    id: str
    mid: str
    root: str
    entries: tuple
    created: float

    def display(self):
        files = [dict(p.display(), operation='create' if p.original is None else 'replace') for p in self.entries]
        return {'id': self.id, 'root': self.root, 'files': files, 'path': f'{len(files)} fișiere'}


def reviewed_plan(candidates, result, reasoning, *, cancelled=False):
    """Return an exact staged plan or None; never infer authority from model prose."""
    if (cancelled or result.get('cancelled') or str(reasoning).lower() != 'high'
            or result.get('state') != 'BLOCKED' or result.get('review_status') != 'reviewed'
            or not 1 <= len(candidates) <= MAX_FILES
            or not all(isinstance(p, (Proposal, CreateProposal)) for p in candidates)):
        return None
    first = candidates[0]
    if not all((p.mid, p.root) == (first.mid, first.root) for p in candidates):
        return None
    if len({p.relative.casefold() for p in candidates}) != len(candidates):
        return None
    if sum(len(p.original or b'') + len(p.proposed) for p in candidates) > MAX_TOTAL_BYTES:
        return None
    records = result.get('evidence_records') or []
    if not records or not all(isinstance(r, dict) and r.get('ok') is True for r in records):
        return None
    previews = [r for r in records if r.get('tool') == 'preview_file_change']
    if len(previews) != len(candidates):
        return None
    try:
        if sum(len(r['payload'].encode('utf-8')) for r in previews) > MAX_REVIEW_BYTES:
            return None
        for p, r in zip(candidates, previews):
            payload = r['payload']
            obs = strict_json(payload)
            if not (digest(payload.encode('utf-8')) == r['sha256']
                    and str(obs['path']).replace('\\', '/') == p.relative
                    and obs['status'] == 'PREVIEW_ONLY' and obs['applied'] is False
                    and obs['operation'] == ('create' if p.original is None else 'replace')
                    and obs['diff_truncated'] is False and obs['diff'] == p.diff
                    and obs['original_sha256'] == (None if p.original is None else digest(p.original))
                    and obs['proposed_sha256'] == digest(p.proposed)):
                return None
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
    if len(candidates) == 1 and isinstance(first, Proposal):
        return first if eligible_for_approval(candidates, result, reasoning, cancelled=cancelled) else None
    return BatchProposal(uuid.uuid4().hex, first.mid, first.root, tuple(candidates), min(p.created for p in candidates))


def _preflight(p):
    _validate_text(p.relative,p.proposed)
    if p.original is None:
        if _missing(p.root, p.relative)[1] != p.snapshot:
            raise ValueError('Directorul țintă s-a schimbat.')
    else:
        _, old, snap = read_snapshot(p.root, p.relative)
        if old != p.original or snap != p.snapshot:
            raise ValueError('Fișier schimbat după previzualizare: ' + p.relative)


def _create(p):
    target, snap = _missing(p.root, p.relative)
    if snap != p.snapshot:
        raise ValueError('Directorul țintă s-a schimbat.')
    fd, name = tempfile.mkstemp(prefix='.nice-', suffix='.tmp', dir=target.parent)
    temp = Path(name)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(p.proposed); f.flush(); os.fsync(f.fileno())
        if _missing(p.root, p.relative)[1] != p.snapshot:
            raise ValueError('Directorul țintă s-a schimbat înainte de creare.')
        # Atomic no-overwrite publication on supporting local filesystems.
        # Never fall back to a check-then-overwrite implementation.
        os.link(temp, target)
        temp.unlink()
        _sync_dir(target.parent)
        _, actual, observed = read_snapshot(p.root, p.relative)
        if actual != p.proposed or observed[:2] != p.snapshot:
            raise RuntimeError('Creare neconfirmată.')
        return observed
    finally:
        if temp.exists(): temp.unlink()


def _snapshot(value):
    if (not isinstance(value, (tuple, list)) or len(value) != 5
            or not all(isinstance(x,(list,tuple)) and len(x)==2 and all(type(i) is int for i in x) for x in value[:3])
            or not all(type(x) is int for x in value[3:])):
        raise ValueError('Identitate salvată invalidă.')
    return tuple(tuple(x) if isinstance(x,(tuple,list)) else x for x in value)


def _valid_hash(h):
    return isinstance(h,str) and len(h)==64 and all(c in '0123456789abcdef' for c in h)


def _backup(folder, index, kind, expected):
    path = folder / f'{index:02d}-{kind}.bin'
    st = _check_stat(path)
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size > MAX_PREVIEW_BYTES:
        raise ValueError('Backup invalid.')
    with path.open('rb') as f: data=f.read(MAX_PREVIEW_BYTES+1)
    if len(data)>MAX_PREVIEW_BYTES or digest(data)!=expected:
        raise ValueError('Backup corupt.')
    return data


def _undo(root, item, folder, index):
    # Only undo an exact, confirmed output; never remove a pre-existing file.
    proposed = _backup(folder,index,'proposed',item['after'])
    target, current, observed = read_snapshot(root,item['path'])
    if current != proposed or observed != _snapshot(item['snapshot']):
        raise ValueError('Rezultatul a fost schimbat; restaurare refuzată: ' + item['path'])
    if item['operation']=='replace':
        original = _backup(folder,index,'original',item['before'])
        _replace(root,item['path'],current,original,observed)
    else:
        # Bytes of the newly created file are retained in the journal. Only this
        # exact file can be removed, as part of the approved restore/compensation.
        target, actual, again = read_snapshot(root,item['path'])
        if actual != proposed or again != observed:
            raise ValueError('Fișierul creat s-a schimbat înainte de restaurare.')
        target.unlink()
        _sync_dir(target.parent)
        _missing(root,item['path'])


class BatchControlledFiles(ControlledFiles):
    """Shares approval lock and journal scope with legacy single-file operations."""
    def apply(self, mid, op_id, root, *, confirmed=False):
        if confirmed is not True: raise ValueError('Aprobarea explicită este necesară.')
        with self.lock:
            p = self.pending.get(mid)
            if not isinstance(p,BatchProposal):
                return super().apply(mid,op_id,root,confirmed=confirmed)
            if p.id != op_id: raise ValueError('Propunere absentă sau expirată.')
            self.pending.pop(mid)
            if str(checked_root(root))!=p.root or not 0 <= time.time()-p.created <= 1800:
                raise ValueError('Workspace schimbat sau propunere expirată.')
            # Recheck plan shape at mutation boundary, not just during staging.
            if (not 1<=len(p.entries)<=MAX_FILES or not all(isinstance(e,(Proposal,CreateProposal)) and (e.root,e.mid)==(p.root,p.mid) for e in p.entries)
                    or len({e.relative.casefold() for e in p.entries})!=len(p.entries)
                    or sum(len(e.original or b'')+len(e.proposed) for e in p.entries)>MAX_TOTAL_BYTES):
                raise ValueError('Plan invalid.')
            for e in p.entries: _preflight(e)
            self._journal_scope(root)
            folder=self._folder(op_id); folder.mkdir(mode=0o700); _sync_dir(self.journal)
            items=[]
            for i,e in enumerate(p.entries):
                item={'path':e.relative,'operation':'create' if e.original is None else 'replace',
                      'before':None if e.original is None else digest(e.original),'after':digest(e.proposed),'state':'PREPARED'}
                if e.original is not None:
                    _durable_write(folder/f'{i:02d}-original.bin',e.original)
                    _backup(folder,i,'original',item['before'])
                _durable_write(folder/f'{i:02d}-proposed.bin',e.proposed)
                _backup(folder,i,'proposed',item['after'])
                items.append(item)
            meta={'schema':'nice-batch-1','id':op_id,'mid':mid,'root':p.root,'created':time.time(),'state':'PREPARED','items':items}
            _record(folder,meta)
            # No target writes before *all* original/proposed bytes are durable.
            confirmed_indices=[]
            try:
                for e in p.entries: _preflight(e)
                for i,e in enumerate(p.entries):
                    items[i]['state']='WRITING'; _record(folder,meta)
                    observed = _create(e) if e.original is None else _replace(e.root,e.relative,e.original,e.proposed,e.snapshot)
                    items[i].update(state='APPLIED',snapshot=observed)
                    confirmed_indices.append(i)
                    _record(folder,meta)
                # Final verification across the entire set.
                for i,e in enumerate(p.entries):
                    _, data, snap=read_snapshot(e.root,e.relative)
                    if data!=e.proposed or snap!=items[i]['snapshot']:
                        raise RuntimeError('Verificare finală a setului eșuată.')
                meta['state']='APPLIED'; _record(folder,meta)
            except Exception as exc:
                # No replay of an uncertain WRITING item. Compensate only known
                # changes whose exact identity/bytes still match; retain all backups.
                for i in reversed(confirmed_indices):
                    try:
                        items[i]['state']='RESTORING'; _record(folder,meta)
                        _undo(p.root,items[i],folder,i)
                        items[i]['state']='RESTORED'; _record(folder,meta)
                    except Exception:
                        items[i]['state']='UNCERTAIN'
                meta['state']='NEEDS_REVIEW'
                try: _record(folder,meta)
                except Exception: pass  # previous durable manifest and backups retained
                raise RuntimeError(f'Set neconfirmat: {exc}. Inspectează jurnalul și țintele: {folder}') from exc
            return self._summary(meta,folder)

    def _load_batch(self, folder):
        if not stat.S_ISDIR(_check_stat(folder).st_mode): raise ValueError('Jurnal invalid.')
        mf=folder/'manifest.json'; st=_check_stat(mf)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or st.st_size>16384: raise ValueError('Manifest invalid.')
        meta=strict_json(mf.read_text(encoding='utf-8'))
        if not isinstance(meta,dict) or meta.get('schema')!='nice-batch-1':
            return None
        if (meta.get('id')!=folder.name or not all(isinstance(meta.get(k),str) and meta[k] for k in ('mid','root'))
                or type(meta.get('created')) not in (int,float) or meta.get('state') not in ('PREPARED','APPLIED','RESTORING','RESTORED','NEEDS_REVIEW')
                or not isinstance(meta.get('items'),list) or not 1<=len(meta['items'])<=MAX_FILES):
            raise ValueError('Manifest de set invalid.')
        paths=[]
        for item in meta['items']:
            if (not isinstance(item,dict) or not isinstance(item.get('path'),str) or not item['path']
                    or item.get('operation') not in ('create','replace') or not _valid_hash(item.get('after'))
                    or (item.get('before') is not None if item.get('operation')=='create' else not _valid_hash(item.get('before')))
                    or item.get('state') not in ('PREPARED','WRITING','APPLIED','RESTORING','RESTORED','UNCERTAIN')):
                raise ValueError('Intrare de jurnal invalidă.')
            if meta['state']=='APPLIED':
                if item['state']!='APPLIED': raise ValueError('Set inconsistent.')
                _snapshot(item.get('snapshot'))
            paths.append(item['path'].replace('\\','/').casefold())
        if len(set(paths))!=len(paths): raise ValueError('Ținte duplicate.')
        return meta

    @staticmethod
    def _summary(meta,folder):
        return dict(meta, path=f"Set · {len(meta['items'])} fișiere",
                    before='individual, vezi fișierele', after='individual, vezi fișierele', backup=str(folder))

    def records(self,mid):
        with self.lock:
            result=super().records(mid)
            if not self.journal.exists(): return result
            for folder in self.journal.iterdir():
                try:
                    if self._folder(folder.name)!=folder: continue
                    meta=self._load_batch(folder)
                    if meta and meta['mid']==mid: result.append(self._summary(meta,folder))
                except (ValueError,OSError,TypeError,KeyError): continue
            return sorted(result,key=lambda r:r['created'],reverse=True)

    def restore(self,mid,op_id,root,*,confirmed=False):
        if confirmed is not True: raise ValueError('Confirmarea explicită este necesară.')
        with self.lock:
            self._journal_scope(root); folder=self._folder(op_id)
            meta=self._load_batch(folder)
            if meta is None: return super().restore(mid,op_id,root,confirmed=confirmed)
            if meta['mid']!=mid or meta['root']!=str(checked_root(root)) or meta['state']!='APPLIED':
                raise ValueError('Set neeligibil pentru restaurare.')
            # Validate every backup and target before any restoration.
            for i,item in enumerate(meta['items']):
                new=_backup(folder,i,'proposed',item['after'])
                if item['operation']=='replace': _backup(folder,i,'original',item['before'])
                _,current,snap=read_snapshot(root,item['path'])
                if current!=new or snap!=_snapshot(item['snapshot']):
                    raise ValueError('Țintă schimbată; întregul set rămâne neatins.')
            meta['state']='RESTORING'; _record(folder,meta)
            try:
                for i in reversed(range(len(meta['items']))):
                    item=meta['items'][i]; item['state']='RESTORING'; _record(folder,meta)
                    _undo(root,item,folder,i)
                    item['state']='RESTORED'; _record(folder,meta)
                meta['state']='RESTORED'; _record(folder,meta)
            except Exception as exc:
                meta['state']='NEEDS_REVIEW'
                try: _record(folder,meta)
                except Exception: pass
                raise RuntimeError(f'Restaurare incompletă: {exc}. Jurnal: {folder}') from exc
            return self._summary(meta,folder)
