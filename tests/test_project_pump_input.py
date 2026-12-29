"""Fresh input-only fixtures; no qualified CAS or publication."""
from contextlib import closing, ExitStack, contextmanager
from dataclasses import replace
import hashlib
import json
import time
import unittest
import uuid
from unittest.mock import patch

import project_pump_input as api
import project_mission_pump_schema as pump
import project_mission_handoff_schema as mh
import project_mission_handoff as hand
import project_fixture_draft_http as draft
import project_read_only_http as read
import security_state as host
import execution_authority as authority
from project_native_transaction_owner import ProtectedFixtureStore, enable_fixture
from project_scope import ScopeError
from test_project_mission_pump_claim import BootstrapOwner, EnableOwner, PumpReadyTests
from test_project_mission_handoff import Roots

A="ae9392d4bf825cbac3c6f0534c99df5850315f3984791890290f6046061dbec6"
B="7fd5804854d381f142dc743430b372b3de308c12caf2596686c753515e4282b4"

def raw(params,rev=0):
    return mh.canonical({"expected_revision":rev,"parameters":json.loads(pump.canonical_goal(params)[len(pump.PREFIX):])}).encode("ascii")

def parameters(d=25000):
    return pump.Parameters(998000,d,650000,25000,8000,30000,5,2000,5000)

class ParseTests(unittest.TestCase):
    def test_01_three_valid_not_whitelist(self):
        for d,digest in ((25000,A),(32000,B),(31001,None)):
            x=api.parse_body(raw(parameters(d)))
            self.assertEqual(pump.parse_goal(x.goal),parameters(d))
            self.assertEqual(x.goal_sha256,mh.digest(x.goal))
            if digest:self.assertEqual(x.goal_sha256,digest)
        third=replace(parameters(31001),density_g_m3=1000000,points=17,qmax_l_h=4000)
        self.assertEqual(api.parse_body(raw(third,17)).parameters,third)
    def test_02_invalid_canonical_wire(self):
        good=raw(parameters())
        examples=(None,bytearray(good),b'',b' '*2049,good+b'\n',
                  good.replace(b'25000',b'25000.0',1),good.replace(b'25000',b'true',1),
                  good.replace(b'25000',b'-1',1),good.replace(b'"expected_revision":0',b'"expected_revision":-0'),
                  good.replace(b'25000',b'2.5e4',1),good.replace(b'25000',b'NaN',1),
                  good.replace(b'25000',b'5000001',1),good.replace(b'"points":5',b'"points":5,"points":5'),
                  good.replace(b'"points":5',b'"points":22'),good.replace(b'"points":5',b'"path":5'),
                  good.replace(b'"points":5',b'"points":null'),good.replace(b'"points":5',b'"po\\u0069nts":5'),
                  good.replace(b'":',b'": ',1),good.replace(b'"expected_revision":0',b'"expected_revision":9223372036854775807'),
                  good.replace(b'"expected_revision":0',b'"expected_revision":true'))
        for value in examples:
            with self.subTest(value=repr(value)[:100]),self.assertRaises(ScopeError):api.parse_body(value)

class Server:pass

class SlotOwner(api.InputSlotOwner):
    def __init__(self,test):
        self.t=test
        self.generation=uuid.uuid4().hex
        self.session=hand.Session("synthetic-input-session")
        self.expires=time.monotonic_ns()+50_000_000_000
        self.a=self.observe_slot()
    def approved_slot(self):return self.a
    def observe_slot(self):
        t=self.t;rb=t.server._project_read_only_fixture;db=t.server._project_draft_fixture
        return api.SlotApproval(self,t.server,rb,db,t.store._lease,t.f.pin.identity,t.p,t.c,
                                "ENGINEERING","P",self.generation,self.session,self.expires)
    def observe_session(self):return replace(self.session)

class Reader(api.InputReadOwner):
    def __init__(self,p):self.p=p
    def approved_read(self):return self.p
    def observe_read(self):return replace(self.p)

class Saver(api.InputSaveOwner):
    def __init__(self,a):self.a=a
    def approved_save(self):return self.a
    def observe_save(self):return replace(self.a)

class InputTests(unittest.TestCase):
    diameter=25000
    snap=PumpReadyTests.snap # actual independent ledger/metadata digest oracle, no READY setup
    def setUp(self):
        self.f=BootstrapOwner(self)
        self.f.latch=authority._STOP;self.f.observe=self.f.observe_identity
        self.boot=host.bootstrap_pump(self.f,self.f.a);self.f.pin=self.boot.pin
        a=host.EnableApproval(uuid.uuid4().hex,self.f.identity,self.boot.anchor_sha256,self.boot.ledger_sha256,
                              'ABSENT',time.monotonic_ns()+60_000_000_000)
        self.enable_owner=EnableOwner(a);enable_fixture(self.f.pin,a,self.enable_owner)
        self.assertEqual(self.f.pin.mode,2)
        self.roots=Roots(self.f.workspace);self.exclusion=self.roots.verify(str(self.f.workspace))
        self.store=ProtectedFixtureStore(self.f.pin,self.roots,(self.exclusion,))
        self.p=self.store.create_project('Atlas','p0').id;self.q=self.store.create_project('Peer','p1').id
        self.c=self.store.create_conversation(self.p,'Same name').id;self.d=self.store.create_conversation(self.q,'Same name').id
        self.store.save_draft(self.q,self.d,0,'peer private')
        self.server=Server()
        self.server._project_read_only_fixture=read._bind_fixture(self.store)
        self.server._project_draft_fixture=draft._bind_fixture(self.server._project_read_only_fixture)
        self.owner=SlotOwner(self)
        self.req=api.parse_body(raw(parameters(self.diameter)))
    def bind(self,rev=0,old=""):
        self.b=api._bind_fixture(self.owner,self.owner.a)
        self.r=api.ReadPermit(self.b,uuid.uuid4().hex,rev,mh.digest(old),
                              time.monotonic_ns()+40_000_000_000)
        self.reader=Reader(self.r)
        self.s=api.SaveApproval(self.b,uuid.uuid4().hex,self.r,self.req.expected_revision,self.r.old_sha256,
                                self.req.goal_sha256,self.req.body_sha256,time.monotonic_ns()+30_000_000_000)
        self.saver=Saver(self.s)
    def read(self,p=None,c=None):
        return api.read_slot(self.b,self.reader,self.r,p or self.p,c or self.c)
    def save(self,r=None):
        return api.save_input(self.b,self.saver,self.s,self.reader,self.p,self.c,raw(parameters(self.diameter)) if r is None else r)
    def snapshot(self):
        return self.snap(),self.f.path.read_bytes(),self.f.marker.read_bytes(),tuple(sorted(x.name for x in self.f.workspace.iterdir()))
    def test_01_empty_input_and_write_withheld(self):
        self.bind()
        before=self.snapshot()
        with patch.object(self.store,'save_draft',side_effect=AssertionError("writer called")) as writer, \
             patch.object(host,'connect',side_effect=AssertionError("writer connection")) as connect:
            v=self.read();self.assertEqual(v,api.InputRead(0,None,mh.digest("")))
            self.assertEqual(self.save(),api.HOLD_CAS)
            writer.assert_not_called();connect.assert_not_called()
        self.assertEqual(self.req.goal_sha256,A if self.diameter==25000 else B)
        self.assertEqual(before,self.snapshot())
        self.assertEqual(self.snap()[2][1:],((),(),(),(),(),()))
        print("INPUT_SCHEMA",self.diameter,self.req.goal_sha256,"empty revision 0; CAS withheld; zero mission/claim/exec")
    def test_02_foreign_and_invalid_before_owner_io(self):
        self.bind();before=self.snapshot()
        with ExitStack() as st:
            spies=[st.enter_context(patch.object(o,k,side_effect=AssertionError(k))) for o,k in
                   ((self.owner,'observe_slot'),(self.reader,'approved_read'),(self.saver,'approved_save'),
                    (self.store,'_scope'),(self.store,'_view'),(host,'read_transaction'),(host,'connect'),(self.store,'save_draft'))]
            self.assertIsNone(self.read(self.q,self.c));self.assertIsNone(self.read(self.p,self.d))
            self.assertEqual(self.save(b'{}'),api.HOLD)
            for spy in spies:spy.assert_not_called()
        self.assertEqual(before,self.snapshot())
    def test_03_stale_foreign_nonpump_draft(self):
        self.store.save_draft(self.p,self.c,0,"unrelated goal")
        self.bind(1,"unrelated goal");before=self.snapshot()
        self.assertIsNone(self.read());self.assertEqual(self.save(),api.HOLD)
        self.reader.p=replace(self.r,expected_revision=0);self.r=self.reader.p
        with patch.object(self.store,'_scope',side_effect=AssertionError("root")) as scope:
            self.assertIsNone(self.read());scope.assert_not_called()
        self.assertEqual(before,self.snapshot())
    def test_04_existing_validated_draft_read_only(self):
        # Setup uses original protected Store; not the proposed input CAS.
        value=self.store.save_draft(self.p,self.c,0,self.req.goal)
        self.bind(value.revision,value.draft);before=self.snapshot()
        self.assertEqual(self.read(),api.InputRead(1,self.req.parameters,self.req.goal_sha256))
        with patch.object(self.store,'save_draft',side_effect=AssertionError('writer')) as w:
            self.assertEqual(self.save(),api.HOLD);w.assert_not_called()
        self.assertEqual(before,self.snapshot())
    def test_05_marker_orphan_and_mixed_sticky(self):
        self.bind();self.assertIsNotNone(self.read());before=self.snapshot()
        with patch.object(self.owner,'observe_slot',side_effect=AssertionError('owner')) as o:
            self.server._project_mission_research_http_read_permit=None
            self.assertIsNone(self.read())
            del self.server._project_mission_research_http_read_permit
            self.assertIsNone(self.read())
            delattr(self.server,api.ATTR);delattr(self.server,api.READ_ATTR)
            self.assertTrue(hand.pump_input_isolated(self.server));self.assertTrue(hand.pump_isolated(self.server))
            self.assertIsNone(self.read())
            with self.assertRaises(ScopeError):api._bind_fixture(self.owner,self.owner.a)
            o.assert_not_called()
        self.assertEqual(before,self.snapshot())
    def test_06_owner_session_expiry_and_stop(self):
        self.bind();before=self.snapshot()
        self.owner.generation=uuid.uuid4().hex;self.assertIsNone(self.read());self.owner.generation=self.owner.a.generation
        self.owner.session=hand.Session("changed-session");self.assertIsNone(self.read());self.owner.session=self.owner.a.session
        bad=replace(self.r,expires_ns=0);self.reader.p=bad
        self.assertIsNone(api.read_slot(self.b,self.reader,bad,self.p,self.c));self.reader.p=self.r
        self.assertIsNotNone(self.read())
        authority._STOP.set()
        with patch.object(self.store,'_scope',side_effect=AssertionError("root")) as scope:
            self.assertIsNone(self.read());self.assertEqual(self.save(),api.HOLD);scope.assert_not_called()
        self.assertEqual(self.f.path.read_bytes(),before[1]);self.assertEqual(self.f.marker.read_bytes(),before[2])
    def test_07_read_exit_loss_no_writer(self):
        self.bind();before=self.snapshot();actual=host.read_transaction
        @contextmanager
        def lose(*args,**kw):
            with actual(*args,**kw) as db:yield db
            raise OSError("synthetic checked read exit loss")
        with patch.object(host,'read_transaction',lose),patch.object(self.store,'save_draft',side_effect=AssertionError('writer')) as writer:
            self.assertIsNone(self.read())
            self.assertEqual(self.save(),api.HOLD)
            writer.assert_not_called()
        self.assertEqual(before,self.snapshot())
    def test_08_atomic_gap_rollback_only(self):
        # Negative compatibility oracle, NOT an implementation or bypass:
        # exact existing metadata host authorizer admits same-revision draft
        # DML. Exercise ONLY inside rollback, never publish this change.
        before=self.snapshot()
        with closing(host.connect(self.f.path,must_exist=True,timeout=.1,fixture=self.f.pin,component='metadata')) as db:
            db.execute("PRAGMA foreign_keys=ON");db.execute("BEGIN IMMEDIATE")
            try:
                old=db.execute("SELECT revision,draft FROM conversations WHERE project_id=? AND id=?",(self.p,self.c)).fetchone()
                self.assertEqual(old,(0,""))
                old_meta,old_project,old_state=db._handoff_before
                db.execute("UPDATE conversations SET draft=? WHERE project_id=? AND id=?",
                           ("unconfirmed synthetic",self.p,self.c))
                self.assertEqual(db.execute("SELECT revision,draft FROM conversations WHERE project_id=? AND id=?",(self.p,self.c)).fetchone(),(0,"unconfirmed synthetic"))
                meta,project,state=host._metadata_parts(db)
                self.assertNotEqual(meta,old_meta);self.assertNotEqual(project,old_project)
                self.assertEqual(state,old_state)
                self.assertEqual(host.ledger_v1(db),db._before.ledger_sha256)
                pump.transition(db,self.f.pin,"metadata",old_state,state)
            finally:db.rollback()
        self.assertEqual(before,self.snapshot())
        self.assertFalse(self.f.pin._failed)
        print("ATOMIC_GAP same revision 0 different draft; metadata transition accepts; ROLLED_BACK no commit")

class InputBTests(InputTests):
    diameter=32000

class SiblingReadyTests(PumpReadyTests):
    def test_09_input_orphan_denies_handoff_sticky(self):
        before=self.snap()
        with patch.object(hand.goal,'_current',side_effect=AssertionError('goal owner')) as goal_owner, \
             patch.object(self.store,'_scope',side_effect=AssertionError('root')) as root:
            setattr(self.server,api.READ_ATTR,None)
            self.assertEqual(hand.prepare_ready(self.b,self.o.a),hand.HOLD)
            delattr(self.server,api.READ_ATTR)
            self.assertTrue(hand.pump_input_isolated(self.server))
            self.assertEqual(hand.prepare_ready(self.b,self.o.a),hand.HOLD)
            goal_owner.assert_not_called();root.assert_not_called()
        self.assertEqual(before,self.snap());self.assertEqual(self.o.calls,0);self.assertFalse(self.folder.exists())
