"""Actual fresh SOFTWARE A0 + A1 selected claim; no model/dispatch."""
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
from autonomous_ready import SOFTWARE_GOAL, SOFTWARE_LIMITS
import project_mission_software_schema as sw_schema
from test_software_policy_bootstrap import Owner as BootstrapOwner, SOFTWARE_SHA, LEGACY_SHA
from project_native_transaction_owner import enable_fixture
import experience_journal

class EnableOwner(host.SoftwareEnableOwner):
    def __init__(self,a):self.a=a;self.calls=0
    def approved_enable(self):return self.a
    def observe_enable(self):return replace(self.a)
    def consume(self,a):
        self.calls+=1
        return host.EnableReceipt(a,'SPENT') if a is self.a and self.calls==1 else None

class ClaimOwner(execution.Owner):
    def __init__(self,a):
        super().__init__();self.a=a;self.calls=0;self.lose=False
    def approved_execution(self):return self.a
    def observe_execution(self):return replace(self.a,session=self.a.binding.owner.observe_session())
    def consume_execution(self,a):
        self.calls+=1
        if self.lose:return None
        return execution.SoftwareClaimSpent(a) if self.calls==1 and a is self.a else None

class SoftwareClaimTests(unittest.TestCase):
    wire=ProjectReadOnlyTests.wire
    response=ProjectReadOnlyTests.response
    get=ProjectReadOnlyTests.get
    def setUp(self):
        stack=self.enterContext(ExitStack());self.stack=stack
        self.addCleanup(sys.modules.pop,'app',None)
        self.f=BootstrapOwner(self)
        self.f.latch=authority._STOP;self.f.observe=self.f.observe_identity
        self.boot=host.bootstrap_software(self.f,self.f.a);self.f.pin=self.boot.pin
        self.enable_approval=host.EnableApproval('1'*32,self.f.identity,self.boot.anchor_sha256,self.boot.ledger_sha256,'ABSENT',time.monotonic_ns()+60_000_000_000)
        self.enable_owner=EnableOwner(self.enable_approval)
        enable_fixture(self.f.pin,self.enable_approval,self.enable_owner)
        self.assertEqual(self.f.pin.mode,2)
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            self.assertEqual(db._before.ledger_sha256,self.boot.ledger_sha256)
            self.assertEqual(sw_schema.state(db,self.f.pin)[1:],((),(),(),(),(),()))
        self.assertEqual(self.enable_owner.calls,1)
        (self.f.workspace/'autonomous').mkdir(mode=0o700)
        self.roots=Roots(self.f.workspace);self.exclusion=self.roots.verify(str(self.f.workspace))
        self.store=ProtectedFixtureStore(self.f.pin,self.roots,(self.exclusion,))
        self.p=self.store.create_project('Atlas','p0').id;self.q=self.store.create_project('Peer','p1').id
        self.c=self.store.create_conversation(self.p,'Same name').id;self.d=self.store.create_conversation(self.q,'Same name').id
        self.rev=self.store.save_draft(self.p,self.c,0,SOFTWARE_GOAL).revision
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
        g.diagnostic=lambda _: "synthetic diagnostic"
        if getattr(self,'REAL_LOCAL_MODULES',False):
            stubs.pop('quotas');stubs.pop('benchmark_policy');g.diagnostic=checked
            stubs['model_registry']=ModuleType('model_registry')
            stubs['model_registry'].load=lambda:{'catalog':{}}
        stack.enter_context(patch.dict(sys.modules,stubs))
        import autonomous_engine as ae
        if getattr(self,'REAL_LOCAL_MODULES',False):
            stubs['model_registry'].load=forbidden
            for key in ('reserve','reserve_external_mission'):
                stack.enter_context(patch.object(ae.tools.quotas,key,side_effect=forbidden))
        import app
        self.ae=ae;self.app=app;self.app._session_token='synthetic-stop-token';self.app._closing=False
        self.server=app.LocalServer.__new__(app.LocalServer)
        self.clock=__import__("test_stop_admission").FakeClock()
        self.server._project_read_only_fixture=read_http._bind_fixture(self.store)
        self.server._project_draft_fixture=draft_http._bind_fixture(self.server._project_read_only_fixture)
        self.selected=goal.GoalSelection(self.p,self.c,self.rev,mh.digest(SOFTWARE_GOAL),'SOFTWARE')
        self.g=goal._bind_fixture(GoalOwner(self,self.selected))
        self.o=Owner(self,self.g);self.o.a=replace(self.o.a,limits=SOFTWARE_LIMITS,mission_id=__import__('uuid').uuid4().hex)
        if getattr(self,'REAL_LOCAL_MODULES',False):
            import uuid
            self.o.a=replace(self.o.a,mission_id=uuid.uuid4().hex,approval_id=uuid.uuid4().hex)
        self.b=hand._bind_software(self.o,self.g,self.o.a)
        self.folder=self.f.workspace/'autonomous'/self.o.a.mission_id
        for obj,key in ((storage_paths,'workspace_data'),):
            self.ambient=stack.enter_context(patch.object(obj,key,side_effect=forbidden));self.addCleanup(self.ambient.assert_not_called)
    def snap(self):
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            # Independent literal domain/hash framing for both anchor components.
            digest=hashlib.sha256(b'NAZERA/project-mission-software-delivery/1\nNAZERA/project-metadata/1\n')
            def encode(v):return json.dumps(v,ensure_ascii=True,allow_nan=False,separators=(',',':'),sort_keys=True).encode('ascii')+b'\n'
            def typed(row):
                return [['null',None] if v is None else ['integer',v] if type(v) is int else ['real',v.hex()] if type(v) is float else ['text',v] for v in row]
            for row in sorted(PROJECT_CATALOG,key=lambda x:x[:3]):digest.update(encode(['schema',row[2],typed(row)]))
            for table,order in (('project_scope_version','version'),('projects','id COLLATE BINARY'),
                                ('conversations','project_id COLLATE BINARY,id COLLATE BINARY'),
                                ('conversation_messages','project_id COLLATE BINARY,conversation_id COLLATE BINARY,seq')):
                for row in db.execute('SELECT * FROM '+table+' ORDER BY '+order):digest.update(encode(['row',table,typed(row)]))
            digest.update(encode(['policy_identity',SOFTWARE_SHA]))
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
            return db._before,rows,sw_schema.state(db,self.f.pin)
    def prepared(self):
        r=hand.prepare_ready(self.b,self.o.a)
        self.assertEqual((r.status,r.mode,r.execution,r.operational_authority),('READY','demo','HOLD_NOT_STARTED',False))
        pair,_,state=self.snap()
        c=mh.Claim(*state[1][0]);a=mh.Association(*state[4][0])
        permit=self.o.read(c)
        self.a=execution.SoftwareClaimApproval(self.b,c,a,permit,'e'*32,self.o.observe_session(),
            time.monotonic_ns()+60_000_000_000,pair,hashlib.sha256(self.f.marker.read_bytes()).hexdigest(),SOFTWARE_SHA,sw_schema.SOURCE_SHA256)
        self.x=ClaimOwner(self.a);self.eb=execution.bind_software_claim(self.x,self.a)
        return r

    def test_01_actual_ready_claim_narrow_grant(self):
        r=self.prepared();before=self.snap()
        raw=(self.folder/'mission.md').read_bytes();st=(self.folder/'mission.md').stat()
        self.assertEqual(raw,SOFTWARE_GOAL.encode())
        v=execution.claim_software(self.eb,self.a)
        self.assertEqual((v.status,v.execution,v.mission_id,v.operational_authority),('CLAIMED','HOLD_NO_DISPATCH',r.mission_id,False))
        pair,rows,state=self.snap();self.assertEqual(rows,before[1])
        self.assertEqual(state[1],before[2][1]);self.assertEqual(state[4],before[2][4])
        self.assertNotEqual(pair,before[0]);self.assertEqual(host._decode_anchor(self.f.marker.read_bytes()),pair)
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            m=json.loads(db.execute('SELECT payload FROM agent_missions').fetchone()[0])
            self.assertEqual((m['id'],m['status'],m['mode'],m['director'],m['local_model']),(r.mission_id,'running','demo','local','fixture-inert'))
            self.assertEqual(m['limits'],dict(zip(('steps','local','cloud','tool','seconds'),SOFTWARE_LIMITS)))
            self.assertEqual(m['used'],dict(steps=0,local=0,cloud=0,tool=0))
            self.assertEqual(db.execute('SELECT capabilities,routes,cloud_data,actions,calls,tokens,seconds FROM grants').fetchall(),
                [('["software_publish_v1"]','[]','[]',1,0,0,180)])
            self.assertEqual(db.execute('SELECT policy FROM control').fetchall(),[(SOFTWARE_SHA,)])
            self.assertEqual(db.execute('SELECT policy FROM grants').fetchall(),[(SOFTWARE_SHA,)])
            self.assertEqual(db.execute('SELECT owner,kind FROM execution_activity').fetchall(),[(r.mission_id,'autonomous')])
            self.assertEqual(db.execute('SELECT kind FROM agent_events ORDER BY seq').fetchall(),[('created',),('started',)])
            self.assertEqual(db.execute('SELECT count(*) FROM executions').fetchone(),(0,))
        self.assertEqual((self.folder/'mission.md').read_bytes(),raw)
        self.assertEqual((self.folder/'mission.md').stat().st_ino,st.st_ino)
        self.assertFalse((self.folder/'steps').exists());self.assertEqual(self.x.calls,1)
        self.assertNotEqual(execution.claim_software(self.eb,self.a).status,'CLAIMED')
        self.assertEqual(self.x.calls,1);self.assertEqual(self.snap(),(pair,rows,state))
        print('ACTUAL CLAIMED/HOLD_NO_DISPATCH: two events, one grant/activity, zero executions; both independent digests',pair)


    def test_02_wrong_scope_policy_and_source(self):
        self.prepared();before=self.snap()
        self.assertEqual(hashlib.sha256((Path(__file__).parent.parent/'software_csv_validator.py').read_bytes()).hexdigest(),self.a.source_sha256)
        with patch.object(self.store,'_scope',side_effect=AssertionError('root touched')) as root, patch.object(hand,'_workspace',side_effect=AssertionError('workspace touched')) as workspace:
            for a in (None,replace(self.a),replace(self.a,policy_sha256=LEGACY_SHA),
                      replace(self.a,source_sha256='0'*64),replace(self.a,recipe='other'),
                      replace(self.a,claim=replace(self.a.claim,project_id=self.q)),
                      replace(self.a,claim=replace(self.a.claim,conversation_id=self.d)),
                      replace(self.a,claim=replace(self.a.claim,mission_id='c'*32))):
                self.assertEqual(execution.claim_software(self.eb,a),execution.HOLD)
            for a in (replace(self.a,policy_sha256=LEGACY_SHA),replace(self.a,source_sha256='0'*64),
                      replace(self.a,claim=replace(self.a.claim,project_id=self.q),
                              permit=replace(self.a.permit,claim=replace(self.a.claim,project_id=self.q)))):
                self.x.a=a
                with self.assertRaises(ScopeError):execution._current(execution.SoftwareClaimBinding(self.x,a),bound=False)
            self.x.a=self.a
            self.assertEqual(execution.claim_selected(self.eb,self.a),execution.HOLD)
            root.assert_not_called();workspace.assert_not_called()
        with patch.object(self.app,'_session_token','different'):
            self.assertEqual(execution.claim_software(self.eb,self.a),execution.HOLD)
        self.assertEqual(self.x.calls,0);self.assertEqual(self.snap(),before)

    def test_03_stale_draft_and_c_orphan(self):
        self.prepared()
        self.server._adaptive_budget_preview_fixture=None
        self.assertEqual(execution.claim_software(self.eb,self.a),execution.HOLD)
        del self.server._adaptive_budget_preview_fixture
        self.store.save_draft(self.p,self.c,self.rev,'changed')
        before=self.snap();self.assertEqual(execution.claim_software(self.eb,self.a),execution.HOLD)
        self.assertEqual(self.x.calls,0);self.assertEqual(self.snap(),before)

    def test_04_no_dispatch_and_exact_register_grant(self):
        r=self.prepared()
        actual=sc.SecurityControl.register_grant
        calls=[]
        def checked(control,grant):
            calls.append(grant)
            for bad in (replace(grant,policy_version=sc.POLICY.version),replace(grant,capabilities=frozenset(('calculate',))),
                        replace(grant,routes=frozenset(('local',))),replace(grant,actions=2),replace(grant,calls=1),
                        replace(grant,mission_id='f'*32)):
                with self.assertRaises(sc.SecurityDenied):actual(control,bad)
            with self.assertRaises(sc.SecurityDenied):control._insert_grant(control._connection,grant)
            return actual(control,grant)
        with patch.object(sc.SecurityControl,'register_grant',checked):
            self.assertEqual(execution.claim_software(self.eb,self.a).status,'CLAIMED')
        self.assertEqual(len(calls),1)
        before=self.snap()
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            ledger=sc.SecurityControl.in_transaction(db)
            req=sc.ExecutionRequest.create(r.mission_id,'software_publish_v1',{})
            for fn,args in ((ledger.authorize,(req,)),(ledger.reserve,(req,)),(ledger.dispatch,(None,req)),
                            (ledger.begin_transport,('e'*32,r.mission_id,'',False)),
                            (ledger.bind_effect,('e'*32,r.mission_id,'',{}))):
                with self.assertRaises(sc.SecurityDenied):fn(*args)
        for fn,args in ((self.ae.begin_decision,(r.mission_id,)),(self.ae.admit_decision,(r.mission_id,'local','',True)),
                        (self.ae.workspace,(r.mission_id,)),(self.ae.start,(r.mission_id,)),
                        (self.ae.run_loop,(r.mission_id,))):
            with self.assertRaises(sc.SecurityDenied):fn(*args)
        with self.assertRaises(sc.SecurityDenied):
            host.connect(self.f.path,must_exist=True,fixture=self.f.pin,component='software_claim')
        self.assertEqual(self.snap(),before)

    def test_05_stop_before_claim(self):
        self.prepared();before=self.f.marker.read_bytes()
        authority._STOP.set()
        self.assertEqual(execution.claim_software(self.eb,self.a),execution.HOLD)
        self.assertEqual(self.x.calls,0);self.assertEqual(self.f.marker.read_bytes(),before)

    def test_06_consumption_loss_poison(self):
        self.prepared();before=self.f.marker.read_bytes()
        self.x.lose=True
        self.assertEqual(execution.claim_software(self.eb,self.a),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed);self.assertEqual(self.f.marker.read_bytes(),before)
        self.assertNotEqual(execution.claim_software(self.eb,self.a).status,'CLAIMED')
        self.assertEqual(self.x.calls,1)

    def test_07_anchor_loss_after_publication(self):
        self.prepared();before=self.f.marker.read_bytes()
        actual=host.write_anchor
        def fail(path,pair):
            actual(path,pair);raise OSError('synthetic after anchor loss')
        with patch.object(host,'write_anchor',fail):
            self.assertEqual(execution.claim_software(self.eb,self.a),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed);self.assertNotEqual(self.f.marker.read_bytes(),before)
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM grants').fetchone(),(0,))
        self.assertNotEqual(execution.claim_software(self.eb,self.a).status,'CLAIMED')
        self.assertEqual(self.x.calls,1)

    def test_08_actual_commit_readback_loss(self):
        self.prepared()
        actual=host.read_transaction
        from contextlib import contextmanager
        @contextmanager
        def fail(*a,**kw):
            with actual(*a,**kw) as db:
                if db.execute('SELECT count(*) FROM grants').fetchone()==(1,):
                    raise OSError('actual commit readback loss')
                yield db
        with patch.object(host,'read_transaction',fail):
            self.assertEqual(execution.claim_software(self.eb,self.a),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed)
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT policy FROM grants').fetchall(),[(SOFTWARE_SHA,)])
            self.assertEqual(db.execute('SELECT count(*) FROM executions').fetchone(),(0,))
        self.assertNotEqual(execution.claim_software(self.eb,self.a).status,'CLAIMED')
        self.assertEqual(self.x.calls,1)

class EnableOnlyTests(unittest.TestCase):
    def fresh(self):
        f=BootstrapOwner(self);r=host.bootstrap_software(f,f.a)
        a=host.EnableApproval('1'*32,f.identity,r.anchor_sha256,r.ledger_sha256,'ABSENT',time.monotonic_ns()+60_000_000_000)
        return f,r,a
    def test_09_enable_wrong_scalar(self):
        f,r,a=self.fresh();before=f.marker.read_bytes()
        bad=replace(a,ledger_sha256='0'*64);o=EnableOwner(bad)
        with self.assertRaises(ScopeError):enable_fixture(r.pin,bad,o)
        self.assertEqual(o.calls,0);self.assertEqual(r.pin.mode,1);self.assertTrue(r.pin._failed)
        self.assertEqual(f.marker.read_bytes(),before)
        with closing(sqlite3.connect(f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute("SELECT name FROM sqlite_schema WHERE name='projects'").fetchall(),[])
    def test_10_enable_consumption_loss(self):
        f,r,a=self.fresh();before=f.marker.read_bytes()
        class Lost(EnableOwner):
            def consume(self,a):self.calls+=1;return None
        o=Lost(a)
        with self.assertRaises(ScopeError):enable_fixture(r.pin,a,o)
        self.assertEqual(o.calls,1);self.assertEqual(r.pin.mode,1);self.assertTrue(r.pin._failed)
        self.assertEqual(f.marker.read_bytes(),before)
        with self.assertRaises(ScopeError):enable_fixture(r.pin,a,o)
        self.assertEqual(o.calls,1)
