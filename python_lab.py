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
    # WP-05 gate: a local image ID is not a qualification certificate.
    # No HTTP, mission, benchmark or environment flag can activate candidate code.
    return {'ready':False,'reason':'Python Lab blocat până la calificarea independentă Docker / evaluator'}

def spec(obj):
    if not isinstance(obj,dict):raise ValueError('Laboratorul cere obiect JSON')
    for k in ('code','tests'):
        v=obj.get(k)
        if not isinstance(v,str) or not v.strip() or len(v)>60000:raise ValueError('Cod sau teste lipsă/prea mari: '+k)
        compile(v,k+'.py','exec') # syntax only, never executes on host
    return {k:obj[k] for k in ('code','tests')}

def security_profile():
    # Shared constraints for both the execution and never-started staging container.
    return ['--pull','never','--network','none','--read-only',
        '--cap-drop','ALL','--security-opt','no-new-privileges','--user','65534:65534',
        '--memory','1g','--memory-swap','1g','--cpus','1','--pids-limit','64',
        '--ipc','none','--log-driver','none','--restart','no','--no-healthcheck','--cgroupns','private']

def command(docker,name,input_container,image_id):
    return [
        *docker,'run','--name',name,*security_profile(),
        '--tmpfs','/tmp:rw,noexec,nosuid,nodev,size=64m,mode=1777',
        '--tmpfs','/work:rw,noexec,nosuid,nodev,size=64m,mode=1777',
        '--volumes-from',f'{input_container}:ro',image_id,
    ]

def stage_inputs(docker,input_container,stage,image_id,checked=False,*,lifecycle=None):
    # Copy via the Docker API so Desktop never shares an ephemeral Windows path.
    create=[
        *docker,'create','--name',input_container,*security_profile(),
        '--mount','type=volume,target=/input,volume-nocopy',image_id,
    ]
    copy=[*docker,'cp',os.path.join(stage,'.'),f'{input_container}:/input']
    if checked:
        from docker_stage_lifecycle import tracked_cli,staging_volume,exact_absent
        if lifecycle is None:raise RuntimeError('checked staging requires durable lifecycle receipt')
        if not exact_absent(docker,'name',input_container):raise RuntimeError('staging name already occupied or unverifiable')
        tracked_cli(create,lifecycle,'create')
        raw=tracked_cli([*docker,'inspect','--type','container',lifecycle.state['stage_id']],lifecycle,'inspect')
        lifecycle.update(input_volume=staging_volume(raw,lifecycle))
        # Bind copy to full acknowledged container ID, not a mutable name.
        copy[-1]=lifecycle.state['stage_id']+':/input'
        tracked_cli(copy,lifecycle,'copy')
        return
    for args in (create,copy):
        try:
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
            result=subprocess.run([*docker,'container','ls','-a','--filter','name=^/'+name+'$','--format','{{.Names}}'],
                                  capture_output=True,text=True,timeout=10)
            if result.returncode or result.stdout.strip():raise RuntimeError('Docker cleanup unverified')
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
        try:
            try:
                if p.poll() is None:p.kill();p.wait(timeout=5)
            finally:remove_container(docker,name,verify=checked)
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
    from security_control import SecurityDenied
    raise SecurityDenied('lab_runtime_not_qualified')

def _run_impl(program,inputs,attempt,checked=False,*,docker_executable=None,expected_host=None):
    program=spec(program);attempt.mkdir(parents=True,exist_ok=False)
    for k,n in [('code','main.py'),('tests','tests.py')]: (attempt/n).write_text(program[k],encoding='utf-8')
    exe=docker_executable or shutil.which('docker')
    if not exe:raise RuntimeError('Docker indisponibil; nu se execută pe gazdă')
    with RUN_LOCK,tempfile.TemporaryDirectory(prefix=f'{PROJECT_SLUG}-lab-') as td:
        docker,image_id=lab_image(exe)
        if expected_host is not None and docker[-1]!=expected_host:raise RuntimeError('Docker daemon differs from explicit approval')
        stage=Path(td).resolve();data=stage/'data';data.mkdir();total=0
        for name,source in inputs:
            if not isinstance(name,str) or not NAME.fullmatch(name) or Path(name).suffix.lower() not in INPUT_EXT:raise ValueError('Intrare invalidă')
            if isinstance(source,bytes):raw=source
            else:
                from safe_artifacts import read_snapshot
                path=Path(source).absolute()
                raw=read_snapshot(path.parent,path.name,MAX_INPUT-total)
            total+=len(raw)
            if total>MAX_INPUT:raise ValueError('Intrări laborator > 8 MiB; redu setul de date')
            import export_guard
            export_guard.checked_bytes(raw)
            dst=data/name
            with dst.open('xb') as target:target.write(raw)
            dst.chmod(0o444)
        for n in ('main.py','tests.py'):
            shutil.copyfile(attempt/n,stage/n);(stage/n).chmod(0o444)
        stage.chmod(0o755);data.chmod(0o755)
        name=f'{PROJECT_SLUG}-lab-'+uuid.uuid4().hex
        input_container=name+'-input'
        receipt=attempt/'runtime.json'
        if checked:
            import execution_authority as authority
            from docker_stage_lifecycle import Lifecycle,cleanup,exact_absent
            life=Lifecycle(receipt,name,input_container,image_id)
            try:
                stage_inputs(docker,input_container,stage,image_id,checked=True,lifecycle=life)
                if not exact_absent(docker,'name',name):raise RuntimeError('runtime name already occupied or unverifiable')
                authority.recheck()
                life.begin('runtime_pending',runtime_attempted=True)
                obj=bounded_run(command(docker,name,input_container,image_id),docker,name,checked=True)
                with authority.LAUNCH_GATE:
                    authority.recheck()
                    life.acknowledged('runtime_acknowledged')
            finally:
                cleanup(docker,life,remove_container)
        else:
            # Trusted mock-only fixture path; never reached by production run().
            receipt.write_text(json.dumps({'containers':[name,input_container],'image_id':image_id,'cleanup':'pending'}),encoding='utf-8')
            try:
                stage_inputs(docker,input_container,stage,image_id,checked=False)
                obj=bounded_run(command(docker,name,input_container,image_id),docker,name,checked=False)
            finally:
                remove_container(docker,input_container,'--volumes',verify=False)
            receipt.write_text(json.dumps({'containers':[name,input_container],'image_id':image_id,'cleanup':'fixture'}),encoding='utf-8')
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
