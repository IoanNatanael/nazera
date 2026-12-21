import json
import tempfile
import time
import unittest
import nx220_fixture
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from nexus_conversations import Desk
from nexus_orchestrator import AutopilotController, LocalBridgeServer, OrchestratorStore


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.store = OrchestratorStore(self.root / 'orch')
        self.addCleanup(self.store.close)
        self.desk = Desk(self.root / 'desk')
        self.addCleanup(self.desk.close)
        self.worker = 'https://chatgpt.com/c/33333333-aaaa-bbbb-cccc-333333333333'
        self.coord = 'https://chatgpt.com/c/44444444-aaaa-bbbb-cccc-444444444444'
        self.desk.register('WORKER_GPT_I', self.worker)
        self.desk.register('COORDONATOR', self.coord)
        self.ap = AutopilotController(self.store, background=False)
        self.ap.enabled = True
        self.bridge = LocalBridgeServer(self.store, desk=self.desk, autopilot=self.ap, port=0)
        self.bridge.start()
        self.addCleanup(self.bridge.stop)

    def add(self, mid, agent='WORKER_GPT_I'):
        self.store.add_missions([{'id': mid, 'agent': agent, 'scope': 'REVIEW', 'prompt': 'Review ' + mid}], auto_approve=True)

    def poll(self, url=None, **kw):
        with urlopen(f'http://127.0.0.1:{self.bridge.port}/api/autopilot/poll?' + urlencode({**nx220_fixture.proof(self.bridge, url or self.worker), "url":url or self.worker, **kw}), timeout=5) as r:
            return json.load(r)

    def post(self, path, body):
        body = dict(body)  # Do not reuse guard proof after a URL change.
        nx220_fixture.attach(self.bridge, path, body)
        req = Request(f'http://127.0.0.1:{self.bridge.port}{path}', data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
        try:
            response = urlopen(req, timeout=5)
        except HTTPError as exc:
            response = exc
        with response:
            return json.load(response)

    def witnessed(self, body):
        self.assertFalse(self.post('/api/coordinator/ingest', body)['ok'])
        req = dict(conversation_url=self.coord, user_msg_id='manual-user', phase='pending_user')
        witness = self.post('/api/coordinator/turn', req)['witness']
        return dict(body, user_msg_id='manual-user', msg_id='manual-answer',
                    witness=witness, completion='copy')

    def test_observe_does_not_claim_and_orphan_is_recovery_only(self):
        self.add('M-1'); self.add('M-2')
        self.assertEqual(self.poll(observe=1,recover_active=1)['action'], 'idle')
        self.assertEqual(self.store.get('M-1')['state'], 'APPROVED')
        first = self.poll(recover_active=1)
        aid = first['attempt_id']
        self.assertFalse(first['recovery_only'])
        self.assertEqual(self.poll(recover_active=1)['action'], 'idle')
        self.bridge.delivery_seen[aid] = time.time() - 46
        recovered = self.poll(recover_active=1, observe=1)
        self.assertEqual(recovered['attempt_id'], aid)
        self.assertTrue(recovered['recovery_only'])
        self.assertEqual(self.store.get('M-1')['attempts'], 1)
        self.assertEqual(self.store.get('M-2')['state'], 'APPROVED')

    def test_click_permit_is_persistent_and_role_bound(self):
        self.add('M-1')
        aid = self.poll()['attempt_id']
        body = {'delivery_id':aid,'mission_id':'M-1','conversation_url':self.coord}
        self.assertFalse(self.post('/api/autopilot/send_intent',body)['ok'])
        body['conversation_url']=self.worker
        self.assertTrue(self.post('/api/autopilot/send_intent',body)['granted'])
        self.assertFalse(self.post('/api/autopilot/send_intent',body)['granted'])
        self.assertTrue(self.poll(resume_attempt=aid)['recovery_only'])
        other = OrchestratorStore(self.root / 'orch')
        try:
            self.assertFalse(other.claim_send_intent(aid))
        finally:
            other.close()

    def test_uncertain_reports_without_waiting_for_other_agent_and_stays_uncertain(self):
        self.add('M-1'); self.add('M-2','ARHITECT_I')
        aid=self.poll()['attempt_id']
        self.store.mark_dispatched('M-2')
        result=self.post('/api/worker/requeue',{'id':'M-1','attempt_id':aid,'conversation_url':self.worker,'error':'Livrare incertă: idle','capture_telemetry':{'signals':{'hasCopy':False}}})
        self.assertTrue(result['ok'])
        self.assertEqual(self.store.get('M-1')['state'],'UNCERTAIN')
        self.ap.step_once()
        rep=self.ap.pending_report
        self.assertEqual(rep['mission_ids'],['M-1'])
        self.assertIn('UNCERTAIN',rep['text']); self.assertIn('M-2',rep['text'])
        self.assertFalse(self.ap.ack_report(rep['id']))
        self.assertTrue(self.store.claim_send_intent(rep['id'], self.coord))
        self.assertTrue(self.post('/api/coordinator/ingest', dict(report_id=rep['id'], conversation_url=self.coord,
                             structured_only=True, text='{"missions":[],"status":"STANDBY"}'))['ok'])
        self.assertTrue(self.ap.ack_report(rep['id']))
        self.assertEqual(self.store.get('M-1')['state'],'UNCERTAIN')
        self.ap.step_once()
        self.assertIsNone(self.ap.pending_report)
        self.assertEqual(self.store.get('M-2')['state'],'DISPATCHED')
        self.assertEqual(self.store.get('M-1')['attempts'],1)
        self.ap.step_once()
        self.assertIsNone(self.ap.pending_report)

    def test_deferred_report_does_not_block_new_decisions_or_fake_ack(self):
        self.add('M-1'); self.store.mark_dispatched('M-1')
        self.store.record_result('M-1','Complete result')
        self.ap.step_once(); rep=self.ap.pending_report
        self.assertFalse(self.post('/api/autopilot/report_defer',{'report_id':rep['id'],'conversation_url':self.worker})['ok'])
        self.assertTrue(self.post('/api/autopilot/report_defer',{'report_id':rep['id'],'conversation_url':self.coord,'reason':'Newer user turn'})['ok'])
        self.assertEqual(self.store.get('M-1')['state'],'RESULT_READY')
        self.assertEqual(json.loads(self.store.get_setting('deferred_report:'+rep['id']))['text'],rep['text'])
        self.assertFalse(self.ap.ack_report(rep['id']))
        self.assertEqual(self.poll(self.coord)['action'],'watch_coordinator')
        self.ap.step_once()
        consult=self.ap.pending_report
        self.assertTrue(consult['id'].startswith('SYNC-'))
        self.assertEqual(consult['mission_ids'],[])
        self.assertIn(rep['id'],consult['text'])
        self.assertFalse(self.store.get_setting('delivery_intent:'+rep['id']))
        self.assertFalse(self.ap.ack_report(rep['id']))
        self.ap.step_once()
        self.assertEqual(self.ap.pending_report['id'],consult['id'])
        body={'text':json.dumps({'missions':[{'id':'M-NEW','agent':'WORKER_GPT_I','scope':'REVIEW','prompt':'New independent mandate'}]}),'conversation_url':self.coord,'dedup':True}
        self.assertFalse(self.post('/api/coordinator/ingest',dict(body,conversation_url=self.worker))['ok'])
        self.assertTrue(self.post('/api/coordinator/ingest',self.witnessed(body))['ok'])
        self.assertEqual(self.poll()['mission_id'],'M-NEW')
        self.assertEqual(self.store.get('M-1')['state'],'RESULT_READY')
        self.assertFalse(self.store.get_setting('report_reply:'+rep['id']))

    def test_pending_automatic_sync_is_parked_on_explicit_standby(self):
        self.ap.step_once()
        rep=self.ap.pending_report
        self.assertTrue(rep['id'].startswith('SYNC-'))
        reply=dict(text='{"missions":[],"status":"STANDBY"}',
                   conversation_url=self.coord,structured_only=True)
        self.assertTrue(self.post('/api/coordinator/ingest',self.witnessed(reply))['ok'])
        permit=dict(delivery_id=rep['id'],mission_id=rep['id'],conversation_url=self.coord)
        self.assertFalse(self.post('/api/autopilot/send_intent',permit)['ok'])
        self.assertEqual(self.poll(self.coord)['action'],'watch_coordinator')
        self.assertIsNone(self.ap.pending_report)
        self.assertEqual(json.loads(self.store.get_setting('deferred_report:'+rep['id']))['text'],rep['text'])
        self.assertFalse(self.store.get_setting('delivery_intent:'+rep['id']))
        self.assertFalse(self.store.get_setting('report_reply:'+rep['id']))
        self.ap.step_once()
        self.assertIsNone(self.ap.pending_report)
        self.add('M-INDEPENDENT')
        self.assertEqual(self.poll()['mission_id'],'M-INDEPENDENT')

    def test_response_ack_loss_does_not_accept_twice_or_overwrite(self):
        self.add('M-1'); aid=self.poll()['attempt_id']
        payload={'id':'M-1','attempt_id':aid,'conversation_url':self.worker,'response':'Complete','msg_id':'new','prev_msg_id':'old'}
        self.assertFalse(self.post('/api/worker/result',dict(payload,conversation_url=self.coord))['ok'])
        self.assertFalse(self.post('/api/worker/result',dict(payload,attempt_id='wrong'))['ok'])
        self.assertTrue(self.post('/api/worker/result',payload)['ok'])
        self.assertTrue(self.post('/api/worker/result',payload)['deduplicated'])
        self.assertFalse(self.post('/api/worker/requeue',{'id':'M-1','attempt_id':aid,'error':'timeout'})['ok'])
        self.assertEqual(self.store.get('M-1')['state'],'RESULT_READY')

    def test_watchdog_respects_recent_generation_and_escalates_disconnected_attempt(self):
        self.add('M-1'); aid=self.poll()['attempt_id']
        self.store.db.execute('UPDATE missions SET dispatched_at=? WHERE id=?',(time.time()-400,'M-1')); self.store.db.commit()
        self.store._browser_seen[aid]=(time.time()-200,'GENERATION_ACTIVE')
        self.ap.step_once(); self.assertEqual(self.store.get('M-1')['state'],'DISPATCHED')
        self.store._browser_seen[aid]=(time.time()-601,'GENERATION_ACTIVE')
        self.ap.step_once(); self.assertEqual(self.store.get('M-1')['state'],'UNCERTAIN')
        self.assertIn('M-1',self.ap.pending_report['mission_ids'])

    def test_unstructured_automatic_reply_is_saved_without_inventing_missions(self):
        from unittest.mock import patch
        with patch('nexus_orchestrator.extract_missions', side_effect=AssertionError('model must not be called')):
            j = self.post('/api/coordinator/ingest', self.witnessed({'text':'I will review the plan later.', 'conversation_url':self.coord, 'structured_only':True}))
        self.assertTrue(j['ok'])
        self.assertEqual(j['decision']['outcome'],'UNCERTAIN')
        self.assertEqual(self.store.list_missions(),[])
        self.assertTrue(self.store.db.execute("SELECT 1 FROM settings WHERE key LIKE 'coordinator_unstructured:%'").fetchone())

    def test_ack_after_reply_commit_does_not_require_new_send(self):
        self.add('M-1'); self.store.mark_dispatched('M-1'); self.store.record_result('M-1','Complete')
        self.ap.step_once(); rep=self.ap.pending_report
        self.assertTrue(self.store.claim_send_intent(rep['id'],self.coord))
        payload={'report_id':rep['id'],'text':'{"missions":[],"status":"STANDBY"}','conversation_url':self.coord}
        self.assertTrue(self.post('/api/coordinator/ingest',payload)['ok'])
        self.assertTrue(self.poll(self.coord)['reply_saved'])
        self.assertFalse(self.post('/api/autopilot/report_defer',{'report_id':rep['id'],'conversation_url':self.coord})['ok'])
        self.assertTrue(self.post('/api/autopilot/report_ack',{'report_id':rep['id'],'require_saved_reply':True})['ok'])
        self.assertEqual(self.store.get('M-1')['state'],'REPORTED')

if __name__ == '__main__':
    unittest.main()
