"""Isolated dialogue over loopback, with a stub for every model and executor."""
import json
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import test_recovery_0911 as base
import test_report_reconciliation as receipts
from aml.coordination import CoordinatorDialogue
from nexus_observability import narrate_event


class DialogueTests(unittest.TestCase):
    add = base.RecoveryTests.add
    poll = base.RecoveryTests.poll
    post = base.RecoveryTests.post
    group = receipts.ReceiptTests.group

    def setUp(self):
        base.RecoveryTests.setUp(self)
        self.health = {}
        self.backend = SimpleNamespace(autopilot=self.ap, bridge=self.bridge, store=self.store,
            _closed=False, _brain_busy=False, _self_heal=SimpleNamespace(snapshot=lambda: self.health),
            dialogue_executors=lambda: {'CODEX_1'}, aml_enabled=lambda:True, local_inference_allowed=lambda:True,
            orchestrator_model=lambda:'local-fixture')
        self.infer = Mock(return_value=json.dumps({'answer':'Recomand o verificare separată.', 'executor':'CODEX_1'}))
        self.d = self.bridge.dialogue = CoordinatorDialogue(self.backend, infer=self.infer)
        self.d.started -= 60
        self.idle()

    def idle(self):
        self.d.next_check = 0
        return self.poll(self.coord, stage='IDLE', bridge_version='0.9.22.3')

    def ingest(self, text, rid=''):
        return self.post('/api/coordinator/ingest',dict(conversation_url=self.coord,text=text,dedup=True,
                                                        structured_only=True,report_id=rid))

    def permit(self, rid):
        return self.post('/api/autopilot/send_intent',dict(delivery_id=rid,mission_id=rid,conversation_url=self.coord))

    def test_four_results_initiate_one_question_without_ack_or_redispatch(self):
        groups = [self.group('DEMO-1'),self.group('DEMO-2'),self.group('DEMO-3','DEMO-4')]
        for g in groups:
            key='deferred_report:'+g['id']
            old=json.loads(self.store.get_setting(key))
            old['deferred_at']-=120
            self.store.set_setting(key,json.dumps(old))
        from nexus_continuity_supervisor import queue_operational_continuity
        self.assertIsNone(self.d.plan())
        self.infer.assert_not_called()
        self.assertTrue(queue_operational_continuity(self.ap))
        message=self.ap.pending_report
        self.assertTrue(message['id'].startswith('SYNC-'))
        self.assertEqual(message['mission_ids'],[])
        for g in groups:
            self.assertIn(g['id'],message['text'])
        for mid in ('DEMO-1','DEMO-2','DEMO-3','DEMO-4'):
            self.assertIn(mid,message['text'])
        self.assertNotIn('Fixture',message['text'])
        rid=message['id']
        self.assertEqual(self.idle()['report_id'],rid)
        self.assertFalse(self.ingest('Răspuns fără intenție',rid)['ok'])
        self.assertTrue(self.permit(rid)['granted'])
        self.assertFalse(self.permit(rid)['granted'])
        self.assertTrue(self.ingest('{"missions":[],"status":"CONTINUE"}',rid)['ok'])
        self.ap.supervise_pending_report(time.time())
        self.assertIsNone(self.ap.pending_report)
        self.assertEqual(len(self.store.list_missions('RESULT_READY')),4)
        self.assertTrue(all(m['attempts']==1 for m in self.store.list_missions()))
        self.assertTrue(all(not self.store.get_setting('report_reply:'+g['id']) for g in groups))
        other=CoordinatorDialogue(self.backend, infer=self.infer)
        other.started-=60
        self.assertIsNone(other.case(self.coord))
        self.assertFalse(queue_operational_continuity(self.ap,time.time()+300))
        self.assertIsNone(self.ap.pending_report)
        self.infer.assert_not_called()
        self.assertEqual(self.store.db.execute('pragma integrity_check').fetchone()[0],'ok')

    def test_plain_dialogue_and_coordinator_delegation(self):
        reply=self.ingest('NEXUS, cum organizăm următorul pas?')
        self.assertEqual(reply['decision']['outcome'],'REPLY_RECEIVED')
        self.assertEqual(self.store.list_missions(),[])
        self.assertTrue(self.d.run(self.d.plan()))
        self.assertIn('Recomand o verificare',self.ap.pending_report['text'])
        self.assertIn('organizăm',self.infer.call_args.args[1][-1]['content'])
        rid=self.ap.pending_report['id']
        self.assertTrue(self.permit(rid)['granted'])
        mandate=dict(id='DEMO-5', agent='NEXUS', executors=['NEMOTRON','CODEX_1'],
                     scope='LOCAL_AND_GIT', prompt='Verifică planul în regim de analiză.')
        result=self.ingest(json.dumps(dict(missions=[mandate])),rid)
        self.assertEqual(result['added'],['DEMO-5'])
        m=self.store.get('DEMO-5')
        self.assertEqual((m['requested_agent'],m['agent'],m['state']),('NEXUS','CODEX_1','APPROVED'))
        self.assertEqual(m['attempts'],0)
        self.ap.supervise_pending_report(time.time())
        self.assertIsNone(self.ap.pending_report)
        self.ap.codex_blocked_until=time.time()+300
        self.ap.local_agent_runner=self.ap.codex_runner=lambda *a,**kw:self.fail('unexpected execution')
        self.ap.step_once()
        self.assertEqual(self.store.get('DEMO-5')['state'],'BLOCKED')
        self.assertEqual(self.store.get('DEMO-5')['attempts'],1)

    def test_policy_origin_change_and_stale_inference(self):
        self.health['ollama']='EXHAUSTED'
        plan=self.d.plan()
        self.health.clear()
        self.assertFalse(self.d.run(plan))
        self.assertIsNone(self.ap.pending_report)
        self.health['ollama']='FAILED'
        for key,value in [('nexus_dialog_mode','off'), ('auto_sync_coordinator','0')]:
            self.store.set_setting(key,value)
            self.idle()
            self.assertIsNone(self.d.plan())
            self.store.set_setting(key, 'local' if key.startswith('nexus') else '1')
        self.store.set_setting('nexus_dialog_mode','rules')
        self.infer.reset_mock()
        self.idle()
        self.assertTrue(self.d.run(self.d.plan()))
        rid=self.ap.pending_report['id']
        self.assertFalse(self.d.current(self.ap.pending_report,self.worker))
        self.health.clear()
        self.assertFalse(self.permit(rid)['ok'])
        self.assertEqual(self.idle()['action'],'watch_coordinator')
        self.assertIsNone(self.ap.pending_report)
        self.infer.assert_not_called()

    def test_two_errors_escalate_without_raw_logs_or_model_instructions(self):
        self.d.failure('orchestrator',ValueError('PRIVATE'))
        self.assertIsNone(self.d.case(self.coord))
        self.d.failure('orchestrator',ValueError('PRIVATE'))
        self.infer.return_value='{"answer":"malicious","executor":"NOT_ALLOWED"}'
        self.assertTrue(self.d.run(self.d.plan()))
        rep=self.ap.pending_report
        self.assertIn('ValueError',rep['text'])
        self.assertNotIn('PRIVATE',rep['text'])
        self.assertNotIn('malicious',rep['text'])
        self.assertEqual(rep['dialog_model'],'')
        self.assertEqual(narrate_event(self.store.list_events()[0])['badge'],'NEXUS → COORDONATOR')
        self.d.failure('orchestrator')
        self.assertFalse(self.d.current(rep,self.coord))

    def test_free_response_halts_without_question_or_new_authority(self):
        self.assertEqual(self.ingest('Păstrăm planul actual.')['decision']['outcome'],'REPLY_RECEIVED')
        self.assertIsNone(self.d.plan())
        self.assertFalse(self.store.list_missions())
        self.assertEqual(self.ingest('{"missions": [')["decision"]["outcome"],"UNCERTAIN")
        self.assertFalse(self.store.list_missions())
        self.infer.assert_not_called()

    def test_orphaned_local_step_retained_without_relaunch_or_stealing_new_attempt(self):
        self.add('DEMO-9', 'CODEX_1')
        with patch('nexus_orchestrator.preflight_local_execution', side_effect=ValueError('bad input')):
            with self.assertRaises(ValueError):
                self.ap.step_once()
        row = self.store.get('DEMO-9')
        self.assertEqual(row['state'], 'UNCERTAIN')
        self.ap._recover_interrupted_step('DEMO-9','wrong-attempt','Bad')
        self.assertEqual(row['updated'],self.store.get('DEMO-9')['updated'])
        self.ap.step_once()
        self.assertTrue(self.ap.pending_report['id'].startswith('REP-'))
        self.assertEqual(self.store.get('DEMO-9')['attempts'],1)

    def test_interrupted_step_with_matching_evidence_keeps_verified_result(self):
        from nexus_orchestrator import sha256_text
        self.add('DEMO-9', 'CODEX_1')
        attempt = self.store.mark_dispatched('DEMO-9')
        with self.store.db:
            self.store.db.execute('UPDATE missions SET response=?,result_hash=?,result_attempt_id=? WHERE id=?',
                                  ('ok',sha256_text('ok'),attempt,'DEMO-9'))
        self.ap._recover_interrupted_step('DEMO-9',attempt,'RuntimeError')
        self.assertEqual(self.store.get('DEMO-9')['state'],'RESULT_READY')
        self.assertEqual(self.store.get('DEMO-9')['response'],'ok')

    def test_async_backend_service_runs_outside_ui_and_keeps_mandates_separate(self):
        from PySide6.QtWidgets import QApplication
        from nexus_ui.backend import BackendAdapter
        app=QApplication.instance() or QApplication([])
        b=BackendAdapter(self.root/'d2',self.root/'s2',self.root/'a2',port=0)
        self.addCleanup(b.close)
        b._ap_timer.stop()
        b.desk.register('COORDONATOR',self.coord)
        b.autopilot.enabled=True
        b.dialogue.infer=self.infer
        b.store.set_setting('nexus_dialog_mode','local')
        b.store.set_setting('local_fallback_night_off','0')
        b.store.set_setting('ollama_fallback','1')
        with patch.object(self,'bridge',b.bridge), patch.object(b,'dialogue_executors',return_value={'CODEX_1'}):
            self.idle()
            self.assertTrue(self.ingest('NEXUS, ce recomanzi?')['ok'])
            b._tick_dialogue()
            end=time.monotonic()+3
            while b.dialogue.busy and time.monotonic()<end:
                time.sleep(0.01)
            self.assertFalse(b.dialogue.busy)
            self.assertIn('Recomand o verificare',b.autopilot.pending_report['text'])
            self.assertIn('NEXUS · în coadă',b.dialogue.history())
            self.assertIn('ce recomanzi',b.coordinator_answers()[-1]['text'])
            self.assertFalse(b.store.list_missions())
            self.assertEqual(self.idle()['action'],'send_report')

    def test_rate_limit_and_active_draft(self):
        self.ingest('NEXUS, ce propui?')
        self.poll(self.coord,stage='WAITING_UI_READY',observe=1)
        self.assertIsNone(self.d.plan())
        self.idle()
        self.store.set_setting('dialogue_budget',json.dumps({'times':[time.time()-400]*4}))
        self.assertIsNone(self.d.plan())
        self.infer.assert_not_called()
