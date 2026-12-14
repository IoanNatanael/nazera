"""NICE 1.1 regression fixtures. No actual screen capture or external launch."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import os

from nexus_practical_local import (capture_draft, capture_attachment, check_text,
    compare_reviews, report_text, review_files, selected_relative, selected_root)
from test_nice_desktop_interaction import png


class PracticalLocalTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / 'project'
        self.root.mkdir()
        self.sample = self.root / 'sample.py'
        self.sample.write_text('x = 1\n', encoding='utf-8')

    def test_selected_root_bound(self):
        self.assertEqual(selected_root(self.root, self.root), self.root)
        other = self.root / 'other'; other.mkdir()
        with self.assertRaises(ValueError):
            selected_root(other, self.root)

    def test_outside_selection_rejected(self):
        p = self.root.parent / 'outside.py'; p.write_text('x=2')
        with self.assertRaises(ValueError):
            review_files(self.root, [p])

    def test_relative_selection_rejected(self):
        with self.assertRaises(ValueError):
            selected_relative(self.root, 'sample.py')

    def test_private_path_rejected(self):
        private = self.root / '.env'; private.write_text('synthetic')
        with self.assertRaises(ValueError):
            review_files(self.root, [private])

    def test_link_rejected(self):
        link = self.root / 'alias.py'
        try: link.symlink_to(self.sample)
        except OSError: self.skipTest('Symlink unavailable')
        with self.assertRaises(ValueError):
            review_files(self.root, [link])

    def test_hardlink_rejected(self):
        link = self.root / 'alias.py'
        try: os.link(self.sample, link)
        except OSError: self.skipTest('Hardlink unavailable')
        with self.assertRaises(ValueError):
            review_files(self.root, [link])

    def test_count_duplicate_and_bounds(self):
        for paths in ([], [self.sample]*2, [self.sample]*5):
            with self.assertRaises(ValueError): review_files(self.root, paths)
        self.sample.write_bytes(b'x' * (65536 + 1))
        with self.assertRaises(ValueError): review_files(self.root, [self.sample])

    def test_non_utf8_refused(self):
        self.sample.write_bytes(b'\xff')
        with self.assertRaises(ValueError): review_files(self.root, [self.sample])

    def test_python_static_never_executes(self):
        # If imported/executed, this fixture raises; compilation must not do so.
        original = b'raise RuntimeError("synthetic fixture; never run")\n'
        self.sample.write_bytes(original)
        result = review_files(self.root, [self.sample])
        self.assertEqual(result.files[0].status, 'STATIC_PASS')
        self.assertEqual(result.files[0].digest, hashlib.sha256(original).hexdigest())
        self.assertEqual(self.sample.read_bytes(), original)
        self.assertIn('Fișiere executate: 0', report_text(result))

    def test_python_compiler_context_error(self):
        self.assertEqual(check_text('a.py', 'return 1')[0], 'STATIC_FAIL')
        self.assertEqual(check_text('a.py', 'def f(:')[0], 'STATIC_FAIL')

    def test_proposed_python_invalid_context_cannot_be_staged(self):
        from nexus_batch_files import capture_candidate
        from nexus_protected_workspace import preview_change
        proposed = 'return 1\n'
        preview = preview_change(self.root, 'sample.py', proposed)
        with self.assertRaises(ValueError):
            capture_candidate('chat', self.root, 'sample.py', proposed, preview)
        self.assertEqual(self.sample.read_text(), 'x = 1\n')

    def test_json_duplicate_and_csv_shape(self):
        self.assertEqual(check_text('a.json', '{"x":1,"x":2}')[0], 'STATIC_FAIL')
        self.assertEqual(check_text('a.json', '{"x":1}')[0], 'STATIC_PASS')
        self.assertEqual(check_text('a.csv', 'a,b\n1\n')[0], 'STATIC_FAIL')
        self.assertEqual(check_text('a.csv', 'a,b\n1,2\n')[0], 'STATIC_PASS')
        self.assertEqual(check_text('a.txt', 'x')[0], 'NOT_CHECKED')

    def test_recheck_exact_bytes(self):
        before = review_files(self.root, [self.sample])
        self.assertEqual(compare_reviews(before, review_files(self.root, [self.sample])), (('sample.py','IDENTIC'),))
        self.sample.write_text('x=2\n')
        after = review_files(self.root, [self.sample])
        changes = compare_reviews(before, after)
        self.assertEqual(changes, (('sample.py','SCHIMBAT'),))
        self.assertIn('SCHIMBAT', report_text(after, changes))
        second = self.root/'second.py'; second.write_text('x=1')
        with self.assertRaises(ValueError): compare_reviews(before, review_files(self.root,[second]))

    def test_capture_draft_does_not_mutate(self):
        files = []
        self.assertEqual(capture_draft('Obiectiv', files), '/desktop Obiectiv')
        self.assertEqual(files, [])
        with self.assertRaises(ValueError): capture_draft('/planifica x', files)
        with self.assertRaises(ValueError): capture_draft('x', [{'name':'data.txt'}])

    def test_capture_requires_approval_and_exact_bytes(self):
        data = png((0,0,255))
        with self.assertRaises(ValueError): capture_attachment(data, [])
        attachment = capture_attachment(data, [], approved=True)
        self.assertEqual(attachment['data'], data)
        self.assertEqual(attachment['clipboard_sha'], hashlib.sha256(data).hexdigest())
        with self.assertRaises(ValueError): capture_attachment(data, [attachment], approved=True)
        with self.assertRaises(ValueError): capture_draft('/desktop x', [attachment])
        self.assertEqual(capture_draft('/desktop-verifica x', [attachment]), '/desktop-verifica x')

    def test_invalid_capture(self):
        with self.assertRaises(ValueError): capture_attachment(b'not png', [], approved=True)


os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
try:
    from PySide6.QtWidgets import QApplication
    from nexus_ui.backend import BackendAdapter
    from nexus_ui.agent_workspace import AgentWorkspacePage
    QT_AVAILABLE = True
except ImportError:
    QT_AVAILABLE = False


@unittest.skipUnless(QT_AVAILABLE, 'PySide6 required for integration tests')
class PracticalLocalUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.backend = BackendAdapter(self.root/'handoff', self.root/'data', self.root/'aml', start_bridge=False)
        self.addCleanup(self.backend.close)
        self.mid = self.backend.store.create_local_chat('agent','mock',workspace=str(self.root),sandbox='read-only')
        with patch.object(self.backend,'refresh_models_async'):
            self.page = AgentWorkspacePage(self.backend)
        self.addCleanup(self.page.close)
        self.page.select_conversation(self.mid)
        self.page.composer_edit.setPlainText('Obiectiv')

    def test_capture_cancel_preserves_draft(self):
        with patch.object(self.page,'_grab_desktop_png',return_value=png((0,0,255))), \
             patch.object(self.page,'_confirm_desktop_png',return_value=False), \
             patch.object(self.backend,'run_agent_chat_turn') as run, \
             patch.object(self.backend.store.artifacts,'save_artifact') as save:
            self.page._capture_desktop(); run.assert_not_called(); save.assert_not_called()
        self.assertEqual(self.page.composer_edit.toPlainText(),'Obiectiv')
        self.assertEqual(self.page._attachments,[])

    def test_confirmed_capture_only_attaches(self):
        data = png((0,0,255))
        with patch.object(self.page,'_grab_desktop_png',return_value=data), \
             patch.object(self.page,'_confirm_desktop_png',return_value=True), \
             patch.object(self.backend,'run_agent_chat_turn') as run, \
             patch.object(self.backend.store.artifacts,'save_artifact') as save:
            self.page._capture_desktop(); run.assert_not_called(); save.assert_not_called()
        self.assertEqual(self.page.composer_edit.toPlainText(),'/desktop Obiectiv')
        self.assertEqual(self.page._attachments[0]['data'],data)

    def test_confirmed_capture_exact_bytes_sent_only_on_send(self):
        import base64
        from PySide6.QtGui import QImage
        data = self.page._vision_bytes(QImage.fromData(png((0,0,255))))
        with patch.object(self.page,'_grab_desktop_png',return_value=data), \
             patch.object(self.page,'_confirm_desktop_png',return_value=True):
            self.page._capture_desktop()
        with patch.object(self.backend,'run_agent_chat_turn') as run, \
             patch.object(self.backend.store.artifacts,'save_artifact',wraps=self.backend.store.artifacts.save_artifact) as save:
            self.page._on_send(); run.assert_called_once(); save.assert_called_once()
            self.assertEqual(base64.b64decode(run.call_args.kwargs['images'][0]),data)
            self.assertEqual(save.call_args.kwargs['content'],data)

    def test_changed_draft_during_preview_refused(self):
        def change(_):
            self.page.composer_edit.setPlainText('changed')
            return True
        with patch.object(self.page,'_grab_desktop_png',return_value=png((0,0,255))), \
             patch.object(self.page,'_confirm_desktop_png',side_effect=change):
            self.page._capture_desktop()
        self.assertEqual(self.page._attachments,[])
        self.assertEqual(self.page.composer_edit.toPlainText(),'changed')

    def test_open_folder_requires_explicit_approval(self):
        from PySide6.QtWidgets import QMessageBox
        with patch.object(self.page,'_local_scope',return_value=self.root), \
             patch('nexus_ui.agent_workspace.QMessageBox.question',return_value=QMessageBox.StandardButton.No), \
             patch('nexus_ui.agent_workspace.QDesktopServices.openUrl') as launch:
            self.page._open_local_workspace(); launch.assert_not_called()


if __name__ == '__main__': unittest.main()
