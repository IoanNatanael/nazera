"""M161 complete-checkout integration fixtures; all providers are simulated."""
import json
import threading
import time
import unittest
from unittest.mock import Mock, patch

import test_f12_rc3_fallback_order as baseline
import nexus_antigravity_executor as agy
from nexus_antigravity_quota import Observation, Window
from nexus_engineering import dispatch, reconcile_saved_attempt
from nexus_opencode_project import Result
from nexus_orchestrator import AutopilotController, OrchestratorStore

LOCAL = 'NEXUS_ENGINEERING: {"source_ref":"main","source_path":"nexus/code.py","delivery":"LOCAL"}\nImplement the authorized local correction.'


class AntigravityIntegrationTests(unittest.TestCase):
    setUp = baseline.FallbackOrderTests.setUp
    add = baseline.FallbackOrderTests.add
    run_with = baseline.FallbackOrderTests.run_with

    def enable(self, fraction=0):
        self.store.set_setting('antigravity_experimental','1')
        now=time.time()
        self.ap._antigravity_quota=Observation(now,(
            Window('gemini-weekly',False,fraction,now+600),
            Window('gemini-5h',True,1,None),
            Window('3p-weekly',False,0,now+600),
            Window('3p-5h',True,1,None)), 'OBSERVED')

    def opencode(self,job,cancel):
        self.calls.append('OPENCODE')
        self.assertEqual(job['mode'],'ENGINEERING')
        self.assertNotIn('executor',job)
        return Result('SUCCESS','CONFIRMED',False,'LOCAL_EXECUTION_OBSERVED')

    def evidence(self,job,**extra):
        return dict(mission_id=job['mission_id'],attempt_id=job['attempt_id'],**extra)

    def test_disabled_retains_baseline_route(self):
        self.add()
        with patch.object(agy,'preflight') as check, patch.object(agy,'run_host') as host, patch.object(agy,'read_usage') as quota:
            self.run_with(dict(ok=True,response='OpenCode answer',code='OK'))
            check.assert_not_called()
            host.assert_not_called()
            quota.assert_not_called()
        self.assertEqual(self.calls,['CODEX','OPENCODE'])
        self.assertEqual(self.store.get('M-FALLBACK')['actual_executor'],'OPENCODE')
        self.assertFalse(any(e['event'].startswith('AGY_') for e in self.store.list_events()))

    def test_enabled_text_skips_then_opencode_then_ornith(self):
        self.enable()
        self.add()
        original=agy.preflight
        def preflight(*args,**kwargs):
            self.calls.append('AGY_PREFLIGHT')
            return original(*args,**kwargs)
        with patch.object(agy,'preflight',side_effect=preflight), patch.object(agy,'run_host') as host:
            self.run_with(dict(ok=False,response='',code='DAILY_LIMIT'))
            host.assert_not_called()
        self.assertEqual(self.calls,['CODEX','OPENCODE','AGY_PREFLIGHT','ORNITH'])
        row=self.store.get('M-FALLBACK')
        self.assertIn('AGY_SCOPE_UNSUPPORTED',row['reallocation_reason'])
        self.assertEqual(row['attempts'],3)

    def test_exhausted_or_positive_quota_is_not_authority(self):
        self.enable()
        self.add(LOCAL)
        row=self.store.get('M-FALLBACK')
        self.assertEqual(agy.preflight(self.ap,row,'ENGINEERING'),'AGY_QUOTA_EXHAUSTED')
        self.enable(0.5)
        self.store.set_setting('antigravity_free_confirmed','1')
        self.store.set_setting('antigravity_sandbox_confirmed','1')
        self.assertEqual(agy.preflight(self.ap,row,'ENGINEERING'),agy.BLOCKER)
        with patch.object(agy,'run_host') as host, patch.object(agy,'read_usage') as read, patch(
                'nexus_opencode_host.run_host',side_effect=self.opencode):
            self.ap.step_once()
            host.assert_not_called()
            read.assert_not_called()
        self.assertEqual(self.calls,['CODEX','OPENCODE'])
        row=self.store.get('M-FALLBACK')
        self.assertEqual(row['attempts'],2)
        self.assertIn('Codex',row['reallocation_reason'])

    def test_local_contract_and_stale_quota(self):
        self.enable(0.5)
        self.add(LOCAL)
        row=self.store.get('M-FALLBACK')
        self.assertEqual(agy.preflight(self.ap,dict(row,prompt=LOCAL.replace('"LOCAL"','"GIT"').replace(
            '"source_ref":"main"','"source_ref":"main","work_branch":"candidate/fixture"')),'ENGINEERING'),
            'AGY_GIT_PUBLICATION_UNQUALIFIED')
        self.assertEqual(agy.preflight(self.ap,dict(row,prompt=LOCAL+'\nNo antigravity.'),'ENGINEERING'),
                         'AGY_EXCLUDED_BY_MANDATE')
        self.assertEqual(agy.preflight(self.ap,row,'ENGINEERING',required=True),'AGY_SCOPE_UNSUPPORTED')
        obs=self.ap._antigravity_quota
        self.ap._antigravity_quota=Observation(obs.at-700,obs.windows,obs.reason)
        self.assertEqual(agy.preflight(self.ap,row,'ENGINEERING'),'AGY_QUOTA_UNKNOWN')

    def test_typed_no_launch_contract_then_existing_opencode(self):
        self.enable(0.5)
        self.add(LOCAL)
        original=agy.run_host
        def no_launch(job,cancel):
            self.calls.append('ANTIGRAVITY_CONTRACT')
            self.assertEqual(job['executor'],'ANTIGRAVITY')
            return original(job,cancel)
        def opencode_unavailable(job,cancel):
            self.calls.append('OPENCODE')
            return Result('BLOCKED','NONE',True,'OPENCODE_QUOTA_EXHAUSTED')
        # Test-only entry into the dormant boundary, never a production gate.
        with patch.object(agy,'preflight',return_value=None), patch.object(agy,'run_host',side_effect=no_launch), patch(
                'nexus_opencode_host.run_host',side_effect=opencode_unavailable), patch(
                'subprocess.Popen',side_effect=AssertionError('no agent process')):
            self.ap.step_once()
        self.assertEqual(self.calls,['CODEX','OPENCODE','ANTIGRAVITY_CONTRACT'])
        row=self.store.get('M-FALLBACK')
        self.assertEqual((row['actual_executor'],row['state'],row['attempts']),('ANTIGRAVITY','BLOCKED',3))
        saved=json.loads(self.store.get_setting('engineering_result:M-FALLBACK-ATT-3'))
        self.assertEqual((saved['status'],saved['effect'],saved['fallback_safe']),('BLOCKED','NONE',True))
        self.assertIs(saved['evidence']['launch_started'],False)

    def test_claimed_effect_or_ambiguous_result_never_falls_through(self):
        self.enable(0.5)
        self.add(LOCAL)
        def opencode_unavailable(job,cancel):
            self.calls.append('OPENCODE')
            return Result('BLOCKED','NONE',True,'OPENCODE_UNAVAILABLE')
        def observed(job,cancel):
            self.calls.append('ANTIGRAVITY_CONTRACT')
            return Result('SUCCESS','CONFIRMED',True,'LOCAL_EXECUTION_OBSERVED',cli_version='1.5.32',
                          provider='antigravity',evidence=self.evidence(job,session_id='fixture-session',text='candidate'))
        with patch.object(agy,'preflight',return_value=None), patch.object(agy,'run_host',side_effect=observed), patch(
                'nexus_opencode_host.run_host',side_effect=opencode_unavailable):
            self.ap.step_once()
        row=self.store.get('M-FALLBACK')
        self.assertEqual((row['actual_executor'],row['state'],row['attempts'],row['session_id']),
                         ('ANTIGRAVITY','UNCERTAIN',3,'fixture-session'))
        self.assertIn('candidate',row['response'])
        self.assertIn('AGY_EFFECT_VALIDATION_REQUIRED',row['response'])
        self.assertEqual(self.calls,['CODEX','OPENCODE','ANTIGRAVITY_CONTRACT'])
        self.ap.step_once()
        self.assertEqual(self.ap.pending_report['mission_ids'],['M-FALLBACK'])
        self.assertIn('UNCERTAIN',self.ap.pending_report['text'])

    def test_pause_after_possible_effect_preserves_uncertain(self):
        self.enable(0.5)
        self.add(LOCAL)
        def interrupted(job,cancel):
            pause=self.ap.pause_local_mission(job['mission_id'],job['attempt_id'])
            self.assertTrue(pause['ok'])
            self.assertFalse(self.ap.continue_local_mission(job['mission_id'],job['attempt_id'])['ok'])
            self.assertTrue(cancel.is_set())
            return Result('BLOCKED','NONE',True,agy.BLOCKER,cli_version='1.5.32',provider='antigravity',
                          evidence=self.evidence(job,launch_started=False,session_id='fixture-session',text='partial'))
        with patch.object(agy,'preflight',return_value=None), patch.object(agy,'run_host',side_effect=interrupted), patch(
                'nexus_opencode_host.run_host',return_value=Result('BLOCKED','NONE',True,'OPENCODE_UNAVAILABLE')) as host:
            self.ap.step_once()
            host.assert_called_once()
        row=self.store.get('M-FALLBACK')
        self.assertEqual((row['state'],row['attempts'],row['session_id']),('UNCERTAIN',3,'fixture-session'))
        self.assertIn('partial',row['response'])
        self.assertIn('STOP_OR_PAUSE',row['response'])

    def test_saved_attempt_read_only_recovery_not_opencode_or_replay(self):
        self.enable(0.5)
        self.add(LOCAL)
        mid='M-FALLBACK'
        previous=self.store.mark_dispatched(mid,actual_executor='CODEX_1')
        def interrupted(job,cancel):
            return Result('UNCERTAIN','UNKNOWN',False,'AGY_TIMEOUT',provider='antigravity',
                          evidence=self.evidence(job,session_id='fixture-session',text='partial'))
        with patch.object(agy,'preflight',return_value=None), patch.object(agy,'run_host',side_effect=interrupted):
            aid,_=dispatch(self.ap,self.store.get(mid),threading.Event(),replaces_attempt=previous,
                           executor='ANTIGRAVITY',mode='ENGINEERING')
        self.assertIsNotNone(aid)
        self.assertEqual(self.store.get(mid)['state'],'DISPATCHED')
        recovered=OrchestratorStore(self.store.root)
        self.addCleanup(recovered.close)
        recovered.recover_after_restart()
        ap=AutopilotController(recovered,background=False)
        ap.enabled=True
        recovered.set_setting('antigravity_experimental','0')
        with patch.object(agy,'run_host') as host, patch('nexus_opencode_host.recover_host') as lookup, patch(
                'nexus_opencode_host.run_host') as opencode:
            self.assertEqual(ap.recover_saved_engineering(now=100),1)
            row=recovered.get(mid)
            self.assertEqual((row['state'],row['attempt_id'],row['attempts'],row['session_id']),
                             ('UNCERTAIN',aid,2,'fixture-session'))
            self.assertIn('partial',row['response'])
            self.assertEqual(ap.recover_saved_engineering(now=161),0)
            self.assertEqual(recovered.get(mid)['updated'],row['updated'])
            recovered.set_setting('engineering_result_job_digest:'+aid,'wrong')
            self.assertIsNone(reconcile_saved_attempt(ap,row,threading.Event()))
            host.assert_not_called()
            lookup.assert_not_called()
            opencode.assert_not_called()

    def test_malformed_identity_and_no_launch_on_cancel(self):
        job=dict(mission_id='M-161',attempt_id='M-161-ATT-2')
        stop=threading.Event()
        with patch('subprocess.Popen',side_effect=AssertionError('no subprocess')):
            block=agy.run_host(job,stop)
            self.assertTrue(agy.normalize_result(block,job).fallback_safe)
            stop.set()
            cancelled=agy.run_host(job,stop)
            self.assertEqual((cancelled.status,cancelled.effect,cancelled.fallback_safe),('CANCELLED','NONE',False))
        for bad in (None, Result('BLOCKED','NONE',True,agy.BLOCKER,cli_version='1.5.32',
                                 provider='antigravity',evidence=dict(job,attempt_id='wrong',launch_started=False)),
                    Result('BLOCKED','NONE',True,agy.BLOCKER,cli_version='1.5.32',
                           provider='antigravity',evidence=dict(job,launch_started=False,session_id='fixture-session'))):
            result=agy.normalize_result(bad,job)
            self.assertEqual((result.status,result.effect,result.fallback_safe),('UNCERTAIN','UNKNOWN',False))


if __name__=='__main__':
    unittest.main()
