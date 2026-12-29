"""Fresh synthetic A0 proof, no selected mission or actual dispatch."""
import hashlib
import json
import os
import sqlite3
import tempfile
import time
import unittest
from contextlib import closing, ExitStack, contextmanager
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from types import ModuleType, SimpleNamespace
import sys
import security_state as host
import security_control as sc
import research_execution_policy as sp
import profile_guard
import execution_authority as authority
from project_mission_execution_schema import CLASSIC
from project_native_transaction_owner import ProtectedFixtureStore

RESEARCH_SHA='e6037041f36e03b1d1656de3949fc7d7cccaafdeefadf97914ade11e45aab570'
LEGACY_SHA='a164bafd949c42a2ae158f144c63dab18b6084456ddd611f1606cd949e7f7225'
def digest(raw):return hashlib.sha256(raw).hexdigest()
def fid(p):
    s=p.lstat()
    return s.st_dev,s.st_ino,s.st_uid
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('ascii')
def reference(db):
    h=hashlib.sha256()
    for table in ('control','grants','executions','execution_activity'):
        h.update(json.dumps(tuple(db.execute('SELECT sql FROM sqlite_master WHERE name=?',(table,)).fetchone()),ensure_ascii=True).encode()+b'\n')
        for row in db.execute('SELECT * FROM '+table+' ORDER BY 1'):
            h.update(json.dumps(tuple(row),ensure_ascii=True,allow_nan=False,separators=(',',':')).encode()+b'\n')
    return h.hexdigest()

class ResearchBootstrapTestOwner(host.ResearchBootstrapOwner):
    def __init__(self,test):
        self.temp=tempfile.TemporaryDirectory(prefix='nz525-')
        test.addCleanup(self.close)
        self.profile=Path(self.temp.name)/'profile';self.workspace=self.profile/'workspace'
        self.path=self.workspace/'studio.sqlite';self.marker=host.anchor_path(self.path)
        self.handles={}
        for p in (self.profile,self.workspace):
            p.mkdir(mode=0o700);profile_guard.acquire(p);self.handles[p]=profile_guard._HANDLES[str(p)]
        fd=os.open(self.path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
        self.identity=self.observe_identity()
        self.a=host.ResearchBootstrapApproval(__import__('uuid').uuid4().hex,self.identity,RESEARCH_SHA,
                    digest(canonical(sorted(CLASSIC,key=lambda r:r[:3]))),
                    time.monotonic_ns()+60_000_000_000,authority._STOP)
        self.calls=0;self.lose=False;self.on_consume=None
    def observe_identity(self):
        locks=[]
        for p,fd in self.handles.items():
            assert profile_guard._HANDLES[str(p)]==fd
            st=os.fstat(fd)
            locks.append((str(p),fd,st.st_dev,st.st_ino,st.st_uid))
        return host.FixtureIdentity(str(self.profile),str(self.workspace),str(self.path),fid(self.profile),fid(self.workspace),fid(self.path),tuple(locks),sp.POLICY_NAME)
    def approved_bootstrap(self):return self.a
    def observe_bootstrap(self):return replace(self.a)
    def consume_bootstrap(self,a):
        self.calls+=1
        assert a is self.a and self.path.stat().st_size==0 and not self.marker.exists()
        assert host._BOUNDED_FIXTURES[str(self.path)].identity is self.identity
        if self.on_consume:self.on_consume()
        return None if self.lose or self.calls!=1 else host.ResearchBootstrapSpent(a,'SPENT')
    def close(self):
        pin=host._BOUNDED_FIXTURES.get(str(self.path))
        if pin:pin.poison()
        for p,fd in self.handles.items():
            if profile_guard._HANDLES.get(str(p))==fd:
                del profile_guard._HANDLES[str(p)];os.close(fd)
        self.temp.cleanup()
        if pin:host.retire_bounded_fixture(pin)
        authority._STOP.clear()

class ResearchBootstrapTests(unittest.TestCase):
    def fresh(self):return ResearchBootstrapTestOwner(self)
    def refused(self,fn,*a,**kw):
        with self.assertRaises(sc.SecurityDenied):fn(*a,**kw)
    def assert_actual(self,o,r):
        self.assertIs(type(r),host.ResearchBootstrapReceipt)
        self.assertIs(r.pin,host._BOUNDED_FIXTURES[str(o.path)])
        self.assertEqual((r.pin.mode,r.status,r.operational_status),(1,'RESEARCH_IDENTITY_BOOTSTRAP_VERIFIED','HOLD_NO_ENABLE_NO_CLAIM'))
        self.assertEqual(r.policy_sha256,RESEARCH_SHA)
        with closing(sqlite3.connect(o.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(frozenset(db.execute('SELECT type,name,tbl_name,sql FROM sqlite_schema')),CLASSIC)
            self.assertEqual(db.execute('SELECT * FROM control').fetchall(),[(1,RESEARCH_SHA,0)])
            for t in ('grants','executions','execution_activity','missions'):
                self.assertEqual(db.execute('SELECT COUNT(*) FROM '+t).fetchone(),(0,))
            self.assertEqual(reference(db),r.ledger_sha256)
        raw=o.marker.read_bytes()
        self.assertEqual(json.loads(raw),{'schema':1,'sha256':r.ledger_sha256})
        self.assertEqual(digest(raw),r.anchor_sha256)
        print('A0',r.policy_sha256,r.ledger_sha256,r.anchor_sha256,'mode1 zero grants executions activity missions')
    def test_01_policy_exact(self):
        independent={'argument_bytes':2048,'artifact_limits':[6,16384,65536],
            'capabilities':['research_publish_v1'],'classes':['LOCAL'],'cloud_data':[],
            'external':[],'input_limits':[4096,2],'limits':[1,0,0,180],
            'metadata_policy':'PROJECT_MISSION_RESEARCH_DELIVERY_V1','mission_limits':[4,0,0,1,180],
            'model_calls':[],'operation_limits':[5,0,5],'recipe':'RESEARCH_BIBLIOGRAPHY_V1',
            'references':0,'routes':[],'scope':'P_RESTRICTED_SYNTHETIC','version':'execution/research-bibliography-fixture/1.0'}
        self.assertEqual(canonical(independent),sp.CANONICAL)
        self.assertEqual((len(sp.CANONICAL),digest(sp.CANONICAL),sc.POLICY.identity),(475,RESEARCH_SHA,LEGACY_SHA))
        self.assertNotIn('research_publish_v1',sc.CAPABILITIES)
        self.assertIn('research',sc.EXTERNAL)
        import software_execution_policy
        self.assertEqual(software_execution_policy.IDENTITY,'6fb1e1ec044e1e1bab630d3709d691fb5c890e6cc0ad2deebc9ada649ff36aa9')
    def test_02_real_bootstrap(self):
        o=self.fresh()
        seen=[]
        actual=host.write_anchor
        def observed(path,ledger):
            self.assertIs(host._BOUNDED_FIXTURES[str(path)].identity,o.identity)
            self.assertFalse(o.marker.exists());self.assertIsInstance(ledger,str)
            seen.append(ledger);return actual(path,ledger)
        with patch.object(host,'write_anchor',observed):r=host.bootstrap_research(o,o.a)
        self.assertEqual(seen,[r.ledger_sha256]);self.assertEqual(o.calls,1)
        self.assert_actual(o,r)
        self.refused(host.bootstrap_research,o,o.a)
        self.assertEqual(o.calls,1)
    def test_03_wrong_identity_and_preexisting(self):
        o=self.fresh();original=o.a
        for bad in (replace(original,policy_sha256=LEGACY_SHA),
                    replace(original,catalogue_sha256='0'*64),
                    replace(original,expires_ns=1)):
            o.a=bad
            self.refused(host.bootstrap_research,o,bad)
        o.a=original
        self.refused(host.FixturePin,o.identity,1,o.observe_identity,stop_latch=authority._STOP)
        self.assertEqual(o.path.stat().st_size,0);self.assertEqual(o.calls,0)
        self.assertNotIn(str(o.path),host._BOUNDED_FIXTURES)
        with closing(sqlite3.connect(o.path)) as db,db:db.execute('CREATE TABLE foreign_table(x)')
        self.refused(host.bootstrap_research,o,o.a)
        self.assertEqual(o.calls,0);self.assertFalse(o.marker.exists())
    def test_04_ambient_raw_denial_before_anchor_and_after(self):
        o=self.fresh()
        def verify_denial():
            pin=host._BOUNDED_FIXTURES[str(o.path)]
            self.refused(sc.SecurityControl,o.path)
            self.refused(sc.SecurityControl.initialize,o.path)
            self.refused(host.connect,o.path)
            self.refused(host.connect,o.path,must_exist=True,fixture=pin,component='research_bootstrap')
            self.refused(host.connect,o.path,must_exist=True,fixture=pin,component='enable')
            with closing(sqlite3.connect(o.path)) as raw:
                raw.execute('BEGIN IMMEDIATE')
                self.refused(sc.SecurityControl.in_transaction,raw,install=True)
                raw.rollback()
            self.refused(host.deny_research_workspace,o.workspace)
            self.assertFalse(o.marker.exists())
        o.on_consume=verify_denial
        r=host.bootstrap_research(o,o.a)
        self.assert_actual(o,r)
        self.refused(sc.SecurityControl,o.path)
        self.refused(host.connect,o.path,must_exist=True,fixture=r.pin,component='enable')
        self.refused(host.connect,o.path,must_exist=True,fixture=r.pin,component='research_bootstrap')
        with self.assertRaises(sc.SecurityDenied):
            with host.read_transaction(o.path,fixture=r.pin):pass
        with self.assertRaises(Exception):ProtectedFixtureStore(r.pin)
        self.refused(host.deny_research_workspace,o.workspace)
        # Real engine entry guards: unrelated module imports inert; no runtime calls.
        names=('autonomous_tools','gemini_api','quotas','python_lab','external_providers','tool_ecosystem','data_engine','semantic_memory','export_guard','benchmark_policy','intelligence_lab','engineering_execution','capacity','specialist_tools')
        stubs={n:ModuleType(n) for n in names}
        stubs['autonomous_tools'].CAPABILITIES={}
        def forbidden(*a,**kw):raise AssertionError('unrelated effect')
        stubs['benchmark_policy'].delivery=forbidden
        stubs['quotas'].QuotaError=type('QuotaError',(Exception,),{})
        with patch.dict(sys.modules,stubs):
            import engine,autonomous_engine as ae
            with patch.object(engine,'workspace_data',lambda:o.workspace):
                self.refused(engine.workspace,'a'*12);self.refused(engine.create,None,None,None)
                self.refused(engine.all_missions);self.refused(engine.recover);self.refused(engine.start,'a'*12)
            with patch.object(ae.storage_paths,'workspace_data',lambda:o.workspace):
                self.refused(ae.workspace,'a'*32);self.refused(ae.create,None);self.refused(ae.start,'a'*32)
            import app
            closed=[]
            self.refused(app._serve,SimpleNamespace(server_close=lambda:closed.append(True)),SimpleNamespace(workspace=o.workspace))
            self.assertEqual(closed,[True])
        self.assert_actual(o,r)
    def test_05_stop_consumption(self):
        o=self.fresh();o.on_consume=authority._STOP.set
        self.refused(host.bootstrap_research,o,o.a)
        pin=host._BOUNDED_FIXTURES[str(o.path)]
        self.assertTrue(pin._failed);self.assertEqual(o.calls,1)
        self.assertEqual(o.path.stat().st_size,0);self.assertFalse(o.marker.exists())
        self.refused(host.connect,o.path);self.refused(host.bootstrap_research,o,o.a)
    def test_06_lost_consumption(self):
        o=self.fresh();o.lose=True
        self.refused(host.bootstrap_research,o,o.a)
        self.assertTrue(host._BOUNDED_FIXTURES[str(o.path)]._failed)
        self.assertEqual(o.calls,1);self.assertFalse(o.marker.exists())
        self.refused(host.bootstrap_research,o,o.a);self.assertEqual(o.calls,1)
    def test_07_anchor_failure(self):
        o=self.fresh()
        def fail(*a):raise OSError('synthetic publication loss')
        with patch.object(host,'write_anchor',fail):self.refused(host.bootstrap_research,o,o.a)
        self.assertFalse(o.marker.exists())
        self.assertTrue(host._BOUNDED_FIXTURES[str(o.path)]._failed)
        self.refused(host.bootstrap_research,o,o.a);self.assertEqual(o.calls,1)
    def test_08_readback_loss_after_commit(self):
        o=self.fresh()
        actual=host.read_transaction
        @contextmanager
        def fail(*a,**kw):
            with actual(*a,**kw) as db:
                self.assertEqual(db.execute('SELECT policy FROM control').fetchone(),(RESEARCH_SHA,))
                raise OSError('synthetic readback loss')
                yield db
        with patch.object(host,'read_transaction',fail):self.refused(host.bootstrap_research,o,o.a)
        self.assertTrue(o.marker.exists())
        self.assertTrue(host._BOUNDED_FIXTURES[str(o.path)]._failed)
        with closing(sqlite3.connect(o.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT policy FROM control').fetchone(),(RESEARCH_SHA,))
            self.assertEqual(reference(db),json.loads(o.marker.read_bytes())['sha256'])
        self.refused(host.bootstrap_research,o,o.a);self.assertEqual(o.calls,1)
    def test_09_authorizer_gate_and_wrong_control(self):
        o=self.fresh()
        actual=sc.SecurityControl.in_transaction
        def observe(db,**kw):
            for sql in ('CREATE TABLE extra(x)','ATTACH DATABASE \'x\' AS other','INSERT INTO missions VALUES (\'x\',\'y\')'):
                with self.assertRaises(sqlite3.Error):db.cursor().execute(sql)
            control=actual(db,**kw)
            self.refused(control.register_grant,sc.MissionGrant('x',frozenset({'calculate'}),frozenset(),1,0,0,1,time.time()+1))
            self.refused(control.reserve,sc.ExecutionRequest.create('x','research_publish_v1',{}))
            # Direct cross-policy control mutation must be denied by authorizer.
            with self.assertRaises(sqlite3.Error):db.cursor().execute('UPDATE control SET policy=?',(LEGACY_SHA,))
            return control
        with patch.object(sc.SecurityControl,'in_transaction',observe):
            r=host.bootstrap_research(o,o.a)
        self.assert_actual(o,r)

    def test_10_anchor_written_then_failure(self):
        o=self.fresh()
        actual=host.write_anchor
        def fail(path,ledger):
            actual(path,ledger);raise OSError('synthetic after publication loss')
        with patch.object(host,'write_anchor',fail):self.refused(host.bootstrap_research,o,o.a)
        self.assertTrue(o.marker.exists());self.assertTrue(host._BOUNDED_FIXTURES[str(o.path)]._failed)
        saved=o.marker.read_bytes()
        with closing(sqlite3.connect(o.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT name FROM sqlite_schema').fetchall(),[])
        self.refused(host.bootstrap_research,o,o.a);self.assertEqual(o.calls,1)
        self.assertEqual(o.marker.read_bytes(),saved)
    def test_11_lost_marker_and_foreign_pin_no_adoption(self):
        o=self.fresh();r=host.bootstrap_research(o,o.a)
        self.assert_actual(o,r)
        wrong=host.FixturePin.__new__(host.FixturePin)
        wrong._identity=o.identity
        self.refused(host.connect,o.path,must_exist=True,fixture=wrong,component='research_bootstrap')
        o.marker.unlink()  # deliberately missing anchor in disposable negative fixture
        self.refused(sc.SecurityControl,o.path)
        self.refused(host.connect,o.path)
        self.refused(host.bootstrap_research,o,o.a)
        self.assertEqual(o.calls,1);self.assertFalse(o.marker.exists())
        self.assertIs(host._BOUNDED_FIXTURES[str(o.path)],r.pin)

    def test_12_alias_and_lock_drift(self):
        o=self.fresh();r=host.bootstrap_research(o,o.a)
        alias=o.workspace/'alias.sqlite'
        os.link(o.path,alias)
        try:
            self.refused(sc.SecurityControl,alias)
            self.refused(host.connect,alias)
        finally:alias.unlink()
        actual=profile_guard._HANDLES[str(o.workspace)]
        del profile_guard._HANDLES[str(o.workspace)]
        try:self.refused(r.pin.check,o.path)
        finally:profile_guard._HANDLES[str(o.workspace)]=actual
        self.assertTrue(r.pin._failed)

"""Actual fresh RESEARCH A0 + A1 selected claim; no model/dispatch."""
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
from autonomous_ready import RESEARCH_GOAL, RESEARCH_LIMITS
import project_mission_research_schema as sw_schema
BootstrapOwner=ResearchBootstrapTestOwner
from project_native_transaction_owner import enable_fixture
import experience_journal

class EnableOwner(host.ResearchEnableOwner):
    def __init__(self,a):self.a=a;self.calls=0
    def approved_enable(self):return self.a
    def observe_enable(self):return replace(self.a)
    def consume(self,a):
        self.calls+=1
        return host.EnableReceipt(a,'SPENT') if a is self.a and self.calls==1 else None

class ClaimOwner(execution.ResearchClaimOwner):
    def __init__(self,a):
        super().__init__();self.a=a;self.calls=0;self.lose=False
    def approved_execution(self):return self.a
    def observe_execution(self):return replace(self.a,session=self.a.binding.owner.observe_session())
    def consume_execution(self,a):
        self.calls+=1
        if self.lose:return None
        return execution.ResearchClaimSpent(a) if self.calls==1 and a is self.a else None

class ResearchClaimTests(unittest.TestCase):
    wire=ProjectReadOnlyTests.wire
    response=ProjectReadOnlyTests.response
    get=ProjectReadOnlyTests.get
    def setUp(self):
        stack=self.enterContext(ExitStack());self.stack=stack
        self.addCleanup(sys.modules.pop,'app',None)
        self.f=BootstrapOwner(self)
        self.f.latch=authority._STOP;self.f.observe=self.f.observe_identity
        self.boot=host.bootstrap_research(self.f,self.f.a);self.f.pin=self.boot.pin
        self.enable_approval=host.EnableApproval(__import__('uuid').uuid4().hex,self.f.identity,self.boot.anchor_sha256,self.boot.ledger_sha256,'ABSENT',time.monotonic_ns()+60_000_000_000)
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
        self.rev=self.store.save_draft(self.p,self.c,0,RESEARCH_GOAL).revision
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
        self.selected=goal.GoalSelection(self.p,self.c,self.rev,mh.digest(RESEARCH_GOAL),'RESEARCH')
        self.g=goal._bind_fixture(GoalOwner(self,self.selected))
        self.o=Owner(self,self.g);self.o.a=replace(self.o.a,limits=RESEARCH_LIMITS,mission_id=__import__('uuid').uuid4().hex)
        if getattr(self,'REAL_LOCAL_MODULES',False):
            import uuid
            self.o.a=replace(self.o.a,mission_id=uuid.uuid4().hex,approval_id=uuid.uuid4().hex)
        self.b=hand._bind_research(self.o,self.g,self.o.a)
        self.folder=self.f.workspace/'autonomous'/self.o.a.mission_id
        for obj,key in ((storage_paths,'workspace_data'),):
            self.ambient=stack.enter_context(patch.object(obj,key,side_effect=forbidden));self.addCleanup(self.ambient.assert_not_called)
    def snap(self):
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            # Independent literal domain/hash framing for both anchor components.
            digest=hashlib.sha256(b'NAZERA/project-mission-research-delivery/1\nNAZERA/project-metadata/1\n')
            def encode(v):return json.dumps(v,ensure_ascii=True,allow_nan=False,separators=(',',':'),sort_keys=True).encode('ascii')+b'\n'
            def typed(row):
                return [['null',None] if v is None else ['integer',v] if type(v) is int else ['real',v.hex()] if type(v) is float else ['text',v] for v in row]
            for row in sorted(PROJECT_CATALOG,key=lambda x:x[:3]):digest.update(encode(['schema',row[2],typed(row)]))
            for table,order in (('project_scope_version','version'),('projects','id COLLATE BINARY'),
                                ('conversations','project_id COLLATE BINARY,id COLLATE BINARY'),
                                ('conversation_messages','project_id COLLATE BINARY,conversation_id COLLATE BINARY,seq')):
                for row in db.execute('SELECT * FROM '+table+' ORDER BY '+order):digest.update(encode(['row',table,typed(row)]))
            digest.update(encode(['policy_identity',RESEARCH_SHA]))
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
        self.a=execution.ResearchClaimApproval(self.b,c,a,permit,__import__('uuid').uuid4().hex,self.o.observe_session(),
            time.monotonic_ns()+60_000_000_000,pair,hashlib.sha256(self.f.marker.read_bytes()).hexdigest(),RESEARCH_SHA,sw_schema.INPUT_PINS)
        self.x=ClaimOwner(self.a);self.eb=execution.bind_research_claim(self.x,self.a)
        return r

    def test_01_actual_ready_claim_narrow_grant(self):
        r=self.prepared();before=self.snap()
        raw=(self.folder/'mission.md').read_bytes();st=(self.folder/'mission.md').stat()
        self.assertEqual(raw,RESEARCH_GOAL.encode())
        self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest()),(92,'47071b0df58bef66d4be78181a6ed84377dd113290a565f2cdcd35b8b0580f8b'))
        import research_tools
        with patch.object(research_tools,'_metadata_records',side_effect=AssertionError('parser not authorized')) as parser:
            v=execution.claim_research(self.eb,self.a)
        parser.assert_not_called()
        self.assertEqual((v.status,v.execution,v.mission_id,v.operational_authority),('CLAIMED','HOLD_NO_DISPATCH',r.mission_id,False))
        pair,rows,state=self.snap();self.assertEqual(rows,before[1])
        self.assertEqual(state[1],before[2][1]);self.assertEqual(state[4],before[2][4])
        self.assertNotEqual(pair,before[0]);self.assertEqual(host._decode_anchor(self.f.marker.read_bytes()),pair)
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            m=json.loads(db.execute('SELECT payload FROM agent_missions').fetchone()[0])
            self.assertEqual((m['id'],m['status'],m['mode'],m['director'],m['local_model']),(r.mission_id,'running','demo','local','fixture-inert'))
            self.assertEqual(m['limits'],dict(zip(('steps','local','cloud','tool','seconds'),RESEARCH_LIMITS)))
            self.assertEqual(m['used'],dict(steps=0,local=0,cloud=0,tool=0))
            self.assertEqual(db.execute('SELECT capabilities,routes,cloud_data,actions,calls,tokens,seconds FROM grants').fetchall(),
                [('["research_publish_v1"]','[]','[]',1,0,0,180)])
            self.assertEqual(db.execute('SELECT policy FROM control').fetchall(),[(RESEARCH_SHA,)])
            self.assertEqual(db.execute('SELECT policy FROM grants').fetchall(),[(RESEARCH_SHA,)])
            self.assertEqual(db.execute('SELECT owner,kind FROM execution_activity').fetchall(),[(r.mission_id,'autonomous')])
            self.assertEqual(db.execute('SELECT kind FROM agent_events ORDER BY seq').fetchall(),[('created',),('started',)])
            self.assertEqual(db.execute('SELECT count(*) FROM executions').fetchone(),(0,))
        self.assertEqual((self.folder/'mission.md').read_bytes(),raw)
        self.assertEqual((self.folder/'mission.md').stat().st_ino,st.st_ino)
        self.assertFalse((self.folder/'steps').exists());self.assertEqual(self.x.calls,1)
        self.assertNotEqual(execution.claim_research(self.eb,self.a).status,'CLAIMED')
        self.assertEqual(self.x.calls,1);self.assertEqual(self.snap(),(pair,rows,state))
        print('ACTUAL CLAIMED/HOLD_NO_DISPATCH: two events, one grant/activity, zero executions; both independent digests',pair)


    def test_02_wrong_scope_policy_and_source(self):
        self.prepared();before=self.snap()
        with self.assertRaises(ScopeError):execution.bind_research_claim(self.o,self.a)
        self.assertEqual(self.a.input_pins,sw_schema.INPUT_PINS)
        for name,length,sha in self.a.input_pins:
            raw=(Path(__file__).parent.parent/name).read_bytes()
            self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest()),(length,sha))
        with patch.object(self.store,'_scope',side_effect=AssertionError('root touched')) as root, patch.object(hand,'_workspace',side_effect=AssertionError('workspace touched')) as workspace:
            for a in (None,replace(self.a),replace(self.a,policy_sha256=LEGACY_SHA),
                      replace(self.a,input_pins=()),replace(self.a,recipe='other'),
                      replace(self.a,claim=replace(self.a.claim,project_id=self.q)),
                      replace(self.a,claim=replace(self.a.claim,conversation_id=self.d)),
                      replace(self.a,claim=replace(self.a.claim,mission_id='c'*32))):
                self.assertEqual(execution.claim_research(self.eb,a),execution.HOLD)
            for a in (replace(self.a,policy_sha256=LEGACY_SHA),replace(self.a,input_pins=()),
                      replace(self.a,input_pins=tuple((name,float(length),sha) for name,length,sha in self.a.input_pins)),
                      replace(self.a,claim=replace(self.a.claim,project_id=self.q),
                              permit=replace(self.a.permit,claim=replace(self.a.claim,project_id=self.q)))):
                self.x.a=a
                with self.assertRaises(ScopeError):execution._current(execution.ResearchClaimBinding(self.x,a),bound=False)
            self.x.a=self.a
            self.assertEqual(execution.claim_selected(self.eb,self.a),execution.HOLD)
            root.assert_not_called();workspace.assert_not_called()
        with patch.object(self.app,'_session_token','different'):
            self.assertEqual(execution.claim_research(self.eb,self.a),execution.HOLD)
        self.assertEqual(self.x.calls,0);self.assertEqual(self.snap(),before)

    def test_03_stale_draft_and_c_orphan(self):
        self.prepared()
        self.server._adaptive_budget_preview_fixture=None
        self.assertEqual(execution.claim_research(self.eb,self.a),execution.HOLD)
        del self.server._adaptive_budget_preview_fixture
        self.store.save_draft(self.p,self.c,self.rev,'changed')
        before=self.snap();self.assertEqual(execution.claim_research(self.eb,self.a),execution.HOLD)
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
            self.assertEqual(execution.claim_research(self.eb,self.a).status,'CLAIMED')
        self.assertEqual(len(calls),1)
        before=self.snap()
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            ledger=sc.SecurityControl.in_transaction(db)
            req=sc.ExecutionRequest.create(r.mission_id,'research_publish_v1',{})
            for fn,args in ((ledger.authorize,(req,)),(ledger.reserve,(req,)),(ledger.dispatch,(None,req)),
                            (ledger.begin_transport,('e'*32,r.mission_id,'',False)),
                            (ledger.bind_effect,('e'*32,r.mission_id,'',{}))):
                with self.assertRaises(sc.SecurityDenied):fn(*args)
        for fn,args in ((self.ae.begin_decision,(r.mission_id,)),(self.ae.admit_decision,(r.mission_id,'local','',True)),
                        (self.ae.workspace,(r.mission_id,)),(self.ae.start,(r.mission_id,)),
                        (self.ae.run_loop,(r.mission_id,))):
            with self.assertRaises(sc.SecurityDenied):fn(*args)
        with self.assertRaises(sc.SecurityDenied):
            host.connect(self.f.path,must_exist=True,fixture=self.f.pin,component='research_claim')
        self.assertEqual(self.snap(),before)

    def test_05_stop_before_claim(self):
        self.prepared();before=self.f.marker.read_bytes()
        status,_,body=self.response('/api/security/emergency-stop',token=b'synthetic-stop-token',method=b'POST',extra=b'Content-Type: application/json\r\nContent-Length: 2\r\n',body=b'{}')
        self.assertEqual(status,202);self.assertTrue(authority._STOP.is_set())
        self.assertEqual(json.loads(body)['persistence'],'PERSISTENCE_UNCONFIRMED')
        self.assertEqual(execution.claim_research(self.eb,self.a),execution.HOLD)
        self.assertEqual(self.x.calls,0);self.assertEqual(self.f.marker.read_bytes(),before)

    def test_06_consumption_loss_poison(self):
        self.prepared();before=self.f.marker.read_bytes()
        self.x.lose=True
        self.assertEqual(execution.claim_research(self.eb,self.a),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed);self.assertEqual(self.f.marker.read_bytes(),before)
        self.assertNotEqual(execution.claim_research(self.eb,self.a).status,'CLAIMED')
        self.assertEqual(self.x.calls,1)

    def test_07_anchor_loss_after_publication(self):
        self.prepared();before=self.f.marker.read_bytes()
        actual=host.write_anchor
        def fail(path,pair):
            actual(path,pair);raise OSError('synthetic after anchor loss')
        with patch.object(host,'write_anchor',fail):
            self.assertEqual(execution.claim_research(self.eb,self.a),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed);self.assertNotEqual(self.f.marker.read_bytes(),before)
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM grants').fetchone(),(0,))
        self.assertNotEqual(execution.claim_research(self.eb,self.a).status,'CLAIMED')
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
            self.assertEqual(execution.claim_research(self.eb,self.a),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed)
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT policy FROM grants').fetchall(),[(RESEARCH_SHA,)])
            self.assertEqual(db.execute('SELECT count(*) FROM executions').fetchone(),(0,))
        self.assertNotEqual(execution.claim_research(self.eb,self.a).status,'CLAIMED')
        self.assertEqual(self.x.calls,1)

    def test_11_wrong_category_and_unclassified_routes(self):
        self.prepared();before=self.snap()
        original=self.g.approval
        wrong=replace(original,selection=replace(original.selection,category='ENGINEERING'))
        self.assertEqual(hand.prepare_ready(self.b,replace(self.o.a,goal=goal.GoalBinding(self.g.owner,wrong))),hand.HOLD)
        self.assertFalse(hasattr(self.a,'run_sha256'))
        with patch.object(self.ae,'get',side_effect=AssertionError('ambient read')):
            for path in ('/','/api/projects','/api/autonomous','/static/ui.js'):
                status,_,_=self.response(path,token=b'synthetic-stop-token')
                self.assertNotEqual(status,200)
        with patch.object(self.app,'_consume_pair',side_effect=AssertionError('pairing attempted')) as consume:
            status,_,_=self.response('/api/security/pair',token=None,method=b'POST',extra=b'Origin: http://localhost:8773\r\nContent-Type: application/json\r\nContent-Length: 12\r\n',body=b'{"code":"x"}')
            self.assertEqual(status,403);consume.assert_not_called()
        # Classification remains after markers removed.
        read=self.server._project_read_only_fixture
        del self.server._project_read_only_fixture
        try:self.assertEqual(self.response('/api/projects',token=b'synthetic-stop-token')[0],403)
        finally:self.server._project_read_only_fixture=read
        self.assertEqual(self.snap(),before)

class ResearchEnableOnlyTests(unittest.TestCase):
    def fresh(self):
        f=BootstrapOwner(self);r=host.bootstrap_research(f,f.a)
        a=host.EnableApproval(__import__('uuid').uuid4().hex,f.identity,r.anchor_sha256,r.ledger_sha256,'ABSENT',time.monotonic_ns()+60_000_000_000)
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
