"""NX-215 focused regressions: ACCEPTED mission disposition reconciliation and continuity."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from aml.operation_actions import mission_retired, withdrawn_uncertain_authorized
from nexus_ollama import try_parse_json_missions
from nexus_operational_directives import KEY as DIR_KEY, apply as apply_directives, quiet, read as read_setting
from nexus_orchestrator import OrchestratorStore

ORIGIN = 'https://chatgpt.com/g/g-p-fixture-nazera/c/6b26e478-a618-83eb-becb-2b27668ec8de'


class NX215DispositionReconciliationTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.store = OrchestratorStore(Path(self._tmp.name) / 'orch')
        self.addCleanup(self.store.close)

    def _seed_result_ready(self, mid, rep_id, text='Rezultat verificat GitHub'):
        self.store.add_missions([dict(
            id=mid, agent='CODEX_1', scope='LOCAL_AND_GIT',
            prompt=f'Mandat {mid}',
        )], source='bridge:json_direct', auto_approve=True)
        self.store.mark_dispatched(mid, 'fixture')
        self.store.record_result(mid, text, state='RESULT_READY')
        row = self.store.get(mid)
        self.store.set_setting(f'report_hold:{mid}', str(row['updated']))
        self.store.set_setting(f'deferred_report:{rep_id}', json.dumps({
            'id': rep_id,
            'text': f'Raport {mid}',
            'mission_ids': [mid],
            'result_versions': {mid: row['updated']},
            'deferred_at': row['updated'] + 10.0,
            'deferred_reason': 'RECOVERY_PENDING',
        }, ensure_ascii=False))
        self.store.set_setting(f'delivery_intent:{rep_id}', str(row['updated'] + 1.0))
        self.store.set_setting(f'delivery_origin:{rep_id}', ORIGIN)
        return row

    def _ingest_decision(self, payload, *, auto_approve=True, turn_id='msg:nx215-turn-1'):
        raw = json.dumps(payload, ensure_ascii=False)
        digest = hashlib.sha256(raw.encode('utf-8')).hexdigest()
        parsed = try_parse_json_missions(raw, valid_agents=set(self.store.dynamic_agents()))
        self.assertIsNotNone(parsed)
        res = self.store.add_missions(
            parsed['missions'],
            source='bridge:json_direct',
            auto_approve=auto_approve,
            decision=parsed['decision'],
            reply_text=raw,
            decision_origin=ORIGIN,
            decision_digest=digest,
            live_directives=True,
            directive_turn=turn_id,
        )
        return parsed, res

    def test_accepted_and_closed_dispositions_reconcile_and_import_nz008(self):
        self._seed_result_ready('NZ-004', 'REP-738b98a92fa24834a59a698fdd266d07', 'NZ-004 BLOCKED_PREFLIGHT')
        self._seed_result_ready('NZ-007', 'REP-57ea234c68504491becb7ae118d953f7', 'NZ-007 checkout verified')

        # Pre-existing active WAIT_FOR_REPORT directive (version 5)
        with self.store._lock, self.store.db:
            apply_directives(
                self.store,
                json.dumps({'operational_directives': ['WAIT_FOR_REPORT']}),
                hashlib.sha256(json.dumps({'operational_directives': ['WAIT_FOR_REPORT']}).encode('utf-8')).hexdigest(),
                ORIGIN,
                1000.0,
                valid_group=True,
                turn_id='report:REP-prior',
            )
        self.assertTrue(quiet(self.store))

        decision_payload = {
            'status': 'CONTINUE',
            'roadmap_complete': False,
            'mission_dispositions': [
                {
                    'id': 'NZ-004',
                    'status': 'CLOSED',
                    'reason': 'BLOCKED_PREFLIGHT. Raport verificat pe GitHub #157.',
                },
                {
                    'id': 'NZ-007',
                    'status': 'ACCEPTED',
                    'reason': 'Raport verificat independent pe GitHub #160. Acceptare limitata la achizitia raportata.',
                },
            ],
            'report_dispositions': [
                {
                    'id': 'REP-738b98a92fa24834a59a698fdd266d07',
                    'status': 'ARCHIVED',
                    'reason': 'Primire confirmata explicit. Opreste retransmiterea.',
                },
            ],
            'missions': [
                {
                    'id': 'NZ-008',
                    'agent': 'ARHITECT_I',
                    'scope': 'GITHUB_ONLY',
                    'prompt': '# NAZERA Project Control — NZ-008\nSTATUS: GO\nAnaliza documentara izolare externa.',
                },
            ],
            'pending_missions': [],
            'operational_directives': [
                'CONTINUE_INDEPENDENT',
                'PRESERVE_NZ007_CHECKOUT',
                'NO_RETRY_NZ004_NZ005_NZ006',
                'WAIT_FOR_REPORT',
            ],
        }

        parsed, res = self._ingest_decision(decision_payload)
        self.assertNotEqual(parsed['decision']['outcome'], 'UNCERTAIN')
        self.assertEqual(res['added'], ['NZ-008'])

        # NZ-004 and NZ-007 are retired via explicit authoritative dispositions
        self.assertTrue(mission_retired(self.store, 'NZ-004'))
        self.assertTrue(mission_retired(self.store, 'NZ-007'))
        disp_4 = json.loads(self.store.get_setting('coordinator_disposition:NZ-004'))
        disp_7 = json.loads(self.store.get_setting('coordinator_disposition:NZ-007'))
        self.assertEqual(disp_4['status'], 'CLOSED')
        self.assertEqual(disp_7['status'], 'ACCEPTED')
        self.assertTrue(self.store.get_setting('coordinator_report_archive:REP-738b98a92fa24834a59a698fdd266d07'))

        # Neither deferred report remains active or eligible for retransmission
        rep4 = json.loads(self.store.get_setting('deferred_report:REP-738b98a92fa24834a59a698fdd266d07'))
        rep7 = json.loads(self.store.get_setting('deferred_report:REP-57ea234c68504491becb7ae118d953f7'))
        self.assertFalse(self.store.held_report_current(rep4, followup=True))
        self.assertFalse(self.store.held_report_current(rep7, followup=True))
        self.assertEqual(self.store.deferred_report_context(), '')
        self.assertEqual(self.store.historical_reports(ORIGIN), [])

        # WAIT_FOR_REPORT stays active (custom directive tokens fail closed to CLARIFICATION_REQUIRED),
        # while NZ-008 is imported and eligible for ARHITECT_I without executing it here.
        self.assertTrue(quiet(self.store))
        self.assertEqual(read_setting(self.store, DIR_KEY)['mode'], 'WAIT_FOR_REPORT')
        nz8 = self.store.get('NZ-008')
        self.assertIsNotNone(nz8)
        self.assertEqual(nz8['state'], 'APPROVED')
        self.assertEqual(nz8['agent'], 'ARHITECT_I')
        eligible = self.store.next_for_agent('ARHITECT_I', claim=False)
        self.assertIsNotNone(eligible)
        self.assertEqual(eligible['id'], 'NZ-008')

        # Events logged cleanly without duplicates on replay
        events = [r[0] for r in self.store.db.execute('SELECT event FROM events').fetchall()]
        self.assertEqual(events.count('COORD_MISSION_CLOSED'), 1)
        self.assertEqual(events.count('COORD_MISSION_ACCEPTED'), 1)
        self.assertEqual(events.count('COORD_REPORT_ARCHIVED'), 1)

    def test_accepted_rejects_uncertain_failed_blocked_approved_and_missing_atomically(self):
        # 1) UNCERTAIN mission must NEVER be accepted
        self.store.add_missions([dict(
            id='NZ-U1', agent='CODEX_1', scope='LOCAL_AND_GIT', prompt='Uncertain mission',
        )], auto_approve=True)
        self.store.mark_dispatched('NZ-U1', 'fixture')
        self.store.record_result('NZ-U1', 'partial', state='UNCERTAIN')

        payload_u = {
            'status': 'CONTINUE',
            'mission_dispositions': [{'id': 'NZ-U1', 'status': 'ACCEPTED', 'reason': 'invalid accept'}],
            'missions': [{'id': 'NZ-SHOULD-NOT-IMPORT', 'agent': 'ARHITECT_I', 'scope': 'GITHUB_ONLY', 'prompt': 'p'}],
        }
        with self.assertRaises(ValueError):
            self._ingest_decision(payload_u, turn_id='msg:u1')
        self.assertFalse(mission_retired(self.store, 'NZ-U1'))
        self.assertFalse(withdrawn_uncertain_authorized(self.store, self.store.get('NZ-U1')))
        self.assertIsNone(self.store.get('NZ-SHOULD-NOT-IMPORT'))

        # 2) Nonexistent mission must fail closed
        payload_missing = {
            'status': 'CONTINUE',
            'mission_dispositions': [{'id': 'NZ-404', 'status': 'ACCEPTED', 'reason': 'missing'}],
            'missions': [],
        }
        with self.assertRaises(ValueError):
            self._ingest_decision(payload_missing, turn_id='msg:missing')
        self.assertFalse(mission_retired(self.store, 'NZ-404'))

        # 3) FAILED / BLOCKED / APPROVED missions cannot be ACCEPTED
        for idx, st in enumerate(('FAILED', 'BLOCKED', 'APPROVED')):
            mid = f'NZ-BAD-{idx}'
            self.store.add_missions([dict(
                id=mid, agent='CODEX_1', scope='LOCAL_AND_GIT', prompt=f'Mission {mid}',
            )], auto_approve=True)
            if st != 'APPROVED':
                self.store.mark_dispatched(mid, 'fixture')
                self.store.record_result(mid, 'err', state=st)
            with self.assertRaises(ValueError):
                self._ingest_decision({
                    'status': 'CONTINUE',
                    'mission_dispositions': [{'id': mid, 'status': 'ACCEPTED', 'reason': 'bad state'}],
                    'missions': [],
                }, turn_id=f'msg:bad-{idx}')
            self.assertFalse(mission_retired(self.store, mid))

    def test_contradiction_unknown_status_and_duplicate_remain_uncertain(self):
        cases = [
            # Contradiction: ACCEPTED and requested again in missions
            {
                'status': 'CONTINUE',
                'mission_dispositions': [{'id': 'NZ-008', 'status': 'ACCEPTED', 'reason': 'contradiction'}],
                'missions': [{'id': 'nz-008', 'agent': 'ARHITECT_I', 'scope': 'GITHUB_ONLY', 'prompt': 'p'}],
            },
            # Unknown disposition status
            {
                'status': 'CONTINUE',
                'mission_dispositions': [{'id': 'NZ-007', 'status': 'FORCE_PASS', 'reason': 'unknown'}],
                'missions': [],
            },
            # Duplicate disposition ID (case-insensitive)
            {
                'status': 'CONTINUE',
                'mission_dispositions': [
                    {'id': 'NZ-007', 'status': 'ACCEPTED', 'reason': 'first'},
                    {'id': 'nz-007', 'status': 'CLOSED', 'reason': 'dup'},
                ],
                'missions': [],
            },
        ]
        for obj in cases:
            parsed = try_parse_json_missions(json.dumps(obj))
            self.assertEqual(parsed['decision']['outcome'], 'UNCERTAIN')
            self.assertEqual(parsed['missions'], [])


if __name__ == '__main__':
    unittest.main()
