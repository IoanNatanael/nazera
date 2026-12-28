"""Actual bounded selected consent, SQLite claim/trio and POSIX file oracles."""
from contextlib import closing, ExitStack
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
import time
from types import SimpleNamespace, ModuleType
import importlib.util
import unittest
from unittest.mock import patch, Mock

import test_stop_admission as h02
from test_project_read_only_http import ProjectReadOnlyTests, ToggleRoots
from test_project_goal_preflight import Owner as GoalOwner
from test_project_mission_handoff_host import FreshHandoff, GOAL, sha, canon
import autonomous_ready as ready
import project_mission_handoff as hand
import project_mission_handoff_schema as mh
import project_goal_preflight as goal
import project_read_only_http as read_http
import project_fixture_draft_http as draft_http
from project_native_transaction_owner import ProtectedFixtureStore
from project_scope import RootProof
import security_state as host
import execution_authority as authority
import storage_paths
import experience_journal
import safe_artifacts as safe

class Roots(ToggleRoots):
    def __init__(self,workspace):
        super().__init__();self.workspace=workspace
    def verify(self,key):
        if key==str(self.workspace):
            st=self.workspace.lstat()
            return RootProof(key,key,':'.join(map(str,(st.st_dev,st.st_ino,st.st_uid))),
                             ('fixture-parent',),('fixture-parent-object',),'VERIFIED')
        return super().verify(key)

class Owner(hand.Owner):
    def __init__(self,t,g,approval=True,claim=None):
        super().__init__();self.t=t;self.g=g;self.calls=0;self.denied=False
        s=g.approval.selection
        with t.store._transaction():
            row=t.store._scope(s.project_id)
        base=t.f.workspace/'autonomous'
        st=base.lstat();self.parent=(st.st_dev,st.st_ino,st.st_uid)
        self.a=hand.Approval(g,'a'*32,'b'*32,time.monotonic_ns()+60_000_000_000,
                   row[4],sha(canon([row[0],*row[2:]])),t.exclusion,self.parent,self.observe_session()) if approval else None
        self.r=None
        if claim:self.read(claim)
    def observe_session(self):
        return hand.Session(self.t.app._session_token,self.t.app._closing)
    def approved_handoff(self):return self.a
    def observe_handoff(self):
        return replace(self.a,session=self.observe_session()) if self.a else None
    def consume_handoff(self,a):
        self.calls+=1
        if self.denied or a is not self.a or self.calls!=1:return None
        return hand.Spent(a)
    def read(self,c):
        self.r=hand.ReadPermit(self.g,c,self.parent,self.t.exclusion,self.observe_session(),time.monotonic_ns()+60_000_000_000)
        return self.r
    def approved_read(self):return self.r
    def observe_read(self):
        return replace(self.r,session=self.observe_session()) if self.r else None

class JourneyTests(unittest.TestCase):
    wire=ProjectReadOnlyTests.wire
    response=ProjectReadOnlyTests.response
    get=ProjectReadOnlyTests.get
    def setUp(self):
        h02.StopAdmission.setUp(self)
        self.addCleanup(sys.modules.pop,'app',None)
        temp=tempfile.TemporaryDirectory(prefix='nz491-')
        self.f=FreshHandoff(Path(temp.name))
        def clean():
            self.f.close();temp.cleanup();host.retire_bounded_fixture(self.f.pin)
        self.addCleanup(clean)
        p=patch.object(authority,'_STOP',self.f.latch);p.start();self.addCleanup(p.stop)
        self.f.enable()
        (self.f.workspace/'autonomous').mkdir(mode=0o700)
        self.roots=Roots(self.f.workspace)
        self.exclusion=self.roots.verify(str(self.f.workspace))
        self.store=ProtectedFixtureStore(self.f.pin,self.roots,(self.exclusion,))
        self.p=self.store.create_project('Atlas','p0').id
        self.q=self.store.create_project('Peer','p1').id
        self.c=self.store.create_conversation(self.p,'Same name').id
        self.d=self.store.create_conversation(self.q,'Same name').id
        self.rev=self.store.save_draft(self.p,self.c,0,GOAL).revision
        self.store.save_draft(self.q,self.d,0,'peer private')
        self.selected=goal.GoalSelection(self.p,self.c,self.rev,sha(GOAL),'ENGINEERING')
        self.bind_goal(self.selected)
        self.o=Owner(self,self.g)
        self.b=hand.bind(self.o,self.g,self.o.a)
        self.folder=self.f.workspace/'autonomous'/self.o.a.mission_id
        self.effect=[]
        # Exact synthetic export seam; real safe_artifacts writer/reader run.
        def checked(raw):
            self.assertIn(raw,(b'mission.md',GOAL.encode('utf-8')))
            self.effect.append(raw);return raw
        self.stubs['export_guard'].checked_bytes=checked
        self.stubs['engineering_execution'].runtime=SimpleNamespace(EngineeringFailure=type('EngineeringFailure',(Exception,),{}))
        guard=patch.object(storage_paths,'workspace_data',side_effect=AssertionError('ambient workspace denied'))
        guard.start();self.addCleanup(guard.stop)
    def bind_goal(self,s):
        self.server._project_read_only_fixture=read_http._bind_fixture(self.store)
        self.server._project_draft_fixture=draft_http._bind_fixture(self.server._project_read_only_fixture)
        self.g=goal._bind_fixture(GoalOwner(self,s))
    def snap(self):
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            return db._before,mh.rows(db)
    def claim(self):
        return mh.Claim(*self.snap()[1][1][0])
    def prepared(self):
        v=hand.prepare_ready(self.b,self.o.a)
        self.assertEqual(v.status,'READY')
        return v
    def test_exact_ready_file_and_checkpoint(self):
        old=self.f.rows();before=self.snap()
        v=self.prepared();after=self.snap()
        self.assertEqual(asdict(v),{'status':'READY','execution':'HOLD_NOT_STARTED','operational_authority':False,
            'mission_id':self.o.a.mission_id,'project_id':self.p,'conversation_id':self.c,'saved_revision':self.rev,
            'mode':'demo','used':{'steps':0,'local':0,'cloud':0,'tool':0}})
        self.assertEqual((self.folder/'mission.md').read_bytes(),GOAL.encode())
        self.assertEqual(self.f.rows(),old);self.assertEqual(after[0].ledger_sha256,before[0].ledger_sha256)
        j,c,m,e,a,seq=after[1]
        self.assertEqual(len(c),len(m));self.assertEqual(len(e),len(a));self.assertEqual(seq,(('agent_events',1),))
        payload=json.loads(m[0][1]);self.assertEqual(payload,ready.fixture_checkpoint(v.mission_id,payload['created']))
        self.assertEqual(e[0][4],ready.created_payload(payload));self.assertEqual(a[0][4],sha(GOAL))
        self.assertEqual(self.effect,[GOAL.encode(),b'mission.md'])
        self.assertEqual(self.o.calls,1)
        self.assertEqual(hand.read_ready(self.b,self.o.read(self.claim()),v.mission_id),v)
    def test_foreign_stale_default_and_owner_denied(self):
        before=self.snap()
        for a in (None,replace(self.o.a),replace(self.o.a,mission_id='c'*32)):
            self.assertEqual(hand.prepare_ready(self.b,a),hand.HOLD)
        self.assertEqual(hand.prepare_ready(None,self.o.a),hand.HOLD)
        with patch.object(self.o,'observe_handoff',return_value=self.o.a):
            self.assertEqual(hand.prepare_ready(self.b,self.o.a),hand.HOLD)
        self.assertEqual(self.o.calls,0);self.assertEqual(self.snap(),before)
        self.store.save_draft(self.p,self.c,self.rev,'changed')
        before=self.snap()
        self.assertEqual(hand.prepare_ready(self.b,self.o.a),hand.HOLD)
        self.assertEqual(self.snap(),before);self.assertFalse(self.folder.exists())
        # Independently issued wrong composite, not just a forged approval.
        delattr(self.server,hand._ATTR)
        self.bind_goal(replace(self.selected,project_id=self.q))
        wrong=Owner(self,self.g);binding=hand.bind(wrong,self.g,wrong.a)
        with patch.object(self.store,'_view',side_effect=AssertionError('foreign draft')) as view:
            self.assertEqual(hand.prepare_ready(binding,wrong.a),hand.HOLD)
            view.assert_not_called()
        self.assertEqual(wrong.calls,0);self.assertEqual(self.snap(),before)
    def test_competing_claim_no_reissue(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            result=list(pool.map(lambda _:hand.prepare_ready(self.b,self.o.a),(0,1)))
        self.assertEqual(sorted(x.status for x in result),['HOLD','READY'])
        self.assertEqual(self.o.calls,1)
        before=self.snap()
        self.assertEqual(hand.prepare_ready(self.b,self.o.a),hand.HOLD)
        self.assertEqual(self.snap(),before);self.assertEqual((self.folder/'mission.md').read_bytes(),GOAL.encode())
    def test_collision_never_overwrite(self):
        self.folder.mkdir();(self.folder/'mission.md').write_bytes(b'collision')
        self.assertEqual(hand.prepare_ready(self.b,self.o.a),hand.HOLD)
        self.assertEqual((self.folder/'mission.md').read_bytes(),b'collision')
        self.assertEqual(len(self.snap()[1][1]),1);self.assertFalse(any(self.snap()[1][2:]))
        self.assertEqual(hand.prepare_ready(self.b,self.o.a),hand.HOLD)
        self.assertEqual(self.o.calls,1)
    def test_file_failure_and_late_stop(self):
        actual=safe.write_text
        def stop(*args,**kw):
            value=actual(*args,**kw);self.f.latch.set();return value
        with patch.object(safe,'write_text',side_effect=stop):
            self.assertEqual(hand.prepare_ready(self.b,self.o.a),hand.HOLD)
        self.assertEqual((self.folder/'mission.md').read_bytes(),GOAL.encode())
        with closing(sqlite3.connect(self.f.path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM project_agent_claims').fetchone(),(1,))
            self.assertEqual(db.execute('SELECT count(*) FROM agent_missions').fetchone(),(0,))
    def test_commit_loss_no_positive_receipt(self):
        actual=host.HostConnection.commit
        def lost(db):
            actual(db)
            if db._component=='handoff_publish':
                db._fixture.poison()
                raise OSError('synthetic postcommit loss')
        with patch.object(host.HostConnection,'commit',lost):
            self.assertEqual(hand.prepare_ready(self.b,self.o.a),hand.HOLD)
        with closing(sqlite3.connect(self.f.path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM agent_missions').fetchone(),(1,))
        self.assertEqual((self.folder/'mission.md').read_bytes(),GOAL.encode())
        self.assertTrue(self.f.pin._failed)
        self.assertEqual(hand.prepare_ready(self.b,self.o.a),hand.HOLD)
    def test_historical_read_fresh_store_and_file_tamper(self):
        v=self.prepared();claim=self.claim()
        self.store.save_draft(self.p,self.c,self.rev,'later local draft')
        delattr(self.server,hand._ATTR)
        self.store=ProtectedFixtureStore(self.f.pin,self.roots,(self.exclusion,))
        self.bind_goal(self.selected)
        owner=Owner(self,self.g,approval=False,claim=claim)
        b=hand.bind(owner,self.g)
        self.assertIs(hand.read_ready(b,replace(owner.r),v.mission_id),hand.HOLD)
        self.assertIs(hand.read_ready(b,owner.r,'d'*32),hand.HOLD)
        self.assertEqual(hand.read_ready(b,owner.r,v.mission_id),v)
        (self.folder/'mission.md').write_bytes(b'tampered')
        self.assertEqual(hand.read_ready(b,owner.r,v.mission_id),hand.HOLD)
        self.assertEqual(hand.prepare_ready(b,None),hand.HOLD)
    def test_global_and_experience_fences_sticky(self):
        mid=self.o.a.mission_id
        self.prepared()
        with ExitStack() as stack:
            for name in ('options','list_missions','detail','download','create','start','pause','recover'):
                stack.enter_context(patch.object(self.stubs['autonomous_engine'],name,create=True,side_effect=AssertionError('global '+name)))
            for path in ('/api/autonomous/options','/api/autonomous','/api/autonomous/'+mid,
                         '/api/autonomous/'+mid+'/files/mission.md','/api/autonomous/'+mid+'/budget-preview','/api/missions','/api/storage'):
                self.assertEqual(self.get(path)[0],403)
            for path in ('/api/autonomous','/api/autonomous/'+mid+'/start','/api/autonomous/'+mid+'/pause'):
                self.assertEqual(self.get(path,method=b'POST',extra=b'Content-Type: application/json\r\nContent-Length: 2\r\n',body=b'{}')[0],403)
            self.assertEqual(self.get('/api/projects')[0],200)
            self.server._adaptive_budget_preview_fixture=None
            self.assertEqual(self.get('/api/projects')[0],403)
            del self.server._adaptive_budget_preview_fixture
            for key in (hand._ATTR,'_project_read_only_fixture','_project_draft_fixture'):delattr(self.server,key)
            self.assertEqual(self.get('/api/autonomous')[0],403)
            with patch.object(self.server,'server_close') as close:
                with self.assertRaises(RuntimeError):self.app._serve(self.server,None)
                close.assert_called_once()
        with patch.object(experience_journal.sqlite3,'connect',side_effect=AssertionError('raw projection')) as conn:
            with self.assertRaises(ValueError):experience_journal.ExperienceReader(self.f.path)
            conn.assert_not_called()
    def test_stop_and_binding_drift_before_effect(self):
        anchor=self.f.marker.read_bytes()
        self.app._session_token='rotated'
        self.assertEqual(hand.prepare_ready(self.b,self.o.a),hand.HOLD)
        self.app._session_token='synthetic-stop-token'
        self.f.latch.set()
        self.assertEqual(hand.prepare_ready(self.b,self.o.a),hand.HOLD)
        self.assertEqual(self.o.calls,0);self.assertEqual(self.f.marker.read_bytes(),anchor)
        self.assertFalse(self.folder.exists())
    def test_shared_checkpoint_legacy_shape(self):
        # Literal original legacy create dictionary/serialization, no runtime.
        cfg={'steps':16,'local':16,'cloud':0,'tool':10,'seconds':1800};now=1700000000.25
        m=ready.checkpoint('f'*32,now,'Legacy goal\nsecond','live','local','qwen3:4b',[],False,False,False,False,[],cfg)
        expected={'schema':1,'id':'f'*32,'title':'Legacy goal','goal':'Legacy goal\nsecond','mode':'live',
            'director':'local','local_model':'qwen3:4b','routes':[],'cloud_confirmed':False,'public_network':False,
            'lab':False,'require_review':False,'engineering_models':[],'limits':cfg,'used':{'steps':0,'local':0,'cloud':0,'tool':0},
            'status':'ready','created':now,'updated':now,'deadline':None,'pause_requested':False,'inflight':None,'invalid':0,
            'attempts':{},'evidence':[],'reviews':[],'observations':[],'uncertain':[],'diagnostics':[],'report':None,'reason':''}
        self.assertEqual(ready.dump(m),json.dumps(expected,ensure_ascii=False,allow_nan=False,sort_keys=True))
        self.assertEqual(ready.created_payload(m),json.dumps({'director':'local','limits':cfg,'routes':[],'mode':'live','engineering_models':[]},
            ensure_ascii=False,allow_nan=False,sort_keys=True))
        # Actual legacy create function, in separate disposable classic store;
        # unrelated engine tools/errors are inert, never claim/start.
        tools=ModuleType('autonomous_tools');tools.CAPABILITIES=()
        tools.engine=SimpleNamespace(MODEL='qwen3:4b')
        errors=ModuleType('experience_errors')
        legacy_path=Path(__file__).resolve().parents[1]/'autonomous_engine.py'
        spec=importlib.util.spec_from_file_location('legacy_ready_fixture',legacy_path)
        legacy=importlib.util.module_from_spec(spec)
        self.stubs['export_guard'].checked_text=lambda text:text
        with tempfile.TemporaryDirectory(prefix='legacy-ready-') as td:
            base=Path(td)
            with patch.dict(sys.modules,{'autonomous_tools':tools,'experience_errors':errors}),patch.object(storage_paths,'workspace_data',return_value=base):
                spec.loader.exec_module(legacy)
                created=legacy.create('ignored synthetic goal',mode='demo',limits=ready.demo_limits())
                expected=ready.checkpoint(created['id'],created['created'],GOAL,'demo','local','qwen3:4b',[],False,False,False,False,[],ready.demo_limits())
                self.assertEqual(created,expected)
                self.assertEqual((base/'autonomous'/created['id']/'mission.md').read_bytes(),GOAL.encode())
                with closing(sqlite3.connect(base/'studio.sqlite')) as db:
                    self.assertEqual(db.execute('SELECT payload FROM agent_missions').fetchone(),(ready.dump(expected),))
                    self.assertEqual(db.execute('SELECT kind,payload FROM agent_events').fetchone(),('created',ready.created_payload(expected)))
                self.assertFalse(legacy.ACTIVE)
