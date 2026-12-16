"""Offline regression for a valid delegated mandate with no authorized executor."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from aml.delegation import resolve_delegations
from nexus_continuity_supervisor import queue_operational_continuity, remember_blocked_delegation
from nexus_orchestrator import AutopilotController, OrchestratorStore, coordinator_receipt


class BlockedDelegationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = OrchestratorStore(Path(tmp.name) / 'orch')
        self.addCleanup(self.store.close)
        self.ap = AutopilotController(self.store, background=False)
        self.ap.enabled = True
        self.raw = json.dumps(dict(missions=[dict(id='M-133', agent='NEXUS',
            scope='LOCAL_AND_GIT', executors=['CODEX_1', 'CODEX_2'],
            prompt='Run isolated offline qualification; no Ollama.')], status='CONTINUE'))
        self.origin = 'https://chatgpt.com/c/fixture'

    def remember(self):
        result = resolve_delegations(self.raw, store=self.store, available={'OLLAMA_LOCAL'})
        self.assertEqual(result['missions'], [])
        evidence = result['decision']['blocked_executor']
        self.assertEqual(evidence['requested'], ['CODEX_1', 'CODEX_2'])
        self.assertEqual(evidence['available'], ['OLLAMA_LOCAL'])
        receipt = coordinator_receipt(self.store, result, {'added': [], 'skipped': []})
        self.assertEqual(receipt['status'], 'BLOCKED_EXECUTOR')
        self.assertEqual(receipt['outcome'], 'BLOCKED')
        remember_blocked_delegation(self.store, evidence, hashlib.sha256(self.raw.encode()).hexdigest(),
                                    self.raw, self.origin)
        self.store.set_setting('coordinator_last_receipt', json.dumps(receipt))
        self.assertIsNone(self.store.get('M-133'))

    def test_explicit_block_and_followup_without_relaunch(self):
        self.remember()
        self.assertTrue(queue_operational_continuity(self.ap, 1000))
        report = self.ap.pending_report
        self.assertIn('BLOCKED_EXECUTOR', report['text'])
        self.assertIn('M-133', report['text'])
        self.assertIn('misiuni independente', report['text'])
        self.assertIn('Nicio relansare implicită', report['text'])
        self.assertIn('CODEX_1, CODEX_2',report['text'])
        self.assertIn('ID nou și supersedes',report['text'])
        self.assertEqual(report['mission_ids'], [])
        self.assertIsNone(self.store.get('M-133'))

    def test_new_receipt_and_restart_do_not_erase_block(self):
        self.remember()
        self.assertTrue(queue_operational_continuity(self.ap, 1000))
        rid = self.ap.pending_report['id']
        self.store.set_setting('report_reply:' + rid, 'fixture')
        self.ap.ack_report(rid)
        self.store.set_setting('coordinator_last_receipt',
                               json.dumps(dict(outcome='STANDBY', status='STANDBY')))
        ap = AutopilotController(self.store, background=False)
        ap.enabled = True
        self.assertFalse(queue_operational_continuity(ap, 1001))
        self.assertIsNone(ap.pending_report)
        self.assertFalse(queue_operational_continuity(ap, 1301))
        self.assertIsNone(ap.pending_report)
        self.assertTrue(self.store.get_setting('blocked_delegation:M-133'))
        self.assertIsNone(self.store.get('M-133'))
        # A newer explicit continuation with no progress is not a reason to spam.
        self.store.set_setting('coordinator_last_receipt',json.dumps(dict(status='CONTINUE')))
        self.assertFalse(queue_operational_continuity(ap,1601))
        self.assertIsNone(ap.pending_report)
        self.store.add_missions([dict(id='M-INDEPENDENT',agent='ARHITECT_II',
            scope='REVIEW',prompt='Independent work')],auto_approve=True)
        self.assertTrue(queue_operational_continuity(ap,1901))
        self.assertIn('M-133',ap.pending_report['text'])
        self.assertIn('M-INDEPENDENT/APPROVED',ap.pending_report['text'])
        self.assertIsNone(self.store.get('M-133'))

    def test_old_receipt_migrates_without_new_mandate(self):
        self.store.set_setting('coordinator_last_receipt', json.dumps(dict(
            outcome='UNCERTAIN', reason='M-133 nu are nicio opțiune validă, disponibilă și autorizată pentru domeniul cerut.')))
        self.assertTrue(queue_operational_continuity(self.ap, 1000))
        self.assertIn('BLOCKED_EXECUTOR', self.ap.pending_report['text'])
        self.assertTrue(self.store.get_setting('blocked_delegation:M-133'))
        self.assertIsNone(self.store.get('M-133'))

    def test_invalid_json_and_invalid_executor_are_not_availability(self):
        for raw in ('{"missions": [', self.raw.replace('CODEX_1', 'UNAUTHORIZED')):
            result = resolve_delegations(raw, store=self.store, available=set())
            if result:
                self.assertNotIn('blocked_executor', result['decision'])

    def test_explicit_operator_stop_prevents_followup(self):
        self.remember()
        self.ap.enabled = False
        self.assertFalse(queue_operational_continuity(self.ap, 1000))
        self.assertIsNone(self.ap.pending_report)


if __name__ == '__main__':
    unittest.main()
