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
import pump_execution_policy as sp
import profile_guard
import execution_authority as authority
from project_mission_execution_schema import CLASSIC
from project_native_transaction_owner import ProtectedFixtureStore

PUMP_SHA='58e9a67b31db24efd6a77b1bdcdc72403b031baa2790fd75d623967bf848b79a'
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

class PumpBootstrapTestOwner(host.PumpBootstrapOwner):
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
        self.a=host.PumpBootstrapApproval(__import__('uuid').uuid4().hex,self.identity,PUMP_SHA,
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
        return None if self.lose or self.calls!=1 else host.PumpBootstrapSpent(a,'SPENT')
    def close(self):
        pin=host._BOUNDED_FIXTURES.get(str(self.path))
        if pin:pin.poison()
        for p,fd in self.handles.items():
            if profile_guard._HANDLES.get(str(p))==fd:
                del profile_guard._HANDLES[str(p)];os.close(fd)
        self.temp.cleanup()
        if pin:host.retire_bounded_fixture(pin)
        authority._STOP.clear()

class PumpBootstrapTests(unittest.TestCase):
    def fresh(self):return PumpBootstrapTestOwner(self)
    def refused(self,fn,*a,**kw):
        with self.assertRaises(sc.SecurityDenied):fn(*a,**kw)
    def assert_actual(self,o,r):
        self.assertIs(type(r),host.PumpBootstrapReceipt)
        self.assertIs(r.pin,host._BOUNDED_FIXTURES[str(o.path)])
        self.assertEqual((r.pin.mode,r.status,r.operational_status),(1,'PUMP_IDENTITY_BOOTSTRAP_VERIFIED','HOLD_NO_ENABLE_NO_CLAIM'))
        self.assertEqual(r.policy_sha256,PUMP_SHA)
        with closing(sqlite3.connect(o.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(frozenset(db.execute('SELECT type,name,tbl_name,sql FROM sqlite_schema')),CLASSIC)
            self.assertEqual(db.execute('SELECT * FROM control').fetchall(),[(1,PUMP_SHA,0)])
            for t in ('grants','executions','execution_activity','missions'):
                self.assertEqual(db.execute('SELECT COUNT(*) FROM '+t).fetchone(),(0,))
            self.assertEqual(reference(db),r.ledger_sha256)
        raw=o.marker.read_bytes()
        self.assertEqual(json.loads(raw),{'schema':1,'sha256':r.ledger_sha256})
        self.assertEqual(digest(raw),r.anchor_sha256)
        print('A0',r.policy_sha256,r.ledger_sha256,r.anchor_sha256,'mode1 zero grants executions activity missions')
    def test_02_real_bootstrap(self):
        o=self.fresh()
        seen=[]
        actual=host.write_anchor
        def observed(path,ledger):
            self.assertIs(host._BOUNDED_FIXTURES[str(path)].identity,o.identity)
            self.assertFalse(o.marker.exists());self.assertIsInstance(ledger,str)
            seen.append(ledger);return actual(path,ledger)
        with patch.object(host,'write_anchor',observed):r=host.bootstrap_pump(o,o.a)
        self.assertEqual(seen,[r.ledger_sha256]);self.assertEqual(o.calls,1)
        self.assert_actual(o,r)
        self.refused(host.bootstrap_pump,o,o.a)
        self.assertEqual(o.calls,1)
    def test_03_wrong_identity_and_preexisting(self):
        o=self.fresh();original=o.a
        for bad in (replace(original,policy_sha256=LEGACY_SHA),
                    replace(original,catalogue_sha256='0'*64),
                    replace(original,expires_ns=1)):
            o.a=bad
            self.refused(host.bootstrap_pump,o,bad)
        o.a=original
        self.refused(host.FixturePin,o.identity,1,o.observe_identity,stop_latch=authority._STOP)
        self.assertEqual(o.path.stat().st_size,0);self.assertEqual(o.calls,0)
        self.assertNotIn(str(o.path),host._BOUNDED_FIXTURES)
        with closing(sqlite3.connect(o.path)) as db,db:db.execute('CREATE TABLE foreign_table(x)')
        self.refused(host.bootstrap_pump,o,o.a)
        self.assertEqual(o.calls,0);self.assertFalse(o.marker.exists())
    def test_04_ambient_raw_denial_before_anchor_and_after(self):
        o=self.fresh()
        def verify_denial():
            pin=host._BOUNDED_FIXTURES[str(o.path)]
            self.refused(sc.SecurityControl,o.path)
            self.refused(sc.SecurityControl.initialize,o.path)
            self.refused(host.connect,o.path)
            self.refused(host.connect,o.path,must_exist=True,fixture=pin,component='pump_bootstrap')
            self.refused(host.connect,o.path,must_exist=True,fixture=pin,component='enable')
            with closing(sqlite3.connect(o.path)) as raw:
                raw.execute('BEGIN IMMEDIATE')
                self.refused(sc.SecurityControl.in_transaction,raw,install=True)
                raw.rollback()
            self.refused(host.deny_pump_workspace,o.workspace)
            self.assertFalse(o.marker.exists())
        o.on_consume=verify_denial
        r=host.bootstrap_pump(o,o.a)
        self.assert_actual(o,r)
        self.refused(sc.SecurityControl,o.path)
        self.refused(host.connect,o.path,must_exist=True,fixture=r.pin,component='enable')
        self.refused(host.connect,o.path,must_exist=True,fixture=r.pin,component='pump_bootstrap')
        with self.assertRaises(sc.SecurityDenied):
            with host.read_transaction(o.path,fixture=r.pin):pass
        with self.assertRaises(Exception):ProtectedFixtureStore(r.pin)
        self.refused(host.deny_pump_workspace,o.workspace)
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
        self.refused(host.bootstrap_pump,o,o.a)
        pin=host._BOUNDED_FIXTURES[str(o.path)]
        self.assertTrue(pin._failed);self.assertEqual(o.calls,1)
        self.assertEqual(o.path.stat().st_size,0);self.assertFalse(o.marker.exists())
        self.refused(host.connect,o.path);self.refused(host.bootstrap_pump,o,o.a)
    def test_06_lost_consumption(self):
        o=self.fresh();o.lose=True
        self.refused(host.bootstrap_pump,o,o.a)
        self.assertTrue(host._BOUNDED_FIXTURES[str(o.path)]._failed)
        self.assertEqual(o.calls,1);self.assertFalse(o.marker.exists())
        self.refused(host.bootstrap_pump,o,o.a);self.assertEqual(o.calls,1)
    def test_07_anchor_failure(self):
        o=self.fresh()
        def fail(*a):raise OSError('synthetic publication loss')
        with patch.object(host,'write_anchor',fail):self.refused(host.bootstrap_pump,o,o.a)
        self.assertFalse(o.marker.exists())
        self.assertTrue(host._BOUNDED_FIXTURES[str(o.path)]._failed)
        self.refused(host.bootstrap_pump,o,o.a);self.assertEqual(o.calls,1)
    def test_08_readback_loss_after_commit(self):
        o=self.fresh()
        actual=host.read_transaction
        @contextmanager
        def fail(*a,**kw):
            with actual(*a,**kw) as db:
                self.assertEqual(db.execute('SELECT policy FROM control').fetchone(),(PUMP_SHA,))
                raise OSError('synthetic readback loss')
                yield db
        with patch.object(host,'read_transaction',fail):self.refused(host.bootstrap_pump,o,o.a)
        self.assertTrue(o.marker.exists())
        self.assertTrue(host._BOUNDED_FIXTURES[str(o.path)]._failed)
        with closing(sqlite3.connect(o.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT policy FROM control').fetchone(),(PUMP_SHA,))
            self.assertEqual(reference(db),json.loads(o.marker.read_bytes())['sha256'])
        self.refused(host.bootstrap_pump,o,o.a);self.assertEqual(o.calls,1)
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
from autonomous_ready import PUMP_LIMITS
import project_mission_pump_schema as sw_schema
BootstrapOwner=PumpBootstrapTestOwner
from project_native_transaction_owner import enable_fixture
import experience_journal

class EnableOwner(host.PumpEnableOwner):
    def __init__(self,a):self.a=a;self.calls=0
    def approved_enable(self):return self.a
    def observe_enable(self):return replace(self.a)
    def consume(self,a):
        self.calls+=1
        return host.EnableReceipt(a,'SPENT') if a is self.a and self.calls==1 else None

class PumpReadyTests(unittest.TestCase):
    diameter=25000
    wire=ProjectReadOnlyTests.wire
    response=ProjectReadOnlyTests.response
    get=ProjectReadOnlyTests.get
    def setUp(self):
        stack=self.enterContext(ExitStack());self.stack=stack
        self.addCleanup(sys.modules.pop,'app',None)
        self.f=BootstrapOwner(self)
        self.f.latch=authority._STOP;self.f.observe=self.f.observe_identity
        self.boot=host.bootstrap_pump(self.f,self.f.a);self.f.pin=self.boot.pin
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
        self.raw=sw_schema.canonical_goal(sw_schema.Parameters(998000,self.diameter,650000,25000,8000,30000,5,2000,5000))
        self.rev=self.store.save_draft(self.p,self.c,0,self.raw).revision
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
        self.selected=goal.GoalSelection(self.p,self.c,self.rev,mh.digest(self.raw),'ENGINEERING')
        self.g=goal._bind_fixture(GoalOwner(self,self.selected))
        self.o=Owner(self,self.g);self.o.a=hand.PumpApproval(**{**{k:getattr(self.o.a,k) for k in hand.Approval.__dataclass_fields__},'limits':PUMP_LIMITS,'mission_id':__import__('uuid').uuid4().hex,'approval_id':__import__('uuid').uuid4().hex},parameters=sw_schema.parse_goal(self.raw),policy_sha256=PUMP_SHA,tool_sha256=sw_schema.TOOL_SHA)
        if getattr(self,'REAL_LOCAL_MODULES',False):
            import uuid
            self.o.a=replace(self.o.a,mission_id=uuid.uuid4().hex,approval_id=uuid.uuid4().hex)
        self.b=hand._bind_pump(self.o,self.g,self.o.a)
        self.folder=self.f.workspace/'autonomous'/self.o.a.mission_id
        for obj,key in ((storage_paths,'workspace_data'),):
            self.ambient=stack.enter_context(patch.object(obj,key,side_effect=forbidden));self.addCleanup(self.ambient.assert_not_called)
    def snap(self):
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            # Independent literal domain/hash framing for both anchor components.
            digest=hashlib.sha256(b'NAZERA/project-mission-pump-demand/1\nNAZERA/project-metadata/1\n')
            def encode(v):return json.dumps(v,ensure_ascii=True,allow_nan=False,separators=(',',':'),sort_keys=True).encode('ascii')+b'\n'
            def typed(row):
                return [['null',None] if v is None else ['integer',v] if type(v) is int else ['real',v.hex()] if type(v) is float else ['text',v] for v in row]
            for row in sorted(PROJECT_CATALOG,key=lambda x:x[:3]):digest.update(encode(['schema',row[2],typed(row)]))
            for table,order in (('project_scope_version','version'),('projects','id COLLATE BINARY'),
                                ('conversations','project_id COLLATE BINARY,id COLLATE BINARY'),
                                ('conversation_messages','project_id COLLATE BINARY,conversation_id COLLATE BINARY,seq')):
                for row in db.execute('SELECT * FROM '+table+' ORDER BY '+order):digest.update(encode(['row',table,typed(row)]))
            digest.update(encode(['policy_identity',PUMP_SHA]))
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
    def test_01_ready(self):
        before=self.snap()
        r=hand.prepare_ready(self.b,self.o.a)
        self.assertEqual((r.status,r.execution,r.operational_authority),('READY','HOLD_NOT_STARTED',False))
        pair,rows,state=self.snap()
        self.assertEqual(rows,before[1])
        self.assertEqual(pair.ledger_sha256,before[0].ledger_sha256)
        self.assertEqual(len(state[1]),1);self.assertEqual(len(state[4]),1)
        self.assertEqual(len(state[3]),1);self.assertEqual(state[6],())
        self.assertEqual((self.folder/'mission.md').read_bytes(),self.raw.encode('ascii'))
        expected={25000:'ae9392d4bf825cbac3c6f0534c99df5850315f3984791890290f6046061dbec6',32000:'7fd5804854d381f142dc743430b372b3de308c12caf2596686c753515e4282b4'}[self.diameter]
        self.assertEqual(hashlib.sha256(self.raw.encode()).hexdigest(),expected)
        self.assertEqual(json.loads(state[2][0][1])['goal'],self.raw)
        self.assertEqual(json.loads(state[2][0][1])['used'],dict(steps=0,local=0,cloud=0,tool=0))
        c=mh.Claim(*state[1][0]);permit=self.o.read(c)
        self.assertEqual(hand.verify_current_ready(self.b,self.o.a,permit,r.mission_id),r)
        self.assertEqual(hand.prepare_ready(self.b,self.o.a),hand.HOLD)
        self.assertEqual(self.o.calls,1);self.assertEqual(self.snap(),(pair,rows,state))
        self.assertFalse((self.folder/'steps').exists())
        print('READY',self.diameter,r.project_id,r.conversation_id,r.mission_id,expected,pair)
    def test_02_foreign_and_raw(self):
        before=self.snap()
        with patch.object(self.store,'_scope',side_effect=AssertionError('root touched')) as root:
            self.assertEqual(hand.prepare_ready(self.b,replace(self.o.a,mission_id='0'*32)),hand.HOLD)
        root.assert_not_called()
        self.assertFalse(self.f.pin._failed)
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            control=sc.SecurityControl.in_transaction(db)
            with self.assertRaises(sc.SecurityDenied):control.register_grant(sc.MissionGrant('x',frozenset({'calculate'}),frozenset(),1,0,0,1,time.time()+1))
        self.assertEqual(self.snap(),before);self.assertEqual(self.o.calls,0)
        self.assertFalse(self.folder.exists())
    def test_03_stop(self):
        authority._STOP.set()
        self.assertEqual(hand.prepare_ready(self.b,self.o.a),hand.HOLD)
        self.assertEqual(self.o.calls,0);self.assertFalse(self.folder.exists())
    def test_04_stale(self):
        self.store.save_draft(self.p,self.c,self.rev,self.raw.replace('25000','25001'))
        self.assertEqual(hand.prepare_ready(self.b,self.o.a),hand.HOLD)
        self.assertEqual(self.o.calls,0);self.assertFalse(self.folder.exists())

    def test_05_mixed_and_alias(self):
        before=self.snap()
        self.server._project_mission_execution_fixture=None
        self.assertEqual(hand.prepare_ready(self.b,self.o.a),hand.HOLD)
        del self.server._project_mission_execution_fixture
        alias=self.f.workspace/'alias.sqlite'
        os.link(self.f.path,alias)
        try:
            with self.assertRaises(sc.SecurityDenied):host.connect(alias)
        finally:alias.unlink()
        self.assertEqual(self.o.calls,0);self.assertFalse(self.folder.exists())
        self.assertTrue(hand.pump_isolated(self.server))
        # Link-count change does not constitute a new approved inode.
        self.assertEqual(self.snap(),before)

    def test_06_publish_readback_loss(self):
        actual=host.read_transaction
        seen=[]
        @contextmanager
        def lose(*a,**kw):
            with actual(*a,**kw) as db:
                if db.execute('SELECT COUNT(*) FROM project_agent_ready').fetchone()==(1,):
                    seen.append(1)
                    raise OSError('synthetic checked readback loss')
                yield db
        with patch.object(host,'read_transaction',lose):
            self.assertEqual(hand.prepare_ready(self.b,self.o.a),hand.HOLD)
        self.assertEqual(seen,[1]);self.assertTrue(self.f.pin._failed)
        self.assertEqual(self.o.calls,1)
        self.assertEqual(hand.prepare_ready(self.b,self.o.a),hand.HOLD)
        self.assertEqual(self.o.calls,1)
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM project_agent_ready').fetchone(),(1,))
            for tab in ('grants','execution_activity','executions'):
                self.assertEqual(db.execute('SELECT COUNT(*) FROM '+tab).fetchone(),(0,))

    def test_07_direct_host_writer_and_unknown_phase(self):
        c=hand._claim(self.b,self.o.a,self.store)
        before=self.snap()
        with closing(host.connect(self.f.path,must_exist=True,fixture=self.f.pin,component='handoff_claim')) as db:
            db.execute('PRAGMA foreign_keys=ON');db.execute('BEGIN IMMEDIATE')
            with self.assertRaises(Exception):host.handoff_claim(db,c)
            db.rollback()
        for phase in ('ledger','selected_claim','research_claim','pump_claim','pump_dispatch','pump_close'):
            with self.assertRaises(sc.SecurityDenied):host.connect(self.f.path,must_exist=True,fixture=self.f.pin,component=phase)
        self.assertEqual(before,self.snap());self.assertEqual(self.o.calls,0)

    def _consumption_loss(self,exception):
        before=self.f.marker.read_bytes()
        bytes_before=self.f.path.read_bytes()
        def lose(a):
            self.o.calls+=1
            self.assertIsNone(getattr(self.f.pin,'_pump_active',None))
            if exception:raise OSError('independent response loss')
            return None
        with patch.object(self.o,'consume_handoff',lose):
            self.assertEqual(hand.prepare_ready(self.b,self.o.a),hand.HOLD)
        self.assertTrue(self.o._spent);self.assertEqual(self.o.calls,1)
        self.assertTrue(self.f.pin._failed);self.assertIsNone(getattr(self.f.pin,'_pump_active',None))
        self.assertFalse(self.folder.exists())
        self.assertEqual(self.f.marker.read_bytes(),before)
        self.assertEqual(self.f.path.read_bytes(),bytes_before)
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            for tab in ('project_agent_claims','project_agent_ready','agent_missions','grants','execution_activity','executions'):
                self.assertEqual(db.execute('SELECT COUNT(*) FROM '+tab).fetchone(),(0,))
        self.assertEqual(hand.prepare_ready(self.b,self.o.a),hand.HOLD)
        self.assertEqual(self.o.calls,1)
    def test_08_consumption_loss_poison(self):self._consumption_loss(False)
    def test_09_consumption_exception_poison(self):self._consumption_loss(True)

    def test_10_consumption_stop_poison(self):
        before=self.f.marker.read_bytes()
        original=self.o.consume_handoff
        def stop(a):
            self.assertIsNone(getattr(self.f.pin,'_pump_active',None))
            result=original(a)
            authority._STOP.set()
            return result
        with patch.object(self.o,'consume_handoff',stop):
            self.assertEqual(hand.prepare_ready(self.b,self.o.a),hand.HOLD)
        self.assertTrue(self.f.pin._failed);self.assertEqual(self.o.calls,1)
        self.assertTrue(self.o._spent);self.assertFalse(self.folder.exists())
        self.assertIsNone(getattr(self.f.pin,'_pump_active',None))
        self.assertEqual(self.f.marker.read_bytes(),before)
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            for tab in ('project_agent_claims','project_agent_ready','agent_missions','grants','execution_activity','executions'):
                self.assertEqual(db.execute('SELECT COUNT(*) FROM '+tab).fetchone(),(0,))

class PumpReadyBTests(PumpReadyTests):
    diameter=32000

class PumpParseTests(unittest.TestCase):
    def test_01_canonical(self):
        from pump_execution_policy import CANONICAL,IDENTITY
        self.assertEqual((len(CANONICAL),IDENTITY,sc.POLICY.identity),(922,PUMP_SHA,LEGACY_SHA))
        self.assertNotIn('pump_publish_v1',sc.CAPABILITIES)
        p=sw_schema.Parameters(1000000,32000,800000,30000,12000,45000,17,4000,7000)
        raw=sw_schema.canonical_goal(p)
        self.assertEqual(sw_schema.parse_goal(raw),p)
        self.assertNotEqual(raw,sw_schema.canonical_goal(replace(p,points=5)))
        for bad in (raw+'\n',raw.replace('32000','32000.0'),raw.replace('32000','3e4'),
                    raw.replace('32000','true'),raw.replace('32000','-1'),raw.replace('32000','0'),
                    raw.replace('32000','032000'),raw.replace('32000','5000001'),
                    raw.replace('"points":17','"points":17,"points":17'),raw.replace('"points":17','"points":22'),
                    raw.replace('"points":17','"points":null'),raw.replace('"points":17','"extra":17'),
                    raw.replace(':',': ',1),raw+' '*512):
            with self.subTest(bad=bad),self.assertRaises(sc.SecurityDenied):sw_schema.parse_goal(bad)
