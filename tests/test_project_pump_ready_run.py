"""Fresh input-to-READY prerequisite oracles; never adopt a prior fixture."""
from contextlib import ExitStack
from dataclasses import replace
import hashlib
import time
import uuid
from contextlib import contextmanager
from unittest.mock import patch

import project_pump_input as api
import project_pump_ready_run as run_lane
import project_pump_input_http as http
import project_pump_input_ready as ready
import project_mission_handoff as hand
import project_mission_handoff_schema as mh
import project_mission_execution as execution
import project_mission_pump_schema as pump
import pump_delivery_fixture as recipe
import security_state as host
from test_project_pump_input_ready import InputReadyTests
from test_selected_pump_delivery import ClaimOwner,RunOwner


class ReadOwner(run_lane.ReadyRunReadOwner):
    def __init__(self,a):self.a=a
    def approved_ready_read(self):return self.a
    def observe_ready_read(self):return replace(self.a)

class EnvelopeOwner(run_lane.ReadyRunOwner):
    def __init__(self,a):self.a=a;self.calls=0;self.on_observe=None
    def approved_run(self):return self.a.run
    def observe_run(self):return replace(self.a.run)
    def consume_run(self,a):self.calls+=1;raise AssertionError('No run consume permitted')
    def approved_ready_run(self):return self.a
    def observe_ready_run(self):
        if self.on_observe:self.on_observe()
        return replace(self.a)

class ReadyRunTests(InputReadyTests):
    def fresh_ready(self):
        self.saved()
        r=self.prepare()
        self.assertEqual(r,hand.Receipt('READY',mission_id=self.o.a.mission_id,
                                      project_id=self.p,conversation_id=self.c,saved_revision=1))
        self.assertEqual(self.o.p.phase.phase,'READY_ONLY')
        self.ctx=ready.context_for(self.o._binding)
        self.assertFalse(self.ctx.active)
        self.assertFalse(self.ctx.invalid)
        self.baseline=self.snap()
        self.anchor=self.f.marker.read_bytes()
        self.mission=self.folder/'mission.md'
        self.file_id=self.mission.stat().st_ino
        return r

    def approvals(self):
        pair,_,state=self.baseline
        c=self.ctx.ready_proof.claim;a=self.ctx.ready_proof.association
        self.assertEqual((c.row(),a.row()),(state[1][0],state[4][0]))
        expires=self.o.p.expires_ns-100_000_000
        permit=hand.ReadPermit(self.o.a.goal,c,self.o.a.parent_identity,
                               self.o.a.workspace_exclusion,self.o.a.session,expires)
        ca=execution.PumpPublicationClaimApproval(self.o._binding,c,a,permit,uuid.uuid4().hex,
              self.o.a.session,expires,pair,hashlib.sha256(self.anchor).hexdigest(),
              pump.IDENTITY,pump.INPUT_PINS,'')
        self.x=ClaimOwner(ca)
        provisional=execution.PumpPublicationClaimBinding(self.x,ca)
        ra=execution.PumpRunApproval(provisional,uuid.uuid4().hex,expires,recipe.PINS,recipe.source_identities())
        self.ca=replace(ca,run_sha256=execution.pump_run_digest(ra));self.x.a=self.ca
        self.eb=execution.PumpPublicationClaimBinding(self.x,self.ca)
        self.ra=replace(ra,binding=self.eb);self.ro=RunOwner(self.ra)
        self.assertEqual(execution.pump_run_digest(self.ra),self.ca.run_sha256)

    def no_old_read_io(self,p,c,*,foreign=False):
        with ExitStack() as st:
            spies=[st.enter_context(patch.object(obj,name,side_effect=AssertionError(name)))
                   for obj,name in ((self.owner,'approved_slot'),(self.new_reader,'approved_read'),
                                    (self.store,'_scope'),(self.store,'_view'),
                                    (host,'read_transaction'),(host,'connect'))]
            if foreign:
                spies.append(st.enter_context(patch.object(ready,'observe_retired',side_effect=AssertionError('observer'))))
            self.assertIsNone(api.read_slot(self.b,self.new_reader,self.nr,p,c))
            for spy in spies:spy.assert_not_called()

    def assert_no_effect(self):
        self.assertEqual((self.saver.calls,self.o.calls,self.ro.calls,self.x.calls),(1,1,0,0))
        self.assertEqual(self.snap(),self.baseline)
        self.assertEqual(self.f.marker.read_bytes(),self.anchor)
        self.assertEqual(self.mission.stat().st_ino,self.file_id)
        self.assertEqual(self.mission.read_bytes(),self.req.goal.encode('ascii'))
        self.assertFalse((self.folder/'steps').exists())
        self.assertNotIn(self.f.pin,execution._SPENT)
        self.assertNotIn(self.f.pin,execution._RUN_SPENT)

    def test_01_f01_removed_marker_then_restore(self):
        self.fresh_ready();self.envelope()
        original=getattr(self.server,api.ATTR);delattr(self.server,api.ATTR)
        self.no_old_read_io(self.p,self.c)
        self.assertTrue(self.ctx.invalid);self.assertIn(self.server,api._BLOCKED)
        setattr(self.server,api.ATTR,original)
        with patch.object(self.runner,'approved_ready_run',side_effect=AssertionError('owner')) as own,patch.object(host,'read_transaction',side_effect=AssertionError('read')) as rd:
            self.assertEqual(self.verify_preflight(),execution.HOLD)
            own.assert_not_called();rd.assert_not_called()
        self.assertNotIn(self.f.pin,run_lane._PREFLIGHT)
        self.assertEqual(execution.run_pump(self.ro,self.ra),execution.HOLD)
        self.assertEqual(execution._claim_selected(self.eb,self.ca),execution.HOLD)
        self.assert_no_effect()

    def test_02_f01_replaced_marker_and_foreign(self):
        self.fresh_ready();self.envelope()
        self.no_old_read_io(self.q,self.c,foreign=True)
        self.assertFalse(self.ctx.invalid);self.assertNotIn(self.server,api._BLOCKED)
        self.no_old_read_io(self.p,self.c)
        self.assertFalse(self.ctx.invalid);self.assertNotIn(self.server,api._BLOCKED)
        original=getattr(self.server,http.READ_ATTR);setattr(self.server,http.READ_ATTR,object())
        self.no_old_read_io(self.p,self.c)
        self.assertTrue(self.ctx.invalid);self.assertIn(self.server,api._BLOCKED)
        setattr(self.server,http.READ_ATTR,original)
        with patch.object(self.runner,'approved_ready_run',side_effect=AssertionError('owner')) as own,patch.object(host,'read_transaction',side_effect=AssertionError('read')) as rd:
            self.assertEqual(self.verify_preflight(),execution.HOLD)
            own.assert_not_called();rd.assert_not_called()
        self.assertNotIn(self.f.pin,run_lane._PREFLIGHT)
        self.assertEqual(execution.run_pump(self.ro,self.ra),execution.HOLD)
        self.assert_no_effect()

    def envelope(self):
        self.approvals()
        x=self.ctx.ready_proof
        self.assertIs(x.context,self.ctx)
        self.assertEqual((x.pair,x.raw),(self.baseline[0],self.anchor))
        self.assertEqual(x.receipt.mission_id,self.o.a.mission_id)
        read=run_lane.ReadyRunReadPermit(x,self.ca.permit,uuid.uuid4().hex,self.ca.permit.expires_ns)
        reader=ReadOwner(read)
        p=run_lane.ReadyRunPermit(x,self.eb,self.ra,reader,read,uuid.uuid4().hex,read.expires_ns,'')
        self.ppermit=replace(p,scope_sha256=run_lane.scope_digest(p))
        self.runner=EnvelopeOwner(self.ppermit)

    def verify_preflight(self):
        return run_lane.verify_ready_preflight(self.runner,self.ppermit,self.p,self.c,self.o.a.mission_id)

    def test_03_verified_preflight_only(self):
        self.fresh_ready();self.envelope()
        before=self.f.path.read_bytes()
        with patch.object(recipe,'verify_pure',side_effect=AssertionError('producer')) as producer:
            answer=self.verify_preflight()
        self.assertEqual(answer,run_lane.HOLD)
        producer.assert_not_called()
        record=run_lane._PREFLIGHT[self.f.pin]
        self.assertTrue(record.checked);self.assertEqual(record.phase,'RUN_HOLD')
        self.assertTrue(record.ticket.host_closed);self.assertTrue(record.ticket.store_closed)
        self.assertNotIn(self.f.pin,run_lane._READS)
        self.assertEqual((self.runner.calls,self.x.calls,self.o.calls,self.saver.calls),(0,0,1,1))
        self.assertEqual(self.f.path.read_bytes(),before)
        self.assertEqual(self.f.marker.read_bytes(),self.anchor)
        self.assertEqual(self.mission.stat().st_ino,self.file_id)
        self.assertEqual(self.mission.read_bytes(),self.req.goal.encode('ascii'))
        self.assertFalse((self.folder/'steps').exists())
        self.assertNotIn(self.f.pin,execution._SPENT)
        self.assertNotIn(self.f.pin,execution._RUN_SPENT)
        self.assertNotIn(self.f.pin,execution._RUNS)
        self.assertNotIn(self.f.pin,execution._PUMP_PENDING)
        self.assertFalse(hasattr(self.server,execution._ATTR))
        self.assertFalse(self.ctx.active)
        self.assertEqual(self.o.p.phase.phase,'READY_ONLY')
        with self.assertRaises(Exception):
            with host.read_transaction(self.f.path,fixture=self.f.pin):pass
        with self.assertRaises(Exception):
            with self.store._transaction():pass
        self.assertEqual(self.verify_preflight(),execution.HOLD)
        self.assertEqual(execution.run_pump(self.runner,self.ra),execution.HOLD)
        print('PREFLIGHT_CHECKED',self.diameter,self.req.goal_sha256,self.ctx.ready_proof.pair,'ZERO_CONSUMES ZERO_DISPATCH')

    def test_04_foreign_and_frozen_proof(self):
        self.fresh_ready();self.envelope()
        with patch.object(self.runner,'approved_ready_run',side_effect=AssertionError('owner')) as own,patch.object(host,'read_transaction',side_effect=AssertionError('read')) as rd:
            self.assertEqual(run_lane.verify_ready_preflight(self.runner,self.ppermit,self.q,self.c,self.o.a.mission_id),execution.HOLD)
            p=replace(self.ppermit,proof=replace(self.ppermit.proof))
            self.assertEqual(run_lane.verify_ready_preflight(self.runner,p,self.p,self.c,self.o.a.mission_id),execution.HOLD)
            own.assert_not_called();rd.assert_not_called()
        self.assertNotIn(self.f.pin,run_lane._PREFLIGHT)
        self.assert_no_effect()

    def test_05_active_raw_reader_no_cutover(self):
        self.fresh_ready();self.envelope()
        with host.read_transaction(self.f.path,fixture=self.f.pin):
            self.assertTrue(run_lane._READS[self.f.pin])
            with patch.object(self.runner,'approved_ready_run',side_effect=AssertionError('owner')) as own:
                self.assertEqual(self.verify_preflight(),execution.HOLD)
                own.assert_not_called()
            self.assertNotIn(self.f.pin,run_lane._PREFLIGHT)
        self.assertNotIn(self.f.pin,run_lane._READS)
        self.assertEqual(self.verify_preflight(),run_lane.HOLD)

    def test_06_store_lease_exit_reservation(self):
        self.fresh_ready();self.envelope()
        actual=self.store._lease.check
        checks=0
        def observe():
            nonlocal checks
            checks+=1
            if checks==2:
                # The host reader already closed but Store lease exit is
                # still being checked. Admission cannot slip through.
                self.assertTrue(run_lane._READS[self.f.pin])
                self.assertEqual(self.verify_preflight(),execution.HOLD)
                self.assertNotIn(self.f.pin,run_lane._PREFLIGHT)
            actual()
        with patch.object(self.store._lease,'check',observe):
            with self.store._transaction():pass
        self.assertNotIn(self.f.pin,run_lane._READS)
        self.assertEqual(self.verify_preflight(),run_lane.HOLD)

    def test_07_nested_owner_and_raw_ticket(self):
        self.fresh_ready();self.envelope()
        def nested():
            self.assertEqual(self.verify_preflight(),execution.HOLD)
            self.assertEqual(execution.run_pump(self.runner,self.ra),execution.HOLD)
            self.assertEqual(execution._claim_selected(self.eb,self.ca),execution.HOLD)
            with self.assertRaises(Exception):
                with host.read_transaction(self.f.path,fixture=self.f.pin,
                        reference=self.baseline[0],require_reference=True):pass
            with self.assertRaises(Exception):
                host.connect(self.f.path,fixture=self.f.pin,component='pump_claim')
            self.assertIsNone(api.read_slot(self.b,self.new_reader,self.nr,self.p,self.c))
        self.runner.on_observe=nested
        self.assertEqual(self.verify_preflight(),run_lane.HOLD)
        self.assertTrue(run_lane._PREFLIGHT[self.f.pin].checked)
        self.assertEqual((self.runner.calls,self.x.calls),(0,0))

    def test_08_checked_reader_exit_loss(self):
        self.fresh_ready();self.envelope()
        before=self.f.path.read_bytes()
        real=host.read_transaction
        @contextmanager
        def fail(*a,**kw):
            with real(*a,**kw) as db:yield db
            if kw.get('_pump_ready_reader') is not None:raise OSError('synthetic checked reader exit loss')
        with patch.object(host,'read_transaction',fail):
            self.assertEqual(self.verify_preflight(),execution.HOLD)
        rr=run_lane._PREFLIGHT[self.f.pin]
        self.assertFalse(rr.checked);self.assertEqual(rr.phase,'RUN_HOLD')
        self.assertTrue(rr.ticket.host_closed);self.assertFalse(rr.ticket.store_closed)
        self.assertTrue(run_lane._READS[self.f.pin])
        self.assertEqual(self.verify_preflight(),execution.HOLD)
        self.assertEqual(self.f.path.read_bytes(),before)
        self.assertEqual(self.f.marker.read_bytes(),self.anchor)
        self.assertEqual((self.runner.calls,self.x.calls),(0,0))

    def test_09_ready_extra_inventory(self):
        self.fresh_ready();self.envelope()
        extra=self.folder/'unexpected.txt';extra.write_text('synthetic sentinel')
        self.assertEqual(self.verify_preflight(),execution.HOLD)
        self.assertEqual(extra.read_text(),'synthetic sentinel')
        self.assertFalse(run_lane._PREFLIGHT[self.f.pin].checked)
        self.assertEqual((self.runner.calls,self.x.calls),(0,0))
        self.assertEqual(self.f.marker.read_bytes(),self.anchor)

    def test_10_stop_before_preflight(self):
        import execution_authority as authority
        self.fresh_ready();self.envelope()
        authority._STOP.set()
        with patch.object(self.runner,'approved_ready_run',side_effect=AssertionError('owner')) as own,patch.object(host,'read_transaction',side_effect=AssertionError('read')) as rd:
            self.assertEqual(self.verify_preflight(),execution.HOLD)
            own.assert_not_called();rd.assert_not_called()
        self.assertNotIn(self.f.pin,run_lane._PREFLIGHT)
        self.assertEqual((self.runner.calls,self.x.calls),(0,0))
        self.assertEqual(self.f.marker.read_bytes(),self.anchor)


class ReadyRunBTests(ReadyRunTests):
    diameter=32000
