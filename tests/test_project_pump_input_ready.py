"""Fresh same-inode input to READY; no model, calculation, grant or dispatch."""
from contextlib import ExitStack,closing,contextmanager
from dataclasses import replace
import hashlib
import time
import uuid
import sqlite3
import threading
from pathlib import Path
from unittest.mock import patch
from unittest import TestCase

import project_pump_input_ready as lane
import project_pump_input as api
import project_pump_input_http as bridge
import project_mission_handoff as hand
import project_mission_handoff_schema as mh
import project_mission_pump_schema as pump
import project_goal_preflight as goal
import security_state as host
import execution_authority as authority
from test_project_pump_input_http import _InputHTTPFixture
from test_project_pump_input import parameters,raw,A,B
from test_stop_admission import FakeSocket
from io import BytesIO

class GoalOwner(goal.GoalFixtureOwner):
    def __init__(self,t):
        super().__init__();a=t.b.approval
        self.a=goal.GoalApproval(self,t.server,'P',a.generation,a.read,a.draft,a.lease,a.pin_identity,t.roots,t.store._exclusions,authority._STOP,
            goal.GoalSelection(t.p,t.c,1,t.req.goal_sha256,'ENGINEERING'))
    def approved_goal(self):return self.a
    def observe_goal(self):return replace(self.a)

class ReadyOwner(lane.InputReadyOwner):
    def __init__(self,t):
        super().__init__();self.t=t;self.calls=0;self.on_consume=None;self.loss=False
        g=goal._bind_fixture(GoalOwner(t))
        with t.store._transaction():
            t.store._owned(t.p,t.c);row=t.store._scope(t.p)
        st=(t.f.workspace/'autonomous').lstat()
        expires=min(t.s.expires_ns,t.nr.expires_ns)-100_000_000
        self.a=hand.PumpApproval(g,uuid.uuid4().hex,uuid.uuid4().hex,expires,row[4],mh.root_digest(row),
            t.exclusion,(st.st_dev,st.st_ino,st.st_uid),replace(t.owner.session),(4,0,0,1,180),t.req.parameters,pump.IDENTITY,pump.TOOL_SHA)
        phase=bridge._BOUND[t.server]
        self.p=lane.InputReadyPermit(t.http,phase,phase.request,phase.saved,self.a,uuid.uuid4().hex,expires)
    def approved_transition(self):return self.p
    def observe_transition(self):return replace(self.p)
    def approved_handoff(self):return self.a
    def observe_handoff(self):return replace(self.a,session=self.observe_session())
    def observe_session(self):return hand.Session(self.t.app._session_token,self.t.app._closing)
    def consume_handoff(self,a):
        self.calls+=1
        if self.on_consume:self.on_consume()
        return hand.Spent(a) if a is self.a and self.calls==1 and not self.loss else None
    def approved_read(self):return None
    def observe_read(self):return None

class InputReadyTests(_InputHTTPFixture):
    def setUp(self):
        super().setUp()
        (self.f.workspace/'autonomous').mkdir(mode=0o700)
        self.app.e.ROOT=Path(__file__).resolve().parents[1]
        self.bind_http()
    def saved(self):
        self.assertEqual(self.object(self.response(self.path())),(200,self.expected(False)))
        with ExitStack() as st:
            dml=self.dml(st)
            self.assertEqual(self.post()[0],200)
            self.assertEqual(len(dml),1)
        self.assertEqual(self.object(self.response(self.path())),(200,self.expected(True)))
        self.assertEqual(self.saver.calls,1)
        self.o=ReadyOwner(self)
        self.before=self.snap();self.inode=self.f.path.stat().st_ino
        self.folder=self.f.workspace/'autonomous'/self.o.a.mission_id
    def prepare(self):return lane.prepare_confirmed_input(self.o,self.o.p,self.p,self.c)
    def assert_ready(self):
        receipt=self.prepare()
        self.assertEqual(receipt,hand.Receipt('READY',mission_id=self.o.a.mission_id,project_id=self.p,conversation_id=self.c,saved_revision=1))
        pair,rows,state=self.snap()
        self.assertEqual(rows,self.before[1]);self.assertEqual(pair.ledger_sha256,self.before[0].ledger_sha256)
        self.assertEqual(tuple(map(len,state[1:])),(1,1,1,1,1,0))
        self.assertEqual(self.folder.joinpath('mission.md').read_bytes(),self.req.goal.encode('ascii'))
        self.assertFalse((self.folder/'steps').exists())
        self.assertEqual(self.f.path.stat().st_ino,self.inode)
        self.assertEqual(self.req.goal_sha256,A if self.diameter==25000 else B)
        self.assertEqual((self.o.calls,self.saver.calls),(1,1))
        self.assertEqual(self.o.p.phase.phase,'READY_ONLY')
        self.assertIsNone(self.app._render_selected_pump_input_fixture(self.server))
        self.assertIsNone(api.read_slot(self.b,self.new_reader,self.nr,self.p,self.c))
        self.assertEqual(self.post()[0],403)
        self.assertEqual(self.response(self.path())[0],403)
        self.assertEqual(self.prepare(),hand.HOLD)
        self.assertEqual(hand.prepare_ready(self.o._binding,self.o.a),hand.HOLD)
        self.assertEqual(self.snap(),(pair,rows,state))
        print('ACTUAL_SAME_PIN_READY',self.diameter,self.req.goal_sha256,pair,'1CAS 1CONSUME 1claim 1created 1association zero use')
    def test_01_same_pin_actual_ready(self):
        self.saved();self.assert_ready()
    def test_02_foreign_and_unapproved_before_io(self):
        self.saved()
        with patch.object(self.o,'approved_transition',side_effect=AssertionError('owner')) as spy,patch.object(host,'read_transaction',side_effect=AssertionError('read')) as rd:
            self.assertEqual(lane.prepare_confirmed_input(self.o,self.o.p,self.q,self.c),hand.HOLD)
            spy.assert_not_called();rd.assert_not_called()
        self.assertEqual(self.o.calls,0);self.assertEqual(self.snap(),self.before)
    def test_03_release_vs_wire_loss(self):
        body=raw(parameters(self.diameter));h=self.app.Handler.__new__(self.app.Handler)
        h.request=FakeSocket(self.wire(self.path(),method=b'POST',body=body,extra=b'Content-Type: application/json\r\nContent-Length: '+str(len(body)).encode()+b'\r\n'),self.clock)
        h.rfile=h.request.input;h.server=self.server;h.client_address=('127.0.0.1',1);h.close_connection=True
        class Lost(BytesIO):
            def write(self,data):raise OSError('synthetic wire loss')
        h.wfile=Lost();h.handle_one_request();self.assertEqual(h.wfile.getvalue(),b'')
        self.assertEqual(self.object(self.response(self.path())),(200,self.expected(True)))
        self.o=ReadyOwner(self);self.before=self.snap();self.inode=self.f.path.stat().st_ino;self.folder=self.f.workspace/'autonomous'/self.o.a.mission_id
        self.assert_ready()
    def test_04_old_lane_concurrency_and_sticky(self):
        self.saved()
        cap=host.connect(self.f.path,must_exist=True,fixture=self.f.pin,component='metadata')
        with closing(cap):
            cap.execute('BEGIN IMMEDIATE')
            self.assertEqual(self.prepare(),hand.HOLD)
            self.assertEqual(self.o.calls,0)
            self.assertEqual(self.o.p.phase.phase,'NEW')
            cap.rollback()
            self.assert_ready()
            with self.assertRaises(Exception):cap.execute('BEGIN IMMEDIATE')
        delattr(self.server,api.READ_ATTR)
        self.assertIsNone(api.read_slot(self.b,self.new_reader,self.nr,self.p,self.c))
    def test_05_revision_and_digest_drift(self):
        self.saved();actual=self.store._view
        def drift(summary):
            v=actual(summary)
            return replace(v,draft=v.draft+'x') if summary.id==self.c else v
        with patch.object(self.store,'_view',drift):
            self.assertEqual(self.prepare(),hand.HOLD)
        self.assertEqual(self.o.calls,0);self.assertEqual(self.snap(),self.before)
    def test_06_stop_and_expiry(self):
        self.saved()
        self.o.on_consume=authority._STOP.set
        self.assertEqual(self.prepare(),hand.HOLD)
        self.assertEqual(self.o.calls,1);self.assertTrue(self.f.pin._failed)
        self.assertFalse(self.folder.exists())
        self.assertEqual(self.o.p.phase.phase,'RETIRED_UNCERTAIN')
    def test_07_consume_loss_exception(self):
        self.saved();self.o.loss=True
        self.assertEqual(self.prepare(),hand.HOLD);self.assertEqual(self.o.calls,1)
        self.assertEqual(self.o.p.phase.phase,'RETIRED_UNCERTAIN');self.assertFalse(self.folder.exists())
        self.assertTrue(self.f.pin._failed);self.assertEqual(self.prepare(),hand.HOLD)
    def test_08_file_collision_after_claim(self):
        self.saved();self.folder.mkdir(mode=0o700);(self.folder/'sentinel').write_bytes(b'unchanged')
        self.assertEqual(self.prepare(),hand.HOLD);self.assertEqual(self.o.calls,1);self.assertTrue(self.f.pin._failed)
        self.assertEqual((self.folder/'sentinel').read_bytes(),b'unchanged')
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM project_agent_claims').fetchone(),(1,))
            self.assertEqual(db.execute('SELECT COUNT(*) FROM project_agent_ready').fetchone(),(0,))
    def test_09_commit_or_reader_exit_loss(self):
        self.saved();actual=host.HostConnection.commit
        def lose(db):
            actual(db)
            if db._component=='handoff_publish':raise OSError('synthetic publish return loss')
        with patch.object(host.HostConnection,'commit',lose):
            self.assertEqual(self.prepare(),hand.HOLD)
        self.assertTrue(self.f.pin._failed);self.assertEqual(self.o.calls,1)
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM project_agent_ready').fetchone(),(1,))
            self.assertEqual(db.execute('SELECT COUNT(*) FROM grants').fetchone(),(0,))
    def test_10_duplicate_restart_no_adoption(self):
        self.saved();self.assert_ready()
        self.assertEqual(self.prepare(),hand.HOLD)
        with self.assertRaises(Exception):host.connect(self.f.path,must_exist=True)
        self.assertEqual(self.o.calls,1)
    def test_11_no_further_authority(self):
        self.saved()
        def nested():
            self.assertEqual(self.prepare(),hand.HOLD)
            self.assertEqual(hand.prepare_ready(self.o._binding,self.o.a),hand.HOLD)
            self.assertEqual(hand.read_ready(self.o._binding,None,self.o.a.mission_id),hand.HOLD)
            self.assertIsNone(api.read_slot(self.b,self.new_reader,self.nr,self.p,self.c))
            for component in ('metadata','handoff_claim','handoff_publish','pump_claim','pump_dispatch'):
                with self.assertRaises(Exception):host.connect(self.f.path,must_exist=True,fixture=self.f.pin,component=component)
        self.o.on_consume=nested
        self.assert_ready()

    def test_12_release_holds_no_adoption(self):
        # Preissue independent owner before loss, but never mint a replacement save.
        self.o=ReadyOwner(self)
        permitted=self.guard.permitted
        def refuse(data,extra=()):
            return False if b'INPUT_SAVED' in data else permitted(data,extra)
        with patch.object(self.guard,'permitted',refuse):
            self.denied(self.post(),503,True)
        state=bridge._BOUND[self.server]
        self.assertEqual(state.phase,'HOLD')
        self.assertTrue(self.f.pin._failed)
        self.o.p=replace(self.o.p,request=state.request,saved=state.saved)
        with patch.object(self.o,'approved_transition',side_effect=AssertionError('owner')) as spy:
            self.assertEqual(self.prepare(),hand.HOLD);spy.assert_not_called()
        self.assertEqual(self.o.calls,0)
    def test_13_phase_and_direct_reader(self):
        self.saved()
        state=self.o.p.phase
        state.lock.acquire()
        try:self.assertEqual(self.prepare(),hand.HOLD)
        finally:state.lock.release()
        entered=threading.Event();release=threading.Event();out=[]
        actual=self.store._view
        def hold(summary):
            if threading.current_thread() is reader:
                entered.set()
                if not release.wait(3):raise AssertionError('read deadline')
            return actual(summary)
        reader=threading.Thread(target=lambda:out.append(api.read_slot(self.b,self.new_reader,self.nr,self.p,self.c)))
        with patch.object(self.store,'_view',hold):
            reader.start()
            try:
                self.assertTrue(entered.wait(3))
                self.assertTrue(lane._READERS.get(self.f.pin))
                self.assertEqual(self.prepare(),hand.HOLD)
                self.assertEqual(self.o.calls,0)
            finally:release.set();reader.join(3)
            self.assertFalse(reader.is_alive())
        self.assertEqual(out,[api.InputRead(1,self.req.parameters,self.req.goal_sha256)])
        self.assert_ready()
    def test_14_consume_exception(self):
        self.saved()
        def lose():raise OSError('synthetic consume exception')
        self.o.on_consume=lose
        self.assertEqual(self.prepare(),hand.HOLD)
        self.assertTrue(self.f.pin._failed);self.assertEqual(self.o.calls,1);self.assertFalse(self.folder.exists())
    def test_15_claim_commit_loss(self):
        self.saved();actual=host.HostConnection.commit
        def lose(db):
            actual(db)
            if db._component=='handoff_claim':raise OSError('synthetic claim return loss')
        with patch.object(host.HostConnection,'commit',lose):self.assertEqual(self.prepare(),hand.HOLD)
        self.assertTrue(self.f.pin._failed);self.assertEqual(self.o.calls,1);self.assertFalse(self.folder.exists())
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM project_agent_claims').fetchone(),(1,))
            self.assertEqual(db.execute('SELECT COUNT(*) FROM project_agent_ready').fetchone(),(0,))
    def test_16_checked_exit_loss(self):
        self.saved();actual=host.read_transaction
        @contextmanager
        def lose(*args,**kw):
            with actual(*args,**kw) as db:
                yield db
                if db.execute('SELECT COUNT(*) FROM project_agent_ready').fetchone()==(1,):
                    raise OSError('synthetic checked reader exit loss')
        with patch.object(host,'read_transaction',lose):self.assertEqual(self.prepare(),hand.HOLD)
        self.assertTrue(self.f.pin._failed);self.assertEqual(self.o.calls,1)
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM project_agent_ready').fetchone(),(1,))
    def test_17_expiry_and_mixed(self):
        self.saved();old=self.o.p
        self.o.p=replace(old,expires_ns=0)
        self.assertEqual(self.prepare(),hand.HOLD)
        self.o.p=old
        self.assertFalse(self.f.pin._failed)
        setattr(self.server,'_project_mission_execution_fixture',None)
        self.assertEqual(self.prepare(),hand.HOLD)
        delattr(self.server,'_project_mission_execution_fixture')
        self.assertEqual(self.prepare(),hand.HOLD)
        self.assertEqual(self.o.calls,0);self.assertEqual(self.snap(),self.before)

class InputReadyBTests(InputReadyTests):
    diameter=32000

class InputReadySchemaTests(TestCase):
    def test_01_third_shape(self):
        v=replace(parameters(31001),points=17,qmax_l_h=4000)
        self.assertEqual(pump.parse_goal(pump.canonical_goal(v)),v)
