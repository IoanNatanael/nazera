import json
import time
import unittest
import test_recovery_0911 as base
from nexus_orchestrator import browser_delivery_prompt, AutopilotController, LocalBridgeServer, OrchestratorStore


class AdaptiveRecoveryTests(unittest.TestCase):
    setUp = base.RecoveryTests.setUp
    add = base.RecoveryTests.add
    poll = base.RecoveryTests.poll
    post = base.RecoveryTests.post

    def claim(self, mid='M-1'):
        self.add(mid)
        item = self.poll(protocol='0912', recover_active=1)
        self.assertEqual(item['mission_id'], mid)
        return item

    def permit(self, item):
        p = self.post('/api/autopilot/send_intent', {'delivery_id':item['attempt_id'], 'mission_id':item['mission_id'], 'conversation_url':self.worker})
        self.assertTrue(p['granted'])

    def uncertain(self, item, error='timeout'):
        self.assertTrue(self.post('/api/worker/requeue', {'id':item['mission_id'], 'attempt_id':item['attempt_id'], 'conversation_url':self.worker, 'error':error})['ok'])
        self.assertEqual(self.store.get(item['mission_id'])['state'],'UNCERTAIN')

    def recover_body(self, item):
        return {'id':item['mission_id'], 'attempt_id':item['attempt_id'], 'prompt':item['prompt'], 'response':'Verified final result', 'msg_id':'new-message', 'prev_msg_id':'prior-message', 'conversation_url':self.worker}

    def test_lost_poll_before_permit_can_reoffer_same_attempt(self):
        item = self.claim(); aid = item['attempt_id']
        self.bridge.delivery_seen[aid] = time.time()-46
        nxt = self.poll(protocol='0912',recover_active=1)
        self.assertEqual(nxt['attempt_id'],aid)
        self.assertFalse(nxt['recovery_only'])
        self.assertEqual(self.store.get('M-1')['attempts'],1)
        self.permit(item)
        self.bridge.delivery_seen[aid] = time.time()-46
        self.assertTrue(self.poll(protocol='0912',recover_active=1)['recovery_only'])

    def test_busy_before_click_waits_without_claiming_another_attempt(self):
        item=self.claim(); aid=item['attempt_id']
        p=self.poll(protocol='0912', recover_active=1, resume_attempt=aid, observe=1, stage='GENERATION_ACTIVE')
        self.assertEqual(p['action'],'idle')
        self.assertEqual(self.store._browser_seen[aid][1],'GENERATION_ACTIVE')
        self.assertEqual(self.store.get('M-1')['state'],'DISPATCHED')
        p=self.poll(protocol='0912', recover_active=1, resume_attempt=aid)
        self.assertEqual(p['attempt_id'],aid); self.assertFalse(p['recovery_only'])

    def test_persistent_permit_prevents_retry_even_for_generic_error(self):
        item=self.claim(); self.permit(item)
        self.uncertain(item, 'Composer unavailable')
        self.assertEqual(self.store.get('M-1')['attempts'],1)
        self.assertEqual(self.poll(protocol='0912',recover_active=1)['action'],'idle')

    def test_late_result_bound_to_exact_attempt_prompt_and_conversation(self):
        item=self.claim(); self.permit(item); self.uncertain(item)
        self.assertEqual(self.poll(protocol='0912',recover_active=1)['recoverable'][0]['attempt_id'],item['attempt_id'])
        body=self.recover_body(item)
        for invalid in [dict(body,attempt_id='other'),dict(body,conversation_url=self.coord),dict(body,prompt='Wrong'),dict(body,msg_id=''),dict(body,msg_id='prior-message')]:
            self.assertFalse(self.post('/api/worker/recover_result',invalid)['ok'])
        self.assertEqual(self.store.get('M-1')['state'],'UNCERTAIN')
        self.assertTrue(self.post('/api/worker/recover_result',body)['ok'])
        self.assertEqual(self.store.get('M-1')['state'],'RESULT_READY')
        self.assertEqual(self.store.get('M-1')['attempts'],1)
        self.assertTrue(self.post('/api/worker/recover_result',body)['deduplicated'])
        self.assertFalse(self.poll(protocol='0912')['recoverable'])

    def test_partial_or_legacy_result_requires_review(self):
        item=self.claim(); self.permit(item)
        self.store.record_result('M-1','Partial output',state='UNCERTAIN',result_msg_id='partial',error='Missing artifact')
        candidates=self.poll(protocol='0912')['recoverable']
        self.assertEqual(candidates[0]['attempt_id'],item['attempt_id'])
        self.assertEqual(candidates[0]['result_msg_id'],'partial')
        self.assertFalse(self.post('/api/worker/recover_result',self.recover_body(item))['ok'])
        self.assertEqual(self.store.get('M-1')['response'],'Partial output')
        same=dict(self.recover_body(item),msg_id='partial',response='Partial output')
        self.assertTrue(self.post('/api/worker/recover_result',same)['uncertain'])
        self.assertEqual(self.store.get('M-1')['state'],'UNCERTAIN')
        self.assertFalse(self.post('/api/worker/recover_result',dict(same,capture_finished=True,
            artifact_ids=['ART-fake'],artifact_errors=[]))['ok'])
        self.assertEqual(self.store.get('M-1')['attempts'],1)
        self.assertEqual(self.store.get('M-1')['state'],'UNCERTAIN')

    def test_new_independent_work_does_not_wait_for_old_reconciliation(self):
        item=self.claim(); self.permit(item); self.uncertain(item)
        self.add('M-2')
        self.assertEqual(self.poll(protocol='0912')['mission_id'],'M-2')
        self.assertEqual(self.store.get('M-1')['state'],'UNCERTAIN')

    def test_browser_restart_recovery_keeps_uncertain_and_never_redispatches(self):
        item=self.claim(); self.permit(item)
        self.assertIn('M-1',self.store.recover_after_restart()['uncertain'])
        self.assertEqual(self.store.get('M-1')['state'],'UNCERTAIN')
        self.assertTrue(self.post('/api/worker/recover_result',self.recover_body(item))['ok'])
        self.assertEqual(self.store.get('M-1')['attempts'],1)

    def test_old_nudge_is_preserved_and_channel_released(self):
        with self.ap._lock:
            self.ap._queue_report('NUDGE-old','old question',[])
            self.ap.pending_report['ts']=time.time()-181
        self.ap.supervise_pending_report(time.time())
        self.assertIsNone(self.ap.pending_report)
        self.assertEqual(json.loads(self.store.get_setting('deferred_report:NUDGE-old'))['text'],'old question')
        self.assertEqual(self.poll(self.coord)['action'],'watch_coordinator')
        self.assertFalse(self.ap.ack_report('NUDGE-old'))

    def test_active_generation_heartbeat_protects_report(self):
        with self.ap._lock:
            self.ap._queue_report('NUDGE-gen','question',[])
            self.ap.pending_report['ts']=time.time()-900
        self.poll(self.coord,heartbeat=1,stage='GENERATION_ACTIVE',mission_id='NUDGE-gen',delivery_id='NUDGE-gen')
        self.ap.supervise_pending_report(time.time())
        self.assertEqual(self.ap.pending_report['id'],'NUDGE-gen')
        self.ap.supervise_pending_report(time.time()+601)
        self.assertIsNone(self.ap.pending_report)

    def test_deleted_mission_report_never_grants_new_click(self):
        self.add('M-1'); self.store.mark_dispatched('M-1'); self.store.record_result('M-1','Complete')
        self.ap.step_once(); report=self.ap.pending_report
        self.store.delete_mission('M-1')
        res=self.post('/api/autopilot/send_intent', {'delivery_id':report['id'],'mission_id':report['id'],'conversation_url':self.coord})
        self.assertFalse(res['ok'])
        self.ap.supervise_pending_report(time.time())
        self.assertIsNone(self.ap.pending_report)
        self.assertTrue(self.store.get_setting('deferred_report:'+report['id']))

    def test_stale_report_does_not_hide_new_result_version(self):
        self.add('M-1'); self.store.mark_dispatched('M-1'); self.store.record_result('M-1','Old')
        self.ap.step_once(); report=self.ap.pending_report
        self.store.record_result('M-1','New')
        self.ap.step_once()
        self.assertNotEqual(self.ap.pending_report['id'],report['id'])
        self.assertIn('New',self.ap.pending_report['text'])
        self.assertFalse(self.store.report_held(self.store.get('M-1')))

    def test_ack_saved_receipt_without_resending_report(self):
        self.add('M-1'); self.store.mark_dispatched('M-1'); self.store.record_result('M-1','Complete')
        self.ap.step_once(); report=self.ap.pending_report
        self.assertTrue(self.store.claim_send_intent(report['id'],self.coord))
        self.assertTrue(self.post('/api/coordinator/ingest',{'text':'{"missions":[],"status":"STANDBY"}','report_id':report['id'],'conversation_url':self.coord,'structured_only':True})['ok'])
        self.ap.supervise_pending_report(time.time())
        self.assertEqual(self.store.get('M-1')['state'],'REPORTED')
        self.assertIsNone(self.ap.pending_report)

    def test_remapped_conversation_cannot_recover_old_result(self):
        item=self.claim(); self.permit(item); self.uncertain(item)
        new_url='https://chatgpt.com/c/55555555-aaaa-bbbb-cccc-555555555555'
        self.desk.register('WORKER_GPT_I',new_url)
        self.assertFalse(self.post('/api/worker/recover_result',dict(self.recover_body(item),conversation_url=new_url))['ok'])

    def test_late_deferred_reply_is_saved_but_not_imported_as_new_mission(self):
        with self.ap._lock:
            self.ap._queue_report('NUDGE-late','old question',[])
        self.assertTrue(self.ap.defer_pending_report('NUDGE-late','superseded'))
        text=json.dumps({'missions':[{'id':'STALE-1','agent':'WORKER_GPT_I','scope':'REVIEW','prompt':'Old mandate'}]})
        body={'text':text,'conversation_url':self.coord,'structured_only':True}
        self.assertTrue(self.post('/api/coordinator/ingest',dict(body,report_id='NUDGE-late'))['deferred_reply'])
        self.assertTrue(self.post('/api/coordinator/ingest',dict(body,source_delivery='NUDGE-late'))['deferred_reply'])
        self.assertIsNone(self.store.get('STALE-1'))
        self.assertTrue(self.store.db.execute("SELECT 1 FROM settings WHERE key LIKE 'deferred_reply:NUDGE-late:%'").fetchone())
        self.assertTrue(self.post('/api/coordinator/ingest',body)['ok'])
        self.assertIsNotNone(self.store.get('STALE-1'))

    def test_restart_during_report_wait_recovers_verified_reply_once(self):
        self.add('M-1'); self.store.mark_dispatched('M-1'); self.store.record_result('M-1', 'Complete')
        self.ap.step_once(); report = self.ap.pending_report
        rid = report['id']
        self.assertTrue(self.post('/api/autopilot/send_intent',
            {'delivery_id':rid, 'mission_id':rid, 'conversation_url':self.coord})['ok'])
        self.bridge.stop(); self.store.close()
        recovered = OrchestratorStore(self.root / 'orch')
        self.addCleanup(recovered.close)
        ap = AutopilotController(recovered, background=False)
        ap.enabled = True
        self.assertEqual(ap.pending_report['id'], rid)
        self.assertTrue(ap.defer_pending_report(rid, 'NEXUS stopped while waiting'))
        bridge = LocalBridgeServer(recovered, desk=self.desk, autopilot=ap, port=0)
        bridge.start(); self.addCleanup(bridge.stop)
        self.store = recovered; self.bridge = bridge; self.ap = ap
        reply = json.dumps({'missions':[{'id':'M-2','agent':'WORKER_GPT_I',
            'scope':'REVIEW','prompt':'New work after M-1'}]})
        body = {'text':reply,'report_id':rid,'conversation_url':self.coord,'structured_only':True}
        self.assertTrue(self.post('/api/coordinator/ingest',body)['deferred_reply'])
        self.assertIsNone(recovered.get('M-2'))
        body.update(historical=True,prompt=report['text'],msg_id='exact-reply',prev_msg_id='exact-prompt')
        first = self.post('/api/coordinator/ingest', body)
        self.assertTrue(first['reconciled'])
        self.assertEqual(first['added'], ['M-2'])
        self.assertIsNotNone(recovered.get('M-2'))
        second = self.post('/api/coordinator/ingest', body)
        self.assertTrue(second['deduplicated'])
        self.assertEqual(len([m for m in recovered.list_missions() if m['id']=='M-2']), 1)

    def test_legacy_deferred_reply_requires_explicit_review(self):
        self.add('M-1'); self.store.mark_dispatched('M-1'); self.store.record_result('M-1', 'Complete')
        self.ap.step_once(); rid = self.ap.pending_report['id']
        self.post('/api/autopilot/send_intent', {'delivery_id':rid,'mission_id':rid,'conversation_url':self.coord})
        self.assertTrue(self.ap.defer_pending_report(rid, 'NEXUS stopped'))
        reply = json.dumps({'missions':[{'id':'M-2','agent':'WORKER_GPT_I',
            'scope':'REVIEW','prompt':'Verified later'}]})
        import hashlib
        h = hashlib.sha256(reply.encode()).hexdigest()
        self.store.set_setting('deferred_reply:'+rid+':'+h, reply)
        request = {'report_id':rid,'response_hash':h,'conversation_url':self.coord}
        self.assertFalse(self.post('/api/coordinator/reconcile_deferred', request)['ok'])
        self.assertFalse(self.post('/api/coordinator/reconcile_deferred', dict(request, confirm='VERIFICAT', conversation_url=self.worker))['ok'])
        self.assertIsNone(self.store.get('M-2'))
        result = self.post('/api/coordinator/reconcile_deferred', dict(request, confirm='VERIFICAT'))
        self.assertEqual(result['added'], ['M-2'])
        self.assertEqual(self.store.get('M-2')['state'], 'PENDING_APPROVAL')

if __name__=='__main__':
    unittest.main()
