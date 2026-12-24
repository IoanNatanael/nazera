"""NZ255 exact operator pre-admission writer boundary and error provenance."""
from contextlib import closing
import sqlite3
import time
import threading
import unittest
from unittest.mock import Mock, patch

import execution_authority as auth
import security_control as sc
import security_state as state
import storage_paths
import safe_artifacts as safe
import test_nz252_operator_mutations as c3
import test_operator_pairing as pairing

BUSY='operator_admission_busy'


def synthetic_error(code=None,message='database is locked'):
    error=sqlite3.OperationalError(message)
    if code is not None:error.sqlite_errorcode=code
    return error


class OperatorAdmissionBusy(unittest.TestCase):
    def fixture(self,*,http=False):
        f=c3.C3OperatorMutation()
        self.addCleanup(f.doCleanups)
        c,p=f.fixture(http=http)
        return f,c,p

    def bytes(self,c):
        path=c.base/'studio.sqlite'
        return path.read_bytes(),state.anchor_path(path).read_bytes()

    def locked(self,c):
        path=c.base/'studio.sqlite'
        return sqlite3.connect(path.as_uri()+'?mode=rw',uri=True,timeout=0,isolation_level=None)

    def test_a01_actual_preflight_busy_three_and_http(self):
        f,c,p=self.fixture(http=True)
        before=f.snapshot(c);disk=self.bytes(c)
        actual=state.connect;timings=[]
        with closing(self.locked(c)) as db:
            db.execute('BEGIN EXCLUSIVE')
            try:
                def trace(*a,**kw):
                    self.assertEqual(kw['timeout'],0.1)
                    self.assertTrue(kw['must_exist']);self.assertIs(kw['_operator_existing'],True)
                    started=time.monotonic_ns()
                    try:return actual(*a,**kw)
                    finally:timings.append(time.monotonic_ns()-started)
                with patch.object(state,'connect',side_effect=trace) as connect, \
                     patch.object(c.e,'workspace',side_effect=AssertionError('busy workspace')) as workspace, \
                     patch.object(safe,'write_snapshot',side_effect=AssertionError('busy write')) as write:
                    for call in f.calls(c):
                        with self.assertRaisesRegex(sc.SecurityDenied,'^'+BUSY+'$'):call()
                    base='/api/missions/'+c.mid
                    for path,body in ((base+'/config',{'profile':'eco','budget':20}),
                                      (base+'/dataset',{'name':'a.csv','content':c3.ENCODED}),
                                      (base+'/params/a',{'params':c3.PARAMS}),
                                      ('/api/ecosystem/data/attach',{'mission':c.mid,'id':'a'*32})):
                        reply=f.post(p,path,body)
                        self.assertIn(b'400',reply)
                        self.assertNotIn(b'200 OK',reply)
                    self.assertEqual(connect.call_count,7)
                    workspace.assert_not_called();write.assert_not_called()
            finally:db.rollback()
        self.assertEqual(f.snapshot(c),before)
        self.assertEqual(self.bytes(c),disk)
        f.assert_idle(c)
        c.stubs['data_engine'].verified_snapshot.assert_not_called()
        self.assertTrue(all(0<n<2_000_000_000 for n in timings),timings)
        print('PRE_ADMISSION_PREFLIGHT_NS',timings,flush=True)

    def test_a02_actual_second_begin_busy_after_preflight(self):
        f,c,_=self.fixture()
        before=f.snapshot(c);disk=self.bytes(c)
        actual=state.connect;acquired=[]
        with closing(self.locked(c)) as rival:
            def interpose(*a,**kw):
                result=actual(*a,**kw)
                # First BEGIN and anchor validation really passed. The rival
                # now holds the actual DB before the first admission BEGIN.
                self.assertFalse(result.in_transaction)
                self.assertEqual(result.execute('PRAGMA busy_timeout').fetchone(),(20000,))
                rival.execute('BEGIN EXCLUSIVE');acquired.append(1)
                return result
            cb=Mock(side_effect=AssertionError('busy callback'))
            try:
                started=time.monotonic_ns()
                with patch.object(state,'connect',side_effect=interpose) as used:
                    with self.assertRaisesRegex(sc.SecurityDenied,'^'+BUSY+'$'):
                        auth.operator_configuration(cb)
                    used.assert_called_once()
                elapsed=time.monotonic_ns()-started
            finally:rival.rollback()
        self.assertEqual(acquired,[1]);cb.assert_not_called()
        self.assertEqual(f.snapshot(c),before);self.assertEqual(self.bytes(c),disk)
        f.assert_idle(c)
        self.assertLess(elapsed,2_000_000_000)
        print('PRE_ADMISSION_SECOND_BEGIN_NS',elapsed,flush=True)

    def test_a03_error_codes_not_messages_and_anchor_validation(self):
        for code in (sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED,
                     sqlite3.SQLITE_BUSY | (2<<8),sqlite3.SQLITE_LOCKED | (1<<8)):
            self.assertTrue(state._sqlite_writer_busy(synthetic_error(code,'unrelated wording')))
        for code in (None,sqlite3.SQLITE_IOERR,sqlite3.SQLITE_CORRUPT,sqlite3.SQLITE_CANTOPEN):
            self.assertFalse(state._sqlite_writer_busy(synthetic_error(code)))
        f,c,_=self.fixture();disk=self.bytes(c)
        marker=state.anchor_path(c.base/'studio.sqlite')
        marker.write_text('{"schema":1,"sha256":"mismatch"}',encoding='ascii')
        cb=Mock()
        with self.assertRaisesRegex(sc.SecurityDenied,'^security_state_reconciliation_required$'):
            auth.operator_configuration(cb)
        cb.assert_not_called();self.assertEqual(marker.read_text(),'{"schema":1,"sha256":"mismatch"}')
        # Restore only the test fixture to run distinct validation-phase fault.
        marker.write_bytes(disk[1]);before=self.bytes(c)
        injected=synthetic_error(sqlite3.SQLITE_BUSY)
        with patch.object(state,'validate',side_effect=injected):
            with self.assertRaises(sqlite3.OperationalError) as caught:auth.operator_configuration(cb)
            self.assertIs(caught.exception,injected)
        cb.assert_not_called();self.assertEqual(self.bytes(c),before);f.assert_idle(c)

    def test_a04_first_use_creation_is_not_existing_busy_no_effect(self):
        f,c,_=self.fixture();root=c.base/'new';root.mkdir(mode=0o700)
        p=root/'studio.sqlite';actual=state.connect;callback=Mock(return_value=7)
        rival=[]
        def interpose(*args,**kwargs):
            self.assertFalse(kwargs['must_exist']);self.assertIs(kwargs['_operator_existing'],False)
            result=actual(*args,**kwargs);self.assertTrue(p.is_file())
            db=sqlite3.connect(p.as_uri()+'?mode=rw',uri=True,timeout=0,isolation_level=None)
            rival.append(db);db.execute('BEGIN EXCLUSIVE')
            return result
        with patch.object(storage_paths,'workspace_data',return_value=root), \
             patch.object(c.e,'workspace_data',return_value=root):
            try:
                with patch.object(state,'connect',side_effect=interpose):
                    with self.assertRaises(sqlite3.OperationalError) as caught:
                        auth.operator_configuration(callback)
                    self.assertEqual(caught.exception.sqlite_errorcode,sqlite3.SQLITE_BUSY)
            finally:
                for db in rival:db.rollback();db.close()
            callback.assert_not_called()
            self.assertTrue(p.exists());self.assertFalse(state.anchor_path(p).exists())
            with closing(sqlite3.connect(p)) as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0],0)
            # Distinct genuinely fresh root: existing first-use support remains.
            fresh=root/'fresh';fresh.mkdir()
            with patch.object(storage_paths,'workspace_data',return_value=fresh), \
                 patch.object(c.e,'workspace_data',return_value=fresh):
                self.assertEqual(auth.operator_configuration(callback),7)
                callback.assert_called_once()
                self.assertIsNone(auth.control().activity())
                self.assertTrue(state.anchor_path(fresh/'studio.sqlite').is_file())
                with state.read_transaction(fresh/'studio.sqlite') as db:
                    self.assertEqual(db.execute("SELECT COUNT(*) FROM missions").fetchone()[0],0)

    def test_a05_anchor_precommit_fault_never_normalized(self):
        f,c,_=self.fixture();cb=Mock()
        actual=state.write_anchor;lost=synthetic_error(sqlite3.SQLITE_BUSY);writes=[]
        def fault(path,digest):
            actual(path,digest);writes.append(digest)
            raise lost
        before=self.bytes(c)
        with patch.object(state,'write_anchor',side_effect=fault):
            with self.assertRaises(sqlite3.OperationalError) as caught:
                auth.operator_configuration(cb)
            self.assertIs(caught.exception,lost)
        cb.assert_not_called();self.assertEqual(len(writes),1)
        self.assertNotEqual(self.bytes(c)[1],before[1])
        self.assertEqual(self.bytes(c)[0],before[0])
        self.assertEqual(auth._OPERATOR_OWNERS,set())
        with self.assertRaisesRegex(sc.SecurityDenied,'^security_state_reconciliation_required$'):
            auth.operator_configuration(cb)
        cb.assert_not_called()

    def test_a06_post_commit_confirmation_loss_stays_uncertain(self):
        f,c,_=self.fixture();cb=Mock()
        real=state.HostConnection.commit;lost=synthetic_error(sqlite3.SQLITE_BUSY);commits=[]
        def fault(db):
            result=real(db);commits.append(1)
            raise lost
        with patch.object(state.HostConnection,'commit',new=fault):
            with self.assertRaises(sqlite3.OperationalError) as caught:auth.operator_configuration(cb)
            self.assertIs(caught.exception,lost)
        self.assertEqual(commits,[1]);cb.assert_not_called()
        owner,kind=auth.control().activity()
        self.assertEqual(kind,'operator')
        self.assertTrue(auth.control().grant_exists(owner));self.assertEqual(auth._OPERATOR_OWNERS,set())
        with self.assertRaisesRegex(sc.SecurityDenied,'activity_busy'):auth.operator_configuration(cb)
        cb.assert_not_called();self.assertEqual(auth.control().activity(),(owner,kind))
        # Explicit test-only cleanup after observing the retained owner.
        auth.control().release_activity(owner)

    def test_a07_callback_and_cleanup_errors_not_admission_busy(self):
        f,c,_=self.fixture();err=synthetic_error(sqlite3.SQLITE_BUSY);cb=Mock(side_effect=err)
        with self.assertRaises(sqlite3.OperationalError) as caught:auth.operator_configuration(cb)
        self.assertIs(caught.exception,err);cb.assert_called_once();f.assert_idle(c)
        called=Mock(return_value=7)
        # Admission uses the narrow transaction; the unchanged generic engine
        # connection is cleanup only here. Fail it after callback effect.
        with patch.object(c.e,'conn',side_effect=err) as cleanup:
            with self.assertRaises(sqlite3.OperationalError) as caught:auth.operator_configuration(called)
            self.assertIs(caught.exception,err);cleanup.assert_called_once()
        called.assert_called_once()
        owner,kind=auth.control().activity()
        self.assertEqual(kind,'operator');self.assertEqual(auth._OPERATOR_OWNERS,set())
        with self.assertRaisesRegex(sc.SecurityDenied,'activity_busy'):auth.operator_configuration(called)
        called.assert_called_once()
        auth.control().release_activity(owner);f.assert_idle(c)

    def test_a08_idle_timeout_restored_and_cleanup_unchanged(self):
        f,c,_=self.fixture()
        original=state.HostConnection.begin_operator_admission;seen=[]
        def verify(db,*,existing):
            result=original(db,existing=existing)
            seen.append((existing,db.execute('PRAGMA busy_timeout').fetchone()[0],db._checked))
            return result
        original_conn=c.e.conn;callback=Mock(return_value=123)
        with patch.object(state.HostConnection,'begin_operator_admission',new=verify), \
             patch.object(c.e,'conn',wraps=original_conn) as cleanup:
            self.assertEqual(auth.operator_configuration(callback),123)
            cleanup.assert_called_once_with()
        self.assertEqual(seen,[(True,20000,True),(True,20000,True)])
        callback.assert_called_once();f.assert_idle(c)
        with c.e.conn() as db:
            self.assertEqual(db.execute('PRAGMA busy_timeout').fetchone(),(20000,))

# Direct historical operator_session callers have unsafe top-level imports in
# their original module. Compile ONLY the exact two selected method AST bodies
# from the pinned source; use the existing actual anchored private C3 fixture.
# No assertion edits, mocked authority, live provider, or process.
class HistoricalOperator(unittest.TestCase):
    def setUp(self):
        f=c3.C3OperatorMutation();self.addCleanup(f.doCleanups);f.fixture()

def _install_historical_operator():
    import ast
    from pathlib import Path
    path=Path(__file__).resolve().with_name('test_execution_dispatch.py')
    tree=ast.parse(path.read_bytes())
    original=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='DispatchTests')
    names={'test_recovery_cannot_clear_idle_leaf_of_live_operator_session',
           'test_emergency_stop_is_model_independent_and_latched'}
    selected=[n for n in original.body if isinstance(n,ast.FunctionDef) and n.name in names]
    assert {node.name for node in selected}==names
    ns={'SecurityDenied':sc.SecurityDenied,'patch':patch}
    exec(compile(ast.Module(body=selected,type_ignores=[]),str(path),'exec'),ns)
    for name in names:setattr(HistoricalOperator,name,ns[name])

_install_historical_operator()
