"""F12 RC3 candidate: isolated regressions for continuity and direct requests."""
import hashlib
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from nexus_orchestrator import AutopilotController, OrchestratorStore
from nexus_continuity_supervisor import queue_operational_continuity
from nexus_operational_requests import executor_availability_request, availability_report
from aml.coordination import CoordinatorDialogue


class ContinuityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = OrchestratorStore(Path(tmp.name) / 'orch')
        self.addCleanup(self.store.close)
        self.ap = AutopilotController(self.store, background=False)
        self.ap.enabled = True

    def mission(self, mid, prompt):
        self.store.add_missions([dict(id=mid, agent='ARHITECT_II',
                                     scope='REVIEW', prompt=prompt)],
                                source='coordinator:test', auto_approve=True)

    def test_missing_and_independent_approved_work(self):
        self.mission('M-127', 'Independent work')
        self.store.set_setting('coordinator_last_receipt',
                               json.dumps(dict(pending_missing=['M-126'])))
        self.assertTrue(queue_operational_continuity(self.ap, 1000))
        report = self.ap.pending_report
        self.assertIn('M-126', report['text'])
        self.assertIn('supersedes', report['text'])
        self.assertIn('M-127/APPROVED', report['text'])
        self.assertEqual(self.store.get('M-127')['state'], 'APPROVED')
        self.assertIsNone(self.store.get('M-126'))

    def test_held_uncertain_result_does_not_disable_consultation(self):
        self.mission('M-126', 'Uncertain')
        self.store.record_result('M-126', '', state='UNCERTAIN')
        self.store.mark_reported(['M-126'])
        self.ap.roadmap_completed = True
        self.ap.step_once()
        self.assertFalse(self.ap.roadmap_completed)
        self.assertIn('UNCERTAIN', self.ap.pending_report['text'])
        self.assertEqual(self.store.get('M-126')['state'], 'UNCERTAIN')

    def test_conserved_missing_mandate_is_detected_without_import(self):
        rid = 'REP-original'
        body = json.dumps(dict(missions=[dict(id='M-126', agent='ARHITECT_II',
                                              scope='REVIEW', prompt='Original task')]))
        digest = hashlib.sha256(body.encode()).hexdigest()
        origin = 'https://chatgpt.com/c/original'
        for key, value in {
            'deferred_report:' + rid: json.dumps(dict(id=rid)),
            'delivery_intent:' + rid: '10',
            'delivery_origin:' + rid: origin,
            'deferred_reply:' + rid + ':' + digest: body,
            'deferred_reply_origin:' + rid + ':' + digest: origin,
        }.items():
            self.store.set_setting(key, value)
        self.assertTrue(queue_operational_continuity(self.ap, 1000))
        self.assertIn('M-126', self.ap.pending_report['text'])
        self.assertIn(rid, self.ap.pending_report['text'])
        self.assertIsNone(self.store.get('M-126'))
        self.assertFalse(self.store.get_setting('report_reply:' + rid))

    def test_cooldown_survives_restart(self):
        self.store.set_setting('coordinator_last_receipt',
                               json.dumps(dict(pending_missing=['M-126'])))
        self.assertTrue(queue_operational_continuity(self.ap, 1000))
        rid = self.ap.pending_report['id']
        self.store.set_setting('report_reply:' + rid, 'receipt')
        self.ap.ack_report(rid)
        ap = AutopilotController(self.store, background=False)
        ap.enabled = True
        self.assertTrue(queue_operational_continuity(ap, 1001))
        self.assertIsNone(ap.pending_report)
        self.assertTrue(queue_operational_continuity(ap, 1301))
        self.assertNotEqual(ap.pending_report['id'], rid)

    def test_disabled_autopilot_or_auto_sync_never_queues(self):
        self.store.set_setting('coordinator_last_receipt',
                               json.dumps(dict(pending_missing=['M-126'])))
        self.ap.enabled = False
        self.assertFalse(queue_operational_continuity(self.ap, 1000))
        self.ap.enabled = True
        self.store.set_setting('auto_sync_coordinator', '0')
        self.assertFalse(queue_operational_continuity(self.ap, 1000))
        self.assertIsNone(self.ap.pending_report)

    def test_clean_standby_unchanged(self):
        self.assertFalse(queue_operational_continuity(self.ap, 1000))
        self.assertIsNone(self.ap.pending_report)

    def test_explicit_idle_request_is_not_a_mission_and_stale_question_is_suppressed(self):
        origin = 'https://chatgpt.com/c/coordinator'
        bridge = SimpleNamespace(_trace_lock=threading.Lock(),
            tab_polls={'COORDONATOR': dict(action='watch_coordinator',
                                           stage='IDLE', url=origin, ts=time.time())})
        self.ap.quota = dict(at=time.time(), limited=True, windows={})
        self.ap.codex_blocked_until = time.time() + 300
        backend = SimpleNamespace(_closed=False, autopilot=self.ap, store=self.store,
            bridge=bridge, display_codex_path=lambda: 'fixture-codex',
            codex_mode=lambda: 'primary', primary_provider=lambda: 'ollama',
            local_fallback_allowed=lambda: True, _ollama_health=(True, time.time()),
            _ornith_health=None, _nemotron_status_cache=None,
            _nemotron_status_cache_at=0)
        infer = Mock(side_effect=AssertionError('no inference'))
        d = CoordinatorDialogue(backend, infer=infer)
        question = 'Raportează disponibilitatea executorilor locali.'
        digest = hashlib.sha256(question.encode()).hexdigest()
        d.observe(question, digest, origin, None, 'REPLY_RECEIVED')
        self.store.set_setting('coordinator_last_hash', 'newer-receipt')
        d = CoordinatorDialogue(backend, infer=infer)
        self.assertIsNone(d.case(origin))
        self.store.set_setting('coordinator_last_hash', digest)
        plan = d.plan()
        self.assertIsNotNone(plan)
        self.assertTrue(d.run(plan))
        report = self.ap.pending_report
        self.assertEqual(report['dialog_kind'], 'executor_status')
        self.assertEqual(report['mission_ids'], [])
        self.assertIn('în pauză de cotă', report['text'])
        self.assertIn('serviciu Ollama accesibil', report['text'])
        self.assertNotIn('\nOLLAMA_LOCAL:', report['text'])
        self.assertNotIn('\nNEMOTRON:', report['text'])
        self.assertIn('UNKNOWN', report['text'])
        self.assertFalse(self.store.list_missions())
        infer.assert_not_called()
        self.assertTrue(d.current(report, origin))
        self.assertFalse(d.current(report, 'https://chatgpt.com/c/other'))


class RequestRecognitionTests(unittest.TestCase):
    def test_plain_imperative_and_question(self):
        for text in ('Raportează disponibilitatea cunoscută a executorilor locali.',
                     'NEXUS trebuie să raporteze disponibilitatea executorilor locali.',
                     'Ce agent e disponibil local?',
                     'Care executori sunt disponibili?'):
            with self.subTest(text=text):
                self.assertTrue(executor_availability_request(text))

    def test_structured_top_level_request_not_worker_prompt(self):
        self.assertTrue(executor_availability_request(json.dumps(dict(
            missions=[], blocker='NEXUS trebuie să raporteze disponibilitatea executorilor locali.'))))
        self.assertFalse(executor_availability_request(json.dumps(dict(
            missions=[dict(id='M-1', prompt='Raportează disponibilitatea executorilor locali.')]))))
        self.assertFalse(executor_availability_request('Am primit raportul.'))
        self.assertFalse(executor_availability_request(json.dumps(dict(
            missions=[], reason='Confirmă disponibilitatea executorilor și cota Codex.',
            next_mission='Verifică disponibilitatea OpenCode.'))))
        self.assertFalse(executor_availability_request('{"missions": ['))

    def test_unknown_stale_data_is_not_available(self):
        now = time.time()
        backend = SimpleNamespace(
            autopilot=SimpleNamespace(_lock=threading.Lock(),
                quota=dict(at=now-1000, limited=False, windows={}), codex_blocked_until=0),
            store=SimpleNamespace(list_missions=lambda **kwargs: []),
            display_codex_path=lambda: 'fixture-codex', codex_mode=lambda: 'primary',
            primary_provider=lambda: 'ollama', local_fallback_allowed=lambda: True,
            _ollama_health=(True, now-1000), _ornith_health=(True, now-1000),
            _nemotron_status_cache=None)
        text = availability_report(backend, now)
        self.assertIn('cotă neconfirmată sau veche', text)
        self.assertIn('runtime Ornith neconfirmat recent sau inaccesibil', text)
        self.assertNotIn('serviciu accesibil (observație', text)


if __name__ == '__main__':
    unittest.main()
