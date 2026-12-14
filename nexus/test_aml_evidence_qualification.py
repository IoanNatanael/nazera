"""Deterministic AML-05 checks; isolated synthetic evidence only."""
import copy
import unittest
from aml.contracts import Provenance, canonical_sha256
from aml.evidence.registry import EvidenceRegistry


class EvidenceQualificationTests(unittest.TestCase):
    def setUp(self):
        self.registry = EvidenceRegistry('fixture')

    def record(self, payload, source=Provenance.TOOL_OBSERVATION, status='OBSERVED'):
        return self.registry.record(source_type=source, source_event='fixture',
                                    subject='temperature', payload=payload,
                                    verification_status=status)

    def test_input_mutation_cannot_change_stored_evidence(self):
        payload = {'values': [21, {'temperature': 22}]}
        original = copy.deepcopy(payload)
        rec = self.record(payload)
        payload['values'][1]['temperature'] = 99
        self.assertEqual(self.registry.get(rec.evidence_id).payload, original)
        self.assertTrue(self.registry.verify_integrity(self.registry.to_dicts()[0]))

    def test_returned_record_is_detached(self):
        rec = self.record({'values': [21]})
        rec.payload['values'].append(99)
        self.assertEqual(self.registry.get(rec.evidence_id).payload, {'values': [21]})
        self.assertEqual(self.registry.version, 1)

    def test_all_read_interfaces_are_detached(self):
        rec = self.record({'values': [21]})
        self.record({'values': [22]}, Provenance.TRUSTED_INPUT)
        for name, read in (
                ('get', lambda: self.registry.get(rec.evidence_id)),
                ('all', lambda: self.registry.all_records()[0]),
                ('verified', lambda: self.registry.verified_records()[0]),
                ('observations', lambda: self.registry.observation_records()[0]),
                ('mandate', lambda: self.registry.mandate_records()[0])):
            with self.subTest(name=name):
                view = read()
                expected = copy.deepcopy(view.payload)
                view.payload['values'].append(99)
                self.assertEqual(self.registry.get(view.evidence_id).payload, expected)
        self.assertEqual(self.registry.version, 1)
        self.assertTrue(all(self.registry.verify_integrity(r) for r in self.registry.to_dicts()))

    def test_serialized_snapshot_is_detached(self):
        rec = self.record({'values': [21]})
        snapshot = self.registry.to_dicts()[0]
        snapshot['payload']['values'].append(99)
        self.assertFalse(self.registry.verify_integrity(snapshot))
        self.assertEqual(self.registry.get(rec.evidence_id).payload, {'values': [21]})
        self.assertTrue(self.registry.verify_integrity(self.registry.to_dicts()[0]))

    def test_malformed_integrity_metadata_fails_without_exception(self):
        self.record({'value': 21})
        original = self.registry.to_dicts()[0]
        for value in (None, [], 'invalid', {'digest': original['integrity']['digest']},
                      {'algorithm': 'SHA-1', 'digest': original['integrity']['digest']}):
            with self.subTest(value=value):
                row = dict(original, integrity=value)
                self.assertFalse(self.registry.verify_integrity(row))
        self.assertFalse(self.registry.verify_integrity(None))
        self.assertFalse(self.registry.verify_integrity(dict(original, payload=object())))
        self.assertTrue(self.registry.verify_integrity(original))

    def test_missing_field_rejected_even_with_matching_digest(self):
        self.record(None)
        row = self.registry.to_dicts()[0]
        del row['payload']
        self.assertFalse(self.registry.verify_integrity(row))

    def test_distinct_observations_and_unverified_claims_preserved(self):
        a = self.record({'value': 21})
        b = self.record({'value': 99})
        c = self.record({'value': 22}, Provenance.MODEL_CLAIM)
        self.assertEqual(len({a.evidence_id, b.evidence_id, c.evidence_id}), 3)
        self.assertEqual([r.payload['value'] for r in self.registry.all_records()], [21, 99, 22])
        self.assertEqual([r.evidence_id for r in self.registry.observation_records()], [a.evidence_id, b.evidence_id])
        self.assertEqual(c.verification_status, 'UNVERIFIED')
        self.assertEqual(self.registry.version, 2)
        self.assertTrue(all(self.registry.verify_integrity(r) for r in self.registry.to_dicts()))

    def test_checksum_is_not_external_authentication(self):
        self.record({'value': 21})
        row = self.registry.to_dicts()[0]
        row['payload']['value'] = 42
        self.assertFalse(self.registry.verify_integrity(row))
        body = {k: v for k, v in row.items() if k != 'integrity'}
        row['integrity']['digest'] = canonical_sha256(body)
        self.assertTrue(self.registry.verify_integrity(row))
        self.assertEqual(self.registry.all_records()[0].payload, {'value': 21})


if __name__ == '__main__':
    unittest.main()
