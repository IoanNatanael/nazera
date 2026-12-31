import importlib.util
from dataclasses import replace
from pathlib import Path
import sys
import unittest

spec = importlib.util.spec_from_file_location('memory_proof_reuse', Path(__file__).resolve().parents[1] / 'memory_proof_reuse.py')
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


class ProofTests(unittest.TestCase):
    def setUp(self):
        self.a = m.Proof('account_a', 'project_a', 'Fapt verificat', 'check_1', 10, 100, 'CONFIRMED', True, False, False)
        self.b = replace(self.a, evidence_id='check_2', checked=20)

    def decide(self, proofs=None, **kw):
        args = dict(account='account_a', project='project_a', proposition='Fapt verificat', proofs=[self.a, self.b] if proofs is None else proofs, now=30, stop=False, enabled=True)
        args.update(kw)
        result = m.decide(**args)
        self.assertIs(result.operational_authority, False)
        self.assertIs(result.billing_inference, False)
        return result

    def hold(self, proofs=None, **kw):
        self.assertEqual(self.decide(proofs, **kw).state, 'REVERIFY_SPECIFIC')

    def test_two_checks_third_conversation(self):
        self.hold([self.a])
        self.hold([self.b])
        result = self.decide()
        self.assertEqual((result.state, result.independent_count), ('REUSE_FACT', 2))

    def test_duplicate(self):
        self.hold([self.a, self.a])
        self.assertEqual(self.decide([self.a, self.a, self.b]).independent_count, 2)
        self.hold([self.a, replace(self.a, checked=21), self.b])

    def test_scope_and_exact_proposition(self):
        for kw in (dict(account='account_b'), dict(project='project_b'), dict(proposition='Fapt verificat ')):
            with self.subTest(kw=kw):
                self.hold(**kw)
        self.hold([self.a, replace(self.b, account='account_b')])

    def test_expiry_and_future(self):
        self.hold(now=100)
        self.hold(now=19)
        self.hold([self.a, replace(self.b, expiry=30)])

    def test_contradiction_and_invalidation(self):
        for change in (dict(result='CONTRADICTED'), dict(conflict=True), dict(invalidated=True)):
            self.hold([self.a, self.b, replace(self.b, evidence_id='check_3', **change)])

    def test_missing_and_unverified(self):
        self.hold([])
        self.hold([self.a, replace(self.b, evidence_id='')])
        self.hold([self.a, replace(self.b, provenance_verified=False)])
        self.hold([self.a, replace(self.b, result='UNKNOWN')])

    def test_stop_off_uncertain(self):
        for kw in (dict(stop=True), dict(stop=None), dict(enabled=False), dict(enabled=1)):
            self.hold(**kw)

    def test_malformed(self):
        self.hold([self.a, {}])
        self.hold([self.a, replace(self.b, checked=True)])
        self.hold([self.a, replace(self.b, conflict=0)])
        self.hold(now=True)
        self.hold([self.a] * 257)
        self.hold([object.__new__(m.Proof)])


if __name__ == '__main__':
    unittest.main()
