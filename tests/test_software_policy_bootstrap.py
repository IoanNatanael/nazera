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
import software_execution_policy as sp
import profile_guard
import execution_authority as authority
from project_mission_execution_schema import CLASSIC
from project_native_transaction_owner import ProtectedFixtureStore

SOFTWARE_SHA='6fb1e1ec044e1e1bab630d3709d691fb5c890e6cc0ad2deebc9ada649ff36aa9'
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

class Owner(host.SoftwareBootstrapOwner):
    def __init__(self,test):
        self.temp=tempfile.TemporaryDirectory(prefix='nz518-')
        test.addCleanup(self.close)
        self.profile=Path(self.temp.name)/'profile';self.workspace=self.profile/'workspace'
        self.path=self.workspace/'studio.sqlite';self.marker=host.anchor_path(self.path)
        self.handles={}
        for p in (self.profile,self.workspace):
            p.mkdir(mode=0o700);profile_guard.acquire(p);self.handles[p]=profile_guard._HANDLES[str(p)]
        fd=os.open(self.path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
        self.identity=self.observe_identity()
        self.a=host.SoftwareBootstrapApproval('4'*32,self.identity,SOFTWARE_SHA,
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
        return None if self.lose or self.calls!=1 else host.SoftwareBootstrapSpent(a,'SPENT')
    def close(self):
        pin=host._BOUNDED_FIXTURES.get(str(self.path))
        if pin:pin.poison()
        for p,fd in self.handles.items():
            if profile_guard._HANDLES.get(str(p))==fd:
                del profile_guard._HANDLES[str(p)];os.close(fd)
        self.temp.cleanup()
        if pin:host.retire_bounded_fixture(pin)
        authority._STOP.clear()

class SoftwareBootstrapTests(unittest.TestCase):
    def fresh(self):return Owner(self)
    def refused(self,fn,*a,**kw):
        with self.assertRaises(sc.SecurityDenied):fn(*a,**kw)
    def assert_actual(self,o,r):
        self.assertIs(type(r),host.SoftwareBootstrapReceipt)
        self.assertIs(r.pin,host._BOUNDED_FIXTURES[str(o.path)])
        self.assertEqual((r.pin.mode,r.status,r.operational_status),(1,'SOFTWARE_IDENTITY_BOOTSTRAP_VERIFIED','HOLD_NO_ENABLE_NO_CLAIM'))
        self.assertEqual(r.policy_sha256,SOFTWARE_SHA)
        with closing(sqlite3.connect(o.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(frozenset(db.execute('SELECT type,name,tbl_name,sql FROM sqlite_schema')),CLASSIC)
            self.assertEqual(db.execute('SELECT * FROM control').fetchall(),[(1,SOFTWARE_SHA,0)])
            for t in ('grants','executions','execution_activity','missions'):
                self.assertEqual(db.execute('SELECT COUNT(*) FROM '+t).fetchone(),(0,))
            self.assertEqual(reference(db),r.ledger_sha256)
        raw=o.marker.read_bytes()
        self.assertEqual(json.loads(raw),{'schema':1,'sha256':r.ledger_sha256})
        self.assertEqual(digest(raw),r.anchor_sha256)
        print('A0',r.policy_sha256,r.ledger_sha256,r.anchor_sha256,'mode1 zero grants executions activity missions')
    def test_01_policy_exact(self):
        independent={'argument_bytes':2048,'artifact_limits':[6,16384,65536],
            'capabilities':['software_publish_v1'],'classes':['LOCAL'],'cloud_data':[],
            'external':[],'input_limits':[4096,32],'limits':[1,0,0,180],
            'metadata_policy':'PROJECT_MISSION_SOFTWARE_DELIVERY_V1','mission_limits':[4,0,0,1,180],
            'model_calls':[],'operation_limits':[5,0,5],'recipe':'SOFTWARE_CSV_VALIDATOR_V1',
            'references':0,'routes':[],'scope':'P_RESTRICTED_SYNTHETIC','version':'execution/software-csv-fixture/1.0'}
        self.assertEqual(canonical(independent),sp.CANONICAL)
        self.assertEqual((len(sp.CANONICAL),digest(sp.CANONICAL),sc.POLICY.identity),(468,SOFTWARE_SHA,LEGACY_SHA))
        self.assertNotIn('software_publish_v1',sc.CAPABILITIES)
    def test_02_real_bootstrap(self):
        o=self.fresh()
        seen=[]
        actual=host.write_anchor
        def observed(path,ledger):
            self.assertIs(host._BOUNDED_FIXTURES[str(path)].identity,o.identity)
            self.assertFalse(o.marker.exists());self.assertIsInstance(ledger,str)
            seen.append(ledger);return actual(path,ledger)
        with patch.object(host,'write_anchor',observed):r=host.bootstrap_software(o,o.a)
        self.assertEqual(seen,[r.ledger_sha256]);self.assertEqual(o.calls,1)
        self.assert_actual(o,r)
        self.refused(host.bootstrap_software,o,o.a)
        self.assertEqual(o.calls,1)
    def test_03_wrong_identity_and_preexisting(self):
        o=self.fresh();original=o.a
        for bad in (replace(original,policy_sha256=LEGACY_SHA),
                    replace(original,catalogue_sha256='0'*64),
                    replace(original,expires_ns=1)):
            o.a=bad
            self.refused(host.bootstrap_software,o,bad)
        o.a=original
        self.refused(host.FixturePin,o.identity,1,o.observe_identity,stop_latch=authority._STOP)
        self.assertEqual(o.path.stat().st_size,0);self.assertEqual(o.calls,0)
        self.assertNotIn(str(o.path),host._BOUNDED_FIXTURES)
        with closing(sqlite3.connect(o.path)) as db,db:db.execute('CREATE TABLE foreign_table(x)')
        self.refused(host.bootstrap_software,o,o.a)
        self.assertEqual(o.calls,0);self.assertFalse(o.marker.exists())
    def test_04_ambient_raw_denial_before_anchor_and_after(self):
        o=self.fresh()
        def verify_denial():
            pin=host._BOUNDED_FIXTURES[str(o.path)]
            self.refused(sc.SecurityControl,o.path)
            self.refused(sc.SecurityControl.initialize,o.path)
            self.refused(host.connect,o.path)
            self.refused(host.connect,o.path,must_exist=True,fixture=pin,component='software_bootstrap')
            self.refused(host.connect,o.path,must_exist=True,fixture=pin,component='enable')
            with closing(sqlite3.connect(o.path)) as raw:
                raw.execute('BEGIN IMMEDIATE')
                self.refused(sc.SecurityControl.in_transaction,raw,install=True)
                raw.rollback()
            self.refused(host.deny_software_workspace,o.workspace)
            self.assertFalse(o.marker.exists())
        o.on_consume=verify_denial
        r=host.bootstrap_software(o,o.a)
        self.assert_actual(o,r)
        self.refused(sc.SecurityControl,o.path)
        self.refused(host.connect,o.path,must_exist=True,fixture=r.pin,component='enable')
        self.refused(host.connect,o.path,must_exist=True,fixture=r.pin,component='software_bootstrap')
        with self.assertRaises(sc.SecurityDenied):
            with host.read_transaction(o.path,fixture=r.pin):pass
        with self.assertRaises(Exception):ProtectedFixtureStore(r.pin)
        self.refused(host.deny_software_workspace,o.workspace)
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
        self.refused(host.bootstrap_software,o,o.a)
        pin=host._BOUNDED_FIXTURES[str(o.path)]
        self.assertTrue(pin._failed);self.assertEqual(o.calls,1)
        self.assertEqual(o.path.stat().st_size,0);self.assertFalse(o.marker.exists())
        self.refused(host.connect,o.path);self.refused(host.bootstrap_software,o,o.a)
    def test_06_lost_consumption(self):
        o=self.fresh();o.lose=True
        self.refused(host.bootstrap_software,o,o.a)
        self.assertTrue(host._BOUNDED_FIXTURES[str(o.path)]._failed)
        self.assertEqual(o.calls,1);self.assertFalse(o.marker.exists())
        self.refused(host.bootstrap_software,o,o.a);self.assertEqual(o.calls,1)
    def test_07_anchor_failure(self):
        o=self.fresh()
        def fail(*a):raise OSError('synthetic publication loss')
        with patch.object(host,'write_anchor',fail):self.refused(host.bootstrap_software,o,o.a)
        self.assertFalse(o.marker.exists())
        self.assertTrue(host._BOUNDED_FIXTURES[str(o.path)]._failed)
        self.refused(host.bootstrap_software,o,o.a);self.assertEqual(o.calls,1)
    def test_08_readback_loss_after_commit(self):
        o=self.fresh()
        actual=host.read_transaction
        @contextmanager
        def fail(*a,**kw):
            with actual(*a,**kw) as db:
                self.assertEqual(db.execute('SELECT policy FROM control').fetchone(),(SOFTWARE_SHA,))
                raise OSError('synthetic readback loss')
                yield db
        with patch.object(host,'read_transaction',fail):self.refused(host.bootstrap_software,o,o.a)
        self.assertTrue(o.marker.exists())
        self.assertTrue(host._BOUNDED_FIXTURES[str(o.path)]._failed)
        with closing(sqlite3.connect(o.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT policy FROM control').fetchone(),(SOFTWARE_SHA,))
            self.assertEqual(reference(db),json.loads(o.marker.read_bytes())['sha256'])
        self.refused(host.bootstrap_software,o,o.a);self.assertEqual(o.calls,1)
    def test_09_authorizer_gate_and_wrong_control(self):
        o=self.fresh()
        actual=sc.SecurityControl.in_transaction
        def observe(db,**kw):
            for sql in ('CREATE TABLE extra(x)','ATTACH DATABASE \'x\' AS other','INSERT INTO missions VALUES (\'x\',\'y\')'):
                with self.assertRaises(sqlite3.Error):db.cursor().execute(sql)
            control=actual(db,**kw)
            self.refused(control.register_grant,sc.MissionGrant('x',frozenset({'calculate'}),frozenset(),1,0,0,1,time.time()+1))
            self.refused(control.reserve,sc.ExecutionRequest.create('x','software_publish_v1',{}))
            # Direct cross-policy control mutation must be denied by authorizer.
            with self.assertRaises(sqlite3.Error):db.cursor().execute('UPDATE control SET policy=?',(LEGACY_SHA,))
            return control
        with patch.object(sc.SecurityControl,'in_transaction',observe):
            r=host.bootstrap_software(o,o.a)
        self.assert_actual(o,r)

    def test_10_anchor_written_then_failure(self):
        o=self.fresh()
        actual=host.write_anchor
        def fail(path,ledger):
            actual(path,ledger);raise OSError('synthetic after publication loss')
        with patch.object(host,'write_anchor',fail):self.refused(host.bootstrap_software,o,o.a)
        self.assertTrue(o.marker.exists());self.assertTrue(host._BOUNDED_FIXTURES[str(o.path)]._failed)
        saved=o.marker.read_bytes()
        with closing(sqlite3.connect(o.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT name FROM sqlite_schema').fetchall(),[])
        self.refused(host.bootstrap_software,o,o.a);self.assertEqual(o.calls,1)
        self.assertEqual(o.marker.read_bytes(),saved)
    def test_11_lost_marker_and_foreign_pin_no_adoption(self):
        o=self.fresh();r=host.bootstrap_software(o,o.a)
        self.assert_actual(o,r)
        wrong=host.FixturePin.__new__(host.FixturePin)
        wrong._identity=o.identity
        self.refused(host.connect,o.path,must_exist=True,fixture=wrong,component='software_bootstrap')
        o.marker.unlink()  # deliberately missing anchor in disposable negative fixture
        self.refused(sc.SecurityControl,o.path)
        self.refused(host.connect,o.path)
        self.refused(host.bootstrap_software,o,o.a)
        self.assertEqual(o.calls,1);self.assertFalse(o.marker.exists())
        self.assertIs(host._BOUNDED_FIXTURES[str(o.path)],r.pin)
