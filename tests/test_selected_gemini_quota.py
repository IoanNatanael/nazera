"""Actual selected PUBLIC Gemini prewire quota binding, no model or wire."""
import hashlib,json,sys,time,unittest,uuid,sqlite3
from pathlib import Path
from dataclasses import replace
from contextlib import closing
from unittest.mock import patch
import project_mission_execution as execution
import project_mission_gemini_turn_schema as schema
import project_mission_handoff_schema as mh
import scoped_cloud_budget as quota
import security_state as host
import security_control as sc
import execution_authority as authority
import storage_paths
import test_project_mission_gemini_turn as base
from test_scoped_cloud_budget import Owner as QuotaOwner

class RunOwner(execution.GeminiRunOwner):
    def __init__(self,t,a,wrong_eid=False):
        self.t=t;self.a=a;self.calls=0;self.scope=None;self.wrong_eid=wrong_eid
    def approved_run(self):return self.a
    def observe_run(self):return replace(self.a)
    def consume_run(self,a):
        self.calls+=1
        return execution.GeminiRunSpent(a) if a is self.a and self.calls==1 else None
    def issue_scope(self,ctx):
        # Independent actual post-EID observation. No studio lock is carried
        # through quota inspection. The owner approves only its exact fixture.
        t=self.t;p=t.a.proof
        with host.read_transaction(t.f.path,fixture=t.f.pin) as db:
            assert db._before==ctx.studio_pair and hashlib.sha256(t.f.marker.read_bytes()).hexdigest()==ctx.studio_anchor_sha256
            row=db.execute('SELECT id,mission,action,destination,calls,tokens,state,effect_binding,quota_receipt,transport_started FROM executions').fetchone()
            assert row[:7]==(ctx.execution_id,ctx.mission_id,'director',t.a.route,1,32768,'started')
            assert row[7] is not None and row[8:]==(None,0)
        with host.read_transaction(t.qpath) as read:
            assert read.execute('SELECT count(*) FROM calls').fetchone()==(0,)
            assert hashlib.sha256(host._anchor_bytes(t.qpath)).hexdigest()==ctx.quota_anchor_sha256
        intent=quota.Intent(ctx.project_id,ctx.mission_id,uuid.uuid4().hex if self.wrong_eid else ctx.execution_id,
             p.shared_id,1,32768,ctx.project_limit,p.account,p.route,p.input_upper,p.total_upper)
        a=quota.Approval(quota.SCOPE,ctx.generation,execution.gemini_scope_digest(ctx),ctx.quota_identity,p.as_of,p.expires,(intent,))
        self.scope=execution.GeminiScopeApproval(ctx,quota.Binding(QuotaOwner(a),a))
        return self.scope
    def approved_scope(self):return self.scope
    def observe_scope(self):return replace(self.scope)

class SelectedGeminiQuotaTests(unittest.TestCase):
    REAL_QUOTA_MODULES=True
    setUp=base.GeminiClaimTests.setUp
    snap=base.GeminiClaimTests.snap
    wire=base.GeminiClaimTests.wire
    response=base.GeminiClaimTests.response
    get=base.GeminiClaimTests.get

    def prepare_run(self,*,wrong_prompt=False,wrong_eid=False,context=1800):
        r=base.GeminiClaimTests.prepared(self,bind=False)
        # Actual legacy DDL bootstrap only, with no reservations.
        with patch.object(storage_paths,'workspace_data',return_value=self.f.workspace):
            with self.ae.tools.quotas.connection() as db:
                self.assertEqual(db.execute('SELECT count(*) FROM calls').fetchone(),(0,))
        self.qpath=self.f.workspace/'quota.sqlite'
        def pin(path):
            st=path.lstat();return st.st_dev,st.st_ino,st.st_uid
        qi=quota.Identity(str(self.f.workspace),str(self.qpath),pin(self.f.workspace),pin(self.qpath))
        state=self.snap()[2];m=json.loads(state[2][0][1]);m['used'].update(steps=1,cloud=1)
        prompt=schema.prompt(m)
        tmp=execution.GeminiRunApproval(execution.GeminiTurnBinding(self.x,self.a),uuid.uuid4().hex,
            time.monotonic_ns()+60_000_000_000,'1'*64 if wrong_prompt else mh.digest(prompt),context,64,
            qi,hashlib.sha256(host._anchor_bytes(self.qpath)).hexdigest())
        self.a=replace(self.a,run_sha256=execution.gemini_run_digest(tmp));self.x.a=self.a
        self.eb=execution.bind_gemini_turn(self.x,self.a)
        self.ra=replace(tmp,binding=self.eb);self.ro=RunOwner(self,self.ra,wrong_eid)
        return r

    def run_bridge(self):
        exceptions=[]
        def trace(frame,event,arg):
            if event=='exception' and arg[0] is not GeneratorExit and frame.f_code.co_filename.endswith(('project_mission_execution.py','security_state.py','project_mission_gemini_turn_schema.py','autonomous_engine.py','execution_authority.py','scoped_cloud_budget.py','adaptive_resource_budget.py','hybrid_director.py')):
                et,ev,_=arg;exceptions.append((frame.f_code.co_name,frame.f_lineno,et.__name__,str(ev)[:100]))
            return trace
        old=sys.gettrace();sys.settrace(trace)
        try:r=execution.run_gemini_prewire(self.ro,self.ra)
        finally:sys.settrace(old)
        print('ACTUAL wrapper',r,'exceptions',exceptions[-12:],flush=True)
        return r

    def rows(self):
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            ledger=db.execute('SELECT id,action,destination,calls,tokens,state,quota_receipt,transport_started FROM executions').fetchall()
        with host.read_transaction(self.qpath) as db:
            calls=db.execute('SELECT id,model,tokens,mission FROM calls').fetchall()
            links=db.execute('SELECT execution_id,ledger,row_id FROM quota_execution_links').fetchall()
        return ledger,calls,links

    def test_01_actual_quota_bound(self):
        r=self.prepare_run();before=self.snap()
        old=authority.record_gemini_prewire_quota
        # Actual transport scope must still deny even while the exact receipt exists.
        def checked(run,eid):
            old(run,eid)
            with self.assertRaises(sc.SecurityDenied):
                with authority.scope(run.mid,eid,'director',self.a.route,180,args={'prompt':run.prompt,'structured':True},_run=run):pass
        with patch.object(authority,'record_gemini_prewire_quota',checked):
            receipt=self.run_bridge()
        self.assertEqual((receipt.status,receipt.execution,receipt.mission_id,receipt.operational_authority),('QUOTA_BOUND','HOLD_NO_TRANSPORT',r.mission_id,False))
        ledger,calls,links=self.rows()
        self.assertEqual(len(ledger),1);eid,_,_,_,_,_,ref,_=ledger[0]
        self.assertEqual(ledger[0][1:6],('director',self.a.route,1,32768,'started'))
        self.assertEqual(ledger[0][-1],0);self.assertTrue(ref.startswith('selected_scope_v1:'))
        self.assertEqual(calls,[(1,self.a.model,1800,r.mission_id)])
        self.assertEqual(len(links),1);self.assertEqual((links[0][0],links[0][2]),(eid,1))
        tag=json.loads(links[0][1].split(':',1)[1]);self.assertEqual((tag['project'],tag['mission'],tag['execution'],tag['input_upper'],tag['total_upper']),(self.p,r.mission_id,eid,1800,5896))
        self.assertEqual(quota.verify_reservation(self.ro.scope.binding,eid,1).reference,ref)
        self.assertIsNone(quota.verify_reservation(self.ro.scope.binding,eid,2))
        self.assertIsNone(quota.verify_reservation(self.ro.scope.binding,uuid.uuid4().hex,1))
        with patch.object(storage_paths,'workspace_data',return_value=self.f.workspace):
            self.assertFalse(self.ae.tools.quotas.reservation_matches(eid,self.a.model,1))
            with self.assertRaises(sc.SecurityDenied):authority.begin_transport()
        after=self.snap();self.assertEqual(before[1],after[1]);self.assertEqual(before[2][4],after[2][4])
        self.assertEqual((self.folder/'mission.md').read_bytes(),base.GEMINI_TURN_GOAL.encode())
        self.assertFalse((self.folder/'steps').exists())
        self.assertNotEqual(execution.run_gemini_prewire(self.ro,self.ra).status,'QUOTA_BOUND')
        self.assertEqual(self.ro.calls,1);self.assertEqual(self.rows(),(ledger,calls,links));self.assertEqual(self.snap(),after)
        print('ACTUAL',eid,'studio',after[0],'quota',hashlib.sha256(host._anchor_bytes(self.qpath)).hexdigest(),'tag bounds',tag['input_upper'],tag['total_upper'])

    def test_02_wrong_prompt(self):
        self.prepare_run(wrong_prompt=True);self.assertEqual(self.run_bridge(),execution.UNCERTAIN)
        self.assertEqual(self.rows(),([],[],[]))

    def test_03_wrong_scope_eid(self):
        self.prepare_run(wrong_eid=True);self.assertEqual(self.run_bridge(),execution.UNCERTAIN)
        ledger,calls,links=self.rows();self.assertEqual(len(ledger),1)
        self.assertEqual(ledger[0][-2:],(None,0));self.assertEqual((calls,links),([],[]))

    def test_04_loss_after_quota(self):
        self.prepare_run()
        with patch.object(authority,'record_gemini_prewire_quota',side_effect=OSError('synthetic receipt boundary loss')):
            self.assertEqual(self.run_bridge(),execution.UNCERTAIN)
        ledger,calls,links=self.rows();self.assertEqual(ledger[0][-2:],(None,0));self.assertEqual((len(calls),len(links)),(1,1))
        self.assertNotEqual(execution.run_gemini_prewire(self.ro,self.ra).status,'QUOTA_BOUND');self.assertEqual(self.rows(),(ledger,calls,links))

    def test_05_stop_after_quota(self):
        self.prepare_run()
        actual=quota.reserve
        def stop(*args,**kwargs):
            result=actual(*args,**kwargs);authority.request_emergency_stop();return result
        with patch.object(quota,'reserve',stop):self.assertEqual(self.run_bridge(),execution.UNCERTAIN)
        ledger,calls,links=self.rows();self.assertEqual(ledger[0][-2:],(None,0));self.assertEqual((len(calls),len(links)),(1,1))

    def test_06_context_bound(self):
        self.prepare_run(context=1);self.assertEqual(self.run_bridge(),execution.UNCERTAIN)
        self.assertEqual(self.rows(),([],[],[]))

    def test_07_tamper_quota_anchor(self):
        self.prepare_run()
        actual=quota.reserve
        def tamper(*args,**kwargs):
            result=actual(*args,**kwargs)
            with closing(sqlite3.connect(self.qpath)) as db,db:db.execute('UPDATE calls SET tokens=tokens+1')
            return result
        with patch.object(quota,'reserve',tamper):self.assertEqual(self.run_bridge(),execution.UNCERTAIN)
        with self.assertRaises(sc.SecurityDenied):
            with host.read_transaction(self.qpath):pass
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            self.assertEqual(db.execute('SELECT quota_receipt,transport_started FROM executions').fetchall(),[(None,0)])

    def test_08_wrong_receipt_after_reserve(self):
        self.prepare_run()
        actual=quota.verify_reservation
        def wrong(*args,**kwargs):
            witness=actual(*args,**kwargs)
            return replace(witness,reference='selected_scope_v1:'+'0'*64) if witness is not None else None
        with patch.object(quota,'verify_reservation',wrong):
            self.assertEqual(self.run_bridge(),execution.UNCERTAIN)
        ledger,calls,links=self.rows()
        self.assertEqual(ledger[0][-2:],(None,0))
        self.assertEqual((len(calls),len(links)),(1,1))
