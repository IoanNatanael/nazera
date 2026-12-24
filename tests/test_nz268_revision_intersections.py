"""Three additional deterministic B+ intersection oracles, frozen product only."""
import sqlite3
import threading
from contextlib import closing
from unittest import TestCase
from unittest.mock import patch

import execution_authority as auth
import security_control as sc
import security_state as state
import stop_signal
from test_nz262_revision import Revision


class RevisionIntersections(TestCase):
    def setUp(self):
        f=Revision('test_prepare_start_full');f.setUp()
        self.addCleanup(f.doCleanups)
        self.f=f;self.e=f.e;self.mid=f.mid

    def start_successor(self):
        m=self.f.prepare();mid=m['id'];edge=self.f.edge(mid)
        with patch.object(self.e.threading,'Thread') as outer:
            self.e.start_revision(mid,state.revision_digest(edge))
            run=outer.call_args.kwargs['target']
        self.addCleanup(self.e.ACTIVE.discard,mid)
        return mid,edge,run

    def test_s_restore_m0_only_old_handle_never_requalified(self):
        f=self.f
        with f.synthetic():
            path=f.f.base/'studio.sqlite'
            anchor=state.anchor_path(path)
            old=self.e.get(self.mid)
            handle=self.e.public_mission(old,include_artifacts=True)['artifacts'][0]
            raw,name=self.e.read_public_artifact(self.mid,handle)
            self.assertTrue(raw);self.assertEqual(name,'result.md')
            # Closed private rollback-journal DB image before T1. Restore DB
            # alone, deliberately preserving the newer independent marker.
            old_db=path.read_bytes();old_anchor=anchor.read_bytes()
            new=f.prepare();mid=new['id']
            self.assertIsNotNone(f.edge(mid))
            with self.assertRaises((ValueError,sc.SecurityDenied)):
                self.e.read_public_artifact(self.mid,handle)
            newer=anchor.read_bytes();self.assertNotEqual(newer,old_anchor)
            path.write_bytes(old_db)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute('SELECT revoked FROM grants WHERE mission=?',(self.mid,)).fetchone()[0],0)
                self.assertIsNone(db.execute('SELECT 1 FROM missions WHERE id=?',(mid,)).fetchone())
            self.assertEqual(anchor.read_bytes(),newer)
            with self.assertRaisesRegex(sc.SecurityDenied,'^security_state_reconciliation_required$'):
                self.e.read_public_artifact(self.mid,handle)
            projection=self.e.public_mission(old,include_artifacts=True)
            self.assertEqual(projection.get('artifacts'),[])
            self.assertIsNone(projection['final_artifact'])
            with self.assertRaisesRegex(sc.SecurityDenied,'^security_state_reconciliation_required$'):
                self.e.revision_preview(self.mid)
            f.transport.assert_not_called()
            self.assertEqual(anchor.read_bytes(),newer)

    def test_q_wrong_same_model_quota_receipt_refused_before_transport(self):
        f=self.f
        with f.synthetic():
            mid,edge,run=self.start_successor()
            model=edge['proposal']['routes'][0][7:]
            wrong=next(x for x in edge['proposal']['quota_links'] if x['model']==model)
            self.assertTrue(f.q.reservation_matches(wrong['execution_id'],model,wrong['row_id']))
            original=f.q.reserve;record=auth.record_quota;observed=[]
            def substitute(*args,**kw):
                new_row=original(*args,**kw);execution_id=kw['execution_id']
                self.assertNotEqual(execution_id,wrong['execution_id'])
                self.assertNotEqual(new_row,wrong['row_id'])
                self.assertTrue(f.q.reservation_matches(execution_id,model,new_row))
                self.assertFalse(f.q.reservation_matches(execution_id,model,wrong['row_id']))
                return wrong['row_id']
            def capture(route,receipt):
                self.assertEqual(receipt,'gemini:'+str(wrong['row_id']))
                try:record(route,receipt)
                except sc.SecurityDenied as denied:
                    observed.append(str(denied))
                    raise
                self.fail('foreign execution receipt was accepted')
            with patch.object(f.q,'reserve',side_effect=substitute),patch.object(auth,'record_quota',side_effect=capture):
                run()
            self.assertEqual(observed,['quota_binding_denied'])
            f.transport.assert_not_called()
            with state.read_transaction(f.f.base/'studio.sqlite') as db:
                rows=db.execute('SELECT state,transport_started,quota_receipt FROM executions WHERE mission=?',(mid,)).fetchall()
                self.assertEqual(len(rows),1)
                self.assertEqual(rows[0][:2],('uncertain',0))
                self.assertIsNone(rows[0][2])
            with state.read_transaction(f.f.base/'quota.sqlite') as db:
                self.assertEqual(f.q.mission_count(db,mid),1) # committed charge is retained, no replay
            self.assertIsNone(self.e.public_mission(self.e.get(mid))['final_artifact'])
            with self.assertRaises(sc.SecurityDenied):
                self.e.start_revision(mid,state.revision_digest(edge))

    def test_s_q_stop_latch_during_m1_quota_link_before_commit(self):
        f=self.f
        with f.synthetic():
            mid,edge,run=self.start_successor()
            latch=threading.Event();entered=threading.Event();release=threading.Event()
            original=f.q._link;observed=[];errors=[];stop_result=[]
            def link(c,ident,ledger,row):
                original(c,ident,ledger,row)
                observed.append((ident,ledger,row))
                entered.set()
                if not release.wait(15):raise AssertionError('quota rendezvous timeout')
            def worker(fn,out=None):
                try:
                    result=fn()
                    if out is not None:out.append(result)
                except BaseException as exc:errors.append(exc)
            # Same private STOP globals as original NZ262 STOP oracle.
            with patch.object(auth,'_STOP',latch),patch.object(auth,'_STOP_FLIGHT',threading.Lock()),patch.object(auth,'_STOP_COMPLETE',threading.Event()),patch.object(auth,'_STOP_RESULT',None),patch.object(auth,'_LIVE',{}),patch.object(auth,'is_stopped',side_effect=latch.is_set),patch.object(f.q,'_link',side_effect=link):
                runner=threading.Thread(target=worker,args=(run,),daemon=True)
                stopper=threading.Thread(target=worker,args=(auth.emergency_stop,stop_result),daemon=True)
                runner.start()
                try:
                    self.assertTrue(entered.wait(15),'actual M1 quota link not reached')
                    stopper.start()
                    self.assertTrue(latch.wait(15),'STOP latch waited for quota writer')
                    self.assertFalse(release.is_set())
                    f.transport.assert_not_called()
                finally:
                    release.set()
                    runner.join(20)
                    if stopper.ident is not None:stopper.join(20)
                self.assertFalse(runner.is_alive());self.assertFalse(stopper.is_alive())
                self.assertEqual(errors,[])
                self.assertEqual(len(observed),1)
                self.assertEqual(len(stop_result),1)
                self.assertTrue(stop_result[0]['persisted'])
                self.assertTrue(stop_signal.requested(f.f.base))
                f.transport.assert_not_called()
                with state.read_transaction(f.f.base/'studio.sqlite') as db:
                    rows=db.execute('SELECT id,state,transport_started,quota_receipt FROM executions WHERE mission=?',(mid,)).fetchall()
                    self.assertEqual(rows,[(observed[0][0],'uncertain',0,None)])
                with state.read_transaction(f.f.base/'quota.sqlite') as db:
                    self.assertEqual(f.q.mission_count(db,mid),1)
                    self.assertEqual(db.execute('SELECT ledger,row_id FROM quota_execution_links WHERE execution_id=?',(observed[0][0],)).fetchone(),observed[0][1:])
                self.assertIsNone(self.e.public_mission(self.e.get(mid))['final_artifact'])
                with self.assertRaises(sc.SecurityDenied):
                    self.e.start_revision(mid,state.revision_digest(edge))
