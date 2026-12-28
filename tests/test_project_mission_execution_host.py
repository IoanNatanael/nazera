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

class FreshDemo(Fixture):
    def __init__(self,root):
        self.profile=root/'profile';self.workspace=self.profile/'workspace'
        self.path=self.workspace/'studio.sqlite';self.marker=host.anchor_path(self.path)
        self.handles={};self.latch=authority._STOP
        assert not self.latch.is_set() and os.geteuid()!=0
        for p in (self.profile,self.workspace):
            p.mkdir(mode=0o700);profile_guard.acquire(p);self.handles[p]=profile_guard._HANDLES[str(p)]
        with closing(host.connect(self.path)) as db,db:
            db.execute('PRAGMA foreign_keys=ON');db.execute('BEGIN IMMEDIATE')
            db.execute(LEGACY_TABLES['missions']);sc.SecurityControl.in_transaction(db,install=True)
        old=self.marker.read_bytes()
        with closing(host.connect(self.path,must_exist=True)) as db,db:
            db.execute('PRAGMA foreign_keys=ON');db.execute('BEGIN IMMEDIATE')
            host._catalog(db,__import__('project_native_transaction_owner')._CLASSIC)
            mh.empty_ledger(db);schema.control(db)
            db.execute('ALTER TABLE executions ADD COLUMN result_binding TEXT')
            schema.bootstrap_check(db)
        with host.read_transaction(self.path) as db:
            schema.bootstrap_check(db);self.ledger=db._before
        assert self.marker.read_bytes()!=old
        self.identity=self.observe()
        self.pin=host.FixturePin(self.identity,1,self.observe,stop_latch=self.latch)
        self.approval=host.EnableApproval('1'*32,self.identity,hashlib.sha256(self.marker.read_bytes()).hexdigest(),
                                          self.ledger,'ABSENT',time.monotonic_ns()+60_000_000_000)
        self.owner=ApprovalOwner(self.approval)
    def observe(self):
        return replace(super().observe(),metadata_policy=schema.POLICY_NAME)

class ExecOwner(execution.Owner):
    def __init__(self,a):
        super().__init__();self.a=a;self.calls=0;self.lose=False
    def approved_execution(self):return self.a
    def observe_execution(self):return replace(self.a,session=self.a.binding.owner.observe_session())
    def consume_execution(self,a):
        self.calls+=1
        if self.lose:return None
        return execution.Spent(a) if self.calls==1 and a is self.a else None

class SelectedClaimTests(unittest.TestCase):
    wire=ProjectReadOnlyTests.wire
    response=ProjectReadOnlyTests.response
    get=ProjectReadOnlyTests.get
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
        g.diagnostic=lambda _: "synthetic diagnostic"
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
        for obj,key in ((storage_paths,'workspace_data'),(ae,'start'),(ae,'run_loop'),(ae,'db'),(ae.tools,'execute')):
            spy=stack.enter_context(patch.object(obj,key,side_effect=forbidden));self.addCleanup(spy.assert_not_called)
    def snap(self):
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            # Independent literal domain/hash framing for both anchor components.
            digest=hashlib.sha256(b'NAZERA/project-mission-demo-execution/1\nNAZERA/project-metadata/1\n')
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
            return db._before,rows,schema.state(db,self.f.pin)
    def prepared(self):
        r=hand.prepare_ready(self.b,self.o.a)
        self.assertEqual(r.status,'READY')
        self.assertEqual(self.o.calls,1)
        state=self.snap()[2]
        c=mh.Claim(*state[1][0]);a=mh.Association(*state[4][0])
        permit=self.o.read(c)
        self.a=execution.Approval(self.b,c,a,permit,'e'*32,self.o.observe_session(),time.monotonic_ns()+60_000_000_000)
        self.x=ExecOwner(self.a);self.eb=execution.bind(self.x,self.a)
        return r
    def test_01_actual_ready_to_claim(self):
        r=self.prepared();before=self.snap();raw=(self.folder/'mission.md').read_bytes();st=(self.folder/'mission.md').stat()
        v=execution.claim_selected(self.eb,self.a)
        self.assertEqual((v.status,v.execution,v.mission_id),('CLAIMED','HOLD_NO_DISPATCH',r.mission_id))
        after=self.snap();self.assertNotEqual(before[0].ledger_sha256,after[0].ledger_sha256)
        self.assertNotEqual(before[0].metadata_sha256,after[0].metadata_sha256)
        self.assertEqual(before[1],after[1]);self.assertEqual(before[2][1],after[2][1]);self.assertEqual(before[2][4],after[2][4])
        self.assertEqual(self.f.marker.read_bytes(),host._anchor_bytes(self.f.path))
        self.assertEqual(host._decode_anchor(self.f.marker.read_bytes()),after[0])
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            m=json.loads(db.execute('SELECT payload FROM agent_missions').fetchone()[0])
            self.assertEqual((m['id'],m['status'],m['used']),(r.mission_id,'running',{'steps':0,'tool':0,'local':0,'cloud':0}))
            self.assertEqual(db.execute('SELECT kind FROM agent_events ORDER BY seq').fetchall(),[('created',),('started',)])
            self.assertEqual(db.execute('SELECT owner,kind FROM execution_activity').fetchall(),[(r.mission_id,'autonomous')])
            self.assertEqual(db.execute('SELECT actions,calls,tokens FROM grants').fetchall(),[(8,0,0)])
            self.assertEqual(db.execute('SELECT count(*) FROM executions').fetchone(),(0,))
        self.assertEqual((self.folder/'mission.md').read_bytes(),raw)
        self.assertEqual((self.folder/'mission.md').stat().st_ino,st.st_ino)
        self.assertFalse((self.folder/'steps').exists());self.assertEqual(self.x.calls,1)
        self.assertNotEqual(execution.claim_selected(self.eb,self.a).status,'CLAIMED')
        self.assertEqual(self.x.calls,1);self.assertEqual(self.snap(),after)
        with self.assertRaises(ScopeError):self.store.save_draft(self.p,self.c,self.rev,'blocked')
        self.assertEqual(self.snap(),after)
        print('ACTUAL same MID ready -> running; anchored ACTIVE slot, zero execution rows and counters',flush=True)
    def test_02_raw_and_global_denied(self):
        self.prepared();before=self.snap()
        with self.f.writer('selected_claim') as db:
            for sql in ('UPDATE agent_missions SET payload=payload','INSERT INTO execution_activity VALUES(1,\'x\',\'autonomous\')','DELETE FROM project_agent_ready','ALTER TABLE executions ADD COLUMN other TEXT','UPDATE sqlite_sequence SET seq=2'):
                with self.assertRaises(sqlite3.DatabaseError):db.cursor().execute(sql)
            with self.assertRaises(ScopeError):host.selected_claim(db,None)
        self.assertEqual(self.get('/api/autonomous')[0],403)
        self.assertEqual(self.get('/api/projects')[0],403)
        self.assertEqual(self.get('/api/security/status')[0],403)
        with self.assertRaises(ValueError):experience_journal.ExperienceReader(self.f.path)
        self.assertEqual(self.snap(),before)
    def test_03_stale_foreign_preparation_approval(self):
        self.prepared();before=self.snap()
        for a in (None,self.o.a,replace(self.a,claim=replace(self.a.claim,project_id=self.q)),replace(self.a)):
            self.assertEqual(execution.claim_selected(self.eb,a),execution.HOLD)
        self.assertEqual(self.x.calls,0);self.assertEqual(self.snap(),before)
        self.store.save_draft(self.p,self.c,self.rev,'changed')
        before=self.snap();self.assertEqual(execution.claim_selected(self.eb,self.a),execution.HOLD)
        self.assertEqual(self.x.calls,0);self.assertEqual(self.snap(),before)
    def test_04_marker_stop(self):
        self.prepared();before=self.snap();raw=self.f.path.read_bytes();anchor=self.f.marker.read_bytes()
        stop_signal.request(self.f.workspace)
        authority.request_emergency_stop()
        self.assertEqual(execution.claim_selected(self.eb,self.a),execution.HOLD)
        self.assertEqual(self.x.calls,0);self.assertEqual(self.f.path.read_bytes(),raw)
        self.assertEqual(self.f.marker.read_bytes(),anchor);self.assertEqual(self.snap(),before)
    def test_05_consumption_loss_sticky(self):
        self.prepared();before=self.snap();self.x.lose=True
        self.assertEqual(execution.claim_selected(self.eb,self.a),execution.UNCERTAIN)
        self.x.lose=False
        self.assertEqual(execution.claim_selected(self.eb,self.a),execution.UNCERTAIN)
        self.assertEqual(self.x.calls,1);self.assertEqual(self.snap(),before)
    def test_06_anchor_failure(self):
        self.prepared();raw=self.f.path.read_bytes()
        def fail(*a):raise OSError('synthetic anchor failure')
        with patch.object(host,'write_anchor',side_effect=fail) as write:
            self.assertEqual(execution.claim_selected(self.eb,self.a),execution.UNCERTAIN)
            write.assert_called_once()
        self.assertTrue(self.f.pin._failed);self.assertEqual(self.f.path.read_bytes(),raw)
        self.assertNotEqual(execution.claim_selected(self.eb,self.a).status,'CLAIMED')
    def test_07_positive_readback_loss(self):
        self.prepared();old=self.f.marker.read_bytes()
        original=host.read_transaction
        def fail(path,**kw):
            if kw.get('require_reference') and kw.get('fixture') is self.f.pin:
                raise OSError('synthetic unavailable positive readback')
            return original(path,**kw)
        with patch.object(host,'read_transaction',side_effect=fail):
            self.assertEqual(execution.claim_selected(self.eb,self.a),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed)
        self.assertNotEqual(self.f.marker.read_bytes(),old)
        # Observe raw persisted bytes only, never use as a replacement anchor.
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(json.loads(db.execute('SELECT payload FROM agent_missions').fetchone()[0])['status'],'running')
            self.assertEqual(db.execute('SELECT count(*) FROM project_agent_execution_claim').fetchone(),(1,))
            self.assertEqual(db.execute('SELECT count(*) FROM executions').fetchone(),(0,))
        self.assertNotEqual(execution.claim_selected(self.eb,self.a).status,'CLAIMED')
        self.assertEqual(self.x.calls,1)
