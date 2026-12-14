import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from aml.provider_readiness import review
from test_provider_comparison import chat
from test_gemini_fixture import body, answer


class ReadinessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.inventory = {'gemini_key_present':True,'opencode_detected':False}

    def file(self, name, raw):
        path = self.root / name
        path.write_bytes(raw)
        return path

    def get(self, entries=(), **kw):
        return review(entries, inventory=self.inventory, **kw)

    def row(self, result, label):
        return next(r for r in result['candidates'] if r['provider']==label)

    def test_inventory_without_evidence(self):
        r=self.get()
        self.assertEqual(len(r['candidates']),7)
        self.assertTrue(all(x['static_state']=='NOT_SUBMITTED' for x in r['candidates']))
        self.assertIsNone(r['gemini_declared_capacity'])

    def test_valid_static_not_operational(self):
        r=self.get([('gemini',self.file('g.json',body()))],remaining=500,reserve=100)
        g=self.row(r,'gemini')
        self.assertEqual((g['static_state'],g['score']),('STATIC_PASS',5))
        self.assertEqual(r['gemini_declared_capacity'],20)
        self.assertFalse(g['operational_qualified'])
        self.assertIsNone(r['selected_executor'])
        self.assertFalse(r['automatic_selection'])
        self.assertEqual(r['operational_qualified_count'],0)

    def test_duplicate_response_not_independent(self):
        p=self.file('shared.json',chat())
        r=self.get([('nvidia',p),('groq',p)])
        for name in ('nvidia','groq'):
            row=self.row(r,name)
            self.assertEqual(row['static_state'],'SHARED_RESPONSE')
            self.assertTrue(row['duplicate_response'])

    def test_duplicate_raw_fixture_across_distinct_paths(self):
        raw=json.dumps(answer()).encode()
        r=self.get([('codex',self.file('a',raw)),('opencode',self.file('b',raw))])
        self.assertTrue(self.row(r,'codex')['duplicate_response'])

    def test_unavailable_binary(self):
        r=self.get([('opencode',self.file('o',json.dumps(answer()).encode()))])
        self.assertIn('LOCAL_PREREQUISITE_NOT_DETECTED',self.row(r,'opencode')['gaps'])

    def test_reserved_budget(self):
        r=self.get(remaining=10,reserve=10)
        self.assertEqual(r['gemini_declared_capacity'],0)
        self.assertIn('DECLARED_QUOTA_UNKNOWN_OR_RESERVED',self.row(r,'gemini')['gaps'])
        self.assertFalse(r['quota_verified'])

    def test_invalid_budget(self):
        with self.assertRaises(ValueError): self.get(remaining=-1)
        with self.assertRaises(ValueError): self.get(calls_per_mission=0)

    def test_failed_response(self):
        r=self.get([('groq',self.file('bad',b'{}'))])
        self.assertEqual(self.row(r,'groq')['static_state'],'STATIC_NOT_PASSED')

    def test_missing_path(self):
        r=self.get([('nvidia',self.root/'missing')])
        self.assertEqual(self.row(r,'nvidia')['static_state'],'STATIC_NOT_PASSED')

    def test_duplicate_labels_and_unknown_rejected(self):
        p=self.root/'missing'
        with self.assertRaises(ValueError): self.get([('groq',p),('groq',p)])
        with self.assertRaises(ValueError): self.get([('unknown',p)])

    def test_presence_never_leaks_inventory_fields(self):
        with patch('aml.provider_readiness.candidate_inventory',return_value={'gemini_key_present':True,'opencode_detected':True,'secret':'MARKER'}):
            r=review([])
        self.assertNotIn('MARKER',str(r))
        self.assertFalse(r['runtime_verified'])

    def test_no_write_to_input(self):
        p=self.file('response',body());before=p.read_bytes()
        self.get([('gemini',p)])
        self.assertEqual(p.read_bytes(),before)


if __name__ == '__main__': unittest.main()
