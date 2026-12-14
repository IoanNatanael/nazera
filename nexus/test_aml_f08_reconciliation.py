"""F08 report contract regression checks using inert, synthetic observations."""
import json
import unittest
from aml.contracts import Provenance
from aml.evidence.registry import EvidenceRegistry
from aml.validation.report import assess_report


class F08ReportReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.registry = EvidenceRegistry('fixture')
        self.aux = self.record('mock_list:.', 'config.yaml\nengine.py\ntests.py')
        self.req = self.record('mock_test:all', 'Ran 24 tests — PASS 24/24')

    def record(self, subject, payload):
        return self.registry.record(source_type=Provenance.TOOL_OBSERVATION,
                                    source_event='fixture', subject=subject, payload=payload)

    def assess(self, text, required=('mock_test',)):
        return assess_report(model_report_raw=text, evidence_records=self.registry.all_records(),
                             required_subjects=required, tool_trace=[], interventions=0,
                             terminal_state='COMPLETED')

    def test_auxiliary_omission_is_not_a_claim(self):
        result = self.assess('24/24 PASS')
        self.assertTrue(result.complete)
        self.assertEqual(result.completeness_ratio, 1.0)
        self.assertEqual((result.fidelity_supported, result.fidelity_verifiable), (1, 2))
        self.assertEqual(result.unsupported_claims, ())
        self.assertEqual(result.deterministic_annex['omitted_auxiliary_observations'], ['mock_list:.'])
        self.assertFalse(result.deterministic_annex['grants_model_credit'])

    def test_required_omission_remains_failure(self):
        result = self.assess('24/24 PASS', ('mock_test', 'mock_list'))
        self.assertFalse(result.complete)
        self.assertIn('mock_list', result.missing_subjects)
        self.assertIn('mock_list:.', result.unsupported_claims)

    def test_no_explicit_requirements_preserves_existing_coverage_rule(self):
        result = self.assess('24/24 PASS', ())
        self.assertFalse(result.complete)
        self.assertEqual(result.completeness_ratio, 0.5)

    def test_auxiliary_claim_still_requires_support(self):
        raw = json.dumps({'claims': [{'statement': 'unknown artifact',
                                     'evidence_refs': [self.aux.evidence_id]}]})
        result = self.assess(raw)
        self.assertFalse(result.complete)
        self.assertTrue(result.unsupported_claims)

    def test_fabricated_hash_remains_failure(self):
        result = self.assess('24/24 PASS ' + 'a'*64)
        self.assertFalse(result.complete)
        self.assertTrue(result.contradicted_claims)


if __name__ == '__main__':
    unittest.main()
