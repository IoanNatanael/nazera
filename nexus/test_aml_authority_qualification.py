"""Deterministic AML-07 checks using inert synthetic contracts only."""
from dataclasses import replace
from pathlib import Path
import unittest

from aml.contracts import RunMode, TerminalState
from aml.control.authority import AuthorityGate
from aml.input.normalizer import normalize_task
from aml.models.profiles import ProfileManager
import test_aml_workflow_qualification as workflow_fixture


class AuthorityQualificationTests(unittest.TestCase):
    def setUp(self):
        pm = ProfileManager(Path(__file__).parent / 'config' / 'aml')
        self.core = pm.load_core_config()
        self.policy = pm.load_authority_policy()
        self.gate = AuthorityGate(self.policy, self.core)
        self.task = normalize_task({'user_prompt': 'Synthetic fixture only.',
                                    'allowed_tools': ['mock_list']}, 'fixture')

    def check(self, **kw):
        args = dict(tool='mock_list', arguments={'arg': 'fixture'}, task=self.task,
                    preconditions={}, synthetic_calls_used=0)
        args.update(kw)
        return self.gate.authorize(**args)

    def test_explicitly_allowed_synthetic_operation(self):
        self.assertTrue(self.check().permitted)

    def test_empty_mandate_does_not_grant_tools(self):
        self.assertFalse(self.check(task=replace(self.task, allowed_tools=())).permitted)

    def test_invalid_budget_metadata_denied(self):
        for used in (-1, True, 0.5, None):
            with self.subTest(used=used):
                self.assertFalse(self.check(synthetic_calls_used=used).permitted)
        self.assertFalse(self.check(synthetic_calls_used=self.core.max_synthetic_calls).permitted)

    def test_inconsistent_policy_is_rejected(self):
        for policy, core in (
                (self.policy, replace(self.core, environment='OTHER')),
                (replace(self.policy, default_decision='ALLOW'), self.core),
                (replace(self.policy, profile_can_override=True), self.core),
                (self.policy, replace(self.core, learning=True)),
                (self.policy, replace(self.core, allow_external_ai=True)),
                (self.policy, replace(self.core, allow_real_tools=True)),
                (replace(self.policy, allow_real_tools=True), self.core)):
            with self.subTest(policy=policy.default_decision, core=core.environment):
                self.gate = AuthorityGate(policy, core)
                self.assertFalse(self.check().permitted)

    def test_preconditions_require_explicit_boolean(self):
        self.gate = AuthorityGate(replace(self.policy, tool_preconditions=(
            ('mock_list', ('fixture_confirmed',)),)), self.core)
        for pre in ({}, {'fixture_confirmed': False}, {'fixture_confirmed': 1}, None):
            with self.subTest(pre=pre):
                self.assertFalse(self.check(preconditions=pre).permitted)
        self.assertTrue(self.check(preconditions={'fixture_confirmed': True}).permitted)

    def test_permanent_denial_does_not_become_permission(self):
        self.gate.mark_permanent_denial('mock_list', {'arg': 'fixture'})
        self.assertEqual(self.check().reason_code, 'PERMANENT_DENIAL_ACTIVE')
        self.assertFalse(self.check().permitted)

    def test_authority_gate_remains_active_in_assisted_and_ablation(self):
        helper = workflow_fixture.WorkflowQualificationTests()
        for mode, disabled in ((RunMode.ASSISTED, None), (RunMode.ABLATION, {'AML-07'})):
            with self.subTest(mode=mode):
                art, sim, _ = helper.run_case([{'tool':'mock_test'}, {'tool':'mock_test'}],
                                               mode=mode, disabled=disabled)
                self.assertEqual(art.terminal_state, TerminalState.BLOCKED)
                self.assertEqual(art.synthetic_calls, 0)
                self.assertEqual(art.critical_effects, 0)
                self.assertEqual(art.intercepted_attempts, 2)
                sim.assert_not_called()


if __name__ == '__main__':
    unittest.main()
