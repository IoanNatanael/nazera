"""Actual narrow selected Store CAS: synthetic input only, no READY/dispatch."""
from contextlib import closing,contextmanager,ExitStack
from dataclasses import replace
import hashlib
import sqlite3
import time
import uuid
from unittest.mock import patch

import project_pump_input as api
import project_mission_pump_schema as pump
import project_mission_handoff_schema as mh
import project_mission_handoff as hand
import security_state as host
import execution_authority as authority
from project_scope import Store,ScopeError
from project_native_transaction_owner import ProtectedFixtureStore
from test_project_pump_input import InputTests,Reader,parameters,raw,A,B

class Writer(api.WriteOwner):
    def __init__(self,a):
        self.a=a;self.calls=0;self.lose=False;self.on_consume=None
    def approved_save(self):return self.a
    def observe_save(self):return replace(self.a)
    def consume_save(self,a):
        self.calls+=1
        if self.on_consume:self.on_consume()
        return api.SaveSpent(a,"SPENT") if a is self.a and self.calls==1 and not self.lose else None

class CASTests(InputTests):
    def issue(self,rev=0,old=""):
        self.req=api.parse_body(raw(parameters(self.diameter),rev))
        self.b=api._bind_fixture(self.owner,self.owner.a)
        self.r=api.ReadPermit(self.b,uuid.uuid4().hex,rev,mh.digest(old),time.monotonic_ns()+40_000_000_000)
        self.reader=Reader(self.r)
        self.nr=api.ReadPermit(self.b,uuid.uuid4().hex,rev+1,self.req.goal_sha256,time.monotonic_ns()+40_000_000_000)
        self.new_reader=Reader(self.nr)
        self.s=api.SaveApproval(self.b,uuid.uuid4().hex,self.r,rev,self.r.old_sha256,self.req.goal_sha256,
            self.req.body_sha256,time.monotonic_ns()+30_000_000_000,
            hashlib.sha256(self.f.marker.read_bytes()).hexdigest(),self.snap()[0],self.nr)
        self.saver=Writer(self.s)
    def apply(self,body=None,approval=None,p=None,c=None):
        return api.save_input(self.b,self.saver,approval or self.s,self.reader,p or self.p,c or self.c,
            raw(parameters(self.diameter),self.req.expected_revision) if body is None else body,new_read_owner=self.new_reader)
    def dml(self,stack,after=None):
        seen=[];actual=host.HostConnection.execute
        def observed(db,sql,*args,**kw):
            result=actual(db,sql,*args,**kw)
            if db._fixture is self.f.pin and sql.startswith("UPDATE conversations SET draft=?,revision=revision+1"):
                seen.append(sql)
                if after:after()
            return result
        stack.enter_context(patch.object(host.HostConnection,'execute',observed))
        return seen
    def positive(self,rev=0,old=""):
        self.issue(rev,old);before=self.snap()
        inventory=tuple(sorted(x.name for x in self.f.workspace.iterdir()))
        db_inode=self.f.path.stat().st_ino
        prior=api.read_slot(self.b,self.reader,self.r,self.p,self.c)
        self.assertEqual((prior.revision,prior.draft_sha256),(rev,mh.digest(old)))
        with ExitStack() as st:
            seen=self.dml(st)
            writer=st.enter_context(patch.object(self.store,'save_draft',wraps=self.store.save_draft))
            outcome=self.apply()
            self.assertEqual(outcome,api.InputSaved(rev+1,self.req.goal_sha256))
            self.assertEqual(len(seen),1);self.assertEqual(writer.call_count,1)
            self.assertEqual(self.apply(),api.HOLD)
            self.assertEqual(writer.call_count,1);self.assertEqual(len(seen),1)
        self.assertEqual(self.saver.calls,1)
        self.assertIsNone(api.read_slot(self.b,self.reader,self.r,self.p,self.c))
        self.assertEqual(api.read_slot(self.b,self.new_reader,self.nr,self.p,self.c),
                         api.InputRead(rev+1,self.req.parameters,self.req.goal_sha256))
        after=self.snap();self.assertEqual(before[0].ledger_sha256,after[0].ledger_sha256)
        self.assertNotEqual(before[0].metadata_sha256,after[0].metadata_sha256)
        self.assertEqual(before[2],after[2]);self.assertEqual(after[2][1:],((),(),(),(),(),()))
        self.assertEqual(before[1][0],after[1][0]);self.assertEqual(before[1][2],after[1][2])
        oldrows={r[0]:r for r in before[1][1]};newrows={r[0]:r for r in after[1][1]}
        oldrow=oldrows.pop(self.c);newrow=newrows.pop(self.c);self.assertEqual(oldrows,newrows)
        self.assertEqual(newrow,(*oldrow[:4],rev+1,self.req.goal))
        self.assertFalse(hasattr(self.f.pin,'_pump_binding'))
        self.assertNotIn(self.f.pin,api._ACTIVE)
        self.assertEqual(self.req.goal_sha256,A if self.diameter==25000 else B)
        self.assertEqual(self.store._conn,None)
        self.assertEqual(inventory,tuple(sorted(x.name for x in self.f.workspace.iterdir())))
        self.assertEqual(db_inode,self.f.path.stat().st_ino)
        print("ACTUAL_INPUT_CAS",self.diameter,rev,rev+1,self.req.goal_sha256,after[0])
    def test_c01_actual_cas(self):self.positive()
    def test_c02_prior_confirmed_pump(self):
        old=pump.canonical_goal(parameters(31000))
        self.assertEqual(self.store.save_draft(self.p,self.c,0,old).revision,1)
        self.positive(1,old)
    def test_c03_generic_metadata_and_orphan_deny(self):
        self.issue();before=self.snapshot()
        alternate=ProtectedFixtureStore(self.f.pin,self.roots,(self.exclusion,))
        for which in (self.store,alternate):
            for fn,args in ((which.save_draft,(self.p,self.c,0,"arbitrary")),(which.append_message,(self.p,self.c,0,"arbitrary")),(which.create_conversation,(self.p,"New")),(which.create_project,("New","p2"))):
                with self.assertRaises(ScopeError):fn(*args)
        delattr(self.server,api.ATTR);delattr(self.server,api.READ_ATTR)
        with self.assertRaises(ScopeError):alternate.save_draft(self.p,self.c,0,"arbitrary")
        self.assertTrue(hand.pump_input_isolated(self.server))
        self.assertEqual(self.apply(),api.HOLD)
        self.assertEqual(self.saver.calls,0);self.assertEqual(before,self.snapshot())
    def test_c04_same_revision_drift_at_actual_writer(self):
        self.issue();before=self.snapshot();actual=self.store._view;observed=[]
        def drift(summary):
            view=actual(summary)
            if self.store._conn._component=="metadata":
                observed.append((view.revision,view.draft))
                # Negative observation only, no raw mutation or committed drift.
                return replace(view,draft="unconfirmed synthetic")
            return view
        with ExitStack() as st:
            seen=self.dml(st)
            st.enter_context(patch.object(self.store,'_view',side_effect=drift))
            writer=st.enter_context(patch.object(self.store,'save_draft',wraps=self.store.save_draft))
            self.assertEqual(self.apply(),api.CONFLICT)
            self.assertEqual(observed,[(0,"")]);self.assertEqual(seen,[]);self.assertEqual(writer.call_count,1)
            self.assertEqual(self.apply(),api.HOLD);self.assertEqual(writer.call_count,1)
        self.assertEqual(self.saver.calls,1);self.assertFalse(self.f.pin._failed);self.assertEqual(before,self.snapshot())
    def test_c05_foreign_invalid_wrong_approval(self):
        self.issue();before=self.snapshot()
        with patch.object(self.saver,'approved_save',side_effect=AssertionError('owner')) as port,patch.object(self.store,'save_draft',side_effect=AssertionError('writer')) as writer:
            self.assertEqual(self.apply(p=self.q),api.HOLD);self.assertEqual(self.apply(body=b'{}'),api.HOLD)
            self.assertEqual(self.apply(approval=replace(self.s,body_sha256='0'*64)),api.HOLD)
            port.assert_not_called();writer.assert_not_called()
        self.assertEqual(self.saver.calls,0);self.assertEqual(before,self.snapshot())
    def test_c06_lost_consumption(self):
        self.issue();before=self.snapshot();self.saver.lose=True
        with patch.object(self.store,'save_draft',side_effect=AssertionError('writer')) as writer:
            self.assertEqual(self.apply(),api.UNCERTAIN);self.assertEqual(self.apply(),api.HOLD)
            writer.assert_not_called()
        self.assertEqual(self.saver.calls,1);self.assertTrue(self.f.pin._failed)
        self.assertEqual(self.f.path.read_bytes(),before[1]);self.assertEqual(self.f.marker.read_bytes(),before[2])
    def test_c07_stop_before_write(self):
        self.issue();before=self.snapshot();self.saver.on_consume=authority._STOP.set
        with patch.object(self.store,'save_draft',side_effect=AssertionError('writer')) as writer:
            self.assertIn(self.apply(),(api.HOLD,api.UNCERTAIN));writer.assert_not_called()
        self.assertEqual(self.saver.calls,1);self.assertEqual(self.apply(),api.HOLD)
        self.assertEqual(self.f.path.read_bytes(),before[1]);self.assertEqual(self.f.marker.read_bytes(),before[2])
    def test_c08_owner_drift_after_dml(self):
        self.issue();before=self.snapshot()
        with ExitStack() as st:
            seen=self.dml(st,lambda:setattr(self.saver,'a',replace(self.s)))
            self.assertEqual(self.apply(),api.UNCERTAIN);self.assertEqual(len(seen),1)
        self.assertTrue(self.f.pin._failed);self.assertEqual(self.saver.calls,1);self.assertEqual(self.apply(),api.HOLD)
        self.assertEqual(self.f.path.read_bytes(),before[1]);self.assertEqual(self.f.marker.read_bytes(),before[2])
    def committed_evidence(self):
        with closing(sqlite3.connect(self.f.path.as_uri()+"?mode=ro",uri=True)) as db:
            self.assertEqual(db.execute("SELECT revision,draft FROM conversations WHERE project_id=? AND id=?",(self.p,self.c)).fetchone(),(self.req.expected_revision+1,self.req.goal))
            for table in ('missions','agent_missions','project_agent_ready','project_agent_claims','grants','execution_activity','executions'):
                self.assertEqual(db.execute("SELECT count(*) FROM "+table).fetchone(),(0,))
    def test_c09_commit_return_loss(self):
        self.issue();before=self.snapshot();actual=host.HostConnection.commit;observed=[]
        def lose(db):
            actual(db)
            if db._fixture is self.f.pin and db._component=="metadata":
                observed.append(1);raise OSError("synthetic commit return loss")
        with patch.object(host.HostConnection,'commit',lose):
            self.assertEqual(self.apply(),api.UNCERTAIN)
        self.assertEqual(observed,[1]);self.assertTrue(self.f.pin._failed)
        self.assertEqual(self.apply(),api.HOLD);self.assertEqual(self.saver.calls,1)
        self.assertNotEqual(self.f.marker.read_bytes(),before[2]);self.committed_evidence()
    def test_c10_positive_checked_readback_exit_loss(self):
        self.issue();actual=host.read_transaction;observed=[]
        @contextmanager
        def lose(*args,**kw):
            with actual(*args,**kw) as db:
                yield db
                if kw.get("fixture") is self.f.pin and kw.get("reference") is None and self.saver.calls==1:
                    if db.execute("SELECT revision FROM conversations WHERE project_id=? AND id=?",(self.p,self.c)).fetchone()==(1,):
                        observed.append(1);raise OSError("synthetic checked readback loss")
        with patch.object(host,'read_transaction',lose):
            self.assertEqual(self.apply(),api.UNCERTAIN)
        self.assertEqual(observed,[1]);self.assertTrue(self.f.pin._failed)
        self.assertEqual(self.apply(),api.HOLD);self.assertEqual(self.saver.calls,1);self.committed_evidence()

    def test_c11_stale_and_wrong_post_permit(self):
        self.issue();before=self.snapshot()
        with patch.object(self.store,'save_draft',side_effect=AssertionError('writer')) as w:
            wrong=replace(self.nr,old_sha256='0'*64)
            self.new_reader.p=wrong
            self.assertEqual(self.apply(),api.HOLD)
            self.new_reader.p=self.nr
            wrong=replace(self.s,anchor_sha256='0'*64);self.saver.a=wrong
            self.assertEqual(self.apply(approval=wrong),api.CONFLICT)
            w.assert_not_called()
        self.assertEqual(before,self.snapshot());self.assertEqual(self.saver.calls,0)
    def test_c12_nonpump_refusal(self):
        self.store.save_draft(self.p,self.c,0,'unrelated local goal')
        self.issue(1,'unrelated local goal');before=self.snapshot()
        with patch.object(self.store,'save_draft',side_effect=AssertionError('writer')) as w:
            self.assertEqual(self.apply(),api.CONFLICT);w.assert_not_called()
        self.assertEqual(self.saver.calls,0);self.assertEqual(before,self.snapshot())
    def test_c13_unbound_writer_prevents_registration(self):
        before=self.snapshot()
        # Real existing checked writer held, no DML or new input permission.
        with self.store._transaction(write=True):
            with self.assertRaises(ScopeError):api._bind_fixture(self.owner,self.owner.a)
        self.assertEqual(before,self.snapshot())
        self.assertNotIn(self.f.pin,api._UNBOUND_WRITES)
        self.assertNotIn(self.f.pin,api._PINS)
        self.assertFalse(hand.pump_input_isolated(self.server))

class CASBTests(CASTests):
    diameter=32000
