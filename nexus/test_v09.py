"""Tests for NEXUS v0.9 — Local Ollama Orchestrator, Queue, Codex Runner, and HTTP Bridge."""
import io
import json
import tempfile
import unittest
import urllib.request
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from nexus_conversations import Desk
from nexus_local_agent import run_ollama_local_agent
from nexus_ollama import (
    extract_missions,
    format_raw_report,
    normalize_codex_model,
    normalize_reasoning,
    notify_codex_unavailable,
    synthesize_coordinator_report,
    try_parse_json_missions,
)
from nexus_orchestrator import (
    AutopilotController,
    LocalBridgeServer,
    OrchestratorStore,
    is_codex_quota_error,
    run_codex_mission,
)


class _FakeResponse:
    def __init__(self, payload):
        self._data = json.dumps(payload).encode('utf-8')

    def read(self, _n=-1):
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class _FakeOpener:
    def __init__(self, payload):
        self.payload = payload
        self.calls = []

    def open(self, req, timeout=0):
        self.calls.append((req.full_url, json.loads(req.data.decode('utf-8'))))
        return _FakeResponse(self.payload)


class TestOllamaModule(unittest.TestCase):
    def test_json_fast_path_from_markdown(self):
        raw = (
            "Iată planul:\n```json\n"
            '{"missions":[{"id":"M-101","agent":"CODEX_1","scope":"REVIEW","prompt":"Verifică fișierele."}]}\n'
            "```\n"
        )
        res = try_parse_json_missions(raw)
        self.assertIsNotNone(res)
        self.assertEqual(res['source'], 'json_direct')
        self.assertEqual(len(res['missions']), 1)
        self.assertEqual(res['missions'][0]['agent'], 'CODEX_1')
        # CODEX always enforces LOCAL_AND_GIT
        self.assertEqual(res['missions'][0]['scope'], 'LOCAL_AND_GIT')

    def test_extract_missions_via_mocked_ollama(self):
        fake = _FakeOpener({
            'message': {
                'content': json.dumps({
                    'missions': [
                        {'id': 'T-1', 'agent': 'WORKER_GPT_I', 'scope': 'GITHUB_ONLY', 'prompt': 'Implementează endpointul.'},
                        {'id': 'T-2', 'agent': 'CODEX_2', 'scope': 'REVIEW', 'prompt': 'Rulează testele locale.'},
                    ]
                })
            }
        })
        res = extract_missions('Te rog ca WORKER_GPT_I să implementeze endpointul și CODEX_2 să ruleze testele.', opener=fake)
        self.assertTrue(res['source'].startswith('ollama:'))
        self.assertEqual(len(res['missions']), 2)
        self.assertEqual(res['missions'][1]['scope'], 'LOCAL_AND_GIT')
        self.assertEqual(len(fake.calls), 1)
        self.assertTrue(fake.calls[0][0].startswith('http://127.0.0.1:11434'))

    def test_synthesize_report_fallback(self):
        results = [{'id': 'M-1', 'agent': 'CODEX_1', 'state': 'RESULT_READY', 'response': 'Toate testele au trecut.'}]
        raw = format_raw_report(results)
        self.assertIn('M-1', raw)
        self.assertIn('Toate testele au trecut.', raw)
        fake = _FakeOpener({'message': {'content': 'Sinteză: M-1 finalizat cu succes.'}})
        synth = synthesize_coordinator_report(results, opener=fake)
        self.assertIn('M-1', synth)


class TestOrchestratorAndBridge(unittest.TestCase):
    def test_store_lifecycle_and_codex_mock(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = OrchestratorStore(Path(tmp) / 'data')
            try:
                res = store.add_missions([
                    {'id': 'C-1', 'agent': 'CODEX_1', 'scope': 'LOCAL_AND_GIT', 'prompt': 'Calculează 2+2', 'reason': 'test'},
                    {'id': 'W-1', 'agent': 'WORKER_GPT_I', 'scope': 'GITHUB_ONLY', 'prompt': 'Scrie PR', 'reason': 'test'},
                ])
                self.assertEqual(res['added'], ['C-1', 'W-1'])
                store.approve('C-1')
                store.mark_dispatched('C-1')

                def fake_runner(args, **kwargs):
                    out_idx = args.index('--output-last-message') + 1
                    Path(args[out_idx]).write_text('Rezultat: 4', encoding='utf-8')
                    ev1 = json.dumps({'type': 'thread.started', 'thread_id': '11111111-1111-1111-1111-111111111111'})
                    ev2 = json.dumps({'type': 'turn.completed'})
                    return SimpleNamespace(returncode=0, stdout=(ev1 + '\n' + ev2 + '\n').encode('utf-8'), stderr=b'')

                with patch('nexus_orchestrator.find_codex', return_value='fixture-codex'):
                    out = run_codex_mission('Calculează 2+2', workspace=tmp, runner=fake_runner)
                self.assertTrue(out['ok'])
                self.assertEqual(out['response'], 'Rezultat: 4')
                self.assertEqual(out['session_id'], '11111111-1111-1111-1111-111111111111')

                store.record_result('C-1', out['response'], session_id=out['session_id'])
                self.assertEqual(store.get('C-1')['state'], 'RESULT_READY')
                store.mark_reported(['C-1'])
                self.assertEqual(store.get('C-1')['state'], 'REPORTED')
            finally:
                store.close()

    def test_local_bridge_http_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            desk = Desk(Path(tmp) / 'handoff')
            desk.register('WORKER_GPT_I', 'https://chatgpt.com/c/12345678-aaaa-bbbb-cccc-123456789012')
            store = OrchestratorStore(Path(tmp) / 'orch')
            bridge = LocalBridgeServer(store, desk=desk, port=0)
            bridge.start()
            try:
                base = f'http://127.0.0.1:{bridge.port}'
                req = urllib.request.Request(
                    f'{base}/api/coordinator/ingest',
                    data=json.dumps({
                        'text': '{"missions":[{"id":"B-1","agent":"WORKER_GPT_I","scope":"GITHUB_ONLY","prompt":"Fă review."}]}',
                        'auto_approve': True,
                    }).encode('utf-8'),
                    headers={'Content-Type': 'application/json'},
                    method='POST',
                )
                with urllib.request.urlopen(req, timeout=5) as r:
                    body = json.loads(r.read().decode('utf-8'))
                self.assertTrue(body['ok'])
                self.assertEqual(body['added'], ['B-1'])

                with urllib.request.urlopen(f'{base}/api/worker/next?agent=WORKER_GPT_I&claim=1', timeout=5) as r:
                    nxt = json.loads(r.read().decode('utf-8'))
                self.assertEqual(nxt['mission']['id'], 'B-1')
                self.assertEqual(store.get('B-1')['state'], 'DISPATCHED')

                res_req = urllib.request.Request(
                    f'{base}/api/worker/result',
                    data=json.dumps({'id': 'B-1', 'response': 'Review completat.',
                                     'attempt_id': nxt['mission']['attempt_id'],
                                     'conversation_url': 'https://chatgpt.com/c/12345678-aaaa-bbbb-cccc-123456789012'}).encode('utf-8'),
                    headers={'Content-Type': 'application/json'},
                    method='POST',
                )
                with urllib.request.urlopen(res_req, timeout=5) as r:
                    saved = json.loads(r.read().decode('utf-8'))
                self.assertTrue(saved['ok'])
                self.assertEqual(store.get('B-1')['state'], 'RESULT_READY')
            finally:
                bridge.stop()
                store.close()
                desk.close()


    def test_reasoning_and_model_mapping(self):
        self.assertEqual(normalize_reasoning('1'), 'low')
        self.assertEqual(normalize_reasoning('usor'), 'low')
        self.assertEqual(normalize_reasoning('2'), 'medium')
        self.assertEqual(normalize_reasoning('Mediu'), 'medium')
        self.assertEqual(normalize_reasoning('3'), 'high')
        self.assertEqual(normalize_reasoning('ridicat'), 'high')
        self.assertEqual(normalize_reasoning('4'), 'xhigh')
        self.assertEqual(normalize_reasoning('foarte ridicat'), 'xhigh')
        self.assertEqual(normalize_reasoning('5'), 'max')
        self.assertEqual(normalize_reasoning('6'), 'max')
        self.assertEqual(normalize_reasoning('ultra'), 'max')
        self.assertEqual(normalize_codex_model('GPT-6.2 Sol'), 'gpt-6.2-sol')
        self.assertEqual(normalize_codex_model('GPT-6 Sol'), 'gpt-6-sol')

    def test_autopilot_codex_and_poll_flow(self):
        with tempfile.TemporaryDirectory() as tmp:
            desk = Desk(Path(tmp) / 'handoff')
            coord_url = 'https://chatgpt.com/c/11111111-aaaa-bbbb-cccc-111111111111'
            w_url = 'https://chatgpt.com/c/22222222-aaaa-bbbb-cccc-222222222222'
            desk.register('COORDONATOR', coord_url)
            desk.register('WORKER_GPT_I', w_url)
            store = OrchestratorStore(Path(tmp) / 'orch')
            seen_args = []

            def fake_codex(prompt, **kwargs):
                seen_args.append(kwargs)
                return {'ok': True, 'response': 'Codex done', 'session_id': None, 'error': None}

            auto = AutopilotController(store, codex_runner=fake_codex)
            auto.enabled = True
            bridge = LocalBridgeServer(store, desk=desk, port=0, autopilot=auto)
            bridge.start()
            try:
                store.add_missions([
                    {
                        'id': 'A-1',
                        'agent': 'CODEX_1',
                        'scope': 'LOCAL_AND_GIT',
                        'model': 'gpt-6.2-sol',
                        'reasoning': 'xhigh',
                        'prompt': 'Rulează audit',
                    }
                ], auto_approve=True)
                auto.step_once()
                self.assertEqual(seen_args[0]['model'], 'gpt-6.2-sol')
                self.assertEqual(seen_args[0]['reasoning'], 'xhigh')
                self.assertEqual(store.get('A-1')['state'], 'RESULT_READY')

                # Next step queues report for COORDONATOR
                auto.step_once()
                self.assertIsNotNone(auto.pending_report)

                base = f'http://127.0.0.1:{bridge.port}'
                with urllib.request.urlopen(f'{base}/api/autopilot/poll?url={coord_url}', timeout=5) as r:
                    poll = json.loads(r.read().decode('utf-8'))
                self.assertEqual(poll['action'], 'send_report')
                self.assertEqual(poll['role'], 'COORDONATOR')

                self.assertTrue(store.claim_send_intent(poll['report_id'], coord_url))
                ingest = urllib.request.Request(
                    f'{base}/api/coordinator/ingest',
                    data=json.dumps(dict(report_id=poll['report_id'], text='{"missions":[]}',
                                         structured_only=True, conversation_url=coord_url)).encode('utf-8'),
                    headers={'Content-Type': 'application/json'})
                with urllib.request.urlopen(ingest, timeout=5) as response:
                    self.assertTrue(json.load(response)['ok'])
                ack_req = urllib.request.Request(
                    f'{base}/api/autopilot/report_ack',
                    data=json.dumps({'report_id': poll['report_id']}).encode('utf-8'),
                    headers={'Content-Type': 'application/json'},
                    method='POST',
                )
                with urllib.request.urlopen(ack_req, timeout=5) as r:
                    ack = json.loads(r.read().decode('utf-8'))
                self.assertTrue(ack['ok'])
                self.assertEqual(store.get('A-1')['state'], 'REPORTED')
            finally:
                bridge.stop()
                store.close()
                desk.close()

    def test_codex_quota_exhaustion_reports_with_mission_not_separate_notice(self):
        self.assertTrue(is_codex_quota_error('Error 429: insufficient_quota / exceeded your current quota'))
        self.assertTrue(is_codex_quota_error('Usage limit reached for Codex'))
        self.assertFalse(is_codex_quota_error('SyntaxError in file.py'))

        fake_ollama = _FakeOpener({
            'message': {
                'content': 'Codex a rămas fără credite la Q-1. Aveți alte sarcini pentru echipa ChatGPT sau stăm în așteptare?'
            }
        })
        msg = notify_codex_unavailable({'id': 'Q-1', 'agent': 'CODEX_1'}, 'insufficient_quota', opener=fake_ollama)
        self.assertIn('Q-1', msg)

        with tempfile.TemporaryDirectory() as tmp:
            store = OrchestratorStore(Path(tmp) / 'orch')
            calls = []

            def quota_fail_codex(prompt, **kwargs):
                calls.append(prompt)
                return {'ok': False, 'response': '', 'session_id': None, 'error': '429 insufficient_quota: no credits'}

            auto = AutopilotController(store, codex_runner=quota_fail_codex, codex_cooldown_seconds=600)
            store.set_setting('ollama_fallback', '0')
            auto.enabled = True
            try:
                store.add_missions([
                    {'id': 'Q-1', 'agent': 'CODEX_1', 'scope': 'LOCAL_AND_GIT', 'prompt': 'Task 1'},
                    {'id': 'Q-2', 'agent': 'CODEX_1', 'scope': 'LOCAL_AND_GIT', 'prompt': 'Task 2'},
                ], auto_approve=True)
                auto.step_once()
                self.assertEqual(len(calls), 1)
                self.assertEqual(store.get('Q-1')['state'], 'BLOCKED')
                self.assertIsNone(auto.pending_report)

                # Second task sees the same cooldown. Report real results
                # together; the quota transition never occupies its own turn.
                auto.step_once()
                self.assertEqual(len(calls), 1)
                self.assertEqual(store.get('Q-2')['state'], 'BLOCKED')
                auto.step_once()
                self.assertIsNotNone(auto.pending_report)
                self.assertTrue(auto.pending_report['id'].startswith('REP-'))
                self.assertEqual(set(auto.pending_report['mission_ids']), {'Q-1','Q-2'})
                self.assertNotIn('Cote executori', auto.pending_report['text'])
            finally:
                store.close()

    def test_ollama_local_agent_and_codex_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'hello.txt').write_text('salut\n', encoding='utf-8')
            steps = [
                {'message': {'content': json.dumps({'tool': 'list_files', 'path': '.'})}},
                {'message': {'content': json.dumps({'tool': 'run_shell', 'command': 'git status'})}},
                {'message': {'content': json.dumps({'tool': 'done', 'summary': 'Verificat hello.txt și git status OK.'})}},
            ]

            class _SeqOpener:
                def __init__(self, items):
                    self.items = list(items)

                def open(self, req, timeout=0):
                    return _FakeResponse(self.items.pop(0))

            def fake_shell(cmd, **kwargs):
                return SimpleNamespace(returncode=0, stdout=b'On branch main\n', stderr=b'')

            res = run_ollama_local_agent(
                'Verifică workspace-ul',
                workspace=tmp,
                sandbox='read-only',
                opener=_SeqOpener(steps),
                shell_runner=fake_shell,
            )
            self.assertTrue(res['ok'])
            self.assertIn('hello.txt', res['response'])

            # Test Autopilot automatic fallback to OLLAMA_LOCAL when Codex hits quota
            store = OrchestratorStore(Path(tmp) / 'orch')
            try:
                store.set_setting('ollama_fallback', '1')
                store.set_setting('local_fallback_night_off', '0')
                auto = AutopilotController(
                    store,
                    codex_runner=lambda *a, **kw: {'ok': False, 'response': '', 'session_id': None, 'error': '429 insufficient_quota'},
                    local_agent_runner=lambda p, **kw: {'ok': True, 'response': 'Rezolvat de Ollama Local', 'error': None},
                )
                auto.enabled = True
                store.add_missions([
                    {'id': 'F-1', 'agent': 'CODEX_1', 'scope': 'LOCAL_AND_GIT', 'prompt': 'Tag release'},
                ], auto_approve=True)
                auto.step_once()
                self.assertEqual(store.get('F-1')['state'], 'RESULT_READY')
                self.assertEqual(store.get('F-1')['response'], 'Rezolvat de Ollama Local')
            finally:
                store.close()

    def test_standby_nudge_ignores_roadmap_completed_false_and_active_jobs(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = OrchestratorStore(Path(tmp) / 'orch')
            try:
                auto = AutopilotController(store)
                auto.enabled = True
                # Should NOT declare COORD_DONE on "roadmap_completed": false
                nudged = auto.maybe_queue_standby_nudge('{"roadmap_completed": false, "missions": []}')
                self.assertTrue(nudged)
                self.assertIsNotNone(auto.pending_report)
                auto.pending_report = None

                # Should NOT nudge when a mission is currently DISPATCHED
                store.add_missions([
                    {'id': 'M-99', 'agent': 'WORKER_GPT_I', 'scope': 'GITHUB_ONLY', 'prompt': 'Check'}
                ], auto_approve=True)
                store.mark_dispatched('M-99')
                self.assertFalse(auto.maybe_queue_standby_nudge('{"roadmap_completed": false, "missions": []}'))
                self.assertIsNone(auto.pending_report)
            finally:
                store.close()


if __name__ == '__main__':
    unittest.main()
