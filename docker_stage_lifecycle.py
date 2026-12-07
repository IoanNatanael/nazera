"""Conservative lifecycle for the fixed, checked Docker probe (not activation).

A killed/timed-out client is NOT evidence that the daemon canceled the request.
Persist uncertainty before every mutating command; never turn a failed command
or a single later absence observation into an acknowledged daemon completion.
"""
import json
import os
import re
import subprocess
import tempfile
import threading
import time
from pathlib import Path

_ID=re.compile(r'[0-9a-f]{64}')
_NAME=re.compile(r'[A-Za-z0-9_.-]{1,128}')


def full_id(value):return isinstance(value,str) and _ID.fullmatch(value) is not None


class Lifecycle:
    def __init__(self,path,runtime,staging,image):
        if not all(isinstance(n,str) and _NAME.fullmatch(n) for n in (runtime,staging)) or runtime==staging:
            raise ValueError('invalid fixed probe names')
        self.path=Path(path);self.lock=threading.RLock()
        self.state={'containers':[runtime,staging],'image_id':image,'cleanup':'pending','phase':'prepared',
                    'daemon_uncertain':False,'stage_attempted':False,'runtime_attempted':False,
                    'stage_id':None,'input_volume':None,'observations':{}}
        self.persist()

    def persist(self):
        with self.lock:
            tmp=None
            try:
                with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=self.path.parent,delete=False) as out:
                    tmp=Path(out.name);json.dump(self.state,out,sort_keys=True);out.flush();os.fsync(out.fileno())
                os.replace(tmp,self.path)
                if os.name!='nt':
                    fd=os.open(self.path.parent,os.O_RDONLY|os.O_DIRECTORY)
                    try:os.fsync(fd)
                    finally:os.close(fd)
            finally:
                if tmp is not None:tmp.unlink(missing_ok=True)

    def update(self,**changes):
        with self.lock:self.state.update(changes);self.persist()

    def begin(self,phase,**changes):
        self.update(phase=phase,daemon_uncertain=True,**changes)

    def acknowledged(self,phase,**changes):
        self.update(phase=phase,daemon_uncertain=False,**changes)


def tracked_cli(args,life,phase,*,timeout=30):
    """Use the real host launch fence. No shell, no wait under the launch gate."""
    import execution_authority as authority
    from security_control import SecurityDenied
    cancelled=threading.Event();p=None;token=None
    life.begin(phase+'_pending',**({'stage_attempted':True} if phase=='create' else {}))
    # Approved CLI output is bounded and not published as a diagnostic; stderr
    # is deliberately discarded. A temporary file prevents a pipe deadlock.
    with tempfile.TemporaryFile() as output:
        def launch():return subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=output,stderr=subprocess.DEVNULL,shell=False)
        def cancel(handle):
            cancelled.set()
            if handle.poll() is None:handle.kill()
        try:
            p,token=authority.tracked_launch(launch,cancel)
            deadline=time.monotonic()+min(timeout,authority.current().seconds)
            while p.poll() is None:
                authority.recheck()
                if cancelled.is_set():raise SecurityDenied('docker_staging_cancelled')
                if time.monotonic()>=deadline:raise RuntimeError('docker_staging_timeout_daemon_uncertain')
                if os.fstat(output.fileno()).st_size>65536:raise RuntimeError('docker_staging_output_limit')
                time.sleep(.025)
            with authority.LAUNCH_GATE:
                authority.recheck()
                if cancelled.is_set():raise SecurityDenied('docker_staging_cancelled')
                if p.returncode!=0:raise RuntimeError('docker_staging_command_unacknowledged')
                output.seek(0);raw=output.read(65537)
                if len(raw)>65536:raise RuntimeError('docker_staging_output_limit')
                changes={}
                if phase=='create':
                    ident=raw.decode('ascii').strip()
                    if not full_id(ident):raise RuntimeError('docker_staging_identity_unverified')
                    changes['stage_id']=ident
                life.acknowledged(phase+'_acknowledged',**changes)
                authority.untrack(token);token=None
            return raw
        finally:
            try:
                if p is not None and p.poll() is None:
                    p.kill();p.wait(timeout=5)
            finally:
                if token is not None:authority.untrack(token)


def staging_volume(raw,life):
    """Bind actual volume identity to acknowledged full container ID."""
    from q3_evidence_harness import strict_json
    objs=strict_json(raw)
    if not isinstance(objs,list) or len(objs)!=1 or not isinstance(objs[0],dict):raise RuntimeError('staging inspect missing')
    obj=objs[0];s=life.state
    if obj.get('Id')!=s['stage_id'] or obj.get('Name')!='/'+s['containers'][1] or obj.get('Image')!=s['image_id']:
        raise RuntimeError('staging identity mismatch')
    status=obj.get('State')
    if not isinstance(status,dict) or status.get('Running') is not False or status.get('Status')!='created' or type(status.get('Pid')) is not int or status['Pid']!=0:
        raise RuntimeError('staging state unverified')
    mounts=obj.get('Mounts')
    if not isinstance(mounts,list) or len(mounts)!=1 or not isinstance(mounts[0],dict):raise RuntimeError('staging mounts unverified')
    m=mounts[0]
    if (m.get('Type')!='volume' or m.get('Driver')!='local' or m.get('Destination')!='/input' or m.get('RW') is not True or not full_id(m.get('Name'))):
        raise RuntimeError('staging volume unverified')
    return m['Name']


def exact_absent(docker,kind,identity):
    """Absence query only; exact approved identity, no global deletion."""
    if kind=='container':
        if not full_id(identity):raise RuntimeError('invalid container identity')
        args=[*docker,'container','ls','-a','--no-trunc','--filter','id='+identity,'--format','{{.ID}}']
    elif kind=='name':
        if not isinstance(identity,str) or not _NAME.fullmatch(identity):raise RuntimeError('invalid container name')
        args=[*docker,'container','ls','-a','--filter','name=^/'+identity+'$','--format','{{.Names}}']
    elif kind=='volume':
        if not full_id(identity):raise RuntimeError('invalid volume identity')
        args=[*docker,'volume','ls','--filter','name=^'+identity+'$','--format','{{.Name}}']
    else:raise ValueError('unknown resource type')
    r=subprocess.run(args,capture_output=True,text=True,timeout=10)
    # An unexpected row is not evidence of absence, even if its identity differs.
    return r.returncode==0 and r.stdout.strip()==''


def cleanup(docker,life,remove_container):
    """Conservative final receipt; never certify an unacknowledged operation.

    Owner cleanup may be attempted after revocation. Absence of named resources
    is necessary but not sufficient when the daemon could finish late.
    """
    s=life.state;runtime,stage=s['containers'];uncertain=s['daemon_uncertain']
    errors=[];observations={}
    # Cleanup exact per-session names; normal bounded_run has already removed
    # its runtime. Never run prune or touch any other resource.
    for attempted,name in ((s['runtime_attempted'],runtime),(s['stage_attempted'],stage)):
        if not attempted:continue
        try:remove_container(docker,name,*(['--volumes'] if name==stage else []),verify=True)
        except Exception:errors.append('remove_unverified:'+name)
    for kind,ident in [('name',runtime),('name',stage),('container',s['stage_id']),('volume',s['input_volume'])]:
        if ident is None:
            if s['stage_attempted']:errors.append(kind+'_identity_missing')
            continue
        try:
            absent=exact_absent(docker,kind,ident);observations[kind+':'+ident]='absent' if absent else 'present_or_unverified'
            if not absent:errors.append(kind+'_absence_unverified')
        except Exception:errors.append(kind+'_absence_query_failed')
    clean=not uncertain and not errors and s['stage_attempted'] and s['runtime_attempted'] and s['stage_id'] is not None and s['input_volume'] is not None
    life.update(phase='cleanup_observed',cleanup='container_and_volume_absence_verified' if clean else 'uncertain',
                daemon_uncertain=uncertain,observations=observations,cleanup_errors=errors)
    if not clean:raise RuntimeError('Docker lifecycle/cleanup uncertain; no qualification')
