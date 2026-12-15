"""Offline practical pilot; real Git/test processes, fake namespace/provider."""
import json
import os
from pathlib import Path
import threading
import subprocess
import sys
import time
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from nexus_opencode_host import execute_host, recover_host
from nexus_opencode_recovery import recover
from nexus_opencode_setup import check, configure
import test_m151_host as fixture


class PracticalTests(unittest.TestCase):
    setUp=fixture.HostTests.setUp
    git=fixture.HostTests.git
    job=fixture.HostTests.job

    def test_two_independent_jobs_and_restart_with_expired_provider(self):
        # Host-only fixture: Codex is not invoked here. Actual router cooldown
        # is covered by the separate shared integration suite, not this test.
        first=self.job(101)
        second=self.job(102,source_ref='main',source_commit=self.main)
        for job in (first,second):
            result=execute_host(job,str(self.config_path),self.cancel)
            self.assertEqual((result.status,result.effect),('SUCCESS','CONFIRMED'),result)
            self.assertEqual(result.evidence['tests'],{'baseline':[1],'final':[0]})
            work=Path(result.evidence['workspace_path'])
            self.assertEqual((work/'value.py').read_text(),'value = 3\n')
            self.assertNotIn(self.branch,self.git(self.remote,'show-ref'))
        self.observation['expires']=0
        self.obs.write_text(json.dumps(self.observation))
        self.raw['authority_expires']=0
        self.raw['max_calls']=17
        self.config_path.write_text(json.dumps(self.raw))
        (self.root/'STOP').touch()
        with patch.dict(os.environ,{'NEXUS_OPENCODE_PROJECT_CONFIG':str(self.config_path)}):
            saved=recover_host(first,threading.Event())
        self.assertEqual(saved.status,'SUCCESS',saved)
        self.assertEqual(saved.evidence['recovery'],'VERIFIED')
        self.assertFalse(saved.fallback_safe)
        self.assertEqual(self.launch.call_count,2)
        self.assertEqual(self.opener.open.call_count,2)
        # Actual subprocess entry protocol, on Linux (not Windows WSL).
        reply=subprocess.run([sys.executable,'-B',str(Path(__file__).with_name('nexus_opencode_host.py')),
            '--recover',str(self.config_path)],input=json.dumps(first)+'\n',text=True,
            capture_output=True,timeout=10,check=True)
        self.assertEqual(json.loads(reply.stdout)['evidence']['recovery'],'VERIFIED')
        duplicate=execute_host(first,str(self.config_path),self.cancel)
        self.assertEqual(duplicate.evidence['recovery'],'VERIFIED')
        self.assertEqual(self.launch.call_count,2)
        mismatch=recover(dict(first,prompt=first['prompt']+' changed'),str(self.config_path))
        self.assertEqual(mismatch.reason_code,'RECOVERY_IDENTITY_CONFLICT')
        self.assertEqual(recover(self.job(999),str(self.config_path)).reason_code,'RECOVERY_ATTEMPT_NOT_FOUND')

    def test_corrupted_or_incomplete_journal_never_replayed(self):
        job=self.job(103)
        result=execute_host(job,str(self.config_path),self.cancel)
        self.assertEqual(result.status,'SUCCESS',result)
        journal=Path(result.evidence['evidence_path'])
        final=journal/'final.json'
        original=final.read_bytes()
        seal=journal/'final.seal.json'
        original_seal=seal.read_bytes()
        seal.unlink()
        self.assertEqual(recover(job,str(self.config_path)).reason_code,'RECOVERY_LEGACY_UNSEALED')
        seal.write_bytes(original_seal)
        seal.chmod(0o600)
        final.write_bytes(original+b' ')
        self.assertEqual(recover(job,str(self.config_path)).reason_code,'RECOVERY_FINAL_HASH_MISMATCH')
        final.write_bytes(original)
        events=journal/'events.jsonl'
        events.unlink()
        self.assertEqual(recover(job,str(self.config_path)).reason_code,'RECOVERY_EVENT_HASH_MISMATCH')
        final.unlink()
        self.assertEqual(recover(job,str(self.config_path)).reason_code,'RECOVERY_ATTEMPT_INCOMPLETE')
        self.assertEqual(self.launch.call_count,1)

    def test_setup_check_without_network_or_write_credentials(self):
        args=SimpleNamespace(config=str(self.root/'new.json'),data_root=str(self.root/'data'),
            cli=str(self.cli),policy=self.raw['policy_program'],cli_sha256=self.raw['cli_sha256'],
            policy_sha256=self.raw['policy_sha256'],authority_expires=time.time()+180,
            mirror=str(self.remote),init_mirror=False,budget_db=str(self.db),observation=str(self.obs),
            model=self.model,max_calls=1,gemini_key_file=self.raw['gemini_key_file'],read_askpass=None,
            write_askpass=None,allow_create_branch=False)
        self.assertEqual(configure(args)['status'],'CONFIG_CREATED_NOT_QUALIFIED')
        raw=json.loads(Path(args.config).read_text())
        self.assertFalse(raw['allow_git_delivery'])
        self.assertNotIn('write_askpass',raw)
        self.assertEqual(check(args.config,self.job())['status'],'OFFLINE_PREFLIGHT_PASS')
        self.assertEqual(check(args.config,self.job(refresh_source=True))['reason'],'SOURCE_REFRESH_NOT_AUTHORIZED')
        self.assertEqual(check(str(self.root/'missing'),self.job())['reason'],'PROJECT_HOST_CONFIG_MISSING')
        self.observation['expires']=0
        self.obs.write_text(json.dumps(self.observation))
        self.assertEqual(check(args.config,self.job())['reason'],'READINESS_UNKNOWN')
        Path(raw['stop_file']).touch()
        self.assertEqual(check(args.config,self.job())['reason'],'STOP_OR_PAUSE')
        Path(raw['stop_file']).unlink()
        raw['authority_expires']=0
        Path(args.config).write_text(json.dumps(raw))
        self.assertEqual(check(args.config,self.job())['reason'],'PROJECT_AUTHORITY_OR_DEADLINE_EXPIRED')
        self.launch.assert_not_called()
        self.opener.open.assert_not_called()


if __name__=='__main__':
    unittest.main()
