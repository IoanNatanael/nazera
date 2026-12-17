"""Offline parser and existing-quota-owner fixtures; no AGY invocation."""
import json
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import nexus_antigravity_executor as agy
from nexus_antigravity_quota import Observation, Window


def stream(*events):
    return b'\n'.join(json.dumps(e).encode() for e in events) + b'\n'


INIT = {'event': 'init', 'conversation_id': 'fixture-session', 'init': {'cwd': 'fixture'}}
STEP = {'event': 'step_update', 'step_update': {'conversation_id': 'fixture-session', 'step_index': 1,
        'state': 'ACTIVE', 'step_type': 'agent_response', 'text_delta': 'partial'}}
FINAL = {'event': 'result', 'result': {'conversation_id': 'fixture-session', 'status': 'SUCCESS', 'response': 'candidate'}}


class ContractTests(unittest.TestCase):
    def test_exact_terminal_is_observation_not_success(self):
        ev = agy.parse_events(stream(INIT, STEP, FINAL), exit_code=0)
        self.assertEqual((ev.session_id, ev.text, ev.reason, ev.terminal),
                         ('fixture-session', 'candidate', 'AGY_EFFECT_VALIDATION_REQUIRED', True))

    def test_malformed_and_wrong_session_keep_partial(self):
        for raw in (stream(INIT, STEP) + b'bad\n', stream(INIT, STEP, dict(FINAL, result=dict(FINAL['result'], conversation_id='other'))),
                    stream(INIT, STEP, INIT), stream(INIT, STEP, {'event': 'unexpected'})):
            ev = agy.parse_events(raw, exit_code=0)
            self.assertEqual((ev.session_id, ev.text, ev.reason), ('fixture-session', 'partial', 'AGY_STREAM_MALFORMED'))
        self.assertEqual(agy.parse_events(b'x'*(agy.MAX_STREAM+1)).reason, 'AGY_STREAM_LIMIT')

    def test_nonzero_and_missing_terminal_do_not_certify_effects(self):
        self.assertEqual(agy.parse_events(stream(INIT, STEP), exit_code=0).reason, 'AGY_STREAM_INCOMPLETE')
        self.assertEqual(agy.parse_events(stream(INIT, STEP, FINAL), exit_code=7).reason, 'AGY_NONZERO_OR_UNKNOWN_EXIT')
        self.assertEqual(agy.parse_events(stream(INIT, STEP, FINAL), exit_code=0, timed_out=True).reason, 'AGY_TIMEOUT')

    def test_fake_process_and_timeout_partial(self):
        raw = stream(INIT, STEP)
        proc = subprocess.run([sys.executable, '-c', 'import sys; sys.stdout.buffer.write('+repr(raw+stream(FINAL))+')'],
                              capture_output=True, timeout=3)
        self.assertEqual(agy.parse_events(proc.stdout, exit_code=proc.returncode).reason, 'AGY_EFFECT_VALIDATION_REQUIRED')
        with self.assertRaises(subprocess.TimeoutExpired) as ctx:
            subprocess.run([sys.executable, '-c', 'import sys,time; sys.stdout.buffer.write('+repr(raw)+'); sys.stdout.flush(); time.sleep(20)'],
                           capture_output=True, timeout=3)
        ev = agy.parse_events(ctx.exception.output or b'', timed_out=True)
        self.assertEqual((ev.session_id, ev.text, ev.reason), ('fixture-session', 'partial', 'AGY_TIMEOUT'))

    def test_disabled_no_refresh_and_enabled_missing_identity(self):
        store = Mock()
        store.get_setting.return_value = '0'
        ap = SimpleNamespace(store=store, independent_limits=True)
        with patch.object(agy, '_trusted_cli', return_value=None) as trusted, patch.object(agy, 'read_usage') as read:
            agy.refresh_limits(ap)
            trusted.assert_not_called()
            store.get_setting.return_value = '1'
            agy.refresh_limits(ap)
            trusted.assert_called_once()
            read.assert_not_called()
            self.assertEqual(ap._antigravity_quota.reason, 'AGY_NATIVE_IDENTITY_UNVERIFIED')
            self.assertFalse(agy.limits_due(ap))
            self.assertIn('UNKNOWN', agy.summary(ap))

    def test_positive_quota_never_grants_authority_even_with_claimed_settings(self):
        # Host mandate is deliberately a synthetic typed boundary in this unit
        # fixture. Full actual-store/host parsing is covered separately.
        class HostBlocked(Exception):
            pass
        host = SimpleNamespace(HostBlocked=HostBlocked, mandate=Mock(return_value={'delivery': 'LOCAL'}))
        now = time.time()
        store = Mock()
        store.get_setting.return_value = '1'
        obs = Observation(now, (Window('gemini-weekly', False, 0.5, now+600), Window('gemini-5h', True, 1, None),
                                Window('3p-weekly', False, 0, now+600), Window('3p-5h', True, 1, None)), 'OBSERVED')
        ap = SimpleNamespace(store=store, _antigravity_quota=obs)
        mission = {'prompt': 'Fixture engineering task'}
        with patch.dict(sys.modules, {'nexus_opencode_host': host}), patch.object(agy, 'read_usage') as read:
            self.assertEqual(agy.preflight(ap, mission, 'ENGINEERING'), agy.BLOCKER)
            ap._antigravity_quota = Observation(now-700, obs.windows, obs.reason)
            self.assertEqual(agy.preflight(ap, mission, 'ENGINEERING'), 'AGY_QUOTA_UNKNOWN')
            host.mandate.return_value = {'delivery': 'GIT'}
            self.assertEqual(agy.preflight(ap, mission, 'ENGINEERING'), 'AGY_GIT_PUBLICATION_UNQUALIFIED')
            read.assert_not_called()

    def test_read_only_refresh_never_changes_codex_state(self):
        store = Mock()
        store.get_setting.return_value = '1'
        ap = SimpleNamespace(store=store, independent_limits=True, quota={'codex': 'unchanged'}, codex_blocked_until=42)
        now = time.time()
        obs = Observation(now, (Window('gemini-weekly', False, 0, now+60), Window('gemini-5h', True, 1, None),
                                Window('3p-weekly', False, 0, now+120), Window('3p-5h', True, 1, None)), 'OBSERVED')
        env={'PATH':'fixture'}
        with patch.object(agy, '_trusted_cli', return_value='fixture') as trusted, patch.object(agy, 'read_usage', return_value=obs) as read, patch(
                'nexus_antigravity_admission.native_environment',return_value=env), patch(
                'nexus_antigravity_admission.profile_settings'):
            agy.refresh_limits(ap)
            trusted.assert_called_once()
            read.assert_called_once_with('fixture', verified_version='1.5.32',env=env,cwd=Path.home())
            self.assertIn('Gemini EXHAUSTED', agy.summary(ap, now=now))
            self.assertIn('3p EXHAUSTED', agy.summary(ap, now=now))
            self.assertEqual((ap.quota, ap.codex_blocked_until), ({'codex': 'unchanged'}, 42))
            self.assertFalse(agy.limits_due(ap))
            self.assertTrue(agy.limits_due(ap, now=time.monotonic()+62))
            self.assertIn('UNKNOWN', agy.summary(ap, now=now+661))
            store.set_setting.assert_not_called()


if __name__ == '__main__':
    unittest.main()
