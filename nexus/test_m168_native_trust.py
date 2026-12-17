"""M168 real resolver/host binding exercised with synthetic CLI metadata.

Real disposable Git, independent file oracle, real Python child processes.
Only installed AGY, provider metadata, and the platform check on Linux are
substituted; no live account, provider, production data or config changes.
"""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import nexus_antigravity_admission as admission
import nexus_antigravity_executor as agy
import nexus_antigravity_host as host
from nexus_antigravity_native import NativeObservation, headless_argv
from nexus_antigravity_quota import Observation, Window
from test_m165_antigravity_host import Fixture, GOOD, BAD, local_fake_runner


class NativeTrustTests(unittest.TestCase):
    def setUp(self):
        f=self.f=Fixture(self)
        # Reuse synthetic repo/oracle, not M165's mocked authority/recovery root.
        f.stack.close()
        self.env=dict(f.env)
        self.data=f.root/'native-data'
        f.evidence=self.data/'orchestrator-data'/'engineering-evidence'
        f.evidence.mkdir(parents=True)
        for k in ('APPDATA','LOCALAPPDATA'):
            p=f.home/k; p.mkdir()
            self.env[k]=str(p)
        self.env.setdefault('SYSTEMROOT',str(f.home))
        self.exe=f.home/'agy.exe'; self.exe.write_bytes(b'fake CLI never executed')
        if os.name=='nt':
            # cmd\git.exe can be hard-linked; use the installed single-link binary.
            git=f.git_exe.parents[1]/'bin'/'git.exe'
            if not git.is_file() or git.stat().st_nlink!=1:
                raise RuntimeError('single-link Windows Git executable required')
        else:
            git=f.root/'git.exe'
            shutil.copy2(f.git_exe,git)
        self.config=f.home/'native.json'
        self.env.update(NEXUS_USER_DATA_DIR=str(self.data),
                        NEXUS_AGY_NATIVE_CONFIG=str(self.config),
                        NEXUS_AGY_QUOTA_EXE=str(self.exe),
                        NEXUS_AGY_QUOTA_VERSION='1.5.32',
                        NEXUS_AGY_QUOTA_SHA256=self.sha(self.exe.read_bytes()),
                        GITHUB_TOKEN='fixture-must-not-forward')
        self.outputs={
            ('login','--status'):b'Signed in with personal fixture account',
            ('models',):b'gemini-4-hydrogen-low\nother-model',
            ('plugin','list'):b'reviewed fixture plugins',
            ('mcp','list'):b'no fixture servers',
        }
        self.raw=dict(repo='IoanNatanael/nazera',standing_project_authority=True,
                      policy_mode='STANDING_LOCAL_V1',project_export_authorized=True,
                      free_only=True,native_trust=admission.TRUST,account_mode=admission.ACCOUNT,
                      useG1Credits=False,model=admission.MODEL,effort='low',
                      profile=str(f.home),mirror=str(f.mirror),workspace_root=str(f.work),
                      evidence_root=str(f.evidence),git_exe=str(git),
                      git_sha256=self.sha(git.read_bytes()),
                      stop_file=str(f.root/'STOP'),pause_file=str(f.root/'PAUSE'),
                      authority_expires=time.time()+180,source_refs=['main'],
                      work_branch_prefixes=['candidate/'],
                      login_sha256=self.sha(self.outputs[('login','--status')]),
                      plugins_sha256=self.sha(self.outputs[('plugin','list')]),
                      mcp_sha256=self.sha(self.outputs[('mcp','list')]))
        self.write()
        self.settings=f.home/'.gemini'/'antigravity-cli'/'settings.json'
        self.settings.parent.mkdir(parents=True)
        self.balance=1
        self.bad_usage=False
        self.probes=[]
        self.usage_reads=0
        self.stop_on_second=False
        self.change_quota_on_second=False
        self.cancel=threading.Event()
        self.stack=f.stack
        self.stack.enter_context(patch.dict(os.environ,self.env,clear=True))
        self.stack.enter_context(patch.object(Path,'home',return_value=f.home))
        self.stack.enter_context(patch.object(admission,'is_windows',return_value=True))
        self.stack.enter_context(patch.object(admission,'PILOT_EXE_SHA256',self.env['NEXUS_AGY_QUOTA_SHA256']))
        self.stack.enter_context(patch('nexus_antigravity_native.run_windows',side_effect=self.metadata_child))
        self.stack.enter_context(patch.object(host,'run_windows',side_effect=self.project_child))

    @staticmethod
    def sha(b):
        return hashlib.sha256(b).hexdigest()

    def write(self):
        self.config.write_text(json.dumps(self.raw),encoding='utf-8')

    def metadata_child(self,argv,*,workspace,env,deadline,cancel):
        self.assertEqual(Path(argv[0]),self.exe)
        self.assertEqual(Path(workspace),self.f.home)
        self.assertNotIn('GITHUB_TOKEN',env)
        self.assertNotIn('GEMINI_API_KEY',env)
        args=tuple(argv[1:])
        self.probes.append(args)
        if args==('usage','--json'):
            self.usage_reads+=1
            if self.stop_on_second and self.usage_reads==2:
                self.cancel.set()
            fraction=0 if self.change_quota_on_second and self.usage_reads==2 else self.balance
            reset=datetime.fromtimestamp(time.time()+600,timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
            groups=[]
            for family,value in [('gemini',fraction),('3p',0)]:
                groups.append(dict(buckets=[
                    dict(id=family+'-weekly',remaining_fraction=value,reset_time=reset),
                    dict(id=family+'-5h',remaining_fraction=1,disabled=True)]))
            raw=json.dumps(dict(status='SUCCESS',command=dict(name='usage',data=dict(groups=groups)))).encode()
            if self.bad_usage:
                raw=b'not a usage response'
        else:
            raw=self.outputs[args]
        return NativeObservation(True,0,raw,'AGY_NATIVE_EXIT_OBSERVED',True,0)

    def project_child(self,argv,*,workspace,env,deadline,cancel):
        self.assertNotIn('GITHUB_TOKEN',env)
        self.assertNotIn('GEMINI_API_KEY',env)
        if Path(argv[0])==self.exe:
            self.assertIn('--model',argv)
            self.assertEqual(argv[argv.index('--model')+1],admission.MODEL)
            settings=json.loads(argv[argv.index('--settings')+1])
            self.assertIs(settings['useG1Credits'],False)
            self.assertEqual(settings['modelProvider'],'')
            self.assertNotIn('--dangerously-skip-permissions',argv)
            self.assertIn('No elevation',argv[-1])
            argv=self.f.fake_argv()
        return local_fake_runner(argv,workspace=workspace,env=env,deadline=deadline,cancel=cancel)

    def job(self,mid='M-168'):
        return self.f.job(mid)

    def binding(self,job):
        return host.resolve_authority(job,host.spec_for(job),self.cancel)

    def test_real_binding_edit_test_recovery_after_expiry(self):
        job=self.job()
        r=agy.run_host(job,self.cancel)
        self.assertEqual((r.status,r.effect),('SUCCESS','CONFIRMED'),r)
        self.assertEqual((r.evidence['baseline'],r.evidence['final']),([1],[0]))
        self.assertEqual(r.evidence['integrity_scope'],'HOST_OBSERVED_SAME_USER')
        self.assertEqual((self.f.workspace(job)/'sample.py').read_bytes(),GOOD)
        self.assertEqual((self.f.source/'sample.py').read_bytes(),BAD)
        self.assertEqual(self.usage_reads,2)
        self.assertEqual(self.f.launches,1)
        self.raw['authority_expires']=time.time()-1; self.write()
        self.assertIsNone(self.binding(job))
        self.config.unlink()
        count=len(self.probes)
        again=agy.run_host(job,threading.Event())
        self.assertEqual(again.evidence['recovery'],'VERIFIED')
        self.assertEqual(len(self.probes),count)
        self.assertEqual(self.f.launches,1)
        self.assertEqual(agy.recover_host(dict(job,prompt=job['prompt']+' changed'),threading.Event()).effect,'UNKNOWN')
        (self.f.journal(job).path/'events.jsonl').write_bytes(b'tampered')
        self.assertEqual(agy.recover_host(job,threading.Event()).effect,'UNKNOWN')

    def test_paid_routes_refused_without_cli_probes(self):
        job=self.job()
        # OpenCode GEMINI_API_KEY in parent env is separated process-locally for AGY child env,
        # while non-OpenCode paid/ADC env vars are still refused.
        with patch.dict(os.environ,{'GEMINI_API_KEY':'opencode-key-preserved'}):
            auth=self.binding(job)
            self.assertIsNotNone(auth)
            self.assertNotIn('GEMINI_API_KEY',auth.env)
            self.assertEqual(os.environ.get('GEMINI_API_KEY'),'opencode-key-preserved')
        self.probes.clear()
        for key in ('AGY_ADC_AUTH','GOOGLE_APPLICATION_CREDENTIALS'):
            with self.subTest(key=key),patch.dict(os.environ,{key:'fixture-never-forward'}):
                self.assertIsNone(self.binding(job))
        for settings in ({'useG1Credits':True},{'modelProvider':'gemini'}):
            self.settings.write_text(json.dumps(settings))
            self.assertIsNone(self.binding(job))
        self.assertEqual(self.probes,[])
        self.assertEqual(self.f.launches,0)

    def test_unknown_version_and_hash_fail_closed(self):
        job=self.job()
        for bad_ver in ('1.5.31','1.5.33',''):
            with self.subTest(bad_ver=bad_ver),patch.dict(os.environ,{'NEXUS_AGY_QUOTA_VERSION':bad_ver}):
                self.assertIsNone(self.binding(job))
        with patch.dict(os.environ,{'NEXUS_AGY_QUOTA_SHA256':'0'*64}):
            self.assertIsNone(self.binding(job))

    def test_expired_scope_and_identity_denied(self):
        job=self.job()
        for field,value in [('authority_expires',time.time()-1),('free_only',False),
                            ('native_trust','unknown'),('account_mode','ADC'),
                            ('evidence_root',str(self.f.work)),('source_refs',['other'])]:
            with self.subTest(field=field):
                old=self.raw[field]; self.raw[field]=value; self.write()
                self.assertIsNone(self.binding(job))
                self.raw[field]=old; self.write()
        git=Path(self.raw['git_exe'])
        disposable_git=self.f.root/'git-negative.exe'
        shutil.copy2(git,disposable_git)
        hardlink=self.f.root/'git-hardlink.exe'
        os.link(disposable_git,hardlink)
        try:
            self.raw['git_exe']=str(hardlink)
            self.write()
            self.assertIsNone(self.binding(job))
        finally:
            hardlink.unlink()
            disposable_git.unlink()
            self.raw['git_exe']=str(git)
            self.write()
        self.exe.write_bytes(b'changed')
        self.assertIsNone(self.binding(job))
        self.assertEqual(self.probes,[])

    def test_unknown_exhausted_quota_and_account_plugin_drift(self):
        job=self.job()
        self.balance=0; self.assertIsNone(self.binding(job))
        self.balance=1; self.bad_usage=True; self.assertIsNone(self.binding(job))
        self.bad_usage=False
        for args in (('login','--status'),('plugin','list'),('mcp','list'),('models',)):
            old=self.outputs[args]; self.outputs[args]=b'changed'
            self.assertIsNone(self.binding(job))
            self.outputs[args]=old
        self.assertEqual(self.f.launches,0)

    def test_stop_and_quota_rechecked_after_baseline(self):
        job=self.job()
        self.change_quota_on_second=True
        r=agy.run_host(job,self.cancel)
        self.assertEqual((r.status,r.effect,r.fallback_safe),('UNCERTAIN','UNKNOWN',False),r)
        self.assertEqual(r.evidence['baseline'],[1])
        self.assertEqual(self.f.launches,0)
        self.usage_reads=0; self.change_quota_on_second=False; self.stop_on_second=True
        r=agy.run_host(self.job('M-168-STOP'),self.cancel)
        self.assertEqual((r.status,r.effect,r.reason_code),('UNCERTAIN','UNKNOWN','STOP_OR_PAUSE'),r)
        self.assertEqual(self.f.launches,0)

    def test_preflight_default_disabled_stale_and_exact_store(self):
        now=time.time()
        obs=Observation(now,(Window('gemini-weekly',False,1,now+600),
             Window('gemini-5h',True,1,None),Window('3p-weekly',False,0,now+600),
             Window('3p-5h',True,1,None)),'OBSERVED')
        store=Mock(); store.root=self.data/'orchestrator-data'
        store.get_setting.return_value='0'
        ap=SimpleNamespace(store=store,_antigravity_quota=obs)
        m=dict(id='M-168',scope='LOCAL_AND_GIT',prompt=self.f.prompt)
        self.assertEqual(agy.preflight(ap,m,'ENGINEERING'),'AGY_DISABLED')
        store.get_setting.return_value='1'
        self.assertIsNone(agy.preflight(ap,m,'ENGINEERING'))
        self.assertEqual(self.probes,[])
        store.root=self.f.root
        self.assertEqual(agy.preflight(ap,m,'ENGINEERING'),agy.BLOCKER)
        store.root=self.data/'orchestrator-data'
        ap._antigravity_quota=Observation(now-700,obs.windows,'OBSERVED')
        self.assertEqual(agy.preflight(ap,m,'ENGINEERING'),'AGY_QUOTA_UNKNOWN')
        ap._antigravity_quota=obs
        (self.f.root/'PAUSE').touch()
        self.assertEqual(agy.preflight(ap,m,'ENGINEERING'),agy.BLOCKER)
        self.assertEqual(self.f.launches,0)

    def test_quota_refresh_uses_same_profile_without_forwarding_tokens(self):
        store=Mock(); store.get_setting.return_value='1'
        ap=SimpleNamespace(store=store,independent_limits=True,quota={'codex':'unchanged'})
        with patch.object(agy,'read_usage',return_value=Observation(reason='fixture')) as read:
            agy.refresh_limits(ap)
            read.assert_called_once()
            args,kwargs=read.call_args
            self.assertEqual(args,(self.exe,))
            self.assertEqual(kwargs['cwd'],self.f.home)
            self.assertNotIn('GITHUB_TOKEN',kwargs['env'])
            self.assertNotIn('GEMINI_API_KEY',kwargs['env'])
            self.assertEqual(ap.quota,{'codex':'unchanged'})
        ap._next_antigravity_limits=0
        with patch.dict(os.environ,{'GEMINI_API_KEY':'opencode-key-preserved'}), patch.object(agy,'read_usage') as read:
            read.return_value=Observation(time.time(),(),'OBSERVED')
            agy.refresh_limits(ap)
            read.assert_called_once()
            self.assertNotIn('GEMINI_API_KEY',read.call_args.kwargs['env'])
            self.assertEqual(os.environ.get('GEMINI_API_KEY'),'opencode-key-preserved')
        ap._next_antigravity_limits=0
        with patch.dict(os.environ,{'AGY_ADC_AUTH':'fixture-adc'}), patch.object(agy,'read_usage') as read:
            agy.refresh_limits(ap)
            read.assert_not_called()
            self.assertEqual(ap._antigravity_quota.reason,'AGY_QUOTA_READ_FAILED')

    def test_cancel_before_admission_does_not_probe(self):
        self.cancel.set()
        r=agy.run_host(self.job(),self.cancel)
        self.assertEqual((r.status,r.effect,r.fallback_safe),('CANCELLED','NONE',False))
        self.assertEqual(self.probes,[])
        self.assertEqual(self.f.launches,0)


if __name__=='__main__':
    unittest.main()
