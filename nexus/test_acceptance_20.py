"""NEXUS — 20 Mandatory Acceptance Tests (Section 16), 100% local & simulated."""
import base64
import json
from pathlib import Path
import tempfile
import unittest
import urllib.request

from nexus_conversations import Desk
from nexus_governance import (
    check_ollama_fallback_eligibility,
    detect_inter_agent_requests,
    sha256_text,
)
from nexus_local_agent import run_ollama_local_agent
from nexus_ollama import format_raw_report, synthesize_coordinator_report
from nexus_orchestrator import AutopilotController, LocalBridgeServer, OrchestratorStore


class TestAcceptance20(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.ws = self.root / 'workspace'
        self.ws.mkdir()
        (self.ws / '.git').mkdir()
        self.store = OrchestratorStore(self.root / 'orch')
        self.store.set_setting('codex_workspace', str(self.ws))
        self.store.set_setting('codex_sandbox', 'workspace-write')
        self.store.set_setting('ollama_fallback', '1')

    def tearDown(self):
        self.store.close()
        self._tmp.cleanup()

    def test_01_coordinator_to_architect_and_back_to_coordinator(self):
        self.store.add_missions(
            [{'id': 'T01', 'agent': 'ARHITECT_I', 'scope': 'REVIEW', 'prompt': 'Design RM'}],
            source='bridge:json_direct',
            auto_approve=True,
        )
        nxt = self.store.next_for_agent('ARHITECT_I', claim=True)
        self.assertEqual(nxt['id'], 'T01')
        self.store.accept_browser_result('T01', 'Specificație RM livrată.', msg_id='msg-101')
        auto = AutopilotController(self.store)
        auto.enabled = True
        auto.step_once()
        self.assertIsNotNone(auto.pending_report)
        self.assertIn('T01', auto.pending_report['mission_ids'])
        self.assertIn('Specificație RM livrată.', auto.pending_report['text'])

    def test_02_architect_requests_worker_nexus_never_dispatches_directly(self):
        with self.assertRaises(ValueError):
            self.store.add_missions(
                [{'id': 'T02-BAD', 'agent': 'WORKER_GPT_I', 'scope': 'GITHUB_ONLY', 'prompt': 'Implementează'}],
                source='ARHITECT_I',
                auto_approve=True,
            )
        self.store.add_missions(
            [{'id': 'T02', 'agent': 'ARHITECT_I', 'scope': 'REVIEW', 'prompt': 'Analizează'}],
            source='coordinator',
            auto_approve=True,
        )
        self.store.mark_dispatched('T02')
        self.store.accept_browser_result('T02', 'Solicit WORKER_GPT_I să implementeze modulul.', msg_id='msg-201')
        self.assertIsNone(self.store.next_for_agent('WORKER_GPT_I', claim=True))
        self.assertIn('WORKER_GPT_I', detect_inter_agent_requests(self.store.get('T02')['response']))

    def test_03_worker_requests_security_routed_to_coordinator_only(self):
        self.store.add_missions(
            [{'id': 'T03', 'agent': 'WORKER_GPT_I', 'scope': 'GITHUB_ONLY', 'prompt': 'Cod'}],
            source='coordinator',
            auto_approve=True,
        )
        self.store.mark_dispatched('T03')
        self.store.accept_browser_result('T03', 'Transmite către SECURITY pentru audit.', msg_id='msg-301')
        self.assertIsNone(self.store.next_for_agent('SECURITY', claim=True))
        evs = [e['event'] for e in self.store.list_events(20)]
        self.assertIn('INTER_AGENT_PROPOSAL', evs)

    def test_04_zero_missions_with_active_missions_does_not_nudge(self):
        self.store.add_missions(
            [{'id': 'T04', 'agent': 'WORKER_GPT_I', 'scope': 'GITHUB_ONLY', 'prompt': 'Lucrează'}],
            source='coordinator',
            auto_approve=True,
        )
        self.store.mark_dispatched('T04')
        auto = AutopilotController(self.store)
        auto.enabled = True
        self.assertFalse(auto.maybe_queue_standby_nudge('{"missions": []}'))
        self.assertIsNone(auto.pending_report)

    def test_05_zero_missions_with_no_activity_enters_clean_standby(self):
        auto = AutopilotController(self.store)
        auto.enabled = True
        # First nudge allowed at most once; second consecutive nudge blocked
        self.assertTrue(auto.maybe_queue_standby_nudge('{"missions": []}'))
        auto.pending_report = None
        self.assertFalse(auto.maybe_queue_standby_nudge('{"missions": []}'))

    def test_06_historical_response_rejected(self):
        self.store.add_missions(
            [
                {'id': 'T06-OLD', 'agent': 'ARHITECT_II', 'scope': 'REVIEW', 'prompt': 'Audit CP04'},
                {'id': 'T06-NEW', 'agent': 'ARHITECT_II', 'scope': 'REVIEW', 'prompt': 'Audit RM'},
            ],
            source='coordinator',
            auto_approve=True,
        )
        self.store.mark_dispatched('T06-OLD')
        self.store.accept_browser_result('T06-OLD', 'Raport istoric CP04.', msg_id='msg-old-cp04')
        self.store.mark_dispatched('T06-NEW')
        with self.assertRaises(ValueError):
            self.store.accept_browser_result('T06-NEW', 'Raport istoric CP04.', msg_id='msg-old-cp04')
        with self.assertRaises(ValueError):
            self.store.accept_browser_result('T06-NEW', 'Raport istoric CP04.', msg_id='msg-other')
        self.assertEqual(self.store.get('T06-NEW')['state'], 'DISPATCHED')

    def test_07_duplicate_mission_prevented(self):
        r1 = self.store.add_missions(
            [{'id': 'T07', 'agent': 'WORKER_GPT_I', 'scope': 'GITHUB_ONLY', 'prompt': 'Task identic'}],
            source='coordinator',
            auto_approve=True,
        )
        r2 = self.store.add_missions(
            [{'id': 'T07-DUP', 'agent': 'WORKER_GPT_I', 'scope': 'GITHUB_ONLY', 'prompt': 'Task identic'}],
            source='coordinator',
            auto_approve=True,
        )
        self.assertEqual(r1['added'], ['T07'])
        self.assertEqual(r2['added'], [])
        self.assertEqual(r2['skipped'], ['T07-DUP'])
        self.assertGreaterEqual(self.store.get_operational_stats()['duplicates_prevented'], 1)

    def test_08_restart_recovery_without_reexecuting_finished_missions(self):
        self.store.add_missions(
            [
                {'id': 'T08-DONE', 'agent': 'WORKER_GPT_I', 'scope': 'GITHUB_ONLY', 'prompt': 'Deja gata'},
                {'id': 'T08-INFLIGHT', 'agent': 'WORKER_GPT_II', 'scope': 'DOCUMENTATION', 'prompt': 'În curs'},
            ],
            source='coordinator',
            auto_approve=True,
        )
        self.store.mark_dispatched('T08-DONE')
        self.store.record_result('T08-DONE', 'Rezultat complet')
        self.store.mark_reported(['T08-DONE'])
        self.store.mark_dispatched('T08-INFLIGHT')

        rec = self.store.recover_after_restart()
        self.assertIn('T08-INFLIGHT', rec['uncertain'])
        self.assertEqual(self.store.get('T08-DONE')['state'], 'REPORTED')
        self.assertEqual(self.store.get('T08-INFLIGHT')['state'], 'BLOCKED')

    def test_09_codex_quota_exhausted_eligible_task_falls_back_to_ollama(self):
        self.store.add_missions(
            [{'id': 'T09', 'agent': 'CODEX_1', 'scope': 'LOCAL_AND_GIT', 'prompt': 'Rulează git status'}],
            source='coordinator',
            auto_approve=True,
        )
        auto = AutopilotController(
            self.store,
            codex_runner=lambda *a, **kw: {'ok': False, 'response': '', 'session_id': None, 'error': '429 insufficient_quota'},
            local_agent_runner=lambda *a, **kw: {'ok': True, 'response': 'git status clean', 'error': None},
            available_tools={'which': lambda cmd: cmd},
        )
        auto.enabled = True
        auto.step_once()
        m = self.store.get('T09')
        self.assertEqual(m['state'], 'RESULT_READY')
        self.assertEqual(m['actual_executor'], 'OLLAMA_LOCAL')
        self.assertIn('cotă', m['reallocation_reason'])

    def test_10_codex_quota_exhausted_ollama_ineligible(self):
        self.store.add_missions(
            [{'id': 'T10', 'agent': 'CODEX_1', 'scope': 'LOCAL_AND_GIT', 'prompt': 'Implementare complexă sistem'}],
            source='coordinator',
            auto_approve=True,
        )
        auto = AutopilotController(
            self.store,
            codex_runner=lambda *a, **kw: {'ok': False, 'response': '', 'session_id': None, 'error': '429 insufficient_quota'},
            available_tools={'which': lambda cmd: cmd},
        )
        auto.enabled = True
        auto.step_once()
        m = self.store.get('T10')
        self.assertEqual(m['state'], 'BLOCKED')
        self.assertIsNotNone(auto.pending_report)

    def test_11_uncertain_initial_executor_blocks_fallback_until_clarified(self):
        self.store.add_missions(
            [{'id': 'T11', 'agent': 'CODEX_1', 'scope': 'LOCAL_AND_GIT', 'prompt': 'Rulează git status'}],
            source='coordinator',
            auto_approve=True,
        )
        self.store.mark_dispatched('T11')
        rec = self.store.recover_after_restart()
        self.assertIn('T11', rec['uncertain'])
        self.assertEqual(self.store.get('T11')['state'], 'BLOCKED')
        elig, reason = check_ollama_fallback_eligibility(
            self.store.get('T11'), self.ws, 'workspace-write', initial_state_uncertain=True
        )
        self.assertFalse(elig)
        self.assertIn('incertă', reason)

    def test_12_artifact_missing_file_on_disk_detected(self):
        art = self.store.artifacts.save_artifact('T12', 'spec.md', 'continut', source_agent='ARHITECT_I')
        Path(art['file_path']).unlink()
        ok, err = self.store.artifacts.verify_artifact(art['artifact_id'])
        self.assertFalse(ok)
        self.assertIn('lipsă', err)

    def test_13_normative_document_exceeding_summary_preserved_verbatim(self):
        long_doc = 'CONTRACT-SHA-9999 ' + ('A' * 35000) + ' END-OF-CONTRACT'
        self.store.add_missions(
            [{'id': 'T13', 'agent': 'ARHITECT_I', 'scope': 'REVIEW', 'prompt': 'Scrie contract'}],
            source='coordinator',
            auto_approve=True,
        )
        self.store.mark_dispatched('T13')
        self.store.record_result('T13', long_doc)
        raw = format_raw_report([self.store.get('T13')])
        self.assertIn('CONTRACT-SHA-9999', raw)
        self.assertIn('END-OF-CONTRACT', raw)
        arts = self.store.artifacts.list_for_mission('T13')
        self.assertEqual(len(arts), 1)
        self.assertEqual(Path(arts[0]['file_path']).read_text(encoding='utf-8'), long_doc)

    def test_14_artifact_transferred_and_sha256_verified_at_destination(self):
        art = self.store.artifacts.save_artifact('T14', 'bundle.txt', b'binary-payload-123', source_agent='WORKER_GPT_I')
        dest = self.root / 'worker_dest'
        res = self.store.artifacts.transfer_artifact(art['artifact_id'], dest, 'CODEX_1')
        self.assertEqual(res['sha256'], sha256_text('binary-payload-123'))
        self.assertEqual(self.store.artifacts.get(art['artifact_id'])['transfer_status'], 'DELIVERED_VERIFIED')

    def test_15_missing_dependency_artifact_blocks_mission_before_dispatch(self):
        self.store.add_missions(
            [{'id': 'T15', 'agent': 'OLLAMA_LOCAL', 'scope': 'LOCAL_AND_GIT', 'prompt': 'Verifică', 'depends_on': ['ART-INEXISTENT']}],
            source='coordinator',
            auto_approve=True,
        )
        ran = []
        auto = AutopilotController(self.store, local_agent_runner=lambda *a, **kw: ran.append(1))
        auto.enabled = True
        auto.step_once()
        self.assertEqual(ran, [])
        self.assertEqual(self.store.get('T15')['state'], 'BLOCKED')

    def test_16_wrong_workspace_blocks_before_execution(self):
        self.store.set_setting('codex_workspace', str(self.root / 'nonexistent'))
        self.store.add_missions(
            [{'id': 'T16', 'agent': 'OLLAMA_LOCAL', 'scope': 'LOCAL_AND_GIT', 'prompt': 'Rulează git status'}],
            source='coordinator',
            auto_approve=True,
        )
        auto = AutopilotController(self.store)
        auto.enabled = True
        auto.step_once()
        self.assertEqual(self.store.get('T16')['state'], 'BLOCKED')
        self.assertIn('Workspace', self.store.get('T16')['error'])

    def test_17_missing_required_tool_blocks_before_execution(self):
        self.store.add_missions(
            [{'id': 'T17', 'agent': 'OLLAMA_LOCAL', 'scope': 'LOCAL_AND_GIT', 'prompt': 'Rulează gitleaks detect'}],
            source='coordinator',
            auto_approve=True,
        )
        auto = AutopilotController(self.store, available_tools={'which': lambda cmd: None if cmd == 'gitleaks' else cmd})
        auto.enabled = True
        auto.step_once()
        self.assertEqual(self.store.get('T17')['state'], 'BLOCKED')
        self.assertIn('gitleaks', self.store.get('T17')['error'])

    def test_18_blocked_mission_does_not_loop_retry(self):
        self.store.add_missions(
            [{'id': 'T18', 'agent': 'OLLAMA_LOCAL', 'scope': 'LOCAL_AND_GIT', 'prompt': 'Rulează test'}],
            source='coordinator',
            auto_approve=True,
        )
        calls = []

        def fail_perm(*a, **kw):
            calls.append(1)
            return {'ok': False, 'response': '', 'error': 'Permisiune refuzată'}

        auto = AutopilotController(self.store, local_agent_runner=fail_perm, available_tools={'which': lambda c: c})
        auto.enabled = True
        auto.step_once()
        auto.step_once()
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.store.get('T18')['state'], 'FAILED')

    def test_19_parallel_independent_missions_authorized_and_collected(self):
        self.store.add_missions(
            [
                {'id': 'T19-A', 'agent': 'ARHITECT_I', 'scope': 'REVIEW', 'prompt': 'A'},
                {'id': 'T19-B', 'agent': 'WORKER_GPT_II', 'scope': 'DOCUMENTATION', 'prompt': 'B'},
            ],
            source='coordinator',
            auto_approve=True,
        )
        self.assertEqual(self.store.next_for_agent('ARHITECT_I', claim=True)['id'], 'T19-A')
        self.assertEqual(self.store.next_for_agent('WORKER_GPT_II', claim=True)['id'], 'T19-B')
        self.store.accept_browser_result('T19-A', 'Livrabil A', msg_id='m19a')
        self.store.accept_browser_result('T19-B', 'Livrabil B', msg_id='m19b')
        auto = AutopilotController(self.store)
        auto.enabled = True
        auto.step_once()
        self.assertEqual(set(auto.pending_report['mission_ids']), {'T19-A', 'T19-B'})

    def test_20_explicit_roadmap_complet_ends_orchestration(self):
        auto = AutopilotController(self.store)
        auto.enabled = True
        nudged = auto.maybe_queue_standby_nudge('{"status": "ROADMAP_COMPLET", "roadmap_completed": true, "missions": []}')
        self.assertFalse(nudged)
        self.assertTrue(auto.roadmap_completed)
        auto.step_once()
        self.assertIn('ROADMAP COMPLET', auto.status_text)

    def test_21_binary_artifact_served_with_sha256_and_attachments_on_poll(self):
        zip_bytes = b'PK\x03\x04dummy-zip-payload-123456'
        art = self.store.artifacts.save_artifact('T21-SRC', 'patch.zip', zip_bytes, artifact_type='archive', source_agent='WORKER_GPT_I')
        desk = Desk(self.root / 'handoff')
        w_url = 'https://chatgpt.com/c/33333333-aaaa-bbbb-cccc-333333333333'
        desk.register('ARHITECT_II', w_url)
        self.store.add_missions(
            [{'id': 'T21', 'agent': 'ARHITECT_II', 'scope': 'REVIEW', 'prompt': 'Audit zip', 'depends_on': [art['artifact_id']]}],
            source='coordinator',
            auto_approve=True,
        )
        auto = AutopilotController(self.store)
        auto.enabled = True
        bridge = LocalBridgeServer(self.store, desk=desk, port=0, autopilot=auto)
        bridge.start()
        try:
            base = f'http://127.0.0.1:{bridge.port}'
            with urllib.request.urlopen(f'{base}/api/autopilot/poll?url={w_url}', timeout=5) as r:
                poll = json.loads(r.read().decode('utf-8'))
            self.assertEqual(poll['action'], 'send_prompt')
            self.assertEqual(len(poll['attachments']), 1)
            self.assertEqual(poll['attachments'][0]['artifact_id'], art['artifact_id'])

            with urllib.request.urlopen(f"{base}/api/artifact/{art['artifact_id']}", timeout=5) as r:
                served = json.loads(r.read().decode('utf-8'))
            self.assertTrue(served['ok'])
            self.assertEqual(base64.b64decode(served['content_b64']), zip_bytes)
            self.assertEqual(served['sha256'], art['sha256'])
        finally:
            bridge.stop()
            desk.close()

    def test_22_ollama_local_agent_shell_isolation(self):
        class _SeqOpener:
            def __init__(self, items):
                self.items = list(items)

            def open(self, req, timeout=0):
                data = json.dumps(self.items.pop(0)).encode('utf-8')
                class _R:
                    def read(self_r, _n=-1): return data
                    def __enter__(self_r): return self_r
                    def __exit__(self_r, *a): return False
                return _R()

        seen_cmds = []

        def fake_shell(argv, **kwargs):
            self.assertFalse(kwargs.get('shell', True))
            self.assertIsInstance(argv, list)
            seen_cmds.append(argv)
            from types import SimpleNamespace
            return SimpleNamespace(returncode=0, stdout=b'ok', stderr=b'')

        steps = [
            {'message': {'content': json.dumps({'tool': 'run_shell', 'command': 'powershell -c dir'})}},
            {'message': {'content': json.dumps({'tool': 'run_shell', 'command': 'git status && whoami'})}},
            {'message': {'content': json.dumps({'tool': 'run_shell', 'command': 'git push --force'})}},
            {'message': {'content': json.dumps({'tool': 'run_shell', 'command': 'git status'})}},
            {'message': {'content': json.dumps({'tool': 'done', 'summary': 'Izolare verificată.'})}},
        ]
        res = run_ollama_local_agent(
            'Testează izolarea',
            workspace=self.ws,
            sandbox='workspace-write',
            opener=_SeqOpener(steps),
            shell_runner=fake_shell,
        )
        self.assertTrue(res['ok'])
        self.assertEqual(seen_cmds, [['git', 'status']])

    def test_23_deterministic_tools_file_sha_zip_git_and_tool_available(self):
        import zipfile
        sample = self.ws / 'doc.txt'
        sample.write_text('hello-nexus', encoding='utf-8')
        zpath = self.ws / 'bundle.zip'
        with zipfile.ZipFile(zpath, 'w') as zf:
            zf.writestr('inside.txt', 'abc123')

        seen_obs = []

        class _SeqOpener:
            def __init__(self, items):
                self.items = list(items)

            def open(self, req, timeout=0):
                body = json.loads(req.data.decode('utf-8'))
                last_u = body['messages'][-1]['content']
                if last_u.startswith('Rezultat '):
                    seen_obs.append(last_u)
                data = json.dumps(self.items.pop(0)).encode('utf-8')

                class _R:
                    def read(self_r, _n=-1): return data
                    def __enter__(self_r): return self_r
                    def __exit__(self_r, *a): return False
                return _R()

        def fake_git(argv, **kwargs):
            from types import SimpleNamespace
            if argv[:2] == ['git', 'rev-parse'] and '--abbrev-ref' in argv:
                return SimpleNamespace(returncode=0, stdout=b'main\n', stderr=b'')
            if argv[:2] == ['git', 'rev-parse']:
                return SimpleNamespace(returncode=0, stdout=b'deadbeef\n', stderr=b'')
            return SimpleNamespace(returncode=0, stdout=b'## main\n', stderr=b'')

        steps = [
            {'message': {'content': json.dumps({'tool': 'file_info', 'path': 'doc.txt'})}},
            {'message': {'content': json.dumps({'tool': 'sha256_file', 'path': 'doc.txt'})}},
            {'message': {'content': json.dumps({'tool': 'zip_inspect', 'path': 'bundle.zip'})}},
            {'message': {'content': json.dumps({'tool': 'git_info', 'path': '.'})}},
            {'message': {'content': json.dumps({'tool': 'tool_available', 'name': 'powershell'})}},
            {'message': {'content': json.dumps({'tool': 'done', 'summary': 'Verificări deterministe complete.'})}},
        ]
        res = run_ollama_local_agent(
            'Inspectează fișierele',
            workspace=self.ws,
            sandbox='read-only',
            opener=_SeqOpener(steps),
            shell_runner=fake_git,
        )
        self.assertTrue(res['ok'])
        joined = '\n'.join(seen_obs)
        self.assertIn(sha256_text('hello-nexus'), joined)
        self.assertIn('inside.txt', joined)
        self.assertIn('deadbeef', joined)
        self.assertIn('"available": false', joined)

    def test_24_repeated_rejected_call_stops_loop_deterministically(self):
        class _LoopOpener:
            def __init__(self):
                self.calls = 0

            def open(self, req, timeout=0):
                self.calls += 1
                data = json.dumps({'message': {'content': json.dumps({'tool': 'run_shell', 'command': 'powershell -c dir'})}}).encode('utf-8')

                class _R:
                    def read(self_r, _n=-1): return data
                    def __enter__(self_r): return self_r
                    def __exit__(self_r, *a): return False
                return _R()

        op = _LoopOpener()
        res = run_ollama_local_agent('Rulează powershell', workspace=self.ws, sandbox='workspace-write', max_steps=15, opener=op)
        self.assertFalse(res['ok'])
        self.assertIn('Buclă repetitivă oprită determinist', res['error'])
        # Stops on step 2 (the first repeat of the rejected call), NOT after 15 steps!
        self.assertEqual(op.calls, 2)


if __name__ == '__main__':
    unittest.main()
