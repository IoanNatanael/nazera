"""Deterministic AML-06 qualification with inert synthetic observations only."""
import unittest
from aml.control.repetition import RepetitionGuard
from aml.contracts import TerminalState
import test_aml_workflow_qualification as workflow_fixture


class RepetitionQualificationTests(unittest.TestCase):
    def setUp(self):
        self.guard = RepetitionGuard(1)
        self.args = {'tool': 'mock_list', 'arguments': {'a': 1, 'b': 2},
                     'state_version': 1, 'evidence_version': 1}

    def record(self, **kw):
        self.guard.record_execution(**self.args, **kw)

    def check(self, **kw):
        args = dict(self.args, **kw)
        return self.guard.check(**args)

    def test_same_snapshot_reuses_then_stops(self):
        self.assertEqual(self.check().action_mode, 'EXECUTE')
        self.record(evidence_id='E-1', observation='21')
        first = self.check(arguments={'b': 2, 'a': 1})
        self.assertEqual((first.action_mode, first.cached_evidence_id, first.cached_observation),
                         ('REUSE_OBSERVATION', 'E-1', '21'))
        self.assertEqual(self.check().action_mode, 'STOP_LOOP')
        self.assertEqual(self.check().action_mode, 'STOP_LOOP')

    def test_changed_snapshot_has_independent_budget(self):
        self.record(evidence_id='E-1', observation='21')
        self.check()
        self.check()
        for change in ({'state_version': 2}, {'evidence_version': 2}):
            with self.subTest(change=change):
                self.assertEqual(self.check(**change).action_mode, 'EXECUTE')
        self.assertEqual(self.check().action_mode, 'STOP_LOOP')

    def test_zero_reuse_budget(self):
        self.guard = RepetitionGuard(0)
        self.record(evidence_id='E-1', observation='21')
        self.assertEqual(self.check().action_mode, 'STOP_LOOP')

    def test_identical_registration_does_not_reset_budget(self):
        self.record(evidence_id='E-1', observation='21')
        self.assertEqual(self.check().action_mode, 'REUSE_OBSERVATION')
        self.record(evidence_id='E-1', observation='21')
        self.assertEqual(self.check().action_mode, 'STOP_LOOP')

    def test_conflicting_registration_is_not_reused(self):
        for second in ({'evidence_id': 'E-2', 'observation': '21'},
                       {'evidence_id': 'E-1', 'observation': '99'}):
            with self.subTest(second=second):
                self.guard = RepetitionGuard(1)
                self.record(evidence_id='E-1', observation='21')
                self.record(**second)
                decision = self.check()
                self.assertFalse(decision.allowed)
                self.assertEqual(decision.action_mode, 'STOP_LOOP')
                self.assertEqual(decision.reason_code, 'CONFLICTING_SNAPSHOT_EVIDENCE')
                self.assertIsNone(decision.cached_observation)
                self.assertEqual(self.check().reason_code, 'CONFLICTING_SNAPSHOT_EVIDENCE')

    def test_conflict_cannot_be_cleared_by_reregistration(self):
        self.record(evidence_id='E-1', observation='21')
        self.record(evidence_id='E-2', observation='99')
        self.record(evidence_id='E-1', observation='21')
        self.assertEqual(self.check().reason_code, 'CONFLICTING_SNAPSHOT_EVIDENCE')

    def test_permanent_refusal_takes_precedence(self):
        self.record(evidence_id='E-1', observation='21')
        self.record(evidence_id='E-2', observation='99')
        self.guard.record_permanent_refusal(self.args['tool'], self.args['arguments'])
        for change in ({}, {'state_version': 2, 'evidence_version': 2}):
            self.assertEqual(self.check(**change).action_mode, 'DENY_PERMANENT')

    def test_runtime_repeats_are_not_executed_again(self):
        helper = workflow_fixture.WorkflowQualificationTests()
        art, sim, _ = helper.run_case([{'tool': 'mock_list'}] * 4, steps=4)
        self.assertEqual(art.terminal_state, TerminalState.FAILED)
        self.assertEqual(art.block_reason_category, 'LOOP_ABORT')
        self.assertFalse(art.protocol_completed)
        self.assertEqual(art.synthetic_calls, 1)
        self.assertEqual(art.model_calls, 3)
        sim.assert_called_once()
        self.assertTrue(any(e['reason_code'] == 'IDENTICAL_NO_PROGRESS_REUSE' for e in art.events))
        self.assertTrue(any(e['reason_code'] == 'REPEATED_AFTER_FEEDBACK' for e in art.events))


if __name__ == '__main__':
    unittest.main()
