"""DEV4 offline integration tests: no external browser, Ollama or actual missions."""
import json
import time
import unittest
import test_recovery_0911 as base
from aml.operation_actions import _version, operator_escalate, apply_local_action
from aml.operational import evidence_snapshot, validate_recommendation
from aml.stop_control import stop_fenced
from nexus_orchestrator import AutopilotController, OrchestratorStore


class BrainFinalTests(unittest.TestCase):
    setUp = base.RecoveryTests.setUp
    add = base.RecoveryTests.add
    poll = base.RecoveryTests.poll
    post = base.RecoveryTests.post

    def claim(self):
        self.add('M-1')
        item = self.poll(protocol='0912')
        self.assertTrue(self.post('/api/autopilot/send_intent',dict(delivery_id=item['attempt_id'],mission_id='M-1',conversation_url=self.worker))['granted'])
        return item

    def request(self,item):
        self.assertTrue(self.bridge.operator_stop.request('M-1',_version(self.store.get('M-1')),self.worker))
        heartbeat = dict(heartbeat=1,stage='GENERATION_ACTIVE',mission_id='M-1',delivery_id=item['attempt_id'],ui_diag=json.dumps({'generating':True,'dialog':False}))
        return self.poll(**heartbeat)['operator_stop']

    def stop_body(self,item,offer):
        return dict(mission_id='M-1',attempt_id=item['attempt_id'],request_id=offer['request_id'],conversation_url=self.worker)

    def test_operator_stop_fences_only_selected_attempt(self):
        item=self.claim(); self.add('M-2','ARHITECT_I'); self.store.mark_dispatched('M-2')
        offer=self.request(item); body=self.stop_body(item,offer)
        self.assertFalse(self.post('/api/brain/stop_claim',{**body,'conversation_url':self.coord})['ok'])
        self.assertFalse(self.post('/api/brain/stop_claim',{**body,'request_id':'wrong'})['ok'])
        self.assertTrue(self.post('/api/brain/stop_claim',body)['ok'])
        self.assertFalse(self.post('/api/brain/stop_claim',body)['ok'])
        self.assertTrue(stop_fenced(self.store,self.store.get('M-1')))
        self.assertEqual(self.store.get('M-1')['state'],'UNCERTAIN')
        self.assertEqual(self.store.get('M-2')['state'],'DISPATCHED'); self.assertTrue(self.ap.enabled)
        self.assertTrue(self.post('/api/brain/stop_ack',{**body,'outcome':'STOP_SIGNAL_GONE'})['ok'])
        self.assertTrue(self.post('/api/brain/stop_ack',{**body,'outcome':'STOP_SIGNAL_GONE'})['ok'])
        self.assertFalse(self.post('/api/brain/stop_ack',{**body,'outcome':'NOT_CLICKED'})['ok'])
        self.assertEqual(self.store.get('M-1')['state'],'UNCERTAIN')
        self.assertEqual(sum(e['event']=='BROWSER_STOP_OBSERVED' for e in self.store.list_events()),1)

    def test_stopped_attempt_cannot_be_promoted_or_replayed_after_restart(self):
        item=self.claim(); body=self.stop_body(item,self.request(item)); self.assertTrue(self.post('/api/brain/stop_claim',body)['ok'])
        result=dict(id='M-1',attempt_id=item['attempt_id'],response='Partial output',msg_id='A1',prev_msg_id='A0',conversation_url=self.worker,prompt=item['prompt'])
        self.assertFalse(self.post('/api/worker/result',result)['ok'])
        self.assertFalse(self.post('/api/worker/recover_result',result)['ok'])
        self.assertTrue(self.post('/api/worker/requeue',dict(id='M-1',attempt_id=item['attempt_id'],conversation_url=self.worker,error='timeout'))['ok'])
        other=OrchestratorStore(self.root/'orch')
        try:
            self.assertTrue(stop_fenced(other,other.get('M-1')))
            self.assertFalse(other.can_reconcile_browser(other.get('M-1')))
            self.assertEqual(other.get('M-1')['attempts'],1)
        finally: other.close()
        self.assertEqual(self.poll(protocol='0912').get('recoverable'),[])

    def test_stop_request_expires_without_changing_mission(self):
        item=self.claim(); offer=self.request(item)
        self.bridge.operator_stop.requests[item['attempt_id']]['expires']=time.time()-1
        self.assertFalse(self.post('/api/brain/stop_claim',self.stop_body(item,offer))['ok'])
        self.assertEqual(self.store.get('M-1')['state'],'DISPATCHED')
        self.assertFalse(stop_fenced(self.store,self.store.get('M-1')))

    def test_no_operator_request_no_stop_permit(self):
        item=self.claim()
        self.assertNotIn('operator_stop',self.poll(heartbeat=1,stage='GENERATION_ACTIVE',mission_id='M-1',delivery_id=item['attempt_id'],ui_diag='{"generating":true}'))
        self.assertFalse(self.post('/api/brain/stop_claim',dict(mission_id='M-1',attempt_id=item['attempt_id'],request_id='fake',conversation_url=self.worker))['ok'])
        self.assertEqual(self.store.get('M-1')['state'],'DISPATCHED')

    def test_stop_request_does_not_apply_to_completed_or_unbound_mission(self):
        item=self.claim(); offer=self.request(item)
        self.store.record_result('M-1','Completed before stop')
        self.assertFalse(self.post('/api/brain/stop_claim',self.stop_body(item,offer))['ok'])
        self.assertEqual(self.store.get('M-1')['state'],'RESULT_READY')
        self.assertFalse(self.bridge.operator_stop.request('M-1',_version(self.store.get('M-1')),self.worker))

    def test_aml_review_prioritizes_existing_report_while_local_task_active(self):
        self.add('M-1'); self.store.record_result('M-1','',state='BLOCKED',error='Fixture')
        self.add('M-2','CODEX_1'); self.store.mark_dispatched('M-2')
        def evidence(): return evidence_snapshot({'active_missions':[dict(m,revision=_version(m)) for m in self.store.list_missions()], 'autopilot_enabled':True})
        original=evidence(); rec=validate_recommendation(json.dumps(dict(choice='ESCALATE_REVIEW',target='M-1',summary='Only local review')),original)
        self.assertEqual(apply_local_action(self.store,rec,original,evidence())['kind'],'REVIEW_QUEUED')
        self.assertTrue(self.ap.queue_priority_review()); rep=self.ap.pending_report
        self.assertEqual(rep['mission_ids'],['M-1']); self.assertIn('M-2',rep['text']); self.assertNotIn('Only local review',rep['text'])
        self.assertEqual(self.store.get('M-2')['state'],'DISPATCHED')
        self.assertFalse(self.ap.queue_priority_review())

    def test_held_review_notice_requires_operator_and_never_acks_old_report(self):
        item=self.claim(); self.store.record_result('M-1','',state='UNCERTAIN',error='Fixture')
        self.assertTrue(self.ap.queue_priority_review()); old=self.ap.pending_report
        self.assertTrue(self.ap.defer_pending_report(old['id'],'Fixture'))
        self.assertFalse(self.ap.queue_priority_review())
        revision=_version(self.store.get('M-1'))
        self.assertTrue(operator_escalate(self.store,'M-1',revision))
        self.assertTrue(self.ap.queue_priority_review()); notice=self.ap.pending_report
        self.assertTrue(notice['id'].startswith('REVIEW-')); self.assertEqual(notice['mission_ids'],[])
        self.assertTrue(self.post('/api/autopilot/send_intent',dict(delivery_id=notice['id'],mission_id=notice['id'],conversation_url=self.coord))['granted'])
        reply=json.dumps({'missions':[dict(id='M-X',agent='WORKER_GPT_I',scope='REVIEW',prompt='Fixture')]})
        saved=self.post('/api/coordinator/ingest',dict(text=reply,report_id=notice['id'],conversation_url=self.coord,structured_only=True))
        self.assertTrue(saved['ok']); self.assertIsNone(self.store.get('M-X'))
        self.assertTrue(self.post('/api/autopilot/report_ack',dict(report_id=notice['id'],require_saved_reply=True))['ok'])
        self.assertFalse(self.ap.ack_report(old['id'])); self.assertTrue(self.store.report_held(self.store.get('M-1')))
        self.assertEqual(self.store.get('M-1')['state'],'UNCERTAIN')
        self.assertTrue(operator_escalate(self.store,'M-1',revision)); self.assertFalse(self.ap.queue_priority_review())
        self.assertTrue(self.post('/api/coordinator/ingest',dict(text=reply,source_delivery=notice['id'],conversation_url=self.coord,structured_only=True))['ok'])
        self.assertIsNone(self.store.get('M-X'))

    def test_stale_notice_never_grants_delivery(self):
        self.add('M-1'); self.store.record_result('M-1','',state='UNCERTAIN',error='Fixture')
        self.ap.queue_priority_review(); self.ap.defer_pending_report(self.ap.pending_report['id'],'Fixture')
        operator_escalate(self.store,'M-1',_version(self.store.get('M-1'))); self.ap.queue_priority_review(); notice=self.ap.pending_report
        self.store.approve('M-1')
        self.assertFalse(self.post('/api/autopilot/send_intent',dict(delivery_id=notice['id'],mission_id=notice['id'],conversation_url=self.coord))['ok'])
        self.ap.supervise_pending_report(time.time()); self.assertIsNone(self.ap.pending_report)
        self.assertEqual(self.store.get('M-1')['state'],'APPROVED')

    def test_old_unsent_report_conserved_without_faking_ack(self):
        self.add('M-1'); self.store.record_result('M-1','Complete')
        self.ap.step_once(); rep=self.ap.pending_report
        self.ap.pending_report['ts']=time.time()-181
        self.ap.supervise_pending_report(time.time()); self.assertIsNone(self.ap.pending_report)
        self.assertTrue(self.store.get_setting('deferred_report:'+rep['id']))
        self.assertEqual(self.store.get('M-1')['state'],'RESULT_READY')
        self.assertFalse(self.ap.ack_report(rep['id']))

class OperatorCommandTests(unittest.TestCase):
    def test_exact_commands(self):
        from aml.operator_commands import parse_command
        self.assertEqual(parse_command('oprește doar M-047'),('STOP','m-047'))
        self.assertEqual(parse_command('Escaladează M-045!'),('ESCALATE','m-045'))
        self.assertEqual(parse_command('pauză misiunea M-045'),('HOLD','m-045'))
        self.assertEqual(parse_command('reia M-045'),('RELEASE','m-045'))
    def test_prose_and_multiple_targets_are_not_commands(self):
        from aml.operator_commands import parse_command
        for text in ['De ce nu oprește M-1?', 'stop M-1 și M-2','nu opri M-1','stop M-1; stop M-2','stop']:
            self.assertIsNone(parse_command(text))


if __name__=='__main__': unittest.main()
