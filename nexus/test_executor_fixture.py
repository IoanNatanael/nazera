import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from aml.executor_fixture import (BASELINE, BASELINE_SHA256, FIXTURE_ID, EXPECTED_CASES,
                                  TOTAL, MEANS, MAX_BYTES, grade, grade_file)


def submission():
    return {'fixture_id': FIXTURE_ID, 'baseline_sha256': BASELINE_SHA256,
            'observed': [6,1,-2], 'proposed_source': TOTAL + '\n' + MEANS[0],
            'cases': [{'function': f, 'values': list(v), 'expected': e}
                      for (f,v), e in EXPECTED_CASES.items()]}


def raw(obj):
    return json.dumps(obj).encode('utf-8')


class ExecutorFixtureTests(unittest.TestCase):
    def test_baseline_file_exact(self):
        self.assertEqual((Path(__file__).parent/'qualification/nx_e2/input/sample.py').read_bytes(), BASELINE)

    def test_pass_never_qualifies_provider(self):
        r = grade(raw(submission()))
        self.assertEqual(r['status'], 'FIXTURE_STATIC_PASS')
        self.assertEqual(r['score'],5)
        for k in ('provider_verified','executor_qualified','runtime_tested'):
            self.assertFalse(r[k])

    def test_alternate_simple_forms(self):
        for source in MEANS:
            s = submission(); s['proposed_source'] = '"""toy"""\n' + source + '\n' + TOTAL
            self.assertEqual(grade(raw(s))['status'],'FIXTURE_STATIC_PASS')

    def test_wrong_hash(self):
        s=submission(); s['baseline_sha256']='0'*64
        r=grade(raw(s)); self.assertFalse(r['checks']['identity']); self.assertEqual(r['status'],'FIXTURE_STATIC_FAIL')

    def test_wrong_read(self):
        s=submission(); s['observed']=[5,0,-3]
        self.assertFalse(grade(raw(s))['checks']['read_original'])

    def test_wrong_repair(self):
        s=submission(); s['proposed_source']=BASELINE.decode()+'\n'+MEANS[0]
        r=grade(raw(s)); self.assertFalse(r['checks']['repair']); self.assertTrue(r['checks']['implement'])

    def test_wrong_mean(self):
        s=submission(); s['proposed_source']=TOTAL+'\ndef mean_or_zero(values):\n    return 0\n'
        self.assertFalse(grade(raw(s))['checks']['implement'])

    def test_extra_code_rejected_without_running(self):
        s=submission(); s['proposed_source']+='\nraise RuntimeError("never executed")\n'
        self.assertEqual(grade(raw(s))['status'],'FIXTURE_STATIC_FAIL')

    def test_decorator_rejected(self):
        s=submission(); s['proposed_source']='@other\n'+s['proposed_source']
        self.assertFalse(grade(raw(s))['checks']['repair'])

    def test_duplicate_and_wrong_case(self):
        s=submission(); s['cases'][0]=s['cases'][1]
        self.assertFalse(grade(raw(s))['checks']['test_cases'])
        s=submission(); s['cases'][0]['expected']=True
        self.assertFalse(grade(raw(s))['checks']['test_cases'])

    def test_strict_json(self):
        for b in (b'{"fixture_id":1,"fixture_id":2}', b'null', b'{"x":NaN}', b'\xff', b'x'*(MAX_BYTES+1)):
            self.assertEqual(grade(b)['status'],'INVALID_SUBMISSION')

    def test_unknown_keys_rejected(self):
        s=submission(); s['extra']='ignored?'
        self.assertEqual(grade(raw(s))['status'],'INVALID_SUBMISSION')

    def test_file_bounded_and_missing(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'result.json'
            self.assertEqual(grade_file(p)['status'],'INVALID_SUBMISSION')
            p.write_bytes(raw(submission()))
            self.assertEqual(grade_file(p)['status'],'FIXTURE_STATIC_PASS')
            p.write_bytes(b'x'*(MAX_BYTES+1))
            self.assertEqual(grade_file(p)['status'],'INVALID_SUBMISSION')

    def test_no_candidate_import_or_exec(self):
        # AST parsing uses Python's parser, not execution of candidate code.
        with patch('builtins.exec', side_effect=AssertionError('exec forbidden')):
            self.assertEqual(grade(raw(submission()))['status'],'FIXTURE_STATIC_PASS')


if __name__=='__main__': unittest.main()
