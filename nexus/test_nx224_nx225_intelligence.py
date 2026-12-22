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
                # Minimal store without get_setting must never raise
                brief_min = adv.build_coordinator_predecision_brief(SimpleNamespace(store=object(), resource_registry=reg))
                self.assertIn('[NEXUS Advisory Brief · non-authoritative]', brief_min)

                # Real MemoryReader integration (NX-A01-R1)
                snap = Path(__file__).resolve().parent / 'docs' / 'nx_a01.synthetic.json'
                if snap.is_file():
                    import sqlite3
                    from contextlib import closing
                    from aml.contracts import canonical_sha256
                    data = json.loads(snap.read_text(encoding='utf-8'))
                    mem_dir = Path(tmp) / 'mem'
                    db_dir = mem_dir / 'semantic_memory_v1'
                    db_dir.mkdir(parents=True)
                    with closing(sqlite3.connect(str(db_dir / 'nexus_v09.sqlite3'))) as mdb, mdb:
                        mdb.execute('CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT)')
                        mdb.execute('INSERT INTO settings VALUES(?, ?)', ('semantic_memory_v1', json.dumps(data)))
                    digest = canonical_sha256(data)
                    store.set_setting('semantic_memory_dir', str(mem_dir))
                    store.set_setting('semantic_memory_digest', digest)
                    hits = adv.query_relevant_memory(mem_dir, 'sqlite', approved_digest=digest, scope='nexus', as_of='2026-12-31T00:00:00Z')
                    self.assertTrue(len(hits) >= 1)
                    self.assertTrue(all(h['advisory_only'] for h in hits))

                ap = SimpleNamespace(store=store, resource_registry=reg)
                brief = adv.build_coordinator_predecision_brief(ap, topic='sqlite')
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

    def test_03_provider_budget_accepts_new_models_and_run_cascade_uses_deterministic_gate(self):
        from aml.provider_budget import ProbeBudget, agent_call
        with tempfile.TemporaryDirectory() as tmp:
            b = ProbeBudget(Path(tmp) / 'aml-data' / 'provider_probe_budget.sqlite3')
            for idx, m in enumerate((
                'gemini-3.1-flash-lite',
                'nvidia/nemotron-3.5-super-vl-120b-a12b',
                'poolside/laguna-xs-2.1',
                'openai/gpt-oss-120b',
            )):
                self.assertEqual(agent_call(b, f'job-{idx}', m, 1000, 100, 0), 'ATTEMPT_RESERVED')

        from unittest.mock import patch
        # 1. Sandboxed deterministic gate wraps command in WSL/bwrap by default
        with patch('nexus_opencode.subprocess.run') as mock_run:
            mock_run.return_value = SimpleNamespace(returncode=0, stdout='', stderr='')
            gres = oc._run_deterministic_gate(['/usr/bin/python3', '-m', 'unittest'], cwd=Path(__file__).resolve().parent)
            self.assertTrue(gres['ok'])
            self.assertTrue(gres['sandboxed'])
            argv = mock_run.call_args[0][0]
            self.assertEqual(argv[0], 'wsl.exe')
            self.assertIn('bwrap', argv)

        # 2. run_cascade with job=None preserves calls/seconds defaults, shares one budget key,
        # uses distinct step folders (-s1, -s2), and mounts the actual step folder in default gate_cmd
        seen_jobs = []
        def fake_runner(model, rem, resv, spent=0, *, job=None, cancel=None):
            seen_jobs.append((model, job['key'], Path(job['folder']), job['calls'], job['seconds']))
            return True

        with patch('nexus_opencode.subprocess.run') as mock_run:
            mock_run.side_effect = [
                SimpleNamespace(returncode=1, stdout='', stderr='STEP1_ERR'),
                SimpleNamespace(returncode=0, stdout='', stderr=''),
            ]
            res = oc.run_cascade(
                10, 0,
                job=None,
                primary_model='gemini-3.1-flash-lite',
                gate_cmd=['/usr/bin/python3', '-m', 'unittest'],
                runner_fn=fake_runner,
            )
            self.assertTrue(res['ok'])
            self.assertEqual(res['steps'], 2)
            self.assertEqual(len(seen_jobs), 2)
            self.assertEqual(seen_jobs[0][1], seen_jobs[1][1])  # same shared budget key
            self.assertNotEqual(seen_jobs[0][2], seen_jobs[1][2])  # distinct folders (-s1 vs -s2)
            self.assertEqual((seen_jobs[0][3], seen_jobs[0][4]), (20, 600))
            self.assertTrue(str(seen_jobs[0][2]).endswith('-s1'))
            self.assertTrue(str(seen_jobs[1][2]).endswith('-s2'))
            # Verify default gate_cmd mounted -s1 then -s2 (not base_folder)
            argv1 = mock_run.call_args_list[0][0][0]
            argv2 = mock_run.call_args_list[1][0][0]
            self.assertIn(oc.linux(seen_jobs[0][2]), argv1)
            self.assertIn(oc.linux(seen_jobs[1][2]), argv2)


if __name__ == '__main__':
    unittest.main()
