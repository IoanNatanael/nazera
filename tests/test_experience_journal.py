import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import autonomous_engine as ae
import autonomous_tools as tools
import experience_errors as errors
from experience_journal import ExperienceReader
from quotas import QuotaError
from storage_fixtures import isolated_storage


def action(kind, args, evidence=(), reason='Synthetic decision'):
    return {'kind': kind, 'reason': reason, 'args': args, 'evidence': list(evidence)}


class ExperienceJournalTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = root / 'studio.sqlite'
        self.enterContext(isolated_storage(root))

    def mission(self):
        mid = ae.create('Synthetic journal mission')['id']
        ae.claim(mid)
        return mid

    def episodes(self, mid):
        return [item for item in ExperienceReader(self.path).read_after()['experiences'] if item['mission_id'] == mid]

    def begin_calculation(self, mid):
        state = ae.begin_decision(mid)
        validated = ae.validate(state, action('calculate', {'expression':'2+2', 'unit':'1'}))
        inflight = ae.begin_action(mid, validated, {})['inflight']
        return validated, inflight

    def test_delivery_failures_do_not_spend_invalid_decision_budget(self):
        cases = [
            (HTTPError('http://localhost/stub', 429, 'synthetic', {}, None), 'quota', 'provider_rate_limit', 429),
            (HTTPError('http://localhost/stub', 500, 'synthetic', {}, None), 'provider', 'http_error', 500),
            (URLError(TimeoutError()), 'network', 'timeout', None),
            (URLError('synthetic unavailable'), 'network', 'transport_failure', None),
            (json.JSONDecodeError('bad payload', '<html>synthetic</html>', 0), 'network', 'invalid_protocol_response', None),
            (QuotaError('synthetic quota'), 'quota', 'local_quota', None),
            (ValueError('Context local prea mare; restrânge dovezile'), 'quota', 'local_context_limit', None),
            (RuntimeError('generic exception'), 'unknown', 'unknown', None),
        ]
        for exc, category, code, http_status in cases:
            with self.subTest(category=category, code=code):
                mid = self.mission()
                with patch.object(tools, 'invoke', side_effect=exc) as invoke:
                    ae.run_loop(mid)
                self.assertEqual(invoke.call_count, 1)
                saved = ae.get(mid)
                self.assertEqual((saved['status'], saved['invalid']), ('paused', 0))
                (record,) = self.episodes(mid)
                (cause,) = record['causes']
                self.assertEqual((cause['category'], cause['code'], cause['http_status']), (category, code, http_status))
                self.assertEqual(record['epistemic_status'], 'not_assessed')

    def test_provider_wrapped_http_and_multiple_causes(self):
        mid = self.mission()
        with patch.object(tools, 'invoke', side_effect=RuntimeError('groq: HTTP 429 (synthetic)')):
            ae.run_loop(mid)
        (rejected,) = self.episodes(mid)
        self.assertEqual(rejected['causes'], [{
            'category':'quota', 'code':'provider_rate_limit', 'certainty':'inferred',
            'http_status':429, 'origin_code':None,
        }])
        mid = self.mission()
        typed = errors.ExecutionError(
            errors.Cause('environment', 'tool_unavailable'),
            errors.Cause('network', 'timeout', 'inferred'),
        )
        with patch.object(tools, 'invoke', side_effect=typed):
            ae.run_loop(mid)
        (rejected,) = self.episodes(mid)
        self.assertEqual([cause['code'] for cause in rejected['causes']], ['tool_unavailable', 'timeout'])

    def test_invalid_model_text_and_invalid_contract_replan(self):
        for answer, category, code in [
            ('Synthetic unstructured response', 'model', 'invalid_model_response'),
            ('{"kind":"not_supported","reason":"x","args":{},"evidence":[]}', 'input', 'invalid_decision_contract'),
        ]:
            with self.subTest(category=category):
                mid = self.mission()
                with patch.object(tools, 'invoke', return_value=(answer, {'requests':1})) as invoke:
                    ae.run_loop(mid)
                self.assertEqual(invoke.call_count, ae.MAX_INVALID)
                self.assertEqual(ae.get(mid)['status'], 'inconclusive')
                records = self.episodes(mid)
                self.assertEqual(len(records), ae.MAX_INVALID)
                for record in records:
                    self.assertEqual(record['operational_status'], 'failed')
                    self.assertEqual(record['usage'], {'requests':1})
                    self.assertEqual((record['causes'][0]['category'], record['causes'][0]['code']), (category, code))

    def test_context_limit_and_non_json_wire_response_at_real_adapter(self):
        mid = self.mission()
        with patch.object(tools.quotas, 'estimate_input', return_value=4801), patch.object(tools, 'urlopen') as request:
            ae.run_loop(mid)
        request.assert_not_called()
        self.assertEqual(self.episodes(mid)[0]['causes'][0]['code'], 'local_context_limit')
        mid = self.mission()
        with patch.object(tools, 'urlopen') as request:
            request.return_value.__enter__.return_value.read.return_value = b'<html>synthetic</html>'
            ae.run_loop(mid)
        self.assertEqual(request.call_count, 1)
        self.assertEqual(self.episodes(mid)[0]['causes'][0]['code'], 'invalid_protocol_response')

    def test_append_and_checkpoint_rollback_together(self):
        mid = self.mission()
        initial = ae.detail(mid)
        with patch.object(ae, 'save', side_effect=sqlite3.OperationalError('synthetic write interruption')):
            with self.assertRaises(sqlite3.OperationalError):
                ae.begin_decision(mid)
        self.assertEqual(ae.detail(mid), initial)
        self.assertEqual(self.episodes(mid), [])
        _, inflight = self.begin_calculation(mid)
        before_finish = ae.detail(mid)
        result = {'summary':'{"value":4}', 'files':[], 'usage':{}, 'review':None}
        with patch.object(ae, 'save', side_effect=sqlite3.OperationalError('synthetic terminal interruption')):
            with self.assertRaises(sqlite3.OperationalError):
                ae.finish_action(mid, inflight['id'], result)
        self.assertEqual(ae.detail(mid), before_finish)
        self.assertEqual([item['phase'] for item in self.episodes(mid)], ['decision'])
        ae.finish_action(mid, inflight['id'], result)
        self.assertEqual([item['phase'] for item in self.episodes(mid)], ['decision', 'action'])

    def test_recovery_marks_unknown_with_stable_action_identity(self):
        mid = self.mission()
        validated, inflight = self.begin_calculation(mid)
        ae.recover()
        before = self.episodes(mid)
        ae.recover()
        self.assertEqual(before, self.episodes(mid))
        decision, execution = before
        self.assertEqual(decision['operational_status'], 'succeeded')
        self.assertEqual(execution['operational_status'], 'unknown')
        self.assertEqual(execution['epistemic_status'], 'not_assessed')
        self.assertEqual(execution['started_event_seq'], inflight['started_event_seq'])
        self.assertEqual(execution['action_id'], decision['action_id'])
        self.assertEqual(execution['action_fingerprint'], decision['action_fingerprint'])
        self.assertEqual(execution['causes'][0]['category'], 'interruption')
        self.assertIsNone(execution['output_evidence_id'])
        self.assertIsNone(ExperienceReader(self.path).get_evidence(inflight['id']))
        self.assertEqual(ae.get(mid)['attempts'][validated['fingerprint']], ['uncertain'])

    def test_paged_reader_uses_immutable_context_result_and_evidence(self):
        mid = self.mission()
        _, inflight = self.begin_calculation(mid)
        result = {'summary':'{"value":4}', 'files':[{'path':'private/synthetic.json', 'sha256':'a'*64, 'bytes':16}],
                  'usage':{'requests':1}, 'review':None}
        ae.finish_action(mid, inflight['id'], result)
        reader = ExperienceReader(self.path)
        first = reader.read_after(limit=1)
        second = reader.read_after(first['next_cursor'], limit=1)
        (execution,) = second['experiences']
        self.assertEqual(execution['operational_status'], 'succeeded')
        self.assertEqual(execution['epistemic_status'], 'not_assessed')
        self.assertEqual(execution['context']['input_action']['args'], {'expression':'2+2'})
        self.assertEqual(execution['context']['limits']['tool'], 10)
        self.assertEqual(execution['result_summary'], {'value':4, 'unit_verified':False})
        self.assertEqual(execution['context']['checkpoint_schema'], 1)
        self.assertEqual(execution['artifact_digests'], [{'sha256':'a'*64, 'bytes':16}])
        self.assertNotIn('private/synthetic.json', json.dumps(execution))
        ae.change(mid, lambda c, state: state['evidence'].clear())
        restarted = ExperienceReader(self.path)
        self.assertEqual(restarted.get_experience(execution['experience_id']), execution)
        self.assertEqual(restarted.read_after(second['next_cursor']), {'experiences':[], 'next_cursor':second['next_cursor']})
        evidence = restarted.get_evidence(inflight['id'])
        self.assertEqual(evidence['evidence_kind'], 'calculate')
        self.assertEqual(evidence['provenance_status'], 'unknown')
        self.assertIsNone(evidence['artifact_ref'])
        with self.assertRaises(ValueError):
            restarted.read_after(execution['experience_id'])

    def test_journal_never_exports_raw_provider_text_or_action_free_text(self):
        sentinel = 'synthetic confidential marker 734'
        mid = self.mission()
        with patch.object(tools, 'invoke', side_effect=RuntimeError('groq: HTTP 500 — '+sentinel)):
            ae.run_loop(mid)
        mid = self.mission()
        args = {'expression':'2+2', 'unit':sentinel}
        scripted = [(action('calculate', args, reason=sentinel), {'authorization':sentinel, 'requests':1}),
                    (action('stop', {'message':'Stopped'}, reason=sentinel), {})]
        with patch.object(ae, 'decide', side_effect=scripted):
            ae.run_loop(mid)
        with ae.db() as connection:
            payloads = [row[0] for row in connection.execute('SELECT payload FROM agent_events')]
        self.assertNotIn(sentinel, ''.join(payloads))
        self.assertNotIn(sentinel, json.dumps(ExperienceReader(self.path).read_after()))
        for file in ae.workspace(mid).glob('steps/*/action.json'):
            self.assertNotIn(sentinel, file.read_text(encoding='utf-8'))

    def test_simulation_snapshot_preserves_tool_identity_and_reference_check(self):
        mid = self.mission()
        ae.change(mid, lambda c, state: state.update(engineering_models=['rc_charge']))
        state = ae.begin_decision(mid)
        validated = ae.validate(state, action('simulate', {'model':'rc_charge', 'parameters':{}}))
        inflight = ae.begin_action(mid, validated, {})['inflight']
        simulated = {'model':'rc_charge', 'template_version':'synthetic-v1',
                     'executable_digests':{'ngspice':'a'*64, 'invalid':'private/path'},
                     'metrics':[{'name':'voltage', 'value':1, 'reference':1, 'passed':True}]}
        ae.finish_action(mid, inflight['id'], {'summary':'Synthetic simulation', 'files':[],
                                              'usage':{}, 'review':None, 'simulation':simulated})
        observed = self.episodes(mid)[-1]
        self.assertEqual(observed['context']['tool_identity']['kind'], 'simulate')
        self.assertEqual(observed['result_summary']['template_version'], 'synthetic-v1')
        self.assertEqual(observed['result_summary']['executable_digests'], {'ngspice':'a'*64})
        self.assertEqual(observed['result_summary']['reference_checks'][0]['passed'], True)
        self.assertEqual(observed['epistemic_status'], 'not_assessed')

    def test_legacy_conflicting_failure_is_unknown_and_unlinked_rows_are_incomplete(self):
        mid = self.mission()
        ident = 'a'*32
        historical_payload = {'id':ident, 'kind':'delegate', 'step':1, 'evidence':[],
                              'action':{'fingerprint':'b'*64, 'args':{'task':'synthetic old text'}}}
        with ae.db() as connection:
            start = ae.event(connection, {'id':mid}, 'action_started', historical_payload)
            ae.event(connection, {'id':mid}, 'uncertain', {'id':ident, 'kind':'delegate', 'step':1})
            ae.event(connection, {'id':mid}, 'action_failed', {'id':ident, 'kind':'delegate', 'reason':'synthetic old text'})
            ae.event(connection, {'id':mid}, 'decision_rejected', {'reason':'unlinked old event'})
        uncertain, rejected = self.episodes(mid)
        self.assertEqual(uncertain['operational_status'], 'unknown')
        self.assertEqual(uncertain['started_event_seq'], start)
        self.assertTrue(uncertain['legacy'] and uncertain['incomplete'])
        self.assertIsNone(uncertain['context'])
        self.assertIsNone(uncertain['output_evidence_id'])
        self.assertIsNone(rejected['started_event_seq'])
        self.assertTrue(rejected['legacy'] and rejected['incomplete'])
        self.assertNotIn('synthetic old text', json.dumps(self.episodes(mid)))

    def test_additive_schema_backup_and_restore_preserve_history(self):
        mid = self.mission()
        self.begin_calculation(mid)
        ae.interrupt(mid)
        with ae.db() as connection:
            original = connection.execute('SELECT * FROM agent_events ORDER BY seq').fetchall()
            original_mission = connection.execute('SELECT payload FROM agent_missions WHERE id=?', (mid,)).fetchone()
            # Simulate the published schema before first opening under the new version.
            connection.execute('DROP TABLE agent_journal_meta')
            version = connection.execute('PRAGMA user_version').fetchone()[0]
        ae.get(mid)
        reader = ExperienceReader(self.path)
        backup = self.path.with_name('offline-backup.sqlite')
        with ae.db() as connection, closing(sqlite3.connect(backup)) as target:
            connection.backup(target)
            self.assertEqual(connection.execute('SELECT * FROM agent_events ORDER BY seq').fetchall(), original)
            self.assertEqual(connection.execute('SELECT payload FROM agent_missions WHERE id=?', (mid,)).fetchone(), original_mission)
            self.assertEqual(connection.execute('PRAGMA user_version').fetchone()[0], version)
            self.assertEqual(connection.execute('PRAGMA foreign_key_check').fetchall(), [])
            self.assertEqual(target.execute('PRAGMA integrity_check').fetchone(), ('ok',))
        restored = ExperienceReader(backup)
        self.assertEqual(restored.source_id, reader.source_id)
        self.assertEqual(restored.read_after(), reader.read_after())
