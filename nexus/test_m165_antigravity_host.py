"""M165 host composition with real disposable Git and fake CLI/test subprocesses.

On Windows calls the actual M164 Job Object primitive. On other platforms
substitutes a local-only fixture runner, not native Windows qualification.
No account, provider, production data or remote publication is involved.
"""
from contextlib import ExitStack
from dataclasses import replace
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import nexus_antigravity_executor as agy
import nexus_antigravity_host as host
from nexus_antigravity_native import NativeObservation, run_windows
from nexus_antigravity_quota import Observation, Window
from nexus_opencode_attempt import Attempt

BAD = b'def add(a,b): return a+b+1\n'
GOOD = b'def add(a,b): return a+b\n'
INIT = {'event':'init','conversation_id':'fixture-session','init':{}}
STEP = {'event':'step_update','step_update':{'conversation_id':'fixture-session',
        'step_index':1,'state':'ACTIVE','step_type':'agent_response','text_delta':'partial'}}
FINAL = {'event':'result','result':{'conversation_id':'fixture-session','status':'SUCCESS','response':'candidate'}}


def local_fake_runner(argv, *, workspace, env, deadline, cancel):
    if os.name == 'nt':
        return run_windows(argv, workspace=workspace, env=env, deadline=deadline, cancel=cancel)
    if cancel.is_set():
        return NativeObservation(reason='STOP_OR_PAUSE')
    # Linux-only synthetic children; not a native containment test.
    with subprocess.Popen(argv,cwd=workspace,env=env,stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE,stderr=subprocess.PIPE) as p:
        while True:
            if cancel.is_set() or time.time() >= deadline:
                p.kill()
                out,err=p.communicate(timeout=3)
                return NativeObservation(True,p.returncode,out,
                    'STOP_OR_PAUSE' if cancel.is_set() else 'AGY_TIMEOUT',True,len(err))
            try:
                out,err=p.communicate(timeout=.05)
                return NativeObservation(True,p.returncode,out,'AGY_NATIVE_EXIT_OBSERVED',True,len(err))
            except subprocess.TimeoutExpired:
                continue


class Fixture:
    def __init__(self, case):
        self.case=case
        tmp=tempfile.TemporaryDirectory()
        case.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.source=self.root/'source'; self.source.mkdir()
        self.mirror=self.root/'mirror'; self.work=self.root/'work'; self.work.mkdir()
        self.evidence=self.root/'evidence'; self.evidence.mkdir()
        self.home=self.root/'home'; self.home.mkdir()
        self.git_exe=Path(shutil.which('git') or '').resolve()
        if not self.git_exe.is_file():
            raise RuntimeError('existing Git required')
        self.env={k:v for k,v in os.environ.items() if k.upper() in
                  ('PATH','SYSTEMROOT','WINDIR','TEMP','TMP','PATHEXT','COMSPEC')}
        self.env.update(HOME=str(self.home),USERPROFILE=str(self.home),
                        GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_TERMINAL_PROMPT='0',PYTHONDONTWRITEBYTECODE='1')
        self.git('init','--initial-branch=main')
        (self.source/'sample.py').write_bytes(BAD)
        self.git('add','sample.py')
        self.git('commit','-m','synthetic initial')
        self.pin=self.git('rev-parse','HEAD').decode().strip()
        self.blob=self.git('rev-parse','HEAD:sample.py').decode().strip()
        self.git('clone','--bare','--no-local',str(self.source),str(self.mirror))
        self.launches=0; self.scenario='edit'
        self.authority=host.NativeAuthority(self.mirror,self.work,self.root/'agy.exe',
            self.git_exe,'fixture-model','low','gemini',self.env,self.env,time.time()+180,
            lambda: True,lambda root,base: base==self.pin,lambda data: True)
        # Oracle is an independent argv command supplied by the fixture host,
        # not a mutable test file or agent-authored claim.
        oracle="from pathlib import Path; import runpy; assert Path('sample.py').read_bytes()=="+repr(GOOD)+"; assert runpy.run_path('sample.py')['add'](2,3)==5"
        spec=dict(source_ref='main',source_commit=self.pin,source_path='sample.py',
                  source_blob=self.blob,delivery='LOCAL',tests=[[sys.executable,'-I','-B','-c',oracle]])
        self.prompt='NEXUS_ENGINEERING: '+json.dumps(spec)+'\nCorrect the synthetic function only.'
        self.stack=ExitStack(); case.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(host,'evidence_root',return_value=self.evidence))
        self.resolver=self.stack.enter_context(patch.object(host,'resolve_authority',return_value=self.authority))
        self.stack.enter_context(patch.object(host,'headless_argv',side_effect=self.fake_argv))
        self.stack.enter_context(patch.object(host,'run_windows',side_effect=local_fake_runner))

    def git(self,*args):
        return subprocess.check_output([str(self.git_exe),'-c','user.name=Fixture',
             '-c','user.email=fixture@example.invalid','-c','core.autocrlf=false',
             '-c','core.hooksPath='+os.devnull,*args],cwd=self.source,env=self.env,
             stderr=subprocess.DEVNULL,timeout=20)

    def fake_argv(self,*args):
        self.launches+=1
        code="import time; from pathlib import Path; print("+repr(json.dumps(INIT))+",flush=True); print("+repr(json.dumps(STEP))+",flush=True); "
        if self.scenario in ('edit','stop','gitmeta'):
            code+="Path('sample.py').write_bytes("+repr(GOOD)+"); "
        elif self.scenario=='wrong':
            code+="Path('sample.py').write_bytes(b'wrong'); "
        if self.scenario=='gitmeta':
            code+="Path('.git/HEAD').write_bytes("+repr(b'ref: refs/heads/main\n')+"); "
        if self.scenario=='stop':
            code+="time.sleep(60); "
        if self.scenario=='malformed':
            code+="print('malformed',flush=True); "
        code+="print("+repr(json.dumps(FINAL))+",flush=True)"
        return [sys.executable,'-I','-B','-c',code]

    def job(self,mid='M-165'):
        return dict(mission_id=mid,attempt_id=mid+'-ATT-2',scope='LOCAL_AND_GIT',
                    executor='ANTIGRAVITY',mode='ENGINEERING',model='default',
                    prompt=self.prompt,deadline=time.time()+90)

    def journal(self,job):
        return Attempt(self.evidence,job['mission_id'],job['attempt_id'])

    def workspace(self,job):
        return self.work/self.journal(job).key


class HostTests(unittest.TestCase):
    def setUp(self):
        self.f=Fixture(self)

    def test_edit_test_seal_recover_duplicate(self):
        job=self.f.job()
        r=agy.run_host(job,threading.Event())
        self.assertEqual((r.status,r.effect,r.reason_code),('SUCCESS','CONFIRMED','AGY_LOCAL_EXECUTION_OBSERVED'),r)
        self.assertEqual((r.evidence['baseline'],r.evidence['final']),([1],[0]))
        self.assertEqual(r.evidence['file_changes'],[['sample.py',host.digest(BAD),host.digest(GOOD)]])
        self.assertEqual((self.f.workspace(job)/'sample.py').read_bytes(),GOOD)
        self.assertEqual((self.f.source/'sample.py').read_bytes(),BAD)
        self.assertEqual(agy.normalize_result(r,job).evidence['recovery'],'VERIFIED')
        self.f.resolver.return_value=None
        again=agy.run_host(job,threading.Event())
        self.assertEqual(again.evidence['recovery'],'VERIFIED')
        self.assertEqual(self.f.launches,1)
        self.assertEqual(agy.recover_host(dict(job,prompt=job['prompt']+' changed'),threading.Event()).effect,'UNKNOWN')
        (self.f.journal(job).path/'events.jsonl').write_bytes(b'changed')
        self.assertEqual(agy.recover_host(job,threading.Event()).effect,'UNKNOWN')
        self.assertEqual(agy.normalize_result(r,job).status,'UNCERTAIN')
        self.assertEqual(self.f.launches,1)

    def test_exit_zero_claim_without_edit_not_success(self):
        self.f.scenario='claim'
        r=agy.run_host(self.f.job(),threading.Event())
        self.assertEqual((r.status,r.effect,r.fallback_safe),('UNCERTAIN','UNKNOWN',False))
        self.assertEqual(self.f.launches,1)

    def test_changed_file_but_failed_oracle_not_success(self):
        self.f.scenario='wrong'
        r=agy.run_host(self.f.job(),threading.Event())
        self.assertEqual((r.status,r.effect,r.fallback_safe),('UNCERTAIN','UNKNOWN',False))
        self.assertEqual(r.evidence['final'],[1])

    def test_malformed_stream_retains_partial_without_replay(self):
        job=self.f.job()
        self.f.scenario='malformed'
        r=agy.run_host(job,threading.Event())
        self.assertEqual((r.status,r.effect,r.fallback_safe),('UNCERTAIN','UNKNOWN',False))
        self.assertEqual(r.evidence['session_id'],'fixture-session')
        self.assertEqual(agy.run_host(job,threading.Event()).evidence['recovery'],'PARTIAL')
        self.assertEqual(self.f.launches,1)

    def test_no_authority_no_launch_and_pre_cancel(self):
        self.f.resolver.return_value=None
        job=self.f.job()
        r=agy.run_host(job,threading.Event())
        self.assertTrue(agy.normalize_result(r,job).fallback_safe)
        stop=threading.Event(); stop.set()
        r=agy.run_host(job,stop)
        self.assertEqual((r.status,r.effect,r.fallback_safe),('CANCELLED','NONE',False))
        self.assertEqual(self.f.launches,0)
        self.assertFalse(self.f.journal(job).path.exists())

    def test_preflight_selected_family_and_missing_trust(self):
        store=Mock(); store.get_setting.return_value='0'
        now=time.time()
        def obs(gemini, third, at=now):
            return Observation(at,(
                Window('gemini-weekly',False,gemini,now+600),
                Window('gemini-5h',True,1,None),
                Window('3p-weekly',False,third,now+600),
                Window('3p-5h',True,1,None)), 'OBSERVED')
        ap=SimpleNamespace(store=store,_antigravity_quota=obs(.5,0))
        mission=dict(id='M-165',scope='LOCAL_AND_GIT',prompt=self.f.prompt)
        self.assertEqual(agy.preflight(ap,mission,'ENGINEERING'),'AGY_DISABLED')
        store.get_setting.return_value='1'
        self.assertIsNone(agy.preflight(ap,mission,'ENGINEERING'))
        ap._antigravity_quota=obs(0,.5)
        self.assertEqual(agy.preflight(ap,mission,'ENGINEERING'),'AGY_QUOTA_EXHAUSTED')
        ap._antigravity_quota=obs(.5,0,now-700)
        self.assertEqual(agy.preflight(ap,mission,'ENGINEERING'),'AGY_QUOTA_UNKNOWN')
        ap._antigravity_quota=obs(.5,0)
        self.f.resolver.return_value=None
        self.assertEqual(agy.preflight(ap,mission,'ENGINEERING'),agy.BLOCKER)
        self.assertEqual(self.f.launches,0)

    def test_protected_git_metadata_change_not_success(self):
        self.f.scenario='gitmeta'
        job=self.f.job()
        r=agy.run_host(job,threading.Event())
        self.assertEqual((r.status,r.effect,r.fallback_safe),('UNCERTAIN','UNKNOWN',False))
        self.assertEqual(r.evidence['native_reason'],'AGY_NATIVE_EXIT_OBSERVED')
        self.assertEqual((self.f.workspace(job)/'.git/HEAD').read_bytes(),b'ref: refs/heads/main\n')
        self.assertEqual((self.f.workspace(job)/'sample.py').read_bytes(),GOOD)
        self.assertEqual(r.evidence['final'],[])

    def test_claimed_incomplete_never_launches(self):
        job=self.f.job()
        self.assertTrue(self.f.journal(job).claim(dict(host.identity(job),
                         executor='ANTIGRAVITY',job_sha256=host.job_hash(job))))
        r=agy.run_host(job,threading.Event())
        self.assertEqual((r.status,r.effect,r.fallback_safe),('UNCERTAIN','UNKNOWN',False))
        self.assertEqual(self.f.launches,0)

    def test_stop_pause_retains_partial_effects(self):
        self.f.scenario='stop'
        for name in ('STOP','PAUSE'):
            with self.subTest(name=name):
                job=self.f.job('M-165-'+name)
                stop=threading.Event()
                def wait_edit():
                    path=self.f.workspace(job)/'sample.py'
                    end=time.monotonic()+15
                    while time.monotonic()<end:
                        if path.is_file() and path.read_bytes()==GOOD:
                            break
                        time.sleep(.025)
                    stop.set()
                thread=threading.Thread(target=wait_edit,daemon=True); thread.start()
                r=agy.run_host(job,stop); thread.join(16)
                self.assertEqual((r.status,r.effect,r.fallback_safe),('UNCERTAIN','UNKNOWN',False),r)
                self.assertEqual(r.reason_code,'STOP_OR_PAUSE')
                self.assertEqual(r.evidence['session_id'],'fixture-session')
                self.assertEqual((self.f.workspace(job)/'sample.py').read_bytes(),GOOD)
                self.assertEqual(agy.run_host(job,threading.Event()).evidence['recovery'],'PARTIAL')
        self.assertEqual(self.f.launches,2)


if __name__=='__main__':
    unittest.main()
