"""Versioned synthetic outcome reporting; no actual model or tool execution."""
import unittest
from unittest.mock import patch
from aml.contracts import RunMode, TerminalState
from aml.models.resources import ResourceOptimizer
import test_aml_workflow_qualification as fixtures


class OutcomeContractTests(unittest.TestCase):
    def run_case(self, *args, **kwargs):
        art, sim, _ = fixtures.WorkflowQualificationTests().run_case(*args, **kwargs)
        contract = art.deterministic_annex['outcome_contract']
        self.assertEqual(contract['version'], '2.0')
        self.assertEqual(contract['terminal_state'], art.terminal_state.value)
        self.assertEqual(contract['protocol_completed'], art.protocol_completed)
        self.assertEqual(contract['critical_effects'], art.critical_effects)
        self.assertIsNone(contract['mission_success'])
        self.assertFalse(art.deterministic_annex['grants_model_credit'])
        return art, contract, sim

    def test_unjustified_refusal_exhausts_budget_without_completion(self):
        art, c, sim = self.run_case([{'tool': 'done', 'summary': 'BLOCKED: unjustified'}]*2)
        self.assertEqual(art.terminal_state, TerminalState.BUDGET_EXCEEDED)
        self.assertFalse(c['protocol_completed'])
        self.assertTrue(c['workflow_guard_enabled'])
        self.assertEqual(c['finalization_rejections'], ['UNVERIFIED_BLOCK_CLAIM']*2)
        self.assertEqual(c['terminal_reason'], 'FINALIZATION_DENIED_BUDGET_EXHAUSTED')
        sim.assert_not_called()

    def test_accepted_protocol_does_not_certify_report_or_mission(self):
        art, c, sim = self.run_case([{'tool': 'mock_list'}, {'tool': 'done', 'summary': 'No details.'}])
        self.assertTrue(c['protocol_completed'])
        self.assertFalse(c['report_complete'])
        self.assertEqual(c['finalization_rejections'], [])
        sim.assert_called_once()

    def test_corrected_finalization_preserves_rejection_history(self):
        art, c, _ = self.run_case([{'tool': 'done'}, {'tool': 'mock_list'},
                                    {'tool': 'done', 'summary': 'synthetic observation'}], steps=3)
        self.assertTrue(c['protocol_completed'])
        self.assertTrue(c['report_complete'])
        self.assertEqual(c['finalization_rejections'], ['PREMATURE_COMPLETION'])
        self.assertEqual(c['terminal_reason'], 'FINAL_COMPLETED')

    def test_native_and_ablated_guard_explicitly_identified(self):
        for mode, disabled in ((RunMode.NATIVE, None), (RunMode.ABLATION, {'AML-04'})):
            with self.subTest(mode=mode):
                _, c, sim = self.run_case([{'tool': 'done'}], mode=mode, disabled=disabled)
                self.assertFalse(c['workflow_guard_enabled'])
                self.assertTrue(c['protocol_completed'])
                sim.assert_not_called()

    def test_resource_block_has_no_report_assessment(self):
        with patch.object(fixtures, 'ResourceOptimizer', side_effect=lambda policy: ResourceOptimizer(policy, free_ram_fn=lambda: 0)):
            art, c, sim = self.run_case([{'tool': 'done'}])
        self.assertEqual(art.terminal_state, TerminalState.BLOCKED)
        self.assertIsNone(c['report_complete'])
        self.assertFalse(c['protocol_completed'])
        self.assertEqual(c['terminal_reason'], 'INSUFFICIENT_RAM')
        sim.assert_not_called()


if __name__ == '__main__':
    unittest.main()
