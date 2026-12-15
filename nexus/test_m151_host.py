"""M151 actual host composition on disposable local Git; no live provider."""
import base64
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import patch, MagicMock

import test_m149_runtime as fixture
from nexus_opencode_host import execute_host, mandate, HostBlocked, MARKER


@unittest.skipUnless(os.name=="posix","POSIX fixture")
class HostTests(unittest.TestCase):
    git=fixture.RuntimeTests.git

    def setUp(self):
        fixture.RuntimeTests.setUp(self)
        self.cli.write_text("#!/bin/sh\nprintf 'fixture\\n'\n")
        self.cli.chmod(0o700)
        policy=self.root/"policy"
        policy.write_text("#!/bin/sh\nexit 0\n")
        policy.chmod(0o700)
        key=self.root/"key"
        key.write_text("fixture-key")
        key.chmod(0o600)
        self.obs=self.root/"provider.json"
        self.observation=dict(repo="IoanNatanael/nazera",model=self.model,
            free_only=True,authenticated=True,model_verified=True,reachable=True,
            remaining=10,reserve=0,expires=time.time()+180,cooldown_until=0)
        self.obs.write_text(json.dumps(self.observation))
        self.config_path=self.root/"host.json"
        self.raw=dict(repo="IoanNatanael/nazera",standing_project_authority=True,
            free_only=True,mirror=str(self.remote),workspace_root=str(self.workspaces),
            evidence_root=str(self.evidence),budget_db=str(self.db),
            cli=str(self.cli),cli_sha256=hashlib.sha256(self.cli.read_bytes()).hexdigest(),
            cli_version="fixture",policy_program=str(policy),
            policy_sha256=hashlib.sha256(policy.read_bytes()).hexdigest(),
            provider_observation=str(self.obs),gemini_key_file=str(key),
            stop_file=str(self.root/"STOP"),pause_file=str(self.root/"PAUSE"),
            model=self.model,max_calls=1,authority_expires=time.time()+180,
            work_branch_prefixes=["candidate/"],source_refs=["*"])
        self.config_path.write_text(json.dumps(self.raw))

    def job(self,n=1,**overrides):
        spec=dict(source_ref="feature/example",source_commit=self.base,source_path="value.py",
                  work_branch=self.branch,tests=[[sys.executable,"-B","-c","from value import value; assert value == 3"]])
        spec.update(overrides)
        return dict(mission_id=f"M-{n}",attempt_id=f"M-{n}-ATT-1",scope="LOCAL_AND_GIT",
                    prompt=MARKER+" "+json.dumps(spec)+"\nEdit and test.",deadline=time.time()+60,
                    model="default",mode="ENGINEERING")

    def test_native_host_local_and_saved_attempt(self):
        job=self.job()
        result=execute_host(job,str(self.config_path),self.cancel)
        self.assertEqual((result.status,result.effect),("SUCCESS","CONFIRMED"),result)
        self.assertEqual(result.evidence["source"]["requested_file"]["path"],"value.py")
        self.assertEqual(result.evidence["tests"],{"baseline":[1],"final":[0]})
        work=Path(result.evidence["workspace_path"])
        self.assertEqual(self.git(work,"rev-parse","HEAD"),self.base)
        self.assertNotIn(self.branch,self.git(self.remote,"show-ref"))
        self.assertTrue(Path(result.evidence["evidence_path"],"events.jsonl").is_file())
        again=execute_host(job,str(self.config_path),self.cancel)
        self.assertEqual(again.status,"SUCCESS",again)
        self.assertEqual(self.launch.call_count,1)
        self.assertEqual(self.opener.open.call_count,1)
        changed=dict(job,prompt=job["prompt"]+"\nDifferent mandate")
        conflict=execute_host(changed,str(self.config_path),self.cancel)
        self.assertEqual((conflict.status,conflict.effect,conflict.fallback_safe),
                         ("UNCERTAIN","UNKNOWN",False))
        self.assertEqual(self.launch.call_count,1)

    def test_free_only_cooldown_stop_and_protected_delivery(self):
        self.observation["cooldown_until"]=time.time()+30
        self.obs.write_text(json.dumps(self.observation))
        result=execute_host(self.job(),str(self.config_path),self.cancel)
        self.assertEqual((result.reason_code,result.fallback_safe),("QUOTA_COOLDOWN",True))
        self.observation.update(cooldown_until=0,free_only=False)
        self.obs.write_text(json.dumps(self.observation))
        result=execute_host(self.job(2),str(self.config_path),self.cancel)
        self.assertEqual((result.reason_code,result.fallback_safe),("FREE_ONLY_UNVERIFIED",False))
        self.observation["free_only"]=True
        self.obs.write_text(json.dumps(self.observation))
        result=execute_host(self.job(3,delivery="GIT",work_branch="main"),str(self.config_path),self.cancel)
        self.assertEqual(result.reason_code,"COORDINATOR_SOURCE_CONTRACT_INVALID")
        result=execute_host(self.job(4,delivery="GIT"),str(self.config_path),self.cancel)
        self.assertEqual(result.reason_code,"GIT_DELIVERY_NOT_AUTHORIZED")
        (self.root/"PAUSE").touch()
        result=execute_host(self.job(5),str(self.config_path),self.cancel)
        self.assertEqual(result.status,"CANCELLED")
        self.launch.assert_not_called()
        self.opener.open.assert_not_called()

    def test_text_without_tools_and_shared_quota(self):
        response=MagicMock()
        response.status=200
        response.read1.side_effect=[b'data: {"choices":[{"delta":{"content":"fixture answer"}}]}\n\ndata: [DONE]\n\n',b""]
        self.opener.open.return_value.__enter__.return_value=response
        job=dict(mission_id="M-TEXT",attempt_id="M-TEXT-ATT-1",scope="REVIEW",
                 prompt="Explain feedback.",deadline=time.time()+60,mode="TEXT",model="default")
        result=execute_host(job,str(self.config_path),self.cancel)
        self.assertEqual(result.status,"SUCCESS",result)
        self.assertEqual(result.evidence["text"],"fixture answer")
        self.assertFalse(result.evidence["engineering_executed"])
        req=self.opener.open.call_args.args[0]
        self.assertNotIn("tools",json.loads(req.data))
        self.launch.assert_not_called()
        self.assertEqual(execute_host(job,str(self.config_path),self.cancel).status,"SUCCESS")
        self.assertEqual(self.opener.open.call_count,1)


class MandateTests(unittest.TestCase):
    def test_label_and_json_contract(self):
        m=dict(id="M-1",scope="LOCAL_AND_GIT",prompt="**Ramura sursă:** "+chr(96)+"main"+chr(96)+"\nFișier sursă: nexus/code.py")
        spec=mandate(m)
        self.assertEqual((spec["source_ref"],spec["source_path"],spec["delivery"]),
                         ("main","nexus/code.py","LOCAL"))
        for raw in ('{"source_ref":"main","delivery":"GIT"}',
                    '{"source_ref":"main","source_ref":"other"}',
                    '{"source_ref":"main","source_path":"../key"}'):
            with self.assertRaises(HostBlocked):
                mandate(dict(m,prompt=MARKER+" "+raw))


if __name__=="__main__":
    unittest.main()
