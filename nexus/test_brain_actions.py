"""Offline tests: local control only; never run actual mission executors."""
import tempfile
import time
import unittest
from pathlib import Path
from aml.operation_actions import operator_hold, is_held, review_requested, apply_local_action, _version
from aml.operational import evidence_snapshot, validate_recommendation
from nexus_orchestrator import OrchestratorStore
import json

class BrainActionsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.s = OrchestratorStore(self.root)
        for mid in ('M-1','M-2'):
            self.s.add_missions([{'id':mid,'agent':'WORKER_GPT_I','scope':'REVIEW','prompt':'Fixture '+mid}],source='coordinator:test',auto_approve=True)
    def tearDown(self):
        self.s.close(); self.tmp.cleanup()
    def snapshot(self):
        return evidence_snapshot({'active_missions':[dict(m, revision=_version(m)) for m in self.s.list_missions()], 'autopilot_enabled':True})
    def rec(self, choice, evidence):
        return validate_recommendation(json.dumps({'choice':choice,'target':'M-1','summary':'Test'}),evidence)
    def hold(self, flag=True):
        return operator_hold(self.s,'M-1',self.s.get('M-1')['created'],flag)
    def test_hold_skips_only_selected_mission(self):
        self.assertTrue(self.hold()); self.assertIsNone(self.s.mark_dispatched('M-1'))
        self.assertEqual(self.s.next_for_agent('WORKER_GPT_I',claim=True)['id'],'M-2')
        self.assertEqual(self.s.get('M-1')['state'],'APPROVED')
    def test_manual_launch_does_not_override(self):
        self.hold(); self.assertIsNone(self.s.mark_dispatched('M-1',allow_manual=True))
    def test_hold_restart_release(self):
        self.hold(); self.s.close(); self.s=OrchestratorStore(self.root)
        self.assertTrue(is_held(self.s,self.s.get('M-1')))
        self.assertTrue(self.hold(False)); self.assertEqual(self.s.get('M-1')['state'],'APPROVED')
        self.assertFalse(is_held(self.s,self.s.get('M-1')))
    def test_hold_active_denied(self):
        self.s.mark_dispatched('M-1'); self.assertFalse(self.hold())
    def test_hold_stale_identity_denied(self):
        self.assertFalse(operator_hold(self.s,'M-1',0,True))
    def test_recreated_mission_not_held(self):
        self.hold(); self.s.delete_mission('M-1')
        self.s.add_missions([{'id':'M-1','agent':'WORKER_GPT_I','scope':'REVIEW','prompt':'Fixture changed'}],source='coordinator:test',auto_approve=True)
        self.assertFalse(is_held(self.s,self.s.get('M-1')))
    def test_review_only_for_issues_and_dedup(self):
        self.s.record_result('M-1','',state='UNCERTAIN',error='Fixture')
        e=self.snapshot(); r=self.rec('FLAG_REVIEW',e)
        for _ in range(2): self.assertEqual(apply_local_action(self.s,r,e,self.snapshot())['kind'],'REVIEW_QUEUED')
        self.assertTrue(review_requested(self.s,self.s.get('M-1')))
        self.assertEqual(sum(v['event']=='AML_REVIEW_REQUESTED' for v in self.s.list_events()),1)
        self.assertEqual(self.s.get('M-1')['state'],'UNCERTAIN')
    def test_review_not_for_approved(self):
        e=self.snapshot(); self.assertEqual(apply_local_action(self.s,self.rec('FLAG_REVIEW',e),e,self.snapshot())['kind'],'REJECT')
    def test_stale_review_denied(self):
        self.s.record_result('M-1','',state='UNCERTAIN',error='Fixture')
        e=self.snapshot(); rec=self.rec('FLAG_REVIEW',e)
        self.s.approve('M-1')
        self.assertEqual(apply_local_action(self.s,rec,e,self.snapshot())['kind'],'STALE')
    def test_recheck_read_only(self):
        e=self.snapshot(); before=self.s.get('M-1')
        r=apply_local_action(self.s,self.rec('RECHECK',e),e,self.snapshot())
        self.assertEqual(r['kind'],'RECHECKED'); self.assertEqual(self.s.get('M-1'),before)
    def test_model_cannot_hold_or_send(self):
        e=self.snapshot()
        for c in ('HOLD','SEND','STOP','RETRY','APPROVE'):
            with self.assertRaises(ValueError): self.rec(c,e)
    def test_old_timestamp_denied(self):
        e=self.snapshot(); e['observed_at']=time.time()-121
        self.assertEqual(apply_local_action(self.s,self.rec('RECHECK',e),e,self.snapshot())['kind'],'STALE')
    def test_review_persists_but_expires_on_revision(self):
        self.s.record_result('M-1','',state='UNCERTAIN',error='Fixture')
        e=self.snapshot(); apply_local_action(self.s,self.rec('FLAG_REVIEW',e),e,self.snapshot())
        self.s.close(); self.s=OrchestratorStore(self.root)
        self.assertTrue(review_requested(self.s,self.s.get('M-1')))
        self.s.approve('M-1'); self.assertFalse(review_requested(self.s,self.s.get('M-1')))

if __name__=='__main__': unittest.main()
