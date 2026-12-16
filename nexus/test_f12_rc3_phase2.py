"""F12 RC3 phase 2: synthetic direct requests, replacement lineage and historical recovery."""
import hashlib
import json
import unittest

from nexus_ollama import try_parse_json_missions
from nexus_operational_requests import operational_request_types, operational_report
from nexus_continuity_supervisor import recover_current_historical
import test_report_reconciliation as receipts
import test_f12_rc3_continuity as phase1


class ReplacementTests(unittest.TestCase):
    setUp = phase1.ContinuityTests.setUp
    mission = phase1.ContinuityTests.mission

    def replacement(self, mid, prior, prompt='same task'):
        return dict(id=mid, agent='ARHITECT_II', scope='REVIEW',
                    prompt=prompt, supersedes=prior)

    def test_explicit_replacement_of_reported_prompt_and_chain(self):
        self.mission('M-1', 'same task')
        self.store.record_result('M-1', 'failed', state='FAILED')
        self.store.mark_reported(['M-1'])
        for mid, prior in [('M-2', 'M-1'), ('M-3', 'M-2')]:
            raw = json.dumps(dict(missions=[self.replacement(mid, prior)]))
            parsed = try_parse_json_missions(raw)
            self.assertEqual(parsed['missions'][0]['supersedes'], prior)
            res = self.store.add_missions(parsed['missions'], source='bridge:json_direct',
                                          auto_approve=True)
            self.assertEqual(res['added'], [mid])
            self.assertEqual(self.store.get_setting('mission_replaced_by:'+prior), mid)
            self.assertEqual(self.store.get_setting('mission_supersedes:'+mid), prior)
            self.store.record_result(mid, 'done', state='RESULT_READY')
            self.store.mark_reported([mid])
        self.assertEqual(self.store.get('M-1')['state'], 'REPORTED')
        self.assertEqual(len(self.store.list_missions()), 3)

    def test_new_id_without_lineage_is_not_retry_authority(self):
        self.mission('M-1', 'same task')
        self.store.record_result('M-1', 'done', state='RESULT_READY')
        self.store.mark_reported(['M-1'])
        row = self.replacement('M-2', 'M-1')
        del row['supersedes']
        res = self.store.add_missions([row], source='bridge:json_direct', auto_approve=True)
        self.assertEqual(res['skipped'], ['M-2'])

    def test_uncertain_predecessor_cannot_be_replayed(self):
        self.mission('M-1', 'same task')
        self.store.record_result('M-1', '', state='UNCERTAIN')
        with self.assertRaises(ValueError):
            self.store.add_missions([self.replacement('M-2', 'M-1')],
                                    source='bridge:json_direct', auto_approve=True)
        self.assertIsNone(self.store.get('M-2'))
        self.assertEqual(self.store.get('M-1')['state'], 'UNCERTAIN')

    def test_missing_predecessor_resolved_by_registered_replacement(self):
        from nexus_continuity_supervisor import queue_operational_continuity
        self.store.add_missions([self.replacement('M-127', 'M-126')],
                                source='bridge:json_direct', auto_approve=True)
        self.store.set_setting('coordinator_last_receipt',
                               json.dumps(dict(pending_missing=['M-126'])))
        self.assertFalse(queue_operational_continuity(self.ap, 1000))
        self.assertEqual(self.store.get_setting('mission_replaced_by:M-126'), 'M-127')


class DirectRequestTests(unittest.TestCase):
    def test_five_types_without_worker_mission(self):
        cases = {
            'Ce misiuni au rămas nerezolvate?': 'mission_status',
            'Ce rezultate nu au ajuns la Coordonator?': 'report_status',
            'Ce agenți au conversațiile epuizate?': 'conversation_status',
            'De ce nu mai progresează proiectul?': 'progress_status',
            'Câtă cotă mai are Codex?': 'executor_status',
        }
        for question, kind in cases.items():
            with self.subTest(question=question):
                self.assertIn(kind, operational_request_types(question))
        self.assertEqual(operational_request_types(json.dumps(dict(
            missions=[dict(prompt='Ce misiuni au rămas nerezolvate?')]))), [])
        self.assertEqual(operational_request_types(json.dumps(dict(
            missions=[], nexus_request=dict(type='report_status')))), ['report_status'])
        self.assertEqual(operational_request_types(json.dumps(dict(
            missions=[], nexus_request=dict(type='execute_shell')))), [])


class HistoricalCurrentTests(unittest.TestCase):
    setUp = receipts.ReceiptTests.setUp
    add = receipts.ReceiptTests.add
    poll = receipts.ReceiptTests.poll
    post = receipts.ReceiptTests.post
    group = receipts.ReceiptTests.group
    response = receipts.ReceiptTests.response

    def test_later_current_pending_reference_recovers_exact_mandate(self):
        rep = self.group('DEMO-1')
        body = json.dumps(dict(missions=[dict(id='M-126', agent='WORKER_GPT_I',
                    scope='REVIEW', prompt='Complete synthetic fixture')]))
        self.assertTrue(self.post('/api/coordinator/ingest',dict(
            text='{"missions":[],"status":"CONTINUE","reason":"Newer turn"}',
            conversation_url=self.coord,structured_only=True))['ok'])
        self.assertTrue(self.response(rep, body)['deferred_reply'])
        self.assertIsNone(self.store.get('M-126'))
        self.assertFalse(recover_current_historical(self.ap, self.desk))
        current = json.dumps(dict(missions=[], pending_missions=['M-126'],
                                  status='CONTINUE', roadmap_complete=False))
        self.assertTrue(self.post('/api/coordinator/ingest', dict(
            text=current, structured_only=True, conversation_url=self.coord))['ok'])
        self.assertTrue(recover_current_historical(self.ap, self.desk))
        self.assertEqual(self.store.get('M-126')['state'], 'APPROVED')
        self.assertEqual(self.store.get('DEMO-1')['state'], 'REPORTED')
        self.assertFalse(recover_current_historical(self.ap, self.desk))
        self.assertEqual(self.store.get('M-126')['attempts'], 0)

    def test_operator_stop_or_stale_hash_prevents_recovery(self):
        rep = self.group('DEMO-1')
        body = json.dumps(dict(missions=[dict(id='M-126', agent='WORKER_GPT_I',
                    scope='REVIEW', prompt='Complete synthetic fixture')]))
        self.assertTrue(self.post('/api/coordinator/ingest',dict(
            text='{"missions":[],"status":"CONTINUE","reason":"Newer turn"}',
            conversation_url=self.coord,structured_only=True))['ok'])
        self.assertTrue(self.response(rep, body)['deferred_reply'])
        self.store.set_setting('coordinator_last_receipt', json.dumps(dict(
            pending_missing=['M-126'], status='CONTINUE', outcome='WAITING',
            receipt_hash='old')))
        self.store.set_setting('coordinator_last_hash', 'new')
        self.assertFalse(recover_current_historical(self.ap, self.desk))
        self.assertTrue(self.post('/api/coordinator/ingest',dict(
            text='{"missions":[],"status":"STOP","pending_missions":["M-126"]}',
            conversation_url=self.coord,structured_only=True))['ok'])
        self.assertFalse(recover_current_historical(self.ap,self.desk))
        self.assertIsNone(self.store.get('M-126'))
        self.ap.enabled = False
        self.assertFalse(recover_current_historical(self.ap, self.desk))
        self.assertIsNone(self.store.get('M-126'))


    def test_late_uncertain_report_ack_keeps_uncertain_state(self):
        self.add('DEMO-1')
        self.store.mark_dispatched('DEMO-1')
        self.store.record_result('DEMO-1', '', state='UNCERTAIN', error='fixture timeout')
        self.ap.step_once()
        rep = self.ap.pending_report
        self.assertIn('DEMO-1', rep['mission_ids'])
        self.assertTrue(self.store.claim_send_intent(rep['id'], self.coord))
        self.assertTrue(self.ap.defer_pending_report(rep['id'], 'fixture timeout'))
        self.assertTrue(self.response(rep, '{"missions": []}')['reconciled'])
        self.assertEqual(self.store.get('DEMO-1')['state'], 'UNCERTAIN')
        self.assertTrue(self.store.get_setting('report_reply:' + rep['id']))
        self.assertTrue(self.store.report_held(self.store.get('DEMO-1')))
        self.assertNotIn(rep['id'], self.store.deferred_report_context())


if __name__ == '__main__':
    unittest.main()
