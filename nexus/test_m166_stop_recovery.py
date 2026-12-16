"""M166 exact crash-window regression; no provider calls."""
import threading
import unittest
from unittest.mock import patch

import test_m165_antigravity_controller as baseline
import nexus_antigravity_executor as agy
from nexus_engineering import dispatch, record_dispatch_result, reconcile_saved_attempt
from nexus_orchestrator import AutopilotController, OrchestratorStore
from aml.stop_control import local_antigravity_stop_fenced


class StopRecoveryTests(unittest.TestCase):
    setUp=baseline.ControllerTests.setUp
    add=baseline.ControllerTests.add
    prepare=baseline.ControllerTests.prepare

    def _stopped(self, action):
        f=self.prepare()
        mid='M-FALLBACK'
        previous=self.store.mark_dispatched(mid,actual_executor='CODEX_1')
        original=agy.run_host
        captured={}
        def after_seal(job,cancel):
            observed=original(job,cancel)
            self.assertEqual(observed.status,'SUCCESS')
            captured['job']=job
            captured['original']=observed
            # Real controller operation while the control is active,
            # after host finish() wrote its valid seal, before dispatch saves.
            response=getattr(self.ap,action+'_local_mission')(mid,job['attempt_id'])
            self.assertTrue(response['ok'],response)
            self.assertTrue(local_antigravity_stop_fenced(self.store,self.store.get(mid)))
            return observed
        with patch.object(agy,'run_host',side_effect=after_seal):
            attempt,r=dispatch(self.ap,self.store.get(mid),threading.Event(),
                               replaces_attempt=previous,executor='ANTIGRAVITY',mode='ENGINEERING')
        self.assertEqual(r.reason_code,'STOP_OR_PAUSE')
        self.assertEqual(f.launches,1)
        self.assertEqual(agy.recover_host(captured['job'],threading.Event()).status,'SUCCESS')
        # Last promotion also fences an originally verified result.
        self.assertTrue(record_dispatch_result(self.ap,mid,attempt,captured['original'],executor='ANTIGRAVITY'))
        self.assertEqual(self.store.get(mid)['state'],'UNCERTAIN')
        self.assertEqual(self.store.get(mid)['error'],'STOP_OR_PAUSE')
        # Simulate the missing controller record at the exact crash window.
        self.store.set_setting('engineering_result:'+attempt,'{}')
        self.store.set_setting('engineering_result_job_digest:'+attempt,'')
        with self.store._lock,self.store.db:
            self.store.db.execute("UPDATE missions SET state='DISPATCHED',response='',error=NULL WHERE id=?",(mid,))
        recovered=OrchestratorStore(self.store.root)
        self.addCleanup(recovered.close)
        recovered.recover_after_restart()
        ap=AutopilotController(recovered,background=False); ap.enabled=True
        self.addCleanup(ap.stop)
        recovered.set_setting('antigravity_experimental','0')
        f.resolver.return_value=None
        with patch.object(agy,'run_host') as launch, patch('nexus_opencode_host.run_host') as fallback:
            observed=reconcile_saved_attempt(ap,recovered.get(mid),threading.Event())
            self.assertEqual((observed.status,observed.effect,observed.reason_code),
                             ('UNCERTAIN','CONFIRMED','STOP_OR_PAUSE'))
            self.assertEqual(observed.evidence['recovery'],'VERIFIED')
            self.assertEqual(ap.recover_saved_engineering(now=100),1)
            row=recovered.get(mid)
            self.assertEqual((row['state'],row['error'],row['attempt_id']),('UNCERTAIN','STOP_OR_PAUSE',attempt))
            self.assertIn('AGY_LOCAL_EXECUTION_OBSERVED',row['response'])
            self.assertEqual(ap.recover_saved_engineering(now=161),0)
            launch.assert_not_called(); fallback.assert_not_called()
        self.assertEqual(f.launches,1)
        self.assertFalse(local_antigravity_stop_fenced(recovered,dict(row,attempt_id='other-attempt')))

    def test_stop_after_seal(self):
        self._stopped('stop')

    def test_pause_after_seal(self):
        self._stopped('pause')


if __name__=='__main__':
    unittest.main()
