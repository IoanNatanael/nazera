"""NZ220: real private SQLite/anchor, synthetic leafs and controlled STOP only."""
from contextlib import closing
from pathlib import Path
import hashlib
import sqlite3
import threading
import time
import unittest
from unittest.mock import Mock, patch

import execution_authority as auth
import safe_artifacts as safe
import security_control as sc
import security_state as state
import stop_signal
import test_classic_artifact_provenance as classic

REAL_STOP=auth.is_stopped


class PublicReadLiveness(unittest.TestCase):
    def fixture(self):
        c=classic.ClassicProvenance()
        self.addCleanup(c.doCleanups)
        c.setUp()
        return c

    @staticmethod
    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def test_l01_reserved_writer_no_results_inventory_and_projection(self):
        c=self.fixture();path=c.base/'studio.sqlite';anchor=state.anchor_path(path)
        before=(self.digest(path),self.digest(anchor))
        with c.e.conn() as holder:
            holder.execute('BEGIN IMMEDIATE')
            self.assertEqual(holder.execute('PRAGMA journal_mode').fetchone(),('delete',))
            # The exact NZ217 connector attempts BEGIN IMMEDIATE before return.
            t=time.monotonic_ns()
            with self.assertRaises(sqlite3.OperationalError):
                state.connect(path,timeout=0,must_exist=True)
            baseline=time.monotonic_ns()-t
            t=time.monotonic_ns()
            with patch.object(c.e,'conn',side_effect=AssertionError('writer path forbidden')):
                rows=c.e.all_missions()
                self.assertEqual(len(rows),1)
                loaded=c.e.get(c.mid)
                self.assertEqual(rows[0],loaded)
                view=c.e.public_mission(loaded,include_artifacts=True)
                self.assertEqual(view['artifacts'],[])
                self.assertEqual(view['artifact_names'],{})
                self.assertIsNone(view['final_artifact'])
            candidate=time.monotonic_ns()-t
            print('L01 journal=delete reserved writer held; original connect BUSY ns',baseline,
                  'candidate list/get/projection ns',candidate,flush=True)
            holder.rollback()
        self.assertEqual((self.digest(path),self.digest(anchor)),before)

    def test_l02_anchored_query_only_no_writes_or_creation(self):
        c=self.fixture();path=c.base/'studio.sqlite';anchor=state.anchor_path(path)
        before=(self.digest(path),self.digest(anchor))
        with patch.object(state,'write_anchor',side_effect=AssertionError('read wrote anchor')):
            with state.read_transaction(path) as db:
                self.assertIsInstance(db,state.HostConnection)
                self.assertTrue(db.in_transaction)
                self.assertTrue(db._checked)
                self.assertEqual(db._before,state.validate(db,path))
                self.assertEqual(db.execute('PRAGMA query_only').fetchone(),(1,))
                self.assertEqual(db.execute('PRAGMA journal_mode').fetchone(),('delete',))
                sc.SecurityControl.in_transaction(db)
                for sql in ('CREATE TABLE forbidden_read(x)',"UPDATE control SET stopped=1"):
                    with self.assertRaises(sqlite3.OperationalError):
                        db.execute(sql)
            with self.assertRaises(sc.SecurityDenied):
                with state.read_transaction(c.base/'absent.sqlite'):pass
            self.assertFalse((c.base/'absent.sqlite').exists())
        self.assertEqual((self.digest(path),self.digest(anchor)),before)
        self.assertFalse((c.base/'studio.sqlite-journal').exists())
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertFalse(db.execute("SELECT 1 FROM sqlite_master WHERE name='forbidden_read'").fetchone())

    def test_l03_positive_projection_with_reserved_writer_and_single_capture(self):
        c=self.fixture();a,b=c.m['tasks'];leaf=c.leaf(a,'exact ă');c.select(a,leaf)
        receipt=c.receipt(a,leaf)
        expected=c.e._public_leaf_handle(c.mid,receipt,leaf.path,leaf.text.encode())
        with c.e.conn() as holder:
            holder.execute('BEGIN IMMEDIATE')
            with patch.object(c.e,'conn',side_effect=AssertionError('writer path forbidden')), \
                 patch.object(safe,'classic_snapshots',wraps=safe.classic_snapshots) as read:
                view=c.e.public_mission(c.e.get(c.mid),include_artifacts=True)
                self.assertEqual(view['artifacts'],[expected])
                self.assertEqual(view['tasks'][0]['artifact'],expected)
                self.assertEqual(view['artifact_names'],{expected:'result.md'})
                read.assert_called_once()
                read.reset_mock()
                self.assertEqual(c.e.read_public_artifact(c.mid,expected),(leaf.text.encode(),'result.md'))
                read.assert_called_once()
            holder.rollback()
        old=c.e.get(c.mid);c._nz132_new_attempt(a)
        self.assertEqual(c.e.public_mission(old,include_artifacts=True)['artifacts'],[])
        c.deny(lambda:c.e.read_public_artifact(c.mid,expected))

    def test_l04_held_positive_reader_stop_latch_and_persistence(self):
        c=self.fixture();a,b=c.m['tasks'];leaf=c.leaf(a);c.select(a,leaf)
        handle=c._public_handle();path=c.base/'studio.sqlite'
        held=threading.Event();release=threading.Event();published=threading.Event()
        reader_done=threading.Event();writer_done=threading.Event()
        observations={};timeline={}
        original_read=safe.classic_snapshots;original_write=state.write_anchor
        def read(*args,**kwargs):
            timeline['held']=time.monotonic_ns();held.set()
            if not release.wait(5):raise AssertionError('bounded reader release missing')
            return original_read(*args,**kwargs)
        def publish(*args,**kwargs):
            original_write(*args,**kwargs)
            timeline['anchor_precommit']=time.monotonic_ns();published.set()
        def reader():
            try:observations['read']=c.e.read_public_artifact(c.mid,handle)
            except Exception as exc:observations['read_error']=exc
            finally:
                timeline['reader_end']=time.monotonic_ns();reader_done.set()
        def writer():
            try:observations['stop']=auth.emergency_stop()
            except Exception as exc:observations['stop_error']=exc
            finally:
                timeline['writer_end']=time.monotonic_ns();writer_done.set()
        rt=threading.Thread(target=reader,daemon=True)
        wt=threading.Thread(target=writer,daemon=True)
        with patch.object(auth,'_STOP',threading.Event()), \
             patch.object(auth,'_STOP_FLIGHT',threading.Lock()), \
             patch.object(auth,'_STOP_COMPLETE',threading.Event()), \
             patch.object(auth,'_STOP_RESULT',None), \
             patch.object(auth,'_LIVE',{}),patch.object(auth,'is_stopped',REAL_STOP), \
             patch.object(safe,'classic_snapshots',side_effect=read), \
             patch.object(state,'write_anchor',side_effect=publish):
            try:
                rt.start();self.assertTrue(held.wait(3))
                # A reader in the new path does not hold a RESERVED writer lock.
                t=time.monotonic_ns()
                with closing(sqlite3.connect(path.as_uri()+'?mode=rw',uri=True,timeout=0,isolation_level=None)) as probe:
                    self.assertEqual(probe.execute('PRAGMA journal_mode').fetchone(),('delete',))
                    probe.execute('BEGIN IMMEDIATE');probe.rollback()
                timeline['reserved_probe_ns']=time.monotonic_ns()-t
                # Fast ingress has no SQLite/gate dependency.
                with patch.object(c.e,'conn',side_effect=AssertionError('latch opened DB')), \
                     patch.object(state,'connect',side_effect=AssertionError('latch opened DB')):
                    timeline['latch_start']=time.monotonic_ns()
                    latch=auth.request_emergency_stop()
                    timeline['latch_end']=time.monotonic_ns()
                self.assertTrue(auth.is_stopped())
                self.assertFalse(latch['persisted']);self.assertEqual(latch['state'],'STOP_REQUESTED')
                self.assertEqual(latch['persistence'],'PERSISTENCE_UNCONFIRMED')
                wt.start();self.assertTrue(published.wait(3))
                # Real precommit anchor has been published, but SQLite cannot
                # complete rollback-journal commit until the held reader exits.
                self.assertFalse(reader_done.is_set())
                self.assertFalse(writer_done.is_set())
                self.assertFalse(auth._STOP_COMPLETE.is_set())
                self.assertTrue(stop_signal.requested(c.base))
                timeline['observed_pending']=time.monotonic_ns()
            finally:
                timeline['release']=time.monotonic_ns();release.set()
                if rt.ident is not None:rt.join(5)
                if wt.ident is not None:wt.join(5)
            self.assertFalse(rt.is_alive());self.assertFalse(wt.is_alive())
            self.assertNotIn('read',observations)
            self.assertIsInstance(observations.get('read_error'),sc.SecurityDenied)
            self.assertNotIn('stop_error',observations)
            self.assertTrue(observations['stop']['persisted'])
            self.assertEqual(observations['stop']['persistence'],'PERSISTENCE_RECORDED')
            self.assertTrue(auth._STOP_COMPLETE.is_set())
            with state.read_transaction(path) as db:
                self.assertEqual(db.execute('SELECT stopped FROM control').fetchone(),(1,))
                prior=db.execute('SELECT COUNT(*) FROM executions').fetchone()
            callback=Mock(return_value='forbidden')
            with self.assertRaises(sc.SecurityDenied):c.leaf(b,callback=callback)
            callback.assert_not_called()
            with state.read_transaction(path) as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM executions').fetchone(),prior)
        print('L04 monotonic ns',timeline,'latch_ns',timeline['latch_end']-timeline['latch_start'],
              'post_release_persist_ns',timeline['writer_end']-timeline['release'],flush=True)

    def test_l05_read_error_missing_stale_anchor_fail_closed(self):
        c=self.fixture();a,b=c.m['tasks'];leaf=c.leaf(a);c.select(a,leaf)
        handle=c._public_handle();m=c.e.get(c.mid);path=c.base/'studio.sqlite';anchor=state.anchor_path(path)
        original=anchor.read_bytes()
        with patch.object(state,'validate',side_effect=sc.SecurityDenied('synthetic read error')):
            self.assertEqual(c.e.public_mission(m,include_artifacts=True)['artifacts'],[])
            c.deny(lambda:c.e.read_public_artifact(c.mid,handle))
        anchor.write_text('{"schema":1,"sha256":"invalid"}',encoding='ascii')
        try:
            self.assertEqual(c.e.public_mission(m,include_artifacts=True)['artifacts'],[])
            c.deny(lambda:c.e.read_public_artifact(c.mid,handle))
            c.deny(lambda:c.e.all_missions())
        finally:anchor.write_bytes(original)
        # Missing store with an existing anchor never re-creates the DB.
        saved=path.with_name('offline.sqlite')
        path.rename(saved)
        try:
            self.assertEqual(c.e.public_mission(m,include_artifacts=True)['artifacts'],[])
            c.deny(lambda:c.e.get(c.mid))
            c.deny(lambda:c.e.all_missions())
            c.deny(lambda:c.e.read_public_artifact(c.mid,handle))
            self.assertFalse(path.exists())
        finally:saved.rename(path)
        self.assertEqual(c.e.read_public_artifact(c.mid,handle),(leaf.text.encode(),'result.md'))
