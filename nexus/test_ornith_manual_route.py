"""Test the actual backend advice method without Qt or model/network calls."""
import ast
from pathlib import Path
import re
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from nexus_redaction import redact_secrets
import nexus_ollama


class OrnithManualRouteTests(unittest.TestCase):
    def setUp(self):
        tree = ast.parse(Path('nexus_ui/backend.py').read_text(encoding='utf-8'))
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'BackendAdapter')
        method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == 'request_brain_advice')
        self.apply = Mock(return_value={'kind': 'OBSERVE', 'target': '', 'message': ''})
        env = dict(re=re, redact_secrets=redact_secrets, apply_local_action=self.apply,
                   nexus_ollama=nexus_ollama)
        exec(compile(ast.Module(body=[method], type_ignores=[]), 'backend_fixture', 'exec'), env)
        self.ask = env['request_brain_advice']
        self.settings = {}
        store = SimpleNamespace(_lock=threading.RLock(), get_setting=self.settings.get,
                                set_setting=lambda k,v: self.settings.__setitem__(k,v), log=Mock())
        self.be = SimpleNamespace(store=store, _closed=False, _lock=threading.RLock(), _brain_busy=False,
                                  _active_runs={}, _start_worker_locked=lambda work: work(),
                                  aml_enabled=Mock(return_value=True), diagnostic_snapshot=lambda: {},
                                  primary_provider=lambda: 'codex', local_fallback_allowed=Mock(return_value=True),
                                  orchestrator_model=lambda: 'legacy-model', _aml_cloud_infer=Mock(),
                                  brain_advice_ready=SimpleNamespace(emit=Mock()),
                                  aml=SimpleNamespace(analyze_operations=Mock(return_value={
                                      'choice': 'WAIT', 'target': '', 'summary': 'Fixture', 'advisory_only': True})))

    def run_advice(self, **kwargs):
        self.assertTrue(self.ask(self.be, 'Care este starea?', **kwargs))
        self.assertFalse(self.be._brain_busy)
        return self.be.brain_advice_ready.emit.call_args.args[0]

    def test_explicit_manual_route_reports_actual_provider_without_actions(self):
        self.settings['brain_manual_runtime'] = 'llama.cpp'
        self.be.aml.analyze_operations.return_value['choice'] = 'ESCALATE_REVIEW'
        result = self.run_advice()
        self.assertTrue(result['ok'])
        self.assertEqual((result['provider'], result['model']), ('llama.cpp', 'ornith:9b'))
        self.assertTrue(result['operator_text_used'])
        self.assertEqual(result['local_decision']['kind'], 'ADVISORY_ONLY')
        self.assertEqual(self.be.aml.analyze_operations.call_args.kwargs['local_runtime'], 'llama.cpp')
        self.apply.assert_not_called()
        self.be._aml_cloud_infer.assert_not_called()

    def test_disallowed_or_invalid_runtime_does_not_infer(self):
        for runtime, allowed in (('llama.cpp', False), ('unknown', True)):
            self.settings['brain_manual_runtime'] = runtime
            self.be.local_fallback_allowed.return_value = allowed
            self.assertFalse(self.run_advice()['ok'])
        self.be.aml.analyze_operations.assert_not_called()
        self.apply.assert_not_called()

    def test_failure_does_not_fallback_or_apply(self):
        self.settings['brain_manual_runtime'] = 'llama.cpp'
        self.be.aml.analyze_operations.side_effect = RuntimeError('Fixture offline')
        with patch.object(nexus_ollama, 'ensure_ollama_running') as start:
            result = self.run_advice()
        self.assertFalse(result['ok'])
        self.be.aml.analyze_operations.assert_called_once()
        self.be._aml_cloud_infer.assert_not_called()
        self.apply.assert_not_called()
        start.assert_not_called()

    def test_default_preserves_legacy_route(self):
        result = self.run_advice()
        self.assertEqual((result['provider'], result['model']), ('ollama', 'legacy-model'))
        self.assertNotIn('local_runtime', self.be.aml.analyze_operations.call_args.kwargs)
        self.apply.assert_called_once()

    def test_automatic_cloud_metadata_path_unchanged(self):
        self.settings['brain_manual_runtime'] = 'llama.cpp'
        result = self.run_advice(automatic=True)
        self.assertEqual(result['provider'], 'codex')
        self.assertFalse(result['operator_text_used'])
        call = self.be.aml.analyze_operations.call_args
        self.assertEqual(call.args[1], 'Analizează starea operațională observată.')
        self.assertEqual(call.kwargs['history'], ())
        self.assertNotIn('local_runtime', call.kwargs)
        self.apply.assert_called_once()

    def test_settings_is_explicit_protected_edit(self):
        from nexus_ui.ops_helpers import plan_protected_settings
        source = Path('nexus_ui/settings_page.py').read_text(encoding='utf-8')
        ast.parse(source)
        self.assertIn('"brain_manual_runtime": (self.brain_runtime_combo,', source)
        self.assertIn('self.brain_runtime_combo.addItem("Ornith 9B · llama.cpp (experimental)", "llama.cpp")', source)
        k = 'brain_manual_runtime'
        def plan(wanted, stored):
            return plan_protected_settings(('codex','primary'), ('codex','primary'), 'codex', False,
                'read-only','read-only','read-only', False, {k:wanted}, {k:'legacy'}, {k:stored}, {k:None})
        self.assertEqual(plan('legacy', None), {})
        self.assertEqual(plan('llama.cpp', None), {k:'llama.cpp'})
        self.assertIsNone(plan('llama.cpp', 'legacy'))


if __name__ == '__main__':
    unittest.main()
