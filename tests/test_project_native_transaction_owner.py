"""NZ381 offline Windows campaign. All paths originate in temporary_fixture."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import os
import sqlite3
import threading
import unittest
from unittest.mock import patch

import profile_guard
import security_state as host
from security_control import SecurityDenied
from project_native_transaction_owner import NativeFixtureStore, temporary_fixture, _close
from project_scope import RootProof, ScopeError, Store
from project_scope_adapter import FixtureAdapter


class Roots:
    def verify(self, key):
        return RootProof("synthetic:"+key, key, "v:"+key, ("volume",), ("v:root",), "VERIFIED")

    def recheck(self, proof):
        return self.verify(proof.canonical_key)


@unittest.skipUnless(os.name == "nt", "Windows mutex fixture")
class NativeTests(unittest.TestCase):
    def setUp(self):
        self.lease = self.enterContext(temporary_fixture())
        self.path = self.lease.db
        self.marker = host.anchor_path(self.path)
        self.store = self.new_store()

    def new_store(self):
        return NativeFixtureStore(self.lease, Roots(), (Roots().verify("protected"),))

    def writer(self):
        return closing(host.connect(self.path, must_exist=True, timeout=0.05))

    def deny(self, fn, *args, code=None):
        with self.assertRaises(ScopeError) as caught:
            fn(*args)
        if code:
            self.assertEqual(caught.exception.code, code)

    def legacy(self):
        with host.read_transaction(self.path) as db:
            return (db._before, self.marker.read_bytes(),
                    tuple(db.execute("SELECT type,name,tbl_name,sql FROM sqlite_schema "
                                     "WHERE tbl_name IN ('control','grants','executions',"
                                     "'execution_activity','missions') ORDER BY name")),
                    tuple(tuple(db.execute("SELECT * FROM "+name))
                          for name in (*host.TABLES, "missions")))

    def pair(self):
        self.store.initialize()
        p = self.store.create_project("A", "a").id
        c = self.store.create_conversation(p, "Chat").id
        return p, c

    def test_exact_host_and_unchanged_accepted_guards(self):
        with self.writer() as db:
            self.assertIs(type(db), host.HostConnection)
            self.deny(Store(db).initialize, code="STORE_ERROR")
            self.deny(FixtureAdapter(db).initialize, code="HOLD_UNSUPPORTED")
            self.deny(NativeFixtureStore, db)
            self.assertFalse(db.in_transaction)

    def test_metadata_commit_reopen_and_ledger_preservation(self):
        with self.writer() as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT INTO missions VALUES ('synthetic','{}')")
            db.execute("INSERT INTO execution_activity VALUES (1,'test','classic')")
        before = self.legacy()
        with patch.object(host, "write_anchor", wraps=host.write_anchor) as publish:
            p, c = self.pair()
            self.store.save_draft(p, c, 0, "draft")
            self.store.append_message(p, c, 1, "message")
            view, messages = self.new_store().read_conversation(p, c)
            self.assertEqual((view.revision, view.draft, messages[0].text), (2, "", "message"))
            publish.assert_not_called()
        self.assertEqual(before, self.legacy())

    def test_host_publication_only_for_changed_ledger(self):
        self.store.initialize()
        before = self.legacy()
        with patch.object(host, "write_anchor", wraps=host.write_anchor) as publish:
            with self.writer() as db:
                db.execute("BEGIN IMMEDIATE")
                self.assertEqual(db._before, before[0])
                db.execute("UPDATE control SET stopped=1")
                db.commit()
                self.assertFalse(db.in_transaction or db._checked)
            after = self.legacy()
            publish.assert_called_once_with(self.path, after[0])
        self.assertNotEqual(before[0], after[0])
        self.assertNotEqual(before[1], after[1])
        self.assertEqual(self.store.list_projects(), ())

    def test_rollback_after_metadata_dml(self):
        p, c = self.pair()
        original = self.store._schema
        def fail_after_update(*args, **kwargs):
            result = original(*args, **kwargs)
            if self.store._conn.execute("SELECT draft FROM conversations").fetchone() == ("new",):
                raise RuntimeError("synthetic")
            return result
        with patch.object(self.store, "_schema", side_effect=fail_after_update):
            self.deny(self.store.save_draft, p, c, 0, "new", code="STORE_ERROR")
        self.assertEqual(self.new_store().read_conversation(p, c)[0].revision, 0)

    def test_ambiguous_metadata_commit_quarantines_lease(self):
        p, c = self.pair()
        real = host.HostConnection.commit
        def lost_reply(db):
            real(db)
            raise OSError("synthetic lost acknowledgement")
        with patch.object(host.HostConnection, "commit", lost_reply):
            self.deny(self.store.save_draft, p, c, 0, "uncertain", code="STORE_ERROR")
        self.deny(self.new_store().list_projects, code="HOLD_DENIED")
        with host.read_transaction(self.path) as db:
            self.assertEqual(db.execute("SELECT revision FROM conversations").fetchone(), (1,))

    def test_real_precommit_publication_busy_and_read_exit_denial(self):
        self.store.initialize()
        old = self.marker.read_bytes()
        with self.writer() as writer:
            with self.assertRaises(SecurityDenied):
                with host.read_transaction(self.path) as reader:
                    writer.execute("BEGIN IMMEDIATE")
                    writer.execute("UPDATE control SET stopped=1")
                    with self.assertRaises(sqlite3.OperationalError) as caught:
                        writer.commit()
                    self.assertEqual(caught.exception.sqlite_errorcode, sqlite3.SQLITE_BUSY)
                    self.assertTrue(writer.in_transaction)
                    writer.rollback()
                    self.assertFalse(writer.in_transaction or writer._checked)
                    self.assertIsNone(writer._before)
                    self.assertEqual(reader.execute("SELECT stopped FROM control").fetchone(), (0,))
                    self.assertNotEqual(old, self.marker.read_bytes())
        published = self.marker.read_bytes()
        self.deny(self.store.list_projects)
        self.deny(self.store.initialize)
        self.assertEqual(published, self.marker.read_bytes())

    def test_anchor_loss_between_preflight_and_reservation(self):
        self.store.initialize()
        connect = host.connect
        def invalidate(*args, **kwargs):
            db = connect(*args, **kwargs)
            self.marker.write_text("{}", encoding="ascii")
            return db
        with patch.object(host, "connect", side_effect=invalidate), \
                patch.object(self.store._verifier, "verify") as verify:
            self.deny(self.store.create_project, "A", "a", code="STORE_ERROR")
        self.assertEqual(self.marker.read_bytes(), b"{}")
        verify.assert_not_called()

    def test_anchor_change_before_commit_rejects_mutation(self):
        p, c = self.pair()
        original = self.store._schema
        rollback = host.HostConnection.rollback
        reverted = []
        def observe(db):
            changed = db.total_changes
            rollback(db)
            if changed:
                reverted.append((db.in_transaction, db._checked, db._before))
        def invalidate(*args, **kwargs):
            result = original(*args, **kwargs)
            if self.store._conn.total_changes:
                self.marker.write_text("{}", encoding="ascii")
            return result
        with patch.object(host.HostConnection, "rollback", observe), \
                patch.object(self.store, "_schema", side_effect=invalidate):
            self.deny(self.store.save_draft, p, c, 0, "data", code="STORE_ERROR")
        self.assertEqual(reverted, [(False, False, None)])
        self.assertEqual(self.marker.read_bytes(), b"{}")

    def test_extra_schema_refused_even_with_valid_ledger(self):
        self.store.initialize()
        with self.writer() as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE INDEX extra ON projects(name)")
        self.deny(self.store.list_projects, code="HOLD_UNSUPPORTED")
        self.deny(self.store.initialize, code="HOLD_UNSUPPORTED")

    def test_missing_and_invalid_anchor_no_repair(self):
        self.store.initialize()
        self.marker.write_text("{}", encoding="ascii")
        self.deny(self.store.list_projects)
        self.deny(self.store.initialize)
        self.assertEqual(self.marker.read_bytes(), b"{}")
        self.marker.unlink()
        self.deny(self.store.list_projects)
        self.deny(self.store.initialize)
        self.assertFalse(self.marker.exists())

    def test_read_only_under_reserved_writer_no_fallback(self):
        self.store.initialize()
        with self.writer() as writer:
            writer.execute("BEGIN IMMEDIATE")
            with patch.object(host, "connect", side_effect=AssertionError) as connect:
                self.assertEqual(self.store.list_projects(), ())
                connect.assert_not_called()
            self.deny(self.store.create_project, "A", "a", code="STORE_ERROR")
            self.assertTrue(writer.in_transaction)
            writer.rollback()
        self.assertEqual(self.store.list_projects(), ())

    def test_no_implicit_install_partial_or_unknown_schema(self):
        self.deny(self.store.list_projects, code="HOLD_UNSUPPORTED")
        self.deny(self.store.create_project, "A", "a", code="HOLD_UNSUPPORTED")
        with self.writer() as db, db:
            self.assertFalse(db.execute("SELECT 1 FROM sqlite_schema WHERE name='projects'").fetchone())
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE project_scope_version(version INTEGER)")
        self.deny(self.store.initialize, code="HOLD_UNSUPPORTED")
        with host.read_transaction(self.path) as db:
            self.assertFalse(db.execute("SELECT 1 FROM sqlite_schema WHERE name='projects'").fetchone())

    def test_database_replacement_and_absence(self):
        self.store.initialize()
        self.path.rename(self.path.with_suffix(".old"))
        self.deny(self.store.initialize)
        self.assertFalse(self.path.exists())
        self.path.touch()
        self.deny(self.store.list_projects, code="HOLD_CHANGED")
        self.assertEqual(self.path.stat().st_size, 0)

    def test_directory_replacement(self):
        for which in ("profile", "workspace"):
            with self.subTest(which=which), temporary_fixture() as lease:
                path = getattr(lease.paths, which)
                path.rename(path.with_name("displaced"))
                path.mkdir()
                self.deny(NativeFixtureStore(lease).initialize, code="HOLD_CHANGED")

    def test_actual_lost_mutex_before_commit(self):
        for which in ("profile", "workspace"):
            with self.subTest(which=which), temporary_fixture() as lease:
                s = NativeFixtureStore(lease, Roots(), (Roots().verify("protected"),))
                s.initialize()
                path = getattr(lease.paths, which)
                key = os.path.normcase(str(path))
                original = s._schema
                def lose_lock(*args, **kwargs):
                    if s._conn.execute("SELECT count(*) FROM projects").fetchone() == (1,):
                        _close(profile_guard._HANDLES[key])
                    return original(*args, **kwargs)
                try:
                    with patch.object(s, "_schema", side_effect=lose_lock):
                        self.deny(s.create_project, "A", "a", code="HOLD_DENIED")
                finally:
                    with profile_guard._LOCK:
                        profile_guard._HANDLES.pop(key, None)
                self.deny(s.list_projects, code="HOLD_DENIED")

    def test_cross_project_isolation(self):
        p, c = self.pair()
        q = self.store.create_project("B", "b").id
        self.deny(self.store.read_conversation, q, c, code="NOT_FOUND")
        for fn in (self.store.save_draft, self.store.append_message):
            self.deny(fn, q, c, 0, "wrong", code="NOT_FOUND")
        self.assertEqual(self.store.read_conversation(p, c)[0].revision, 0)

    def test_concurrent_cas(self):
        p, c = self.pair()
        gate = threading.Barrier(2, timeout=5)
        def save(value):
            s = self.new_store()
            gate.wait()
            try:
                return s.save_draft(p, c, 0, value).draft
            except ScopeError as exc:
                return exc.code
        with ThreadPoolExecutor(2) as pool:
            outcomes = list(pool.map(save, ("first", "second")))
        view, _ = self.store.read_conversation(p, c)
        self.assertEqual(view.revision, 1)
        self.assertIn(view.draft, ("first", "second"))
        self.assertCountEqual(outcomes, [view.draft, "CONFLICT"])
