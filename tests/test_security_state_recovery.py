import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import execution_authority as auth
import engine
from security_control import SecurityDenied
from security_state import anchor_path
from storage_fixtures import isolated_storage

class RecoveryAnchorTests(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(isolated_storage(self.root))
        self.path=self.root/'studio.sqlite'
        self.marker=anchor_path(self.path)

    def initialize(self):
        self.assertEqual(auth.operator_call('calculate',{'fixture':1},lambda:2),2)
        self.assertTrue(self.marker.is_file())

    def test_operator_only_history_cannot_be_reinitialized(self):
        self.initialize()
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('DROP TABLE executions')
            db.execute('DROP TABLE grants')
            db.execute('DROP TABLE control')
            db.execute('DROP TABLE execution_activity')
        original=self.marker.read_bytes()
        with self.assertRaises(SecurityDenied):
            auth.startup_recover()
        self.assertEqual(self.marker.read_bytes(),original)

    def test_missing_database_does_not_create_new_ledger(self):
        self.initialize()
        self.path.unlink()
        with self.assertRaises(SecurityDenied):
            auth.startup_recover()
        self.assertFalse(self.path.exists())

    def test_stale_restore_cannot_erase_stop_or_external_identity(self):
        self.initialize()
        backup=self.root/'old.sqlite'
        with closing(sqlite3.connect(self.path)) as src,closing(sqlite3.connect(backup)) as dst:src.backup(dst)
        with patch.object(auth,'_STOP',__import__('threading').Event()):
            self.assertTrue(auth.emergency_stop()['persisted'])
        self.assertTrue(auth.control().status()['stopped'])
        with closing(sqlite3.connect(backup)) as src,closing(sqlite3.connect(self.path)) as dst:src.backup(dst)
        with self.assertRaises(SecurityDenied):auth.startup_recover()
        self.assertFalse(auth.status()['available'])

    def test_precommit_anchor_failure_rolls_back_first_install(self):
        with patch('security_state.write_anchor',side_effect=SecurityDenied('synthetic')):
            with self.assertRaises(SecurityDenied):auth.startup_recover()
        self.assertFalse(self.marker.exists())
        with closing(sqlite3.connect(self.path)) as db:
            self.assertIsNone(db.execute("SELECT 1 FROM sqlite_master WHERE name='control'").fetchone())
        self.initialize()

    def test_normal_rollback_keeps_anchor_and_allows_next_transaction(self):
        self.initialize()
        before=self.marker.read_bytes()
        with self.assertRaises(RuntimeError):
            with engine.conn() as db:
                db.execute('BEGIN IMMEDIATE')
                db.execute('UPDATE control SET stopped=1')
                raise RuntimeError('synthetic')
        self.assertEqual(self.marker.read_bytes(),before)
        self.assertFalse(auth.control().status()['stopped'])
        self.assertEqual(auth.operator_call('calculate',{'fixture':2},lambda:3),3)
