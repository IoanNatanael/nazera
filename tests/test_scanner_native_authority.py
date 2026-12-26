"""NZ425 Slice A — actual anchored fixture ledger, no scanner/process/egress.

The exact NZ414 parser and approved benign synthetic inventory are used only
as metadata. Private fixtures are not a physical boundary or product ingress.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing,contextmanager
from dataclasses import asdict,replace
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch,Mock

import cle_budget as cle
import security_control as sc
import security_state as host
import execution_authority as auth
import stop_signal
from tools import gitleaks_effective_rules as parser
# Accepted test helper imports the same exact module by its historical name.
sys.modules.setdefault("gitleaks_effective_rules",parser)
from test_gitleaks_effective_rules import Fixture as ParserFixture

NOW=1800000000
POLICY="a164bafd949c42a2ae158f144c63dab18b6084456ddd611f1606cd949e7f7225"
ACTION="scanner_native_v1"
CAPS=frozenset({"calculate","isa","inspect","finish","stop","research","data","lab","simulate",
                "director","delegate","review","local_model","memory","metadata"})
MODELS=frozenset({"director","delegate","review","local_model","memory"})
EXTERNAL=frozenset({"research","data","metadata"})


def h(s):return hashlib.sha256(s.encode("ascii")).hexdigest()
def ident(s):return h(s)[:32]
def fid(p):
    x=p.lstat();return x.st_dev,x.st_ino,x.st_uid


class Clock:
    def __init__(self):self.now=float(NOW);self.ns=1_000_000_000
    def wall(self):return self.now
    def mono(self):return self.ns
    def advance(self,seconds):
        self.now+=seconds;self.ns+=int(seconds*1e9)


class Fixture:
    def __init__(self,root,config,cle_ms=None):
        self.root=root;self.path=root/"studio.sqlite";self.anchor=host.anchor_path(self.path)
        self.clock=Clock();self.parser=ParserFixture(config)
        self.manifest=self.parser.manifest
        with closing(host.connect(self.path)) as db,db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE missions (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
            sc.SecurityControl.in_transaction(db,install=True,clock=self.clock.wall)
            if cle_ms is not None:
                total=cle.vector(actions=2,milliseconds=cle_ms)
                cle.activate(db,total=total,execution=total,learning=cle.vector(),
                             deadline=NOW+120,now=NOW)
        self.fixture=sc._ScannerFixture("OFFLINE_SCANNER_FIXTURE",str(self.path),fid(root),fid(self.path),
                         ident("host session"),h("synthetic egress evidence"),NOW*1000)
        self.approval=self.fresh("decision one")

    def fresh(self,label,**changes):
        a=sc._ScannerApproval("scanner_approval_v1",ident(label),ident("operator"),self.manifest.manifest_sha256,
             self.fixture.host_session_id,self.fixture.egress_evidence_sha256,POLICY,(NOW+110)*1000,
             "synthetic_repo_only")
        return replace(a,**changes)

    def reserve(self,approval=None,manifest=None,fixture=None):
        return auth._scanner_fixture_reserve(fixture or self.fixture,approval or self.approval,
                     manifest or self.manifest,clock=self.clock.wall,monotonic_clock=self.clock.mono)

    def dispatch(self,run,request=None):
        return auth._scanner_fixture_dispatch(run,request or sc._scanner_request(run.plan.approval))

    def cleanup(self,run,**changes):
        approval=run.plan.approval
        c=sc._ScannerCleanup(sc._scanner_approval_pin(approval),approval.manifest_sha256,
             approval.egress_evidence_sha256,approval.host_session_id,run.lease.execution_id,
             run.lease.binding,h("synthetic cleanup independent reference"),
             self.parser.report(),42,True,0,True,True,True,True,True,True,True)
        return replace(c,**changes)

    @contextmanager
    def writer(self):
        with closing(host.connect(self.path,must_exist=True)) as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            try:yield db,sc.SecurityControl.in_transaction(db,clock=self.clock.wall)
            finally:
                if db.in_transaction:db.rollback()

    def rows(self):
        with closing(sqlite3.connect(self.path.as_uri()+"?mode=ro",uri=True)) as db:
            return tuple(tuple(db.execute("SELECT * FROM "+t+" ORDER BY 1")) for t in
                         ("control","grants","executions","execution_activity"))+(
                tuple(db.execute("SELECT * FROM cle_charge ORDER BY id"))
                if db.execute("SELECT 1 FROM sqlite_schema WHERE name='cle_charge'").fetchone() else (),)
    def snapshot(self):return self.anchor.read_bytes(),self.rows()
    def state(self,eid):return next(r for r in self.rows()[2] if r[0]==eid)
    def receipt(self,run):
        with host.read_transaction(self.path) as db:
            db.row_factory=sqlite3.Row
            return dict(db.execute("SELECT * FROM executions WHERE id=?",(run.lease.execution_id,)).fetchone())
    def ledger(self):return sc.SecurityControl(self.path,clock=self.clock.wall,anchored=True)


class ScannerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path=os.environ.get("NZ425_TAGGED_TOML")
        if not path:raise unittest.SkipTest("exact tagged public config not supplied")
        with Path(path).open("rb") as stream:raw=stream.read(100*1024+1)
        cls.config=parser.validate_config(raw)

    def setUp(self):
        for name,value in (("_STOP",threading.Event()),("_STOP_FLIGHT",threading.Lock()),
                           ("_STOP_COMPLETE",threading.Event()),("_STOP_RESULT",None),
                           ("_LIVE",{}),("_OPERATOR_OWNERS",set())):
            p=patch.object(auth,name,value);p.start();self.addCleanup(p.stop)

    def fixture(self,cle_ms=None):
        root=Path(self.enterContext(tempfile.TemporaryDirectory(prefix="nz425-")))
        return Fixture(root,self.config,cle_ms)
    def denied(self,call,*args,reason=None,**kwargs):
        with self.assertRaises(sc.SecurityDenied) as err:call(*args,**kwargs)
        if reason:self.assertEqual(str(err.exception),reason)
    def unchanged(self,f,op,*args,**kwargs):
        before=f.snapshot()
        self.denied(op,*args,**kwargs)
        self.assertEqual(f.snapshot(),before)
    def start(self,f):
        r=f.reserve();f.dispatch(r);return r

    def test_A01_policy_identity_capabilities_and_ordinary_grant_unchanged(self):
        self.assertEqual(sc.POLICY.identity,POLICY)
        self.assertEqual(sc.CAPABILITIES,CAPS);self.assertEqual(sc.MODEL_CALLS,MODELS);self.assertEqual(sc.EXTERNAL,EXTERNAL)
        f=self.fixture()
        with f.writer() as (db,c):
            c.register_grant(sc.MissionGrant("ordinary",frozenset({"calculate"}),frozenset(),1,0,0,30,NOW+60))
            c.acquire_activity("ordinary","operator")
            req=sc.ExecutionRequest.create("ordinary","calculate",{"n":1})
            lease=c.reserve(req);self.assertEqual(c.dispatch(lease,req),lease.execution_id)
            self.assertEqual(c.finalize(lease.execution_id,sc.ExecutionOutcome("succeeded",True)),"succeeded")
            c.release_activity("ordinary");db.commit()

    def test_A02_generic_grant_activity_request_and_authorize_denied(self):
        f=self.fixture();req=sc._scanner_request(f.approval)
        ledger=f.ledger()
        for grant in (sc._scanner_grant(sc._ScannerPlan(f.fixture,f.approval,f.manifest,NOW*1000,f.clock.ns)),
                      sc.MissionGrant(req.mission_id,frozenset({"calculate"}),frozenset(),1,0,0,30,NOW+60),
                      sc.MissionGrant("normal",frozenset({ACTION}),frozenset({"local"}),1,0,0,90,NOW+110)):
            self.unchanged(f,ledger.register_grant,grant)
        self.unchanged(f,ledger.acquire_activity,req.mission_id,"operator")
        with patch.object(ledger,"_tx",side_effect=AssertionError("must not open")):
            self.assertEqual(ledger.authorize(req).verdict,"DENY")
            self.denied(ledger.reserve,req)
        with patch.object(auth,"is_stopped",side_effect=AssertionError("no storage")):
            self.denied(auth.request,{"id":req.mission_id,"deadline":NOW+100},"calculate",{})
            self.denied(auth.request,{"id":"normal","deadline":NOW+100},ACTION,{})
            self.denied(auth.autonomous_grant,{"id":req.mission_id})
            with self.assertRaises(sc.SecurityDenied):
                with auth.scope(req.mission_id,"a"*32,"calculate"):pass
            with self.assertRaises(sc.SecurityDenied):
                with auth.operator_session({ACTION},{"local"},1,0):pass
        forged=auth.OperatorSession(req.mission_id,NOW+110)
        cb=Mock()
        with patch.object(auth,"control",side_effect=AssertionError("no storage")):
            self.denied(auth.operator_mutation,forged,cb)
            self.denied(auth.operator_leaf,forged,"calculate",{},cb)
        cb.assert_not_called()

    def test_A02_generic_forged_execution_running_effect_transport_finalize_denied(self):
        f=self.fixture();run=self.start(f)
        req=sc._scanner_request(run.plan.approval);eid=run.lease.execution_id
        ledger=f.ledger()
        before=f.snapshot()
        for op,args in ((ledger.dispatch,(run.lease,req)),(ledger.check_running,(eid,req.mission_id)),
                        (ledger.bind_effect,(eid,req.mission_id,"local",{})),
                        (ledger.verify_effect,(eid,{})),(ledger.record_quota,(eid,req.mission_id,"x")),
                        (ledger.quota_receipt,(eid,)),(ledger.begin_transport,(eid,req.mission_id,"local",False)),
                        (ledger.release_activity,(req.mission_id,)),
                        (ledger.finalize,(eid,sc.ExecutionOutcome("succeeded",True)))):
            self.denied(op,*args)
        self.assertEqual(f.snapshot(),before)

    def test_A03_public_hold_before_any_db_slot_or_proof_callback(self):
        f=self.fixture();before=f.snapshot()
        cb=Mock()
        with patch.object(host,"connect",side_effect=AssertionError("write")) as db,             patch.object(host,"operator_admission",side_effect=AssertionError("slot")) as slot,             patch.object(auth,"control",side_effect=AssertionError("control")) as ctl:
            for args in ((),(f.approval,f.manifest,f.fixture)):
                self.denied(auth.scanner_admission,*args,reason="HOLD_SCANNER_EGRESS_UNAVAILABLE",
                            egress_verified=True,test_mode=True,callback=cb)
            db.assert_not_called();slot.assert_not_called();ctl.assert_not_called();cb.assert_not_called()
        self.assertEqual(f.snapshot(),before)

    def test_A04_exact_one_action_zero_calls_tokens_bound_manifest_owner_and_deadline(self):
        f=self.fixture();run=f.reserve();req=sc._scanner_request(f.approval)
        expected=h(sc._json(asdict(f.approval)))
        self.assertEqual(req.mission_id,"scanner:"+expected)
        self.assertEqual((req.action,req.destination,req.calls,req.tokens,req.seconds,req.references,req.data_class),
                         (ACTION,"local",0,0,90,(),"LOCAL"))
        self.assertEqual(json.loads(req.arguments),{"version":ACTION,"approval_sha256":expected,
                    "manifest_sha256":f.manifest.manifest_sha256,"egress_evidence_sha256":f.approval.egress_evidence_sha256})
        with host.read_transaction(f.path) as db:
            db.row_factory=sqlite3.Row
            g=db.execute("SELECT * FROM grants").fetchone();r=db.execute("SELECT * FROM executions").fetchone()
            self.assertEqual((g["mission"],g["actions"],g["calls"],g["tokens"],g["seconds"],g["cloud_data"],g["deadline"]),
                            (req.mission_id,1,0,0,90,"[]",NOW+110))
            self.assertEqual((r["fingerprint"],r["binding"],r["state"],r["effect_identity"]),
                             (req.fingerprint,req.binding,"reserved",sc._scanner_manifest_identity(run.plan)))
        f.clock.advance(5);self.assertEqual(f.dispatch(run),run.lease.execution_id)
        self.assertEqual(f.receipt(run)["operation_deadline"],NOW+90) # not NOW+95
        self.assertTrue(auth._scanner_fixture_recheck(run,req))

    def test_A04_changed_approval_manifest_route_seconds_and_plan_refused(self):
        f=self.fixture();run=f.reserve();req=sc._scanner_request(run.plan.approval)
        for bad in (replace(req,destination="other"),replace(req,seconds=89),
                    replace(req,mission_id="normal"),replace(req,arguments="{}")):
            self.unchanged(f,auth._scanner_fixture_dispatch,run,bad)
        badplan=replace(run.plan,started_monotonic_ns=run.plan.started_monotonic_ns+1)
        self.unchanged(f,auth._scanner_fixture_dispatch,replace(run,plan=badplan),req)
        self.unchanged(f,f.reserve,approval=replace(f.approval,egress_evidence_sha256=h("wrong")))
        self.unchanged(f,f.reserve,manifest=replace(f.manifest,argv=f.manifest.argv+("--baseline-path","x")))

    def test_A05_same_approval_concurrent_one_winner_and_success_no_replay(self):
        f=self.fixture();barrier=threading.Barrier(2,timeout=3)
        def enter():
            barrier.wait()
            try:return f.reserve()
            except sc.SecurityDenied as exc:return str(exc)
        with ThreadPoolExecutor(2) as pool:out=list(pool.map(lambda _:enter(),range(2)))
        wins=[x for x in out if type(x) is auth._ScannerFixtureRun]
        self.assertEqual(len(wins),1);self.assertEqual(out.count("scanner_approval_consumed"),1)
        run=wins[0];f.dispatch(run)
        terminal=auth._scanner_fixture_terminal(run,f.cleanup(run))
        self.assertEqual((terminal.state,terminal.cleanup_verified,terminal.operational_authority),("succeeded",True,False))
        self.unchanged(f,f.reserve,reason="scanner_approval_consumed")
        self.unchanged(f,auth._scanner_fixture_terminal,run,f.cleanup(run))

    def test_A05_revoked_expired_same_approval_consumed(self):
        f=self.fixture();r=f.reserve();f.clock.advance(21)
        with f.writer() as (db,c):
            c.recover();db.commit()
        self.assertEqual(f.receipt(r)["state"],"revoked")
        self.denied(f.reserve) # approval now too short, also permanently consumed
        f.clock.now=NOW;f.clock.ns=1_000_000_000
        self.unchanged(f,f.reserve,reason="scanner_approval_consumed")

    def test_A06_busy_slot_running_mission_stop_policy_deadline_and_anchor_no_partial(self):
        f=self.fixture()
        with f.writer() as (db,c):
            c.acquire_activity("ordinary","operator");db.commit()
        self.unchanged(f,f.reserve,reason="activity_busy")
        with f.writer() as (db,c):
            c.release_activity("ordinary");db.execute("INSERT INTO missions VALUES('ordinary','{\"status\":\"running\"}')")
            db.commit()
        self.unchanged(f,f.reserve,reason="activity_busy")
        with f.writer() as (db,c):
            db.execute("DELETE FROM missions");db.commit()
        self.unchanged(f,f.reserve,approval=replace(f.approval,policy_identity=h("wrong")))
        self.unchanged(f,f.reserve,approval=replace(f.approval,expires_at_ms=(NOW+90)*1000))
        auth.request_emergency_stop()
        self.unchanged(f,f.reserve,reason="emergency_stop")
        self.assertEqual(f.rows()[1:4],((),(),()))

    def test_A06_cle_exhaustion_and_malformed_anchor_no_partial(self):
        f=self.fixture(cle_ms=89999)
        self.unchanged(f,f.reserve,reason="cle_global_budget_exhausted")
        g=self.fixture()
        g.anchor.write_bytes(b"{}")
        self.unchanged(g,g.reserve)
        self.assertEqual(g.anchor.read_bytes(),b"{}")

    def test_A07_actual_cle_charge_lease_consume_and_no_refund(self):
        f=self.fixture(cle_ms=90000);run=f.reserve()
        with host.read_transaction(f.path) as db:
            usage=cle.usage(db)["charged"]["execution"]
            self.assertEqual(usage,cle.vector(actions=1,milliseconds=90000))
        f.clock.advance(5);f.dispatch(run)
        self.unchanged(f,auth._scanner_fixture_dispatch,run,sc._scanner_request(run.plan.approval))
        with host.read_transaction(f.path) as db:
            self.assertEqual(cle.usage(db)["charged"]["execution"],usage)
            self.assertEqual(db.execute("SELECT deadline FROM cle_charge").fetchone(),(NOW+90,))
        result=auth._scanner_fixture_terminal(run,f.cleanup(run))
        self.assertEqual(result.state,"succeeded")
        with host.read_transaction(f.path) as db:self.assertEqual(cle.usage(db)["charged"]["execution"],usage)

    def test_A08_missing_each_cleanup_signal_never_success(self):
        for field in ("root_exit","active_count","active_observed_before_close","stdout_eof","stderr_eof","job_close",
                      "input_readback","manifest_readback","host_readback","report","exit_code","cleanup_evidence_sha256"):
            with self.subTest(field=field):
                f=self.fixture();run=self.start(f)
                result=auth._scanner_fixture_terminal(run,replace(f.cleanup(run),**{field:None}))
                self.assertEqual(result.state,"uncertain")
                row=f.receipt(run);self.assertEqual(row["state"],"uncertain")
                idle=field in ("input_readback","manifest_readback","host_readback","report","exit_code")
                self.assertEqual(result.cleanup_verified,idle)
                self.assertEqual(f.ledger().activity(),None if idle else (run.lease.mission_id,"operator"))
                self.assertEqual(f.rows()[1][0][2],1)

    def test_A08_wrong_cleanup_binding_no_mutation_and_unknown_report_uncertain(self):
        f=self.fixture();run=self.start(f)
        self.unchanged(f,auth._scanner_fixture_terminal,run,replace(f.cleanup(run),execution_id="f"*32))
        self.unchanged(f,auth._scanner_fixture_terminal,run,replace(f.cleanup(run),egress_evidence_sha256=h("wrong")))
        result=auth._scanner_fixture_terminal(run,replace(f.cleanup(run),exit_code=0))
        self.assertEqual((result.state,result.cleanup_verified),("uncertain",True))

    def test_A09_stop_cancel_and_recover_global_unresolved_no_replay(self):
        f=self.fixture();run=self.start(f)
        auth.request_emergency_stop()
        with f.writer() as (db,c):
            self.assertEqual(c.emergency_stop(),(run.lease.execution_id,));db.commit()
        self.assertEqual(f.receipt(run)["state"],"cancel_requested")
        result=auth._scanner_fixture_terminal(run,f.cleanup(run))
        self.assertEqual(result.state,"uncertain")
        self.assertEqual(f.receipt(run)["state"],"uncertain")
        self.assertTrue(auth._STOP.is_set())
        # Fresh fixture, simulated crash/recover retains unresolved charged row.
        auth._STOP.clear() # test-owned isolated latch, not a product reset
        g=self.fixture();r=self.start(g)
        with g.writer() as (db,c):
            c.recover();db.commit()
        self.assertEqual(g.receipt(r)["state"],"uncertain")
        self.assertIsNone(g.ledger().activity())
        self.unchanged(g,g.reserve,approval=g.fresh("second explicit decision"),reason="scanner_unresolved")

    def test_A09_original_absolute_deadline_expiry_never_rearmed(self):
        f=self.fixture();run=self.start(f)
        f.clock.advance(91)
        self.denied(auth._scanner_fixture_recheck,run,sc._scanner_request(run.plan.approval))
        result=auth._scanner_fixture_terminal(run,f.cleanup(run))
        self.assertEqual(result.state,"uncertain")
        self.assertEqual(f.receipt(run)["state"],"uncertain")

    def test_A10_partial_transaction_failure_rolls_back_no_anchor_repair(self):
        f=self.fixture()
        before=f.snapshot()
        with patch.object(cle,"reserve_execution",side_effect=RuntimeError("synthetic failure")):
            self.denied(f.reserve,reason="scanner_transaction_unconfirmed")
        self.assertEqual(f.snapshot(),before)

    def test_A10_lost_reserve_ack_persisted_no_second_owner(self):
        f=self.fixture()
        with patch.object(auth,"_scanner_fixture_readback",side_effect=sc.SecurityDenied("scanner_readback_unconfirmed")):
            self.denied(f.reserve,reason="scanner_readback_unconfirmed")
        rows=f.rows()
        self.assertEqual(len(rows[1]),1);self.assertEqual(len(rows[2]),1)
        self.unchanged(f,f.reserve,reason="scanner_approval_consumed")

    def test_A10_lost_terminal_ack_holds_even_if_success_committed(self):
        f=self.fixture();run=self.start(f)
        with patch.object(auth,"_scanner_fixture_readback",side_effect=sc.SecurityDenied("scanner_readback_unconfirmed")):
            self.denied(auth._scanner_fixture_terminal,run,f.cleanup(run),reason="scanner_readback_unconfirmed")
        self.assertEqual(f.receipt(run)["state"],"succeeded")
        self.unchanged(f,auth._scanner_fixture_terminal,run,f.cleanup(run))

    def test_private_joined_only_no_writable_active_path_or_generic_context(self):
        f=self.fixture()
        plan=sc._ScannerPlan(f.fixture,f.approval,f.manifest,NOW*1000,f.clock.ns)
        with patch.object(f.ledger(),"unused",create=True):
            self.denied(f.ledger()._scanner_admit_fixture,plan,f.clock.ns)
        before=f.snapshot()
        self.denied(f.reserve,fixture=replace(f.fixture,scope="LIVE"))
        self.assertEqual(f.snapshot(),before)
        self.assertIsNone(auth.current())
        self.assertFalse(auth._LIVE)


if __name__=="__main__":unittest.main()
