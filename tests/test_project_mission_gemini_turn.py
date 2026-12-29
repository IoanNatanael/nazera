"""Actual private selected Gemini claim, zero quota or dispatch."""
from contextlib import closing, ExitStack
from dataclasses import replace,asdict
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
from autonomous_ready import GEMINI_TURN_GOAL, GEMINI_TURN_LIMITS, GEMINI_TURN_ROUTE, GEMINI_TURN_MODEL
import project_mission_gemini_turn_schema as local_schema
import adaptive_resource_budget as budget
from test_adaptive_resource_budget import route, account, ident, h
import uuid
import experience_journal

from test_project_mission_local_turn import FreshLocal

class FreshGemini(FreshLocal):
    def observe(self):
        return replace(super().observe(),metadata_policy=local_schema.POLICY_NAME)

class GeminiOwner(execution.GeminiClaimOwner):
    def __init__(self,a):
        super().__init__();self.a=a;self.export=a.export;self.calls=0;self.lose=False
    def approved_export(self):return self.export
    def observe_export(self):return replace(self.export)
    def approved_execution(self):return self.a
    def observe_execution(self):return replace(self.a,session=self.a.binding.owner.observe_session(),proof=replace(self.a.proof))
    def consume_execution(self,a):
        self.calls+=1
        if self.lose:return None
        return execution.GeminiTurnSpent(a) if self.calls==1 and a is self.a else None

class GeminiClaimTests(unittest.TestCase):
    wire=ProjectReadOnlyTests.wire
    response=ProjectReadOnlyTests.response
    get=ProjectReadOnlyTests.get
    def setUp(self):
        stack=self.enterContext(ExitStack());self.stack=stack
        self.addCleanup(sys.modules.pop,'app',None)
        temp=tempfile.TemporaryDirectory(prefix='nz510-');tmp=temp.name
        self.f=FreshGemini(Path(tmp))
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
        self.rev=self.store.save_draft(self.p,self.c,0,GEMINI_TURN_GOAL).revision
        self.store.save_draft(self.q,self.d,0,'peer private')
        # Import real ae and tools; unrelated services inert, prohibited if invoked.
        names=('engine','engineering_execution','intelligence_lab','external_providers','capacity','tool_ecosystem','specialist_tools','semantic_memory','data_engine','export_guard','benchmark_policy','gemini_api','python_lab','quotas')
        stubs={n:ModuleType(n) for n in names}
        def forbidden(*a,**kw):raise AssertionError('unrelated effect')
        stubs['engine'].MODEL='fixture-inert';stubs['engine'].ROOT=Path(__file__).resolve().parents[1]
        stubs['capacity'].group=forbidden;stubs['benchmark_policy'].delivery=forbidden
        stubs['quotas'].QuotaError=type('QuotaError',(Exception,),{})
        stubs['quotas'].reserve=forbidden;stubs['quotas'].reserve_external_mission=forbidden;stubs['quotas'].connection=forbidden
        stubs['gemini_api'].generate=forbidden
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
        g.diagnostic=lambda _: "synthetic diagnostic"
        if getattr(self,'REAL_QUOTA_MODULES',False):
            stubs.pop('quotas')
            stubs['model_registry']=ModuleType('model_registry')
            stubs['model_registry'].load=lambda:{'catalog':{}}
        if getattr(self,'REAL_GEMINI_MODULES',False):
            stubs.pop('gemini_api');stubs.pop('benchmark_policy')
            g.diagnostic=checked
            stubs['credentials']=ModuleType('credentials')
            stubs['credentials'].load=lambda:None
            stubs['credentials'].save=stubs['credentials'].forget=forbidden
        stack.enter_context(patch.dict(sys.modules,stubs))
        import autonomous_engine as ae
        if getattr(self,'REAL_QUOTA_MODULES',False):
            stubs['model_registry'].load=forbidden
            if getattr(self,'REAL_GEMINI_MODULES',False):stubs['credentials'].load=forbidden
            for key in ('reserve','reserve_external_mission','settle'):
                stack.enter_context(patch.object(ae.tools.quotas,key,side_effect=forbidden))
        import app
        self.ae=ae;self.app=app;self.app._session_token='synthetic-stop-token';self.app._closing=False
        self.server=app.LocalServer.__new__(app.LocalServer)
        self.clock=__import__("test_stop_admission").FakeClock()
        self.server._project_read_only_fixture=read_http._bind_fixture(self.store)
        self.server._project_draft_fixture=draft_http._bind_fixture(self.server._project_read_only_fixture)
        self.selected=goal.GoalSelection(self.p,self.c,self.rev,mh.digest(GEMINI_TURN_GOAL),'ENGINEERING')
        self.g=goal._bind_fixture(GoalOwner(self,self.selected))
        self.o=Owner(self,self.g);self.o.a=replace(self.o.a,limits=GEMINI_TURN_LIMITS)
        self.o.a=replace(self.o.a,mission_id=uuid.uuid4().hex,approval_id=uuid.uuid4().hex)
        self.b=hand._bind_gemini(self.o,self.g,self.o.a)
        self.folder=self.f.workspace/'autonomous'/self.o.a.mission_id
        for obj,key in ((storage_paths,'workspace_data'),):
            self.ambient=stack.enter_context(patch.object(obj,key,side_effect=forbidden));self.addCleanup(self.ambient.assert_not_called)
    def snap(self):
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            # Independent literal domain/hash framing for both anchor components.
            digest=hashlib.sha256(b'NAZERA/project-mission-gemini-turn/1\nNAZERA/project-metadata/1\n')
            def encode(v):return json.dumps(v,ensure_ascii=True,allow_nan=False,separators=(',',':'),sort_keys=True).encode('ascii')+b'\n'
            def typed(row):
                return [['null',None] if v is None else ['integer',v] if type(v) is int else ['real',v.hex()] if type(v) is float else ['text',v] for v in row]
            for row in sorted(PROJECT_CATALOG,key=lambda x:x[:3]):digest.update(encode(['schema',row[2],typed(row)]))
            for table,order in (('project_scope_version','version'),('projects','id COLLATE BINARY'),
                                ('conversations','project_id COLLATE BINARY,id COLLATE BINARY'),
                                ('conversation_messages','project_id COLLATE BINARY,conversation_id COLLATE BINARY,seq')):
                for row in db.execute('SELECT * FROM '+table+' ORDER BY '+order):digest.update(encode(['row',table,typed(row)]))
            tables=('agent_journal_meta','project_agent_claims','agent_missions','agent_events','project_agent_ready','sqlite_sequence')
            for row in db.execute('SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name,tbl_name'):
                if row[2] in tables:digest.update(encode(['schema',row]))
            for table in tables:
                digest.update(encode(['table',table]))
                for row in db.execute('SELECT * FROM '+table+' ORDER BY 1'):digest.update(encode(['row',table,typed(row)]))
            for row in db.execute("SELECT type,name,tbl_name,sql FROM sqlite_schema WHERE tbl_name='project_agent_execution_claim' ORDER BY type,name,tbl_name"):
                digest.update(encode(['schema',row]))
            digest.update(encode(['table','project_agent_execution_claim']))
            for row in db.execute('SELECT * FROM project_agent_execution_claim ORDER BY 1'):
                digest.update(encode(['row','project_agent_execution_claim',typed(row)]))
            self.assertEqual(db._before.metadata_sha256,digest.hexdigest())
            self.assertEqual(db._before.ledger_sha256,reference_v1(db,('control','grants','executions','execution_activity')))
            rows=tuple(tuple(db.execute('SELECT * FROM '+t+' ORDER BY 1')) for t in
                       ('projects','conversations','conversation_messages'))
            return db._before,rows,local_schema.state(db,self.f.pin)
    def prepared(self,*,bind=True):
        r=hand.prepare_ready(self.b,self.o.a)
        self.assertEqual((r.status,r.mode,r.execution,r.operational_authority),('READY','live','HOLD_NOT_STARTED',False))
        pair,_,state=self.snap()
        c=mh.Claim(*state[1][0]);a=mh.Association(*state[4][0]);permit=self.o.read(c)
        now=int(time.time())
        def q(rpm,tpm,rpd):
            limits={'rpm':rpm,'tpm':tpm,'rpd':rpd}
            return budget.Quotas(now,True,tuple(budget.Window(k,'LIMITED',limits[k],100 if k=='tpm' else 1,now-10,now+90)
                if k in limits else budget.Window(k,'NOT_APPLICABLE',None,None,None,None) for k in budget.METRICS))
        acc=replace(account('gemini'),as_of=now,expires=now+25,shared=q(8,10000,25),account=q(6,8000,20))
        rt=replace(route(GEMINI_TURN_ROUTE),as_of=now,expires=now+25,model=q(4,7000,10))
        proof=execution.GeminiTurnProof('SYNTHETIC_GEMINI_CLAIM_V1',h('independent selected public synthetic observations'),
            c.project_id,c.conversation_id,c.mission_id,c.owner_generation,c.saved_revision,c.draft_sha256,
            uuid.uuid4().hex,'SYNTHETIC_PUBLIC_GOAL_ONLY','PUBLIC',True,True,GEMINI_TURN_MODEL,ident('shared synthetic window'),
            acc,rt,now,now+25,1800,5896)
        export=execution.GeminiPublicExport(proof.export_approval_id,'SYNTHETIC_PUBLIC_GOAL_ONLY','PUBLIC',
            c.project_id,c.conversation_id,c.mission_id,c.owner_generation,c.saved_revision,c.draft_sha256,
            time.monotonic_ns()+60_000_000_000,True,True)
        self.a=execution.GeminiTurnApproval(self.b,c,a,permit,uuid.uuid4().hex,self.o.observe_session(),
            time.monotonic_ns()+60_000_000_000,proof,export,ready_pair=pair,
            anchor_sha256=hashlib.sha256(self.f.marker.read_bytes()).hexdigest())
        self.x=GeminiOwner(self.a)
        if bind:self.eb=execution.bind_gemini_turn(self.x,self.a)
        return r

    def no_quota(self):
        for p in (self.f.profile,self.f.workspace):
            for name in ('quota.sqlite','providers.sqlite','.nazera-quota-state.json','.nazera-provider-state.json'):
                self.assertFalse((p/name).exists())

    def test_01_actual_ready_claim_narrow_grant(self):
        r=self.prepared();before=self.snap()
        raw=(self.folder/'mission.md').read_bytes();st=(self.folder/'mission.md').stat()
        self.assertEqual(raw,GEMINI_TURN_GOAL.encode())
        v=execution.claim_gemini_turn(self.eb,self.a)
        self.assertEqual((v.status,v.execution,v.mission_id,v.operational_authority),('CLAIMED','HOLD_NO_DISPATCH',r.mission_id,False))
        pair,rows,state=self.snap();self.assertEqual(rows,before[1])
        self.assertEqual(state[1],before[2][1]);self.assertEqual(state[4],before[2][4])
        self.assertNotEqual(pair,before[0]);self.assertEqual(host._decode_anchor(self.f.marker.read_bytes()),pair)
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            m=json.loads(db.execute('SELECT payload FROM agent_missions').fetchone()[0])
            self.assertEqual((m['id'],m['status'],m['mode'],m['director'],m['local_model']),(r.mission_id,'running','live',GEMINI_TURN_ROUTE,''))
            self.assertEqual(m['limits'],dict(zip(('steps','local','cloud','tool','seconds'),GEMINI_TURN_LIMITS)))
            self.assertEqual(m['used'],dict(steps=0,local=0,cloud=0,tool=0))
            self.assertEqual(db.execute('SELECT capabilities,routes,cloud_data,actions,calls,tokens,seconds FROM grants').fetchall(),
                [('["calculate","director"]','["gemini:gemini-4-hydrogen"]','["PUBLIC"]',2,1,32768,600)])
            self.assertEqual(db.execute('SELECT owner,kind FROM execution_activity').fetchall(),[(r.mission_id,'autonomous')])
            self.assertEqual(db.execute('SELECT kind FROM agent_events ORDER BY seq').fetchall(),[('created',),('started',)])
            self.assertEqual(db.execute('SELECT count(*) FROM executions').fetchone(),(0,))
        self.assertEqual((self.folder/'mission.md').read_bytes(),raw)
        self.assertEqual((self.folder/'mission.md').stat().st_ino,st.st_ino)
        self.assertFalse((self.folder/'steps').exists());self.assertEqual(self.x.calls,1)
        self.assertNotEqual(execution.claim_gemini_turn(self.eb,self.a).status,'CLAIMED')
        self.assertEqual(self.x.calls,1);self.assertEqual(self.snap(),(pair,rows,state))
        self.no_quota()
        c=self.a.claim;ap=self.a
        proof_digest=hashlib.sha256(json.dumps(asdict(ap.proof),ensure_ascii=True,allow_nan=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        fields=[ap.consent_id,c.row(),ap.association.row(),ap.expires_ns,ap.limits,ap.permit.parent_identity,
            ap.permit.workspace_exclusion.object_identity,host.PROJECT_MISSION_GEMINI_TURN_V1,ap.recipe,ap.route,ap.model,
            ap.ready_pair.ledger_sha256,ap.ready_pair.metadata_sha256,ap.anchor_sha256,
            hashlib.sha256(ap.session.token.encode()).hexdigest(),ap.permit.expires_ns,proof_digest,
            hashlib.sha256(json.dumps(asdict(ap.export),ensure_ascii=True,allow_nan=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()]
        expected=hashlib.sha256(json.dumps(fields,ensure_ascii=True,allow_nan=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        self.assertEqual(state[6][0][4],expected)
        print('ACTUAL CLAIMED/HOLD_NO_DISPATCH: selected Gemini PUBLIC only, zero executions/quota; independent pair',pair,'MID',r.mission_id)

    def test_02_wrong_scope_model_and_old_type(self):
        self.prepared();before=self.snap()
        with patch.object(self.store,'_scope',side_effect=AssertionError('root touched')) as root, patch.object(hand,'_workspace',side_effect=AssertionError('workspace touched')) as workspace:
            for a in (None,replace(self.a),replace(self.a,model='other'),replace(self.a,route='gemini:other'),
                      replace(self.a,claim=replace(self.a.claim,project_id=self.q)),
                      replace(self.a,claim=replace(self.a.claim,conversation_id=self.d)),
                      replace(self.a,claim=replace(self.a.claim,mission_id='c'*32)),
                      replace(self.a,claim=replace(self.a.claim,saved_revision=self.rev+1))):
                self.assertEqual(execution.claim_gemini_turn(self.eb,a),execution.HOLD)
            self.assertEqual(execution.claim_selected(self.eb,self.a),execution.HOLD)
            self.assertEqual(execution.claim_local_turn(self.eb,self.a),execution.HOLD)
            self.assertEqual(execution.run_local_turn(self.x,self.a),execution.HOLD)
            self.assertEqual(execution.run_selected(self.x,self.a),execution.HOLD)
            with self.assertRaises(ScopeError):execution.bind(self.x,self.a)
            for a in (replace(self.a,model='other'),replace(self.a,route='other'),
                      replace(self.a,claim=replace(self.a.claim,project_id=self.q),permit=replace(self.a.permit,claim=replace(self.a.claim,project_id=self.q)))):
                self.x.a=a
                with self.assertRaises(ScopeError):execution._current(execution.GeminiTurnBinding(self.x,a),bound=False)
            with self.assertRaises(ScopeError):hand._common(hand._DemoBinding(self.o,self.g,self.o.a),bound=False)
            root.assert_not_called();workspace.assert_not_called()
        self.x.a=self.a
        with patch.object(self.app,'_session_token','changed-session'):
            self.assertEqual(execution.claim_gemini_turn(self.eb,self.a),execution.HOLD)
        self.assertEqual(self.x.calls,0);self.assertEqual(self.snap(),before)
        self.store.save_draft(self.p,self.c,self.rev,'changed')
        before=self.snap();self.assertEqual(execution.claim_gemini_turn(self.eb,self.a),execution.HOLD)
        self.assertEqual(self.x.calls,0);self.assertEqual(self.snap(),before)

    def test_03_no_public_or_ambient_dispatch(self):
        self.prepared()
        before=self.snap()
        with self.f.writer('gemini_claim') as db:
            for sql in ("UPDATE agent_missions SET payload=payload","INSERT INTO execution_activity VALUES(1,'x','autonomous')",
                        "UPDATE executions SET transport_started=1","DELETE FROM project_agent_ready","UPDATE grants SET revoked=0",
                        "ALTER TABLE executions ADD COLUMN other TEXT","UPDATE sqlite_sequence SET seq=2"):
                with self.assertRaises(sqlite3.DatabaseError):db.cursor().execute(sql)
            with self.assertRaises(ScopeError):host.selected_claim(db,None)
        self.assertEqual(self.snap(),before)
        self.assertEqual(execution.claim_gemini_turn(self.eb,self.a).status,'CLAIMED')
        before=self.snap();mid=self.a.claim.mission_id
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            m=json.loads(db.execute('SELECT payload FROM agent_missions').fetchone()[0])
        for fn,args in ((self.ae.workspace,(mid,)),(self.ae.get,(mid,)),(self.ae.claim,(mid,)),(self.ae.start,(mid,)),
                        (self.ae.begin_decision,(mid,)),(self.ae.admit_decision,(mid,'local','synthetic',True)),
                        (self.ae.admit_action,(mid,{'kind':'calculate','route':None,'evidence':[]})),
                        (self.ae.run_loop,(mid,)),(self.ae.pause,(mid,)),(self.ae.decide,(m,)),
                        (self.ae.tools.invoke,(m,'local','synthetic',True)),
                        (self.ae.tools.execute,(m,{'kind':'calculate','route':None,'evidence':[]},self.folder,self.folder/'steps'))):
            with self.assertRaises(sc.SecurityDenied):fn(*args)
        inventory=tuple(sorted(x.name for x in (self.f.workspace/'autonomous').iterdir()))
        with patch.object(storage_paths,'workspace_data',return_value=self.f.workspace):
            with self.assertRaises(sc.SecurityDenied):
                self.ae.create(GEMINI_TURN_GOAL,mode='live',limits={'local':0,'cloud':1},routes=[GEMINI_TURN_ROUTE],director=GEMINI_TURN_ROUTE,cloud_confirmed=True)
            with self.assertRaises(sc.SecurityDenied):self.ae.create('synthetic',mode='demo')
            with self.assertRaises(sc.SecurityDenied):self.ae.workspace(uuid.uuid4().hex)
            with self.assertRaises(sc.SecurityDenied):authority.begin_transport()
            with self.assertRaises(sc.SecurityDenied):
                with self.ae.db():pass
            with self.assertRaises(sc.SecurityDenied):
                with authority.scope(mid,'f'*32,'director','local',args={'prompt':'synthetic','structured':True},local_model='fixture-inert'):pass
        self.assertEqual(tuple(sorted(x.name for x in (self.f.workspace/'autonomous').iterdir())),inventory)
        for component in ('metadata','ledger','selected_claim','local_claim','gemini_claim','local_decision','local_director_dispatch','local_effect','local_transport','local_action','local_tool_dispatch','local_close','demo_decision','demo_dispatch','demo_action','demo_failed','demo_close'):
            with self.assertRaises(sc.SecurityDenied):
                host.connect(self.f.path,must_exist=True,fixture=self.f.pin,component=component)
        with self.assertRaises(sc.SecurityDenied):host.connect(self.f.path,must_exist=True)
        for path in ('/','/api/projects','/api/autonomous','/api/security/status'):
            self.assertEqual(self.get(path)[0],403)
        path=f'/api/projects/{self.p}/conversations/{self.c}/missions/{mid}/offline-demo'
        self.assertEqual(self.get(path)[0],403)
        body=json.dumps({'consent_handle':'e'*32}).encode()
        self.assertEqual(self.get(path,method=b'POST',body=body,
            extra=b'Content-Type: application/json\r\nContent-Length: '+str(len(body)).encode()+b'\r\n')[0],403)
        del self.server._project_read_only_fixture
        del self.server._project_mission_handoff_fixture
        self.assertTrue(hand.execution_isolated(self.server))
        self.assertEqual(self.get('/api/autonomous')[0],403)
        with self.assertRaises(ValueError):experience_journal.ExperienceReader(self.f.path)
        self.assertEqual(self.snap(),before);self.no_quota()

    def test_04_proof_fail_closed(self):
        self.prepared();before=self.snap();p=self.a.proof
        def window(q,key,**kw):
            return replace(q,windows=tuple(replace(w,**kw) if w.metric==key else w for w in q.windows))
        bad=(
            replace(p,model='other'),replace(p,project_id=self.q),replace(p,goal_sha256='0'*64),
            replace(p,export_approved=False),replace(p,data_class='LOCAL'),replace(p,synthetic_only=False),
            replace(p,export_scope='OTHER'),replace(p,export_approval_id=self.a.consent_id),
            replace(p,account=replace(p.account,account_id=ident('foreign'))),
            replace(p,account=replace(p.account,config_sha256='0'*64)),
            replace(p,account=replace(p.account,entitlement='PAID')),
            replace(p,route=replace(p.route,tier='TRIAL')),replace(p,route=replace(p.route,zero_price=False)),
            replace(p,route=replace(p.route,no_fallback=False)),replace(p,route=replace(p.route,route_id='local')),
            replace(p,route=replace(p.route,eligible=None)),replace(p,as_of=p.as_of-60,expires=p.as_of-30),
            replace(p,input_upper=True),replace(p,total_upper=32769),replace(p,total_upper=4096),
            replace(p,account=replace(p.account,shared=window(p.account.shared,'rpm',used=8))),
            replace(p,account=replace(p.account,account=window(p.account.account,'tpm',used=7999))),
            replace(p,route=replace(p.route,model=window(p.route.model,'rpd',used=10))),
            replace(p,route=replace(p.route,model=window(p.route.model,'rpd',applicability='UNKNOWN'))),
            replace(p,account=replace(p.account,shared=replace(p.account.shared,complete=False))),
        )
        with patch.object(self.store,'_scope',side_effect=AssertionError('root touched')) as root, patch.object(hand,'_workspace',side_effect=AssertionError('workspace touched')) as workspace:
            for proof in bad:
                a=replace(self.a,proof=proof);self.x.a=a
                with self.assertRaises((ScopeError,ValueError)):
                    execution._current(execution.GeminiTurnBinding(self.x,a),bound=False)
            for export in (replace(self.a.export,approved=False),replace(self.a.export,data_class='LOCAL'),
                           replace(self.a.export,goal_sha256='0'*64),replace(self.a.export,expires_ns=1)):
                a=replace(self.a,export=export);self.x.a=a;self.x.export=export
                with self.assertRaises((ScopeError,ValueError)):
                    execution._current(execution.GeminiTurnBinding(self.x,a),bound=False)
            self.x.a=self.a;self.x.export=replace(self.a.export)
            with self.assertRaises(ScopeError):
                execution._current(execution.GeminiTurnBinding(self.x,self.a),bound=False)
            self.x.export=self.a.export
            root.assert_not_called();workspace.assert_not_called()
        self.x.a=self.a
        self.assertEqual(self.x.calls,0);self.assertEqual(self.snap(),before);self.no_quota()

    def test_05_stop_before_claim(self):
        self.prepared();before=self.snap();raw=self.f.path.read_bytes();anchor=self.f.marker.read_bytes()
        stop_signal.request(self.f.workspace);authority.request_emergency_stop()
        self.assertEqual(execution.claim_gemini_turn(self.eb,self.a),execution.HOLD)
        self.assertEqual(self.x.calls,0);self.assertEqual(self.f.path.read_bytes(),raw)
        self.assertEqual(self.f.marker.read_bytes(),anchor);self.assertEqual(self.snap(),before)

    def test_06_consumption_loss_sticky(self):
        self.prepared();before=self.snap();self.x.lose=True
        self.assertEqual(execution.claim_gemini_turn(self.eb,self.a),execution.UNCERTAIN)
        self.x.lose=False
        self.assertEqual(execution.claim_gemini_turn(self.eb,self.a),execution.UNCERTAIN)
        self.assertEqual(self.x.calls,1);self.assertEqual(self.snap(),before)

    def test_07_anchor_failure(self):
        self.prepared();raw=self.f.path.read_bytes()
        with patch.object(host,'write_anchor',side_effect=OSError('synthetic anchor failure')) as write:
            self.assertEqual(execution.claim_gemini_turn(self.eb,self.a),execution.UNCERTAIN)
            write.assert_called_once()
        self.assertTrue(self.f.pin._failed);self.assertEqual(self.f.path.read_bytes(),raw)
        self.assertNotEqual(execution.claim_gemini_turn(self.eb,self.a).status,'CLAIMED')

    def test_08_readback_loss(self):
        self.prepared();old=self.f.marker.read_bytes();original=host.read_transaction
        def fail(path,**kw):
            if kw.get('require_reference') and kw.get('fixture') is self.f.pin:
                raise OSError('synthetic unavailable positive readback')
            return original(path,**kw)
        with patch.object(host,'read_transaction',side_effect=fail):
            self.assertEqual(execution.claim_gemini_turn(self.eb,self.a),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed);self.assertNotEqual(self.f.marker.read_bytes(),old)
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(json.loads(db.execute('SELECT payload FROM agent_missions').fetchone()[0])['status'],'running')
            self.assertEqual(db.execute('SELECT count(*) FROM project_agent_execution_claim').fetchone(),(1,))
            self.assertEqual(db.execute('SELECT count(*) FROM executions').fetchone(),(0,))
        self.assertNotEqual(execution.claim_gemini_turn(self.eb,self.a).status,'CLAIMED');self.assertEqual(self.x.calls,1)
