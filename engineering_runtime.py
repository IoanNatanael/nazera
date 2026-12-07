"""Local engineering process boundary. Only application-owned templates may call this module."""
import os
import re
import shutil
import signal
import subprocess
import threading
import time
from pathlib import Path

ROOT=Path(__file__).resolve().parent
OPENFOAM_IMAGE='opencfd/openfoam-run:2606'
MAX_LOG=1024*1024
MAX_SCRATCH=192*1024*1024
MAX_FILES=3000
# OpenModelica builds a native executable and may populate a fresh compiler cache.
OM_MAX_SCRATCH=768*1024*1024
OM_MAX_FILES=15000
RUN_LOCK=threading.BoundedSemaphore(1)
NAMES={
    'freecad':('FreeCADCmd.exe','freecadcmd','FreeCADCmd'),
    'gmsh':('gmsh.exe','gmsh'),
    'calculix':('ccx.exe','ccx_2.24.exe','ccx'),
    'ngspice':('ngspice_con.exe','ngspice.exe','ngspice'),
    'openmodelica':('omc.exe','omc'),
    'paraview':('pvpython.exe','pvpython','pvbatch.exe','pvbatch'),
    'openfoam':('docker.exe','docker'),
}
PREFIX={'freecad':'freecad','openmodelica':'openmodelica','gmsh':'gmsh','calculix':'calculix','ngspice':'ngspice','paraview':'paraview'}


# Fixed application-owned argv/stdin contracts, no extra flags or repeat step.
_RECT=('mesh.geo','-2','-format','msh2','-o','mesh.msh','-nt','1','-v','3')
_BAR=('bar.geo','-3','-format','msh2','-o','bar.msh','-nt','1','-v','3')
_CCAD="exec(compile(open('model.py',encoding='utf-8').read(),'model.py','exec'))\nexit()\n"
NATIVE_COMMANDS={
    'cad_box':{'freecad':('freecad',('-c',),_CCAD)},
    'mesh_rectangle':{'gmsh-rectangle':('gmsh',_RECT,None)},
    'axial_bar':{'calculix-bar':('calculix',('-i','bar'),None)},
    'bar_mesh_fem':{
        'gmsh-coarse':('gmsh',_BAR,None),'gmsh-fine':('gmsh',_BAR,None),
        'calculix-coarse':('calculix',('-i','bar'),None),'calculix-fine':('calculix',('-i','bar'),None)},
    'rc_charge':{'ngspice-rc':('ngspice',('-b','rc.cir'),None)},
    'first_order_decay':{'openmodelica-decay':('openmodelica',('run.mos',),None)},
    'volume_integral':{'paraview-integral':('paraview',('integrate.py',),None)},
}

def native_command_allowed(template,tool,args,label,stdin):
    return (isinstance(args,(list,tuple)) and all(type(x) is str for x in args)
            and NATIVE_COMMANDS.get(template,{}).get(label)==(tool,tuple(args),stdin))

class EngineeringFailure(RuntimeError):
    """Fixed diagnostic codes safe to include in a model context."""
    MESSAGES={
        'unavailable':'Simulators indisponibili; verifică instalarea locală.',
        'timeout':'Limita de timp a simulării a fost atinsă.',
        'exit':'Procesul simulatorului a eșuat; consultă logul local.',
        'resource':'Limita de fișiere sau log a fost depășită.',
        'output':'Rezultat absent sau format numeric invalid.',
        'reference':'Rezultatul nu respectă verificarea analitică a șablonului.',
        'docker':'Imaginea OpenFOAM sau contextul Docker local este indisponibil.',
        'busy':'Un alt proces de simulare inginerească este activ.',
        'cleanup':'Curățarea containerului nu a putut fi confirmată.',
        'internal':'Eroare internă a adaptorului; starea execuției necesită verificare.',
    }
    def __init__(self,code,detail=None):
        self.code=code
        self.detail=detail
        super().__init__(self.MESSAGES[code])

def _candidate(tool,path):
    name=path.name.lower()
    if name in {n.lower() for n in NAMES[tool]}:return True
    return tool=='calculix' and bool(re.fullmatch(r'ccx[_-]\d+(?:\.\d+)+(?:_mt)?\.exe',name))

def _roots(tool):
    prefix=PREFIX.get(tool)
    if not prefix:return []
    roots=[]
    for parent in (ROOT/'tools',):
        if parent.is_dir():
            roots.extend(p for p in parent.iterdir() if p.name.lower().startswith(prefix) and p.is_dir() and not p.is_symlink())
    if tool in ('freecad','openmodelica','paraview'):
        for name in ('ProgramFiles','ProgramFiles(x86)'):
            parent=Path(os.environ[name]) if os.environ.get(name) else None
            if parent and parent.is_dir():
                roots.extend(p for p in parent.iterdir() if p.name.lower().startswith(prefix) and p.is_dir() and not p.is_symlink())
    return sorted(set(roots),key=str)

def discover(tool):
    """Only fixed executable names in known installation roots or PATH. Never execute on discovery."""
    if tool not in NAMES:raise ValueError('Simulator necunoscut')
    candidates=[]
    for i,name in enumerate(NAMES[tool]):
        found=shutil.which(name)
        if found:
            p=Path(found)
            if p.is_file() and (os.name!='nt' or p.suffix.lower()=='.exe'):
                candidates.append((i,1,p.resolve()))
    for root in _roots(tool):
        # Do not recurse into arbitrary user directories or follow symlinks.
        count=0
        for directory,dirs,names in os.walk(root,followlinks=False):
            count+=1
            base=Path(directory)
            depth=len(base.relative_to(root).parts)
            dirs[:]=sorted(d for d in dirs if not (base/d).is_symlink() and d.lower() not in ('share','lib','doc','docs','examples','include','translations','tutorials','python','site-packages'))
            if count>=300:break
            if depth>=5:dirs[:]=[]
            for name in names:
                p=base/name
                if _candidate(tool,p) and p.is_file() and not p.is_symlink() and (os.name!='nt' or p.suffix.lower()=='.exe'):
                    rank=next((i for i,n in enumerate(NAMES[tool]) if n.lower()==name.lower()),len(NAMES[tool]))
                    candidates.append((rank,0,p.resolve()))
    if not candidates:return None
    return sorted(candidates,key=lambda x:(x[0],x[1],str(x[2]).lower()))[0][2]

def catalog():
    rows=[]
    for tool in NAMES:
        p=discover(tool)
        rows.append({'id':tool,'installed':p is not None,'path':str(p) if p else None,
                     'mode':'bounded-template','state':'detected-not-probed' if p else 'missing',
                     'note':'Docker CLI detected; local image must be checked at execution.' if tool=='openfoam' else 'Executable detection is not a successful solver test.'})
    return rows

def _environment(exe,folder,docker=False):
    # No inherited API keys or model-generated environment variables.
    keep=('PATH','SystemRoot','SYSTEMROOT','WINDIR','COMSPEC','PATHEXT','ProgramFiles','ProgramFiles(x86)','ProgramData','NUMBER_OF_PROCESSORS','PROCESSOR_ARCHITECTURE','OPENMODELICAHOME','OMDEV','LD_LIBRARY_PATH')
    env={k:os.environ[k] for k in keep if k in os.environ}
    env['PATH']=str(exe.parent)+os.pathsep+env.get('PATH','')
    env.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',LC_ALL='C')
    home=folder/'home';home.mkdir(exist_ok=True)
    tmp=home/'tmp';tmp.mkdir(exist_ok=True)
    env.update(TEMP=str(tmp),TMP=str(tmp),TMPDIR=str(tmp))
    if docker:
        # Docker Desktop's local context/config lives in the real user home.
        env.update({k:os.environ[k] for k in ('HOME','USERPROFILE','APPDATA','LOCALAPPDATA') if k in os.environ})
    else:
        env.update(HOME=str(home),USERPROFILE=str(home),APPDATA=str(home),LOCALAPPDATA=str(home),XDG_CONFIG_HOME=str(home),XDG_CACHE_HOME=str(home))
    return env

def _kill_tree(p):
    # Trusted native programs are NOT a security sandbox. Termination is best effort.
    if p.poll() is not None:return
    if os.name=='nt':
        taskkill=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/'taskkill.exe'
        try:
            subprocess.run([str(taskkill),'/PID',str(p.pid),'/T','/F'],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10,shell=False)
        except (OSError,subprocess.TimeoutExpired):pass
    else:
        try:os.killpg(p.pid,signal.SIGKILL)
        except (ProcessLookupError,PermissionError):pass
    if p.poll() is None:
        try:p.kill()
        except OSError:pass

def _check_scratch(root,max_bytes=None,max_files=None):
    max_bytes=MAX_SCRATCH if max_bytes is None else max_bytes
    max_files=MAX_FILES if max_files is None else max_files
    count=0;total=0
    for directory,dirs,files in os.walk(root,followlinks=False):
        for d in dirs:
            if (Path(directory)/d).is_symlink():raise EngineeringFailure('resource',{'reason':'symlink_directory'})
        for n in files:
            p=Path(directory)/n
            if p.is_symlink():raise EngineeringFailure('resource',{'reason':'symlink_file'})
            try:total+=p.stat().st_size
            except FileNotFoundError:continue
            count+=1
            if total>max_bytes or count>max_files:
                raise EngineeringFailure('resource',{'reason':'scratch_bytes' if total>max_bytes else 'scratch_files','bytes_at_check':total,'files_at_check':count,'max_bytes':max_bytes,'max_files':max_files})
    return {'bytes':total,'files':count}

class Runner:
    def __init__(self,scratch,logs,deadline,approved=None,template=None):
        self.scratch=Path(scratch).resolve()
        self.logs=Path(logs)
        self.deadline=deadline
        self.commands=[]
        self.approved=approved
        self.template=template
        from safe_artifacts import ensure_directory
        ensure_directory(self.logs)
    def remaining(self):
        return self.deadline-time.monotonic()
    def call(self,exe,args,cwd,label,stdin=None,docker=False,timeout=180,allow_failure=False):
        import restricted_policy
        if restricted_policy.native_simulation_denied():
            import execution_authority as authority
            raise authority.SecurityDenied('restricted_native_simulation')
        exe=Path(exe).resolve();cwd=Path(cwd).resolve()
        import execution_authority as authority
        import native_registry
        active=authority.recheck()
        expected=active.arguments.get('args',active.arguments)
        if active.action!='simulate' or not active.effect_used or expected.get('model')!=self.template:
            raise authority.SecurityDenied('native_action_mismatch')
        if not self.approved or exe not in self.approved or not native_registry.approved(self.approved[exe],exe,self.template):
            raise authority.SecurityDenied('native_executable_unapproved')
        if os.name!='nt':raise authority.SecurityDenied('native_containment_unavailable')
        if (not native_command_allowed(self.template,self.approved[exe],args,label,stdin) or any(row['label']==label for row in self.commands)):
            raise authority.SecurityDenied('native_command_denied')
        # Docker daemon processes need their own verified cleanup (WP-05).
        if docker:raise authority.SecurityDenied('docker_containment_pending')
        return self._call_impl(exe,args,cwd,label,stdin,docker,timeout,allow_failure,checked=True)

    def _call_impl(self,exe,args,cwd,label,stdin=None,docker=False,timeout=180,allow_failure=False,checked=False):
        import restricted_policy
        if restricted_policy.native_simulation_denied():
            import execution_authority as authority
            raise authority.SecurityDenied('restricted_native_simulation')
        exe=Path(exe).resolve();cwd=Path(cwd).resolve()
        if not cwd.is_relative_to(self.scratch) or not re.fullmatch(r'[a-z0-9_-]{1,60}',label):
            raise ValueError('Context execuție invalid')
        if not exe.is_file():raise EngineeringFailure('unavailable')
        limit=min(timeout,self.remaining())
        if limit<=0:raise EngineeringFailure('timeout')
        command=[str(exe),*map(str,args)]
        log=self.logs/(label+'.log')
        started=time.monotonic();rec={'label':label,'executable':str(exe),'args':list(map(str,args)),'status':'running'}
        self.commands.append(rec)
        p=None;reader=None;job=None;token=None;approved_handle=None;overflow=threading.Event()
        compiler_build=label=='openmodelica-decay' and exe.name.lower() in ('omc','omc.exe')
        scratch_bytes=OM_MAX_SCRATCH if compiler_build else MAX_SCRATCH
        scratch_files=OM_MAX_FILES if compiler_build else MAX_FILES
        rec['limits']={'scratch_bytes':scratch_bytes,'scratch_files':scratch_files,'log_bytes':MAX_LOG}
        def check_scratch():
            rec['scratch_last']=_check_scratch(self.scratch,scratch_bytes,scratch_files)
        try:
            if checked:
                import execution_authority as authority
                import managed_process
                import engineering_execution
                import native_registry
                # Open canonical non-reparse executable with share-read only; hold
                # the handle through process launch to deny replacement/writes.
                approved_handle=os.fdopen(engineering_execution.open_windows_artifact(exe),'rb')
                def launch():
                    if not native_registry.approved(self.approved[exe],exe,self.template):raise EngineeringFailure('unavailable')
                    return managed_process.start_windows(command,cwd=str(cwd),env=_environment(exe,self.scratch,docker),stdin=stdin,before_start=authority.recheck)
                (p,job),token=authority.tracked_launch(launch,lambda pair:pair[1].terminate())
            else:
                p=subprocess.Popen(command,cwd=str(cwd),env=_environment(exe,self.scratch,docker),
                                   stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
                                   stdout=subprocess.PIPE,stderr=subprocess.STDOUT,shell=False,
                                   start_new_session=os.name!='nt',
                                   creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name=='nt' else 0)
            captured=bytearray()
            def capture():
                # No partial raw stdout is ever written before the complete
                # bounded snapshot can be scanned (including chunk boundaries).
                try:
                    while True:
                        chunk=p.stdout.read(8192)
                        if not chunk:break
                        if len(captured)+len(chunk)>MAX_LOG:overflow.set();break
                        captured.extend(chunk)
                except (OSError,ValueError):overflow.set()
            reader=threading.Thread(target=capture,daemon=True);reader.start()
            if stdin is not None:
                try:p.stdin.write(stdin.encode('utf-8'));p.stdin.close()
                except OSError:pass
            next_check=started
            while p.poll() is None:
                if checked:authority.recheck()
                now=time.monotonic()
                if overflow.is_set():raise EngineeringFailure('resource',{'reason':'log_limit_or_io','max_log_bytes':MAX_LOG})
                if now-started>=limit:raise EngineeringFailure('timeout')
                if now>=next_check:check_scratch();next_check=now+1
                time.sleep(.05)
            reader.join(3)
            if reader.is_alive() or overflow.is_set():raise EngineeringFailure('resource',{'reason':'log_reader_not_closed' if reader.is_alive() else 'log_limit_or_io','max_log_bytes':MAX_LOG})
            check_scratch()
            rec['returncode']=p.returncode
            raw=bytes(captured)
            from safe_artifacts import write_snapshot
            try:write_snapshot(self.logs,log.name,raw,exclusive=True,limit=MAX_LOG)
            except (PermissionError,ValueError) as exc:raise EngineeringFailure('output') from None
            rec['status']='ok' if p.returncode==0 else 'failed'
            if p.returncode and not allow_failure:raise EngineeringFailure('exit')
            return raw.decode('utf-8',errors='replace')
        except OSError as exc:
            rec['status']='error'
            raise EngineeringFailure('unavailable') from exc
        except EngineeringFailure as exc:
            rec['status']=exc.code
            if exc.detail is not None:rec['diagnostic']=exc.detail
            raise
        finally:
            rec['seconds']=round(time.monotonic()-started,3)
            if p is None and approved_handle is not None:approved_handle.close()
            if p is not None:
                if job is not None:
                    try:job.terminate()
                    except Exception as exc:raise EngineeringFailure('cleanup') from exc
                    finally:
                        try:job.close()
                        finally:
                            authority.untrack(token)
                            if approved_handle is not None:approved_handle.close()
                elif p.poll() is None:_kill_tree(p)
                try:p.wait(timeout=5)
                except subprocess.TimeoutExpired:pass
                if reader:reader.join(2)
                if p.stdout and (not reader or not reader.is_alive()):p.stdout.close()

    def cleanup_container(self,exe,host,name,cwd):
        # Cleanup has its own small bounded grace window, even after the simulation deadline.
        original=self.deadline
        self.deadline=time.monotonic()+15
        try:
            self.call(exe,['--host',host,'rm','-f','--volumes',name],cwd,'cleanup-'+name,docker=True,timeout=12,allow_failure=True)
            result=self.commands[-1]
            if result.get('returncode')!=0:
                log=(self.logs/(result['label']+'.log')).read_text(encoding='utf-8',errors='replace')
                if 'No such container' not in log:raise EngineeringFailure('cleanup')
        finally:self.deadline=original

def local_docker(runner,exe,cwd):
    host=runner.call(exe,['context','inspect','--format','{{json .Endpoints.docker.Host}}'],cwd,'docker-context',docker=True,timeout=15).strip().strip('"')
    if host not in ('unix:///var/run/docker.sock','npipe:////./pipe/docker_engine','npipe:////./pipe/dockerDesktopLinuxEngine'):
        raise EngineeringFailure('docker')
    image=runner.call(exe,['--host',host,'image','inspect','--format','{{.Id}}',OPENFOAM_IMAGE],cwd,'docker-image',docker=True,timeout=15).strip()
    if not re.fullmatch(r'sha256:[a-f0-9]{64}',image):raise EngineeringFailure('docker')
    return host,image
