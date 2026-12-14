import io
import json
import unittest
import tempfile
from pathlib import Path
from aml.provider_budget import ProbeBudget
from unittest.mock import Mock
from urllib.error import HTTPError, URLError
from aml.provider_qualification import candidate_inventory, estimate_capacity, GEMINI_MODELS
from nexus_provider_probe import probe, FIXTURE

MODEL = GEMINI_MODELS[0]
ENV = {'GEMINI_API_KEY': 'synthetic-key-not-real'}


def response(text='{"results":[5,0,-3]}', finish='STOP'):
    return io.BytesIO(json.dumps({'candidates':[{'finishReason':finish,'content':{'parts':[{'text':text}]}}]}).encode())


class QualificationTests(unittest.TestCase):
    def run_probe(self, transport, **kwargs):
        params = dict(confirmed_free_project=True, remaining=500, reserve=100, environ=ENV, opener=transport)
        params.update(kwargs)
        with tempfile.TemporaryDirectory() as tmp:
            ledger = ProbeBudget(Path(tmp) / 'budget.sqlite3')
            ledger.authorize(confirmed_free_project=True, remaining=500, reserve=0, limit=1)
            params['budget'] = ledger
            return probe(MODEL, **params)

    def test_inventory_does_not_disclose_key_or_qualify(self):
        r = candidate_inventory(ENV, which=lambda name: '/fake/path' if name == 'opencode' else None)
        self.assertTrue(r['opencode_detected']); self.assertTrue(r['gemini_key_present'])
        self.assertFalse(r['operational_routing']); self.assertNotIn(ENV['GEMINI_API_KEY'], str(r))
        self.assertEqual(r['qualification'], 'NOT_QUALIFIED')

    def test_inventory_missing(self):
        r = candidate_inventory({}, which=lambda _: None)
        self.assertFalse(r['opencode_detected']); self.assertFalse(r['gemini_key_present'])

    def test_budget(self):
        self.assertEqual(estimate_capacity(500,20,100),20)
        self.assertEqual(estimate_capacity(10,20,100),0)
        self.assertIsNone(estimate_capacity(None,20,100))
        for args in [(10,0,0),(-1,20,0),(10,20,-1),(True,20,0)]:
            with self.assertRaises(ValueError): estimate_capacity(*args)

    def test_confirmation_required_no_request(self):
        t=Mock(); self.assertEqual(self.run_probe(t, confirmed_free_project=False)['status'],'FREE_PROJECT_CONFIRMATION_REQUIRED');t.assert_not_called()

    def test_unknown_or_reserved_quota_no_request(self):
        for remaining in (None,100,0,True):
            t=Mock(); self.assertEqual(self.run_probe(t,remaining=remaining)['status'],'QUOTA_UNKNOWN_OR_RESERVED');t.assert_not_called()

    def test_no_key_no_request(self):
        t=Mock();self.assertEqual(self.run_probe(t,environ={})['status'],'KEY_MISSING_OR_INVALID');t.assert_not_called()

    def test_no_arbitrary_model(self):
        t=Mock();self.assertEqual(probe('other',opener=t)['status'],'MODEL_NOT_ALLOWED');t.assert_not_called()

    def test_one_request_fixed_fixture_pass(self):
        t=Mock(return_value=response()); result=self.run_probe(t)
        self.assertEqual(result['status'],'TEXT_PROBE_PASS'); self.assertFalse(result['executor_qualified']);self.assertFalse(result['billing_verified']);t.assert_called_once()
        request=t.call_args.args[0];payload=json.loads(request.data)
        self.assertEqual(payload['contents'][0]['parts'][0]['text'],FIXTURE)
        self.assertNotIn('tools',payload);self.assertNotIn(ENV['GEMINI_API_KEY'],request.full_url)
        self.assertEqual(t.call_args.kwargs['timeout'],30)

    def test_wrong_output_no_retry(self):
        for text,finish in [('{"results":[5,0,9]}','STOP'),('{"results":[5,0,-3]}','MAX_TOKENS'),('not JSON','STOP'),('{"results":[5,0,-3],"other":1}','STOP')]:
            t=Mock(return_value=response(text,finish));self.assertEqual(self.run_probe(t)['status'],'TEXT_PROBE_FAIL');t.assert_called_once()

    def test_http_and_network_failures_no_retry_or_fallback(self):
        for code,expected in [(429,'QUOTA_OR_RATE_LIMIT'),(403,'ACCESS_DENIED'),(401,'AUTH_ERROR'),(404,'MODEL_UNAVAILABLE'),(302,'HTTP_ERROR')]:
            t=Mock(side_effect=HTTPError('https://example.invalid',code,'error',{},None));self.assertEqual(self.run_probe(t)['status'],expected);t.assert_called_once()
        t=Mock(side_effect=URLError('offline')); self.assertEqual(self.run_probe(t)['status'],'TRANSPORT_ERROR');t.assert_called_once()

    def test_size_cap(self):
        t=Mock(return_value=io.BytesIO(b'x'*65537));self.assertEqual(self.run_probe(t)['status'],'RESPONSE_TOO_LARGE');t.assert_called_once()

if __name__ == '__main__': unittest.main()
