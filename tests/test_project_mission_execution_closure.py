"""Fresh actual selected complete sequence: no reuse of previously effected MID."""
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

class SelectedClosureTests(unittest.TestCase):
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
        self.ra=execution.RunApproval(self.eb,uuid.uuid4().hex,time.monotonic_ns()+60_000_000_000,execution.CLOSURE_RECIPE)
        self.ro=RunOwner(self.ra)
        return r


    def test_01_actual_full_closure(self):
        import safe_artifacts as safe
        ready=self.issue();before=self.snap();trace=[]
        original=(self.folder/'mission.md').read_bytes();identity=(self.folder/'mission.md').stat().st_ino
        def see(frame,event,arg):
            if event=='exception' and frame.f_code is self.ae.run_loop.__code__:
                trace.append((arg[0].__name__,str(arg[1])))
            return see
        actual=execution._verify_complete
        def no_fourth(run):
            self.assertEqual(run.phase,'complete')
            anchored=self.snap()
            with self.assertRaises((ScopeError,sc.SecurityDenied)):
                self.ae.begin_decision(run.mid,_run=run)
            self.assertEqual(self.snap(),anchored)
            return actual(run)
        sys.settrace(see)
        try:
            with patch.object(execution,'_verify_complete',side_effect=no_fourth):
                v=execution.run_selected(self.ro,self.ra)
        finally:sys.settrace(None)
        print('ACTUAL wrapper',v,'exceptions',trace,flush=True)
        self.assertEqual((v.status,v.execution,v.mission_id),('COMPLETED_UNREVIEWED_VERIFIED','TERMINAL_NO_FURTHER_DISPATCH',ready.mission_id))
        after=self.snap();self.assertEqual(before[1],after[1]);self.assertEqual(before[2][1],after[2][1]);self.assertEqual(before[2][4],after[2][4])
        self.assertTrue(any(x[0]=='ZeroDivisionError' for x in trace))
        files={}
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            m=json.loads(db.execute('SELECT payload FROM agent_missions').fetchone()[0]);self.assertEqual(m['id'],ready.mission_id)
            self.assertEqual(m['used'],{'steps':3,'tool':2,'local':0,'cloud':0})
            self.assertEqual(m['status'],'completed_unreviewed');self.assertIsNone(m['inflight']);self.assertEqual(m['uncertain'],[])
            self.assertEqual(len(m['diagnostics']),1);self.assertEqual(len(m['evidence']),1);self.assertEqual(m['report']['evidence'],[m['evidence'][0]['id']]);self.assertIsNone(m['report']['review_id'])
            self.assertEqual(db.execute('SELECT kind FROM agent_events ORDER BY seq').fetchall(),[(x,) for x in ('created','started','decision_started','decision_accepted','action_started','action_failed','decision_started','decision_accepted','action_started','action_finished','decision_started','decision_accepted','action_started','action_finished','completed_unreviewed')])
            self.assertEqual(db.execute('SELECT action,state,calls,tokens,cleanup,observed_calls,observed_tokens,transport_started FROM executions ORDER BY action').fetchall(),[('calculate','failed',0,0,1,0,0,0),('finish','succeeded',0,0,1,0,0,0),('isa','succeeded',0,0,1,0,0,0)])
            self.assertEqual(db.execute('SELECT owner,kind FROM execution_activity').fetchall(),[])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(1,)])
            for rec,role in ((m['diagnostics'][0],'diagnostic'),(m['evidence'][0],'evidence'),(m['report'],'report')):
                receipt=sc.SecurityControl.in_transaction(db).result_receipt(m['id'],rec['execution_id'],rec['id'],role)
                self.assertEqual(sc.result_record_digest(rec),receipt['record_sha256'])
                for entry in receipt['files']:
                    raw=safe.read_snapshot(self.folder,entry['path'],65536,digest=entry['sha256'],size=entry['size'],identity=(entry['dev'],entry['ino']))
                    name=entry['path'].rsplit('/',1)[1]
                    if name in ('parameters.json','wind.csv','report.md'):files[name]=raw
        from test_nazent_actual_offline_demo import numeric
        observed,deltas=numeric(files)
        print('ACTUAL numeric',observed,deltas)
        permit=self.o.read(self.a.claim)
        with patch.object(hand,'_workspace',side_effect=AssertionError('wrong scope root access')) as denied:
            self.assertIsNone(execution.download_selected(self.b,permit,self.q,self.c,ready.mission_id,'wind.csv'))
            self.assertIsNone(execution.download_selected(self.b,permit,self.p,self.c,ready.mission_id,'../wind.csv'))
            denied.assert_not_called()
        delivered={name:execution.download_selected(self.b,permit,self.p,self.c,ready.mission_id,name) for name in files}
        self.assertEqual(delivered,files);self.assertEqual(self.snap(),after)
        print('ACTUAL selected downloads',sorted(delivered),flush=True)
        # Portable publication only from the actual checked downloads in this run.
        target=Path(os.environ['TMPDIR']).parent/'captured';target.mkdir(mode=0o700)
        for name,raw in delivered.items():
            with (target/name).open('xb') as f:f.write(raw)
        manifest={'schema':'selected_offline_engineering_sample_v1','scope':'SYNTHETIC_PROTECTED_SELECTED_FIXTURE',
                  'mission_id':ready.mission_id,'status':'completed_unreviewed','operational_authority':False,
                  'claim':'MODEL_ASSUMPTIONS_NOT_MEASURED','events':15,'execution_receipts':3,
                  'used':{'steps':3,'tool':2,'local':0,'cloud':0},'grant_revoked':True,'activity_released':True,
                  'observed':observed,'reference_deltas':deltas,
                  'files':{k:{'bytes':len(v),'sha256':hashlib.sha256(v).hexdigest()} for k,v in delivered.items()}}
        with (target/'manifest.json').open('x',encoding='utf-8') as f:json.dump(manifest,f,indent=2,ensure_ascii=False);f.write('\n')
        print('ACTUAL artifact pins',{k:(len(v),hashlib.sha256(v).hexdigest()) for k,v in files.items()},flush=True)
        self.assertEqual((self.folder/'mission.md').read_bytes(),original);self.assertEqual((self.folder/'mission.md').stat().st_ino,identity)
        self.assertEqual((self.x.calls,self.ro.calls),(1,1))
        # Fresh historical permit replaces the prior read approval; old run is
        # now denied before admission and still remains durably one-shot.
        self.assertEqual(execution.run_selected(self.ro,self.ra),execution.HOLD)
        self.assertEqual(self.snap(),after)
        csvpath=next(x['path'] for x in m['evidence'][0]['files'] if x['path'].endswith('/wind.csv'))
        (self.folder/csvpath).write_bytes(b'synthetic csv drift')
        self.assertIsNone(execution.download_selected(self.b,permit,self.p,self.c,ready.mission_id,'wind.csv'))
        self.assertIsNone(execution.download_selected(self.b,permit,self.p,self.c,ready.mission_id,'report.md'))
        self.assertEqual(self.snap(),after)

    def test_02_stop_before_third_decision(self):
        self.issue();actual=execution._verify_isa
        def stop(run,**kw):
            v=actual(run,**kw)
            stop_signal.request(self.f.workspace);authority.request_emergency_stop()
            return v
        with patch.object(execution,'_verify_isa',side_effect=stop),patch.object(self.ae,'final_report',wraps=self.ae.final_report) as report:
            self.assertEqual(execution.run_selected(self.ro,self.ra),execution.UNCERTAIN);report.assert_not_called()
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            self.assertEqual(db.execute('SELECT action,state FROM executions ORDER BY action').fetchall(),[('calculate','failed'),('isa','succeeded')])
            self.assertEqual(db.execute('SELECT count(*) FROM agent_events').fetchone(),(10,))
        before=self.snap();self.assertEqual(execution.run_selected(self.ro,self.ra),execution.HOLD);self.assertEqual(self.snap(),before)

    def test_03_stop_after_actual_report(self):
        self.issue();actual=self.ae.final_report
        def stop(*args,**kw):
            v=actual(*args,**kw)
            self.assertTrue((args[3]/'report.md').is_file())
            stop_signal.request(self.f.workspace);authority.request_emergency_stop()
            return v
        with patch.object(self.ae,'final_report',side_effect=stop) as spy:
            self.assertEqual(execution.run_selected(self.ro,self.ra),execution.UNCERTAIN);spy.assert_called_once()
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            self.assertEqual(db.execute('SELECT action,state FROM executions ORDER BY action').fetchall(),[('calculate','failed'),('finish','started'),('isa','succeeded')])
            self.assertEqual(db.execute('SELECT count(*) FROM agent_events').fetchone(),(13,))
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(0,)])
            self.assertEqual(db.execute('SELECT owner FROM execution_activity').fetchall(),[(self.o.a.mission_id,)])
        before=self.snap();self.assertEqual(execution.run_selected(self.ro,self.ra),execution.HOLD);self.assertEqual(self.snap(),before)

    def test_04_isa_drift_before_finish(self):
        self.issue();actual=execution._verify_isa
        def tamper(run,**kw):
            v=actual(run,**kw)
            (self.folder/'steps'/run.isa_prior[0]/'wind.csv').write_bytes(b'synthetic drift')
            return v
        with patch.object(execution,'_verify_isa',side_effect=tamper),patch.object(self.ae,'final_report',wraps=self.ae.final_report) as spy:
            self.assertEqual(execution.run_selected(self.ro,self.ra),execution.UNCERTAIN);spy.assert_not_called()
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            self.assertEqual(db.execute('SELECT action,state FROM executions ORDER BY action').fetchall(),[('calculate','failed'),('isa','succeeded')])
        before=self.snap();self.assertEqual(execution.run_selected(self.ro,self.ra),execution.UNCERTAIN);self.assertEqual(self.snap(),before)

    def test_05_historical_report_tamper(self):
        # Actual complete new fixture and successful historical read, then tamper
        # report after closure (all artifact downloads fail closed).
        ready=self.issue()
        self.assertEqual(execution.run_selected(self.ro,self.ra).status,'COMPLETED_UNREVIEWED_VERIFIED')
        permit=self.o.read(self.a.claim);before=self.snap()
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            m=json.loads(db.execute('SELECT payload FROM agent_missions').fetchone()[0])
        def dl(name):return execution.download_selected(self.b,permit,self.p,self.c,ready.mission_id,name)
        self.assertIs(type(dl('report.md')),bytes)
        (self.folder/m['report']['path']).write_bytes(b'synthetic report drift')
        self.assertIsNone(dl('report.md'));self.assertIsNone(dl('parameters.json'))
        self.assertEqual(self.snap(),before)
        self.assertEqual(execution.run_selected(self.ro,self.ra),execution.HOLD)
