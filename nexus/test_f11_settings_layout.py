"""Static Qt layout contracts and invalid-save navigation; no live Qt/backend."""
import ast
from pathlib import Path
import re
from types import SimpleNamespace
import unittest
from unittest.mock import Mock


SOURCE = Path(__file__).parent / 'nexus_ui' / 'settings_page.py'


class SettingsLayoutTests(unittest.TestCase):
    def setUp(self):
        self.source = SOURCE.read_text(encoding='utf-8')
        cls = next(node for node in ast.parse(self.source).body
                   if isinstance(node, ast.ClassDef) and node.name == 'SettingsPage')
        self.methods = {node.name: node for node in cls.body if isinstance(node, ast.FunctionDef)}

    def test_tab_order_and_widget_placement(self):
        calls = [node for node in ast.walk(self.methods['_build_pages']) if isinstance(node, ast.Call)]
        tabs = sorted((node for node in calls if ast.unparse(node.func) == 'self.executor_tabs.addTab'),
                      key=lambda node: node.lineno)
        self.assertEqual([(ast.unparse(c.args[0]), ast.literal_eval(c.args[1])) for c in tabs],
                         [('p_exec', 'Configurare'), ('p_models', 'Codex'),
                          ('p_local', 'AI Local'), ('p_candidates', 'Alternative')])
        placements = {ast.unparse(node) for node in calls}
        for placement in ('l_models.addWidget(c_mod)', 'l_local.addWidget(local_info)',
                          'l_local.addWidget(chat_card)', 'l_candidates.addWidget(c_nemo)',
                          'l_candidates.addWidget(approval_card)'):
            self.assertIn(placement, placements)

    def test_sections_share_scoped_flat_style(self):
        self.assertIn('return self._executor_card(title)', ast.unparse(self.methods['_make_group_card']))
        self.assertIn('QFrame#SettingsSection', self.source)
        self.assertIn('background: transparent; border: none; border-top: 1px solid', self.source)
        self.assertNotIn('QFrame#ExecutorCard', self.source)

    def invalid_save(self, nemo, codex, tab):
        scope = {'re': re}
        exec(compile(ast.Module(body=[self.methods['save_all']], type_ignores=[]), str(SOURCE), 'exec'), scope)
        page = SimpleNamespace(nemotron_model_edit=Mock(), codex_mission_model_combo=Mock(),
                               executor_tabs=Mock(), _alternatives_scroll=Mock(),
                               open_executors_section=Mock(), save_lbl=Mock(), backend=Mock())
        page.nemotron_model_edit.text.return_value = nemo
        page.codex_mission_model_combo.currentText.return_value = codex
        scope['save_all'](page)
        page.open_executors_section.assert_called_once_with()
        page.executor_tabs.setCurrentIndex.assert_called_once_with(tab)
        self.assertEqual(page.backend.mock_calls, [])
        return page

    def test_invalid_nemotron_focuses_moved_field_without_write(self):
        page = self.invalid_save('', 'default', 3)
        page.nemotron_model_edit.setFocus.assert_called_once_with()
        page._alternatives_scroll.ensureWidgetVisible.assert_called_once_with(page.nemotron_model_edit)

    def test_invalid_codex_still_focuses_codex_without_write(self):
        page = self.invalid_save('valid', '', 1)
        page.codex_mission_model_combo.setFocus.assert_called_once_with()
        page._alternatives_scroll.ensureWidgetVisible.assert_not_called()

    def test_candidate_unknown_status_is_explicit(self):
        self.assertIn('if opencode is False else "necunoscut"', self.source)
        self.assertIn('if gemini is False else "necunoscută"', self.source)
        self.assertIn('Acces API, tarif și calificare: neverificate.', self.source)


if __name__ == '__main__':
    unittest.main()
