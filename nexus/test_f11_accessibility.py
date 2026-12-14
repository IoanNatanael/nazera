"""Presentation regression and optional isolated Qt widget checks for F11.3."""
import ast
import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

UI = Path(__file__).parent / 'nexus_ui'


def method(source, name, class_name, scope=None):
    tree = ast.parse(source)
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == class_name)
    node = next(node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == name)
    namespace = {} if scope is None else dict(scope)
    exec(compile(ast.Module(body=[node], type_ignores=[]), '<UI fixture>', 'exec'), namespace)
    return namespace[name]


class AccessibilityContracts(unittest.TestCase):
    def setUp(self):
        self.settings = (UI / 'settings_page.py').read_text(encoding='utf-8')
        self.overview = (UI / 'overview_page.py').read_text(encoding='utf-8')

    def test_compact_layout_follows_actual_panel_width(self):
        update = method(self.overview, 'set_compact_width', 'OverviewPage')
        page = SimpleNamespace(_compact_mode=False, left_wrap=Mock(), _layout_kpis=Mock())
        page.left_wrap.width.return_value = 620
        update(page, False)
        self.assertTrue(page._compact_mode)
        self.assertFalse(page._compact_window_hint)
        page._layout_kpis.assert_called_once_with(cols=2)
        update(page, False)
        page._layout_kpis.assert_called_once_with(cols=2)
        page.left_wrap.width.return_value = 800
        update(page, False)
        page._layout_kpis.assert_called_with(cols=4)
        self.assertFalse(page._compact_mode)
        update(page, True)
        self.assertTrue(page._compact_mode)
        page._layout_kpis.assert_called_with(cols=2)
        self.assertIn('self.left_wrap.installEventFilter(self)', self.overview)

    def test_cached_quota_repaints_only_on_change(self):
        rows = object()
        update = method(self.overview, '_refresh_quota', 'OverviewPage', {'quota_details': lambda _: rows})
        panel = Mock()
        page = SimpleNamespace(backend=SimpleNamespace(autopilot=None), quota_panel=panel)
        update(page)
        panel.set_rows.assert_called_once_with(rows)
        widget = (UI / 'quota_widget.py').read_text(encoding='utf-8')
        update_panel = method(widget, 'set_rows', 'QuotaPanel')
        view = SimpleNamespace(_last=rows, _widgets=[(Mock(), Mock(), Mock(), Mock())])
        update_panel(view, rows)
        for control in view._widgets[0]:
            self.assertEqual(control.mock_calls, [])
        self.assertIn('quota_panel.set_rows(quota_details', self.settings)

    def test_keyboard_focus_indicators_and_named_controls(self):
        for snippet in ('SettingsCategoryList:focus', 'PrimaryBtn:focus',
                        'ModelPicker:focus', 'QTabBar::tab:focus'):
            self.assertIn(snippet, self.settings)
        for snippet in ('self.setAccessibleName(title)', 'self.setAccessibleDescription(f"{n} misiuni")',
                        'self.search_edit.setAccessibleName', 'self.mission_list.setAccessibleName',
                        'self.triage_list.setAccessibleName', 'QPushButton:focus'):
            self.assertIn(snippet, self.overview)

    def test_settings_headings_and_form_can_wrap(self):
        self.assertIn('hdr.setWordWrap(True)', self.settings)
        self.assertIn('label.setWordWrap(True)', self.settings)
        self.assertIn('QFormLayout.RowWrapPolicy.WrapLongRows', self.settings)


@unittest.skipUnless(os.environ.get('NEXUS_QT_SMOKE') == '1' and importlib.util.find_spec('PySide6'),
                     'Optional isolated Qt smoke: requires PySide6 and NEXUS_QT_SMOKE=1')
class QtWidgetSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_settings_section_renders_without_backend(self):
        from PySide6.QtWidgets import QFormLayout, QLabel, QLineEdit
        from nexus_ui.settings_page import SettingsPage
        section, form = SettingsPage._executor_card('Configurarea modelelor locale și a resurselor')
        try:
            form.addRow('Model', QLineEdit('fixture'))
            section.resize(420, 180)
            section.show()
            self.app.processEvents()
            self.assertEqual(form.rowWrapPolicy(), QFormLayout.RowWrapPolicy.WrapLongRows)
            self.assertTrue(section.findChildren(QLabel)[0].wordWrap())
            self.assertFalse(section.grab().isNull())
        finally:
            section.close()

    def test_quota_panel_renders_compact_examples(self):
        from nexus_ui.quota_display import quota_details
        from nexus_ui.quota_widget import QuotaPanel
        now = 1800000000
        panel = QuotaPanel()
        try:
            rows = quota_details({'at': now, 'windows': {'300': [78, now+3600],
                                 '10080': [28, now+2*86400+3*3600]}}, now=now)
            panel.set_rows(rows)
            panel.resize(520, 160)
            panel.show()
            self.app.processEvents()
            self.assertEqual(panel._widgets[0][1].text(), '78%')
            self.assertEqual(panel._widgets[1][3].text(), 'Se resetează în 2z 3h')
            self.assertFalse(panel.grab().isNull())
            panel.set_rows(quota_details(None, now=now))
            self.assertTrue(panel._widgets[0][2].isHidden())
        finally:
            panel.close()

    def test_kpi_is_accessible_and_rendered_without_backend(self):
        from nexus_ui.overview_page import KpiButton
        from nexus_ui.theme import ACCENT_MINT
        button = KpiButton('ready', 'Rezultate gata', ACCENT_MINT)
        try:
            button.set_count(3)
            button.setChecked(True)
            button.show()
            self.app.processEvents()
            self.assertEqual(button.accessibleName(), 'Rezultate gata')
            self.assertEqual(button.accessibleDescription(), '3 misiuni')
            self.assertTrue(button.isChecked())
            self.assertFalse(button.grab().isNull())
        finally:
            button.close()


if __name__ == '__main__':
    unittest.main()
