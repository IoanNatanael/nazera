"""Fresh actual selected ISA sequence: no reuse of previously effected MID."""
from contextlib import closing, ExitStack
from dataclasses import replace
import hashlib,json,os,sqlite3,sys,tempfile,time,unittest,uuid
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

class SelectedIsaTests(unittest.TestCase):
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
        self.o=Owner(self,self.g);self.o.a=replace(self.o.a,mission_id=uuid.uuid4().hex,approval_id=uuid.uuid4().hex)
        self.b=hand._bind_demo(self.o,self.g,self.o.a)
        self.folder=self.f.workspace/'autonomous'/self.o.a.mission_id
        for obj,key in ((storage_paths,'workspace_data'),(ae,'start'),(ae,'db'),(ae.tools,'invoke'),(ae.tools.research_tools,'literature')):
            spy=stack.enter_context(patch.object(obj,key,side_effect=forbidden));self.addCleanup(spy.assert_not_called)

    def issue(self):
        r=self.prepared()
        self.ra=execution.RunApproval(self.eb,uuid.uuid4().hex,time.monotonic_ns()+60_000_000_000,execution.FULL_RECIPE)
        self.ro=RunOwner(self.ra)
        return r

    def test_01_actual_isa_receipt_and_numerics(self):
        import csv,io,math,safe_artifacts as safe
        ready=self.issue();before=self.snap();trace=[]
        original=(self.folder/'mission.md').read_bytes();identity=(self.folder/'mission.md').stat().st_ino
        def see(frame,event,arg):
            if event=='exception' and frame.f_code is self.ae.run_loop.__code__:
                trace.append((arg[0].__name__,str(arg[1])))
            return see
        actual=execution._verify_isa
        def no_third(run):
            self.assertEqual(run.phase,'isa_done')
            anchored=self.snap()
            with self.assertRaises((ScopeError,sc.SecurityDenied)):
                self.ae.begin_decision(run.mid,_run=run)
            self.assertEqual(self.snap(),anchored)
            return actual(run)
        sys.settrace(see)
        try:
            with patch.object(execution,'_verify_isa',side_effect=no_third):
                v=execution.run_selected(self.ro,self.ra)
        finally:sys.settrace(None)
        print('ACTUAL wrapper',v,'exceptions',trace,flush=True)
        self.assertEqual((v.status,v.execution,v.mission_id),('ISA_EVIDENCE_VERIFIED','HOLD_NO_FINISH_DISPATCH',ready.mission_id))
        after=self.snap();self.assertEqual(before[1],after[1]);self.assertEqual(before[2][1],after[2][1]);self.assertEqual(before[2][4],after[2][4])
        self.assertTrue(any(x[0]=='ZeroDivisionError' for x in trace))
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            m=json.loads(db.execute('SELECT payload FROM agent_missions').fetchone()[0]);self.assertEqual(m['id'],ready.mission_id)
            self.assertEqual(m['used'],{'steps':2,'tool':2,'local':0,'cloud':0})
            self.assertEqual(m['status'],'running');self.assertIsNone(m['inflight']);self.assertIsNone(m['report'])
            self.assertEqual(len(m['diagnostics']),1);self.assertEqual(len(m['evidence']),1);self.assertEqual(m['uncertain'],[])
            self.assertEqual(db.execute('SELECT kind FROM agent_events ORDER BY seq').fetchall(),[(x,) for x in ('created','started','decision_started','decision_accepted','action_started','action_failed','decision_started','decision_accepted','action_started','action_finished')])
            self.assertEqual(db.execute('SELECT action,state,calls,tokens,cleanup,observed_calls,observed_tokens,transport_started FROM executions ORDER BY action').fetchall(),[('calculate','failed',0,0,1,0,0,0),('isa','succeeded',0,0,1,0,0,0)])
            self.assertEqual(db.execute('SELECT owner,kind FROM execution_activity').fetchall(),[(m['id'],'autonomous')])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(0,)])
            files={}
            for rec,role in ((m['diagnostics'][0],'diagnostic'),(m['evidence'][0],'evidence')):
                receipt=sc.SecurityControl.in_transaction(db).result_receipt(m['id'],rec['execution_id'],rec['id'],role)
                self.assertEqual(sc.result_record_digest(rec),receipt['record_sha256'])
                for entry in receipt['files']:
                    raw=safe.read_snapshot(self.folder,entry['path'],65536,digest=entry['sha256'],size=entry['size'],identity=(entry['dev'],entry['ino']))
                    if role=='evidence':files[entry['path'].rsplit('/',1)[1]]=raw
            self.assertEqual(set(files),{'action.json','parameters.json','wind.csv','result.txt'})
            self.assertEqual(json.loads(files['parameters.json']),{'altitudes_m':[0,1000,2000],'wind_ms':None,'area_m2':None,'cp':None})
            rows=list(csv.DictReader(io.StringIO(files['wind.csv'].decode('utf-8'),newline=''),strict=True))
            self.assertEqual(len(rows),3)
            for row,ref in zip(rows,((0,288.15,101325,1.22500),(1000,281.65,89874.56,1.11164),(2000,275.15,79495.20,1.00649)),strict=True):
                h,T,p,rho=map(float,(row['altitude_m'],row['temperature_k'],row['pressure_pa'],row['density_kg_m3']))
                self.assertEqual(h,ref[0]);self.assertLess(abs(T-ref[1]),.02);self.assertLess(abs(p-ref[2]),1);self.assertLess(abs(rho-ref[3]),2e-5)
                t=288.15-.0065*h;pressure=101325*(t/288.15)**(9.80665/(287.05287*.0065))
                self.assertAlmostEqual(T,t,places=8);self.assertAlmostEqual(p,pressure,places=6);self.assertAlmostEqual(rho,pressure/(287.05287*t),places=9)
                self.assertEqual((row['wind_ms'],row['gross_power_kw'],row['data_type']),('','','ISA_only'))
                print('ISA observed',h,T,p,rho,'delta',T-ref[1],p-ref[2],rho-ref[3])
        self.assertEqual((self.folder/'mission.md').read_bytes(),original);self.assertEqual((self.folder/'mission.md').stat().st_ino,identity)
        self.assertEqual(self.x.calls,1);self.assertEqual(self.ro.calls,1)
        self.assertEqual(execution.run_selected(self.ro,self.ra),execution.UNCERTAIN);self.assertEqual(self.snap(),after)

    def test_02_stop_after_actual_isa(self):
        self.issue();real=self.ae.tools.research_tools.wind
        def observed(params,folder):
            result=real(params,folder)
            self.assertTrue((folder/'wind.csv').is_file())
            stop_signal.request(self.f.workspace);authority.request_emergency_stop()
            return result
        with patch.object(self.ae.tools.research_tools,'wind',side_effect=observed) as spy:
            self.assertEqual(execution.run_selected(self.ro,self.ra),execution.UNCERTAIN)
            spy.assert_called_once()
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            self.assertEqual(db.execute('SELECT action,state FROM executions ORDER BY action').fetchall(),[('calculate','failed'),('isa','started')])
        after=self.snap()
        self.assertEqual(execution.run_selected(self.ro,self.ra),execution.HOLD)
        self.assertEqual(self.ro.calls,1);self.assertEqual(self.x.calls,1);self.assertEqual(self.snap(),after)

    def test_03_prior_descriptor_tamper(self):
        self.issue();actual=execution._verify_failed
        def tamper(run,**kw):
            self.assertEqual(run.phase,'failed')
            (self.folder/'steps'/run.action/'action.json').write_bytes(b'synthetic tamper')
            return actual(run,**kw)
        with patch.object(execution,'_verify_failed',side_effect=tamper),patch.object(self.ae.tools.research_tools,'wind',wraps=self.ae.tools.research_tools.wind) as spy:
            self.assertEqual(execution.run_selected(self.ro,self.ra),execution.UNCERTAIN);spy.assert_not_called()
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            self.assertEqual(db.execute('SELECT action,state FROM executions').fetchall(),[('calculate','failed')])
        self.assertEqual(execution.run_selected(self.ro,self.ra),execution.UNCERTAIN)

    def test_04_isa_artifact_tamper_after_seal(self):
        self.issue();actual=execution._verify_isa
        def tamper(run):
            self.assertEqual(run.phase,'isa_done')
            (self.folder/'steps'/run.action/'wind.csv').write_bytes(b'synthetic tamper')
            return actual(run)
        with patch.object(execution,'_verify_isa',side_effect=tamper):
            self.assertEqual(execution.run_selected(self.ro,self.ra),execution.UNCERTAIN)
        after=self.snap()
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            self.assertEqual(db.execute('SELECT action,state FROM executions ORDER BY action').fetchall(),[('calculate','failed'),('isa','succeeded')])
        self.assertEqual(execution.run_selected(self.ro,self.ra),execution.UNCERTAIN);self.assertEqual(self.snap(),after)

    def test_05_prior_drift_after_verified_before_second_decision(self):
        self.issue();actual=execution._verify_failed
        def drift(run,**kw):
            receipt=actual(run,**kw)
            (self.folder/run.prior[2]['path']).write_bytes(b'drift after positive read')
            return receipt
        with patch.object(execution,'_verify_failed',side_effect=drift),patch.object(self.ae.tools.research_tools,'wind',wraps=self.ae.tools.research_tools.wind) as spy:
            self.assertEqual(execution.run_selected(self.ro,self.ra),execution.UNCERTAIN);spy.assert_not_called()
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            self.assertEqual(db.execute('SELECT action,state FROM executions').fetchall(),[('calculate','failed')])
            self.assertEqual(db.execute('SELECT count(*) FROM agent_events').fetchone(),(6,))
        self.assertEqual(execution.run_selected(self.ro,self.ra),execution.UNCERTAIN)
