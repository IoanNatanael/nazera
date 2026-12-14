import io
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock
from urllib.error import URLError, HTTPError
from aml.provider_budget import ProbeBudget, WINDOW_SECONDS
from aml.provider_qualification import GEMINI_MODELS
from nexus_provider_probe import probe


class BudgetTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'probe.sqlite3'
        self.now = 1800000000
        self.b = self.ledger()

    def ledger(self):
        return ProbeBudget(self.path, clock=lambda: self.now)

    def authorize(self, limit=3, **kwargs):
        opts = dict(confirmed_free_project=True, remaining=40, reserve=10, limit=limit)
        opts.update(kwargs)
        return self.b.authorize(**opts)

    def reserve(self, **kwargs):
        opts = dict(remaining=40, reserve=10); opts.update(kwargs)
        return self.b.reserve_attempt(**opts)

    def request(self, transport, **kwargs):
        opts = dict(confirmed_free_project=True, remaining=40, reserve=10,
                    environ={'GEMINI_API_KEY':'fake'}, opener=transport, budget=self.b)
        opts.update(kwargs)
        return probe(GEMINI_MODELS[0], **opts)

    def test_missing_no_creation_or_network(self):
        t=Mock(); self.assertEqual(self.b.status()['status'],'BUDGET_REQUIRED')
        self.assertEqual(self.request(t)['status'],'BUDGET_REQUIRED')
        self.assertFalse(self.path.exists()); t.assert_not_called()

    def test_invalid_authorization(self):
        for opts in ({'confirmed_free_project':False},{'limit':21},{'limit':True},
                     {'remaining':10},{'remaining':None},{'reserve':-1}):
            self.assertNotEqual(self.authorize(**opts)['status'],'BUDGET_AUTHORIZED')
        self.assertFalse(self.path.exists())

    def test_persistent_shared_limit(self):
        self.assertEqual(self.authorize(2)['status'],'BUDGET_AUTHORIZED')
        self.assertEqual(self.reserve()['used'],1)
        self.assertEqual(self.ledger().reserve_attempt(remaining=40,reserve=10)['used'],2)
        self.assertEqual(self.reserve()['status'],'BUDGET_EXHAUSTED')
        self.assertEqual(self.authorize()['status'],'ACTIVE_BUDGET_EXISTS')
        self.assertEqual(self.ledger().status()['remaining_local'],0)

    def test_fresh_manual_authorization_only_after_expiry(self):
        self.authorize(); self.reserve(); self.now += WINDOW_SECONDS
        self.assertEqual(self.reserve()['status'],'BUDGET_EXPIRED')
        self.assertEqual(self.authorize(2)['status'],'BUDGET_AUTHORIZED')
        self.assertEqual(self.b.status()['used'],0)

    def test_clock_reversal_blocks(self):
        self.authorize(); self.now -= 1
        self.assertEqual(self.reserve()['status'],'BUDGET_EXPIRED')
        self.assertEqual(self.authorize()['status'],'ACTIVE_BUDGET_EXISTS')

    def test_reserve_cannot_be_lowered(self):
        self.authorize(); self.assertEqual(self.reserve(remaining=9,reserve=0)['status'],'QUOTA_UNKNOWN_OR_RESERVED')
        self.assertEqual(self.b.status()['used'],0)
        self.assertEqual(self.b.status()['remaining_local'],0)

    def test_lower_quota_tightens_batch(self):
        self.authorize(); self.assertEqual(self.reserve(remaining=11)['status'],'ATTEMPT_RESERVED')
        self.assertEqual(self.b.status()['remaining_local'],0)
        self.assertEqual(self.reserve(remaining=40)['status'],'BUDGET_EXHAUSTED')

    def test_concurrent_reservations_atomic(self):
        self.authorize(3)
        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes=list(pool.map(lambda _: self.ledger().reserve_attempt(remaining=40,reserve=10)['status'],range(12)))
        self.assertEqual(outcomes.count('ATTEMPT_RESERVED'),3)
        self.assertEqual(outcomes.count('BUDGET_EXHAUSTED'),9)
        self.assertEqual(self.b.status()['used'],3)

    def test_transport_failure_consumes_attempt(self):
        self.authorize(1); t=Mock(side_effect=URLError('offline'))
        self.assertEqual(self.request(t)['status'],'TRANSPORT_ERROR')
        self.assertEqual(self.b.status()['used'],1)
        self.assertEqual(self.request(t)['status'],'BUDGET_EXHAUSTED'); t.assert_called_once()

    def test_rate_limit_consumes_attempt(self):
        self.authorize(1); t=Mock(side_effect=HTTPError('https://example.invalid',429,'rate',{},None))
        self.assertEqual(self.request(t)['status'],'QUOTA_OR_RATE_LIMIT')
        self.assertEqual(self.b.status()['used'],1); t.assert_called_once()

    def test_no_budget_no_transport(self):
        t=Mock();self.assertEqual(self.request(t,budget=None)['status'],'BUDGET_REQUIRED');t.assert_not_called()

    def test_unapproved_or_missing_key_does_not_consume(self):
        self.authorize(); t=Mock()
        self.request(t,confirmed_free_project=False); self.request(t,environ={})
        self.assertEqual(self.b.status()['used'],0); t.assert_not_called()

    def test_corrupt_db_blocks(self):
        self.path.write_bytes(b'bad sqlite')
        t=Mock();self.assertEqual(self.request(t)['status'],'BUDGET_UNAVAILABLE');t.assert_not_called()

    def test_usage_receipt_no_secret_and_no_qualification(self):
        self.authorize(1)
        response={'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'{"results":[5,0,-3]}'}]}}]}
        t=Mock(return_value=io.BytesIO(json.dumps(response).encode()))
        r=self.request(t)
        self.assertEqual(r['status'],'TEXT_PROBE_PASS');self.assertEqual(r['local_budget']['used'],1)
        self.assertFalse(r['billing_verified']); self.assertFalse(r['executor_qualified'])
        self.assertNotIn('fake',str(r));self.assertNotIn(b'fake',self.path.read_bytes())

if __name__ == '__main__': unittest.main()
