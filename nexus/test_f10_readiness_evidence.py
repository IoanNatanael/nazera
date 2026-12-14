"""Offline evidence traceability tests: synthetic submissions, no provider calls."""
import hashlib
import tempfile
import unittest
from pathlib import Path

from aml.executor_fixture import FIXTURE_ID
from aml.provider_readiness import review
from test_gemini_fixture import body


class ReadinessEvidenceTests(unittest.TestCase):
    def test_hash_and_fixture_traceability_do_not_certify_provenance(self):
        raw = body()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'fixture.json'
            path.write_bytes(raw)
            result = review([('gemini', path)], inventory={})
            self.assertEqual(path.read_bytes(), raw)
        row = next(r for r in result['candidates'] if r['provider'] == 'gemini')
        self.assertEqual(result['schema_version'], '1.1')
        self.assertEqual(result['fixture_id'], FIXTURE_ID)
        self.assertEqual(row['submission_sha256'], hashlib.sha256(raw).hexdigest())
        self.assertEqual(row['submission_format'], 'gemini-json')
        self.assertEqual(row['static_state'], 'STATIC_PASS')
        self.assertFalse(row['provenance_verified'])
        self.assertFalse(row['independent_response_verified'])
        self.assertFalse(row['operational_qualified'])
        self.assertIsNone(result['selected_executor'])
        self.assertFalse(result['automatic_selection'])

    def test_absent_and_unreadable_submissions_have_no_fingerprint(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = review([('groq', Path(tmp) / 'missing')], inventory={})
        self.assertTrue(all(r['submission_sha256'] is None for r in result['candidates']))
        self.assertTrue(all(not r['provenance_verified'] for r in result['candidates']))
        self.assertFalse(result['runtime_verified'])

    def test_shared_response_retains_same_fingerprint(self):
        raw = b'{}'
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'fixture.json'
            p.write_bytes(raw)
            result = review([('nvidia', p), ('groq', p)], inventory={})
        rows = [r for r in result['candidates'] if r['provider'] in ('nvidia', 'groq')]
        for row in rows:
            self.assertEqual(row['submission_sha256'], hashlib.sha256(raw).hexdigest())
            self.assertEqual(row['static_state'], 'SHARED_RESPONSE')
            self.assertTrue(row['duplicate_response'])
            self.assertFalse(row['independent_response_verified'])


if __name__ == '__main__':
    unittest.main()
