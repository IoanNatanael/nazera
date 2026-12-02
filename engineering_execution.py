"""Engineering adapter orchestration: isolated scratch, compact results, provenance."""
import hashlib
import json
import shutil
import tempfile
import time
from pathlib import Path

import engineering_runtime as runtime
import engineering_specs as specs
import engineering_models as models

MAX_ARTIFACT=8*1024*1024
MAX_PUBLISHED=24*1024*1024
MAX_PUBLISHED_FILES=32

def catalog():
    tools=runtime.catalog()
    detected={x['id']:x['installed'] for x in tools}
    return {'version':specs.VERSION,'tools':tools,'models':[{**m,'available':all(detected.get(t,False) for t in m['tools'])} for m in specs.catalog()]}

def available_models():
    return [m['id'] for m in catalog()['models'] if m['available']]

def validate(action):
    if not isinstance(action,dict) or set(action)!= {'model','parameters'}:
        raise ValueError('simulate cere model și parameters')
    model=action['model']
    return {'model':model,'parameters':specs.normalize(model,action['parameters'])}

def publish(files,scratch,folder):
    staged=[];total=0
    for p in files:
        p=Path(p)
        if not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(scratch.resolve()):
            raise runtime.EngineeringFailure('output')
        relative=p.relative_to(scratch)
        if any((scratch.joinpath(*relative.parts[:i])).is_symlink() for i in range(1,len(relative.parts))):
            raise runtime.EngineeringFailure('output')
        size=p.stat().st_size;total+=size
        if size>MAX_ARTIFACT or total>MAX_PUBLISHED or len(staged)>=MAX_PUBLISHED_FILES:
            raise runtime.EngineeringFailure('resource')
        staged.append((p,relative,size))
    if len({r for _,r,_ in staged})!=len(staged):raise runtime.EngineeringFailure('output')
    manifest=[]
    for src,name,size in staged:
        dest=folder/'artifacts'/name;dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,dest)
        raw=dest.read_bytes()
        if len(raw)!=size:raise runtime.EngineeringFailure('output')
        manifest.append({'path':dest.relative_to(folder).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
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
    (folder/'engineering.json').write_text(json.dumps(record,ensure_ascii=False,allow_nan=False,indent=2),encoding='utf-8')

def run(action,folder,seconds=480):
    """Synchronous action, no model inference, no downloads/installations."""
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
        if seconds<=0:raise runtime.EngineeringFailure('timeout')
        record['executable_identity']={name:executable_identity(path) for name,path in executables.items()}
        with tempfile.TemporaryDirectory(prefix='nazera-engineering-') as td:
            scratch=Path(td).resolve();work=scratch/'case';work.mkdir()
            runner=runtime.Runner(scratch,folder/'logs',started+min(480,seconds))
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
    return {'model':record['model'],'status':record['status'],'metrics':checks,'limitations':record['limitations']}
