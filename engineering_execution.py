"""Engineering adapter orchestration: isolated scratch, compact results, provenance."""
import hashlib
import json
import os
import stat
import tempfile
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path

import engineering_runtime as runtime
import engineering_specs as specs
import engineering_models as models
import native_registry

MAX_ARTIFACT=8*1024*1024
MAX_PUBLISHED=24*1024*1024
MAX_PUBLISHED_FILES=32

def catalog():
    tools=runtime.catalog()
    detected={x['id']:Path(x['path']) if x['path'] else None for x in tools}
    return {'version':specs.VERSION,'tools':tools,'models':[{**m,'available':(os.name=='nt' and 'openfoam' not in m['tools'] and all(native_registry.approved(t,detected.get(t),m['id']) for t in m['tools']))} for m in specs.catalog()]}

def available_models():
    return [m['id'] for m in catalog()['models'] if m['available']]

def validate(action):
    if not isinstance(action,dict) or set(action)!= {'model','parameters'}:
        raise ValueError('simulate cere model și parameters')
    model=action['model']
    return {'model':model,'parameters':specs.normalize(model,action['parameters'])}

def open_windows_artifact(path):
    import ctypes
    import msvcrt
    from ctypes import wintypes as wt

    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    create=kernel.CreateFileW
    create.argtypes=(wt.LPCWSTR,wt.DWORD,wt.DWORD,wt.LPVOID,wt.DWORD,wt.DWORD,wt.HANDLE)
    create.restype=wt.HANDLE
    attributes=kernel.GetFileInformationByHandleEx
    attributes.argtypes=(wt.HANDLE,ctypes.c_int,wt.LPVOID,wt.DWORD)
    attributes.restype=wt.BOOL
    final_path=kernel.GetFinalPathNameByHandleW
    final_path.argtypes=(wt.HANDLE,wt.LPWSTR,wt.DWORD,wt.DWORD)
    final_path.restype=wt.DWORD
    long_path=kernel.GetLongPathNameW
    long_path.argtypes=(wt.LPCWSTR,wt.LPWSTR,wt.DWORD)
    long_path.restype=wt.DWORD
    close=kernel.CloseHandle
    close.argtypes=(wt.HANDLE,)
    close.restype=wt.BOOL

    generic_read=0x80000000
    file_share_read=1
    open_existing=3
    open_reparse_point=0x00200000
    file_attribute_tag_info=9
    expected=str(path)
    if not expected.startswith('\\\\?\\'):
        expected='\\\\?\\UNC\\'+expected[2:] if expected.startswith('\\\\') else '\\\\?\\'+expected
    # Normalize DOS short names before comparing with the handle's normalized path.
    name=ctypes.create_unicode_buffer(32768)
    if not 0<long_path(expected,name,len(name))<len(name):
        raise runtime.EngineeringFailure('output')
    expected=name.value
    handle=create(expected,generic_read,file_share_read,None,open_existing,open_reparse_point,None)
    if handle==ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        # FILE_ATTRIBUTE_TAG_INFO contains two DWORDs: attributes and reparse tag.
        info=(wt.DWORD*2)()
        if not attributes(handle,file_attribute_tag_info,info,ctypes.sizeof(info)):
            raise ctypes.WinError(ctypes.get_last_error())
        length=final_path(handle,name,len(name),0)
        if (info[0]&stat.FILE_ATTRIBUTE_REPARSE_POINT or not 0<length<len(name)
                or os.path.normcase(name.value)!=os.path.normcase(expected)):
            raise runtime.EngineeringFailure('output')
        # The descriptor owns the same validated handle; no second path lookup.
        fd=msvcrt.open_osfhandle(handle,os.O_RDONLY|os.O_BINARY)
    except BaseException:
        close(handle)
        raise
    return fd

@contextmanager
def open_artifact(scratch,relative):
    with ExitStack() as stack:
        if os.name=='nt':
            path=scratch
            for part in ('',*relative.parts):
                path=path/part
                if path.lstat().st_file_attributes&stat.FILE_ATTRIBUTE_REPARSE_POINT:
                    raise runtime.EngineeringFailure('output')
            fd=open_windows_artifact(path)
        else:
            flags=os.O_RDONLY|os.O_NOFOLLOW
            directory=os.open(scratch,flags|os.O_DIRECTORY)
            stack.callback(os.close,directory)
            for part in relative.parts[:-1]:
                directory=os.open(part,flags|os.O_DIRECTORY,dir_fd=directory)
                stack.callback(os.close,directory)
            fd=os.open(relative.name,flags|os.O_NONBLOCK,dir_fd=directory)
        with os.fdopen(fd,'rb') as source:
            yield source

def publish(files,scratch,folder):
    published=folder/'artifacts'
    manifest=[];seen=set();total=0
    from safe_artifacts import ensure_directory,write_snapshot
    try:
        ensure_directory(folder)
        with tempfile.TemporaryDirectory(prefix='.artifact-stage-',dir=folder) as temp:
            stage=Path(temp)/'artifacts'
            for path in files:
                relative=Path(path).relative_to(scratch)
                if (not relative.parts or relative in seen
                        or any(part=='..' or ':' in part or '\\' in part for part in relative.parts)):
                    raise runtime.EngineeringFailure('output')
                if len(manifest)>=MAX_PUBLISHED_FILES:
                    raise runtime.EngineeringFailure('resource')
                seen.add(relative)
                limit=min(MAX_ARTIFACT,MAX_PUBLISHED-total)
                with open_artifact(scratch,relative) as source:
                    before=os.fstat(source.fileno())
                    if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1:
                        raise runtime.EngineeringFailure('output')
                    if before.st_size>limit:raise runtime.EngineeringFailure('resource')
                    raw=source.read(limit+1)
                    after=os.fstat(source.fileno())
                if len(raw)>limit:raise runtime.EngineeringFailure('resource')
                if (len(raw),after.st_size,after.st_mtime_ns,after.st_nlink)!=(
                        before.st_size,before.st_size,before.st_mtime_ns,before.st_nlink):
                    raise runtime.EngineeringFailure('output')
                write_snapshot(stage,relative.as_posix(),raw,exclusive=True,limit=limit)
                manifest.append({'path':(published/relative).relative_to(folder).as_posix(),
                                 'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
                total+=len(raw)
            if manifest:stage.rename(published)
    except (OSError,ValueError) as exc:
        raise runtime.EngineeringFailure('output') from exc
    return manifest

def executable_identity(path):
    stat=path.stat();digest=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):digest.update(chunk)
    after=path.stat()
    if (stat.st_size,stat.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):
        raise runtime.EngineeringFailure('unavailable')
    return {'sha256':digest.hexdigest(),'bytes':stat.st_size,'mtime_ns':stat.st_mtime_ns}

def write_record(folder,record):
    from safe_artifacts import write_text
    write_text(folder,'engineering.json',json.dumps(record,ensure_ascii=False,allow_nan=False,indent=2),exclusive=True)

def run(action,folder,seconds=480):
    """Authorized application-owned template, never candidate executable code."""
    import restricted_policy
    if restricted_policy.native_simulation_denied():
        import execution_authority as authority
        raise authority.SecurityDenied('restricted_native_simulation')
    import execution_authority as authority
    normalized=validate(action)
    active=authority.tool_sink('simulate','',normalized)
    expected=active.arguments.get('args',active.arguments)
    if validate(expected)!=normalized:raise authority.SecurityDenied('simulation_arguments_changed')
    return _run_impl(normalized,folder,min(seconds,active.seconds),checked=True)

def _run_impl(action,folder,seconds=480,checked=False):
    import restricted_policy
    if restricted_policy.native_simulation_denied():
        import execution_authority as authority
        raise authority.SecurityDenied('restricted_native_simulation')
    a=validate(action);model=a['model'];params=a['parameters'];folder=Path(folder)
    if not folder.is_dir() or folder.is_symlink() or (folder/'engineering.json').exists() or (folder/'artifacts').exists() or (folder/'logs').exists():
        raise ValueError('Director de simulare invalid sau reutilizat')
    if not runtime.RUN_LOCK.acquire(blocking=False):raise runtime.EngineeringFailure('busy')
    started=time.monotonic()
    record={'version':specs.VERSION,'model':model,'parameters':params,'tools':specs.MODELS[model]['tools'],
            'status':'running','metrics':[],'artifacts':[],'commands':[],'limitations':'Verificare analitică a unui șablon, nu validare inginerească generală.'}
    runner=None
    try:
        executables={t:runtime.discover(t) for t in record['tools']}
        record['executables']={t:str(p) if p else None for t,p in executables.items()}
        if not all(executables.values()):raise runtime.EngineeringFailure('unavailable')
        if checked and not all(native_registry.approved(t,p,model) for t,p in executables.items()):raise runtime.EngineeringFailure('unavailable')
        if seconds<=0:raise runtime.EngineeringFailure('timeout')
        record['executable_identity']={name:executable_identity(path) for name,path in executables.items()}
        with tempfile.TemporaryDirectory(prefix='nazera-engineering-') as td:
            scratch=Path(td).resolve();work=scratch/'case';work.mkdir()
            runner=runtime.Runner(scratch,folder/'logs',started+min(480,seconds),approved={p:t for t,p in executables.items()} if checked else None,template=model)
            data=models.run(model,params,runner,executables,work)
            record.update(metrics=data['metrics'],limitations=data['limitations'])
            record['artifacts']=publish(data['files'],scratch,folder)
            if not record['metrics'] or not all(x['passed'] is True for x in record['metrics']):
                raise runtime.EngineeringFailure('reference')
        record['status']='verified_template'
        return record
    except runtime.EngineeringFailure as exc:
        record.update(status='failed',error=exc.code)
        if exc.detail is not None:record['diagnostic']=exc.detail
        raise
    except (ValueError,KeyError,IndexError,OSError,UnicodeError,OverflowError,TypeError,AttributeError) as exc:
        record.update(status='failed',error='output')
        raise runtime.EngineeringFailure('output') from exc
    except Exception as exc:
        record.update(status='failed',error='internal')
        raise runtime.EngineeringFailure('internal') from exc
    finally:
        if runner is not None:record['commands']=runner.commands
        record['seconds']=round(time.monotonic()-started,3)
        try:write_record(folder,record)
        finally:runtime.RUN_LOCK.release()

def summary(record):
    checks=[{'name':x['name'],'value':x['value'],'reference':x['reference'],'unit':x['unit'],'passed':x['passed']} for x in record['metrics']]
    executables={name:identity['sha256'] for name,identity in record.get('executable_identity',{}).items()}
    return {'model':record['model'],'status':record['status'],'metrics':checks,'limitations':record['limitations'],
            'template_version':record.get('version'),'executable_digests':executables}
