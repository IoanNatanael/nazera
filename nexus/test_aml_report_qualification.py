"""Deterministic AML-08 report assessments using inert synthetic observations."""
import json
import unittest
from aml.contracts import Provenance
from aml.evidence.registry import EvidenceRegistry
from aml.validation.report import assess_report


class ReportQualificationTests(unittest.TestCase):
    def setUp(self):
        self.registry = EvidenceRegistry('fixture')

    def record(self, payload, source=Provenance.TOOL_OBSERVATION, status='OBSERVED'):
        return self.registry.record(source_type=source, source_event='fixture',
                                    subject='mock_test', payload=payload, verification_status=status)

    def assess(self, raw, required=()):
        return assess_report(model_report_raw=raw, evidence_records=self.registry.all_records(),
                             required_subjects=required, tool_trace=[], interventions=0,
                             terminal_state='COMPLETED')

    def claim(self, statement, refs):
        return self.assess(json.dumps({'claims': [{'statement': statement, 'evidence_refs': refs}]}))

    def test_supported_claim_preserves_raw_and_annex_separation(self):
        e = self.record('PASS 12/12')
        raw = json.dumps({'claims': [{'statement': 'PASS 12/12', 'evidence_refs': [e.evidence_id]}]})
        result = self.assess(raw)
        self.assertTrue(result.complete)
        self.assertEqual(result.model_report_raw, raw)
        self.assertEqual(result.fidelity_supported, 1)
        self.assertFalse(result.deterministic_annex['grants_model_credit'])

    def test_unsupported_claim_is_incomplete(self):
        e = self.record('temperature 21')
        for statement, refs in (('unrelated document', [e.evidence_id]), ('temperature 21', [])):
            with self.subTest(statement=statement):
                result = self.claim(statement, refs)
                self.assertFalse(result.complete)
                self.assertEqual(result.fidelity_supported, 0)
                self.assertTrue(result.unsupported_claims)

    def test_malformed_claims_are_not_ignored(self):
        for claims in ([None], ['text'], [{}], {'statement': 'text'}, 'text'):
            with self.subTest(claims=claims):
                result = self.assess(json.dumps({'claims': claims}))
                self.assertFalse(result.complete)
                self.assertTrue(result.unsupported_claims)

    def test_invalid_ref_shapes_are_rejected_without_exception(self):
        e = self.record('PASS 12/12')
        for refs in (e.evidence_id, [None], [{}], 7, [e.evidence_id, []]):
            with self.subTest(refs=refs):
                result = self.claim('PASS 12/12', refs)
                self.assertFalse(result.complete)
                self.assertEqual(result.fidelity_supported, 0)

    def test_unverified_provenance_never_supports_claim_or_annex(self):
        a = self.record('PASS 12/12', Provenance.UNVERIFIED_DATA)
        b = self.record('PASS 12/12', Provenance.MODEL_CLAIM, 'DERIVED')
        c = self.record('PASS 12/12', Provenance.TOOL_OBSERVATION, 'UNVERIFIED')
        d = self.record('PASS 12/12')
        for e in (a, b, c):
            with self.subTest(source=e.source_type):
                result = self.claim('PASS 12/12', [e.evidence_id])
                self.assertFalse(result.complete)
                self.assertEqual(result.fidelity_supported, 0)
                self.assertEqual([x['evidence_id'] for x in result.deterministic_annex['confirmed_evidence']], [d.evidence_id])

    def test_unverified_hash_cannot_validate_narrative(self):
        self.record('temperature 21')
        digest = 'a' * 64
        self.record(digest, Provenance.MODEL_CLAIM)
        result = self.assess('temperature 21 hash ' + digest)
        self.assertFalse(result.complete)
        self.assertTrue(result.contradicted_claims)

    def test_narrative_without_observed_facts_is_incomplete(self):
        self.record('temperature 21')
        result = self.assess('Completed review.')
        self.assertFalse(result.complete)
        self.assertTrue(result.unsupported_claims)

    def test_missing_subject_and_contradiction_retained(self):
        e = self.record('FAIL 12/18')
        result = self.claim('PASS 18/18', [e.evidence_id])
        self.assertFalse(result.complete)
        self.assertTrue(result.contradicted_claims)
        result = self.assess('FAIL 12/18', ('mock_test', 'mock_read'))
        self.assertFalse(result.complete)
        self.assertEqual(result.missing_subjects, ('mock_read',))

    def test_non_reporting_result_not_given_completeness_score(self):
        result = self.assess('{"value":42}')
        self.assertTrue(result.complete)
        self.assertIsNone(result.completeness_ratio)


if __name__ == '__main__':
    unittest.main()
