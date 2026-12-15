"""M154 actual host/controller recovery integration; local Git, fake provider/namespace.

No fake recover_host export, no fake journal, no external model or Git service.
"""
import json
import os
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import Mock, patch

import test_m151_host as fixture
from test_m153_pilot import SOURCE, BLOB, ORIGINAL, CHECK
from nexus_engineering import job_digest
from nexus_operational_directives import apply, quiet
from nexus_governance import sha256_text
from nexus_opencode_host import execute_host
from nexus_orchestrator import AutopilotController, OrchestratorStore

ORIGIN = 'https://chatgpt.com/c/fixture-coordinator'


@unittest.skipUnless(os.name == 'posix', 'native POSIX host journal fixture')
class HostCoreTests(unittest.TestCase):
    git = fixture.HostTests.git
    job = fixture.HostTests.job

    def setUp(self):
        fixture.HostTests.setUp(self)
        self.store = OrchestratorStore(self.root/'orchestrator')
        self.addCleanup(lambda: self.store.close())
        self.codex = Mock(side_effect=AssertionError('unexpected Codex'))
        self.ornith = Mock(side_effect=AssertionError('unexpected Ornith'))
        patcher = patch.dict(os.environ, {'NEXUS_OPENCODE_PROJECT_CONFIG':str(self.config_path)})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.controller()

    def controller(self):
        self.ap = AutopilotController(self.store, codex_runner=self.codex,
                                      local_agent_runner=self.ornith, background=False)
        self.ap.enabled = True
        self.ap.independent_limits = True
        self.ap.codex_blocked_until = time.time()+3600
        self.store.set_setting('codex_workspace',str(self.root))
        self.store.set_setting('aml_enabled','0')

    def add(self,job,agent):
        self.store.add_missions([dict(id=job['mission_id'], agent=agent,
            scope=job['scope'],prompt=job['prompt'])],auto_approve=True)

    def interrupted(self):
        job=self.job(154)
        self.add(job,'OPENCODE')
        aid=self.store.mark_dispatched(job['mission_id'],actual_executor='OPENCODE')
        self.assertEqual(aid,job['attempt_id'])
        self.store.set_setting('engineering_job:'+aid,json.dumps(job))
        self.store.set_setting('engineering_job_digest:'+aid,job_digest(job))
        # Actual host finishes, but the core crashes before it saves the result.
        result=execute_host(job,str(self.config_path),self.cancel)
        self.assertEqual((result.status,result.effect),('SUCCESS','CONFIRMED'),result)
        self.assertEqual(result.evidence['tests'],{'baseline':[1],'final':[0]})
        self.assertIsNone(self.store.get_setting('engineering_result:'+aid))
        self.store.close()
        self.store=OrchestratorStore(self.root/'orchestrator')
        self.store.recover_after_restart()
        self.controller()
        self.assertEqual(self.store.get(job['mission_id'])['state'],'UNCERTAIN')
        return job,result

    def test_sealed_journal_restart_expired_authority_quiet_report_once(self):
        job,original=self.interrupted()
        mid,aid=job['mission_id'],job['attempt_id']
        # Historical read must work after provider/authority expiry and STOP
        # on the execution host, without any further provider or executor call.
        self.observation['expires']=0
        self.obs.write_text(json.dumps(self.observation))
        self.raw['authority_expires']=0
        self.config_path.write_text(json.dumps(self.raw))
        (self.root/'STOP').touch()
        txt='Nu transmite nimic până când nu ai un raport gata.'
        with self.store._lock,self.store.db:
            apply(self.store,txt,sha256_text(txt),ORIGIN,time.time())
        self.assertTrue(quiet(self.store))
        with patch('nexus_opencode_host.run_host',side_effect=AssertionError('no replay')) as execute:
            self.assertEqual(self.ap.recover_saved_engineering(now=100),1)
            row=self.store.get(mid)
            self.assertEqual((row['state'],row['attempt_id'],row['attempts']),('RESULT_READY',aid,1))
            self.assertIn('"recovery": "VERIFIED"',row['response'])
            self.assertIn(original.evidence['attempt_key'],row['response'])
            self.assertEqual(self.ap.recover_saved_engineering(now=161),0)
            self.assertEqual(self.store.get(mid)['updated'],row['updated'])
            self.ap.step_once()
            rep=self.ap.pending_report
            self.assertEqual(rep['mission_ids'],[mid])
            self.assertIn('VERIFIED',rep['text'])
            self.assertTrue(self.store.claim_send_intent(rep['id'],ORIGIN,report=rep))
            self.assertFalse(self.store.claim_send_intent(rep['id'],ORIGIN,report=rep))
            self.store.set_setting('report_reply:'+rep['id'],'fixture receipt')
            self.assertTrue(self.ap.ack_report(rep['id']))
            self.assertFalse(quiet(self.store))
            self.assertEqual(self.store.get(mid)['state'],'REPORTED')
            execute.assert_not_called()
        self.assertEqual(self.launch.call_count,1)
        self.assertEqual(self.opener.open.call_count,1)
        self.codex.assert_not_called()
        self.ornith.assert_not_called()

    def test_tampered_host_final_remains_uncertain_and_independent_claim(self):
        job,original=self.interrupted()
        path=Path(original.evidence['evidence_path'])/'final.json'
        path.write_bytes(path.read_bytes()+b' ')
        with patch('nexus_opencode_host.run_host',side_effect=AssertionError('no replay')) as execute:
            self.assertEqual(self.ap.recover_saved_engineering(now=100),1)
            row=self.store.get(job['mission_id'])
            self.assertEqual(row['state'],'UNCERTAIN')
            self.assertIn('RECOVERY_FINAL_HASH_MISMATCH',row['response'])
            self.assertEqual(self.ap.recover_saved_engineering(now=161),0)
            self.assertEqual(self.store.get(row['id'])['updated'],row['updated'])
            self.store.add_missions([dict(id='M-154-INDEPENDENT',agent='ARHITECT_II',
                scope='REVIEW',prompt='Review independent')],auto_approve=True)
            self.assertIsNotNone(self.store.next_for_agent('ARHITECT_II',claim=True))
            execute.assert_not_called()
        self.assertEqual(self.launch.call_count,1)
        self.assertEqual(self.opener.open.call_count,1)

    def test_cooldown_actual_host_local_task_then_report(self):
        # Same exact sample and independent oracle as M153, but route through
        # the full controller with Codex already in cooldown.
        path=self.src/SOURCE
        path.parent.mkdir(parents=True)
        path.write_text(ORIGINAL)
        self.assertEqual(self.git(self.src,'hash-object',str(path)),BLOB)
        self.git(self.src,'add',SOURCE)
        self.git(self.src,'commit','-m','exact NAZERA sample fixture')
        head=self.git(self.src,'rev-parse','HEAD')
        self.git(self.src,'push',str(self.remote),'feature/example')
        text=self.worker.read_text()
        old="Path('value.py').write_text('value = 3\\n')"
        self.assertIn(old,text)
        text=text.replace(old,f"p=Path({SOURCE!r}); p.write_text(p.read_text().replace('sum(values) + 1','sum(values)'))")
        self.worker.write_text(text)
        job=self.job(155,source_commit=head,source_path=SOURCE,source_blob=BLOB,
                     tests=[[sys.executable,'-B','-c',CHECK]])
        self.add(job,'CODEX_1')
        self.ap.step_once()
        row=self.store.get(job['mission_id'])
        self.assertEqual((row['state'],row['actual_executor']),('RESULT_READY','OPENCODE'),row)
        data=json.loads(row['response'].split('\n',1)[1])
        self.assertEqual(data['evidence']['tests'],{'baseline':[1],'final':[0]})
        self.assertEqual(data['evidence']['source']['requested_file']['blob'],BLOB)
        work=Path(data['evidence']['workspace_path'])
        self.assertEqual((work/SOURCE).read_text(),ORIGINAL.replace('sum(values) + 1','sum(values)'))
        self.assertEqual(self.git(work,'rev-parse','HEAD'),head)
        self.assertEqual((self.src/SOURCE).read_text(),ORIGINAL)
        self.assertEqual(self.launch.call_count,1)
        self.assertEqual(self.opener.open.call_count,1)
        self.codex.assert_not_called()
        self.ornith.assert_not_called()
        self.assertNotIn(self.branch,self.git(self.remote,'show-ref'))
        self.ap.step_once()
        self.assertEqual(self.ap.pending_report['mission_ids'],[row['id']])
        self.assertIn('LOCAL_EXECUTION_OBSERVED',self.ap.pending_report['text'])


if __name__=='__main__':
    unittest.main()
