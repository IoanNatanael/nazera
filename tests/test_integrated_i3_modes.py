"""NZ454 I3 mode coexistence, not co-enabled schema or runtime authority.

Actual independently observed disposable POSIX owners from NZ418/NZ411;
no live root, model dispatch, application listener or new approval path.
"""
from contextlib import contextmanager, closing
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import autonomous_engine as ae
import adaptive_budget_snapshot as native
import security_control as sc
import security_state as host
import execution_authority as auth
import storage_paths
import stop_signal
import engine
from project_native_transaction_owner import enable_fixture
from project_scope import ScopeError
from test_project_metadata_bounds import BoundedFixture, oracle
from test_project_metadata_integrity import ApprovalOwner, reference_v1
from test_adaptive_budget_snapshot import Fixture, MID, SOURCE, NOW, ident, raw_hash
import test_durable_continuation_identity as continuation
import test_research_report_sources as research


class ActualProjectAsContinuationOwner(native.FixtureOwner):
    """Observe actual P fixture identities for deliberate wrong-mode request.

    No favorable override of _owner. The checkpoint/journal references below
    are non-authorizing test values (P does not possess a C checkpoint).
    """
    def __init__(self,f):
        self.f=f
    def observe(self):
        v=self.f.observe()
        return native.FixtureIdentity("ISOLATED_SYNTHETIC",ident("P as C"),MID,SOURCE,
                   v.profile,v.workspace,v.database,v.profile_identity,v.workspace_identity,
                   v.database_identity,v.lock_identities,__import__("os").getpid())


class ModeTests(unittest.TestCase):
    def pfixture(self,enable=True):
        # Same real root prefix allowed by C _owner removes a path confound.
        t=tempfile.TemporaryDirectory(prefix="nz418-")
        f=BoundedFixture(Path(t.name))
        def clean():
            f.close();t.cleanup();host.retire_bounded_fixture(f.pin)
        self.addCleanup(clean)
        return f,f.enable() if enable else None

    def cfixture(self,enable=True):
        t=tempfile.TemporaryDirectory(prefix="nz418-")
        f=Fixture(Path(t.name))
        self.addCleanup(t.cleanup);self.addCleanup(f.close)
        if enable:
            self.assertEqual(ae._continuation_fixture_operation(f,f.permit(),"enable"),"ENABLED_FIXTURE_ONLY")
        return f

    def pstate(self,f):
        return f.path.read_bytes(),f.marker.read_bytes()

    def ppermit(self,f):
        owner=ActualProjectAsContinuationOwner(f)
        identity=owner.observe()
        self.assertEqual(native._owner(owner,identity),f.path)
        pair=f.pair()
        ledger=pair.ledger_sha256 if type(pair) is host.SnapshotPair else pair
        permit=native.FixturePermit(identity,raw_hash(f.marker.read_bytes()),ledger,
                                     "a"*64,"b"*64,NOW,NOW)
        return owner,permit

    def ppin_for_c(self,f,mode):
        def observe():
            c=f.observe()
            return host.FixtureIdentity(c.profile,c.workspace,c.database,c.profile_id,
                                         c.workspace_id,c.database_id,c.locks)
        pin=host.FixturePin(observe(),mode,observe)
        self.addCleanup(pin.poison)
        pin.check(f.path)
        return pin

    def test_M01_legacy_digest_independent_reference_and_related_parity(self):
        f=self.cfixture(enable=False)
        with host.read_transaction(f.path) as db:
            self.assertEqual(db._before,reference_v1(db,host.TABLES))
            self.assertEqual(host.ledger_v1(db),db._before)
            self.assertFalse(host._continuation_schema(db))
        # Actual related rowid envelope and independent historical reference.
        path=f.workspace/"quota.sqlite"
        with closing(host.connect(path)) as db,db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE calls (id INTEGER PRIMARY KEY, model TEXT, ts REAL, tokens INTEGER, mission TEXT)")
            self.assertIsNone(host.ledger_v1(db))
            db.execute("CREATE TABLE external_calls (mission TEXT, ts REAL)")
            db.execute("CREATE TABLE quota_execution_links (execution_id TEXT PRIMARY KEY, ledger TEXT NOT NULL, row_id INTEGER NOT NULL, UNIQUE(ledger,row_id))")
            db.execute("CREATE TABLE cooldown (model TEXT PRIMARY KEY, until REAL, reason TEXT)")
            db.execute("INSERT INTO external_calls VALUES('a',1.0),('b',2.0)")
        with host.read_transaction(path) as db:
            self.assertEqual(db._before,reference_v1(db,host.RELATED[path.name][1],True))
            self.assertEqual(host.ledger_v1(db),db._before)
            self.assertEqual(host.anchor_path(path).read_bytes(),
                             json.dumps({"schema":1,"sha256":db._before},sort_keys=True).encode())

    def test_M02_actual_separate_positive_project_pair_and_c_admission(self):
        p,s=self.pfixture()
        c=self.cfixture()
        with patch.object(host,"_continuation_rows",side_effect=AssertionError("C traversal on project mode")) as rows:
            a=s.create_project("Alpha","alpha").id
            b=s.create_conversation(a,"Chat").id
            s.save_draft(a,b,0,"synthetic")
            with host.read_transaction(p.path,fixture=p.pin) as db:
                pair=db._before
                self.assertEqual(pair.ledger_sha256,p.ledger)
                self.assertEqual((type(pair),pair.metadata_sha256),(host.SnapshotPair,oracle(db)[3]))
                self.assertFalse(host._continuation_schema(db))
            rows.assert_not_called()
        ctl=continuation.ContinuationTests()
        eid,act=ctl.accepted(c,"integrated fixture")
        binding=ctl.bind(c,eid)
        self.assertEqual(binding["admission"]["reservation"]["tokens"],32768)
        self.assertEqual(binding["admission"]["reservation"]["calls"],1)
        self.assertEqual(binding["terminal"]["state"],"succeeded")
        self.assertIsNone(binding["qualification"])
        with host.read_transaction(c.path) as db:
            self.assertIs(type(db._before),str)
            self.assertTrue(host._continuation_schema(db))
            self.assertFalse(host._project_metadata_present(db))

    def test_M03_project_mode2_rejects_c_entry_before_sqlite_open_or_effect(self):
        f,s=self.pfixture()
        p=s.create_project("Project","project").id
        s.create_conversation(p,"Chat")
        owner,permit=self.ppermit(f)
        before=self.pstate(f)
        with patch.object(sqlite3,"connect",side_effect=AssertionError("DB must not open")) as connect, \
             patch.object(sc.SecurityControl,"reserve",side_effect=AssertionError("no reservation")) as reserve:
            for operation in ("enable","admit","terminal"):
                with self.assertRaises(sc.SecurityDenied):ae._continuation_fixture_operation(owner,permit,operation)
            connect.assert_not_called();reserve.assert_not_called()
        self.assertEqual(self.pstate(f),before)

    def test_M04_project_writer_rejects_c_transition_before_owner_or_ddl(self):
        f,_=self.pfixture()
        owner,permit=self.ppermit(f)
        before=self.pstate(f)
        with f.writer(component="ledger") as db:
            n=db.total_changes
            with patch.object(native,"_owner",side_effect=AssertionError("C owner after mode denial")) as own:
                with self.assertRaises(sc.SecurityDenied):host._enable_continuation_fixture(db,owner,permit)
                own.assert_not_called()
            self.assertEqual(db.total_changes,n)
            self.assertFalse(host._continuation_schema(db))
        self.assertEqual(self.pstate(f),before)

    def test_M05_c_enabled_rejects_project_enable_before_approval_consumption(self):
        f=self.cfixture()
        pin=self.ppin_for_c(f,1)
        permit=f.permit()
        approval=host.EnableApproval("4"*32,pin.identity,permit.anchor_sha256,permit.ledger_sha256,
                                     "ABSENT",time.monotonic_ns()+60_000_000_000)
        independent=ApprovalOwner(approval)
        before=f.state()
        with patch.object(host,"metadata_digest",side_effect=AssertionError("project metadata read")) as meta:
            with self.assertRaises(ScopeError):enable_fixture(pin,approval,independent)
            meta.assert_not_called()
        self.assertFalse(independent.spent)
        self.assertEqual(independent.calls,0)
        self.assertEqual(f.state(),before)

    def test_M06_c_enabled_rejects_project_mode2_read_before_metadata(self):
        f=self.cfixture()
        pin=self.ppin_for_c(f,2)
        before=f.state()
        with patch.object(host,"metadata_digest",side_effect=AssertionError("metadata read")) as meta:
            with self.assertRaises(sc.SecurityDenied):
                with host.read_transaction(f.path,fixture=pin):
                    self.fail("cross-mode read")
            meta.assert_not_called()
        self.assertEqual(f.state(),before)

    def test_M07_c_checked_commit_rejects_mixed_project_table_no_anchor_write(self):
        f=self.cfixture();before=f.state()
        with f.writer() as db:
            db.execute("CREATE TABLE projects (id TEXT)")
            with patch.object(host,"write_anchor",side_effect=AssertionError("mixed anchor")) as write:
                with self.assertRaises(sc.SecurityDenied):db.commit()
                write.assert_not_called()
        self.assertEqual(f.state(),before)
        with host.read_transaction(f.path) as db:self.assertFalse(host._project_metadata_present(db))

    def test_M08_project_writer_forbids_c_ddl_without_schema_or_anchor_change(self):
        f,_=self.pfixture();before=self.pstate(f)
        with f.writer() as db:
            with self.assertRaises(sqlite3.DatabaseError):
                db.execute("ALTER TABLE executions ADD COLUMN continuation_binding TEXT")
            self.assertFalse(host._continuation_schema(db))
        self.assertEqual(self.pstate(f),before)

    def test_M09_unanchored_mixed_schema_refused_before_read_no_reanchor(self):
        f=self.cfixture()
        with closing(sqlite3.connect(f.path)) as db,db:
            db.execute("CREATE TABLE PROJECTS (id TEXT)")
        before=f.state()
        with patch.object(host,"write_anchor",side_effect=AssertionError("repair forbidden")) as write:
            with self.assertRaises(sc.SecurityDenied):
                with host.read_transaction(f.path):self.fail("mixed schema accepted")
            write.assert_not_called()
        self.assertEqual(f.state(),before)

    def test_M10_project_stop_status_keeps_pair_and_skips_c_record_scan(self):
        f,s=self.pfixture()
        p=s.create_project("P","p").id;s.create_conversation(p,"Chat")
        pair=f.pair()
        @contextmanager
        def conn():
            with closing(host.connect(f.path,must_exist=True,timeout=.1,fixture=f.pin,component="ledger")) as db,db:
                db.execute("PRAGMA foreign_keys=ON");yield db
        with patch.multiple(auth,_STOP=f.latch,_STOP_FLIGHT=threading.Lock(),
                            _STOP_COMPLETE=threading.Event(),_STOP_RESULT=None,_LIVE={},_OPERATOR_OWNERS=set()), \
             patch.object(storage_paths,"_session_paths",None), \
             patch.object(storage_paths,"workspace_data",return_value=f.workspace), \
             patch.object(engine,"conn",conn), \
             patch.object(host,"_continuation_rows",side_effect=AssertionError("C scan on P")) as rows:
            with patch.object(host,"ledger_v1",wraps=host.ledger_v1) as ledger:
                self.assertFalse(auth.request_emergency_stop()["persisted"])
                ledger.assert_not_called()
            self.assertTrue(auth.emergency_stop()["persisted"])
            value=auth.status()
            self.assertTrue(value["stopped"] and value["available"] and value["persisted"])
            self.assertEqual(value["persistence"],"PERSISTENCE_RECORDED")
            after=f.pair()
            self.assertEqual(after.metadata_sha256,pair.metadata_sha256)
            self.assertNotEqual(after.ledger_sha256,pair.ledger_sha256)
            f.marker.write_bytes(b"synthetic stale")
            before=f.marker.read_bytes()
            value=auth.status()
            self.assertTrue(value["stopped"]);self.assertFalse(value["available"])
            self.assertFalse(value["persisted"]);self.assertEqual(value["persistence"],"PERSISTENCE_UNCONFIRMED")
            self.assertEqual(f.marker.read_bytes(),before)
            rows.assert_not_called()


    def test_M12_bounded_project_registration_rejects_enabled_c_before_owner_spend(self):
        f=self.cfixture()
        def observe():
            c=f.observe()
            return host.FixtureIdentity(c.profile,c.workspace,c.database,c.profile_id,
                         c.workspace_id,c.database_id,c.locks,host.PROJECT_METADATA_BOUNDS_V1)
        identity=observe();before=f.state()
        self.assertNotIn(str(f.path),host._BOUNDED_FIXTURES)
        with self.assertRaises(sc.SecurityDenied):host.FixturePin(identity,1,observe)
        self.assertNotIn(str(f.path),host._BOUNDED_FIXTURES)
        self.assertEqual(f.state(),before)
        with host.read_transaction(f.path) as db:self.assertTrue(host._continuation_schema(db))

    def test_M13_registered_empty_project_mode1_refuses_c_before_open(self):
        f,_=self.pfixture(enable=False)
        owner=ActualProjectAsContinuationOwner(f)
        identity=owner.observe()
        self.assertEqual(native._owner(owner,identity),f.path)
        permit=native.FixturePermit(identity,raw_hash(f.marker.read_bytes()),f.ledger,
                                     "a"*64,"b"*64,NOW,NOW)
        before=self.pstate(f)
        self.assertEqual(f.pin.mode,1)
        with patch.object(sqlite3,"connect",side_effect=AssertionError("no open")) as connect:
            with self.assertRaises(sc.SecurityDenied):ae._continuation_fixture_operation(owner,permit,"enable")
            connect.assert_not_called()
        self.assertFalse(f.owner.spent)
        self.assertEqual(self.pstate(f),before)
        self.assertEqual(f.pin.mode,1)


class ReportCoexistenceTests(unittest.TestCase):
    def test_M11_selected_research_and_isa_receipts_no_continuation_scan_or_review_promotion(self):
        # Actual I1 fixture runs original receipt-backed tools and final report
        # under accepted stubs. C optional path remains absent.
        f=research.ResearchReportTests()
        self.addCleanup(f.doCleanups);f.setUp()
        # C's unchanged writer hook calls _continuation_rows to detect the
        # exact optional schema even on legacy. It must return None BEFORE
        # any bound-row traversal/reconciliation (not be absent altogether).
        actual=host._continuation_rows
        def legacy_only(db):
            value=actual(db)
            self.assertIsNone(value)
            return value
        with patch.object(host,"_continuation_rows",side_effect=legacy_only) as rows, \
             patch.object(host,"_continuation_reconcile",side_effect=AssertionError("legacy record traversal")) as reconcile:
            src,_,_=f.current([{"title":["source marker"],"DOI":"synthetic"}])
            args=f.rt.validate_wind({"altitudes_m":[0,11000],"wind_ms":None})
            isa,_,_,_=f.f.perform(f.f.action("isa",args))
            report,*_=f.finish([src,isa])
            self.assertIn("UNVERIFIED_METADATA",report)
            self.assertIn("MODEL_ASSUMPTIONS_NOT_MEASURED",report)
            self.assertIn("UNCONFIRMED. Fără verdict pass eligibil.",report)
            rows.assert_called()
            reconcile.assert_not_called()
