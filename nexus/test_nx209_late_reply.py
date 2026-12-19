"""NX-209. Synthetic SQLite stores, local HTTP on a random port, no dispatch."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import subprocess
import hashlib
import json
import unittest

from aml.operation_actions import mission_retired
import nexus_orchestrator as nx
import nexus_rotation
import test_report_reconciliation as fixtures


def synthetic_reply(rid):
    return json.dumps(dict(
        status='CONTINUE',
        ack=dict(report_id=rid, mission_id='NZ-004', status='RECEIVED'),
        mission_dispositions=[dict(id='NZ-004', status='CLOSED', reason='Fixture closure')],
        missions=[dict(id='NZ-005', agent='CODEX_1', scope='LOCAL_AND_GIT',
                       prompt='Synthetic follow-up. No execution.')]))


class LateReplyTests(unittest.TestCase):
    setUp = fixtures.ReceiptTests.setUp
    add = fixtures.ReceiptTests.add
    poll = fixtures.ReceiptTests.poll
    post = fixtures.ReceiptTests.post
    group = fixtures.ReceiptTests.group
    response = fixtures.ReceiptTests.response

    def incident(self):
        rep = self.group('NZ-004')
        return rep, synthetic_reply(rep['id'])

    def assert_imported_once(self, rep, txt):
        rid = rep['id']
        digest = hashlib.sha256(txt.encode()).hexdigest()
        self.assertEqual(self.store.get_setting('report_reply:' + rid), digest)
        self.assertEqual(self.store.get_setting('deferred_reply_origin:' + rid + ':' + digest), self.coord)
        self.assertTrue(self.store.get_setting('historical_reply:' + rid + ':' + digest))
        self.assertTrue(mission_retired(self.store, 'NZ-004'))
        self.assertEqual(self.store.get('NZ-004')['state'], 'REPORTED')
        self.assertFalse(self.store.report_held(self.store.get('NZ-004')))
        follow = self.store.get('NZ-005')
        self.assertEqual((follow['agent'], follow['state'], follow['attempts']), ('CODEX_1', 'APPROVED', 0))
        events = [row['event'] for row in self.store.list_events()]
        self.assertEqual(events.count('COORD_MISSION_CLOSED'), 1)
        self.assertEqual(events.count('DEFERRED_REPLY_RECONCILED'), 1)
        self.assertFalse(self.store.claim_send_intent(rid, self.coord))

    def run_bridge(self, scenario):
        node = shutil.which('node')
        if not node:
            self.skipTest('Needs Node.js 18+')
        rep, txt = self.incident()
        data = dict(port=self.bridge.port, origin=self.coord, report=rep, text=txt, scenario=scenario)
        run = subprocess.run([node, str(Path(__file__).with_name('test_nx209_bridge.js'))],
                             input=json.dumps(data), text=True, capture_output=True, timeout=15)
        self.assertEqual(run.returncode, 0, run.stderr)
        if scenario in ('exact', 'busy'):
            self.assert_imported_once(rep, txt)
        else:
            self.assertFalse(self.store.get_setting('report_reply:' + rep['id']))
            self.assertIsNone(self.store.get('NZ-005'))

    def test_bridge_precise_turn_between_scans(self):
        self.run_bridge('exact')

    def test_bridge_busy_then_changed_message(self):
        self.run_bridge('busy')

    def test_bridge_duplicate_prompt(self):
        self.run_bridge('ambiguous')

    def test_bridge_altered_prompt(self):
        self.run_bridge('wrongPrompt')

    def test_bridge_no_copy(self):
        self.run_bridge('noCopy')

    def test_extension_rotation_protocol_version_matches(self):
        bridge = Path(__file__).parent / 'browser_bridge'
        manifest = json.loads((bridge / 'manifest.json').read_text(encoding='utf-8'))
        self.assertEqual(manifest['version'], nexus_rotation.VERSION)
        self.assertIn(f'const BRIDGE_VERSION = "{nexus_rotation.VERSION}"',
                      (bridge / 'content.js').read_text(encoding='utf-8'))

    def test_preexisting_stale_authority_never_auto_imports(self):
        rep, txt = self.incident()
        newer = json.dumps(dict(status='CONTINUE', missions=[], reason='Newer authority'))
        self.assertTrue(self.post('/api/coordinator/ingest', dict(text=newer,
                        conversation_url=self.coord, structured_only=True))['ok'])
        self.assertTrue(self.response(rep, txt)['deferred_reply'])
        self.assertIsNone(self.store.get('NZ-005'))
        self.assertTrue(self.store.held_report_current(rep))
        self.assertFalse(mission_retired(self.store, 'NZ-004'))

    def test_exact_after_weak_observation_and_duplicate(self):
        rep, txt = self.incident()
        weak = dict(source_delivery=rep['id'], conversation_url=self.coord, structured_only=True,
                    text=txt, msg_id='reply-' + rep['id'])
        self.assertTrue(self.post('/api/coordinator/ingest', weak)['deferred_reply'])
        self.assertIsNone(self.store.get('NZ-005'))
        self.assertTrue(self.response(rep, txt, source_delivery=rep['id'])['reconciled'])
        self.assertTrue(self.response(rep, txt)['deduplicated'])
        self.assert_imported_once(rep, txt)
        self.assertEqual(self.store.historical_reports(self.coord, target=rep['id']), [])

    def test_concurrent_exact_observations(self):
        rep, txt = self.incident()
        with ThreadPoolExecutor(max_workers=2) as pool:
            calls = [pool.submit(self.response, rep, txt) for _ in range(2)]
            results = [job.result(timeout=10) for job in calls]
        self.assertTrue(all(r['ok'] for r in results), results)
        self.assertEqual(sum(bool(r.get('deduplicated')) for r in results), 1)
        self.assert_imported_once(rep, txt)

    def test_targeted_scan_between_pages_is_read_only(self):
        rep, _ = self.incident()
        for i in range(5):
            self.group(f'OTHER-{i}')
        rid = rep['id']
        self.assertNotIn(rid, [x['id'] for x in self.store.historical_reports(self.coord)])
        data = self.poll(self.coord, scan_reports=0, history_target=rid)
        self.assertEqual(data['historical_reports'], [dict(id=rid, prompt=rep['text'])])
        self.assertFalse(self.poll(self.worker, history_target=rid).get('historical_reports'))
        self.assertFalse(self.poll(self.coord, observe=1, history_target=rid).get('historical_reports'))
        self.assertFalse(self.store.get_setting('report_reply:' + rid))
        self.assertIsNone(self.ap.pending_report)
        self.ap.enabled = False
        self.assertFalse(self.poll(self.coord, history_target=rid).get('historical_reports'))

    def test_restart_after_deferral(self):
        rep, txt = self.incident()
        self.bridge.stop()
        self.store.close()
        self.store = nx.OrchestratorStore(self.root / 'orch')
        self.addCleanup(self.store.close)
        self.ap = nx.AutopilotController(self.store, background=False)
        self.ap.enabled = True
        self.bridge = nx.LocalBridgeServer(self.store, desk=self.desk, autopilot=self.ap, port=0)
        self.bridge.start()
        self.addCleanup(self.bridge.stop)
        self.assertTrue(self.response(rep, txt)['reconciled'])
        self.assert_imported_once(rep, txt)

    def test_wrong_report_origin_or_turn_never_imports(self):
        rep, txt = self.incident()
        for change in (dict(source_delivery='REP-other'), dict(conversation_url=self.worker),
                       dict(prompt='truncated'), dict(msg_id=''), dict(msg_id=' '),
                       dict(msg_id='same', prev_msg_id='same')):
            with self.subTest(change=change):
                self.assertFalse(self.response(rep, txt, **change)['ok'])
                self.assertFalse(self.store.saved_reply_exists(rep['id']))
        self.assertIsNone(self.store.get('NZ-005'))

    def test_conflicting_explicit_ack_has_no_effect(self):
        rep, txt = self.incident()
        data = json.loads(txt)
        data['ack']['report_id'] = 'REP-other'
        self.assertTrue(self.response(rep, json.dumps(data))['deferred_reply'])
        self.assertFalse(self.store.get_setting('report_reply:' + rep['id']))
        self.assertFalse(mission_retired(self.store, 'NZ-004'))
        self.assertIsNone(self.store.get('NZ-005'))

    def test_rotation_does_not_grant_authority_to_old_conversation(self):
        rep, txt = self.incident()
        self.desk.register('COORDONATOR', 'https://chatgpt.com/c/55555555-aaaa-bbbb-cccc-555555555555')
        self.assertTrue(self.response(rep, txt)['deferred_reply'])
        self.assertIsNone(self.store.get('NZ-005'))
        self.assertTrue(self.store.held_report_current(rep))

    def test_pause_stop_and_sync_off_do_not_authorize(self):
        rep, txt = self.incident()
        for flag in ('STOP', 'PAUSE'):
            self.store.set_setting('coordinator_last_receipt', json.dumps(dict(control_status=flag)))
            self.assertTrue(self.response(rep, txt)['deferred_reply'])
            self.assertIsNone(self.store.get('NZ-005'))
        self.store.set_setting('coordinator_last_receipt', '{}')
        self.store.set_setting('auto_sync_coordinator', '0')
        self.assertTrue(self.response(rep, txt)['deferred_reply'])
        self.assertTrue(self.store.held_report_current(rep))
        self.assertIsNone(self.store.get('NZ-005'))

    def test_prior_retirement_not_confused_with_current_closure(self):
        rep, txt = self.incident()
        self.store.set_setting('coordinator_disposition:NZ-004', '{"status":"WITHDRAWN"}')
        self.assertFalse(self.response(rep, txt)['ok'])
        self.assertFalse(self.store.get_setting('report_reply:' + rep['id']))
        self.assertIsNone(self.store.get('NZ-005'))

    def test_atomic_rollback_on_followup_identity_conflict(self):
        rep, txt = self.incident()
        self.add('NZ-005')
        self.assertFalse(self.response(rep, txt)['ok'])
        self.assertFalse(mission_retired(self.store, 'NZ-004'))
        self.assertTrue(self.store.held_report_current(rep))
        self.assertFalse(self.store.get_setting('report_reply:' + rep['id']))
        self.assertEqual(self.store.get('NZ-005')['agent'], 'WORKER_GPT_I')


if __name__ == '__main__':
    unittest.main()
