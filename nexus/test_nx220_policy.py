"""NX-220 synthetic admission, no CLI or provider invocation."""
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import nexus_orchestrator as nx
import test_nx212_delivery_reliability as delivery


class Policy(unittest.TestCase):
    def test_operator_manual_exclusion(self):
        for value in ('DENY', '', 'invalid'):
            with patch.dict(os.environ, NEXUS_PRIMARY_CODEX_MANUAL=value), patch.object(nx, 'find_codex') as lookup:
                with self.assertRaises(PermissionError):
                    nx.run_codex_mission('synthetic')
                lookup.assert_not_called()
                lookup.return_value = None
                with self.assertRaisesRegex(RuntimeError, 'CLI'):
                    nx.run_codex_mission('synthetic', _dispatch=nx._AUTOPILOT_CODEX)
                lookup.assert_called_once()
        with patch.dict(os.environ, NEXUS_PRIMARY_CODEX_MANUAL='ALLOW'):
            self.assertFalse(nx.manual_codex_allowed())  # unconfigured profile

    def test_contract(self):
        import jsonschema
        schema = json.loads((Path(__file__).parent / 'config/reasoning_guard_v1.schema.json').read_text())
        jsonschema.Draft202012Validator.check_schema(schema)
        for example in schema['examples']:
            jsonschema.validate(example, schema)
        good = schema['examples'][0]
        for extra in (dict(reasoning='high'), dict(model=None), dict(quota_state='UNKNOWN'),
                      dict(confidence='INSUFFICIENT'), dict(block_reason='SELECTOR'), dict(authority=True)):
            with self.assertRaises(jsonschema.ValidationError):
                jsonschema.validate(dict(good, **extra), schema)


class ReportHold(unittest.TestCase):
    setUp = delivery.NX212DeliveryReliabilityTests.setUp
    _cleanup_runtime = delivery.NX212DeliveryReliabilityTests._cleanup_runtime
    _http_poll = delivery.NX212DeliveryReliabilityTests._http_poll

    def test_hold_suppresses_fresh_context_only(self):
        self.store.add_missions([dict(id='NX-HOLD', agent='CODEX_1', scope='LOCAL_AND_GIT',
                                      prompt='Synthetic')], source='coordinator:test', auto_approve=True)
        self.store.mark_dispatched('NX-HOLD')
        self.store.record_result('NX-HOLD', 'Already complete')
        self.ap.step_once()
        rep = dict(self.ap.pending_report)
        for _ in range(3):
            data = self._http_poll(delivery.COORD_URL, guard_hold=1, observe=1)
            self.assertEqual(data['action'], 'guard_standby')
            self.assertNotIn('text', data)
        self.assertEqual(self.ap.pending_report, rep)
        self.assertEqual(self._http_poll(delivery.COORD_URL)['report_id'], rep['id'])
        self.assertTrue(self.store.claim_send_intent(rep['id'], delivery.COORD_URL, report=rep))
        recovery = self._http_poll(delivery.COORD_URL, guard_hold=1, observe=1)
        self.assertTrue(recovery['intent_saved'])
        self.assertEqual(recovery['text'], rep['text'])
