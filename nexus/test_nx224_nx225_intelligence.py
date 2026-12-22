"""Focused unit tests for NX-224 (advisory pre-decision brief) and NX-225 (cross-family cascade)."""
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

import nexus_decision_advisory as adv
import nexus_opencode as oc
from nexus_executor_resources import ResourceRegistry
from nexus_orchestrator import OrchestratorStore


class FakeStore:
    def __init__(self, settings=None):
        self._settings = dict(settings or {})

    def get_setting(self, key, default=''):
        return self._settings.get(key, default)


class NX224AdvisoryTests(unittest.TestCase):
    def test_01_decision2_disabled_and_malformed_fail_closed_to_capability_fallback(self):
        resources = [
            {'executor': 'CODEX_1', 'status': 'EXHAUSTED', 'remaining_pct': 0},
            {'executor': 'OPENCODE', 'status': 'READY', 'remaining_pct': 90},
        ]
        # Disabled -> deterministic fallback, no network
        r_off = adv.GeminiDecision2Adapter(enabled=False).advise('Fix parser bug', resources)
        self.assertTrue(r_off['advisory_only'])
        self.assertEqual(r_off['source'], 'capability_fallback')
        self.assertEqual(r_off['recommended_executor'], 'OPENCODE')

        # Enabled + malformed output -> deterministic fallback
        bad = adv.GeminiDecision2Adapter(enabled=True, transport=lambda _p: {'candidates': [{'content': {'parts': [{'text': 'not-json'}]}}]})
        r_bad = bad.advise('Fix parser bug', resources)
        self.assertEqual(r_bad['source'], 'capability_fallback')
        self.assertEqual(r_bad['recommended_executor'], 'OPENCODE')

        # Enabled + valid Decision 2 JSON -> advisory_only=True, unknown executor rejected
        good = adv.GeminiDecision2Adapter(
            enabled=True,
            transport=lambda _p: {'complexity': 'HIGH', 'recommended_executor': 'ANTIGRAVITY', 'reason': 'Needs review'},
        )
        r_good = good.advise('Audit lock race', resources)
        self.assertTrue(r_good['advisory_only'])
        self.assertEqual(r_good['source'], 'decision_2')
        self.assertEqual(r_good['complexity'], 'high')
        self.assertEqual(r_good['recommended_executor'], 'ANTIGRAVITY')

    def test_02_brief_noop_without_registry_and_compact_with_registry_and_memory(self):
        self.assertEqual(adv.build_coordinator_predecision_brief(SimpleNamespace(store=FakeStore())), '')

        with tempfile.TemporaryDirectory() as tmp:
            store = OrchestratorStore(Path(tmp))
            try:
                reg = ResourceRegistry(store)
                reg.configure_codex_profile('CODEX_1', tmp, account_id='acct-1', identity_verified=True)
                snap = Path(__file__).resolve().parent / 'docs' / 'nx_a01.synthetic.json'
                if snap.is_file():
                    store.set_setting('semantic_memory_snapshot', str(snap))
                ap = SimpleNamespace(store=store, resource_registry=reg)
                brief = adv.build_coordinator_predecision_brief(ap, topic='synthetic memory cache')
                self.assertIn('[NEXUS Advisory Brief · non-authoritative]', brief)
                self.assertIn('CODEX_1:READY', brief)
                self.assertIn('Recomandare (capability_fallback):', brief)
                self.assertLessEqual(len(brief), 600)
            finally:
                store.db.close()


class NX225CascadeTests(unittest.TestCase):
    def test_01_qualified_models_and_cross_family_selection(self):
        for model in (
            'gemini-3.1-flash-lite',
            'gemini-3.5-flash-lite',
            'nvidia/nemotron-3.5-super-vl-120b-a12b',
            'poolside/laguna-xs-2.1',
            'nvidia/nemotron-3.5-lightning-30b-a3b',
            'openai/gpt-oss-120b',
            'qwen/qwen3.8-27b',
        ):
            self.assertIn(model, oc.MODELS)

        s1, s2 = oc.select_cross_family_pair('gemini-3.1-flash-lite')
        self.assertEqual(s1, 'gemini-3.1-flash-lite')
        self.assertIsNotNone(s2)
        self.assertNotEqual(oc.MODEL_FAMILIES[s1], oc.MODEL_FAMILIES[s2])

    def test_02_gate_pass_stops_at_step1_and_failure_escalates_once_cross_family(self):
        called = []
        res_pass = oc.run_cross_family_with_gate(
            lambda m: (called.append(('p', m)), {'ok': True, 'diff': 'ok'})[1],
            lambda m, **kw: (called.append(('e', m)), {'ok': True})[1],
            lambda r: {'ok': True},
            primary_model='gemini-3.1-flash-lite',
        )
        self.assertTrue(res_pass['ok'])
        self.assertEqual(res_pass['steps'], 1)
        self.assertEqual(called, [('p', 'gemini-3.1-flash-lite')])

        seen_kw = {}
        res_esc = oc.run_cross_family_with_gate(
            lambda m: {'ok': True, 'diff': 'bad'},
            lambda m, **kw: (seen_kw.update(model=m, **kw), {'ok': True, 'diff': 'fixed'})[1],
            lambda r: {'ok': r.get('diff') == 'fixed', 'error': 'AssertionError: expected 1'},
            primary_model='gemini-3.1-flash-lite',
        )
        self.assertTrue(res_esc['ok'])
        self.assertEqual(res_esc['steps'], 2)
        self.assertNotEqual(oc.MODEL_FAMILIES['gemini-3.1-flash-lite'], oc.MODEL_FAMILIES[seen_kw['model']])
        self.assertEqual(seen_kw['max_tokens'], 4500)
        self.assertIn('AssertionError', seen_kw['compact_error'])

        res_fail = oc.run_cross_family_with_gate(
            lambda m: {'ok': True},
            lambda m, **kw: {'ok': True},
            lambda r: {'ok': False, 'error': 'FAIL'},
            primary_model='gemini-3.1-flash-lite',
        )
        self.assertFalse(res_fail['ok'])
        self.assertEqual(res_fail['steps'], 2)
        self.assertTrue(res_fail['escalate_to_next_executor'])


if __name__ == '__main__':
    unittest.main()
