"""Additional distinct B+ accounting and terminal oracles."""
import json,io,time
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch
import security_control as sc
import security_state as state
import execution_authority as auth
from test_nz262_revision import Revision

class RevisionExtra(TestCase):
    def setUp(self):
        f=Revision('test_prepare_start_full');f.setUp();self.addCleanup(f.doCleanups)
        self.f=f;self.e=f.e;self.mid=f.mid
    def test_b08_residual_failed_revoked_all_dimensions_and_active_slot(self):
        f=self.f
        with f.synthetic():
            ctl=auth.control()
            ctl.acquire_activity(self.mid,'classic')
            # Actual ledger reservations only, no callback/provider operation.
            for i,outcome in enumerate(('failed','revoked')):
                req=sc.ExecutionRequest.create(self.mid,'calculate',{'fixture':'synthetic old history '+str(i)},seconds=17)
                lease=ctl.reserve(req)
                if outcome=='revoked':ctl.cancel(lease.execution_id)
                else:
                    ctl.dispatch(lease,req)
                    ctl.finalize(lease.execution_id,sc.ExecutionOutcome('failed',True,False,observed_calls=0))
            ctl.release_activity(self.mid)
            m=f.prepare();mid=m['id'];edge=f.edge(mid);cap=edge['proposal']['limits']
            # Unanchored orphan grant flag must not be adopted.
            orphan={**m,'security_granted':True}
            with self.e.conn() as db:
                db.execute('BEGIN IMMEDIATE')
                db.execute('UPDATE missions SET payload=? WHERE id=?',(json.dumps(orphan),mid))
            with self.assertRaises(sc.SecurityDenied):self.e.start_revision(mid,state.revision_digest(edge))
            self.assertFalse(ctl.grant_exists(mid))
            self.assertIsNone(self.e.public_mission(orphan)['revision']['start_approval'])
            with self.e.conn() as db:
                db.execute('BEGIN IMMEDIATE')
                db.execute('UPDATE missions SET payload=? WHERE id=?',(json.dumps(m),mid))
            ctl.acquire_activity('synthetic-other','shadow')
            with self.assertRaises(sc.SecurityDenied):self.e.start_revision(mid,state.revision_digest(edge))
            self.assertFalse(ctl.grant_exists(mid));ctl.release_activity('synthetic-other')
            with patch.object(self.e.threading,'Thread'):
                self.e.start_revision(mid,state.revision_digest(edge))
            with state.read_transaction(f.f.base/'studio.sqlite') as db:
                used=db.execute('SELECT count(*),sum(calls),sum(tokens),sum(seconds) FROM executions WHERE mission=?',(self.mid,)).fetchone()
                row=db.execute('SELECT actions,calls,tokens,seconds,deadline,capabilities,routes,cloud_data FROM grants WHERE mission=?',(mid,)).fetchone()
                expected=tuple(cap[k]-n for k,n in zip(('actions','calls','tokens','seconds'),used))
                self.assertEqual(row[:4],expected);self.assertEqual(row[4],cap['deadline'])
                self.assertEqual(json.loads(row[5]),['delegate']);self.assertEqual(set(json.loads(row[6])),set(edge['proposal']['routes']))
                self.assertEqual(json.loads(row[7]),['LOCAL'])
            f.transport.assert_not_called();self.e.ACTIVE.discard(mid)
    def test_b09_uncertainty_and_deadline_before_m0_revocation(self):
        f=self.f
        with f.synthetic():
            ctl=auth.control()
            old=self.e.get(self.mid)
            with patch.object(self.e.time,'time',return_value=old['security_deadline']-180):
                with self.assertRaises(sc.SecurityDenied):self.e.revision_preview(self.mid)
            self.assertIsNone(f.edge(self.mid))
            ctl.acquire_activity(self.mid,'classic')
            req=sc.ExecutionRequest.create(self.mid,'delegate',{'prompt':'synthetic uncertain history'},destination='gemini:gemini-a',calls=1,tokens=1,seconds=1)
            lease=ctl.reserve(req);ctl.dispatch(lease,req)
            ctl.finalize(lease.execution_id,sc.ExecutionOutcome('uncertain',False,True))
            ctl.release_activity(self.mid)
            with self.assertRaises(sc.SecurityDenied):self.e.revision_preview(self.mid)
            self.assertIsNone(f.edge(self.mid));self.assertTrue(ctl.grant_exists(self.mid));f.transport.assert_not_called()
    def test_b17_global_cooldown_and_quota_exhausted_before_prepare(self):
        f=self.f
        with f.synthetic():
            f.q.cooldown('gemini-a',300,'synthetic cooldown')
            with self.assertRaises(sc.SecurityDenied):self.e.revision_preview(self.mid)
            self.assertIsNone(f.edge(self.mid))
            with f.q.connection() as db:
                db.execute('BEGIN IMMEDIATE')
                db.execute('UPDATE cooldown SET until=?',(time.time()-1,))
            for _ in range(17):f.q.reserve_external_mission(self.mid,20)
            with self.assertRaises(sc.SecurityDenied):self.e.revision_preview(self.mid)
            self.assertIsNone(f.edge(self.mid));self.assertTrue(auth.control().grant_exists(self.mid))
            f.transport.assert_not_called()
    def test_b18_fresh_revise_is_hold_and_no_recursive_chain(self):
        f=self.f
        with f.synthetic():
            m=f.prepare();mid=m['id'];edge=f.edge(mid)
            with patch.object(self.e.threading,'Thread') as outer:
                self.e.start_revision(mid,state.revision_digest(edge));run=outer.call_args.kwargs['target']
            def revise(request,timeout):
                original=f.fake_transport(request,timeout)
                if 'R3-A. Returnează' in auth.current().arguments['prompt']:
                    obj=json.load(original);obj['candidates'][0]['content']['parts'][0]['text']=json.dumps({'verdict':'revise','findings':'synthetic HOLD'})
                    return io.BytesIO(json.dumps(obj).encode())
                return original
            f.transport.side_effect=revise
            run()
            fresh=self.e.get(mid);visible=self.e.public_mission(fresh)
            self.assertEqual(f.transport.call_count,2);self.assertEqual(fresh['status'],'interrupted')
            self.assertIsNone(visible['final_artifact']);self.assertEqual(visible['revision']['history'][1]['state'],'HOLD')
            with self.assertRaises(sc.SecurityDenied):self.e.revision_preview(mid)
            with self.assertRaises(sc.SecurityDenied):self.e.start(mid,retry=True)
            auth.control().revoke_mission(mid)
            # Restore the inactive checkpoint in the private fixture: an old
            # (even revoked) M1 grant cannot be reused or issued again.
            with self.e.conn() as db:
                db.execute('BEGIN IMMEDIATE')
                db.execute('UPDATE missions SET payload=? WHERE id=?',(json.dumps(m),mid))
            with self.assertRaises(sc.SecurityDenied):self.e.start_revision(mid,state.revision_digest(edge))
            self.assertEqual(f.transport.call_count,2)
