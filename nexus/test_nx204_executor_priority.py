"""NX-204: deterministic operational executor priority (Codex -> OpenCode -> Antigravity -> Ornith)."""
import time
import unittest
from unittest.mock import patch

import nexus_antigravity_executor as agy
from nexus_antigravity_quota import Observation, Window
from nexus_opencode_project import Result
import test_f12_rc3_fallback_order as baseline


LOCAL_PROMPT = (
    'NEXUS_ENGINEERING: {"source_ref":"main","source_path":"nexus/code.py","delivery":"LOCAL"}\n'
    'Implement the authorized local correction.'
)


class ExecutorPriorityTests(unittest.TestCase):
    setUp = baseline.FallbackOrderTests.setUp
    add = baseline.FallbackOrderTests.add

    def _enable_agy(self, fraction=0.5):
        self.store.set_setting('antigravity_experimental', '1')
        now = time.time()
        self.ap._antigravity_quota = Observation(
            now,
            (
                Window('gemini-weekly', False, fraction, now + 600),
                Window('gemini-5h', True, 1, None),
                Window('3p-weekly', False, 0, now + 600),
                Window('3p-5h', True, 1, None),
            ),
            'OBSERVED',
        )

    def test_opencode_runs_before_antigravity_for_engineering(self):
        self._enable_agy(0.5)
        self.add(LOCAL_PROMPT)

        def opencode_ok(job, cancel):
            self.calls.append('OPENCODE')
            return Result('SUCCESS', 'CONFIRMED', False, 'LOCAL_EXECUTION_OBSERVED')

        with patch.object(agy, 'preflight', return_value=None) as pre, patch.object(
            agy, 'run_host'
        ) as agy_host, patch('nexus_opencode_host.run_host', side_effect=opencode_ok):
            self.ap.step_once()
            pre.assert_not_called()
            agy_host.assert_not_called()

        self.assertEqual(self.calls, ['CODEX', 'OPENCODE'])
        row = self.store.get('M-FALLBACK')
        self.assertEqual(row['actual_executor'], 'OPENCODE')
        self.assertEqual(row['state'], 'RESULT_READY')

    def test_antigravity_runs_after_opencode_fallback_safe_block(self):
        self._enable_agy(0.5)
        self.add(LOCAL_PROMPT)

        def opencode_fail(job, cancel):
            self.calls.append('OPENCODE')
            return Result('BLOCKED', 'NONE', True, 'OPENCODE_QUOTA_EXHAUSTED')

        def agy_ok(job, cancel):
            self.calls.append('ANTIGRAVITY')
            return Result(
                'SUCCESS',
                'CONFIRMED',
                False,
                'AGY_LOCAL_EXECUTION_OBSERVED',
                cli_version='1.5.32',
                provider='antigravity',
                evidence={'mission_id': job['mission_id'], 'attempt_id': job['attempt_id'], 'text': 'done'},
            )

        with patch.object(agy, 'preflight', return_value=None), patch.object(
            agy, 'run_host', side_effect=agy_ok
        ), patch('nexus_opencode_host.run_host', side_effect=opencode_fail):
            self.ap.step_once()

        self.assertEqual(self.calls, ['CODEX', 'OPENCODE', 'ANTIGRAVITY'])
        row = self.store.get('M-FALLBACK')
        self.assertEqual(row['actual_executor'], 'ANTIGRAVITY')
        self.assertEqual(row['attempts'], 3)

    def test_full_order_codex_opencode_antigravity_ornith(self):
        self._enable_agy(0.0)  # quota exhausted -> AGY_QUOTA_EXHAUSTED -> Ornith
        self.add()

        def opencode_fail(job, cancel):
            self.calls.append('OPENCODE')
            return Result('BLOCKED', 'NONE', True, 'DAILY_LIMIT')

        orig_preflight = agy.preflight

        def tracked_preflight(*args, **kwargs):
            self.calls.append('AGY_PREFLIGHT')
            return orig_preflight(*args, **kwargs)

        with patch.object(agy, 'preflight', side_effect=tracked_preflight), patch.object(
            agy, 'run_host'
        ) as agy_host, patch('nexus_opencode_host.run_host', side_effect=opencode_fail):
            self.ap.step_once()
            agy_host.assert_not_called()

        self.assertEqual(self.calls, ['CODEX', 'OPENCODE', 'AGY_PREFLIGHT', 'ORNITH'])
        row = self.store.get('M-FALLBACK')
        self.assertEqual(row['state'], 'RESULT_READY')
        self.assertIn('AGY_SCOPE_UNSUPPORTED', row['reallocation_reason'])

    def test_opencode_uncertain_never_falls_through_to_antigravity_or_ornith(self):
        self._enable_agy(0.5)
        self.add(LOCAL_PROMPT)

        def opencode_uncertain(job, cancel):
            self.calls.append('OPENCODE')
            return Result('UNCERTAIN', 'UNKNOWN', True, 'PARTIAL_EFFECT_UNCERTAIN')

        with patch.object(agy, 'preflight', return_value=None) as pre, patch.object(
            agy, 'run_host'
        ) as agy_host, patch('nexus_opencode_host.run_host', side_effect=opencode_uncertain):
            self.ap.step_once()
            pre.assert_not_called()
            agy_host.assert_not_called()

        self.assertEqual(self.calls, ['CODEX', 'OPENCODE'])
        self.assertEqual(self.store.get('M-FALLBACK')['state'], 'UNCERTAIN')


if __name__ == '__main__':
    unittest.main()
