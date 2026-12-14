import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from nexus_orchestrator import OrchestratorStore
from nexus_ui.ops_helpers import (archived_replies_for_review, dismiss_deferred_reply,
                                  reopen_archived_reply)


class ArchiveReopenTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.store = OrchestratorStore(Path(tmp.name) / 'store'); self.addCleanup(self.store.close)
        self.rid = 'REP-SYNTHETIC'
        self.text = 'Archived synthetic evidence'
        self.digest = hashlib.sha256(self.text.encode()).hexdigest()
        self.src = f'dismissed_deferred_reply:{self.rid}:{self.digest}'
        self.dst = f'deferred_reply:{self.rid}:{self.digest}'
        self.report_key = 'deferred_report:' + self.rid
        self.store.set_setting(self.report_key, json.dumps({'id':self.rid,'mission_ids':['M-TEST']}))
        self.store.set_setting(self.src, self.text)

    def reopen(self):
        return reopen_archived_reply(self.store, self.rid, self.digest)

    def test_round_trip_keeps_archive_and_guard(self):
        self.assertEqual(len(archived_replies_for_review(self.store)), 1)
        self.assertTrue(self.reopen())
        self.assertEqual(self.store.get_setting(self.src), self.text)
        self.assertEqual(self.store.get_setting(self.dst), self.text)
        self.assertTrue(self.store.saved_reply_exists(self.rid, dismissed=True))
        self.assertIsNone(self.store.get_setting('report_reply:' + self.rid))
        self.assertIsNone(self.store.get_setting('pending_report_json'))
        self.assertEqual(archived_replies_for_review(self.store), [])
        self.assertFalse(self.reopen())
        self.assertTrue(dismiss_deferred_reply(self.store, self.rid, self.digest))
        self.assertEqual(self.store.get_setting(self.src), self.text)
        self.assertTrue(self.reopen())

    def test_corrupted_archive(self):
        self.store.set_setting(self.src, 'Different text')
        self.assertFalse(self.reopen())
        self.assertEqual(archived_replies_for_review(self.store), [])
        self.assertIsNone(self.store.get_setting(self.dst))

    def test_conflicting_active_preserved(self):
        self.store.set_setting(self.dst, 'Other evidence')
        self.assertFalse(self.reopen())
        self.assertEqual(self.store.get_setting(self.dst), 'Other evidence')
        self.assertEqual(self.store.get_setting(self.src), self.text)

    def test_receipt_prevents_reopening(self):
        self.store.set_setting('report_reply:' + self.rid, self.digest)
        self.assertFalse(self.reopen())
        self.assertEqual(archived_replies_for_review(self.store), [])

    def test_missing_context(self):
        self.store.set_setting(self.report_key, '{}')
        self.assertFalse(self.reopen())
        self.assertEqual(archived_replies_for_review(self.store), [])

    def test_malformed_identity(self):
        self.assertFalse(reopen_archived_reply(self.store, self.rid, 'invalid'))
        self.assertFalse(reopen_archived_reply(self.store, self.rid+':extra', self.digest))

    def test_local_audit_only(self):
        self.assertTrue(self.reopen())
        events = self.store.list_events(10)
        self.assertIn('DEFERRED_REPLY_REOPENED', [e['event'] for e in events])
        self.assertEqual(self.store.list_missions(), [])
        self.assertIsNone(self.store.get_setting('delivery_intent:' + self.rid))
        self.assertIsNone(self.store.get_setting('report_reply:' + self.rid))

if __name__ == '__main__': unittest.main()
