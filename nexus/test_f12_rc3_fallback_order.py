"""RC3 fallback order regressions; no external service or real execution."""
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from nexus_orchestrator import AutopilotController, OrchestratorStore
from nexus_opencode import text_fallback_detailed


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
            return dict(ok=False, response='', session_id=None,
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
        def opencode(*args, **kwargs):
            self.calls.append('OPENCODE')
            return result
        with patch('nexus_opencode.text_fallback_detailed', side_effect=opencode):
            self.ap.step_once()

    def test_explicit_codex_even_when_configured_secondary(self):
        self.store.set_setting('codex_mode', 'secondary')
        self.add()
        self.run_with(dict(ok=True, response='OpenCode answer', code='OK'))
        self.assertEqual(self.calls, ['CODEX', 'OPENCODE'])
        self.assertEqual(self.store.get('M-FALLBACK')['actual_executor'], 'OPENCODE')
        self.assertEqual(self.store.get('M-FALLBACK')['state'], 'RESULT_READY')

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
        self.run_with(dict(ok=True, response='Must not run', code='OK'))
        self.assertEqual(self.calls, ['CODEX', 'ORNITH'])
        self.assertIn('LOCAL_RESOURCES_REQUIRED', self.store.get('M-FALLBACK')['reallocation_reason'])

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
        with patch('nexus_opencode.text_fallback_detailed') as opencode:
            self.ap.step_once()
        opencode.assert_not_called()
        self.assertEqual(self.store.get('M-FALLBACK')['state'], 'FAILED')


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
