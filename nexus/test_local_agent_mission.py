import hashlib
import io
import json
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
import zipfile
from pathlib import Path

from nexus_local_agent import (
    _exec_tool,
    adaptive_mission_step_budget,
    mission_required_tools,
    run_ollama_local_agent,
)
from nexus_aml_bridge import NexusAMLController
from nexus_mission_provenance import mission_requirement_digest


def mission_tempdir():
    return tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)


class MissionOllama:
    def __init__(self, replies, context=8192):
        self.replies = list(replies)
        self.context = context
        self.requests = []

    def open(self, request, timeout=0):
        if request.full_url.endswith('/api/show'):
            data = {
                'capabilities': ['completion'],
                'model_info': {
                    'general.architecture': 'test',
                    'test.context_length': self.context,
                },
            }
            return io.BytesIO(json.dumps(data).encode('utf-8'))
        self.requests.append(json.loads(request.data))
        reply = self.replies.pop(0)
        return io.BytesIO(json.dumps({
            'message': {'content': json.dumps(reply, ensure_ascii=False)},
            'prompt_eval_count': 32,
            'eval_count': 12,
            'eval_duration': 100000000,
        }).encode('utf-8'))


class MissionExecutorTests(unittest.TestCase):
    def test_adaptive_budget_respects_complexity_and_cap(self):
        complex_prompt = (
            'Inspect archive, calculate SHA-256, extract files, inspect manifest, '
            'apply git patch, verify test baseline, run tests, and report artifact integrity. '
            * 5
        )
        self.assertEqual(adaptive_mission_step_budget(complex_prompt, 200), 200)
        self.assertEqual(adaptive_mission_step_budget(complex_prompt, 150), 150)
        self.assertEqual(adaptive_mission_step_budget('Check one file.', 20), 20)
        self.assertIn('git_apply', mission_required_tools('Apply extracted/qualification.patch with git_apply.'))
        self.assertIn('git_apply', mission_required_tools('Aplică patch-ul autorizat.'))

    def test_mission_shell_denies_python_and_mutating_git(self):
        def unexpected_runner(*args, **kwargs):
            raise AssertionError('Denied commands must not be executed.')

        with mission_tempdir() as tmp:
            for command in ('python -c print(1)', 'git reset --hard', 'git tag --delete v1'):
                result = _exec_tool(
                    'run_shell', {'command': command}, Path(tmp), 'workspace-write',
                    unexpected_runner, mission_execution=True,
                )
                self.assertTrue(result.startswith('EROARE'))

    def test_zip_extraction_checks_hash_and_is_idempotent(self):
        with mission_tempdir() as tmp:
            root = Path(tmp)
            archive = root / 'sample.zip'
            with zipfile.ZipFile(archive, 'w') as bundle:
                bundle.writestr('folder/report.txt', 'verified report\n')
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()

            first = json.loads(_exec_tool(
                'zip_extract',
                {'path': 'sample.zip', 'destination': 'extracted', 'expected_sha256': digest},
                root, 'workspace-write', subprocess.run, mission_execution=True,
            ))
            self.assertEqual(first['status'], 'EXTRACTED_VERIFIED')
            self.assertEqual((root / 'extracted' / 'folder' / 'report.txt').read_text(), 'verified report\n')

            second = json.loads(_exec_tool(
                'zip_extract',
                {'path': 'sample.zip', 'destination': 'extracted', 'expected_sha256': digest},
                root, 'workspace-write', subprocess.run, mission_execution=True,
            ))
            self.assertEqual(second['status'], 'ALREADY_EXTRACTED_VERIFIED')

            with self.assertRaisesRegex(ValueError, 'SHA-256-ul arhivei nu corespunde'):
                _exec_tool(
                    'zip_extract',
                    {'path': 'sample.zip', 'destination': 'other', 'expected_sha256': '0' * 64},
                    root, 'workspace-write', subprocess.run, mission_execution=True,
                )

    def test_run_tests_requires_mandated_selector(self):
        with mission_tempdir() as tmp:
            root = Path(tmp)
            test_dir = root / 'tests'
            test_dir.mkdir()
            test_file = test_dir / 'test_sample.py'
            test_file.write_text(
                'import unittest\n'
                'class SampleTests(unittest.TestCase):\n'
                '    def test_approved(self): self.assertEqual(2 + 2, 4)\n'
                '    def test_other(self): self.assertTrue(True)\n',
                encoding='utf-8',
            )
            denied = _exec_tool(
                'run_tests',
                {'path': 'tests/test_sample.py', 'selector': 'test_other',
                 '_approved_selectors': frozenset({'test_approved'})},
                root, 'workspace-write', subprocess.run, mission_execution=True,
            )
            self.assertTrue(denied.startswith('EROARE PERMISSION'))

            passed = json.loads(_exec_tool(
                'run_tests',
                {'path': 'tests/test_sample.py', 'selector': 'test_approved',
                 '_approved_selectors': frozenset({'test_approved'})},
                root, 'workspace-write', subprocess.run, mission_execution=True,
            ))
            self.assertEqual(passed['status'], 'PASS')
            self.assertEqual(passed['tests_run'], 1)

    def test_git_apply_checks_and_applies_workspace_patch(self):
        if not shutil.which('git'):
            self.skipTest('Git CLI is not installed.')
        with mission_tempdir() as tmp:
            root = Path(tmp)
            repo = root / 'repo'
            repo.mkdir()
            (repo / 'tracked.txt').write_text('before\n', encoding='utf-8')
            for command in (
                ['git', 'init', '-q'],
                ['git', 'config', 'user.email', 'nexus-test@example.invalid'],
                ['git', 'config', 'user.name', 'NEXUS test'],
                ['git', 'add', 'tracked.txt'],
                ['git', 'commit', '-q', '-m', 'fixture'],
            ):
                subprocess.run(command, cwd=repo, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            (root / 'fix.patch').write_text(
                'diff --git a/tracked.txt b/tracked.txt\n'
                '--- a/tracked.txt\n'
                '+++ b/tracked.txt\n'
                '@@ -1 +1 @@\n-before\n+after\n',
                encoding='utf-8',
            )
            result = json.loads(_exec_tool(
                'git_apply', {'path': 'fix.patch', 'repo': 'repo'},
                root, 'workspace-write', subprocess.run, mission_execution=True,
            ))
            self.assertEqual(result['status'], 'APPLIED')
            self.assertEqual((repo / 'tracked.txt').read_text(encoding='utf-8'), 'after\n')

    def test_checkpoint_resume_does_not_repeat_confirmed_write(self):
        with mission_tempdir() as tmp:
            root = Path(tmp)
            first_model = MissionOllama([
                {'tool': 'write_file', 'path': 'note.txt', 'content': 'first'},
                {'tool': 'done', 'summary': 'Așteptare externă.', 'status': 'BLOCKED'},
            ])
            first = run_ollama_local_agent(
                'Scrie o notă locală și oprește-te pentru confirmare.',
                workspace=str(root), sandbox='workspace-write',
                mission_execution=True, max_mission_steps=15, opener=first_model,
            )
            self.assertFalse(first['ok'])
            self.assertEqual((root / 'note.txt').read_text(encoding='utf-8'), 'first')
            (root / 'note.txt').write_text('operator update', encoding='utf-8')

            resumed_model = MissionOllama([
                {'tool': 'write_file', 'path': 'note.txt', 'content': 'first'},
                {'tool': 'done', 'summary': 'Misiunea este încheiată.', 'status': 'COMPLETED'},
            ])
            resumed = run_ollama_local_agent(
                'Scrie o notă locală și oprește-te pentru confirmare.',
                workspace=str(root), sandbox='workspace-write',
                mission_execution=True, max_mission_steps=15, opener=resumed_model,
                resume_evidence=first['evidence_records'],
                resume_completed_steps=first['completed_steps'],
                resume_step_index=first['step_index'],
            )
            self.assertTrue(resumed['ok'], resumed.get('error'))
            self.assertEqual((root / 'note.txt').read_text(encoding='utf-8'), 'operator update')
            self.assertEqual(resumed['mission_metrics']['tool_calls'], 0)

    def test_aml_checkpoint_passes_evidence_and_step_to_explicit_resume(self):
        with mission_tempdir() as tmp:
            root = Path(tmp)
            workspace = root / 'workspace'
            workspace.mkdir()
            controller = NexusAMLController(aml_root=root / 'aml')
            captured = []
            checkpoint_evidence = [{
                'evidence_id': 'E-0001', 'tool': 'list_files', 'args': {'path': '.'},
                'ok': True, 'payload': 'fixture.txt', 'action_fingerprint': 'confirmed-fingerprint',
            }]

            def fake_runner(prompt, **kwargs):
                captured.append(kwargs)
                if len(captured) == 1:
                    kwargs['on_progress'](1, 'L0_NATIVE', checkpoint_evidence, ['list_files'])
                    return {
                        'ok': False, 'state': 'BLOCKED', 'response': 'Partial work.',
                        'error': 'Operator pause.', 'evidence_records': checkpoint_evidence,
                        'completed_steps': ['list_files'], 'step_index': 1,
                        'context_level': 'L0_NATIVE', 'mission_execution': True,
                        'required_mission_tools': [],
                    }
                return {
                    'ok': True, 'response': 'Mission resumed.',
                    'evidence_records': kwargs['resume_evidence'],
                    'completed_steps': kwargs['resume_completed_steps'],
                    'step_index': kwargs['resume_step_index'] + 1,
                    'context_level': 'L0_NATIVE', 'mission_execution': True,
                    'required_mission_tools': [],
                    'mission_requirements_sha256': mission_requirement_digest(
                        kwargs['mission_requirements_prompt']
                    ),
                }

            pause_event = threading.Event()
            message_provider = lambda: ['Operator note.']
            first = controller.run_supervised_local_mission(
                mission_id='M-TEST-RESUME', prompt='Inspect the workspace and report.',
                workspace=str(workspace), sandbox='workspace-write',
                local_agent_runner=fake_runner, mission_execution=True,
                max_mission_steps=40, pause_event=pause_event,
                operator_message_provider=message_provider,
            )
            self.assertIs(captured[0]['pause_event'], pause_event)
            self.assertIs(captured[0]['operator_message_provider'], message_provider)
            checkpoint = first['aml_checkpoint']
            second = controller.run_supervised_local_mission(
                mission_id='M-TEST-RESUME', prompt='Inspect the workspace and report.',
                workspace=str(workspace), sandbox='workspace-write',
                local_agent_runner=fake_runner, mission_execution=True,
                max_mission_steps=40, resume_checkpoint=checkpoint,
            )
            self.assertTrue(second['aml_verification'].passed)
            self.assertEqual(captured[1]['resume_evidence'], checkpoint.evidence_records)
            self.assertEqual(captured[1]['resume_completed_steps'], checkpoint.completed_steps)
            self.assertEqual(captured[1]['resume_step_index'], checkpoint.step_index)
            self.assertEqual(second['aml_checkpoint'].step_index, checkpoint.step_index + 1)

    def test_precondition_error_allows_replan_without_repeating_effect(self):
        with mission_tempdir() as tmp:
            root = Path(tmp)
            archive_path = root / 'sample.zip'
            with zipfile.ZipFile(archive_path, 'w') as archive:
                archive.writestr('report.txt', 'verified\n')
            digest = hashlib.sha256(archive_path.read_bytes()).hexdigest()
            extraction = {
                'tool': 'zip_extract', 'path': 'sample.zip', 'destination': 'extracted',
                'expected_sha256': digest,
            }
            model = MissionOllama([
                extraction,
                extraction,
                {'tool': 'zip_inspect', 'path': 'sample.zip'},
                {'tool': 'sha256_file', 'path': 'sample.zip'},
                extraction,
                {'tool': 'done', 'summary': 'Arhiva verificată și extrasă.', 'status': 'COMPLETED'},
            ])
            result = run_ollama_local_agent(
                'Inspect the ZIP archive, verify SHA-256, and extract the archive to extracted.',
                workspace=tmp, sandbox='workspace-write', mission_execution=True,
                max_mission_steps=20, opener=model,
            )
            self.assertTrue(result['ok'], result.get('error'))
            self.assertEqual((root / 'extracted' / 'report.txt').read_text(encoding='utf-8'), 'verified\n')
            self.assertEqual(result['mission_metrics']['tool_requests'], 5)
            self.assertEqual(result['mission_metrics']['tool_calls'], 3)

    def test_mission_uses_model_declared_context_with_cap(self):
        with mission_tempdir() as tmp:
            model = MissionOllama([
                {'tool': 'done', 'summary': 'Workspace inspectat.', 'status': 'COMPLETED'},
            ], context=32768)
            telemetry = []
            result = run_ollama_local_agent(
                'Inspect the authorized workspace.',
                workspace=tmp, sandbox='read-only', mission_execution=True,
                max_mission_steps=20, max_context_tokens=16384,
                opener=model, on_telemetry=telemetry.append,
            )
            self.assertTrue(result['ok'], result.get('error'))
            self.assertEqual(model.requests[0]['options']['num_ctx'], 16384)
            self.assertEqual(telemetry[0]['model_context_declared'], 32768)
            self.assertEqual(telemetry[0]['step_budget'], 20)

    def test_mission_stops_after_repeated_no_progress(self):
        replies = [
            {'tool': 'read_file', 'path': f'missing-{index}.txt'}
            for index in range(5)
        ]
        with mission_tempdir() as tmp:
            model = MissionOllama(replies)
            result = run_ollama_local_agent(
                'Inspect the authorized workspace.',
                workspace=tmp, sandbox='read-only', mission_execution=True,
                max_mission_steps=20, opener=model,
            )
            self.assertFalse(result['ok'])
            self.assertIn('lipsă de progres', result['error'])
            self.assertEqual(len(result['evidence_records']), 5)
            self.assertEqual(result['mission_metrics']['tool_calls'], 5)

    def test_invalid_json_retry_does_not_execute_an_operation(self):
        with mission_tempdir() as tmp:
            model = MissionOllama([
                'not valid action JSON',
                {'tool': 'done', 'summary': 'Raport valid.', 'status': 'COMPLETED'},
            ])
            result = run_ollama_local_agent(
                'Inspect the authorized workspace.',
                workspace=tmp, sandbox='read-only', mission_execution=True,
                max_mission_steps=20, opener=model,
            )
            self.assertTrue(result['ok'], result.get('error'))
            self.assertEqual(result['mission_metrics']['model_requests'], 2)
            self.assertEqual(result['mission_metrics']['tool_calls'], 0)
            self.assertEqual(result['evidence_records'], [])

    def test_operator_intervention_reaches_next_model_step_without_repeating_work(self):
        with mission_tempdir() as tmp:
            model = MissionOllama([
                {'tool': 'write_file', 'path': 'note.txt', 'content': 'confirmed'},
                {'tool': 'done', 'summary': 'Fișierul a fost verificat.', 'status': 'COMPLETED'},
            ])
            provider_calls = []
            traces = []

            def interventions():
                provider_calls.append(True)
                return ['Include în raport că operatorul a confirmat progresul.'] if len(provider_calls) == 2 else []

            result = run_ollama_local_agent(
                'Scrie o notă și raportează progresul.',
                workspace=tmp, sandbox='workspace-write', mission_execution=True,
                max_mission_steps=20, opener=model,
                operator_message_provider=interventions, on_trace=lambda role, content: traces.append((role, content)),
            )

            self.assertTrue(result['ok'], result.get('error'))
            self.assertEqual(result['mission_metrics']['tool_calls'], 1)
            self.assertEqual((Path(tmp) / 'note.txt').read_text(encoding='utf-8'), 'confirmed')
            self.assertIn('operatorul a confirmat progresul', model.requests[1]['messages'][-1]['content'])
            self.assertTrue(any(role == 'operator' for role, _ in traces))

    def test_pause_event_holds_before_next_model_request_until_continued(self):
        with mission_tempdir() as tmp:
            model = MissionOllama([
                {'tool': 'done', 'summary': 'Workspace inspectat.', 'status': 'COMPLETED'},
            ])
            pause_event = threading.Event()
            pause_event.set()
            preflight_complete = threading.Event()
            result = {}

            def execute():
                result.update(run_ollama_local_agent(
                    'Inspect the authorized workspace.',
                    workspace=tmp, sandbox='read-only', mission_execution=True,
                    max_mission_steps=20, opener=model, pause_event=pause_event,
                    on_telemetry=lambda data: preflight_complete.set(),
                ))

            worker = threading.Thread(target=execute)
            worker.start()
            self.assertTrue(preflight_complete.wait(3))
            time.sleep(0.25)
            self.assertEqual(model.requests, [])
            pause_event.clear()
            worker.join(5)

            self.assertFalse(worker.is_alive())
            self.assertTrue(result.get('ok'), result.get('error'))
            self.assertEqual(len(model.requests), 1)

    def test_completion_is_blocked_when_authorized_git_patch_has_no_evidence(self):
        with mission_tempdir() as tmp:
            root = Path(tmp)
            (root / 'fix.patch').write_text('invalid patch\n', encoding='utf-8')
            model = MissionOllama([
                {'tool': 'git_apply', 'path': 'fix.patch', 'repo': '.'},
                {'tool': 'done', 'summary': 'Patch applied.', 'status': 'COMPLETED'},
            ])
            result = run_ollama_local_agent(
                'Apply the fix.patch using git_apply and report the result.',
                workspace=tmp, sandbox='workspace-write', mission_execution=True,
                max_mission_steps=15, opener=model,
            )
            self.assertFalse(result['ok'])
            self.assertEqual(result['state'], 'BLOCKED')
            self.assertIn('git_apply', result['error'])

    def test_full_pc_mission_is_restricted_to_workspace_write(self):
        with mission_tempdir() as tmp:
            model = MissionOllama([
                {'tool': 'done', 'summary': 'Limitarea verificată.', 'status': 'COMPLETED'},
            ])
            telemetry = []
            result = run_ollama_local_agent(
                'Inspect the authorized workspace.',
                workspace=tmp, sandbox='full-pc', mission_execution=True,
                max_mission_steps=20, opener=model, on_telemetry=telemetry.append,
            )
            self.assertTrue(result['ok'], result.get('error'))
            self.assertEqual(result['permission_preflight']['sandbox'], 'workspace-write')
            self.assertIn('restrâns', telemetry[0]['permission_notice'])
            self.assertIn('Mod sandbox: workspace-write', model.requests[0]['messages'][0]['content'])

    def test_deadline_prevents_effect_after_slow_model_response(self):
        class SlowModel(MissionOllama):
            def open(self, request, timeout=0):
                if request.full_url.endswith('/api/show'):
                    return super().open(request, timeout)
                time.sleep(1.1)
                return super().open(request, timeout)

        with mission_tempdir() as tmp:
            model = SlowModel([
                {'tool': 'write_file', 'path': 'must-not-exist.txt', 'content': 'late'},
            ])
            result = run_ollama_local_agent(
                'Write an authorized note.',
                workspace=tmp, sandbox='workspace-write', mission_execution=True,
                max_mission_steps=15, max_duration_seconds=1, opener=model,
            )
            self.assertFalse(result['ok'])
            self.assertIn('timp', result['error'].lower())
            self.assertFalse((Path(tmp) / 'must-not-exist.txt').exists())
            self.assertEqual(result['mission_metrics']['tool_calls'], 0)


if __name__ == '__main__':
    unittest.main()
