"""Run generated programs only inside a dedicated, network-disabled Docker container."""
import base64, json, os, re, shutil, subprocess, tempfile, threading, uuid
from pathlib import Path
from identity import LAB_IMAGE as IMAGE, PROJECT_SLUG
MAX_FILE=2*1024*1024;MAX_TOTAL=6*1024*1024;MAX_INPUT=8*1024*1024
EXT={'.csv','.json','.txt','.md','.png','.pdf','.xlsx','.npz','.parquet','.nc'}
INPUT_EXT=EXT|{'.py'}
NAME=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,100}')
IMAGE_ID=re.compile(r'sha256:[a-f0-9]{64}')
LOCAL_DOCKER_HOSTS=('unix:///var/run/docker.sock','npipe:////./pipe/docker_engine','npipe:////./pipe/dockerDesktopLinuxEngine')
RUN_LOCK=threading.BoundedSemaphore(1)

def lab_image(exe):
    """Resolve the approved reference once and bind the run to its local daemon."""
    approved=os.environ.get('NAZERA_LAB_IMAGE_ID')
    if not isinstance(approved,str) or not IMAGE_ID.fullmatch(approved):
        raise RuntimeError('NAZERA_LAB_IMAGE_ID trebuie să fie un ID complet sha256')
    try:
        context=subprocess.run([exe,'context','inspect','--format','{{.Endpoints.docker.Host}}'],
                               capture_output=True,text=True,timeout=8)
        host=context.stdout.strip()
        if context.returncode or host not in LOCAL_DOCKER_HOSTS:
            raise RuntimeError('Laboratorul necesită un context Docker local')
        docker=[exe,'--host',host]
        inspected=subprocess.run([*docker,'image','inspect','--format','{{.Id}} {{.Os}}',approved],
                                 capture_output=True,text=True,timeout=8)
    except (OSError,subprocess.TimeoutExpired) as exc:
        raise RuntimeError('Docker indisponibil') from exc
    fields=inspected.stdout.split()
    if (inspected.returncode or len(fields)!=2 or not IMAGE_ID.fullmatch(fields[0])
            or fields[1]!='linux' or fields[0]!=approved):
        raise RuntimeError('Imaginea locală Linux pentru laborator este indisponibilă sau diferită de ID-ul aprobat')
    return docker,fields[0]

def status():
    exe=shutil.which('docker')
    if not exe:return {'ready':False,'reason':'Docker Desktop lipsește'}
    try:
        _,image_id=lab_image(exe)
        return {'ready':True,'reason':'Imagine științifică locală','image_id':image_id}
    except RuntimeError as exc:
        return {'ready':False,'reason':str(exc)}

def spec(obj):
    if not isinstance(obj,dict):raise ValueError('Laboratorul cere obiect JSON')
    for k in ('code','tests'):
        v=obj.get(k)
        if not isinstance(v,str) or not v.strip() or len(v)>60000:raise ValueError('Cod sau teste lipsă/prea mari: '+k)
        compile(v,k+'.py','exec') # syntax only, never executes on host
    return {k:obj[k] for k in ('code','tests')}

def command(docker,name,input_container,image_id):
    return [
        *docker,'run','--name',name,'--pull','never','--network','none','--read-only',
        '--cap-drop','ALL','--security-opt','no-new-privileges','--user','65534:65534',
        '--memory','1g','--memory-swap','1g','--cpus','1','--pids-limit','64',
        '--ipc','none','--log-driver','none',
        '--tmpfs','/tmp:rw,noexec,nosuid,nodev,size=64m,mode=1777',
        '--tmpfs','/work:rw,noexec,nosuid,nodev,size=64m,mode=1777',
        '--volumes-from',f'{input_container}:ro',image_id,
    ]

def stage_inputs(docker,input_container,stage,image_id,checked=False):
    # Copy via the Docker API so Desktop never shares an ephemeral Windows path.
    create=[
        *docker,'create','--name',input_container,'--pull','never','--network','none',
        '--read-only','--cap-drop','ALL','--user','65534:65534',
        '--mount','type=volume,target=/input,volume-nocopy',image_id,
    ]
    copy=[*docker,'cp',os.path.join(stage,'.'),f'{input_container}:/input']
    for args in (create,copy):
        try:
            if checked:
                import execution_authority as authority
                authority.recheck()
            result=subprocess.run(args,capture_output=True,timeout=30)
        except subprocess.TimeoutExpired:
            raise RuntimeError('Timeout la transferul intrărilor către Docker') from None
        if result.returncode:
            detail=result.stderr[-1200:].decode('utf-8','replace').strip()
            raise RuntimeError(f'Transfer intrări Docker ({args[len(docker)]}): {detail}')

def remove_container(docker,name,*options,verify=False):
    try:
        subprocess.run([*docker,'rm','-f',*options,name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=15)
        if verify:
            result=subprocess.run([*docker,'container','ls','-a','--filter','name=^/'+name+'(args,docker,name,checked=False):
    # Read pipe incrementally; cap output even if untrusted code floods it.
    token=None
    if checked:
        import execution_authority as authority
        def launch():return subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        def cancel(p):
            if p.poll() is None:p.kill()
            remove_container(docker,name,verify=True)
        p,token=authority.tracked_launch(launch,cancel)
    else:p=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    chunks=[];size=0;overflow=False
    def reader():
        nonlocal size,overflow
        while True:
            b=p.stdout.read(65536)
            if not b:break
            size+=len(b)
            if size>10*1024*1024:overflow=True;p.kill();break
            chunks.append(b)
    th=threading.Thread(target=reader,daemon=True);th.start()
    try:
        if checked:
            import time
            deadline=time.monotonic()+min(115,authority.current().seconds)
            while p.poll() is None:
                authority.recheck()
                if time.monotonic()>=deadline:raise subprocess.TimeoutExpired(args,115)
                time.sleep(.05)
        else:p.wait(timeout=115)
        th.join(timeout=5)
        if th.is_alive():raise RuntimeError('Ieșirea containerului nu s-a închis')
        if overflow:raise RuntimeError('Ieșire laborator prea mare')
        raw=b''.join(chunks)
        if p.returncode:raise RuntimeError('Docker exit '+str(p.returncode)+': '+raw[-1200:].decode('utf-8','replace'))
        return json.loads(raw)
    except subprocess.TimeoutExpired:raise RuntimeError('Timeout laborator (115 secunde)') from None
    finally:
        if p.poll() is None:p.kill();p.wait()
        try:remove_container(docker,name,verify=checked)
        finally:
            if token is not None:authority.untrack(token)
            th.join(timeout=2)
            if p.stdout:p.stdout.close()

def decode_result(obj,out):
    if not isinstance(obj,dict) or obj.get('error'):raise RuntimeError('Runner: '+str(obj.get('error') if isinstance(obj,dict) else 'răspuns invalid')[:1000])
    stages=obj.get('stages');files=obj.get('files')
    if not isinstance(stages,list) or not isinstance(files,dict) or len(files)>24:raise ValueError('Rezultat laborator invalid')
    decoded={};total=0
    for n,b in files.items():
        if not NAME.fullmatch(n) or Path(n).suffix.lower() not in EXT or not isinstance(b,str) or len(b)>MAX_FILE*2:raise ValueError('Artefact invalid')
        raw=base64.b64decode(b,validate=True);total+=len(raw)
        if len(raw)>MAX_FILE or total>MAX_TOTAL:raise ValueError('Artefact prea mare')
        decoded[n]=raw
    clean=[]
    for s in stages:
        if not isinstance(s,dict) or s.get('stage') not in ('main','tests') or type(s.get('exit_code')) is not int or not isinstance(s.get('log'),str):raise ValueError('Stadiu invalid')
        clean.append({'stage':s['stage'],'exit_code':s['exit_code'],'log':s['log'][:16000]})
    ok=[(s['stage'],s['exit_code']) for s in clean]==[('main',0),('tests',0)] and bool(decoded)
    out.mkdir(parents=True,exist_ok=True)
    for n,raw in decoded.items(): (out/n).write_bytes(raw)
    summary={'success':ok,'stages':clean,'files':list(decoded),'warnings':str(obj.get('warnings',[]))[:2000]}
    return summary

def run(program,inputs,attempt):
    import execution_authority as authority
    normalized=spec(program)
    active=authority.tool_sink('lab','',{'program':normalized})
    expected=active.arguments.get('args',active.arguments)
    if spec(expected.get('program',expected))!=normalized:
        raise authority.SecurityDenied('lab_arguments_changed')
    return _run_impl(normalized,inputs,attempt,checked=True)

def _run_impl(program,inputs,attempt,checked=False):
    program=spec(program);attempt.mkdir(parents=True,exist_ok=False)
    for k,n in [('code','main.py'),('tests','tests.py')]: (attempt/n).write_text(program[k],encoding='utf-8')
    exe=shutil.which('docker')
    if not exe:raise RuntimeError('Docker indisponibil; nu se execută pe gazdă')
    with RUN_LOCK,tempfile.TemporaryDirectory(prefix=f'{PROJECT_SLUG}-lab-') as td:
        docker,image_id=lab_image(exe)
        stage=Path(td).resolve();data=stage/'data';data.mkdir();total=0
        for name,path in inputs:
            if not NAME.fullmatch(name) or Path(name).suffix.lower() not in INPUT_EXT or path.is_symlink() or not path.is_file():raise ValueError('Intrare invalidă')
            size=path.stat().st_size;total+=size
            if total>MAX_INPUT:raise ValueError('Intrări laborator > 8 MiB; redu setul de date')
            dst=data/name
            if dst.exists():raise ValueError('Nume intrare duplicat')
            shutil.copyfile(path,dst);dst.chmod(0o444)
        for n in ('main.py','tests.py'):
            shutil.copyfile(attempt/n,stage/n);(stage/n).chmod(0o444)
        stage.chmod(0o755);data.chmod(0o755)
        name=f'{PROJECT_SLUG}-lab-'+uuid.uuid4().hex
        input_container=name+'-input'
        receipt=attempt/'runtime.json'
        receipt.write_text(json.dumps({'containers':[name,input_container],'image_id':image_id,'cleanup':'pending'}),encoding='utf-8')
        try:
            stage_inputs(docker,input_container,stage,image_id,checked=checked)
            obj=bounded_run(command(docker,name,input_container,image_id),docker,name,checked=checked)
        finally:
            remove_container(docker,input_container,'--volumes',verify=checked)
        receipt.write_text(json.dumps({'containers':[name,input_container],'image_id':image_id,'cleanup':'container_absence_verified' if checked else 'fixture'}),encoding='utf-8')
        summary=decode_result(obj,attempt/'output')
        summary['image_id']=image_id
        summary['validation_authority']='candidate_tests_only'
        (attempt/'execution.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
        return summary


def diagnostic():
    program={'code':"import os, json, numpy as np\nfrom pathlib import Path\nfrom scipy.integrate import quad\nvalue=quad(lambda x:x*x,0,1)[0]\nPath(os.environ['STUDIO_OUTPUT'],'result.json').write_text(json.dumps({'integral':value,'sum':int(np.arange(10).sum())}))",'tests':"import os,json,math\nfrom pathlib import Path\nr=json.loads(Path(os.environ['STUDIO_OUTPUT'],'result.json').read_text())\nassert math.isclose(r['integral'],1/3,rel_tol=1e-10) and r['sum']==45"}
    with tempfile.TemporaryDirectory(prefix=f'{PROJECT_SLUG}-lab-test-') as d:
        import execution_authority as authority
        return authority.operator_call('lab',{'program':program},lambda:run(program,[],Path(d)/'diagnostic'))
,'--format','{{.Names}}'],
                                  capture_output=True,text=True,timeout=10)
            if result.returncode or name in result.stdout.splitlines():raise RuntimeError('Docker cleanup unverified')
    except (OSError,subprocess.TimeoutExpired) as exc:
        if verify:raise RuntimeError('Docker cleanup unverified') from exc

def bounded_run(args,docker,name,checked=False):
    # Read pipe incrementally; cap output even if untrusted code floods it.
    token=None
    if checked:
        import execution_authority as authority
        def launch():return subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        def cancel(p):
            if p.poll() is None:p.kill()
            remove_container(docker,name,verify=True)
        p,token=authority.tracked_launch(launch,cancel)
    else:p=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    chunks=[];size=0;overflow=False
    def reader():
        nonlocal size,overflow
        while True:
            b=p.stdout.read(65536)
            if not b:break
            size+=len(b)
            if size>10*1024*1024:overflow=True;p.kill();break
            chunks.append(b)
    th=threading.Thread(target=reader,daemon=True);th.start()
    try:
        if checked:
            import time
            deadline=time.monotonic()+min(115,authority.current().seconds)
            while p.poll() is None:
                authority.recheck()
                if time.monotonic()>=deadline:raise subprocess.TimeoutExpired(args,115)
                time.sleep(.05)
        else:p.wait(timeout=115)
        th.join(timeout=5)
        if th.is_alive():raise RuntimeError('Ieșirea containerului nu s-a închis')
        if overflow:raise RuntimeError('Ieșire laborator prea mare')
        raw=b''.join(chunks)
        if p.returncode:raise RuntimeError('Docker exit '+str(p.returncode)+': '+raw[-1200:].decode('utf-8','replace'))
        return json.loads(raw)
    except subprocess.TimeoutExpired:raise RuntimeError('Timeout laborator (115 secunde)') from None
    finally:
        if p.poll() is None:p.kill();p.wait()
        try:remove_container(docker,name,verify=checked)
        finally:
            if token is not None:authority.untrack(token)
            th.join(timeout=2)
            if p.stdout:p.stdout.close()

def decode_result(obj,out):
    if not isinstance(obj,dict) or obj.get('error'):raise RuntimeError('Runner: '+str(obj.get('error') if isinstance(obj,dict) else 'răspuns invalid')[:1000])
    stages=obj.get('stages');files=obj.get('files')
    if not isinstance(stages,list) or not isinstance(files,dict) or len(files)>24:raise ValueError('Rezultat laborator invalid')
    decoded={};total=0
    for n,b in files.items():
        if not NAME.fullmatch(n) or Path(n).suffix.lower() not in EXT or not isinstance(b,str) or len(b)>MAX_FILE*2:raise ValueError('Artefact invalid')
        raw=base64.b64decode(b,validate=True);total+=len(raw)
        if len(raw)>MAX_FILE or total>MAX_TOTAL:raise ValueError('Artefact prea mare')
        decoded[n]=raw
    clean=[]
    for s in stages:
        if not isinstance(s,dict) or s.get('stage') not in ('main','tests') or type(s.get('exit_code')) is not int or not isinstance(s.get('log'),str):raise ValueError('Stadiu invalid')
        clean.append({'stage':s['stage'],'exit_code':s['exit_code'],'log':s['log'][:16000]})
    ok=[(s['stage'],s['exit_code']) for s in clean]==[('main',0),('tests',0)] and bool(decoded)
    out.mkdir(parents=True,exist_ok=True)
    for n,raw in decoded.items(): (out/n).write_bytes(raw)
    summary={'success':ok,'stages':clean,'files':list(decoded),'warnings':str(obj.get('warnings',[]))[:2000]}
    return summary

def run(program,inputs,attempt):
    import execution_authority as authority
    normalized=spec(program)
    active=authority.tool_sink('lab','',{'program':normalized})
    expected=active.arguments.get('args',active.arguments)
    if spec(expected.get('program',expected))!=normalized:
        raise authority.SecurityDenied('lab_arguments_changed')
    return _run_impl(normalized,inputs,attempt,checked=True)

def _run_impl(program,inputs,attempt,checked=False):
    program=spec(program);attempt.mkdir(parents=True,exist_ok=False)
    for k,n in [('code','main.py'),('tests','tests.py')]: (attempt/n).write_text(program[k],encoding='utf-8')
    exe=shutil.which('docker')
    if not exe:raise RuntimeError('Docker indisponibil; nu se execută pe gazdă')
    with RUN_LOCK,tempfile.TemporaryDirectory(prefix=f'{PROJECT_SLUG}-lab-') as td:
        docker,image_id=lab_image(exe)
        stage=Path(td).resolve();data=stage/'data';data.mkdir();total=0
        for name,path in inputs:
            if not NAME.fullmatch(name) or Path(name).suffix.lower() not in INPUT_EXT or path.is_symlink() or not path.is_file():raise ValueError('Intrare invalidă')
            size=path.stat().st_size;total+=size
            if total>MAX_INPUT:raise ValueError('Intrări laborator > 8 MiB; redu setul de date')
            dst=data/name
            if dst.exists():raise ValueError('Nume intrare duplicat')
            shutil.copyfile(path,dst);dst.chmod(0o444)
        for n in ('main.py','tests.py'):
            shutil.copyfile(attempt/n,stage/n);(stage/n).chmod(0o444)
        stage.chmod(0o755);data.chmod(0o755)
        name=f'{PROJECT_SLUG}-lab-'+uuid.uuid4().hex
        input_container=name+'-input'
        try:
            stage_inputs(docker,input_container,stage,image_id)
            obj=bounded_run(command(docker,name,input_container,image_id),docker,name)
        finally:
            remove_container(docker,input_container,'--volumes')
        summary=decode_result(obj,attempt/'output')
        summary['image_id']=image_id
        summary['validation_authority']='candidate_tests_only'
        (attempt/'execution.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
        return summary


def diagnostic():
    program={'code':"import os, json, numpy as np\nfrom pathlib import Path\nfrom scipy.integrate import quad\nvalue=quad(lambda x:x*x,0,1)[0]\nPath(os.environ['STUDIO_OUTPUT'],'result.json').write_text(json.dumps({'integral':value,'sum':int(np.arange(10).sum())}))",'tests':"import os,json,math\nfrom pathlib import Path\nr=json.loads(Path(os.environ['STUDIO_OUTPUT'],'result.json').read_text())\nassert math.isclose(r['integral'],1/3,rel_tol=1e-10) and r['sum']==45"}
    with tempfile.TemporaryDirectory(prefix=f'{PROJECT_SLUG}-lab-test-') as d:
        import execution_authority as authority
        return authority.operator_call('lab',{'program':program},lambda:run(program,[],Path(d)/'diagnostic'))
