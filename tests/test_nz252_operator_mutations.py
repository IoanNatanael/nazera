"""C3: actual operator session, anchored private SQLite, no real dispatch."""
import ast
import base64
from contextlib import closing, ExitStack
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import re
import threading
import time
import unittest
from unittest.mock import Mock, patch

import execution_authority as auth
import safe_artifacts as safe
import security_control as sc
import security_state as state
import storage_paths
import stop_signal
import test_classic_artifact_provenance as classic
import test_operator_pairing as pairing

REAL_STOP=auth.is_stopped
CSV=b'a,b\n1,2\n'
ENCODED=base64.b64encode(CSV).decode()
ROOT=Path(__file__).resolve().parents[1]
PARAMS={'altitudes_m':[0,'123,5'],'wind_ms':None}


def install(mod,path,names,namespace):
    tree=ast.parse((ROOT/path).read_bytes())
    nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names]
    assert {n.name for n in nodes}==set(names)
    mod.__dict__.update(namespace)
    exec(compile(ast.Module(body=nodes,type_ignores=[]),path,'exec'),mod.__dict__)


class C3OperatorMutation(unittest.TestCase):
    def fixture(self,*,http=False):
        p=None
        if http:
            p=pairing.Pairing();self.addCleanup(p.doCleanups);p.setUp();p.paired()
        c=classic.ClassicProvenance();self.addCleanup(c.doCleanups);c.setUp()
        # Restore the actual STOP implementation instead of the legacy fixture's
        # always-false mock; state is private and independent of real host.
        for key,value in (('is_stopped',REAL_STOP),('_STOP',threading.Event()),
                          ('_STOP_FLIGHT',threading.Lock()),('_STOP_COMPLETE',threading.Event()),
                          ('_STOP_RESULT',None),('_OPERATOR_OWNERS',set()),('_LIVE',{})):
            ctx=patch.object(auth,key,value);ctx.start();self.addCleanup(ctx.stop)
        c.m['status']='approval'
        c.m['tasks'][0].update(provider='python',status='pending',params={})
        c.m['tasks'][1].update(status='pending')
        c.e.save(c.m)
        self.assertIsNone(auth.control().activity())
        c.stubs['python_lab'].NAME=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,80}')
        install(c.stubs['research_tools'],'research_tools.py',{'validate_wind'},{'math':math})
        for mod,fn in (('gemini_api','status'),('gemini_api','generate'),('data_engine','verified_snapshot'),
                       ('research_tools','wind')):
            setattr(c.stubs[mod],fn,Mock(side_effect=AssertionError('unexpected adapter effect: '+fn)))
        if p:
            ctx=patch.object(p.app,'e',c.e);ctx.start();self.addCleanup(ctx.stop)
        return c,p

    def snapshot(self,c):
        # Exclude mutable authority files only when explicitly expecting an
        # admitted operator grant. No mission/files change is still asserted.
        return (c.e.get(c.mid),{p.relative_to(c.base).as_posix():p.read_bytes() if p.is_file() else None
             for p in c.base.rglob('*') if p.name not in ('studio.sqlite',state.anchor_path(c.base/'studio.sqlite').name)})

    def authority_bytes(self,c):
        path=c.base/'studio.sqlite'
        return path.read_bytes(),state.anchor_path(path).read_bytes()

    def calls(self,c):
        return (lambda:c.e.configure_mission(c.mid,'eco',20,False),
                lambda:c.e.edit_task(c.mid,'a',PARAMS),
                lambda:c.e.upload_dataset(c.mid,'a.csv',ENCODED))

    def assert_idle(self,c):
        self.assertIsNone(auth.control().activity())
        self.assertEqual(auth._OPERATOR_OWNERS,set())
        with state.read_transaction(c.base/'studio.sqlite') as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM executions WHERE mission LIKE 'operator:%'").fetchone()[0],0)

    def state(self,c,status):
        m=c.e.get(c.mid);m['status']=status;c.e.save(m);return m

    def post(self,p,path,body,token=pairing.SESSION.encode()):
        wire=p.wire(json.dumps(body).encode(),path=path.encode(),token=token,
                    extra=b'Origin: http://localhost:8773\r\n')
        return p.handler(wire)[1]

    def test_c3_t01_idle_config_status_and_order(self):
        c,_=self.fixture()
        owners=[]
        original=c.e.log
        def log(m,msg,**kw):
            self.assertTrue(sc.LAUNCH_GATE._is_owned())
            self.assertTrue(c.e.LOCK._is_owned())
            owner,kind=auth.control().activity()
            self.assertEqual(kind,'operator');self.assertIn(owner,auth._OPERATOR_OWNERS)
            with state.read_transaction(c.base/'studio.sqlite') as db:
                row=db.execute('SELECT capabilities,routes,calls FROM grants WHERE mission=?',(owner,)).fetchone()
                self.assertEqual((json.loads(row[0]),json.loads(row[1]),row[2]),([],[],0))
            owners.append(owner)
            return original(m,msg,**kw)
        with patch.object(c.e,'log',side_effect=log):
            for status in ('approval','failed','interrupted','waiting'):
                self.state(c,status)
                result=c.e.configure_mission(c.mid,'eco',20,False)
                self.assertEqual(result['profile'],'eco');self.assertEqual(result['status'],status)
                self.assertEqual(c.e.get(c.mid),result);self.assert_idle(c)
        self.assertEqual(len(set(owners)),4)
        c.stubs['gemini_api'].status.assert_not_called()
        # An ungranted offline mission still supports the original budget and
        # explicit model refresh. Operator grant is not a mission grant.
        legacy=deepcopy(c.e.get(c.mid));legacy['id']='a'*12;legacy['status']='approval'
        legacy.pop('security_granted',None);legacy.pop('security_deadline',None)
        c.e.save(legacy)
        with patch.object(c.stubs['gemini_api'],'status',return_value={'configured':True,'enabled':['gemini-approved']}) as status:
            updated=c.e.configure_mission(legacy['id'],'max',35,True)
            status.assert_called_once()
        self.assertEqual((updated['budget'],updated['models']),(35,['gemini-approved']))
        self.assertNotIn('security_granted',updated)
        self.assertFalse(auth.control().grant_exists(legacy['id']))
        self.assert_idle(c)

    def test_c3_t02_idle_upload_bytes_exclusive_and_limits(self):
        c,_=self.fixture()
        for status in ('approval','failed','interrupted'):
            self.state(c,status);name=status+'.csv'
            row=c.e.upload_dataset(c.mid,name,ENCODED)
            self.assertEqual(row['datasets'][name],hashlib.sha256(CSV).hexdigest())
            self.assertEqual((c.root/'datasets'/name).read_bytes(),CSV)
            self.assert_idle(c)
        before=self.snapshot(c)
        with self.assertRaises((ValueError,OSError)):c.e.upload_dataset(c.mid,'approval.csv',ENCODED)
        with patch.object(c.stubs['python_lab'],'MAX_INPUT',len(CSV)*3):
            with self.assertRaises(ValueError):c.e.upload_dataset(c.mid,'over.csv',ENCODED)
        with patch.object(c.e.export_guard,'checked_bytes',side_effect=ValueError('synthetic checked byte refusal')):
            with self.assertRaises(ValueError):c.e.upload_dataset(c.mid,'withheld.csv',ENCODED)
        self.assertEqual(self.snapshot(c),before)
        self.assert_idle(c)

    def test_c3_t03_offline_valid_edit_and_input_constraints(self):
        c,_=self.fixture()
        for status in ('approval','failed','interrupted'):
            self.state(c,status)
            result=c.e.edit_task(c.mid,'a',PARAMS)
            self.assertEqual(result['tasks'][0]['params'],{'altitudes_m':[0,123.5],'wind_ms':None,'area_m2':None,'cp':None})
            self.assertEqual(result['tasks'][0]['status'],'pending')
            self.assertEqual(c.e.get(c.mid),result);self.assert_idle(c)
        before=self.snapshot(c)
        for call in (lambda:c.e.edit_task(c.mid,'a',{'altitudes_m':[True]}),
                     lambda:c.e.edit_task(c.mid,'b',PARAMS),
                     lambda:c.e.configure_mission(c.mid,'eco',True,False),
                     lambda:c.e.upload_dataset(c.mid,'../bad.csv',ENCODED),
                     lambda:c.e.upload_dataset(c.mid,'bad.csv','!'),
                     lambda:c.e.upload_dataset(c.mid,'bad.csv',base64.b64encode(b'\xff').decode())):
            with self.assertRaises((ValueError,OSError)):call()
        self.assertEqual(self.snapshot(c),before);self.assert_idle(c)
        c.stubs['research_tools'].wind.assert_not_called()

    def test_c3_t04_latch_marker_and_persistent_stop_refuse_zero_target_mutation(self):
        c,_=self.fixture()
        # Separate synthetic STOP observations, not a production reset.
        for kind in ('latch','marker','ledger'):
            if kind=='latch':auth.request_emergency_stop()
            elif kind=='marker':stop_signal.request(c.base)
            else:auth.control().emergency_stop()
            before=self.snapshot(c);db=self.authority_bytes(c)
            with patch.object(c.e,'workspace',side_effect=AssertionError('workspace before admission')) as workspace, \
                 patch.object(safe,'write_snapshot',side_effect=AssertionError('effect before admission')) as write:
                for call in self.calls(c):
                    with self.assertRaises(sc.SecurityDenied):call()
                workspace.assert_not_called();write.assert_not_called()
            self.assertEqual(self.snapshot(c),before);self.assertEqual(self.authority_bytes(c),db)
            self.assert_idle(c)
            if kind=='latch':auth._STOP.clear() # fixture only, new scenario
            elif kind=='marker':
                # Remove only this test's known marker to model ledger-only stop.
                (c.base/stop_signal.NAME).unlink()
        self.assertTrue(auth.control().status()['stopped'])

    def test_c3_t05_other_activity_and_legacy_running_checkpoint_deny(self):
        c,_=self.fixture()
        for kind in ('classic','autonomous','shadow','operator'):
            owner='synthetic-'+kind
            auth.control().acquire_activity(owner,kind)
            before=self.snapshot(c);db=self.authority_bytes(c)
            with patch.object(safe,'write_snapshot',side_effect=AssertionError('busy write')) as write:
                for call in self.calls(c):
                    with self.assertRaisesRegex(sc.SecurityDenied,'activity_busy'):call()
                write.assert_not_called()
            self.assertEqual(self.snapshot(c),before);self.assertEqual(self.authority_bytes(c),db)
            self.assertEqual(auth.control().activity(),(owner,kind))
            auth.control().release_activity(owner)
        # Legacy running/planning checkpoint can exist without activity row;
        # operator_session has a second conservative scan.
        with c.e.conn() as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS agent_missions(id TEXT PRIMARY KEY,payload TEXT NOT NULL)')
            db.execute('INSERT INTO agent_missions VALUES (?,?)',('legacy',json.dumps({'status':'running'})))
        before=self.snapshot(c);db=self.authority_bytes(c)
        for call in self.calls(c):
            with self.assertRaisesRegex(sc.SecurityDenied,'activity_busy'):call()
        self.assertEqual(self.snapshot(c),before);self.assertEqual(self.authority_bytes(c),db)
        self.assert_idle(c)

    def test_c3_t06_target_active_waiting_and_grant_change_unchanged(self):
        c,_=self.fixture()
        before=self.snapshot(c)
        c.e.ACTIVE.add(c.mid)
        try:
            for call in self.calls(c):
                with self.assertRaises(ValueError):call()
        finally:c.e.ACTIVE.discard(c.mid)
        self.assertEqual(self.snapshot(c),before);self.assert_idle(c)
        self.state(c,'waiting');before=self.snapshot(c)
        for call in (lambda:c.e.edit_task(c.mid,'a',PARAMS),
                     lambda:c.e.upload_dataset(c.mid,'a.csv',ENCODED),
                     lambda:c.e.configure_mission(c.mid,'eco',21,False),
                     lambda:c.e.configure_mission(c.mid,'eco',20,True)):
            with self.assertRaises((ValueError,sc.SecurityDenied)):call()
        self.assertEqual(self.snapshot(c),before);self.assert_idle(c)
        c.stubs['gemini_api'].status.assert_not_called()

    def test_c3_t07_four_http_callers_busy_and_unauthenticated_no_effect(self):
        c,p=self.fixture(http=True)
        base='/api/missions/'+c.mid
        requests=((base+'/config',{'profile':'eco','budget':20}),
                  (base+'/dataset',{'name':'a.csv','content':ENCODED}),
                  (base+'/params/a',{'params':PARAMS}),
                  ('/api/ecosystem/data/attach',{'mission':c.mid,'id':'a'*32}))
        before=self.snapshot(c)
        for path,body in requests:
            self.assertIn(b'403',self.post(p,path,body,token=b'bad'))
        self.assertEqual(self.snapshot(c),before)
        auth.control().acquire_activity('synthetic-other','shadow')
        db=self.authority_bytes(c)
        with patch.object(c.e,'workspace',side_effect=AssertionError('busy workspace')) as workspace:
            for path,body in requests:
                self.assertIn(b'400',self.post(p,path,body))
            workspace.assert_not_called()
        c.stubs['data_engine'].verified_snapshot.assert_not_called()
        self.assertFalse((c.base/'datasets_library').exists())
        self.assertEqual(self.snapshot(c),before);self.assertEqual(self.authority_bytes(c),db)
        self.assertEqual(auth.control().activity(),('synthetic-other','shadow'))
        auth.control().release_activity('synthetic-other')
        self.assert_idle(c)

    def test_c3_t08_nasa_positive_exact_local_snapshot_single_operator_session(self):
        c,p=self.fixture(http=True)
        d=c.stubs['data_engine']
        ident='a'*32
        install(d,'data_engine.py',{'root','_snapshots','verified_snapshot'},
                {'storage_paths':storage_paths,'json':json,'hashlib':hashlib})
        # Absent library, genuine verified_snapshot would mkdir. Gate and
        # explicit absence check refuse before that local source side effect.
        body={'mission':c.mid,'id':ident}
        before=self.snapshot(c)
        self.assertIn(b'400',self.post(p,'/api/ecosystem/data/attach',body))
        self.assertFalse((c.base/'datasets_library').exists());self.assertEqual(self.snapshot(c),before)
        directory=c.base/'datasets_library'/ident
        raw_digest=safe.write_snapshot(directory,'raw.json',b'{}',exclusive=True)
        csv_digest=safe.write_snapshot(directory,'data.csv',CSV,exclusive=True)
        safe.write_text(directory,'manifest.json',json.dumps({'id':ident,'sha256':{'raw.json':raw_digest,'data.csv':csv_digest}}),exclusive=True)
        read=d.verified_snapshot
        def checked(key):
            self.assertTrue(sc.LAUNCH_GATE._is_owned());self.assertTrue(c.e.LOCK._is_owned())
            self.assertEqual(auth.control().activity()[1],'operator')
            return read(key)
        with patch.object(d,'verified_snapshot',side_effect=checked) as snapshot, \
             patch.object(auth,'operator_configuration',wraps=auth.operator_configuration) as admission:
            self.assertIn(b'200 OK',self.post(p,'/api/ecosystem/data/attach',body))
            snapshot.assert_called_once_with(ident);admission.assert_called_once()
        name='nasa-'+ident[:12]+'.csv'
        self.assertEqual((c.root/'datasets'/name).read_bytes(),CSV)
        self.assertEqual(c.e.get(c.mid)['datasets'][name],csv_digest);self.assert_idle(c)

    def test_c3_t09_admitted_errors_release_owner_and_keep_orphan_unconfirmed(self):
        c,_=self.fixture()
        before=self.snapshot(c)
        with patch.object(c.stubs['research_tools'],'validate_wind',side_effect=ValueError('synthetic validation')):
            with self.assertRaises(ValueError):c.e.edit_task(c.mid,'a',PARAMS)
        self.assertEqual(self.snapshot(c),before);self.assert_idle(c)
        with patch.object(c.e,'log',side_effect=RuntimeError('synthetic checkpoint failure')):
            with self.assertRaises(RuntimeError):c.e.upload_dataset(c.mid,'orphan.csv',ENCODED)
        orphan=c.root/'datasets/orphan.csv'
        self.assertEqual(orphan.read_bytes(),CSV)
        self.assertEqual(c.e.get(c.mid),before[0]);self.assert_idle(c)
        # No rollback/delete and no adoption/retry of the existing path.
        with self.assertRaises((ValueError,OSError)):c.e.upload_dataset(c.mid,'orphan.csv',ENCODED)
        self.assertEqual(orphan.read_bytes(),CSV);self.assertEqual(c.e.get(c.mid),before[0])
        self.assert_idle(c)
        # A distinct legitimate edit is possible after explicit error handling.
        self.assertEqual(c.e.edit_task(c.mid,'a',PARAMS)['tasks'][0]['status'],'pending')
        self.assert_idle(c)

    def test_c3_t10_concurrent_stop_lock_order_and_inflight_no_rollback(self):
        c,_=self.fixture()
        before=self.snapshot(c);entered=threading.Event();done=threading.Event()
        real=c.e.LOCK;errors=[];results=[]
        class ObservedLock:
            def __enter__(self):
                if threading.current_thread().name=='synthetic-config':
                    if not sc.LAUNCH_GATE._is_owned():raise AssertionError('LOCK before LAUNCH_GATE')
                    entered.set()
                real.acquire();return self
            def __exit__(self,*_):real.release()
        def operation():
            try:c.e.configure_mission(c.mid,'eco',20,False)
            except Exception as exc:errors.append(exc)
            finally:done.set()
        def reconcile():
            results.append(auth.emergency_stop())
        with patch.object(c.e,'LOCK',ObservedLock()):
            with real:
                worker=threading.Thread(target=operation,name='synthetic-config',daemon=True);worker.start()
                self.assertTrue(entered.wait(3))
                start=time.monotonic_ns();requested=auth.request_emergency_stop();elapsed=time.monotonic_ns()-start
                self.assertEqual(requested['persistence'],'PERSISTENCE_UNCONFIRMED')
                self.assertTrue(auth._STOP.is_set());self.assertFalse(done.is_set())
                reconciler=threading.Thread(target=reconcile,daemon=True);reconciler.start()
                self.assertFalse(auth._STOP_COMPLETE.is_set())
            worker.join(5);reconciler.join(5)
        self.assertFalse(worker.is_alive());self.assertFalse(reconciler.is_alive())
        self.assertEqual(len(errors),1);self.assertIsInstance(errors[0],sc.SecurityDenied)
        self.assertEqual(c.e.get(c.mid),before[0])
        self.assertFalse((c.root/'datasets').exists())
        self.assertTrue(auth.control().status()['stopped']);self.assert_idle(c)
        self.assertEqual(results[0]['persistence'],'PERSISTENCE_RECORDED')
        print('C3_STOP_LATCH_NS',elapsed,'persistence_after_lock_release',results[0]['persistence'],flush=True)
        # Separate private fixture: STOP after an already-admitted file effect
        # does not promise physical rollback. Finish existing metadata once.
        c,_=self.fixture()
        original=safe.write_snapshot
        def write(*args,**kw):
            digest=original(*args,**kw);auth.request_emergency_stop();return digest
        with patch.object(safe,'write_snapshot',side_effect=write) as effect:
            c.e.upload_dataset(c.mid,'admitted.csv',ENCODED)
            effect.assert_called_once()
        self.assertTrue(auth.is_stopped())
        self.assertEqual((c.root/'datasets/admitted.csv').read_bytes(),CSV)
        self.assertEqual(c.e.get(c.mid)['datasets']['admitted.csv'],hashlib.sha256(CSV).hexdigest())
        self.assert_idle(c)
        with self.assertRaises(sc.SecurityDenied):c.e.upload_dataset(c.mid,'new.csv',ENCODED)
        self.assertFalse((c.root/'datasets/new.csv').exists())
