"""Offline checks for ambiguous deliveries. Uses loopback on a random port and synthetic stores."""
import json
import sqlite3
import time
import unittest
from unittest.mock import patch
import test_recovery_0911 as base
import nexus_orchestrator as nx


class ReceiptTests(unittest.TestCase):
    setUp = base.RecoveryTests.setUp
    add = base.RecoveryTests.add
    poll = base.RecoveryTests.poll
    post = base.RecoveryTests.post

    def group(self, *mids):
        for mid in mids:
            self.add(mid)
            self.store.mark_dispatched(mid)
            self.store.record_result(mid, 'Fixture ' + mid)
        self.ap.step_once()
        r = self.ap.pending_report
        self.assertEqual(set(r['mission_ids']), set(mids))
        permit=self.post('/api/autopilot/send_intent',dict(delivery_id=r['id'],mission_id=r['id'],conversation_url=self.coord))
        self.assertTrue(permit['granted'])
        self.assertTrue(self.ap.defer_pending_report(r['id'], 'timeout'))
        return r

    def response(self, rep, text, **overrides):
        payload = dict(text=text, report_id=rep['id'], historical=True, structured_only=True,
                       msg_id='reply-'+rep['id'], prev_msg_id='prior-'+rep['id'], prompt=rep['text'], conversation_url=self.coord)
        return self.post('/api/coordinator/ingest', {**payload, **overrides})

    def test_passive_request_respects_mapping_idle_and_does_not_ack_diagnostics(self):
        rep = self.group('DEMO-1')
        rid = rep['id']
        status = lambda: self.bridge.report_scan_status(self.coord, rid)
        self.assertEqual(status(), 'OFFLINE')
        self.assertEqual(self.bridge.request_history_scan(self.coord), 1)
        with self.assertRaises(ValueError):
            self.bridge.request_history_scan(self.worker)
        self.assertFalse(self.poll(self.coord).get('historical_reports'))
        self.assertEqual(status(), 'OLD_BRIDGE')
        v = {'bridge_version': '0.9.22.3'}
        self.assertFalse(self.poll(self.coord, observe=1, **v).get('historical_reports'))
        self.assertEqual(status(), 'BUSY')
        self.assertFalse(self.poll(self.worker, report_checks=rid+':DUPLICATE', **v).get('historical_reports'))
        data = self.poll(self.coord, **v)
        self.assertEqual(data['action'], 'watch_coordinator')
        self.assertEqual([item['id'] for item in data['historical_reports']], [rid])
        self.assertFalse(self.poll(self.coord, report_checks=rid+':NOT_VISIBLE', **v).get('historical_reports'))
        self.assertEqual(status(), 'NOT_VISIBLE')
        self.poll(self.coord, report_checks=rid+':CONFIRMED', **v)
        self.assertEqual(status(), 'NOT_VISIBLE')
        self.assertIsNone(self.ap.pending_report)
        self.assertEqual(self.store.get('DEMO-1')['state'], 'RESULT_READY')
        self.assertFalse(self.store.get_setting('report_reply:' + rid))
        self.assertFalse(self.store.claim_send_intent(rid, self.coord))
        self.assertEqual(self.bridge.request_history_scan(self.coord), 1)
        self.assertEqual(status(), 'WAITING')
        self.assertIn('historical_reports', self.poll(self.coord, **v))
        self.assertTrue(self.response(rep, 'Am primit raportul.')['reconciled'])
        self.assertEqual(self.bridge.request_history_scan(self.coord), 0)

    def test_manual_scan_expires_and_cannot_override_off_or_a_pending_report(self):
        self.group('DEMO-1')
        self.assertEqual(self.bridge.request_history_scan(self.coord), 1)
        with patch.object(nx.time, 'monotonic', return_value=time.monotonic()+80):
            self.assertFalse(self.poll(self.coord, bridge_version='0.9.22.3').get('historical_reports'))
        self.ap.enabled = False
        with self.assertRaises(ValueError):
            self.bridge.request_history_scan(self.coord)
        self.ap.enabled = True
        self.ap.queue_operator_coordinator_message('altă întrebare')
        with self.assertRaises(ValueError):
            self.bridge.request_history_scan(self.coord)

    def test_long_request_opens_review_without_external_delivery(self):
        from nexus_ui.report_diagnostic import report_action_request
        self.assertTrue(report_action_request(
            'NEXUS — recuperare operațională\nSunt patru rezultate restante.\n'
            '1. Procesează rezultatele amânate și verifică primirea de către Coordonator.\n'
            'Nu relansa misiunile asociate și nu dubla raportarea.'))
        self.assertTrue(report_action_request('Rezolvă cele 4 rapoarte blocate.'))
        self.assertTrue(report_action_request('Verifică restanțele'))
        for s in ('De ce sunt patru rapoarte amânate?', 'Nu trimite rapoartele către Coordonator.',
                  'Cum verific rapoartele restante?', '„Trimite rezultatele Coordonatorului”'):
            self.assertFalse(report_action_request(s))

    def test_four_results_three_groups_no_replay_and_restart(self):
        reports = [self.group('DEMO-1'), self.group('DEMO-2'), self.group('DEMO-3', 'DEMO-4')]
        self.assertEqual(len(self.poll(self.coord, scan_reports=1)['historical_reports']), 3)
        self.assertFalse(self.poll(self.coord, scan_reports=1, observe=1).get('historical_reports'))
        self.assertIsNone(self.ap.pending_report)
        self.assertTrue(all(not self.store.get_setting('report_reply:'+r['id']) for r in reports))
        for report, txt in zip(reports, ('{"missions":[]}', 'Am primit raportul.', '{"status":"STANDBY","missions":[]}')):
            self.assertFalse(self.store.claim_send_intent(report['id'], self.coord))
            self.assertTrue(self.response(report, txt)['reconciled'])
            self.assertTrue(self.response(report, txt)['deduplicated'])
        self.assertEqual(self.poll(self.coord, scan_reports=1)['historical_reports'], [])
        self.bridge.stop()
        self.store.close()
        db = nx.OrchestratorStore(self.root/'orch')
        self.addCleanup(db.close)
        self.assertIsNone(nx.AutopilotController(db, background=False).pending_report)
        self.assertEqual(len(db.list_missions('REPORTED')), 4)
        self.assertEqual(sum(e['event']=='DEFERRED_REPLY_RECONCILED' for e in db.list_events()), 3)
        self.assertTrue(all(m['attempts']==1 and not db.report_held(m) for m in db.list_missions()))
        self.assertEqual(db.db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')

    def test_failed_second_update_rolls_back_first_receipt_and_import(self):
        r = self.group('DEMO-1', 'DEMO-2')
        rid = r['id']
        txt = '{"missions":[{"id":"DEMO-3","agent":"WORKER_GPT_I","scope":"REVIEW","prompt":"Third"}]}'
        second = r['mission_ids'][1]
        with self.store.db:
            self.store.db.execute(f"""CREATE TRIGGER fail_second BEFORE UPDATE ON missions
                WHEN NEW.id='{second}' AND NEW.state='REPORTED' BEGIN SELECT RAISE(ABORT,'fixture'); END""")
        # Live watch-only evidence must not acknowledge a deferred group.
        self.assertTrue(self.response(r,txt,historical=False)['deferred_reply'])
        prior_receipt=self.store.get_setting('coordinator_last_receipt')
        prior_hash=self.store.get_setting('coordinator_last_hash')
        failed=self.response(r,txt)
        self.assertFalse(failed['ok'])
        self.assertIn('fixture',failed['error'])
        self.assertEqual(self.store.get_setting('coordinator_last_receipt'),prior_receipt)
        self.assertEqual(self.store.get_setting('coordinator_last_hash'),prior_hash)
        self.assertFalse(self.store.get_setting('report_reply:'+rid))
        self.assertIsNone(self.store.get('DEMO-3'))
        self.assertTrue(self.store.held_report_current(r))
        self.assertEqual(len(self.store.list_missions('REPORTED')),0)
        import hashlib
        digest=hashlib.sha256(txt.encode()).hexdigest()
        self.assertEqual(self.store.get_setting('deferred_reply:'+rid+':'+digest),txt)
        self.assertTrue(self.store.get_setting('historical_reply:'+rid+':'+digest))
        with self.store.db:
            self.store.db.execute('DROP TRIGGER fail_second')
        self.assertTrue(self.response(r,txt)['reconciled'])
        self.assertEqual(len(self.store.list_missions('REPORTED')),2)
        self.assertEqual(self.store.get('DEMO-3')['state'],'APPROVED')
        self.assertEqual(self.store.get('DEMO-3')['attempts'],0)
        self.assertTrue(self.response(r,txt)['deduplicated'])

    def test_stale_origin_prompt_turn_and_changed_group_stop_recovery(self):
        r = self.group('DEMO-1','DEMO-2')
        # response() now uses report-scoped IDs; a stale turn must match its
        # actual prev_msg_id, not the old global fixture literal "prior".
        for label, change in (
                ('wrong_origin', dict(conversation_url=self.worker)),
                ('wrong_prompt', dict(prompt='wrong')),
                ('previous_turn', dict(msg_id='prior-'+r['id']))):
            with self.subTest(case=label):
                self.assertFalse(self.response(r,'{"missions":[]}',**change)['ok'])
                self.assertFalse(self.store.get_setting('report_reply:'+r['id']))
                self.assertTrue(self.store.held_report_current(r))
                self.assertEqual(len(self.store.list_missions('RESULT_READY')),2)
        self.store.record_result('DEMO-2','changed')
        self.assertFalse(self.response(r,'{"missions":[]}')['ok'])
        self.assertFalse(self.store.get_setting('report_reply:'+r['id']))
        self.assertEqual(len(self.store.list_missions('RESULT_READY')),2)

    def test_old_orders_contradictions_and_damaged_json_never_auto_run(self):
        for i,txt in enumerate(('{"missions":[', '{"missions":[],"roadmap_complete":true,"status":"BLOCKED"}',
                '{"missions":[{"id":"NEW-1","agent":"WORKER_GPT_I","scope":"REVIEW","prompt":"Next"}]}',
                'Nu este clar ce a ajuns.')):
            r = self.group(f'DEMO-{i}')
            # A newer authorized turn makes the original send baseline stale.
            newer=json.dumps(dict(missions=[],status='CONTINUE',reason='Newer turn '+str(i)))
            self.assertTrue(self.post('/api/coordinator/ingest',dict(text=newer,
                conversation_url=self.coord,structured_only=True))['ok'])
            self.assertTrue(self.response(r,txt)['deferred_reply'])
            self.assertFalse(self.store.get_setting('report_reply:'+r['id']))
            self.assertFalse(self.post('/api/coordinator/ingest',dict(source_delivery=r['id'], text=txt,
                              conversation_url=self.coord, structured_only=True))['ok'])
            self.assertFalse(self.response(r,txt,historical=False)['ok'])
            self.assertIsNone(self.store.get('NEW-1'))
            self.assertTrue(self.store.held_report_current(r))
        self.assertFalse(self.poll(self.coord,scan_reports=1)['historical_reports'])

    def test_question_and_plain_answer_without_inference_or_early_ack(self):
        self.assertTrue(self.ap.queue_operator_coordinator_message('Care este prioritatea?')[0])
        r = self.ap.pending_report
        self.assertFalse(self.post('/api/autopilot/report_ack', {'report_id':r['id']})['ok'])
        self.assertFalse(self.response(r,'Am primit.',historical=False)['ok'])
        self.assertTrue(self.store.claim_send_intent(r['id'],self.coord))
        with patch.object(nx,'extract_missions',side_effect=AssertionError):
            res = self.response(r, 'Prioritatea este verificarea.',historical=False)
        self.assertEqual(res['decision']['outcome'],'REPLY_RECEIVED')
        self.ap.supervise_pending_report(time.time())
        self.assertIsNone(self.ap.pending_report)
        self.assertEqual(json.loads(self.store.get_setting('coordinator_operator_reply'))['text'],'Prioritatea este verificarea.')
        self.assertEqual(self.store.list_missions(),[])

    def test_confirmed_summary_survives_restart_and_later_message(self):
        from nexus_ui.backend import BackendAdapter
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        self.add('DEMO-1')
        self.store.mark_dispatched('DEMO-1')
        self.store.record_result('DEMO-1','fixture')
        self.ap.step_once()
        r = self.ap.pending_report
        self.store.claim_send_intent(r['id'],self.coord)
        self.assertTrue(self.response(r,'{"missions":[]}',historical=False)['ok'])
        self.ap.supervise_pending_report(time.time())
        self.ap.queue_operator_coordinator_message('altă întrebare')
        self.bridge.stop()
        self.store.close()
        self.desk.close()
        backend = BackendAdapter(self.root/'desk', self.root/'orch', self.root/'aml', start_bridge=False)
        self.addCleanup(backend.close)
        status = backend.coordinator_report_status(r['id'])
        self.assertEqual(status['phase'],'RESPONSE_CONFIRMED')
        self.assertEqual(status['mission_ids'],['DEMO-1'])
        self.assertFalse(status['can_first_send'] or status['can_recover'])
        self.assertTrue(backend.autopilot.pending_report['id'].startswith('OPMSG-'))

    def test_corrupt_pending_report_is_not_overwritten_on_restart(self):
        self.store.set_setting('pending_report_json','{"incomplete":')
        ap = nx.AutopilotController(self.store,background=False)
        ap.set_enabled(True)
        self.assertFalse(ap.enabled)
        self.assertTrue(ap.report_load_error)
        self.assertFalse(ap.queue_operator_coordinator_message('fixture')[0])
        self.assertEqual(self.store.get_setting('pending_report_json'),'{"incomplete":')

    def test_malformed_current_reply_is_held_without_ack(self):
        self.add('DEMO-1')
        self.store.mark_dispatched('DEMO-1')
        self.store.record_result('DEMO-1','fixture')
        self.ap.step_once()
        r = self.ap.pending_report
        self.store.claim_send_intent(r['id'],self.coord)
        self.assertFalse(self.response(r,'{"missions":[',historical=False)['ok'])
        self.assertTrue(self.store.held_report_current(r))
        self.assertFalse(self.post('/api/autopilot/report_ack', {'report_id':r['id']})['ok'])
        self.assertIsNone(self.ap.pending_report)

    def test_night_policy_blocks_fallback_and_local_inference(self):
        from nexus_opencode_project import Result
        self.store.add_missions([dict(id='DEMO-1',agent='CODEX_1',scope='LOCAL_AND_GIT',
            prompt='Explain feedback control.')],auto_approve=True)
        self.store.set_setting('local_fallback_night_off','1')
        self.store.set_setting('opencode_text_fallback','1')
        self.store.set_setting('ollama_fallback','1')
        self.ap.codex_blocked_until = time.time()+900
        self.ap.codex_runner=lambda *a,**kw:self.fail('unexpected Codex')
        self.ap.local_agent_runner=lambda *a,**kw:self.fail('unexpected fallback')
        with patch('nexus_orchestrator.time.localtime') as lt, patch('nexus_ollama._post_json') as call, patch(
                'nexus_opencode_host.run_host',return_value=Result('BLOCKED','NONE',True,'QUOTA_COOLDOWN')) as host:
            lt.return_value.tm_hour = 23
            self.ap.step_once()
            host.assert_called_once()
            self.assertEqual(self.store.get('DEMO-1')['state'],'BLOCKED')
            self.ap.step_once()
            call.assert_not_called()
        self.assertEqual(self.ap.pending_report['mission_ids'],['DEMO-1'])
        self.assertIn('BLOCKED',self.ap.pending_report['text'])
        self.assertIn('QUOTA_COOLDOWN',self.ap.pending_report['text'])
        self.assertFalse(self.store.get_setting('report_reply:'+self.ap.pending_report['id']))
