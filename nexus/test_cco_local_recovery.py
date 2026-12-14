"""Local-only recovery integration: no browser, network, provider or dispatch."""
import ast
import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock
from nexus_orchestrator import OrchestratorStore
from nexus_ui.ops_helpers import archived_review_request, restore_local_review, dismiss_deferred_reply


class LocalRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'store'
        self.store = OrchestratorStore(self.root)
        self.addCleanup(lambda: self.store.close())
        self.rid = 'REP-synthetic'
        self.text = 'Synthetic archived reply'
        self.digest = self.archive(self.text)
        self.store.set_setting('deferred_report:' + self.rid, json.dumps({'id': self.rid, 'mission_ids': ['M-TEST']}))

    def archive(self, text):
        digest = hashlib.sha256(text.encode()).hexdigest()
        self.store.set_setting(f'dismissed_deferred_reply:{self.rid}:{digest}', text)
        return digest

    def active(self, digest=None):
        return self.store.get_setting(f'deferred_reply:{self.rid}:{digest or self.digest}')

    def test_explicit_request(self):
        self.assertEqual(archived_review_request('Redeschide răspunsul arhivat REP-synthetic'), (self.rid, None))
        self.assertEqual(archived_review_request(f'Recuperează răspunsul arhivat pentru REP-synthetic {self.digest}'), (self.rid, self.digest))
        for phrase in ('Nu redeschide răspunsul arhivat REP-synthetic', 'Redeschide răspunsul arhivat REP-synthetic și trimite-l', 'Redeschide răspunsul arhivat REP-synthetic\ntrimite', 'Redeschide răspunsul arhivat'):
            self.assertIsNone(archived_review_request(phrase))

    def test_roundtrip_persisted_after_restart(self):
        result = restore_local_review(self.store, self.rid)
        self.assertTrue(result['ok'])
        self.assertTrue(result['changed'])
        self.store.close()
        self.store = OrchestratorStore(self.root)
        self.assertEqual(self.active(), self.text)
        self.assertTrue(self.store.saved_reply_exists(self.rid, dismissed=True))
        self.assertIsNone(self.store.get_setting('report_reply:' + self.rid))
        self.assertIsNone(self.store.get_setting('delivery_intent:' + self.rid))
        self.assertEqual(self.store.list_missions(), [])
        self.assertFalse(restore_local_review(self.store, self.rid)['changed'])
        self.assertTrue(dismiss_deferred_reply(self.store, self.rid, self.digest))
        self.assertIsNone(self.active())
        self.assertTrue(self.store.saved_reply_exists(self.rid, dismissed=True))

    def test_multiple_candidates_no_guess(self):
        other = self.archive('Second synthetic reply')
        self.assertFalse(restore_local_review(self.store, self.rid)['ok'])
        self.assertIsNone(self.active())
        self.assertIsNone(self.active(other))
        self.assertTrue(restore_local_review(self.store, self.rid, other)['ok'])
        self.assertEqual(self.active(other), 'Second synthetic reply')
        self.assertIsNone(self.active())

    def test_receipt_empty_or_present_blocks(self):
        for receipt in ('', self.digest):
            self.store.set_setting('report_reply:' + self.rid, receipt)
            self.assertFalse(restore_local_review(self.store, self.rid)['ok'])
            self.assertIsNone(self.active())

    def test_corrupted_and_conflicting_copies(self):
        key = f'dismissed_deferred_reply:{self.rid}:{self.digest}'
        self.store.set_setting(key, 'corrupted')
        self.assertFalse(restore_local_review(self.store, self.rid)['ok'])
        self.store.set_setting(key, self.text)
        self.store.set_setting(f'deferred_reply:{self.rid}:{self.digest}', 'different')
        self.assertFalse(restore_local_review(self.store, self.rid)['ok'])
        self.assertEqual(self.active(), 'different')
        self.assertEqual(self.store.get_setting(key), self.text)

    def test_actual_brain_route(self):
        tree = ast.parse(Path('nexus_ui/brain_stream.py').read_text(encoding='utf-8'))
        method = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == '_ask')
        env = {'MAX_MESSAGE_CHARS': 12000}
        exec(compile(ast.Module(body=[method], type_ignores=[]), 'brain_stream', 'exec'), env)
        fake = SimpleNamespace(input=Mock(), advice=Mock(), backend=SimpleNamespace(store=self.store),
                               _cancel_pending_intent=Mock(), _append_conversation=Mock(), refresh_requested=Mock())
        fake.input.toPlainText.return_value = 'Redeschide răspunsul arhivat REP-synthetic'
        env['_ask'](fake)
        self.assertEqual(self.active(), self.text)
        self.assertIn('copia și arhiva confirmate', fake._append_conversation.call_args.args[1])
        fake.refresh_requested.emit.assert_called_once()
        self.assertIsNone(self.store.get_setting('report_reply:' + self.rid))


if __name__ == '__main__': unittest.main()
