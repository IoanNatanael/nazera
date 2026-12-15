"""M152 full OrchestratorStore/controller integration, offline fixtures only.

No provider, live browser, installation or publishing. Host adapter is mocked,
but the SQLite store, authority, result pipeline and controller are real.
"""
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from aml.coordination import CoordinatorDialogue
from aml.operation_actions import mission_retired
from nexus_continuity_supervisor import apply_dispositions
from nexus_engineering import job_digest
from nexus_governance import sha256_text
from nexus_operational_directives import apply, quiet
from nexus_opencode_project import Result
from nexus_orchestrator import AutopilotController, OrchestratorStore, browser_delivery_prompt

ORIGIN='https://chatgpt.com/c/fixture-coordinator'
WORKER='https://chatgpt.com/c/fixture-worker'


class IntegratedCoreTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.store=OrchestratorStore(self.root/'orch')
        self.addCleanup(lambda:self.store.close())
        self.host=Mock(side_effect=AssertionError('execution must not start'))
        self.codex=Mock(side_effect=AssertionError('Codex must not start'))
        self.ornith=Mock(side_effect=AssertionError('Ornith must not start'))
        self.lookup=Mock(return_value=Result('UNCERTAIN','UNKNOWN',False,'RECOVERY_ATTEMPT_NOT_FOUND'))
        self.directive_turn=0
        for target,fn,create in [
            ('nexus_opencode_host.run_host',self.host,False),
            ('nexus_opencode_host.recover_host',self.lookup,False),
            ('nexus_operational_requests.compact_quota_summary',Mock(return_value='Fixture quota'),False)]:
            p=patch(target,fn,create=create);p.start();self.addCleanup(p.stop)
        self.make_controller()
    def make_controller(self):
        self.ap=AutopilotController(self.store,codex_runner=self.codex,local_agent_runner=self.ornith,background=False)
        self.ap.enabled=True
        self.ap.independent_limits=True
    def add(self,mid,agent='OPENCODE',scope='LOCAL_AND_GIT',prompt=None):
        self.store.add_missions([dict(id=mid,agent=agent,scope=scope,
            prompt=prompt or 'NEXUS_ENGINEERING: {"source_ref":"main","source_path":"nexus/code.py"}\nImplement '+mid)],
            auto_approve=True)
        return self.store.get(mid)
    def interrupted(self,mid='M-152-X',saved=True):
        row=self.add(mid)
        aid=self.store.mark_dispatched(mid,actual_executor='OPENCODE')
        self.assertIsNotNone(aid)
        job=dict(mission_id=mid,attempt_id=aid,prompt=row['prompt'],scope=row['scope'],model='default',
                 deadline=time.time()+3600,mode='ENGINEERING')
        self.store.set_setting('engineering_job:'+aid,json.dumps(job))
        self.store.set_setting('engineering_job_digest:'+aid,job_digest(job))
        if saved:
            result=Result('SUCCESS','CONFIRMED',False,'LOCAL_EXECUTION_OBSERVED',
                          evidence={'tests':{'final':[0]},'changed_files':1})
            self.store.set_setting('engineering_result:'+aid,json.dumps(asdict(result)))
            self.store.set_setting('engineering_result_job_digest:'+aid,job_digest(job))
        return aid,job
    def restart(self):
        self.store.close()
        self.store=OrchestratorStore(self.root/'orch')
        self.store.recover_after_restart()
        self.make_controller()
    def no_execution(self):
        self.host.assert_not_called();self.codex.assert_not_called();self.ornith.assert_not_called()
    def directive(self,txt):
        self.directive_turn+=1
        with self.store._lock,self.store.db:
            apply(self.store,txt,sha256_text(txt),ORIGIN,time.time(),turn_id='fixture-'+str(self.directive_turn))
    def test_exact_saved_result_recovered_after_restart_and_reported_once(self):
        aid,_=self.interrupted()
        self.restart()
        self.assertEqual(self.store.get('M-152-X')['state'],'UNCERTAIN')
        self.directive('Nu transmite nimic până când nu ai un raport gata.')
        self.assertTrue(quiet(self.store))
        self.assertEqual(self.ap.recover_saved_engineering(now=100),1)
        row=self.store.get('M-152-X')
        self.assertEqual((row['state'],row['attempt_id'],row['attempts']),('RESULT_READY',aid,1))
        self.assertEqual(self.ap.recover_saved_engineering(now=161),0)
        self.assertEqual(self.store.get(row['id'])['updated'],row['updated'])
        self.lookup.assert_not_called()
        self.ap.step_once()
        rep=self.ap.pending_report
        self.assertIn('LOCAL_EXECUTION_OBSERVED',rep['text'])
        self.assertEqual(rep['mission_ids'],[row['id']])
        self.assertTrue(self.store.claim_send_intent(rep['id'],ORIGIN,report=rep))
        self.assertTrue(quiet(self.store))
        self.store.set_setting('report_reply:'+rep['id'],'fixture receipt')
        self.assertTrue(self.ap.ack_report(rep['id']))
        self.assertFalse(quiet(self.store))
        self.assertEqual(self.store.get(row['id'])['state'],'REPORTED')
        self.no_execution()
    def test_missing_proof_stable_and_independent_claim(self):
        aid,_=self.interrupted(saved=False)
        self.restart()
        self.assertEqual(self.ap.recover_saved_engineering(now=100),1)
        row=self.store.get('M-152-X')
        self.assertEqual((row['state'],row['attempt_id']),('UNCERTAIN',aid))
        self.assertEqual(row['error'],'RECOVERY_ATTEMPT_NOT_FOUND')
        self.assertIn('RECOVERY_ATTEMPT_NOT_FOUND',row['response'])
        self.assertEqual(self.ap.recover_saved_engineering(now=161),0)
        self.assertEqual(self.store.get(row['id'])['updated'],row['updated'])
        self.add('M-152-INDEPENDENT','ARHITECT_II','REVIEW','Review independent')
        self.assertIsNotNone(self.store.next_for_agent('ARHITECT_II',claim=True))
        self.no_execution()
    def test_read_only_lookup_and_hash_fence(self):
        aid,job=self.interrupted(saved=False)
        self.restart()
        self.lookup.return_value=Result('SUCCESS','CONFIRMED',False,'LOCAL_EXECUTION_OBSERVED',
                                        evidence={'recovery':'VERIFIED'})
        self.store.set_setting('engineering_job_digest:'+aid,'wrong')
        self.ap.recover_saved_engineering(now=100)
        self.lookup.assert_not_called()
        self.assertEqual(self.store.get('M-152-X')['state'],'UNCERTAIN')
        self.store.set_setting('engineering_job_digest:'+aid,job_digest(job))
        verified=self.lookup.return_value
        self.lookup.return_value=Result('SUCCESS','CONFIRMED',False,'LOCAL_EXECUTION_OBSERVED')
        self.assertEqual(self.ap.recover_saved_engineering(now=161),0)
        self.assertEqual(self.store.get('M-152-X')['state'],'UNCERTAIN')
        self.lookup.return_value=verified
        self.assertEqual(self.ap.recover_saved_engineering(now=222),1)
        self.assertEqual(self.lookup.call_args.args[0],job)
        self.assertEqual(self.store.get('M-152-X')['state'],'RESULT_READY')
        self.no_execution()
    def test_retired_attempt_keeps_late_evidence_without_reactivation(self):
        aid,_=self.interrupted()
        self.restart()
        with self.store._lock,self.store.db:
            apply_dispositions(self.store,dict(mission_dispositions=[
                dict(id='M-152-X',status='CLOSED',reason='fixture')]),'digest',ORIGIN,time.time())
        self.assertTrue(mission_retired(self.store,'M-152-X'))
        self.assertEqual(self.ap.recover_saved_engineering(now=100),1)
        row=self.store.get('M-152-X')
        self.assertEqual((row['state'],row['attempt_id']),('UNCERTAIN',aid))
        self.assertIn('fără reactivare',row['response'])
        self.assertIsNone(self.store.mark_dispatched(row['id'],allow_manual=True))
        self.assertEqual(self.ap.recover_saved_engineering(now=161),0)
        self.no_execution()
    def test_pause_fences_new_claim_but_allows_read_only_recovery(self):
        self.interrupted()
        self.restart()
        self.add('M-152-INDEPENDENT','ARHITECT_II','REVIEW','Review independent')
        self.store.set_setting('coordinator_last_receipt',json.dumps({'control_status':'PAUSE'}))
        self.assertIsNone(self.store.next_for_agent('ARHITECT_II',claim=True))
        self.assertEqual(self.ap.recover_saved_engineering(now=100),1)
        self.no_execution()
    def test_exact_old_worker_file_recovery_on_real_store(self):
        mid='M-152-BROWSER'
        row=self.add(mid,'ARHITECT_II','REVIEW','Browser recovery')
        aid=self.store.mark_dispatched(mid)
        self.assertTrue(self.store.claim_send_intent(aid,WORKER))
        self.store.recover_after_restart()
        row=self.store.get(mid)
        prompt=browser_delivery_prompt(row,self.store)
        raw=b'fixture recovered text bytes'
        digest=hashlib.sha256(raw).hexdigest()
        body='Download result.txt SHA-256: '+digest
        args=dict(msg_id='answer',prev_msg_id='previous',conversation_url=WORKER,expected_url=WORKER)
        self.assertTrue(self.store.reconcile_browser_result(mid,aid,prompt,body,artifact_pending=True,**args))
        with self.assertRaises(ValueError):
            self.store.save_recovered_artifact(mid,aid,ORIGIN,'answer',prompt,row['agent'],'result.txt',raw,digest)
        art=self.store.save_recovered_artifact(mid,aid,WORKER,'answer',prompt,row['agent'],'result.txt',raw,digest)
        self.assertTrue(self.store.reconcile_browser_result(mid,aid,prompt,body,artifact_pending=False,
            artifact_ids=[art['artifact_id']],artifact_errors=[],capture_finished=True,**args))
        self.assertEqual(self.store.get(mid)['state'],'RESULT_READY')
        self.assertEqual(self.store.get(mid)['attempts'],1)
        self.assertTrue(self.store.artifacts.verify_artifact(art['artifact_id'])[0])
        self.no_execution()
    def dialogue(self,clock):
        bridge=SimpleNamespace(_trace_lock=threading.Lock(),
            tab_polls={'COORDONATOR':dict(action='watch_coordinator',stage='IDLE',url=ORIGIN,ts=clock())})
        backend=SimpleNamespace(store=self.store,autopilot=self.ap,bridge=bridge,_closed=False,
            _brain_busy=False,_self_heal=SimpleNamespace(snapshot=lambda:{}),
            dialogue_executors=lambda:{'CODEX_1'},aml_enabled=lambda:True,local_inference_allowed=lambda:True,
            orchestrator_model=lambda:'fixture')
        infer=Mock(side_effect=AssertionError('routine maintenance must not infer'))
        d=CoordinatorDialogue(backend,clock=clock,infer=infer)
        d.started-=60
        return d,infer
    def test_maintenance_once_per_defect_and_version_after_restart(self):
        now=[time.time()]
        clock=lambda:now[0]
        d,infer=self.dialogue(clock)
        d.failure('orchestrator',ValueError('secret raw message'))
        self.assertIsNone(d.case(ORIGIN))
        d.failure('orchestrator',ValueError('another raw message'))
        case=d.case(ORIGIN)
        self.assertTrue(case['maintenance'])
        self.assertTrue(d.run((ORIGIN,case,'',[])))
        report=self.ap.pending_report
        self.assertIn('candidate/',report['text'])
        self.assertNotIn('secret raw message',report['text'])
        self.assertNotIn('another raw message',report['text'])
        infer.assert_not_called()
        self.assertEqual(self.store.list_missions(),[])
        rid=report['id']
        self.assertTrue(self.store.claim_send_intent(rid,ORIGIN,report=report))
        self.store.set_setting('report_reply:'+rid,'fixture receipt')
        self.assertTrue(self.ap.ack_report(rid))
        self.restart()
        d2,_=self.dialogue(clock)
        d2.failure('orchestrator',ValueError('same defect'))
        d2.failure('orchestrator',ValueError('same defect'))
        self.assertIsNone(d2.case(ORIGIN))
        self.no_execution()
    def test_quiet_parks_maintenance_and_same_id_retry(self):
        now=[time.time()]
        clock=lambda:now[0]
        d,_=self.dialogue(clock)
        d.failure('orchestrator',ValueError('fixture'));d.failure('orchestrator',ValueError('fixture'))
        self.directive('Nu transmite nimic până când nu ai un raport gata.')
        self.assertIsNone(d.plan())
        self.directive('Reia comunicarea normală.')
        case=d.case(ORIGIN)
        self.assertTrue(d.run((ORIGIN,case,'',[])))
        rid=self.ap.pending_report['id']
        self.directive('Nu transmite nimic până când nu ai un raport gata.')
        self.ap.supervise_pending_report(time.time())
        self.assertIsNone(self.ap.pending_report)
        self.directive('Reia comunicarea normală.')
        now[0]+=70
        d.bridge.tab_polls['COORDONATOR']['ts']=now[0]
        case=d.case(ORIGIN)
        self.assertEqual(case['retry_id'],rid)
        self.assertTrue(d.run((ORIGIN,case,'',[])))
        self.assertEqual(self.ap.pending_report['id'],rid)
        self.assertTrue(self.store.get_setting('retry_source:'+rid))
        self.no_execution()


if __name__=='__main__':
    unittest.main()
