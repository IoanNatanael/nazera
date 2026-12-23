"""Bounded snapshots and atomic publication through pinned, non-link directories."""
import hashlib
import os
import stat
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
def capture_result(root,mission,action):
    if _RESULT_WRITES.get() is not None:raise ValueError('Nested result capture')
    capture=ResultCapture(root,mission,action)
    token=_RESULT_WRITES.set(capture)
    try:yield capture
    finally:
        capture.closed=True
        _RESULT_WRITES.reset(token)

def bind_result_execution(mission,execution,action):
    capture=_RESULT_WRITES.get()
    if (capture is None or capture.mission!=mission or capture.action!=action or capture.execution is not None
            or type(execution) is not str or len(execution)!=32 or any(c not in '0123456789abcdef' for c in execution)):
        raise ValueError('Result capture identity denied')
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
