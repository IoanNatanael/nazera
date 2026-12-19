"""Actual controller/store route and crash-window recovery, synthetic authority only."""
import json
import threading
import time
import unittest
from unittest.mock import patch

import test_f12_rc3_fallback_order as baseline
from test_m165_antigravity_host import Fixture
from nexus_antigravity_quota import Observation, Window
from nexus_engineering import dispatch, reconcile_saved_attempt
from nexus_orchestrator import AutopilotController, OrchestratorStore
import nexus_antigravity_executor as agy


class ControllerTests(unittest.TestCase):
    setUp=baseline.FallbackOrderTests.setUp
    add=baseline.FallbackOrderTests.add

    def prepare(self):
        f=Fixture(self)
        self.store.set_setting('antigravity_experimental','1')
        now=time.time()
        self.ap._antigravity_quota=Observation(now,(
            Window('gemini-weekly',False,.5,now+600),Window('gemini-5h',True,1,None),
            Window('3p-weekly',False,0,now+600),Window('3p-5h',True,1,None)), 'OBSERVED')
        self.add(f.prompt)
        return f

    def test_native_candidate_route_real_store(self):
        f=self.prepare()
        from nexus_opencode_project import Result
        with patch('nexus_opencode_host.run_host', return_value=Result('BLOCKED','NONE',True,'OPENCODE_UNAVAILABLE')) as other:
            self.ap.step_once()
            other.assert_called_once()
        row=self.store.get('M-FALLBACK')
        self.assertEqual((row['actual_executor'],row['state'],row['attempts']),('ANTIGRAVITY','RESULT_READY',3))
        self.assertEqual(f.launches,1)
        self.assertIn('AGY_LOCAL_EXECUTION_OBSERVED',row['response'])
        self.assertEqual(self.calls,['CODEX'])

    def test_crash_window_recovers_without_redispatch(self):
        f=self.prepare()
        mid='M-FALLBACK'
        prev=self.store.mark_dispatched(mid,actual_executor='CODEX_1')
        attempt,r=dispatch(self.ap,self.store.get(mid),threading.Event(),replaces_attempt=prev,
                           executor='ANTIGRAVITY',mode='ENGINEERING')
        self.assertEqual(r.status,'SUCCESS')
        # Simulate crash before controller result storage; durable host seal remains.
        self.store.set_setting('engineering_result:'+attempt,'{}')
        self.store.set_setting('engineering_result_job_digest:'+attempt,'')
        recovered=OrchestratorStore(self.store.root)
        self.addCleanup(recovered.close)
        recovered.recover_after_restart()
        ap=AutopilotController(recovered,background=False); ap.enabled=True
        self.addCleanup(ap.stop)
        recovered.set_setting('antigravity_experimental','0')
        f.resolver.return_value=None
        with patch.object(agy,'run_host') as launch, patch('nexus_opencode_host.recover_host') as other:
            self.assertEqual(ap.recover_saved_engineering(now=100),1)
            launch.assert_not_called(); other.assert_not_called()
        self.assertEqual(recovered.get(mid)['state'],'RESULT_READY')
        self.assertEqual(f.launches,1)

    def test_selected_model_family_quota_must_be_available(self):
        f=self.prepare()
        obs=self.ap._antigravity_quota
        self.ap._antigravity_quota=Observation(obs.at,(
            Window('gemini-weekly',False,0,obs.at+600),Window('gemini-5h',True,1,None),
            Window('3p-weekly',False,.5,obs.at+600),Window('3p-5h',True,1,None)), 'OBSERVED')
        self.assertEqual(agy.preflight(self.ap,self.store.get('M-FALLBACK'),'ENGINEERING'),'AGY_QUOTA_EXHAUSTED')
        self.assertEqual(f.launches,0)


if __name__=='__main__':
    unittest.main()
