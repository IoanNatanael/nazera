"""Bounded snapshots and atomic publication through pinned, non-link directories."""
import hashlib
import os
import stat
import shutil
import uuid
from contextlib import contextmanager, ExitStack
from pathlib import Path
from contextvars import ContextVar

_WRITES=ContextVar('artifact_writes',default=None)
_RESULT_WRITES=ContextVar('autonomous_result_writes',default=None)

class ResultCapture:
    def __init__(self,root,mission,action):
        self.root=Path(root).absolute()
        self.mission=mission;self.action=action;self.execution=None
        self.prefix='steps/'+action;self.entries={};self.closed=False;self.invalid=False
        self.publication_used=False
        if (not all(type(v) is str and len(v)==32 and all(c in '0123456789abcdef' for c in v)
                    for v in (mission,action)) or self.root.name!=mission):
            raise ValueError('Result identity denied')
        # Exclusive action directory. Existing—even empty—means no new attribution.
        with _directory(self.root,('steps',),create=True) as (parent,fd):
            if fd is None:(parent/action).mkdir()
            else:os.mkdir(action,dir_fd=fd)
        self.folder_identity=self._identity()

    def _identity(self):
        return result_folder_identity(self.root,self.prefix)

    def rows(self,role):
        if getattr(self,'_selected_run',None) is not None:
            from project_mission_execution import _capture_check
            _capture_check(self._selected_run)
            if role!=({'dispatched2':'evidence','dispatched3':'report','tool':'evidence'}.get(self._selected_run.phase,'diagnostic')):raise ValueError('Selected role denied')
        if not self.closed or self.invalid or not self.execution or self._identity()!=self.folder_identity:
            raise ValueError('Result capture unconfirmed')
        names=list_files(self.root,self.prefix,maximum=40,strict=True)
        if set(names)!=set(self.entries) or len(names)!=len(self.entries) or not names:
            raise ValueError('Unattributed result file')
        rows=[];total=0
        for path in sorted(names):
            entry=self.entries[path];total+=entry['size']
            if total>40*1024*1024:raise ValueError('Result size limit')
            read_snapshot(self.root,path,16*1024*1024,size=entry['size'],digest=entry['sha256'],
                          identity=(entry['dev'],entry['ino']))
            rows.append({**entry,'path':path,'role':'action' if path==self.prefix+'/action.json' and role!='diagnostic' else role})
        if self._identity()!=self.folder_identity:raise ValueError('Result folder changed')
        if getattr(self,'_selected_run',None) is not None:
            from project_mission_execution import SoftwareRun,ResearchRun,PumpRun
            if type(self._selected_run) is SoftwareRun:
                exact={'action.json','validator.py','test_validator.py','README.md','verification.json','result.txt'}
                if role!='evidence' or len(rows)!=6 or {x['path'].rsplit('/',1)[-1] for x in rows}!=exact or total>65536 or any(x['size']>16384 for x in rows):
                    raise ValueError('Software capture inventory denied')
            if type(self._selected_run) is ResearchRun:
                exact={'action.json','fixture-response.json','sources.json','report.md','verification.json','result.txt'}
                if role!='evidence' or len(rows)!=6 or {x['path'].rsplit('/',1)[-1] for x in rows}!=exact or total!=4372 or any(x['size']>16384 for x in rows):
                    raise ValueError('Research capture inventory denied')
            if type(self._selected_run) is PumpRun:
                exact={'action.json','curve.csv','curve.svg','report.md','verification.json','result.txt'}
                if role!='evidence' or len(rows)!=6 or {x['path'].rsplit('/',1)[-1] for x in rows}!=exact or total>65536 or any(x['size']>16384 for x in rows):
                    raise ValueError('Pump capture inventory denied')
        return rows

class ClassicResultCapture(ResultCapture):
    """Single classic leaf, unique exclusive directory before callback."""
    def __init__(self,root,mission,task,attempt,execution):
        from security_control import classic_prefix
        self.root=Path(root).absolute()
        if self.root.name!=mission or len(mission)!=12 or any(c not in '0123456789abcdef' for c in mission):
            raise ValueError('Classic result identity denied')
        self.mission=mission;self.action=task;self.execution=execution
        self.prefix=classic_prefix(task,attempt,execution)
        self.entries={};self.closed=False;self.invalid=False
        tokens=parts(self.prefix)
        with _directory(self.root,tokens[:-1],create=True) as (parent,fd):
            if fd is None:(parent/tokens[-1]).mkdir()
            else:os.mkdir(tokens[-1],dir_fd=fd)
        self.folder_identity=self._identity()

    def rows(self,role):
        rows=super().rows(role)
        return [{**row,'role':'diagnostic' if role=='diagnostic' else
                 'primary' if row['path']==self.prefix+'/result.md' else 'artifact'} for row in rows]


@contextmanager
def capture_classic_result(root,mission,task,attempt,execution):
    if _RESULT_WRITES.get() is not None:raise ValueError('Nested result capture')
    capture=ClassicResultCapture(root,mission,task,attempt,execution)
    token=_RESULT_WRITES.set(capture)
    try:yield capture
    finally:
        capture.closed=True
        _RESULT_WRITES.reset(token)



def _engineering_noreplace_port():
    """No qualified physical publication primitive is shipped.

    A future reviewed host-owned port must consume a one-shot, scoped
    directory publication under pinned parents, exact source identity, and
    atomic no-replace destination admission. No path rename fallback.
    Cloud tests substitute an explicitly inert synthetic port only.
    """
    return None

def engineering_publication_available():
    return callable(_engineering_noreplace_port())

def _publication_checkpoint(mission):
    # Read the existing mission checkpoint through its trusted storage path;
    # no new ledger, reservation or authority is created.
    import autonomous_engine
    return autonomous_engine.get(mission)

def _publication_authority(capture):
    import execution_authority as authority
    active=authority.recheck()
    if (active.mission_id!=capture.mission or active.execution_id!=capture.execution
            or active.action!='simulate' or active.route!='' or not active.effect_used):
        raise ValueError('Engineering publication lease denied')
    mission=_publication_checkpoint(capture.mission)
    pending=mission.get('inflight') or {}
    if (mission.get('id')!=capture.mission or mission.get('status')!='running'
            or mission.get('pause_requested') or pending.get('phase')!='action'
            or pending.get('id')!=capture.action or pending.get('security_execution')!=capture.execution
            or (pending.get('action') or {}).get('kind')!='simulate'):
        raise ValueError('Engineering publication checkpoint denied')

def _object_identity(info):
    if not stat.S_ISDIR(info.st_mode) or info.st_ino<=0:
        raise ValueError('Engineering directory identity denied')
    return info.st_dev,info.st_ino

def _dir_entry(fd,name):
    return _object_identity(os.stat(name,dir_fd=fd,follow_symlinks=False))

def _missing(fd,name):
    try:os.stat(name,dir_fd=fd,follow_symlinks=False)
    except FileNotFoundError:return
    raise ValueError('Engineering publication target exists')

def _verify_publication_tree(fd,expected):
    """Complete bounded inventory; compare exact file identity and bytes on
    descriptors, including empty/extra directory refusal. No retrospective rows.
    """
    tree={}
    for rel,entry in expected.items():
        tokens=parts(rel);node=tree
        if len(tokens)>5:raise ValueError('Engineering publication depth')
        for component in tokens[:-1]:
            node=node.setdefault(component,{})
            if not isinstance(node,dict):
                raise ValueError('Engineering publication path collision')
        if tokens[-1] in node:raise ValueError('Engineering publication path collision')
        # Tuple distinguishes leaf entries even for a directory named "size".
        node[tokens[-1]]=(entry,)
    def inventory(current,children):
        names=set()
        with os.scandir(current) as listing:
            for item in listing:
                if item.name not in children or item.name in names or len(names)>=len(children):
                    raise ValueError('Engineering publication inventory mismatch')
                names.add(item.name)
        if names!=set(children):raise ValueError('Engineering publication inventory mismatch')
    def verify(current,children):
        inventory(current,children)
        for name,value in children.items():
            info=os.stat(name,dir_fd=current,follow_symlinks=False)
            if isinstance(value,dict):
                identity=_object_identity(info)
                child=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_DIRECTORY,dir_fd=current)
                try:
                    if _object_identity(os.fstat(child))!=identity:raise ValueError('Engineering directory changed')
                    verify(child,value)
                    if _dir_entry(current,name)!=identity or _object_identity(os.fstat(child))!=identity:
                        raise ValueError('Engineering directory changed')
                finally:os.close(child)
            else:
                entry,=value
                if (not stat.S_ISREG(info.st_mode) or info.st_nlink!=1
                        or (info.st_dev,info.st_ino,info.st_size)!=(entry['dev'],entry['ino'],entry['size'])):
                    raise ValueError('Engineering file identity changed before open')
                leaf=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=current)
                try:
                    before=os.fstat(leaf)
                    def signature(st):
                        return (st.st_dev,st.st_ino,st.st_size,st.st_nlink,st.st_mode,st.st_mtime_ns,st.st_ctime_ns)
                    if (not stat.S_ISREG(before.st_mode) or before.st_nlink!=1
                            or (before.st_dev,before.st_ino,before.st_size)!=(entry['dev'],entry['ino'],entry['size'])
                            or signature(info)!=signature(before)):
                        raise ValueError('Engineering file identity changed')
                    with os.fdopen(leaf,'rb',closefd=False) as source:
                        raw=source.read(entry['size']+1)
                    if (len(raw)!=entry['size'] or hashlib.sha256(raw).hexdigest()!=entry['sha256']
                            or signature(os.fstat(leaf))!=signature(before)
                            or signature(os.stat(name,dir_fd=current,follow_symlinks=False))!=signature(before)):
                        raise ValueError('Engineering bytes or identity changed')
                finally:os.close(leaf)
        inventory(current,children)
    verify(fd,tree)


class _EngineeringPublication:
    """One trusted publication in the exact active result capture.
    Only the injected port may move the directory; the live candidate has none.
    """
    def __init__(self,capture,parent_fd,stage_name,stage_fd,primitive):
        self.capture=capture;self.parent_fd=parent_fd;self.stage_name=stage_name
        self.stage_fd=stage_fd;self.primitive=primitive
        self.stage_identity=_object_identity(os.fstat(stage_fd))
        self.stage=capture.root/capture.prefix/stage_name
        self.attempted=False;self.committed=False

    def _check(self,*,final=False):
        cap=self.capture
        if (_RESULT_WRITES.get() is not cap or cap.closed or cap.invalid
                or cap._identity()!=cap.folder_identity
                or _object_identity(os.fstat(self.parent_fd))!=cap.folder_identity):
            raise ValueError('Engineering capture or parent changed')
        _publication_authority(cap)
        selected='artifacts' if final else self.stage_name
        if (_dir_entry(self.parent_fd,selected)!=self.stage_identity
                or _object_identity(os.fstat(self.stage_fd))!=self.stage_identity):
            raise ValueError('Engineering stage identity changed')
        _missing(self.parent_fd,self.stage_name if final else 'artifacts')

    def commit(self,manifest):
        cap=self.capture
        try:
            if self.attempted or self.committed:raise ValueError('Engineering publication replay')
            self._check()
            if type(manifest) is not list or not 1<=len(manifest)<=32:
                raise ValueError('Engineering publication manifest')
            source_prefix=cap.prefix+'/'+self.stage_name+'/'
            final_prefix=cap.prefix+'/artifacts/'
            baseline={k:dict(v) for k,v in cap.entries.items()}
            if any(k.startswith(final_prefix) for k in baseline):
                raise ValueError('Engineering publication already attributed')
            expected={};updates={};total=0
            for row in manifest:
                if type(row) is not dict or set(row)!={'path','bytes','sha256'}:
                    raise ValueError('Engineering publication manifest')
                path=parts(row['path'])
                if len(path)<2 or path[0]!='artifacts':raise ValueError('Engineering publication path')
                rel='/'.join(path[1:]);old=source_prefix+rel;new=final_prefix+rel
                entry=baseline.get(old)
                if (rel in expected or entry is None or len(new)>512 or type(row['bytes']) is not int
                        or not 0<=row['bytes']<=8*1024*1024
                        or entry['size']!=row['bytes'] or entry['sha256']!=row['sha256']
                        or type(entry['dev']) is not int or type(entry['ino']) is not int or entry['ino']<=0):
                    raise ValueError('Engineering publication uncaptured file')
                total+=row['bytes']
                if total>24*1024*1024:raise ValueError('Engineering publication size')
                expected[rel]=entry;updates[new]=entry
            if set(source_prefix+rel for rel in expected)!={k for k in baseline if k.startswith(source_prefix)}:
                raise ValueError('Engineering stage capture inventory mismatch')
            _verify_publication_tree(self.stage_fd,expected)
            self._check()
            if cap.entries!=baseline:raise ValueError('Engineering capture changed')
            # From here effect may have occurred. No cleanup or retry on uncertainty.
            self.attempted=True
            self.primitive(self.parent_fd,self.stage_name,self.stage_fd,self.stage_identity,'artifacts')
            self._check(final=True)
            _verify_publication_tree(self.stage_fd,expected)
            self._check(final=True)
            if cap.entries!=baseline:raise ValueError('Engineering capture changed')
            replacement={k:v for k,v in baseline.items() if not k.startswith(source_prefix)}
            replacement.update(updates)
            cap.entries=replacement
            self.committed=True
        except BaseException:
            cap.invalid=True
            raise


@contextmanager
def engineering_publication(folder):
    cap=_RESULT_WRITES.get()
    if (type(cap) is not ResultCapture or cap.closed or cap.invalid or not cap.execution
            or Path(folder).absolute()!=cap.root/cap.prefix):
        raise ValueError('Engineering result capture required')
    if cap.publication_used:
        cap.invalid=True
        raise ValueError('Engineering publication replay')
    primitive=_engineering_noreplace_port()
    if not callable(primitive):raise ValueError('Engineering publication platform unqualified')
    _publication_authority(cap)
    try:
        with _directory(cap.root,parts(cap.prefix)) as (_,parent_fd):
            if (parent_fd is None or _object_identity(os.fstat(parent_fd))!=cap.folder_identity
                    or cap._identity()!=cap.folder_identity):
                raise ValueError('Engineering publication pinned parent required')
            _missing(parent_fd,'artifacts')
            stage_name='.artifact-stage-'+uuid.uuid4().hex
            cap.publication_used=True
            stage_fd=None;publication=None
            try:
                os.mkdir(stage_name,mode=0o700,dir_fd=parent_fd)
                stage_fd=os.open(stage_name,os.O_RDONLY|os.O_NOFOLLOW|os.O_DIRECTORY,dir_fd=parent_fd)
                publication=_EngineeringPublication(cap,parent_fd,stage_name,stage_fd,primitive)
                publication._check()
                yield publication
                if not publication.committed:
                    # A nonempty publication must always commit explicitly.
                    with os.scandir(stage_fd) as listing:
                        if next(listing,None) is not None:raise ValueError('Engineering publication not committed')
            except BaseException:
                cap.invalid=True
                raise
            finally:
                try:
                    # Prior to possible publication only, dispose of our exact owned
                    # stage. Do not remove a substituted directory or uncertain output.
                    if publication is not None and not publication.attempted:
                        if (_dir_entry(parent_fd,stage_name)==publication.stage_identity
                                and _object_identity(os.fstat(stage_fd))==publication.stage_identity
                                and cap._identity()==cap.folder_identity):
                            shutil.rmtree(stage_name,dir_fd=parent_fd)
                        else:
                            cap.invalid=True
                            raise ValueError('Engineering stage cleanup unconfirmed')
                except BaseException:
                    cap.invalid=True
                    raise
                finally:
                    if stage_fd is not None:os.close(stage_fd)
    except BaseException:
        if cap.publication_used:cap.invalid=True
        raise


def classic_output_folder():
    capture=_RESULT_WRITES.get()
    if not isinstance(capture,ClassicResultCapture) or capture.closed:
        raise ValueError('Classic output capture unavailable')
    return capture.root/capture.prefix


def classic_snapshots(root,receipt):
    from security_control import classic_prefix
    prefix=classic_prefix(receipt['task_id'],receipt['attempt'],receipt['execution_id'])
    identity=(receipt['folder_dev'],receipt['folder_ino'])
    if Path(root).absolute().name!=receipt['mission_id'] or result_folder_identity(root,prefix)!=identity:
        raise ValueError('Classic result folder mismatch')
    entries=receipt['files']
    if set(list_files(root,prefix,maximum=40,strict=True))!={r['path'] for r in entries}:
        raise ValueError('Unattributed classic file')
    snapshots={r['path']:read_snapshot(root,r['path'],16*1024*1024,size=r['size'],digest=r['sha256'],
                                 identity=(r['dev'],r['ino'])) for r in entries}
    if result_folder_identity(root,prefix)!=identity:
        raise ValueError('Classic result folder changed')
    return snapshots


def result_folder_identity(root,prefix):
    with _directory(root,parts(prefix)) as (p,fd):
        st=p.stat() if fd is None else os.fstat(fd)
        if st.st_ino<=0:raise ValueError('Result folder identity unavailable')
        return st.st_dev,st.st_ino

@contextmanager
def capture_result(root,mission,action,*,_run=None):
    if _RESULT_WRITES.get() is not None:raise ValueError('Nested result capture')
    if _run is not None:
        from project_mission_execution import _capture_begin,_capture_ready
        _capture_begin(_run,Path(root).absolute(),mission,action)
    capture=ResultCapture(root,mission,action)
    if _run is not None:
        capture._selected_run=_run
        _capture_ready(_run,capture.root,capture.folder_identity)
    token=_RESULT_WRITES.set(capture)
    try:yield capture
    finally:
        capture.closed=True
        _RESULT_WRITES.reset(token)
        if _run is not None:
            from project_mission_execution import _capture_check
            _capture_check(_run)
            # Actual descriptor durability before seal (POSIX selected fixture).
            with _directory(capture.root,('steps',capture.action)) as (_,fd):
                if fd is None:raise ValueError('Selected directory identity unavailable')
                os.fsync(fd)
            with _directory(capture.root,('steps',)) as (_,fd):
                if fd is None:raise ValueError('Selected directory identity unavailable')
                os.fsync(fd)
            with _directory(capture.root) as (_,fd):
                if fd is None:raise ValueError('Selected directory identity unavailable')
                os.fsync(fd)
            _capture_check(_run)

def bind_result_execution(mission,execution,action):
    capture=_RESULT_WRITES.get()
    if (capture is None or capture.mission!=mission or capture.action!=action or capture.execution is not None
            or type(execution) is not str or len(execution)!=32 or any(c not in '0123456789abcdef' for c in execution)):
        raise ValueError('Result capture identity denied')
    if getattr(capture,'_selected_run',None) is not None:
        from project_mission_execution import _capture_check
        _capture_check(capture._selected_run)
    capture.execution=execution


@contextmanager
def capture_writes(root):
    """Record digests of the exact bytes published by this trusted task."""
    result={}
    token=_WRITES.set((Path(root).absolute(),result))
    try:yield result
    finally:_WRITES.reset(token)

MAX_TEXT=8*1024*1024

def parts(name):
    if (not isinstance(name,str) or not name or '\\' in name or ':' in name
            or any(p in ('','.','..') or p.endswith((' ','.'))
                   or any(ord(c)<32 for c in p) for p in name.split('/'))):
        raise ValueError('Invalid artifact path')
    if os.name=='nt' and any(p.split('.')[0].upper() in
            {'CON','PRN','AUX','NUL',*[f'COM{i}' for i in range(1,10)],*[f'LPT{i}' for i in range(1,10)]}
            for p in name.split('/')):
        raise ValueError('Invalid artifact path')
    return name.split('/')

@contextmanager
def _directory(root,sub=(),create=False):
    """Pin each ancestor, including workspace roots. Never traverse a link.

    POSIX uses relative descriptor operations. Windows denies delete sharing
    on each directory handle and checks reparse attributes before child access.
    Same-user malware/mount manipulation is outside this host-code boundary.
    """
    root=Path(root).absolute()
    if '..' in root.parts or not root.anchor:raise ValueError('Invalid artifact root')
    with ExitStack() as stack:
        path=Path(root.anchor)
        if os.name=='nt':
            import ctypes
            from ctypes import wintypes as wt
            api=ctypes.WinDLL('kernel32',use_last_error=True)
            op=api.CreateFileW
            op.argtypes=(wt.LPCWSTR,wt.DWORD,wt.DWORD,wt.LPVOID,wt.DWORD,wt.DWORD,wt.HANDLE)
            op.restype=wt.HANDLE
            close=api.CloseHandle
            close.argtypes=(wt.HANDLE,);close.restype=wt.BOOL
            attrs=api.GetFileInformationByHandleEx
            attrs.argtypes=(wt.HANDLE,ctypes.c_int,wt.LPVOID,wt.DWORD);attrs.restype=wt.BOOL
            final=api.GetFinalPathNameByHandleW
            final.argtypes=(wt.HANDLE,wt.LPWSTR,wt.DWORD,wt.DWORD);final.restype=wt.DWORD
            long=api.GetLongPathNameW
            long.argtypes=(wt.LPCWSTR,wt.LPWSTR,wt.DWORD);long.restype=wt.DWORD
            for part in (*root.parts[1:],*sub):
                path=path/part
                if create:path.mkdir(exist_ok=True)
                name=str(path)
                prefix='\\\\?\\UNC\\'+name[2:] if name.startswith('\\\\') else '\\\\?\\'+name
                handle=op(prefix,0x80,3,None,3,0x02200000,None)
                if handle==ctypes.c_void_p(-1).value:raise ctypes.WinError(ctypes.get_last_error())
                stack.callback(close,handle)
                info=(wt.DWORD*2)()
                buf=ctypes.create_unicode_buffer(32768)
                normalized=ctypes.create_unicode_buffer(32768)
                if (not attrs(handle,9,ctypes.byref(info),ctypes.sizeof(info))
                        or info[0]&stat.FILE_ATTRIBUTE_REPARSE_POINT or not info[0]&stat.FILE_ATTRIBUTE_DIRECTORY
                        or not 0<final(handle,buf,len(buf),0)<len(buf)
                        or not 0<long(prefix,normalized,len(normalized))<len(normalized)
                        or os.path.normcase(buf.value)!=os.path.normcase(normalized.value)):
                    raise ValueError('Unsafe artifact directory')
            yield path,None
        else:
            flags=os.O_RDONLY|os.O_NOFOLLOW|os.O_DIRECTORY
            fd=os.open(path,flags);stack.callback(os.close,fd)
            for part in (*root.parts[1:],*sub):
                if create:
                    try:os.mkdir(part,dir_fd=fd)
                    except FileExistsError:pass
                fd=os.open(part,flags,dir_fd=fd);stack.callback(os.close,fd)
                path=path/part
            yield path,fd

def ensure_directory(root,name=None):
    try:
        with _directory(root,parts(name) if name is not None else (),create=True) as (p,_):
            return p
    except OSError as exc:raise ValueError('Unsafe artifact directory') from exc

@contextmanager
def open_source(root,name):
    """Hold verified parent directories open while reading the source."""
    tokens=parts(name)
    import engineering_execution as ex
    with _directory(root,tokens[:-1]) as (path,dirfd):
        fd=(ex.open_windows_artifact(path/tokens[-1]) if dirfd is None else
            os.open(tokens[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=dirfd))
        # The outer scope owns the descriptor even if stream construction
        # fails. closefd=False prevents the stream from also closing it.
        try:
            with os.fdopen(fd,'rb',closefd=False) as source:
                yield source
        finally:
            os.close(fd)

def read_snapshot(root,name,limit,*,digest=None,size=None,identity=None):
    if type(limit) is not int or limit<0:raise ValueError('Invalid artifact limit')
    import engineering_execution as ex
    try:
        with open_source(root,name) as source:
            before=os.fstat(source.fileno())
            if (not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size>limit
                    or identity is not None and (before.st_dev,before.st_ino)!=identity):
                raise ValueError('Artifact type or size rejected')
            raw=source.read(limit+1)
            after=os.fstat(source.fileno())
            if (len(raw)>limit or len(raw)!=before.st_size or before.st_size!=after.st_size
                    or before.st_mtime_ns!=after.st_mtime_ns or before.st_ino!=after.st_ino or after.st_nlink!=1
                    or identity is not None and (before.st_dev!=after.st_dev or before.st_ctime_ns!=after.st_ctime_ns)):
                raise ValueError('Artifact changed during read')
        if size is not None and (type(size) is not int or size!=len(raw)):
            raise ValueError('Artifact size mismatch')
        if digest is not None and hashlib.sha256(raw).hexdigest()!=digest:
            raise ValueError('Artifact digest mismatch')
        return raw
    except (OSError,ex.runtime.EngineeringFailure) as exc:
        raise ValueError('Artifact unavailable or unsafe') from exc

def write_snapshot(root,name,raw,*,exclusive=False,limit=MAX_TEXT):
    """Validate bytes before publishing. Replace directory entries, not targets."""
    from export_guard import checked_bytes
    tokens=parts(name)
    if not isinstance(raw,bytes) or len(raw)>limit:raise ValueError('Artifact size or type rejected')
    checked_bytes(raw)
    checked_bytes(name.encode('utf-8'))
    result_capture=_RESULT_WRITES.get()
    capture_path=None
    if result_capture is not None:
        published=Path(root).absolute().joinpath(*tokens)
        selected=getattr(result_capture,'_selected_run',None)
        if selected is not None:
            from project_mission_execution import _capture_write
            try:_capture_write(selected,result_capture.root,published.relative_to(result_capture.root).as_posix(),raw)
            except Exception:
                result_capture.invalid=True;raise
        if published.is_relative_to(result_capture.root/result_capture.prefix):
            capture_path=published.relative_to(result_capture.root).as_posix()
            if capture_path in result_capture.entries or len(result_capture.entries)>=40 or len(raw)>16*1024*1024:
                result_capture.invalid=True
                raise ValueError('Result write replay or limit')
            if isinstance(result_capture,ClassicResultCapture) and sum(x['size'] for x in result_capture.entries.values())+len(raw)>40*1024*1024:
                result_capture.invalid=True
                raise ValueError('Classic result total size limit')
            exclusive=True
        elif isinstance(result_capture,ClassicResultCapture):
            result_capture.invalid=True
            raise ValueError('Write outside classic leaf capture')
    temp='.stage-'+uuid.uuid4().hex
    try:
        with _directory(root,tokens[:-1],create=True) as (path,fd):
            leaf=tokens[-1]
            def stat_leaf():
                return (path/leaf).lstat() if fd is None else os.stat(leaf,dir_fd=fd,follow_symlinks=False)
            try:
                info=stat_leaf()
                if (exclusive or not stat.S_ISREG(info.st_mode) or info.st_nlink!=1
                        or getattr(info,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0)):
                    raise ValueError('Artifact destination rejected')
            except FileNotFoundError:pass
            tmp=path/temp if fd is None else temp
            dest=path/leaf if fd is None else leaf
            opts={} if fd is None else {'dir_fd':fd}
            stage=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,'O_BINARY',0),0o600,**opts)
            try:
                with os.fdopen(stage,'wb') as out:
                    if out.write(raw)!=len(raw):raise OSError('Short write')
                    out.flush();os.fsync(out.fileno())
                    if capture_path is not None:
                        info=os.fstat(out.fileno())
                        if info.st_ino<=0:raise ValueError('Result file identity unavailable')
                        captured_identity=(info.st_dev,info.st_ino)
                if fd is None:
                    if exclusive:os.rename(tmp,dest)
                    else:os.replace(tmp,dest)
                elif exclusive:
                    os.link(tmp,dest,src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
                else:os.replace(tmp,dest,src_dir_fd=fd,dst_dir_fd=fd)
            finally:
                try:os.unlink(tmp,**opts)
                except FileNotFoundError:pass
        digest=hashlib.sha256(raw).hexdigest()
        if result_capture is not None and getattr(result_capture,'_selected_run',None) is not None:
            from project_mission_execution import _capture_check
            _capture_check(result_capture._selected_run)
        if capture_path is not None:
            result_capture.entries[capture_path]={'size':len(raw),'sha256':digest,
                'dev':captured_identity[0],'ino':captured_identity[1]}
        receipt=_WRITES.get()
        if receipt is not None:
            base,entries=receipt
            published=Path(root).absolute().joinpath(*tokens)
            if published.is_relative_to(base):entries[published.relative_to(base).as_posix()]=digest
        return digest
    except BaseException as exc:
        if capture_path is not None:result_capture.invalid=True
        if isinstance(exc,OSError):raise ValueError('Artifact publication failed') from exc
        raise

def write_text(root,name,text,**kw):
    if not isinstance(text,str):raise ValueError('Expected text')
    return write_snapshot(root,name,text.encode('utf-8'),**kw)

def list_files(root,sub='',*,depth=5,maximum=1024,strict=False):
    """Bounded safe enumeration; every consumer still reads a validated snapshot."""
    output=[];visited=0
    def visit(prefix,remaining):
        nonlocal visited
        tokens=parts(prefix) if prefix else ()
        with _directory(root,tokens) as (path,fd):
            names=os.listdir(path if fd is None else fd)
            visited+=len(names)
            if len(names)>maximum or strict and visited>maximum*4:raise ValueError('Too many artifact entries')
            for name in sorted(names):
                try:
                    parts(name)
                    info=(path/name).lstat() if fd is None else os.stat(name,dir_fd=fd,follow_symlinks=False)
                except (ValueError,OSError):
                    if strict:raise ValueError('Unconfirmed result entry')
                    continue
                if getattr(info,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0):
                    if strict:raise ValueError('Unconfirmed result entry')
                    continue
                rel=prefix+'/'+name if prefix else name
                if stat.S_ISREG(info.st_mode) and info.st_nlink==1:
                    output.append(rel)
                    if len(output)>maximum:raise ValueError('Too many artifact files')
                elif stat.S_ISDIR(info.st_mode) and remaining:visit(rel,remaining-1)
                elif strict:raise ValueError('Unconfirmed result entry')
    try:visit(sub,depth)
    except FileNotFoundError:
        if strict:raise ValueError('Result directory missing')
        return []
    except OSError as exc:raise ValueError('Artifact listing unavailable') from exc
    return output
