"""M146 offline authority fixtures. No provider or browser calls."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from nexus_orchestrator import OrchestratorStore, AutopilotController
from nexus_ollama import try_parse_json_missions
from nexus_continuity_supervisor import queue_operational_continuity
from aml.operation_actions import mission_retired


class AuthorityTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'orch'
        self.store=OrchestratorStore(self.path)
        self.addCleanup(lambda:self.store.close())

    def mission(self,mid):
        return dict(id=mid,agent='ARHITECT_II',scope='REVIEW',prompt='fixture '+mid)

    def decision(self,**kw):
        raw=json.dumps(dict(missions=[],**kw))
        obj=try_parse_json_missions(raw)
        return self.store.add_missions(obj['missions'],source='bridge:json_direct',
            auto_approve=True,decision=obj['decision'],reply_text=raw,
            decision_origin='https://chatgpt.com/c/fixture',
            decision_digest=hashlib.sha256(raw.encode()).hexdigest())

    def test_withdrawal_duplicate_restart_and_claim(self):
        mid='M-X1'
        self.store.add_missions([self.mission(mid)],auto_approve=True)
        args=dict(mission_dispositions=[dict(id=mid,status='WITHDRAWN',reason='fixture')])
        self.decision(**args)
        self.decision(**args)
        self.assertTrue(mission_retired(self.store,mid))
        self.assertEqual(self.store.get(mid)['state'],'CANCELLED')
        self.assertIsNone(self.store.mark_dispatched(mid,allow_manual=True))
        self.store.close()
        self.store=OrchestratorStore(self.path)
        with self.assertRaises(ValueError):
            self.store.add_missions([self.mission(mid.lower())],auto_approve=True)
        with self.assertRaises(ValueError):
            self.store.approve(mid)
        self.assertIsNone(self.store.next_for_agent('ARHITECT_II',claim=True))

    def test_deleted_id_is_not_recreated(self):
        mid='M-X2'
        self.store.add_missions([self.mission(mid)])
        self.store.delete_mission(mid)
        self.assertIsNone(self.store.get(mid))
        self.assertTrue(mission_retired(self.store,mid))
        self.assertTrue(self.store.get_setting('mission_deleted:'+mid))
        with self.assertRaises(ValueError):
            self.store.add_missions([self.mission('M-X3'),self.mission(mid)],auto_approve=True)
        self.assertIsNone(self.store.get('M-X3'))

    def test_malformed_group_has_no_partial_authority(self):
        for obj in [
            dict(missions=[self.mission('M-X4'),{}]),
            dict(missions=[self.mission('M-X4')],pending_missions='M-X4'),
            dict(missions=[self.mission('M-X4')],mission_dispositions=[
                dict(id='m-x4',status='CLOSED',reason='contradiction')]),
            dict(missions=[self.mission('M-X4')],status='STOP')]:
            parsed=try_parse_json_missions(json.dumps(obj))
            self.assertEqual(parsed['decision']['outcome'],'UNCERTAIN')
            self.assertEqual(parsed['missions'],[])

    def test_idle_unchanged_dedup_and_completion(self):
        ap=AutopilotController(self.store,background=False)
        ap.enabled=True
        self.assertTrue(queue_operational_continuity(ap,1000))
        rid=ap.pending_report['id']
        self.store.set_setting('report_reply:'+rid,'fixture')
        ap.ack_report(rid)
        self.assertFalse(queue_operational_continuity(ap,1300))
        self.store.set_setting('coordinator_last_receipt',json.dumps(dict(outcome='ROADMAP_COMPLET')))
        self.assertFalse(queue_operational_continuity(ap,1600))

    def test_pause_survives_restart(self):
        mid='M-X5'
        self.store.add_missions([self.mission(mid)],auto_approve=True)
        self.decision(status='PAUSE')
        self.assertIsNone(self.store.mark_dispatched(mid))
        self.store.close()
        self.store=OrchestratorStore(self.path)
        self.assertIsNone(self.store.next_for_agent('ARHITECT_II',claim=True))
        self.decision(status='CONTINUE')
        self.assertIsNotNone(self.store.mark_dispatched(mid))

    def test_late_partial_preserves_attempt_and_uncertainty(self):
        from nexus_orchestrator import browser_delivery_prompt
        mid='M-X6'
        self.store.add_missions([self.mission(mid)],auto_approve=True)
        aid=self.store.mark_dispatched(mid)
        origin='https://chatgpt.com/c/worker'
        self.store.claim_send_intent(aid,origin)
        self.store.record_result(mid,'partial',state='UNCERTAIN',result_msg_id='msg2')
        prompt=browser_delivery_prompt(self.store.get(mid),self.store)
        self.assertTrue(self.store.reconcile_browser_result(mid,aid,prompt,'late text',
            msg_id='msg2',prev_msg_id='msg1',conversation_url=origin,expected_url=origin,
            artifact_pending=True))
        self.assertEqual(self.store.get(mid)['state'],'UNCERTAIN')
        self.assertEqual(self.store.get(mid)['attempt_id'],aid)
        self.assertFalse(self.store.reconcile_browser_result(mid,aid,prompt,'late text',
            msg_id='msg2',prev_msg_id='msg1',conversation_url=origin,expected_url=origin,
            artifact_pending=True))

    def test_unsent_result_retry_keeps_id_and_revision(self):
        import time
        mid='M-X7'
        self.store.add_missions([self.mission(mid)],auto_approve=True)
        self.store.record_result(mid,'fixture',state='FAILED')
        ap=AutopilotController(self.store,background=False)
        ap.enabled=True
        rid='REP-fixture-retry'
        version=self.store.get(mid)['updated']
        t0=time.time()
        self.assertTrue(ap._queue_report(rid,'fixture result',[mid],result_versions={mid:version}))
        self.assertTrue(ap.defer_pending_report(rid,'unsent'))
        self.assertTrue(queue_operational_continuity(ap,t0+65))
        self.assertEqual(ap.pending_report['id'],rid)
        self.assertEqual(ap.pending_report['result_versions'],{mid:version})
        self.assertTrue(ap.defer_pending_report(rid,'unsent retry'))
        self.assertTrue(self.store.get_setting('delivery_retry:'+rid))
        # Progressive backoff fence: not due before +60s from t0+65, due at +130s while unsent.
        self.assertFalse(queue_operational_continuity(ap,t0+100))
        self.assertNotEqual((ap.pending_report or {}).get('id'),rid)
        self.assertTrue(queue_operational_continuity(ap,t0+130))
        self.assertEqual(ap.pending_report['id'],rid)
        self.assertEqual(ap.pending_report['result_versions'],{mid:version})
        # Once send_intent is granted, future deferrals must never replay rid
        self.assertTrue(self.store.claim_send_intent(rid,'https://chatgpt.com/c/fixture'))
        self.assertTrue(ap.defer_pending_report(rid,'sent uncertain'))
        queue_operational_continuity(ap,t0+5000)
        self.assertNotEqual((ap.pending_report or {}).get('id'),rid)

    def test_archive_not_ack(self):
        rid='REP-fixture'
        self.store.set_setting('deferred_report:'+rid,json.dumps(dict(id=rid)))
        self.store.set_setting('delivery_origin:'+rid,'https://chatgpt.com/c/fixture')
        self.decision(report_dispositions=[dict(id=rid,status='ARCHIVED',reason='resolved')])
        self.assertTrue(self.store.get_setting('coordinator_report_archive:'+rid))
        self.assertFalse(self.store.get_setting('report_reply:'+rid))


if __name__=='__main__':
    unittest.main()
