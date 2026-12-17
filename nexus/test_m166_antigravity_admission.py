"""Read-only admission facts; no provider, production data or config changes."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from nexus_antigravity_admission import inspect_config, inspect_native, MODEL
from nexus_antigravity_quota import Observation, Window, VERSION
from nexus_antigravity_native import run_windows


class AdmissionFactsTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.home=self.root/'home'; self.home.mkdir()
        self.data=self.root/'data'; self.data.mkdir()
        self.mirror=self.root/'mirror'; self.mirror.mkdir()
        self.work=self.root/'work'; self.work.mkdir()
        self.ev=self.data/'orchestrator-data'/'engineering-evidence'; self.ev.mkdir(parents=True)
        self.cfg=self.home/'standing.json'
        self.exe=self.home/'agy.exe'; self.exe.write_bytes(b'fixture executable not run')
        self.now=time.time()
        self.raw=dict(repo='IoanNatanael/nazera',standing_project_authority=True,
                      project_export_authorized=True,free_only=True,authority_expires=self.now+3600,
                      mirror=str(self.mirror),workspace_root=str(self.work),evidence_root=str(self.ev),
                      stop_file=str(self.root/'STOP'),pause_file=str(self.root/'PAUSE'),
                      source_refs=['main'],work_branch_prefixes=['candidate/'])
        self.cfg.write_text(json.dumps(self.raw))
        self.env=dict(USERPROFILE=str(self.home),HOME=str(self.home),
                      NEXUS_USER_DATA_DIR=str(self.data),NEXUS_OPENCODE_PROJECT_CONFIG=str(self.cfg),
                      NEXUS_AGY_QUOTA_EXE=str(self.exe),NEXUS_AGY_QUOTA_VERSION=VERSION,
                      NEXUS_AGY_QUOTA_SHA256=hashlib.sha256(self.exe.read_bytes()).hexdigest())
        pin=patch('nexus_antigravity_admission.PILOT_EXE_SHA256',self.env['NEXUS_AGY_QUOTA_SHA256'])
        pin.start(); self.addCleanup(pin.stop)
        self.spec=dict(delivery='LOCAL',source_ref='main',source_commit='a'*40,
                       work_branch='candidate/fixture',tests=[['python','-V']],refresh_source=False)
        self.settings=self.home/'.gemini'/'antigravity-cli'/'settings.json'
        self.settings.parent.mkdir(parents=True)
        self.quota=Observation(self.now,(
            Window('gemini-weekly',False,1,self.now+3600),
            Window('gemini-5h',False,1,self.now+600),
            Window('3p-weekly',False,0,self.now+3600),
            Window('3p-5h',True,1,None)), 'OBSERVED')

    def check(self,**kwargs):
        return inspect_config(self.env,self.home,spec=self.spec,now=self.now,
                              quota=kwargs.pop('quota',self.quota),**kwargs)[0]

    def test_existing_config_identity_scope_and_quota_not_authority(self):
        checks=self.check()
        self.assertEqual(checks['standing_config'],'READ')
        self.assertEqual(checks['standing_authority'],'CONFIG_PRESENT_NOT_NATIVE_GRANT')
        self.assertEqual(checks['mandate_scope'],'MATCH')
        self.assertEqual(checks['native_roots'],'MATCH_NOT_PROTECTED')
        self.assertEqual(checks['cli_identity'],'HASH_MATCH')
        self.assertEqual(checks['quota'],'POSITIVE_BALANCE')
        self.assertEqual(checks['selected_model'],MODEL)
        self.assertEqual(checks['cli_settings'],'SPARSE_OR_MISSING_NOT_PROOF')
        self.assertEqual(checks['admission'],'BLOCKED')
        self.assertEqual(checks['recovery_root'],'UNTRUSTED_WITH_SHARED_HOST_TOKEN')

    def test_identity_change_and_profile_mismatch(self):
        self.env['NEXUS_AGY_QUOTA_SHA256']='a'*64
        self.assertEqual(self.check()['cli_identity'],'UNVERIFIED')
        self.env['NEXUS_AGY_QUOTA_SHA256']=hashlib.sha256(self.exe.read_bytes()).hexdigest()
        self.exe.write_bytes(b'changed')
        self.assertEqual(self.check()['cli_identity'],'UNVERIFIED')
        self.env['HOME']=str(self.root)
        self.assertEqual(self.check()['profile_path'],'UNVERIFIED')
        self.assertEqual(self.check()['standing_config'],'NATIVE_CONFIG_UNAVAILABLE')

    def test_paid_route_and_no_secret_output(self):
        secret='fixture-secret-never-print'
        self.env['GEMINI_API_KEY']=secret
        self.assertEqual(self.check()['paid_env'],'SEPARATED_FOR_CHILD')
        self.env['AGY_ADC_AUTH']=secret
        self.settings.write_text(json.dumps(dict(useG1Credits=True,modelProvider='gemini')))
        checks=self.check()
        self.assertEqual(checks['paid_env'],'PRESENT')
        self.assertEqual(checks['cli_settings'],'PAID_OR_ALTERNATE_ROUTE')
        self.assertNotIn(secret,json.dumps(checks))
        self.assertEqual(checks['admission'],'BLOCKED')

    def test_authority_expiry_and_stale_quota(self):
        self.raw['authority_expires']=self.now-1
        self.cfg.write_text(json.dumps(self.raw))
        checks=self.check(quota=Observation(self.now-700,self.quota.windows,'OBSERVED'))
        self.assertEqual(checks['standing_authority'],'EXPIRED_OR_INVALID')
        self.assertEqual(checks['quota'],'UNKNOWN')
        self.assertEqual(checks['admission'],'BLOCKED')

    def test_root_mismatch_and_stop(self):
        (self.root/'STOP').touch()
        self.assertEqual(self.check()['external_stop_pause'],'ACTIVE')
        self.raw['evidence_root']=str(self.work)
        self.cfg.write_text(json.dumps(self.raw))
        self.assertEqual(self.check()['native_roots'],'UNVERIFIED')
        self.assertEqual(self.check()['recovery_root'],'UNTRUSTED_WITH_SHARED_HOST_TOKEN')

    def test_malformed_config_and_explicit_scope_denial(self):
        self.spec['work_branch']='main'
        self.assertEqual(self.check()['mandate_scope'],'DENIED')
        self.cfg.write_text('{"repo":"x","repo":"y"}')
        self.assertEqual(self.check()['standing_config'],'NATIVE_CONFIG_UNAVAILABLE')


@unittest.skipUnless(os.name=='nt','requires real Windows Job Object')
class NativeBoundaryCanary(unittest.TestCase):
    def test_current_launcher_is_not_a_filesystem_boundary(self):
        # Deliberately only disposable files, not any real profile/credential.
        # PASS means the limitation is reproduced, NOT that isolation passes.
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            work=root/'work'; work.mkdir()
            outside=root/'host-canary'; outside.write_bytes(b'fixture')
            code=("from pathlib import Path; p=Path("+repr(str(outside))+"); "
                  "assert p.read_bytes()==b'fixture'; p.write_bytes(b'changed')")
            env={k:v for k,v in os.environ.items() if k.upper() in
                 ('SYSTEMROOT','WINDIR','TEMP','TMP','PATH')}
            r=run_windows([sys.executable,'-I','-B','-c',code],workspace=work,
                          env=env,deadline=time.time()+20,cancel=threading.Event())
            self.assertTrue(r.started and r.tree_stopped)
            self.assertEqual(r.exit_code,0)
            self.assertEqual(outside.read_bytes(),b'changed')


if __name__=='__main__':
    unittest.main()
