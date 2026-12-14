import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtWidgets import QApplication
from nexus_ui.backend import BackendAdapter


class CloudFirstStrategyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.backend = BackendAdapter(self.root/'handoff', self.root/'data', self.root/'aml', start_bridge=False)
        self.addCleanup(self.backend.close)
        self.backend.store.set_setting('aml_enabled', '0')
        self.backend.store.set_setting('local_fallback_night_off', '0')
        self.backend.store.set_setting('ollama_fallback', '1')
        self.mid = self.backend.store.create_local_chat('agent', 'gemma4:e4b', workspace=str(self.root), sandbox='read-only')

    def turn(self, prompt='Salut'):
        self.backend.run_agent_chat_turn(self.mid, prompt, mode='chat', model='gemma4:e4b',
                                         workspace=str(self.root), history_msgs=[])
        for worker in list(self.backend._workers):
            worker.join(timeout=5)
            self.assertFalse(worker.is_alive())
        return self.backend.store.get_chat(self.mid)[-1]['content']

    def test_codex_primary_uses_low_and_no_ollama(self):
        with patch('nexus_ui.backend.run_codex_mission', return_value={'ok': True, 'response': 'cloud', 'error': None}) as codex, \
             patch('nexus_ui.backend.nexus_ollama.chat_only_reply') as ollama:
            self.assertIn('cloud', self.turn())
        self.assertEqual(codex.call_args.kwargs['model'], 'gpt-6-sol')
        self.assertEqual(codex.call_args.kwargs['reasoning'], 'low')
        self.assertEqual(codex.call_args.kwargs['sandbox'], 'read-only')
        ollama.assert_not_called()

    def test_exact_calculation_uses_no_provider(self):
        with patch('nexus_ui.backend.run_codex_mission') as codex, \
             patch('nexus_ui.backend.nexus_ollama.chat_only_reply') as ollama:
            self.assertIn('42', self.turn('6*7'))
        codex.assert_not_called()
        ollama.assert_not_called()

    def test_one_fallback_then_controlled_return(self):
        with patch('nexus_ui.backend.run_codex_mission', return_value={'ok': False, 'response': '', 'error': 'offline'}) as codex, \
             patch('nexus_ui.backend.nexus_ollama.ensure_ollama_running', return_value=(True, True)), \
             patch('nexus_ui.backend.nexus_ollama.chat_only_reply', return_value={'ok': True, 'response': 'local'}) as ollama:
            self.assertIn('local', self.turn())
            self.assertIn('local', self.turn('Din nou'))
        self.assertEqual(codex.call_count, 1)  # cooldown avoids duplicate cloud credits
        self.assertEqual(ollama.call_count, 2)
        self.backend.store.set_setting('cloud_retry_after', '0')
        with patch('nexus_ui.backend.run_codex_mission', return_value={'ok': True, 'response': 'cloud returned', 'error': None}) as codex, \
             patch('nexus_ui.backend.nexus_ollama.chat_only_reply') as ollama:
            self.assertIn('cloud returned', self.turn('Revino'))
        self.assertEqual(codex.call_count, 1)
        ollama.assert_not_called()

    def test_night_disables_local_fallback(self):
        self.backend.store.set_setting('local_fallback_night_off', '1')
        with patch('nexus_ui.backend.time.localtime') as now:
            now.return_value.tm_hour = 23
            self.assertFalse(self.backend.local_fallback_allowed())

    def test_watchdog_does_not_start_ollama_for_codex_primary(self):
        self.assertFalse(self.backend.ollama_auto_start_allowed())
        self.backend.store.set_setting('primary_provider', 'ollama')
        self.assertTrue(self.backend.ollama_auto_start_allowed())

    def test_aml_cloud_receives_only_filtered_metadata(self):
        self.backend.store.set_setting('aml_enabled', '1')
        captured = {}
        def analyze(evidence, question, *, infer=None, history=()):
            captured.update(evidence=evidence, question=question, infer=infer, history=history)
            return {'choice': 'OBSERVE', 'target': '', 'summary': 'Monitorizare',
                    'observed_at': evidence['observed_at']}
        with patch.object(self.backend.aml, 'analyze_operations', side_effect=analyze), \
             patch('nexus_ui.backend.apply_local_action', return_value={'kind': 'OBSERVE', 'message': '', 'target': ''}):
            self.assertTrue(self.backend.request_brain_advice('secret-name@example.com', automatic=True))
            for worker in list(self.backend._workers):
                worker.join(timeout=5)
        self.assertEqual(captured['question'], 'Analizează starea operațională observată.')
        self.assertEqual(captured['history'], ())
        self.assertNotIn('secret-name@example.com', str(captured['evidence']))
        self.assertTrue(callable(captured['infer']))


if __name__ == '__main__':
    unittest.main()
