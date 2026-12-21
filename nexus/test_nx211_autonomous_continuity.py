"""NX-211 deterministic regressions for autonomous nocturnal continuity."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest
import nx220_fixture
from urllib.request import Request, urlopen

from nexus_continuity_supervisor import (
    RETRY_BACKOFF_SECONDS,
    queue_operational_continuity,
    restore_unsent_report,
)
from nexus_conversations import Desk
from nexus_operational_directives import KEY, quiet, read
import nexus_orchestrator as nx
from nexus_rotation import VERSION


ROOT = 'https://chatgpt.com/g/g-p-' + 'a' * 32 + '-nazera'
COORD_OLD = ROOT + '/c/coord-old'
COORD_NEW = ROOT + '/c/coord-new'
WORKER_URL = ROOT + '/c/worker-1'


class NX211ContinuityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.store = nx.OrchestratorStore(self.root / 'orch')
        self.addCleanup(self.store.close)
        self.desk = Desk(self.root / 'desk')
        self.addCleanup(self.desk.close)
        self.desk.register('COORDONATOR', COORD_OLD)
        self.desk.register('WORKER_GPT_I', WORKER_URL)
        self.ap = nx.AutopilotController(self.store, background=False)
        self.ap.enabled = True
        self.bridge = nx.LocalBridgeServer(self.store, desk=self.desk, autopilot=self.ap, port=0)
        self.bridge.start()
        self.addCleanup(self.bridge.stop)

    def post(self, path, body):
        nx220_fixture.attach(self.bridge, path, body)
        from urllib.error import HTTPError
        req = Request(
            f'http://127.0.0.1:{self.bridge.port}{path}',
            data=json.dumps(body).encode('utf-8'),
            headers={'Content-Type': 'application/json'},
        )
        try:
            with urlopen(req, timeout=5) as resp:
                return json.load(resp)
        except HTTPError as exc:
            return json.loads(exc.read().decode('utf-8'))

    def poll(self, url=COORD_OLD, **params):
        from urllib.parse import urlencode
        q = urlencode({**nx220_fixture.proof(self.bridge, url), 'url': url, 'bridge_version': VERSION, 'protocol': '0912', **params})
        with urlopen(f'http://127.0.0.1:{self.bridge.port}/api/autopilot/poll?{q}', timeout=5) as resp:
            return json.load(resp)

    def ingest_coord(self, payload, *, url=COORD_OLD, report_id=None, dedup=True):
        text = payload if isinstance(payload, str) else json.dumps(payload)
        body = {'text': text, 'dedup': dedup, 'structured_only': True}
        if url is not None:
            body['conversation_url'] = url
        if report_id is not None:
            body['report_id'] = report_id
        elif url:
            import uuid
            user = uuid.uuid4().hex
            turn = self.post('/api/coordinator/turn', dict(conversation_url=url, user_msg_id=user,
                                                          phase='pending_user'))
            body.update(user_msg_id=user, msg_id='a'+user, completion='copy', witness=turn.get('witness'))
        return self.post('/api/coordinator/ingest', body)

    def add_ready_mission(self, mid='NZ-10', agent='WORKER_GPT_I', state='RESULT_READY'):
        self.store.add_missions(
            [{'id': mid, 'agent': agent, 'scope': 'LOCAL_AND_GIT', 'prompt': f'Synthetic {mid}'}],
            source='coordinator:test',
            auto_approve=True,
        )
        if state:
            self.store.mark_dispatched(mid)
            self.store.record_result(
                mid,
                '' if state == 'UNCERTAIN' else f'Outcome for {mid}',
                state=state,
                error='Uncertain fixture' if state == 'UNCERTAIN' else None,
            )

    def make_deferred_rep(self, mid='NZ-10', rid='REP-nz10', defer_reason='Tab ocupat >180s; păstrat, nu confirmat'):
        self.add_ready_mission(mid)
        version = self.store.get(mid)['updated']
        self.assertTrue(self.ap._queue_report(rid, f'Report for {mid}', [mid], result_versions={mid: version}))
        self.assertTrue(self.ap.defer_pending_report(rid, defer_reason))
        return rid, version

    # ------------------------------------------------------------------
    # F01: Persistent STANDBY
    # ------------------------------------------------------------------
    def test_f01_standby_released_only_by_explicit_valid_transitions(self):
        for idx, status in enumerate(('WAITING_FOR_RESULTS', 'RESUME_EXISTING_WORK', 'NO_NEW_MISSIONS', 'BLOCKED')):
            with self.subTest(status=status):
                self.assertTrue(self.ingest_coord({'missions': [], 'status': 'STANDBY', 'roadmap_complete': False})['ok'])
                self.assertFalse(queue_operational_continuity(self.ap, 1000 + idx * 1000))
                obj = {'missions': [], 'status': status, 'roadmap_complete': False, 'pending_missions': [{'id': f'NZ-W-{idx}'}]}
                self.assertTrue(self.ingest_coord(obj)['ok'])
                receipt = json.loads(self.store.get_setting('coordinator_last_receipt'))
                self.assertNotEqual(receipt.get('control_status'), 'STANDBY')
                self.assertTrue(queue_operational_continuity(self.ap, 1100 + idx * 1000))
                rid = self.ap.pending_report['id']
                self.assertTrue(rid.startswith('SYNC-'))
                self.assertTrue(self.store.claim_send_intent(rid, COORD_OLD))
                self.assertTrue(self.ingest_coord({'missions': [], 'status': 'PAUSE'}, report_id=rid)['ok'])
                self.assertTrue(self.ap.ack_report(rid))
                self.assertTrue(self.ingest_coord({'missions': [], 'status': 'CONTINUE'})['ok'])

    def test_f01_blocker_recovery_after_prior_standby(self):
        content = b'verified transfer payload for F01'
        digest = hashlib.sha256(content).hexdigest()
        self.assertTrue(self.ingest_coord({'missions': [], 'status': 'STANDBY'})['ok'])
        self.assertFalse(queue_operational_continuity(self.ap, 1000))
        blocked = {
            'missions': [],
            'status': 'BLOCKED',
            'blocker': {
                'id': 'BLK-F01',
                'status': 'UNRESOLVED',
                'type': 'ARTIFACT_TRANSFER',
                'filename': 'f01-transfer.zip',
                'bytes': len(content),
                'sha256': digest,
                'automatic_retry': False,
            },
            'next_mission': {'id': 'NZ-NEXT', 'agent': 'OLLAMA_LOCAL', 'scope': 'LOCAL_AND_GIT'},
        }
        self.assertTrue(self.ingest_coord(blocked)['ok'])
        # Unresolved blocker keeps SYNC quiet; once delivered, F01 allows contextual SYNC
        self.assertFalse(queue_operational_continuity(self.ap, 1100))
        art = self.store.artifacts.save_artifact('NZ-SRC', 'f01-transfer.zip', content, artifact_type='zip', recipient='OLLAMA_LOCAL')
        self.store.artifacts.transfer_artifact(art['artifact_id'], self.root / 'ws', 'OLLAMA_LOCAL')
        self.assertTrue(queue_operational_continuity(self.ap, 1200))
        text = self.ap.pending_report['text']
        self.assertIn('BLK-F01', text)
        self.assertIn('NZ-NEXT', text)
        self.assertIn('NZ-SRC', text)
        self.assertIn(art['artifact_id'], text)
        self.assertIn(digest, text)

    def test_f01_standby_preserved_on_empty_ambiguous_unmapped_and_controls(self):
        self.assertTrue(self.ingest_coord({'missions': [], 'status': 'STANDBY'})['ok'])
        # Empty implicit JSON without status
        self.assertTrue(self.ingest_coord({'missions': []})['ok'])
        self.assertFalse(queue_operational_continuity(self.ap, 1000))
        # Unstructured prose
        self.assertTrue(self.ingest_coord('Am primit mesajul, mai așteptăm.')['ok'])
        self.assertFalse(queue_operational_continuity(self.ap, 1200))
        # Contradictory JSON (UNCERTAIN)
        self.assertTrue(self.ingest_coord({'missions': [], 'status': 'CONTINUE', 'roadmap_complete': True})['ok'])
        self.assertFalse(queue_operational_continuity(self.ap, 1400))
        # Unmapped diagnostic call
        self.assertTrue(self.ingest_coord({'missions': [], 'status': 'WAITING_FOR_RESULTS'}, url=None)['diagnostic_only'])
        self.assertFalse(queue_operational_continuity(self.ap, 1600))
        # STOP / PAUSE / ROADMAP_COMPLET preserved
        for terminal in ({'missions': [], 'status': 'PAUSE'}, {'missions': [], 'status': 'STOP'},
                         {'missions': [], 'status': 'ROADMAP_COMPLET', 'roadmap_complete': True}):
            self.assertTrue(self.ingest_coord(terminal)['ok'])
            self.assertFalse(queue_operational_continuity(self.ap, 1800))

    # ------------------------------------------------------------------
    # F02: Progressive retry, channel recovery, restart, concurrency
    # ------------------------------------------------------------------
    def test_f02_progressive_backoff_and_channel_recovery_at_ceiling(self):
        rid, version = self.make_deferred_rep()
        t = float(json.loads(self.store.get_setting('deferred_report:' + rid))['deferred_at'])
        self.ap._coordinator_channel = {'available': False, 'stage': 'WAITING_UI_READY', 'url': COORD_OLD, 'poll_ts': t, 'available_since': 0.0}

        # Verify all 5 progressive backoff stages: 30, 60, 120, 300, 600
        for idx, delay in enumerate(RETRY_BACKOFF_SECONDS):
            # Just before due -> REP-nz10 is NOT retried yet; after attempt #1, active backoff returns False directly
            res_before = queue_operational_continuity(self.ap, t + delay - 1)
            self.assertNotEqual((self.ap.pending_report or {}).get('id'), rid)
            if idx == 0 and res_before and self.ap.pending_report:
                # Initial deferral may emit at most one informational SYNC- while awaiting first 30s retry
                self.assertTrue(self.ap.pending_report['id'].startswith('SYNC-'))
                self.ap.pending_report = None
                self.store.set_setting('pending_report_json', '')
            else:
                self.assertFalse(res_before)
                self.assertIsNone(self.ap.pending_report)
                self.assertIn(f'#{idx + 1}/{len(RETRY_BACKOFF_SECONDS)}', self.ap.status_text)

            t = t + delay
            self.assertTrue(queue_operational_continuity(self.ap, t))
            self.assertEqual(self.ap.pending_report['id'], rid)
            self.assertEqual(self.ap.pending_report['result_versions'], {'NZ-10': version})
            self.assertTrue(self.store.report_held(self.store.get('NZ-10')))

            # Update deferred timestamp synchronously with simulated clock before next deferral
            self.assertTrue(self.ap.defer_pending_report(rid, 'Tab încă ocupat'))
            rec = json.loads(self.store.get_setting('deferred_report:' + rid))
            rec['deferred_at'] = t
            self.store.set_setting('deferred_report:' + rid, json.dumps(rec))

        # At ceiling while channel stays unavailable: REP-nz10 is never retried, and SYNC does not spam
        queue_operational_continuity(self.ap, t + 1000)
        self.assertNotEqual((self.ap.pending_report or {}).get('id'), rid)
        if self.ap.pending_report:
            self.assertTrue(self.ap.pending_report['id'].startswith('SYNC-'))
            self.ap.pending_report = None
            self.store.set_setting('pending_report_json', '')
        events = [row['event'] for row in self.store.list_events(limit=200)]
        self.assertEqual(events.count('REPORT_RETRY_CEILING'), 1)
        self.assertFalse(queue_operational_continuity(self.ap, t + 2000))
        self.assertIn('plafon', self.ap.status_text.lower())

        # Channel becomes verifiably IDLE/available -> recovery retry fires once
        t += 2000
        self.ap._coordinator_channel = {'available': True, 'stage': 'IDLE', 'url': COORD_OLD, 'poll_ts': t, 'available_since': t}
        self.assertTrue(queue_operational_continuity(self.ap, t))
        self.assertEqual(self.ap.pending_report['id'], rid)
        # Same available episode does not spin if deferred without going busy first
        self.assertTrue(self.ap.defer_pending_report(rid, 'Încă o eroare tranzitorie'))
        rec = json.loads(self.store.get_setting('deferred_report:' + rid))
        rec['deferred_at'] = t
        self.store.set_setting('deferred_report:' + rid, json.dumps(rec))
        self.assertFalse(queue_operational_continuity(self.ap, t + 60))

    def test_f02_restart_during_backoff_and_concurrent_retry_and_legacy_marker(self):
        rid, version = self.make_deferred_rep()
        t0 = float(json.loads(self.store.get_setting('deferred_report:' + rid))['deferred_at'])
        # Advance through retry #1 (+30s) and retry #2 (+60s)
        self.assertTrue(queue_operational_continuity(self.ap, t0 + 30))
        self.assertTrue(self.ap.defer_pending_report(rid, 'busy1'))
        rec = json.loads(self.store.get_setting('deferred_report:' + rid))
        rec['deferred_at'] = t0 + 30
        self.store.set_setting('deferred_report:' + rid, json.dumps(rec))

        self.assertTrue(queue_operational_continuity(self.ap, t0 + 90))
        self.assertTrue(self.ap.defer_pending_report(rid, 'busy2'))
        rec = json.loads(self.store.get_setting('deferred_report:' + rid))
        rec['deferred_at'] = t0 + 90
        self.store.set_setting('deferred_report:' + rid, json.dumps(rec))

        # Restart store + autopilot while waiting for #3 (120s)
        self.bridge.stop()
        self.store.close()
        self.store = nx.OrchestratorStore(self.root / 'orch')
        self.addCleanup(self.store.close)
        self.ap = nx.AutopilotController(self.store, background=False)
        self.ap.enabled = True
        self.assertFalse(queue_operational_continuity(self.ap, t0 + 200))  # 110s < 120s

        # Concurrent continuity calls at due time: exactly one restores pending_report
        with ThreadPoolExecutor(max_workers=4) as pool:
            res = list(pool.map(lambda _: queue_operational_continuity(self.ap, t0 + 215), range(4)))
        self.assertEqual(sum(bool(x) for x in res), 1)
        self.assertEqual(self.ap.pending_report['id'], rid)
        self.assertEqual(self.ap.pending_report['result_versions'], {'NZ-10': version})

        # Legacy scalar delivery_retry marker remains compatible and progresses
        self.assertTrue(self.ap.defer_pending_report(rid, 'busy3'))
        rec = json.loads(self.store.get_setting('deferred_report:' + rid))
        rec['deferred_at'] = t0 + 215
        self.store.set_setting('deferred_report:' + rid, json.dumps(rec))
        self.store.set_setting('delivery_retry:' + rid, str(t0 + 215))
        self.assertFalse(queue_operational_continuity(self.ap, t0 + 270))  # < 60s
        self.assertTrue(queue_operational_continuity(self.ap, t0 + 280))   # >= 60s
        self.assertEqual(self.ap.pending_report['id'], rid)

    def test_f02_proof_blockers_and_invalid_states_never_retry(self):
        # Verify each blocker independently without false positives
        for case in ('intent', 'observed', 'origin', 'saved_reply', 'dismissed',
                     'historical', 'archived_rep', 'retired', 'stale_version', 'ambiguous_reason'):
            with self.subTest(case=case):
                mid = f'NZ-B-{case}'
                rid = f'REP-B-{case}'
                reason = 'RECOVERY_PENDING: răspuns incert' if case == 'ambiguous_reason' else 'Tab ocupat'
                r_id, ver = self.make_deferred_rep(mid=mid, rid=rid, defer_reason=reason)
                t0 = float(json.loads(self.store.get_setting('deferred_report:' + rid))['deferred_at'])
                if case == 'intent':
                    self.store.set_setting('delivery_intent:' + rid, '1')
                elif case == 'observed':
                    self.store.set_setting('delivery_observed:' + rid, '{"stage":"PROMPT_OBSERVED"}')
                elif case == 'origin':
                    self.store.set_setting('delivery_origin:' + rid, COORD_OLD)
                elif case == 'saved_reply':
                    self.store.set_setting('deferred_reply:' + rid + ':abc', '{"missions":[]}')
                elif case == 'dismissed':
                    self.store.set_setting('dismissed_deferred_reply:' + rid + ':abc', '{"missions":[]}')
                elif case == 'historical':
                    self.store.set_setting('historical_reply:' + rid + ':abc', 'msg-1')
                elif case == 'archived_rep':
                    self.store.set_setting('coordinator_report_archive:' + rid, '{"status":"ARCHIVED"}')
                elif case == 'retired':
                    self.store.set_setting('coordinator_disposition:' + mid, '{"status":"WITHDRAWN"}')
                elif case == 'stale_version':
                    with self.store.db:
                        self.store.db.execute('UPDATE missions SET updated=? WHERE id=?', (ver + 5, mid))
                queue_operational_continuity(self.ap, t0 + 1000)
                self.assertNotEqual((self.ap.pending_report or {}).get('id'), rid)
                if self.ap.pending_report:
                    with self.ap._lock:
                        self.ap.pending_report = None
                    self.store.set_setting('pending_report_json', '')
                # Direct restore call must also refuse inside BEGIN IMMEDIATE
                old = json.loads(self.store.get_setting('deferred_report:' + rid))
                self.assertFalse(restore_unsent_report(self.store, dict(old, ts=t0 + 1000), old, 'delivery_retry:' + rid, '{}'))
                # Clean deferred_report row before next subtest
                with self.store.db:
                    self.store.db.execute('DELETE FROM settings WHERE key=?', ('deferred_report:' + rid,))
                    self.store.db.execute('UPDATE missions SET state="REPORTED" WHERE id=?', (mid,))
                    self.store.db.execute('DELETE FROM settings WHERE key=?', ('report_hold:' + mid,))

    # ------------------------------------------------------------------
    # F03: WAIT_FOR_REPORT + Coordinator chat limit rotation + release
    # ------------------------------------------------------------------
    def test_f03_wait_for_report_blocks_rotation_without_eligible_rep(self):
        self.assertTrue(self.ingest_coord({'operational_directives': ['WAIT_FOR_REPORT']})['ok'])
        self.assertTrue(quiet(self.store))

        # 1) Empty pending_report
        p = self.poll(COORD_OLD, chat_limit=1)
        self.assertTrue(p['coordinator_quiet'])
        self.assertNotEqual(p['action'], 'rotation_pending')
        self.assertFalse(self.post('/api/chat/limit_reached', {
            'role': 'COORDONATOR', 'conversation_url': COORD_OLD,
            'bridge_version': VERSION, 'limit': 'MAX_CONVERSATION_LENGTH',
        })['ok'])

        # 2) Non-REP pending reports (SYNC / OPMSG) must never unlock rotation under quiet
        for rid in ('SYNC-blocked', 'OPMSG-blocked'):
            self.store.set_setting('pending_report_json', json.dumps({'id': rid, 'text': 'Notice', 'mission_ids': []}))
            self.ap.pending_report = {'id': rid, 'text': 'Notice', 'mission_ids': []}
            p = self.poll(COORD_OLD, chat_limit=1)
            self.assertTrue(p['coordinator_quiet'])
            self.assertNotEqual(p['action'], 'rotation_pending')
            self.assertFalse(self.post('/api/chat/limit_reached', {
                'role': 'COORDONATOR', 'conversation_url': COORD_OLD,
                'bridge_version': VERSION, 'limit': 'MAX_CONVERSATION_LENGTH',
            })['ok'])

        # 3) Qualifying REP that already claimed delivery_intent must NOT rotate
        self.add_ready_mission('NZ-12')
        ver = self.store.get('NZ-12')['updated']
        rep = {'id': 'REP-already-sent', 'text': 'Done NZ-12', 'mission_ids': ['NZ-12'], 'result_versions': {'NZ-12': ver}}
        self.ap.pending_report = rep
        self.store.set_setting('delivery_intent:REP-already-sent', '1')
        p = self.poll(COORD_OLD, chat_limit=1)
        self.assertTrue(p['coordinator_quiet'])
        self.assertNotEqual(p['action'], 'rotation_pending')

    def test_f03_wait_for_report_allows_rotation_for_eligible_rep_delivers_and_releases(self):
        # 1. Coordinator enables WAIT_FOR_REPORT
        self.assertTrue(self.ingest_coord({'operational_directives': ['WAIT_FOR_REPORT']})['ok'])
        self.assertTrue(quiet(self.store))

        # 2. Worker finishes -> step_once queues qualifying REP-
        self.add_ready_mission('NZ-20')
        self.ap.step_once()
        rep = self.ap.pending_report
        self.assertIsNotNone(rep)
        rid = rep['id']
        self.assertTrue(rid.startswith('REP-'))

        # 3. Coordinator chat hits limit before REP- is delivered: rotation IS authorized!
        p_limit = self.poll(COORD_OLD, chat_limit=1)
        self.assertFalse(p_limit['coordinator_quiet'])
        self.assertEqual(p_limit['action'], 'rotation_pending')

        rot = self.post('/api/chat/limit_reached', {
            'role': 'COORDONATOR', 'conversation_url': COORD_OLD,
            'bridge_version': VERSION, 'limit': 'MAX_CONVERSATION_LENGTH',
        })['rotation']
        self.assertTrue(self.post('/api/chat/rotation_context', {
            **rot, 'protocol': 2, 'binding': rot['rotation_id'], 'page_url': COORD_OLD, 'stage': 'open_authority',
        })['allowed'])
        self.assertTrue(self.post('/api/chat/rotation_context', {
            **rot, 'protocol': 2, 'binding': rot['rotation_id'], 'page_url': rot['project_url'], 'stage': 'prepared',
        })['allowed'])
        armed = self.post('/api/chat/rotation_intent', {
            **rot, 'protocol': 2, 'binding': rot['rotation_id'], 'page_url': rot['project_url'],
            'stage': 'arm', 'action_id': rot['rotation_id'],
        })
        self.assertTrue(armed['granted'])
        self.assertTrue(self.post('/api/chat/rotation_context', {
            **rot, 'protocol': 2, 'binding': rot['rotation_id'], 'page_url': COORD_NEW,
            'stage': 'submitted', 'user_msg_id': 'U-ROT', 'prompt': armed['prompt'],
        })['sent'])
        self.assertTrue(self.post('/api/chat/rotate_new', {
            **rot, 'protocol': 2, 'binding': rot['rotation_id'], 'new_url': COORD_NEW,
            'user_msg_id': 'U-ROT', 'msg_id': 'A-ROT', 'reply': armed['ack'], 'prompt': armed['prompt'],
        })['ok'])
        self.assertEqual(self.desk.mapping()['COORDONATOR'], COORD_NEW)

        # 4. New Coordinator conversation receives single send_report for exact same REP-
        self.assertEqual(self.poll(COORD_OLD)['role'], None)
        p_new = self.poll(COORD_NEW)
        self.assertEqual(p_new['action'], 'send_report')
        self.assertEqual(p_new['report_id'], rid)
        self.assertTrue(quiet(self.store))

        # 5. Claim single send_intent on COORD_NEW, ingest reply, ack -> WAIT_FOR_REPORT releases!
        self.assertTrue(self.post('/api/autopilot/send_intent', {
            'delivery_id': rid, 'mission_id': rid, 'conversation_url': COORD_NEW,
        })['granted'])
        reply_obj = {
            'status': 'CONTINUE',
            'missions': [{'id': 'NZ-21', 'agent': 'WORKER_GPT_I', 'scope': 'LOCAL_AND_GIT', 'prompt': 'Continue NZ-21'}],
        }
        self.assertTrue(self.ingest_coord(reply_obj, url=COORD_NEW, report_id=rid)['ok'])
        self.assertTrue(self.post('/api/autopilot/report_ack', {'report_id': rid, 'require_saved_reply': True})['ok'])
        self.assertFalse(quiet(self.store))
        self.assertEqual(read(self.store, KEY)['state'], 'SATISFIED')
        self.assertEqual(self.store.get('NZ-20')['state'], 'REPORTED')
        self.assertEqual(self.store.get('NZ-21')['state'], 'APPROVED')

        # 6. Subsequent work continues normally on COORD_NEW / WORKER_GPT_I
        self.assertEqual(self.poll(WORKER_URL)['mission_id'], 'NZ-21')

    def test_f03_bridge_content_js_handles_limit_under_coordinator_quiet(self):
        node = shutil.which('node')
        if not node:
            self.skipTest('Needs Node.js 18+')
        js = Path(__file__).with_name('browser_bridge') / 'content.js'
        script = r"""
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const {url, coordinatorQuiet, jsPath} = JSON.parse(fs.readFileSync(0, "utf8"));
(async () => {
  let poll, openedRotation = 0, watched = 0;
  const storageMap = new Map();
  const storage = {getItem: k => storageMap.get(k) ?? null, setItem: (k,v) => storageMap.set(k,v), removeItem: k => storageMap.delete(k)};
  const banner = {
    role: null, innerText: "Ai atins lungimea maximă permisă pentru această conversație",
    getBoundingClientRect: () => ({width: 120, height: 24}),
    closest: () => null, querySelector: () => null
  };
  const doc = {
    body: {appendChild(){}}, createElement: () => ({style:{}, children:[], appendChild(c){this.children.push(c);}, addEventListener(){}}),
    addEventListener(){}, getElementById(){return null;},
    querySelector: () => null,
    querySelectorAll(sel) {
      if (sel.includes('[role="alert"]')) return [banner];
      if (sel.includes("assistant")) { watched++; return []; }
      return [];
    }
  };
  const fetchJson = async (u) => {
    const p = new URL(u).pathname;
    if (p === "/api/autopilot/poll") {
      return {ok:true, autopilot:true, role:"COORDONATOR", action: coordinatorQuiet ? "idle" : "rotation_pending", coordinator_quiet: coordinatorQuiet};
    }
    if (p === "/api/chat/limit_reached") {
      return {ok:true, rotation:{rotation_id:"ROT-1", old_url:url, role:"COORDONATOR", project_url:"https://chatgpt.com/g/g-p-" + "a".repeat(32) + "-nazera/project"}};
    }
    throw Error("Unexpected fetch: " + p);
  };
  const chrome = {
    runtime: {
      lastError: null,
      sendMessage(msg, cb) {
        if (msg.type === "NEXUS_FETCH") {
          fetchJson(msg.url).then(res => cb && cb({ok: true, text: JSON.stringify(res)}));
          return;
        }
        if (msg.type === "NEXUS_ROTATION_OPEN") openedRotation++;
        const resp = {ok:true, rotation:null};
        if (cb) cb(resp);
        return Promise.resolve(resp);
      }
    }
  };
  const env = {
    document: doc,
    window: {addEventListener(){}, getComputedStyle: () => ({display: "block", visibility: "visible"})},
    getComputedStyle: () => ({display: "block", visibility: "visible"}),
    location: new URL(url), chrome,
    localStorage: storage, sessionStorage: storage, performance: {now: () => 1000},
    setTimeout(fn) { if (fn && fn.name === "createBar") fn(); return 1; }, clearTimeout(){},
    setInterval(fn) { if (fn && fn.name === "pollLoop") poll = fn; },
    fetch: async (u) => ({ok:true, json: async () => await fetchJson(u)})
  };
  vm.runInNewContext(fs.readFileSync(jsPath, "utf8"), env);
  await poll();
  if (coordinatorQuiet) assert.equal(openedRotation, 0);
  else assert.equal(openedRotation, 1);
})().catch(e => { console.error(e); process.exitCode = 1; });
"""
        for quiet_flag in (True, False):
            with self.subTest(coordinator_quiet=quiet_flag):
                res = subprocess.run(
                    [node, '-e', script],
                    input=json.dumps({'url': COORD_OLD, 'coordinatorQuiet': quiet_flag, 'jsPath': str(js)}),
                    text=True, capture_output=True, timeout=15,
                )
                self.assertEqual(res.returncode, 0, res.stderr)

    # ------------------------------------------------------------------
    # Combined NX-209 late reply + UNCERTAIN non-redispatch
    # ------------------------------------------------------------------
    def test_nx209_late_reply_and_uncertain_never_redispatched(self):
        self.assertTrue(self.ingest_coord({'operational_directives': ['WAIT_FOR_REPORT']})['ok'])
        self.add_ready_mission('NZ-UNC', state='UNCERTAIN')
        self.add_ready_mission('NZ-DONE', state='RESULT_READY')
        # Queue a combined deferred REP- carrying both UNCERTAIN and RESULT_READY
        rid = 'REP-combined'
        versions = {'NZ-UNC': self.store.get('NZ-UNC')['updated'], 'NZ-DONE': self.store.get('NZ-DONE')['updated']}
        self.assertTrue(self.ap._queue_report(rid, 'Combined NZ-UNC and NZ-DONE report', ['NZ-UNC', 'NZ-DONE'], result_versions=versions))
        rep = self.ap.pending_report
        self.assertEqual(set(rep['mission_ids']), {'NZ-UNC', 'NZ-DONE'})
        self.assertTrue(self.store.claim_send_intent(rid, COORD_OLD, report=rep))
        self.assertTrue(self.ap.defer_pending_report(rid, 'Timeout tardiv'))

        late_reply = json.dumps({
            'status': 'CONTINUE',
            'ack': {'report_id': rid, 'mission_id': 'NZ-DONE', 'status': 'RECEIVED'},
            'missions': [{'id': 'NZ-FOLLOW', 'agent': 'WORKER_GPT_I', 'scope': 'LOCAL_AND_GIT', 'prompt': 'Follow up cleanly'}],
        })
        digest = hashlib.sha256(late_reply.encode('utf-8')).hexdigest()
        res = self.post('/api/coordinator/ingest', {
            'report_id': rid, 'source_delivery': rid, 'historical': True, 'prompt': rep['text'],
            'msg_id': 'assistant-late-1', 'prev_msg_id': 'assistant-0',
            'text': late_reply, 'structured_only': True, 'conversation_url': COORD_OLD,
        })
        self.assertTrue(res['ok'])
        self.assertTrue(res['reconciled'])
        self.assertFalse(quiet(self.store))
        self.assertEqual(self.store.get('NZ-DONE')['state'], 'REPORTED')
        self.assertEqual(self.store.get('NZ-UNC')['state'], 'UNCERTAIN')
        self.assertEqual(self.store.get('NZ-UNC')['attempts'], 1)
        self.assertEqual(self.store.get('NZ-FOLLOW')['state'], 'APPROVED')
        self.assertEqual(self.poll(WORKER_URL)['mission_id'], 'NZ-FOLLOW')
        self.assertEqual(self.store.get('NZ-UNC')['attempts'], 1)
        self.assertEqual(self.store.get_setting('report_reply:' + rid), digest)

    def test_f02_ceiling_suppresses_stale_sync_retry_until_channel_recovers(self):
        from unittest import mock
        t0 = 1_900_000_000.0
        self.add_ready_mission('NZ-CEIL-SYNC')
        with mock.patch('time.time', return_value=t0):
            self.ap.step_once()
        rep = self.ap.pending_report
        rid = rep['id']

        self.poll(COORD_OLD, observe='1', stage='WAITING_UI_READY')
        with mock.patch('time.time', return_value=t0 + 2):
            self.assertTrue(self.post('/api/autopilot/report_defer', {
                'report_id': rid, 'conversation_url': COORD_OLD, 'reason': 'Tab ocupat initial',
            })['ok'])
        # Initial deferral (cnt=0) allows one SYNC- notice; simulate busy deferral of that SYNC- too
        with mock.patch('time.time', return_value=t0 + 3):
            queue_operational_continuity(self.ap, now=t0 + 3)
        if self.ap.pending_report and self.ap.pending_report['id'].startswith('SYNC-'):
            sync_id = self.ap.pending_report['id']
            with mock.patch('time.time', return_value=t0 + 4):
                self.assertTrue(self.post('/api/autopilot/report_defer', {
                    'report_id': sync_id, 'conversation_url': COORD_OLD, 'reason': 'Tab ocupat sync',
                })['ok'])

        now = t0 + 2
        for delay in RETRY_BACKOFF_SECONDS:
            now += delay
            with mock.patch('time.time', return_value=now):
                self.poll(COORD_OLD, observe='1', stage='WAITING_UI_READY')
                self.assertTrue(queue_operational_continuity(self.ap, now=now))
                self.assertEqual(self.ap.pending_report['id'], rid)
                now += 1
            with mock.patch('time.time', return_value=now):
                self.assertTrue(self.post('/api/autopilot/report_defer', {
                    'report_id': rid, 'conversation_url': COORD_OLD, 'reason': 'Tab ocupat backoff',
                })['ok'])

        # At ceiling (>120s after initial SYNC-) while channel remains busy: SYNC- must NOT hijack pending_report
        now += 200
        with mock.patch('time.time', return_value=now):
            self.poll(COORD_OLD, observe='1', stage='WAITING_UI_READY')
            queue_operational_continuity(self.ap, now=now)
            self.assertIsNone(self.ap.pending_report)

        # Channel becomes available -> REP- itself recovers immediately
        now += 35
        with mock.patch('time.time', return_value=now):
            self.poll(COORD_OLD, observe='0', stage='IDLE')
            self.assertTrue(queue_operational_continuity(self.ap, now=now))
            self.assertEqual(self.ap.pending_report['id'], rid)

    # ------------------------------------------------------------------
    # Browser Bridge Composer Rich-URL Pill + Post-Click Submission Tests
    # ------------------------------------------------------------------
    def test_bridge_composer_rich_url_pills_and_toolbar_buttons(self):
        node = shutil.which('node')
        self.assertIsNotNone(node, 'Node.js runtime required')
        js = Path(__file__).resolve().parent / 'browser_bridge' / 'content.js'
        script = r"""
"use strict";
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const {jsPath} = JSON.parse(fs.readFileSync(0, "utf8"));
const src = fs.readFileSync(jsPath, "utf8");
const hooks = src.replace(
  "  setTimeout(createBar, 1500);",
  "  guardEpoch='a'.repeat(64); globalThis.testHooks = { isComposerSendButton, findComposerSendButton, composerDraftMatches, sendGuardDiagnostic };"
);
assert.notEqual(hooks, src);

function el(tag, attrs = {}, text = "", children = []) {
  const n = {
    tagName: tag,
    nodeType: 1,
    innerText: text,
    textContent: text,
    childNodes: children,
    parentElement: null,
    getAttribute: k => (k in attrs ? attrs[k] : null),
    getClientRects: () => [{}],
    closest: () => null,
    matches: () => false,
    querySelector: () => null,
    querySelectorAll: (sel) => sel === "button" ? children.filter(c => c.tagName === "BUTTON") : [],
  };
  for (const c of children) if (c && typeof c === "object") c.parentElement = n;
  return n;
}
const txt = (v) => ({ nodeType: 3, nodeValue: v, textContent: v });

let currentComposer = null;
const doc = {
  querySelector: (sel) => sel === "#prompt-textarea" ? currentComposer : null,
  querySelectorAll: () => [],
};
const ctx = { document: doc, getComputedStyle: () => ({ display: "block", visibility: "visible" }) };
vm.runInNewContext(hooks, ctx);
const h = ctx.testHooks;

// 1. Rich GitHub URL pill inside ProseMirror (with SVG icon, ZWSP/WJ, and inline-flex layout breaks in innerText)
const expected = [
  "Raport NEXUS către COORDONATOR:",
  "- HEAD: `8c3ff4aa1ddfb8f73ca6b10015670cd930f0924b`",
  "Raportul a fost publicat pe [Issue #160](https://github.com/IoanNatanael/nazera/issues/160#issuecomment-7876843613), iar readback-ul confirmă.",
  "",
  "[NEXUS delivery: REP-57ea234c68504491becb7ae118d953f7]"
].join("\n");

const pillInnerText = [
  "Raport NEXUS către COORDONATOR:",
  "- HEAD: `8c3ff4aa1ddfb8f73ca6b10015670cd930f0924b`",
  "Raportul a fost publicat pe [Issue #160](\n\u200Bhttps://github.com/IoanNatanael/nazera/issues/160#issuecomment-7876843613\u2060\n), iar readback-ul confirmă.",
  "",
  "[NEXUS delivery: REP-57ea234c68504491becb7ae118d953f7]"
].join("\n");

const svgIcon = el("SVG", {}, "GitHub", [el("TITLE", {}, "GitHub")]);
const linkChip = el("A", { href: "https://github.com/IoanNatanael/nazera/issues/160#issuecomment-7876843613" }, "nazera#160", [svgIcon, txt("nazera#160")]);
const p1 = el("P", {}, "", [txt("Raport NEXUS către COORDONATOR:")]);
const p2 = el("P", {}, "", [txt("- HEAD: `8c3ff4aa1ddfb8f73ca6b10015670cd930f0924b`")]);
const p3 = el("P", {}, "", [txt("Raportul a fost publicat pe [Issue #160]("), linkChip, txt("), iar readback-ul confirmă.")]);
const p4 = el("P", {}, "", [txt("[NEXUS delivery: REP-57ea234c68504491becb7ae118d953f7]")]);

currentComposer = el("DIV", { contenteditable: "true" }, pillInnerText, []);
assert.equal(h.sendGuardDiagnostic(expected).code, "SEND_GUARDS_OK");
assert.equal(h.sendGuardDiagnostic(expected).sameText, true);

// Shortened href-backed connector pill also matches exact expected prompt
currentComposer = el("DIV", { contenteditable: "true" }, "shortened innerText", [p1, p2, p3, p4]);
assert.equal(h.sendGuardDiagnostic(expected).code, "SEND_GUARDS_OK");

// Operator / altered draft MUST still fail closed with SEND_DRAFT_MISMATCH
currentComposer = el("DIV", { contenteditable: "true" }, "Draft scris de operator", [el("P", {}, "", [txt("Draft scris de operator")])]);
assert.equal(h.sendGuardDiagnostic(expected).code, "SEND_DRAFT_MISMATCH");
assert.equal(h.sendGuardDiagnostic(expected).sameText, false);

// 2. Composer toolbar with +, Extinde, Instant, Dictate, and real submit arrow
const plusBtn = el("BUTTON", { type: "button", "aria-label": "Adaugă fișiere și mai multe", "aria-haspopup": "menu" });
const expandBtn = el("BUTTON", { type: "button", "aria-label": "Extinde" });
const instantBtn = el("BUTTON", { type: "button", "aria-label": "Instant", "aria-haspopup": "menu" }, "Instant");
const micBtn = el("BUTTON", { type: "button", "aria-label": "Dictează", "data-dictation-button": "true" });
const submitBtn = el("BUTTON", { type: "button", id: "composer-submit-button", "aria-label": "Trimiteți promptul" });
for (const b of [plusBtn, expandBtn, instantBtn, micBtn]) {
  assert.equal(h.isComposerSendButton(b), false);
}
assert.equal(h.isComposerSendButton(submitBtn), true);
const wrapper = el("DIV", {}, "", [currentComposer, plusBtn, expandBtn, instantBtn, micBtn, submitBtn]);
assert.equal(h.findComposerSendButton(currentComposer).btn, submitBtn);
"""
        res = subprocess.run(
            [node, '-e', script],
            input=json.dumps({'jsPath': str(js)}),
            text=True, capture_output=True, timeout=15,
        )
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_bridge_composer_post_click_submission_and_preclick_fence(self):
        node = shutil.which('node')
        self.assertIsNotNone(node, 'Node.js runtime required')
        js = Path(__file__).resolve().parent / 'browser_bridge' / 'content.js'
        script = r"""
"use strict";
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const {jsPath} = JSON.parse(fs.readFileSync(0, "utf8"));
const src = fs.readFileSync(jsPath, "utf8");
const hooks = src.replace(
  "  setTimeout(createBar, 1500);",
  "  guardEpoch='a'.repeat(64); globalThis.testHooks = { sendAndWaitForReply, clickSendButton };"
);
assert.notEqual(hooks, src);

function runScenario(mode) {
  let now = 1000;
  let intentCalls = 0;
  let clickCalls = 0;
  let requestSubmitCalls = 0;
  let enterKeyCalls = 0;
  const turns = [];
  const store = new Map();

  const copyBtn = {
    disabled: false, hidden: false,
    getAttribute: k => k === "data-testid" ? "copy-turn-action-button" : null,
    getClientRects: () => [{}],
    closest: () => null,
  };

  function makeTurn(role, id, text) {
    const t = {
      innerText: text, textContent: text, hidden: false,
      getAttribute: k => k === "data-message-author-role" ? role : k === "data-message-id" ? id : null,
      getClientRects: () => [{}],
      querySelector: () => null,
      querySelectorAll: sel => (role === "assistant" && sel.includes("copy-turn")) ? [copyBtn] : [],
      closest: () => null,
      matches: () => false,
    };
    return t;
  }

  function submitDraft() {
    const sentText = composer.value;
    composer.value = "";
    turns.push(makeTurn("user", "u-1", sentText));
    turns.push(makeTurn("assistant", "a-1", '{"status":"CONTINUE","missions":[]}'));
  }

  const sendBtn = {
    tagName: "BUTTON",
    isConnected: true,
    hidden: false,
    disabled: mode === "disabled_preclick",
    getAttribute: k => k === "data-testid" ? "send-button" : null,
    getClientRects: () => [{}],
    closest: () => null,
    focus() {},
    dispatchEvent() {},
    click() {
      clickCalls++;
      if (mode === "click_ok") submitDraft();
    },
  };

  let noButton = false;
  const form = {
    tagName: "FORM",
    isConnected: true,
    contains: () => true,
    querySelectorAll: sel => (sel === "button" && !noButton) ? [sendBtn] : [],
    requestSubmit() {
      requestSubmitCalls++;
      if (mode === "form_only_submit") submitDraft();
    },
  };
  if (mode === "form_only_submit") noButton = true;

  class Textarea {
    constructor() { this.tagName = "TEXTAREA"; this.value = ""; this.hidden = false; }
    getAttribute() { return null; }
    getClientRects() { return [{}]; }
    closest(sel) { return sel === "form" ? form : null; }
    focus() {}
    dispatchEvent(ev) {
      if (ev && ev.type === "keydown" && ev.key === "Enter") {
        enterKeyCalls++;
        if (mode === "fallback_enter") submitDraft();
      }
    }
  }
  const composer = new Textarea();

  const doc = {
    querySelector: sel => sel === "#prompt-textarea" ? composer : null,
    querySelectorAll: sel => {
      if (sel.includes("model-switcher-dropdown-button") || sel.startsWith('[data-testid="reasoning-effort"]'))
        return [{tagName:"BUTTON",getAttribute:k=>({"aria-pressed":"true","aria-controls":"prompt-textarea"})[k],innerText:sel.includes("reasoning-effort")?"Instant":"Instant"}];
      if (sel === '[data-message-author-role="user"]') return turns.filter(t => t.getAttribute("data-message-author-role") === "user");
      if (sel.includes("data-message-author-role")) return turns;
      return [];
    },
  };
  const session = {
    getItem: k => store.get(k) ?? null,
    setItem: (k, v) => store.set(k, String(v)),
    removeItem: k => store.delete(k),
  };
  const ctx = {
    document: doc,
    window: { HTMLTextAreaElement: Textarea, getSelection: () => ({ removeAllRanges(){}, addRange(){} }) },
    Event: class { constructor(type, opts) { this.type = type; Object.assign(this, opts); } },
    KeyboardEvent: class { constructor(type, opts) { this.type = type; Object.assign(this, opts); } },
    location: { href: "https://chatgpt.com/c/coord", pathname: "/c/coord" },
    sessionStorage: session,
    getComputedStyle: () => ({ display: "block", visibility: "visible" }),
    performance: { now: () => now },
    Date: { now: () => now },
    console: { warn() {} },
    setTimeout: (fn, ms) => { now += Number(ms || 0); Promise.resolve().then(fn); return 1; },
    clearTimeout() {},
    fetch: async (url) => {
      if (url.endsWith("/api/autopilot/send_intent")) {
        intentCalls++;
        return { json: async () => ({ ok: true, granted: true, guard:{allowed:true,version:"0.9.23.0",caps:"r1.atomic.instant.control",epoch:"a".repeat(64)} }) };
      }
      if (url.includes("/api/autopilot/poll?")) {
        return { json: async () => ({ ok: true }) };
      }
      throw Error("Unexpected fetch: " + url);
    },
  };
  vm.runInNewContext(hooks, ctx);
  return { h: ctx.testHooks, composer, session, counts: () => ({ intentCalls, clickCalls, requestSubmitCalls, enterKeyCalls }) };
}

(async () => {
  // A. Disabled Send button before click -> ZERO send_intent burned, composer cleaned
  {
    const s = runScenario("disabled_preclick");
    await assert.rejects(
      s.h.sendAndWaitForReply("Raport test", {}, [], "REP-A", "REP-A", false),
      /PRE_SEND_BUSY: SEND_BUTTON_NOT_CONFIRMED/
    );
    assert.deepEqual(s.counts(), { intentCalls: 0, clickCalls: 0, requestSubmitCalls: 0, enterKeyCalls: 0 });
    assert.equal(s.composer.value, "");
    assert.equal(s.session.getItem("nexus_sent:/c/coord:REP-A"), null);
  }

  // B. Slow click response with no DOM effect for 2500ms must NOT fire requestSubmit/Enter (at most 1 click!)
  {
    const s = runScenario("slow_noop");
    await assert.rejects(
      s.h.sendAndWaitForReply("Raport cu link [Issue #160](https://github.com/IoanNatanael/nazera/issues/160)", {}, [], "REP-B", "REP-B", false),
      /RECOVERY_PENDING/
    );
    assert.deepEqual(s.counts(), { intentCalls: 1, clickCalls: 1, requestSubmitCalls: 0, enterKeyCalls: 0 });
    assert.equal(s.session.getItem("nexus_sent:/c/coord:REP-B"), "1");
  }

  // C. Form-only submit (when chosen BEFORE any click) invokes requestSubmit exactly once cleanly
  {
    const s = runScenario("form_only_submit");
    const res = await s.h.sendAndWaitForReply("Raport form submit", {}, [], "REP-C", "REP-C", false);
    assert.equal(res.uncertain, false);
    assert.deepEqual(s.counts(), { intentCalls: 1, clickCalls: 0, requestSubmitCalls: 1, enterKeyCalls: 0 });
    assert.equal(s.composer.value, "");
  }

  // D. Single click that immediately succeeds confirms once cleanly
  {
    const s = runScenario("click_ok");
    const res = await s.h.sendAndWaitForReply("Raport ok", {}, [], "REP-D", "REP-D", false);
    assert.equal(res.uncertain, false);
    assert.equal(res.text, '{"status":"CONTINUE","missions":[]}');
    assert.deepEqual(s.counts(), { intentCalls: 1, clickCalls: 1, requestSubmitCalls: 0, enterKeyCalls: 0 });
    assert.equal(s.composer.value, "");
  }
})().catch(e => { console.error(e); process.exitCode = 1; });
"""
        res = subprocess.run(
            [node, '-e', script],
            input=json.dumps({'jsPath': str(js)}),
            text=True, capture_output=True, timeout=20,
        )
        self.assertEqual(res.returncode, 0, res.stderr)


if __name__ == '__main__':
    unittest.main()
