"""RC3 fallback order regressions; no external service or real execution."""
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from nexus_orchestrator import AutopilotController, OrchestratorStore, _codex_execution_started
from nexus_opencode import text_fallback_detailed
from nexus_opencode_project import Result


class FallbackOrderTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = OrchestratorStore(Path(tmp.name) / 'orch')
        self.addCleanup(self.store.close)
        for key, value in {
            'codex_workspace': tmp.name, 'codex_mode': 'primary',
            'opencode_text_fallback': '1', 'ollama_fallback': '1',
            'secondary_provider': 'ollama', 'local_fallback_night_off': '0',
            'aml_enabled': '0',
        }.items():
            self.store.set_setting(key, value)
        self.calls = []
        def codex(*args, **kwargs):
            self.calls.append('CODEX')
            return dict(ok=False, response='', session_id=None,execution_started=False,
                        error='Usage limit reached for Codex')
        def local(*args, **kwargs):
            self.calls.append('ORNITH')
            self.assertEqual(kwargs['model'], 'ornith:9b')
            self.assertTrue(any(e['event'] == 'OPENCODE_FALLBACK_FAILED'
                                for e in self.store.list_events()))
            return dict(ok=True, response='Local answer', error=None)
        self.ap = AutopilotController(self.store, codex_runner=codex,
                                      local_agent_runner=local, background=False)
        self.ap.enabled = True
        self.addCleanup(self.ap.stop)

    def add(self, prompt='Explain the concept of feedback control.'):
        self.store.add_missions([dict(id='M-FALLBACK', agent='CODEX_1',
            scope='LOCAL_AND_GIT', prompt=prompt)], auto_approve=True)

    def run_with(self, result):
        def opencode(job,cancel):
            self.calls.append('OPENCODE')
            self.assertEqual(job['mode'],'TEXT')
            if result['ok']:
                return Result('SUCCESS','CONFIRMED',False,'TEXT_ONLY_OBSERVED',
                              evidence={'delivery':'TEXT_ONLY','text':result['response']})
            return Result('BLOCKED','NONE',True,result['code'])
        with patch('nexus_opencode_host.run_host', side_effect=opencode):
            self.ap.step_once()

    def test_explicit_codex_even_when_configured_secondary(self):
        self.store.set_setting('codex_mode', 'secondary')
        self.add()
        self.run_with(dict(ok=True, response='OpenCode answer', code='OK'))
        self.assertEqual(self.calls, ['CODEX', 'OPENCODE'])
        self.assertEqual(self.store.get('M-FALLBACK')['actual_executor'], 'OPENCODE')
        self.assertEqual(self.store.get('M-FALLBACK')['state'], 'RESULT_READY')

    def test_legacy_presets_cannot_change_fixed_route(self):
        self.store.set_setting('codex_mode', 'disabled')
        self.store.set_setting('primary_provider', 'ollama')
        self.store.set_setting('secondary_provider', 'dezactivat')
        self.add()
        self.run_with(dict(ok=False, response='', code='DAILY_LIMIT', detail='Quota exhausted'))
        self.assertEqual(self.calls, ['CODEX', 'OPENCODE', 'ORNITH'])

    def test_codex_success_never_runs_reserve(self):
        self.ap.codex_runner = Mock(return_value=dict(ok=True, response='Done',
            session_id=None, error=None))
        self.add()
        with patch('nexus_opencode_host.run_host') as opencode:
            self.ap.step_once()
        opencode.assert_not_called()
        self.assertEqual(self.store.get('M-FALLBACK')['actual_executor'], 'CODEX_1')

    def test_coding_fallback_uses_existing_engineering_executor(self):
        self.add('NEXUS_ENGINEERING: {"source_ref":"main","source_path":"nexus/code.py"}\nModify files in the authorized workspace.')
        outcome=Result('SUCCESS','CONFIRMED',False,'LOCAL_EXECUTION_OBSERVED')
        with patch('nexus_opencode_host.run_host',return_value=outcome) as engineering:
            self.ap.step_once()
        engineering.assert_called_once()
        job=engineering.call_args.args[0]
        self.assertEqual(job['mode'],'ENGINEERING')
        self.assertEqual(job['attempt_id'],'M-FALLBACK-ATT-2')
        row=self.store.get('M-FALLBACK')
        self.assertEqual((row['actual_executor'],row['state']),('OPENCODE','RESULT_READY'))
        self.assertEqual(self.calls, ['CODEX'])

    def test_quota_rejection_with_thread_but_no_work_can_fallback(self):
        self.ap.codex_runner = Mock(return_value=dict(ok=False, response='', session_id='fixture',
            execution_started=False, error='Usage limit reached for Codex'))
        self.add()
        self.run_with(dict(ok=True, response='OpenCode answer', code='OK'))
        self.assertEqual(self.calls, ['OPENCODE'])

    def test_pre_execution_login_failure_uses_open_code(self):
        self.ap.codex_runner = Mock(return_value=dict(ok=False, response='', session_id='fixture',
            execution_started=False, error='Authentication required'))
        self.add()
        self.run_with(dict(ok=True, response='OpenCode answer', code='OK'))
        self.assertEqual(self.calls, ['OPENCODE'])

    def test_quota_after_work_is_not_replayed(self):
        self.ap.codex_runner = Mock(return_value=dict(ok=False, response='', session_id='fixture',
            execution_started=True, error='Usage limit reached for Codex'))
        self.add()
        with patch('nexus_opencode_host.run_host') as opencode:
            self.ap.step_once()
        opencode.assert_not_called()
        self.assertEqual(self.store.get('M-FALLBACK')['state'], 'UNCERTAIN')

    def test_quota_transitions_do_not_queue_messages(self):
        self.ap._quota_update(True, {'10080': (0, time.time()+3600)})
        self.ap._check_limits()
        self.assertIsNone(self.ap.pending_report)
        self.ap._quota_update(False, {'10080': (100, time.time()+3600)})
        self.ap._check_limits()
        self.assertIsNone(self.ap.pending_report)
        self.assertNotIn('notice', self.ap.quota)

    def test_real_mission_report_has_only_result(self):
        self.add()
        self.store.record_result('M-FALLBACK', 'fixture result', state='RESULT_READY')
        row = self.store.get('M-FALLBACK')
        with self.ap._lock:
            self.assertTrue(self.ap._queue_report('REP-fixture', 'fixture result',
                ['M-FALLBACK'], result_versions={'M-FALLBACK': row['updated']}))
        self.assertEqual(self.ap.pending_report['text'], 'fixture result')
        self.assertEqual(self.ap.pending_report['result_versions']['M-FALLBACK'], row['updated'])
        self.assertEqual(self.ap.pending_report['mission_ids'], ['M-FALLBACK'])

    def test_known_quota_skips_codex_but_not_first_reserve(self):
        self.ap.codex_blocked_until = time.time() + 300
        self.add()
        self.run_with(dict(ok=True, response='OpenCode answer', code='OK'))
        self.assertEqual(self.calls, ['OPENCODE'])

    def test_opencode_failure_recorded_before_ornith(self):
        self.add()
        self.run_with(dict(ok=False, response='', code='DAILY_LIMIT', detail='Quota exhausted'))
        self.assertEqual(self.calls, ['CODEX', 'OPENCODE', 'ORNITH'])
        row = self.store.get('M-FALLBACK')
        self.assertEqual(row['actual_executor'], 'OLLAMA_LOCAL')
        self.assertIn('DAILY_LIMIT', row['reallocation_reason'])
        self.assertIn('Usage limit', row['reallocation_reason'])

    def test_unauthorized_opencode_records_skip_without_external_call(self):
        self.store.set_setting('opencode_text_fallback', '0')
        self.add()
        self.run_with(dict(ok=True, response='Must not run', code='OK'))
        self.assertEqual(self.calls, ['CODEX', 'ORNITH'])
        self.assertIn('NOT_AUTHORIZED', self.store.get('M-FALLBACK')['reallocation_reason'])

    def test_local_resources_are_not_silently_transmitted(self):
        self.add('Verifică fișierele din workspace.')
        with patch('nexus_opencode_host.run_host') as host:
            self.ap.step_once()
        host.assert_not_called()
        # The integrated route requires a source contract for engineering.
        # Neither text-only OpenCode nor unpinned Ornith may reinterpret it.
        self.assertEqual(self.calls,['CODEX'])
        row=self.store.get('M-FALLBACK')
        self.assertEqual(row['state'],'BLOCKED')
        self.assertIn('COORDINATOR_SOURCE_CONTRACT_REQUIRED',row['response'])

    def test_last_reserve_disabled_keeps_failure_reason(self):
        self.store.set_setting('ollama_fallback', '0')
        self.add()
        self.run_with(dict(ok=False, code='MISSING_WSL', detail='WSL not detected'))
        self.assertEqual(self.calls, ['CODEX', 'OPENCODE'])
        row = self.store.get('M-FALLBACK')
        self.assertEqual(row['state'], 'BLOCKED')
        self.assertIn('MISSING_WSL', row['error'])

    def test_nonquota_execution_failure_not_replayed(self):
        self.ap.codex_runner = Mock(return_value=dict(ok=False, response='partial',
            session_id=None, error='Execution failed'))
        self.add()
        with patch('nexus_opencode_host.run_host') as opencode:
            self.ap.step_once()
        opencode.assert_not_called()
        self.assertEqual(self.store.get('M-FALLBACK')['state'], 'FAILED')


class CodexEvidenceTests(unittest.TestCase):
    def test_thread_is_not_an_execution_but_tool_events_are(self):
        self.assertFalse(_codex_execution_started(
            b'{"type":"thread.started","thread_id":"fixture"}\n{"type":"turn.failed"}\n'))
        self.assertTrue(_codex_execution_started(
            b'{"type":"item.started","item":{"type":"command_execution"}}\n'))
        self.assertTrue(_codex_execution_started(b'malformed event'))


class OpenCodeDiagnosticTests(unittest.TestCase):
    def test_missing_key_and_missing_authorization(self):
        store = Mock()
        store.get_setting.return_value = '0'
        self.assertEqual(text_fallback_detailed(store, 'fixture')['code'], 'NOT_AUTHORIZED')
        store.get_setting.return_value = '1'
        with patch.dict('os.environ', {}, clear=True):
            self.assertEqual(text_fallback_detailed(store, 'fixture')['code'], 'MISSING_API_KEY')


if __name__ == '__main__':
    unittest.main()
