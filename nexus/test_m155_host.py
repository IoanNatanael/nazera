"""Minimal operational host; all Google responses/inference are simulated."""
from io import BytesIO
import json
from pathlib import Path
import subprocess
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import nexus_opencode_account as account
import nexus_opencode_policy as standing
from nexus_opencode_host import _digest, execute_host
from nexus_opencode_recovery import recover
from nexus_opencode_setup import configure, check
import test_m151_host as fixture


class OperationalHostTests(unittest.TestCase):
    git=fixture.HostTests.git
    job=fixture.HostTests.job

    def setUp(self):
        fixture.HostTests.setUp(self)
        self.gcloud=self.root/'gcloud'
        self.gcloud.write_text('#!/bin/sh\nexit 99\n')
        self.gcloud.chmod(0o700)
        self.new=self.root/'operational.json'
        self.read_token=self.root/'read-token'
        self.read_token.write_text('fixture-read-token')
        self.read_token.chmod(0o600)
        self.args=SimpleNamespace(config=str(self.new),data_root=None,reuse_config=str(self.config_path),
            cli=None,cli_sha256=None,policy=None,policy_sha256=_digest(Path(standing.__file__)),
            authority_expires=None,model=None,max_calls=None,mirror=None,init_mirror=False,
            budget_db=None,gemini_key_file=None,read_askpass=None,write_askpass=None,
            allow_create_branch=False,observation=None,approve_project_export=True,
            project_number='123456789',confirm_dedicated_unbilled_project=True,metadata_authorized=True,
            gcloud=str(self.gcloud),gcloud_sha256=_digest(self.gcloud),
            account_sha256=_digest(Path(account.__file__)),github_read_token_file=str(self.read_token))
        self.assertEqual(configure(self.args)['status'],'CONFIG_CREATED_NOT_QUALIFIED')
        self.raw=json.loads(self.new.read_text())
        self.billing={'projectId':'fixture-project','name':'projects/fixture-project/billingInfo',
                      'billingEnabled':False,'billingAccountName':''}
        self.parent='projects/123456789/locations/global'
        self.model_metadata={'name':'models/'+self.model,'supportedGenerationMethods':['generateContent']}
        def metadata(url, headers):
            if url.startswith('https://apikeys.googleapis.com/v2/keys:lookupKey?'):
                return {'parent':self.parent,'name':self.parent+'/keys/fixture'}
            if url=='https://cloudbilling.googleapis.com/v1/projects/123456789/billingInfo':
                return self.billing.copy()
            if url=='https://generativelanguage.googleapis.com/v1beta/models/'+self.model:
                return self.model_metadata.copy()
            self.fail('unexpected endpoint')
        p=patch.object(account,'_get',side_effect=metadata)
        self.metadata=p.start(); self.addCleanup(p.stop)
        p=patch.object(account,'_token',return_value='synthetic-oauth')
        self.token=p.start(); self.addCleanup(p.stop)

    def test_reuse_setup_and_two_local_jobs_recovery(self):
        old=json.loads(self.config_path.read_text())
        for field in ('mirror','workspace_root','evidence_root','budget_db','gemini_key_file','stop_file','pause_file'):
            self.assertEqual(self.raw[field],old[field])
        self.assertNotIn('provider_observation',self.raw)
        self.assertNotIn('policy_program',self.raw)
        self.assertFalse(self.raw['allow_git_delivery'])
        self.assertNotIn('write_askpass',self.raw)
        self.assertNotIn('fixture-read-token',self.new.read_text())
        helper=self.raw['read_askpass']
        username=subprocess.check_output([helper,"Username for 'https://github.com': "],text=True).strip()
        token=subprocess.check_output([helper,"Password for 'https://x-access-token@github.com': "],text=True).strip()
        self.assertEqual((username,token),('x-access-token','fixture-read-token'))
        self.assertNotEqual(subprocess.run([helper,"Password for 'https://other.invalid':"],capture_output=True).returncode,0)
        first=self.job(301)
        offline=check(str(self.new),first)
        self.assertEqual((offline['status'],offline['reason']),('OFFLINE_PREFLIGHT_PARTIAL','ACCOUNT_METADATA_NOT_RUN_OFFLINE'))
        self.metadata.assert_not_called(); self.token.assert_not_called()
        second=self.job(302,source_ref='main',source_commit=self.main)
        for job in (first,second):
            result=execute_host(job,str(self.new),self.cancel)
            self.assertEqual((result.status,result.effect),('SUCCESS','CONFIRMED'),result)
            self.assertEqual(result.evidence['tests'],{'baseline':[1],'final':[0]})
            self.assertEqual(result.evidence['quota_source'],'LOCAL_CAP_ONLY')
            self.assertEqual(result.evidence['availability_source'],'MODEL_METADATA_ONLY')
            self.assertFalse(result.evidence['remote_remaining_verified'])
            self.assertEqual(self.git(Path(result.evidence['workspace_path']),'rev-parse','HEAD'),
                             result.evidence['source']['source_commit'])
        self.assertNotIn(self.branch,self.git(self.remote,'show-ref'))
        self.assertEqual(self.launch.call_count,2)
        self.assertEqual(self.opener.open.call_count,2)
        count=self.metadata.call_count
        self.raw.update(authority_expires=0,metadata_authorized=False)
        self.new.write_text(json.dumps(self.raw))
        Path(self.raw['stop_file']).touch()
        restored=recover(first,str(self.new))
        self.assertEqual(restored.evidence['recovery'],'VERIFIED')
        self.assertEqual(self.metadata.call_count,count)
        self.assertEqual(self.launch.call_count,2)
        self.assertEqual(execute_host(first,str(self.new),threading.Event()).status,'SUCCESS')
        self.assertEqual(self.launch.call_count,2)

    def test_paid_unknown_and_scope_denied_without_inference(self):
        self.billing.update(billingEnabled=True,billingAccountName='billingAccounts/fixture')
        result=execute_host(self.job(310),str(self.new),self.cancel)
        self.assertEqual(result.reason_code,'BILLING_LINKED_OR_UNKNOWN')
        self.assertFalse(result.fallback_safe)
        self.billing.update(billingEnabled=False,billingAccountName='')
        self.parent='projects/987654321/locations/global'
        result=execute_host(self.job(311),str(self.new),self.cancel)
        self.assertEqual(result.reason_code,'KEY_PROJECT_MISMATCH')
        self.parent='projects/123456789/locations/global'
        self.model_metadata['supportedGenerationMethods']=[]
        result=execute_host(self.job(312),str(self.new),self.cancel)
        self.assertEqual(result.reason_code,'MODEL_METADATA_UNVERIFIED')
        self.raw['metadata_authorized']=False
        self.new.write_text(json.dumps(self.raw))
        self.assertEqual(execute_host(self.job(313),str(self.new),self.cancel).reason_code,'ACCOUNT_METADATA_NOT_AUTHORIZED')
        self.assertEqual(execute_host(self.job(314,delivery='GIT'),str(self.new),self.cancel).reason_code,'GIT_DELIVERY_REQUIRES_SCOPED_BROKER')
        self.raw['project_export_authorized']=False
        self.new.write_text(json.dumps(self.raw))
        self.assertEqual(execute_host(self.job(315),str(self.new),self.cancel).reason_code,'PROJECT_POLICY_DENIED')
        Path(self.raw['stop_file']).touch()
        self.assertEqual(execute_host(self.job(316),str(self.new),self.cancel).status,'CANCELLED')
        self.launch.assert_not_called(); self.opener.open.assert_not_called()

    def test_billing_revoked_between_preflight_and_send(self):
        base=self.metadata.side_effect
        billing_checks=0
        def changed(url, headers):
            nonlocal billing_checks
            value=base(url,headers)
            if 'cloudbilling.googleapis.com' in url:
                billing_checks+=1
                if billing_checks>=2:
                    value.update(billingEnabled=True,billingAccountName='billingAccounts/fixture')
            return value
        self.metadata.side_effect=changed
        result=execute_host(self.job(319),str(self.new),self.cancel)
        self.assertEqual(result.reason_code,'FREE_OR_QUOTA_UNVERIFIED_AFTER_RESERVATION')
        self.assertEqual(result.effect,'UNKNOWN')
        self.opener.open.assert_not_called()
        self.assertGreaterEqual(billing_checks,2)

    def test_history_secret_blocks_clone_before_model(self):
        secret=self.src/'old.txt'
        secret.write_bytes(b'AIza'+b'X'*35)
        self.git(self.src,'add','old.txt'); self.git(self.src,'commit','-m','synthetic credential history')
        secret.unlink(); self.git(self.src,'add','-u'); self.git(self.src,'commit','-m','remove synthetic credential')
        pin=self.git(self.src,'rev-parse','HEAD')
        self.git(self.src,'push',str(self.remote),'feature/example')
        result=execute_host(self.job(320,source_commit=pin),str(self.new),self.cancel)
        self.assertEqual((result.status,result.effect),('BLOCKED','NONE'),result)
        self.launch.assert_not_called(); self.opener.open.assert_not_called()

    def test_actual_429_evidence_cooldown_shared_ledger(self):
        self.opener.open.side_effect=HTTPError('https://fixture.invalid',429,'fixture',{'Retry-After':'90'},BytesIO(b'rate limit'))
        result=execute_host(self.job(330),str(self.new),self.cancel)
        self.assertEqual(result.effect,'UNKNOWN',result)
        self.assertFalse(result.fallback_safe)
        second=execute_host(self.job(331),str(self.new),self.cancel)
        self.assertEqual((second.reason_code,second.effect,second.fallback_safe),('QUOTA_COOLDOWN','NONE',True))
        self.assertEqual(self.opener.open.call_count,1)


if __name__=='__main__':
    unittest.main()
