"""Offline delivery regression tests. No real model, browser or executor."""
import hashlib
import json
import tempfile
import threading
import time
import unittest

import test_nx212_delivery_reliability as delivery
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from aml.coordination import CoordinatorDialogue, QUOTA_INTERVAL
from nexus_ollama import format_raw_report
from nexus_operational_requests import operational_report, recent_activity
from nexus_orchestrator import AutopilotController, OrchestratorStore

ORIGIN = 'https://chatgpt.com/c/fixture-coordinator'


class CoordinatorTransportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = OrchestratorStore(Path(tmp.name) / 'data')
        self.addCleanup(self.store.close)
        self.now = time.time()
        self.backend = SimpleNamespace(
            store=self.store, _closed=False, _self_heal=SimpleNamespace(snapshot=lambda: {}),
            bridge=SimpleNamespace(_trace_lock=threading.Lock(), tab_polls={}))
        self.restart()

    def restart(self):
        self.ap = self.backend.autopilot = AutopilotController(self.store, background=False)
        self.ap.set_enabled(True)
        self.dialog = CoordinatorDialogue(self.backend, clock=lambda: self.now,
                                          infer=Mock(side_effect=AssertionError('unexpected inference')))

    def plan(self):
        self.backend.bridge.tab_polls['COORDONATOR'] = dict(
            action='watch_coordinator', stage='IDLE', url=ORIGIN, ts=self.now)
        self.dialog.next_check = 0
        return self.dialog.plan()

    def ask(self, suffix=''):
        text = 'Ce rezultate nu au ajuns la Coordonator? ' + suffix
        digest = hashlib.sha256(text.encode()).hexdigest()
        self.store.set_setting('coordinator_last_hash', digest)
        self.dialog.observe(text, digest, ORIGIN, None, 'REPLY_RECEIVED')

    def complete(self, mid='NZ-156', state='RESULT_READY', error=None):
        self.store.add_missions([dict(id=mid, agent='CODEX_2', scope='REVIEW',
                                      prompt='Review '+mid)], auto_approve=True)
        self.store.mark_dispatched(mid)
        self.store.record_result(mid, 'Raport complet\n' + mid if not error else '',
                                 state=state, error=error)

    def queue(self):
        self.ap._queue_results(threading.Event(), self.now)
        return self.ap.pending_report

    def test_result_beats_snapshot_and_groups_exact_bodies(self):
        self.ask()
        plan = self.plan()
        self.complete()
        self.complete('NZ-157')
        self.assertFalse(self.dialog.run(plan))
        self.assertIsNone(self.plan())
        rep = self.queue()
        self.assertEqual(set(rep['mission_ids']), {'NZ-156','NZ-157'})
        for mid in rep['mission_ids']:
            self.assertIn('Raport complet\n'+mid, rep['text'])
            self.assertEqual(self.store.get(mid)['state'], 'RESULT_READY')
        self.assertNotIn('Cote executori', rep['text'])
        self.assertNotIn('executor_resources_v1', rep['text'])

    def test_unsent_dialog_yields(self):
        self.ask()
        self.assertTrue(self.dialog.run(self.plan()))
        old = self.ap.pending_report
        self.complete()
        self.assertFalse(self.dialog.current(old, ORIGIN))
        self.ap.supervise_pending_report(self.now)
        self.assertIsNone(self.ap.pending_report)
        self.assertTrue(self.store.get_setting('deferred_report:'+old['id']))
        self.assertTrue(self.queue()['id'].startswith('REP-'))

    def test_intent_never_replayed_or_falsely_acknowledged(self):
        self.ask()
        self.dialog.run(self.plan())
        old = self.ap.pending_report
        rid = old['id']
        self.store.claim_send_intent(rid, ORIGIN, report=old)
        self.complete()
        self.ap.supervise_pending_report(self.now)
        self.assertEqual(self.ap.pending_report, old)
        self.ap.defer_pending_report(rid, 'RECOVERY_PENDING')
        self.now += 180
        self.restart()
        self.assertFalse(self.store.claim_send_intent(rid, ORIGIN))
        self.assertFalse(self.store.get_setting('report_reply:'+rid))
        self.assertEqual(self.queue()['mission_ids'], ['NZ-156'])

    def test_same_question_and_duplicate_snapshot_do_not_loop(self):
        self.ask()
        self.assertTrue(self.dialog.run(self.plan()))
        self.ap.defer_pending_report(self.ap.pending_report['id'], 'RECOVERY_PENDING')
        self.now += 160
        self.restart()
        self.assertIsNone(self.plan())
        self.ask('Te rog.')
        self.assertFalse(self.dialog.run(self.plan()))
        self.assertIsNone(self.ap.pending_report)
        self.assertIsNone(self.plan())

    def test_old_request_expires(self):
        self.ask()
        self.now += 1000
        self.assertIsNone(self.plan())

    def test_only_current_held_groups_are_outstanding(self):
        self.complete()
        rep = self.queue()
        self.ap.defer_pending_report(rep['id'], 'RECOVERY_PENDING')
        for rid in ['DLG-old','SYNC-old','REVIEW-old','REP-stale']:
            self.store.set_setting('deferred_report:'+rid, json.dumps(
                dict(id=rid, mission_ids=['NZ-156'] if rid.startswith('REP') else [],
                     result_versions={'NZ-156': 1})))
        view = operational_report(self.backend, ['report_status'])
        self.assertIn(rep['id'], view)
        self.assertNotIn('-old', view)
        self.assertNotIn('REP-stale', view)
        self.assertIn('pregătite local (0)', view)
        self.assertTrue(self.store.get_setting('deferred_report:DLG-old'))
        self.store.set_setting('coordinator_report_archive:'+rep['id'], '1')
        self.assertNotIn(rep['id'], operational_report(self.backend, ['report_status']))

    def test_periodic_quota_shared_cooldown_and_standby(self):
        self.now += QUOTA_INTERVAL - 1
        self.assertIsNone(self.plan())
        self.now += 1
        with patch('aml.coordination.quota_bulletin', return_value='Cote executori'):
            self.assertTrue(self.dialog.run(self.plan()))
        rep = self.ap.pending_report
        self.assertEqual(rep['mission_ids'], [])
        self.assertTrue(self.dialog.current(rep, ORIGIN))
        self.now += 30
        with patch('nexus_orchestrator.time.time',return_value=self.now):
            self.store.claim_send_intent(rep['id'], ORIGIN, report=rep)
        self.ap.defer_pending_report(rep['id'], 'RECOVERY_PENDING')
        self.restart()
        self.now += QUOTA_INTERVAL - 1
        self.assertIsNone(self.plan())
        self.now += 1
        self.store.set_setting('coordinator_last_receipt','{"status":"STANDBY"}')
        self.assertIsNone(self.plan())
        self.store.set_setting('coordinator_last_receipt','{"status":"CONTINUE"}')
        self.assertTrue(self.plan()[1]['periodic'])

    def test_restart_finishes_exact_receipt_once(self):
        self.complete()
        rep = self.queue()
        rid = rep['id']
        self.store.claim_send_intent(rid, ORIGIN, report=rep)
        self.restart()
        self.assertEqual(self.ap.pending_report['id'], rid)
        self.assertFalse(self.ap.ack_report(rid))
        body = 'Am primit.'
        digest = hashlib.sha256(body.encode()).hexdigest()
        self.store.add_missions([], report_reply=('report_reply:'+rid, digest), reply_text=body)
        self.restart()
        self.assertIsNone(self.ap.pending_report)
        self.assertEqual(self.store.get('NZ-156')['state'], 'REPORTED')
        self.restart()
        self.assertEqual(self.store.db.execute("SELECT COUNT(*) FROM events WHERE event='REPORTED'").fetchone()[0], 1)

    def test_uncertain_receipt_keeps_uncertainty(self):
        self.complete(state='UNCERTAIN',error='timeout')
        rep = self.queue()
        self.store.claim_send_intent(rep['id'], ORIGIN, report=rep)
        self.store.add_missions([],report_reply=('report_reply:'+rep['id'],hashlib.sha256(b'OK').hexdigest()),reply_text='OK')
        self.restart()
        self.assertEqual(self.store.get('NZ-156')['state'],'UNCERTAIN')
        self.assertTrue(self.store.report_held(self.store.get('NZ-156')))

    def test_recent_result_is_not_a_quota_reading(self):
        self.complete()
        self.assertIn('rezultat local', recent_activity(self.store,time.time())['CODEX_2'])
        self.complete('NZ-157','FAILED','SyntaxError')
        self.assertIn('eroare de execuție', recent_activity(self.store,time.time())['CODEX_2'])
        self.complete('NZ-158','BLOCKED','429 insufficient_quota')
        self.assertIn('cotă', recent_activity(self.store,time.time())['CODEX_2'])

    def test_private_conversation_is_metadata_only(self):
        for role in ['DOT-WORKER','Dot worker','NAZIR','COORDONATOR']:
            text = format_raw_report([dict(id='M1',agent=role,response='hidden-body',
                                           artifacts_json='hidden-files',error='hidden-error')])
            self.assertNotIn('hidden-',text)
            self.assertIn('M1',text)

    def test_explicit_quiet_and_stop_preserved(self):
        self.now += QUOTA_INTERVAL + 1
        self.store.set_setting('coordinator_communication_directive','{"mode":"WAIT_FOR_REPORT"}')
        self.assertIsNone(self.plan())
        self.store.set_setting('coordinator_communication_directive','{"mode":"NORMAL"}')
        for status in ['STOP','PAUSE']:
            self.store.set_setting('coordinator_last_receipt',json.dumps({'control_status':status}))
            self.assertIsNone(self.plan())

    def test_repeated_status_only_changes_with_evidence(self):
        self.ask()
        self.assertTrue(self.dialog.run(self.plan()))
        self.ap.defer_pending_report(self.ap.pending_report['id'], 'RECOVERY_PENDING')
        self.now += 130
        self.complete()
        held = self.queue()
        self.ap.defer_pending_report(held['id'], 'RECOVERY_PENDING')
        self.ask('Din nou.')
        self.assertTrue(self.dialog.run(self.plan()))
        self.assertIn(held['id'], self.ap.pending_report['text'])
        self.assertNotIn('Raport complet', self.ap.pending_report['text'])


class SyntheticBridgeTests(unittest.TestCase):
    setUp = delivery.NX212DeliveryReliabilityTests.setUp
    _cleanup_runtime = delivery.NX212DeliveryReliabilityTests._cleanup_runtime
    _http_post = delivery.NX212DeliveryReliabilityTests._http_post
    _http_poll = delivery.NX212DeliveryReliabilityTests._http_poll
    _restart = delivery.NX212DeliveryReliabilityTests._restart

    def test_full_report_and_committed_reply_across_bridge_restart(self):
        self.store.add_missions([dict(id='NZ-156',agent='CODEX_2',scope='REVIEW',
                                      prompt='Review')],auto_approve=True)
        self.store.mark_dispatched('NZ-156')
        answer = 'Evaluare · început\n' + 'detalii din raport\n' * 480 + 'sfârșit'
        self.store.record_result('NZ-156',answer)
        self.ap.step_once()
        data = self._http_poll(delivery.COORD_URL)
        self.assertEqual(data['action'],'send_report')
        self.assertIn(answer,data['text'])
        self.assertNotIn('Cote executori',data['text'])
        rid = data['report_id']
        _, result = self._http_post('/api/autopilot/send_intent',dict(
            delivery_id=rid,mission_id=rid,conversation_url=delivery.COORD_URL))
        self.assertTrue(result['granted'], result)
        _, received = self._http_post('/api/coordinator/ingest',dict(
            report_id=rid,conversation_url=delivery.COORD_URL,structured_only=True,
            text='{"missions":[],"status":"CONTINUE"}'))
        self.assertTrue(received['ok'],received)
        self.assertTrue(self.store.get_setting('report_reply:'+rid))
        self._restart()
        self.ap.set_enabled(True)
        self.assertEqual(self.store.get('NZ-156')['state'],'REPORTED')
        self.assertFalse(self.store.get_setting('pending_report_json'))
        self.assertEqual(self._http_poll(delivery.COORD_URL)['action'],'watch_coordinator')
        self.assertFalse(self.store.claim_send_intent(rid,delivery.COORD_URL))
