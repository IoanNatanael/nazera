"""Actual Gate A owner, fresh same protected DB and actual shared engine claim."""
from contextlib import closing, ExitStack
from dataclasses import replace
import hashlib,json,os,sqlite3,sys,tempfile,time,unittest
from pathlib import Path
from types import ModuleType,SimpleNamespace
from unittest.mock import patch
import security_state as host
import security_control as sc
import profile_guard
import execution_authority as authority
import storage_paths,stop_signal
from project_scope_adapter import LEGACY_TABLES
from project_native_transaction_owner import ProtectedFixtureStore
import project_mission_handoff as hand
import project_mission_handoff_schema as mh
import project_mission_execution as execution
import project_mission_execution_schema as schema
import project_goal_preflight as goal
import project_read_only_http as read_http
import project_fixture_draft_http as draft_http
from test_project_metadata_integrity import Fixture,ApprovalOwner,reference_v1
from project_scope_adapter import PROJECT_CATALOG
from project_scope import ScopeError
from test_project_mission_handoff import Roots,Owner
from test_project_goal_preflight import Owner as GoalOwner
from test_project_read_only_http import ProjectReadOnlyTests
from autonomous_ready import DEMO_GOAL
import experience_journal


from test_project_mission_execution_host import FreshDemo, ExecOwner, SelectedClaimTests

class RunOwner(execution.RunOwner):
    def __init__(self,a):
        self.a=a;self.calls=0;self.lose=False
    def approved_run(self):return self.a
    def observe_run(self):return replace(self.a)
    def consume_run(self,a):
        self.calls+=1
        return execution.RunSpent(a) if self.calls==1 and a is self.a and not self.lose else None

class SelectedFirstPhaseTests(unittest.TestCase):
    snap=SelectedClaimTests.snap
    prepared=SelectedClaimTests.prepared
    def setUp(self):
        stack=self.enterContext(ExitStack())
        temp=tempfile.TemporaryDirectory(prefix='nz498-');tmp=temp.name
        self.f=FreshDemo(Path(tmp))
        def clean():
            self.f.close()
            temp.cleanup()
            host.retire_bounded_fixture(self.f.pin)
        self.addCleanup(clean)
        self.f.enable()
        (self.f.workspace/'autonomous').mkdir(mode=0o700)
        self.roots=Roots(self.f.workspace);self.exclusion=self.roots.verify(str(self.f.workspace))
        self.store=ProtectedFixtureStore(self.f.pin,self.roots,(self.exclusion,))
        self.p=self.store.create_project('Atlas','p0').id;self.q=self.store.create_project('Peer','p1').id
        self.c=self.store.create_conversation(self.p,'Same name').id;self.d=self.store.create_conversation(self.q,'Same name').id
        self.rev=self.store.save_draft(self.p,self.c,0,DEMO_GOAL).revision
        self.store.save_draft(self.q,self.d,0,'peer private')
        # Import real ae and tools; unrelated services inert, prohibited if invoked.
        names=('engine','engineering_execution','intelligence_lab','external_providers','capacity','tool_ecosystem','specialist_tools','semantic_memory','data_engine','export_guard','benchmark_policy','gemini_api','python_lab','quotas')
        stubs={n:ModuleType(n) for n in names}
        def forbidden(*a,**kw):raise AssertionError('unrelated effect')
        stubs['engine'].MODEL='fixture-inert';stubs['engine'].ROOT=Path(__file__).resolve().parents[1]
        stubs['capacity'].group=forbidden;stubs['benchmark_policy'].delivery=forbidden
        stubs['quotas'].QuotaError=type('QuotaError',(Exception,),{})
        stubs['engineering_execution'].runtime=SimpleNamespace(EngineeringFailure=type('EngineeringFailure',(Exception,),{}))
        for n in ('gemini_api','external_providers','python_lab','intelligence_lab','data_engine'):
            stubs[n].invoke=forbidden
        def checked(raw):
            self.assertIs(type(raw),str if isinstance(raw,str) else bytes)
            b=raw.encode() if type(raw) is str else raw
            self.assertTrue(0<len(b)<=65536 and str(self.f.workspace).encode() not in b and b'\x00' not in b)
            b.decode('utf-8','strict');return raw
        g=stubs['export_guard'];g.checked_bytes=checked;g.checked_text=checked
        g.permitted=lambda raw,extra=(): checked(raw) is raw and not any(x and x.encode() in (raw if type(raw) is bytes else raw.encode()) for x in extra)
        g.diagnostic=checked
        stack.enter_context(patch.dict(sys.modules,stubs))
        import autonomous_engine as ae
        import app
        self.ae=ae;self.app=app;self.app._session_token='synthetic-stop-token';self.app._closing=False
        self.server=app.LocalServer.__new__(app.LocalServer)
        self.clock=__import__("test_stop_admission").FakeClock()
        self.server._project_read_only_fixture=read_http._bind_fixture(self.store)
        self.server._project_draft_fixture=draft_http._bind_fixture(self.server._project_read_only_fixture)
        self.selected=goal.GoalSelection(self.p,self.c,self.rev,mh.digest(DEMO_GOAL),'ENGINEERING')
        self.g=goal._bind_fixture(GoalOwner(self,self.selected))
        self.o=Owner(self,self.g);self.b=hand._bind_demo(self.o,self.g,self.o.a)
        self.folder=self.f.workspace/'autonomous'/self.o.a.mission_id
        for obj,key in ((storage_paths,'workspace_data'),(ae,'start'),(ae,'db'),(ae.tools,'invoke'),(ae.tools.research_tools,'literature'),(ae.tools.research_tools,'wind')):
            spy=stack.enter_context(patch.object(obj,key,side_effect=forbidden));self.addCleanup(spy.assert_not_called)

    def issue(self):
        r=self.prepared()
        self.ra=execution.RunApproval(self.eb,'f'*32,time.monotonic_ns()+60_000_000_000)
        self.ro=RunOwner(self.ra)
        return r
    def test_01_calculator_real_failed_receipt(self):
        ready=self.issue();before=self.snap()
        trace=[]
        def see(frame,event,arg):
            if event=='exception' and frame.f_code is self.ae.run_loop.__code__:
                trace.append(arg[0].__name__)
            return see
        sys.settrace(see)
        try:v=execution.run_selected(self.ro,self.ra)
        finally:sys.settrace(None)
        print('ACTUAL wrapper',v,'exceptions',trace,flush=True)
        self.assertEqual((v.status,v.execution,v.mission_id),('CALCULATOR_FAILED_VERIFIED','HOLD_NO_LATER_DISPATCH',ready.mission_id))
        after=self.snap();self.assertEqual(before[1],after[1]);self.assertEqual(before[2][1],after[2][1]);self.assertEqual(before[2][4],after[2][4])
        self.assertIn('ZeroDivisionError',trace)
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            m=json.loads(db.execute('SELECT payload FROM agent_missions').fetchone()[0]);self.assertEqual(m['id'],ready.mission_id)
            self.assertEqual(m['used'],{'steps':1,'tool':1,'local':0,'cloud':0})
            self.assertIsNone(m['inflight']);self.assertEqual(m['evidence'],[])
            self.assertEqual(db.execute('SELECT kind FROM agent_events ORDER BY seq').fetchall(),[(x,) for x in ('created','started','decision_started','decision_accepted','action_started','action_failed')])
            self.assertEqual(db.execute('SELECT action,state,calls,tokens,cleanup,observed_calls,observed_tokens,transport_started FROM executions').fetchall(),[('calculate','failed',0,0,1,0,0,0)])
            rec=m['diagnostics'][0];receipt=sc.SecurityControl.in_transaction(db).result_receipt(m['id'],rec['execution_id'],rec['id'],'diagnostic')
            self.assertEqual(sc.result_record_digest(rec),receipt['record_sha256'])
            entry=receipt['files'][0]
            raw=__import__('safe_artifacts').read_snapshot(self.folder,entry['path'],65536,digest=entry['sha256'],size=entry['size'],identity=(entry['dev'],entry['ino']))
            self.assertEqual(json.loads(raw)['args'],{'expression':'1/0'})
        self.assertEqual(self.x.calls,1);self.assertEqual(self.ro.calls,1)
        self.assertEqual(execution.run_selected(self.ro,self.ra),execution.UNCERTAIN)
        self.assertEqual(self.snap(),after)
    def test_02_stop_before_claim(self):
        self.issue();before=self.snap();raw=self.f.path.read_bytes()
        stop_signal.request(self.f.workspace);authority.request_emergency_stop()
        self.assertEqual(execution.run_selected(self.ro,self.ra),execution.HOLD)
        self.assertEqual(self.ro.calls,0);self.assertEqual(self.x.calls,0);self.assertEqual(self.f.path.read_bytes(),raw)
        self.assertEqual(self.snap(),before)
    def test_03_stop_after_real_calculation(self):
        self.issue();real=self.ae.tools.arithmetic
        def observed(expression):
            try:return real(expression)
            except ZeroDivisionError:
                stop_signal.request(self.f.workspace);authority.request_emergency_stop();raise
        with patch.object(self.ae.tools,'arithmetic',side_effect=observed) as spy:
            self.assertEqual(execution.run_selected(self.ro,self.ra),execution.UNCERTAIN)
            spy.assert_called_once_with('1/0')
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            self.assertEqual(db.execute('SELECT action,state FROM executions').fetchall(),[('calculate','started')])
            self.assertEqual(db.execute('SELECT kind FROM agent_events ORDER BY seq DESC LIMIT 1').fetchone(),('action_started',))
        self.assertEqual(self.ro.calls,1);self.assertEqual(self.x.calls,1)
        self.assertNotEqual(execution.run_selected(self.ro,self.ra).status,'CALCULATOR_FAILED_VERIFIED')
    def test_04_run_consent_loss_no_claim(self):
        self.issue();before=self.snap();self.ro.lose=True
        self.assertEqual(execution.run_selected(self.ro,self.ra),execution.UNCERTAIN)
        self.ro.lose=False;self.assertEqual(execution.run_selected(self.ro,self.ra),execution.UNCERTAIN)
        self.assertEqual(self.x.calls,0);self.assertEqual(self.ro.calls,1);self.assertEqual(self.snap(),before)

    def test_05_tamper_after_seal_denies_release(self):
        self.issue();actual=execution._verify_failed
        def tamper(run):
            self.assertEqual(run.phase,'failed')
            path=self.folder/'steps'/run.action/'action.json'
            path.write_bytes(b'synthetic tamper')
            return actual(run)
        with patch.object(execution,'_verify_failed',side_effect=tamper):
            self.assertEqual(execution.run_selected(self.ro,self.ra),execution.UNCERTAIN)
        after=self.snap()
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            self.assertEqual(db.execute('SELECT action,state FROM executions').fetchall(),[('calculate','failed')])
        self.assertNotEqual(execution.run_selected(self.ro,self.ra).status,'CALCULATOR_FAILED_VERIFIED')
        self.assertEqual(self.snap(),after);self.assertEqual(self.ro.calls,1)
