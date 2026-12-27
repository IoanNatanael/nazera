"""NZ455 I4 intersection oracles: actual disposable anchored fixture modes.

No scanner process, network, native proof or co-enabled schema. Historical
fixture owners and pins are reused; copied incompatible stores retain their
exact source DB and anchor bytes solely for wrong-mode probes.
"""
from contextlib import closing
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch

import autonomous_engine as ae
import execution_authority as auth
import security_control as sc
import security_state as host
import cle_budget as cle
import profile_guard
import test_scanner_native_authority as scanner
import test_durable_continuation_identity as continuation
from test_adaptive_budget_snapshot import Fixture as CFixture, MID, NOW
from test_project_metadata_bounds import BoundedFixture


class IntersectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scanner.ScannerTests.setUpClass()
        cls.config=scanner.ScannerTests.config

    def setUp(self):
        for name,value in (("_STOP",threading.Event()),("_STOP_FLIGHT",threading.Lock()),
                           ("_STOP_COMPLETE",threading.Event()),("_STOP_RESULT",None),
                           ("_LIVE",{}),("_OPERATOR_OWNERS",set())):
            self.enterContext(patch.object(auth,name,value))

    def sfixture(self,cle_ms=None):
        root=Path(self.enterContext(tempfile.TemporaryDirectory(prefix="nz425-")))
        return scanner.Fixture(root,self.config,cle_ms)

    def wrong_mode(self,f):
        # The scanner pathname, POSIX identity, typed approval and parser
        # manifest are all valid. Only the positively observed mode differs.
        root=Path(self.enterContext(tempfile.TemporaryDirectory(prefix="nz425-")))
        path=root/"studio.sqlite";marker=host.anchor_path(path)
        path.write_bytes(f.path.read_bytes());marker.write_bytes(host.anchor_path(f.path).read_bytes())
        path.chmod(0o600);marker.chmod(0o600)
        s=self.sfixture()
        pin=replace(s.fixture,database=str(path),root_identity=scanner.fid(root),
                    database_identity=scanner.fid(path))
        self.assertEqual(sc._scanner_fixture_path(pin),path)
        return path,marker,s,pin

    def state(self,p):
        return p.read_bytes(),host.anchor_path(p).read_bytes()

    def cfixture(self):
        ctl=continuation.ContinuationTests()
        return ctl,self.enterContext(ctl.fixture())

    def pfixture(self):
        t=tempfile.TemporaryDirectory(prefix="nz411-")
        f=BoundedFixture(Path(t.name))
        def clean():
            f.close();t.cleanup();host.retire_bounded_fixture(f.pin)
        self.addCleanup(clean)
        return f,f.enable()

    def test_I401_public_gate_and_generic_namespace_no_effect(self):
        s=self.sfixture(180000);before=s.snapshot()
        req=sc._scanner_request(s.approval)
        ledger=s.ledger()
        with patch.object(host,"connect",side_effect=AssertionError("public pre-DB")), \
             patch.object(ledger,"_tx",side_effect=AssertionError("generic pre-DB")):
            with self.assertRaisesRegex(sc.SecurityDenied,"HOLD_SCANNER_EGRESS_UNAVAILABLE"):
                auth.scanner_admission(s.fixture,s.approval,s.manifest)
            with self.assertRaisesRegex(sc.SecurityDenied,"scanner_namespace_reserved"):
                ledger.reserve(req)
            self.assertEqual(ledger.authorize(req).verdict,"DENY")
        self.assertEqual(s.snapshot(),before)
        run=s.reserve();s.dispatch(run);before=s.snapshot()
        with self.assertRaisesRegex(sc.SecurityDenied,"scanner_namespace_reserved"):
            ledger.finalize(run.lease.execution_id,sc.ExecutionOutcome("succeeded",True))
        self.assertEqual(s.snapshot(),before)
        self.assertEqual(s.receipt(run)["state"],"started")

    def test_I402_c_schema_refused_with_valid_scanner_path_before_reserve_or_write(self):
        ctl,c=self.cfixture()
        eid=ctl.admit(c,continuation.director("C before S"))
        path,marker,s,pin=self.wrong_mode(c)
        with host.read_transaction(path) as db:
            self.assertTrue(host._continuation_schema(db))
            self.assertIs(type(db._before),str)
            self.assertEqual(db.execute("SELECT id,calls,tokens FROM executions").fetchone(),(eid,1,32768))
        before=self.state(path); original=c.state()
        with patch.object(sc.SecurityControl,"_insert_grant",side_effect=AssertionError("no grant")) as grant, \
             patch.object(sc.SecurityControl,"_reserve_checked",side_effect=AssertionError("no reserve")) as reserve, \
             patch.object(host,"write_anchor",side_effect=AssertionError("no publication")) as publish:
            with self.assertRaisesRegex(sc.SecurityDenied,"scanner_schema_denied"):
                s.reserve(fixture=pin)
            grant.assert_not_called();reserve.assert_not_called();publish.assert_not_called()
        self.assertEqual(self.state(path),before);self.assertEqual(c.state(),original)

    def test_I403_project_pair_refused_without_scalar_admission(self):
        p,store=self.pfixture()
        pid=store.create_project("Alpha","alpha").id
        cid=store.create_conversation(pid,"Chat").id
        store.save_draft(pid,cid,0,"synthetic P")
        with host.read_transaction(p.path,fixture=p.pin) as db:
            pair=db._before
            self.assertIs(type(pair),host.SnapshotPair)
        path,marker,s,pin=self.wrong_mode(p)
        self.assertEqual(host._decode_anchor(marker.read_bytes()),pair)
        before=self.state(path);original=self.state(p.path)
        with patch.object(sc.SecurityControl,"_insert_grant",side_effect=AssertionError("no grant")) as grant, \
             patch.object(sc.SecurityControl,"_reserve_checked",side_effect=AssertionError("no reserve")) as reserve, \
             patch.object(host,"write_anchor",side_effect=AssertionError("no publication")) as publish:
            with self.assertRaises(sc.SecurityDenied):s.reserve(fixture=pin)
            grant.assert_not_called();reserve.assert_not_called();publish.assert_not_called()
        self.assertEqual(self.state(path),before);self.assertEqual(self.state(p.path),original)

    def test_I404_registered_project_mode1_on_scanner_shaped_path_preopen(self):
        s=self.sfixture()
        # Real locks and actual anchored classic host; register an explicit
        # bounded project pin on the existing scanner-shaped workspace.
        profile=s.root.parent/("project-owner-"+s.root.name)
        # Use a distinct owned root, not a live profile.
        # The path is disposable under the campaign temp root.
        profile.mkdir(mode=0o700)
        self.addCleanup(profile.rmdir)
        for q in (profile,s.root):profile_guard.acquire(q)
        locks={q:profile_guard._HANDLES[str(q)] for q in (profile,s.root)}
        def observe():
            return host.FixtureIdentity(str(profile),str(s.root),str(s.path),scanner.fid(profile),
                scanner.fid(s.root),scanner.fid(s.path),tuple((str(q),fd,*scanner.fid(q/".nazera-process.lock")) for q,fd in locks.items()),
                host.PROJECT_METADATA_BOUNDS_V1)
        pin=host.FixturePin(observe(),1,observe)
        def retire():
            pin.poison()
            for q,fd in locks.items():
                with profile_guard._LOCK:
                    if profile_guard._HANDLES.get(str(q))==fd:
                        del profile_guard._HANDLES[str(q)];os.close(fd)
                (q/".nazera-process.lock").unlink(missing_ok=True)
            s.path.unlink(missing_ok=True)
            host.retire_bounded_fixture(pin)
        self.addCleanup(retire)
        before=self.state(s.path)
        with patch.object(sqlite3,"connect",side_effect=AssertionError("no DB open")) as connect:
            with self.assertRaises(sc.SecurityDenied):s.reserve()
            connect.assert_not_called()
        self.assertEqual(self.state(s.path),before)

    def reserved_transition(self,kind):
        ctl,c=self.cfixture()
        req=continuation.director("reserved-"+kind)
        permit=c.permit();approval=ctl.approval(c,req);seen=[]
        def at_dispatch(control,lease,actual):
            row=control._connection.execute("SELECT continuation_binding FROM executions WHERE id=?",(lease.execution_id,)).fetchone()
            admission=json.loads(row[0])["admission"]
            if kind=="expiry":
                # Real generic budget check, now shared with S. It expires
                # only the actual bound, undispatched C lease, never reserves.
                control.clock=lambda:lease.expires_at
                with control._tx() as db:
                    control._check(db,continuation.director("expiry probe"))
            elif kind=="revoke":control.revoke_mission(MID)
            elif kind=="stop":control.emergency_stop()
            else:control.recover()
            seen.append((lease.execution_id,admission))
            raise sc.SecurityDenied("synthetic reserved transition")
        with c.writer() as db:
            host._continuation_fixture_check(db,c,permit,enabled=True)
            db._continuation_private=host._ContinuationWriterScope(db,c,permit)
            with patch.object(sc.SecurityControl,"dispatch",at_dispatch):
                with self.assertRaisesRegex(sc.SecurityDenied,"synthetic reserved transition"):
                    ae._continuation_admit_in_writer(db,permit,approval,req)
            self.assertEqual(len(seen),1)
            db.commit()
        eid,admission=seen[0];record=ctl.bind(c,eid)
        self.assertEqual(record["admission"],admission)
        self.assertEqual(record["terminal"]["state"],"revoked")
        self.assertIsNone(record["terminal"]["cleanup"])
        self.assertIsNone(record["terminal"]["result_sha256"])
        self.assertIsNone(record["terminal"]["observed_calls"])
        self.assertIsNone(record["terminal"]["observed_tokens"])
        self.assertIsNone(record["qualification"])
        self.assertFalse(record["terminal"]["metrics_complete"])
        with host.read_transaction(c.path) as db:
            self.assertEqual(db.execute("SELECT COUNT(*),SUM(calls),SUM(tokens) FROM executions").fetchone(),(1,1,32768))
            self.assertEqual(CFixture.load(db)["used"],{"steps":1,"local":1,"cloud":0,"tool":0})
        before=c.state()
        with self.assertRaises(sc.SecurityDenied):ctl.admit(c,continuation.director("fresh"))
        self.assertEqual(c.state(),before)

    def test_I405_expiry_shared_checked_budget_seals_c(self):self.reserved_transition("expiry")
    def test_I406_revoke_seals_c_without_refund(self):self.reserved_transition("revoke")
    def test_I407_stop_seals_c_without_refund(self):self.reserved_transition("stop")
    def test_I408_recover_seals_c_without_refund(self):self.reserved_transition("recover")

    def test_I409_s_single_slot_cle_uncertainty_no_retry(self):
        s=self.sfixture(180000);run=s.reserve();s.dispatch(run)
        before=s.snapshot()
        with self.assertRaises(sc.SecurityDenied):s.reserve(approval=s.fresh("second"))
        self.assertEqual(s.snapshot(),before)
        result=auth._scanner_fixture_terminal(run,None)
        self.assertEqual(result.state,"uncertain");self.assertFalse(result.cleanup_verified)
        with host.read_transaction(s.path) as db:
            self.assertEqual(db.execute("SELECT COUNT(*),SUM(calls),SUM(tokens),SUM(seconds) FROM executions").fetchone(),(1,0,0,90))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM grants").fetchone(),(1,))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM execution_activity").fetchone(),(1,))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM cle_charge WHERE id=?",(run.lease.execution_id,)).fetchone(),(1,))
        before=s.snapshot()
        for attempt in (s.approval,s.fresh("third")):
            with self.assertRaises(sc.SecurityDenied):s.reserve(approval=attempt)
        self.assertEqual(s.snapshot(),before)

    def test_I410_distinct_positive_modes_and_ordinary_grant(self):
        p,store=self.pfixture();pid=store.create_project("P","p").id
        with host.read_transaction(p.path,fixture=p.pin) as db:
            self.assertEqual(type(db._before),host.SnapshotPair)
            self.assertFalse(host._continuation_schema(db))
        ctl,c=self.cfixture();eid,act=ctl.accepted(c,"C")
        self.assertEqual(ctl.bind(c,eid)["admission"]["reservation"]["tokens"],32768)
        s=self.sfixture(180000);r=s.reserve();s.dispatch(r)
        self.assertEqual(auth._scanner_fixture_terminal(r,s.cleanup(r)).state,"succeeded")
        with host.read_transaction(s.path) as db:
            self.assertFalse(host._continuation_schema(db));self.assertFalse(host._project_metadata_present(db))
            self.assertEqual(db.execute("SELECT calls,tokens,seconds,state FROM executions").fetchone(),(0,0,90,"succeeded"))
        ordinary=self.sfixture()
        with ordinary.writer() as (db,ledger):
            ledger.register_grant(sc.MissionGrant("ordinary",frozenset({"calculate"}),frozenset(),1,0,0,30,scanner.NOW+60))
            ledger.acquire_activity("ordinary","operator")
            q=sc.ExecutionRequest.create("ordinary","calculate",{"n":1})
            lease=ledger.reserve(q);ledger.dispatch(lease,q)
            self.assertEqual(ledger.finalize(lease.execution_id,sc.ExecutionOutcome("succeeded",True)),"succeeded")
            ledger.release_activity("ordinary");db.commit()
        self.assertEqual(ordinary.ledger().state(lease.execution_id),"succeeded")
