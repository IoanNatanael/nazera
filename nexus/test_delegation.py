"""Synthetic, offline checks of Coordinator-authorized executor choice."""
import json
import tempfile
import unittest

from aml.delegation import resolve_delegations
from nexus_orchestrator import OrchestratorStore


class DelegationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = OrchestratorStore(tmp.name)
        self.addCleanup(self.store.close)
        self.task = dict(id='TEST-1', agent='NEXUS', scope='LOCAL_AND_GIT',
                         prompt='Inspect the fixture', executors=['NEMOTRON', 'CODEX_1', 'OLLAMA_LOCAL'])
        self.direct = dict(id='TEST-2', agent='DESIGNER', scope='REVIEW', prompt='Review layout')
        self.ready = {'NEMOTRON', 'CODEX_1', 'CODEX_2', 'OLLAMA_LOCAL'}

    def parse(self, *rows, **meta):
        return resolve_delegations(json.dumps(dict(missions=rows, **meta)), store=self.store, available=self.ready)

    def rejected(self, *rows, **meta):
        result = self.parse(*rows, **meta)
        self.assertEqual(result['decision']['outcome'], 'UNCERTAIN')
        self.assertEqual(result['missions'], [])
        self.assertTrue(result['decision']['reason'])

    def test_choice_preserves_scope_inputs_and_audit(self):
        r = self.parse(dict(self.task, depends_on=['ART-10-TEST'], reason='verification'),
                       dict(self.direct, depends_on='ART-TEST-9'), status='CONTINUE')
        choice, other = r['missions']
        self.assertEqual(choice['agent'], 'CODEX_1')
        self.assertEqual(choice['delegated_by'], 'NEXUS')
        self.assertEqual(choice['scope'], 'LOCAL_AND_GIT')
        self.assertIn('verification', choice['reason'])
        self.assertIn('NEXUS → CODEX_1', choice['reason'])
        self.assertNotIn('delegated_by', other)
        self.assertEqual(other['depends_on'], ['ART-TEST-9'])
        self.assertEqual(self.store.list_missions(), [])
        self.store.add_missions(r['missions'], source='bridge:json_direct')
        self.assertEqual(json.loads(self.store.get('TEST-1')['depends_on']), ['ART-10-TEST'])

    def test_nemotron_both_permissions_and_availability_are_required(self):
        review = dict(self.task, scope='REVIEW')
        self.rejected(review)
        self.store.set_setting('nemotron_data_transfer_approved', '1')
        self.rejected(review)
        self.store.set_setting('nemotron_free_only_confirmed', '1')
        r = self.parse(review)['missions'][0]
        self.assertEqual((r['agent'], r['scope']), ('NEMOTRON', 'REVIEW'))
        self.ready.remove('NEMOTRON')
        self.rejected(review)
        self.assertEqual(self.parse(self.task)['missions'][0]['agent'], 'CODEX_1')

    def test_codex_disabled_and_ollama_policy(self):
        self.store.set_setting('codex_mode', 'disabled')
        self.store.set_setting('ollama_fallback', '0')
        self.rejected(self.task)
        self.store.set_setting('primary_provider', 'ollama')
        self.assertEqual(self.parse(self.task)['missions'][0]['agent'], 'OLLAMA_LOCAL')
        self.rejected(dict(self.task, executors=['CODEX_2']))
        self.ready.clear()
        self.rejected(self.task)

    def test_no_partial_or_invented_mandate(self):
        for change in (dict(id=''), dict(id='TEST/1'), dict(scope='GITHUB_ONLY'), dict(prompt=' '),
                       dict(executors=None), dict(executors='CODEX_1'), dict(executors=['WORKER_GPT_I']),
                       dict(executors=['CODEX_1', 'CODEX_1']), dict(depends_on=['TEST-1']), dict(depends_on=[None])):
            with self.subTest(change=change):
                self.rejected(self.direct, dict(self.task, **change))
        for status in ('STANDBY', 'WAITING', 'BLOCKED', 'ROADMAP_COMPLET'):
            self.rejected(self.task, status=status)
        self.rejected(self.task, roadmap_complete=True)
        self.rejected(self.task, dict(self.direct, scope='bad'))
        self.rejected(self.task, dict(self.direct, id='TEST-1'))

    def test_no_replay_even_with_another_executor_or_name(self):
        replay = dict(self.direct, prompt='Inspect  the\nfixture')
        self.rejected(self.task, replay)
        self.store.add_missions([replay])
        self.rejected(self.task)
        self.rejected(dict(self.task, id='test-2', prompt='Different request'))

    def test_only_single_explicit_object_is_eligible(self):
        for text in ('NEXUS alege CODEX_2', json.dumps(dict(missions=[self.direct])),
                     'Example: ' + json.dumps(dict(missions=[self.task]))):
            self.assertIsNone(resolve_delegations(text, store=self.store, available=self.ready))
        payload = json.dumps(dict(missions=[self.task]))
        fenced = '\x60\x60\x60json\n' + payload + '\n\x60\x60\x60'
        self.assertEqual(resolve_delegations(fenced, store=self.store, available=self.ready)['missions'][0]['agent'], 'CODEX_1')
        ambiguous = payload.replace('"TEST-1"', '"TEST-4", "id":"TEST-1"')
        self.assertEqual(resolve_delegations(ambiguous, store=self.store, available=self.ready)['missions'], [])
