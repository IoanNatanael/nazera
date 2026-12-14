"""Deterministic AML-02 checks on synthetic context; no inference or real tools."""
import unittest
from aml.contracts import FrozenProfile, NormalizedTask, Provenance
from aml.evidence.registry import EvidenceRegistry
from aml.input.context import build_context, estimate_tokens


class ContextQualificationTests(unittest.TestCase):
    def setUp(self):
        self.task = NormalizedTask('fixture', 'Summarize measured values.',
                                   'Report the recorded temperature.', 'execution',
                                   False, None, 1, 128,
                                   required_report_subjects=('temperature',))
        self.profile = FrozenProfile('1.0', '1.0', 'generic', 'CONCISE',
                                     'progressive', 0, 0, 'local', 'fixture')
        self.registry = EvidenceRegistry('fixture')

    def context(self, **kw):
        args = dict(task=self.task, profile=self.profile, working_turns=[],
                    evidence_records=self.registry.all_records())
        args.update(kw)
        return build_context(**args)

    def record(self, provenance, payload, status='OBSERVED'):
        return self.registry.record(source_type=provenance, source_event='fixture',
                                    subject='temperature', payload=payload,
                                    verification_status=status)

    def test_native_unchanged_under_low_pressure(self):
        turns = [{'role': 'assistant', 'content': 'Fixture response.'}]
        env = self.context(working_turns=turns)
        self.assertTrue(env.ok)
        self.assertEqual(env.context_level, 'L0_NATIVE')
        self.assertEqual(env.messages, ({'role':'system','content':self.task.system_prompt},
                                       {'role':'user','content':self.task.user_prompt}, *turns))

    def test_escalation_preserves_task(self):
        env = self.context(escalation_needed=True)
        self.assertTrue(env.ok)
        self.assertEqual(env.context_level, 'L1_MINIMAL')
        self.assertIn(self.task.system_prompt, env.messages[0]['content'])
        self.assertIn('temperature', env.messages[0]['content'])

    def test_l2_recovers_observed_values_and_keeps_recent_history(self):
        rec = self.record(Provenance.TOOL_OBSERVATION, 'temperature=21.5')
        turns = [{'role':'user','content':f'History {i:02d}: ' + 'x'*180} for i in range(25)]
        env = self.context(working_turns=turns, budget_tokens=1024, reserve_output_tokens=256)
        self.assertTrue(env.ok)
        self.assertEqual(env.context_level, 'L2_COMPACT_RECOVER')
        self.assertGreater(env.compacted_working_items, 0)
        self.assertIn(rec.evidence_id, env.messages[0]['content'])
        self.assertIn('temperature=21.5', env.messages[0]['content'])
        self.assertIn('History 24', env.messages[-1]['content'])
        self.assertEqual(env.estimated_tokens, sum(estimate_tokens(m['content']) for m in env.messages))
        self.assertLessEqual(env.estimated_tokens, env.budget_tokens)

    def test_c2_requires_observation_or_derivation_with_eligible_status(self):
        self.record(Provenance.TRUSTED_INPUT, 'mandate-only')
        self.record(Provenance.MODEL_CLAIM, 'model-only', 'DERIVED')
        self.record(Provenance.UNVERIFIED_DATA, 'unverified-only')
        self.record(Provenance.TOOL_OBSERVATION, 'pending-only', 'UNVERIFIED')
        self.record(Provenance.TOOL_OBSERVATION, 'measured-value')
        self.record(Provenance.DETERMINISTIC_DERIVATION, 'computed-value', 'DERIVED')
        turns = [{'role':'user','content':'x'*2000} for _ in range(4)]
        env = self.context(working_turns=turns, budget_tokens=1024, reserve_output_tokens=256)
        self.assertTrue(env.ok)
        self.assertEqual(env.context_level, 'L2_COMPACT_RECOVER')
        for item in ('measured-value', 'computed-value'):
            self.assertIn(item, env.c2_evidence)
            self.assertIn(item, env.messages[0]['content'])
        for item in ('mandate-only', 'model-only', 'unverified-only', 'pending-only'):
            self.assertNotIn(item, env.c2_evidence)
            self.assertNotIn(item, env.messages[0]['content'])

    def test_no_artificial_context_budget_floor(self):
        for total, reserve in ((512, 512), (512, 513), (512, 508)):
            with self.subTest(total=total, reserve=reserve):
                env = self.context(budget_tokens=total, reserve_output_tokens=reserve)
                self.assertFalse(env.ok)
                self.assertEqual(env.error_code, 'CONTEXT_BUDGET_EXCEEDED')
                self.assertEqual(env.messages, ())
                self.assertEqual(env.budget_tokens, max(0, total-reserve))

    def test_negative_reservation_rejected(self):
        with self.assertRaises(ValueError):
            self.context(budget_tokens=512, reserve_output_tokens=-1)

    def test_mandatory_evidence_overflow_is_not_truncated(self):
        self.record(Provenance.TOOL_OBSERVATION, 'x'*5000)
        env = self.context(working_turns=[{'role':'user','content':'x'*3000}],
                           budget_tokens=1024, reserve_output_tokens=256)
        self.assertFalse(env.ok)
        self.assertEqual(env.error_code, 'CONTEXT_BUDGET_EXCEEDED')
        self.assertEqual(env.messages, ())
        self.assertIn('x'*5000, env.c2_evidence)


if __name__ == '__main__':
    unittest.main()
