"""Offscreen team URL synchronization against temporary data. No browser or service."""
import os
import tempfile
import threading
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt, QObject, Signal
from PySide6.QtWidgets import QApplication

from nexus_conversations import Desk
from nexus_orchestrator import OrchestratorStore
from nexus_ui.backend import BackendAdapter
from nexus_ui.team_page import TeamPage

ROLE = 'WORKER_GPT_I'
BASE = 'https://chatgpt.com/g/g-p-demo-nazera/c/'
OLD, NEW, DRAFT = (BASE + suffix for suffix in ('old', 'new', 'draft'))


class Fixture(QObject):
    missions_changed = Signal()
    execution_state_changed = Signal()
    status_message = Signal(str)

    dynamic_team_agents = BackendAdapter.dynamic_team_agents
    save_dynamic_team_agent = BackendAdapter.save_dynamic_team_agent

    def open_all_chats(self): raise AssertionError('no browser')
    def display_codex_path(self): return ''
    def nemotron_runtime_status(self): return {'model': 'test', 'available': False, 'configured': False}
    def codex_mode(self): return 'disabled'
    def active_executions(self): return []
    def sandbox(self): return 'read-only'
    def orchestrator_model(self): return 'test'


@unittest.skipUnless(os.environ.get("QT_QPA_PLATFORM") == "offscreen", "requires isolated Qt")
class RotationTeamTests(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.b = Fixture()
        self.b.desk = Desk(Path(temp.name)/'desk')
        self.addCleanup(self.b.desk.close)
        self.b.store = OrchestratorStore(Path(temp.name)/'store')
        self.addCleanup(self.b.store.close)
        self.b.desk.register(ROLE, OLD)
        self.page = TeamPage(self.b)
        self.addCleanup(self.page.close)
        self.page.show()
        self.app.processEvents()
        self.select(ROLE)

    def select(self, role):
        items = self.page.agent_list
        items.setCurrentItem(next(items.item(i) for i in range(items.count())
                                  if items.item(i).data(Qt.ItemDataRole.UserRole)['role'] == role))

    def test_bridge_signal_and_hidden_page_use_new_link(self):
        def rotate():
            self.b.desk.register(ROLE, NEW, expected_url=OLD)
            self.b.missions_changed.emit()
        worker = threading.Thread(target=rotate)
        worker.start()
        worker.join()
        self.app.processEvents()
        self.assertEqual(self.page.url_edit.text(), NEW)
        self.assertEqual(self.page._selected_role, ROLE)
        self.assertFalse(self.page.btn_save_url.isEnabled())
        self.page.hide()
        self.b.desk.register(ROLE, DRAFT, expected_url=NEW)
        self.b.missions_changed.emit()
        self.page.show()
        self.assertEqual(self.page.url_edit.text(), DRAFT)

    def test_draft_survives_refresh_selection_and_conflict(self):
        self.page.url_edit.setText(DRAFT)
        self.b.execution_state_changed.emit()
        self.assertEqual(self.page.url_edit.text(), DRAFT)
        self.select('COORDONATOR')
        self.b.desk.register(ROLE, NEW)
        self.b.missions_changed.emit()
        self.select(ROLE)
        self.assertEqual(self.page.url_edit.text(), DRAFT)
        self.assertIn(NEW, self.page.url_conflict.text())
        self.assertFalse(self.page.btn_save_url.isEnabled())
        self.page._save_url()
        self.assertEqual(self.b.desk.mapping()[ROLE], NEW)
        self.page.btn_use_url.click()
        self.assertEqual(self.page.url_edit.text(), NEW)
        self.page.url_edit.setText(DRAFT)
        self.page._save_url()
        self.assertEqual(self.b.desk.mapping()[ROLE], DRAFT)

    def test_race_before_signal_rejects_stale_save(self):
        self.page.url_edit.setText(DRAFT)
        self.b.desk.register(ROLE, NEW)
        self.page._save_url()
        self.assertEqual(self.b.desk.mapping()[ROLE], NEW)
        self.assertEqual(self.page.url_edit.text(), DRAFT)
        self.assertFalse(self.page.btn_save_url.isEnabled())

    def test_dynamic_form_does_not_restore_retired_link(self):
        role = 'TEST_AGENT'
        self.b.save_dynamic_team_agent(role, {'url':BASE+'initial','name':'old'}, expected_url='')
        self.b.desk.register(role, BASE+'rotated')
        self.assertEqual(self.b.dynamic_team_agents()[role]['url'], BASE+'rotated')
        with self.assertRaises(ValueError):
            self.b.save_dynamic_team_agent(role, {'url':DRAFT, 'name':'bad'}, expected_url=BASE+'initial')
        self.assertEqual(self.b.store.dynamic_agents()[role]['name'], 'old')
        self.b.save_dynamic_team_agent(role, {'url':BASE+'initial','name':'new'}, expected_url=BASE+'initial')
        self.assertEqual(self.b.store.dynamic_agents()[role]['url'], BASE+'rotated')
        self.assertEqual(self.b.desk.mapping()[role], BASE+'rotated')
        self.select(role)
        self.page.url_edit.setText(DRAFT)
        self.page._save_url()
        self.assertEqual(self.b.store.dynamic_agents()[role]['url'], DRAFT)
        self.assertEqual(self.b.desk.mapping()[role], DRAFT)
