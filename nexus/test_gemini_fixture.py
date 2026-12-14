import io
import json
import unittest
import tempfile
from pathlib import Path
from aml.provider_budget import ProbeBudget
from unittest.mock import Mock
from urllib.error import HTTPError
from aml.executor_fixture import BASELINE_SHA256, FIXTURE_ID, EXPECTED_CASES, TOTAL, MEANS
from aml.gemini_fixture import FIXTURE_PROMPT, evaluate_response
from aml.provider_qualification import GEMINI_MODELS
from nexus_provider_probe import probe


def answer():
    return {'fixture_id': FIXTURE_ID, 'baseline_sha256': BASELINE_SHA256,
            'observed': [6, 1, -2], 'proposed_source': TOTAL + '\n' + MEANS[0],
            'cases': [{'function': f, 'values': list(v), 'expected': e}
                      for (f,v),e in EXPECTED_CASES.items()]}


def body(parts=None, finish='STOP', usage=None):
    return json.dumps({'candidates': [{'finishReason': finish, 'content': {'parts':
        [{'text': json.dumps(answer())}] if parts is None else parts}}],
        'usageMetadata': usage}).encode()


class GeminiFixtureTests(unittest.TestCase):
    def run_probe(self, transport, **kwargs):
        options = dict(confirmed_free_project=True, remaining=40, reserve=10,
                       environ={'GEMINI_API_KEY':'fake-only'}, opener=transport, coding_fixture=True)
        options.update(kwargs)
        with tempfile.TemporaryDirectory() as tmp:
            ledger = ProbeBudget(Path(tmp) / 'budget.sqlite3')
            ledger.authorize(confirmed_free_project=True, remaining=500, reserve=0, limit=1)
            options['budget'] = ledger
            return probe(GEMINI_MODELS[0], **options)

    def test_static_pass_never_operationally_qualifies(self):
        r = evaluate_response(body())
        self.assertEqual(r['status'], 'CODING_FIXTURE_STATIC_PASS')
        self.assertEqual(r['static_grade']['score'],5)
        self.assertFalse(r['static_grade']['executor_qualified'])
        self.assertFalse(r['static_grade']['runtime_tested'])
        self.assertFalse(r['static_grade']['provider_verified'])

    def test_wrong_code_fails(self):
        a=answer();a['proposed_source']='print("not executed")'
        self.assertEqual(evaluate_response(body([{'text':json.dumps(a)}]))['status'], 'CODING_FIXTURE_STATIC_FAIL')

    def test_reject_tool_and_nontext_parts(self):
        for p in ({'functionCall':{}},{'executableCode':{}},{'inlineData':{}},{'text':42},{'text':'x','thought':'true'}):
            self.assertEqual(evaluate_response(body([p,{'text':json.dumps(answer())}]))['status'],'CODING_RESPONSE_INVALID')

    def test_partial_response_not_graded(self):
        self.assertEqual(evaluate_response(body(finish='MAX_TOKENS'))['status'],'CODING_RESPONSE_INCOMPLETE')

    def test_strict_envelope(self):
        for raw in (b'{"candidates":[],"candidates":[]}', b'[]', b'\xff', b'x'*65537, b'{"candidates":null}'):
            self.assertEqual(evaluate_response(raw)['status'],'CODING_RESPONSE_INVALID')

    def test_thoughts_discarded(self):
        r=evaluate_response(body([{'thought':True,'text':'PRIVATE_MARKER'}, {'text':json.dumps(answer())}]))
        self.assertEqual(r['status'],'CODING_FIXTURE_STATIC_PASS');self.assertNotIn('PRIVATE_MARKER',str(r))

    def test_usage_numeric_only(self):
        r=evaluate_response(body(usage={'promptTokenCount':12,'totalTokenCount':42,'thoughtsTokenCount':True,'candidatesTokenCount':'secret'}))
        self.assertEqual(r['reported_usage'],{'promptTokenCount':12,'totalTokenCount':42})

    def test_exact_single_request(self):
        t=Mock(return_value=io.BytesIO(body()));r=self.run_probe(t)
        self.assertEqual(r['status'],'CODING_FIXTURE_STATIC_PASS'); self.assertFalse(r['executor_qualified']);self.assertFalse(r['billing_verified']);t.assert_called_once()
        req=t.call_args.args[0]; p=json.loads(req.data)
        self.assertEqual(p['contents'][0]['parts'][0]['text'],FIXTURE_PROMPT)
        self.assertEqual(p['generationConfig']['maxOutputTokens'],4096)
        self.assertNotIn('tools',p);self.assertNotIn('fake-only',req.full_url)
        self.assertNotIn('proposed_source',r)

    def test_confirmation_and_reserve(self):
        for kw in ({'confirmed_free_project':False},{'remaining':10},{'remaining':None},{'environ':{}}):
            t=Mock();r=self.run_probe(t,**kw);self.assertFalse(r['attempted']);t.assert_not_called()

    def test_quota_no_retry(self):
        t=Mock(side_effect=HTTPError('https://example.invalid',429,'rate',{},None));r=self.run_probe(t)
        self.assertEqual(r['status'],'QUOTA_OR_RATE_LIMIT');t.assert_called_once()

    def test_malformed_no_retry(self):
        t=Mock(return_value=io.BytesIO(b'not JSON'));r=self.run_probe(t)
        self.assertEqual(r['status'],'CODING_RESPONSE_INVALID');t.assert_called_once()

    def test_invalid_selection(self):
        t=Mock();r=self.run_probe(t,coding_fixture='true');self.assertEqual(r['status'],'INVALID_FIXTURE_SELECTION');t.assert_not_called()

if __name__ == '__main__': unittest.main()
