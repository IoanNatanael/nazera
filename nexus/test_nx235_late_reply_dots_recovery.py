"""Regression suite for NX-235: /dots/ capture, partial JSON guard, late-reply promotion & single SYNC recovery."""
import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from nexus_conversations import Desk
from nexus_continuity_supervisor import queue_operational_continuity
from nexus_github_missions import poll_github_missions
import nexus_orchestrator as nx
import nx220_fixture

CONTENT_JS = Path(__file__).resolve().parent / 'browser_bridge' / 'content.js'


def _run_node(script: str, payload: dict) -> dict:
    node = shutil.which('node')
    if not node:
        raise unittest.SkipTest('Node.js runtime required')
    proc = subprocess.run(
        [node, '-e', script],
        input=json.dumps({**payload, 'jsPath': str(CONTENT_JS)}),
        text=True,
        encoding='utf-8',
        capture_output=True,
        timeout=20,
    )
    if proc.returncode != 0:
        raise AssertionError(f'Node failed ({proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}')
    return json.loads(proc.stdout)


class LateReplyDotsRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.store = nx.OrchestratorStore(self.root / 'orch')
        self.addCleanup(self.store.close)
        # Keep unit tests offline by default; GitHub tests re-enable explicitly with fetch_fn.
        self.store.set_setting('github_missions_enabled', '0')
        self.desk = Desk(self.root / 'desk')
        self.addCleanup(self.desk.close)
        self.coord_url = 'https://chatgpt.com/dots/4b1be39057652ac25e3ec3d3858db120020c29ab6f11ca536655d1bf6694be5d~6b10ca448fa0819f8c53db8acf49df71'
        self.desk.register('COORDONATOR', self.coord_url)
        self.ap = nx.AutopilotController(self.store, background=False)
        self.ap.enabled = True
        self.bridge = nx.LocalBridgeServer(self.store, desk=self.desk, autopilot=self.ap, port=0)
        self.bridge.start()
        self.addCleanup(self.bridge.stop)

    def _poll(self, url=None, **kw):
        from urllib.parse import urlencode
        from urllib.request import urlopen
        u = url or self.coord_url
        q = urlencode({**nx220_fixture.proof(self.bridge, u), 'url': u, 'bridge_version': '0.9.23.0', 'protocol': '0912', **kw})
        with urlopen(f'http://127.0.0.1:{self.bridge.port}/api/autopilot/poll?{q}', timeout=5) as r:
            return json.load(r)

    def _post(self, path, body):
        from urllib.error import HTTPError
        from urllib.request import Request, urlopen
        body = dict(body)
        nx220_fixture.attach(self.bridge, path, body)
        req = Request(f'http://127.0.0.1:{self.bridge.port}{path}', data=json.dumps(body).encode('utf-8'),
                      headers={'Content-Type': 'application/json'})
        try:
            resp = urlopen(req, timeout=5)
        except HTTPError as exc:
            resp = exc
        with resp:
            return json.load(resp)

    def _make_deferred_report(self, mid='NZ-230'):
        self.store.add_missions([{'id': mid, 'agent': 'CODEX_1', 'scope': 'LOCAL_AND_GIT', 'prompt': f'Task {mid}'}],
                                source='coordinator:test', auto_approve=True)
        self.store.mark_dispatched(mid)
        self.store.record_result(mid, f'Done {mid}')
        self.ap.step_once()
        rep = dict(self.ap.pending_report)
        permit = self._post('/api/autopilot/send_intent',
                            {'delivery_id': rep['id'], 'mission_id': rep['id'], 'conversation_url': self.coord_url})
        self.assertTrue(permit['granted'])
        self.assertTrue(self.ap.defer_pending_report(rep['id'], 'timeout'))
        return rep

    def test_01_content_js_dots_busy_partial_json_and_clipped_pre_extraction(self):
        script = r"""
"use strict";
const fs = require("node:fs");
const vm = require("node:vm");
const { jsPath, coordUrl } = JSON.parse(fs.readFileSync(0, "utf8"));
const src = fs.readFileSync(jsPath, "utf8").replace(
  "  setTimeout(createBar, 1500);",
  "  globalThis.testHooks = { looksLikePartialJson, isDotBusy, isReconnectingOrReasoning, completionEvidence, extractMessageText };"
);

let dotBusyEl = null;
function makeEl(tag, attrs = {}, inner = "", text = null, children = []) {
  const n = {
    tagName: tag.toUpperCase(),
    nodeType: 1,
    innerText: inner,
    textContent: text === null ? inner : text,
    style: {},
    children,
    classList: { contains: (c) => String(attrs.class || "").split(/\s+/).includes(c) },
    getAttribute: (k) => (Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null),
    closest: () => null,
    querySelector: (sel) => {
      if (sel === '[data-markdown-text-style="assistant-message"]') return children.find(c => c.getAttribute("data-markdown-text-style") === "assistant-message") || null;
      return null;
    },
    querySelectorAll: (sel) => {
      if (sel.includes("animate-pulse")) return dotBusyEl ? [dotBusyEl] : [];
      if (sel === '[data-markdown-text-style="assistant-message"]') return children.filter(c => c.getAttribute("data-markdown-text-style") === "assistant-message");
      return [];
    },
  };
  return n;
}

const composer = makeEl("div", { id: "prompt-textarea", contenteditable: "true" }, "");
const doc = {
  body: makeEl("body"),
  createElement: (t) => makeEl(t),
  addEventListener: () => {},
  getElementById: () => null,
  querySelector: (sel) => (sel === "#prompt-textarea" ? composer : null),
  querySelectorAll: (sel) => {
    if (sel.includes("animate-pulse") && dotBusyEl) return [dotBusyEl];
    return [];
  },
};

const env = {
  document: doc,
  window: { addEventListener: () => {} },
  location: new URL(coordUrl),
  localStorage: { getItem: () => null, setItem: () => {}, removeItem: () => {} },
  sessionStorage: { getItem: () => null, setItem: () => {}, removeItem: () => {} },
  performance: { now: () => 1000 },
  setTimeout: () => 0,
  clearTimeout: () => {},
  setInterval: () => 0,
  fetch: async () => ({ json: async () => ({}) }),
};
vm.runInNewContext(src, env);
const h = env.testHooks;

const tailOnly = '"reasoning": "default"\n}\n],\n"pending_missions": [\n"NZ-232"\n]\n}';
const fullJson = JSON.stringify({ status: "CONTINUE", missions: [{ id: "NZ-234", agent: "CODEX_1", scope: "LOCAL_AND_GIT", reasoning: "default", prompt: "Test" }], pending_missions: ["NZ-232"] });

// 1) Partial JSON tail MUST be detected and blocked even on /dots/ with ready composer
const partialNode = makeEl("div", { class: "message-body", "data-message-id": "m-part", "data-markdown-text-style": "assistant-message" }, tailOnly);
const partialEv = h.completionEvidence(partialNode, true);

// 2) Active /dots/ tool indicator (🔧 ••• / animate-pulse) MUST block completion even when composer is enabled
dotBusyEl = makeEl("div", { class: "animate-pulse" }, "•••");
const fullNode = makeEl("div", { class: "message-body", "data-message-id": "m-full", "data-markdown-text-style": "assistant-message" }, fullJson);
const busyEv = h.completionEvidence(fullNode, true);

// 3) Once tool finishes, full valid JSON on /dots/ reaches VERIFY_DOT_STABLE
dotBusyEl = null;
const readyEv = h.completionEvidence(fullNode, true);

// 4) Clipped innerText inside node recovers full textContent when innerText is partial JSON
const clippedChild = makeEl("div", { "data-markdown-text-style": "assistant-message" }, tailOnly, fullJson);
const clippedParent = makeEl("div", { class: "message-body", "data-message-id": "m-clip" }, tailOnly, fullJson, [clippedChild]);
const extracted = h.extractMessageText(clippedParent);

process.stdout.write(JSON.stringify({
  partialDetected: h.looksLikePartialJson(tailOnly),
  fullDetectedAsPartial: h.looksLikePartialJson(fullJson),
  partialState: partialEv.state,
  partialComplete: partialEv.complete,
  busyState: busyEv.state,
  busyComplete: busyEv.complete,
  readyState: readyEv.state,
  readyComplete: readyEv.complete,
  extractedEqualsFull: extracted === fullJson,
}));
"""
        out = _run_node(script, {'coordUrl': self.coord_url})
        self.assertTrue(out['partialDetected'])
        self.assertFalse(out['fullDetectedAsPartial'])
        self.assertEqual(out['partialState'], 'PARTIAL_JSON_WAIT')
        self.assertFalse(out['partialComplete'])
        self.assertEqual(out['busyState'], 'WAIT_ACTIVE')
        self.assertFalse(out['busyComplete'])
        self.assertEqual(out['readyState'], 'VERIFY_DOT_STABLE')
        self.assertTrue(out['readyComplete'])
        self.assertTrue(out['extractedEqualsFull'])

    def test_02_two_captures_promote_complete_json_over_partial_and_reject_partial_watch(self):
        rep = self._make_deferred_report('NZ-230')
        rid = rep['id']
        tail = '"reasoning": "default"\n}\n],\n"pending_missions": [\n"NZ-232"\n]\n}'

        # 1) Generic watch sending partial JSON fragment must be ignored (not pollute deferred_reply)
        res_partial = self._post('/api/coordinator/ingest', {
            'source_delivery': rid,
            'conversation_url': self.coord_url,
            'structured_only': True,
            'text': tail,
        })
        self.assertTrue(res_partial['deferred_reply'])
        self.assertTrue(res_partial.get('partial_ignored'))
        self.assertFalse(self.store.saved_reply_exists(rid))

        # 2) Even if a legacy truncated deferred_reply already exists in SQLite, a verified historical full JSON promotes over it
        trunc_h = hashlib.sha256(tail.encode('utf-8')).hexdigest()
        self.store.set_setting(f'deferred_reply:{rid}:{trunc_h}', tail)
        self.store.set_setting(f'deferred_reply_origin:{rid}:{trunc_h}', self.coord_url)

        full_reply = json.dumps({
            'status': 'CONTINUE',
            'ack': {'report_id': rid, 'mission_id': 'NZ-230', 'status': 'RECEIVED'},
            'missions': [{'id': 'NZ-231', 'agent': 'CODEX_1', 'scope': 'LOCAL_AND_GIT', 'prompt': 'Follow up cleanly'}],
        })
        res_full = self._post('/api/coordinator/ingest', {
            'report_id': rid,
            'source_delivery': rid,
            'historical': True,
            'prompt': rep['text'],
            'msg_id': 'dot-msg-full-1',
            'prev_msg_id': 'dot-msg-prev-0',
            'text': full_reply,
            'structured_only': True,
            'conversation_url': self.coord_url,
        })
        self.assertTrue(res_full['ok'])
        self.assertTrue(res_full['reconciled'])
        self.assertEqual(self.store.get('NZ-230')['state'], 'REPORTED')
        self.assertEqual(self.store.get('NZ-231')['state'], 'APPROVED')
        self.assertFalse(self.store.get_setting(f'deferred_reply:{rid}:{trunc_h}'))
        self.assertEqual(self.store.get_setting(f'superseded_deferred_reply:{rid}:{trunc_h}'), tail)

    def test_03_single_sync_recovery_and_auto_clear_without_fake_ack_plus_restart_and_github(self):
        rep = self._make_deferred_report('NZ-240')
        rid = rep['id']
        # Simulate an unparseable deferred_reply left for operator/coordinator
        bad_text = '{"missions": ['
        bad_h = hashlib.sha256(bad_text.encode('utf-8')).hexdigest()
        self.store.set_setting(f'deferred_reply:{rid}:{bad_h}', bad_text)
        self.store.set_setting(f'deferred_reply_origin:{rid}:{bad_h}', self.coord_url)

        # Single SYNC consultation queues once, not twice
        self.assertTrue(queue_operational_continuity(self.ap, now=1000.0))
        sync_rep = dict(self.ap.pending_report)
        self.assertTrue(sync_rep['id'].startswith('SYNC-'))
        self.assertIn(rid, sync_rep['text'])
        self.assertIn('NZ-240', sync_rep['text'])
        self.store.set_setting('report_reply:' + sync_rep['id'], 'ack-sync')
        self.ap.ack_report(sync_rep['id'])
        self.assertFalse(queue_operational_continuity(self.ap, now=1030.0))

        # Independent GitHub decision covers NZ-240 (archives report / closes mission) -> clears stale banner without fake ACK
        gh_payload = json.dumps({
            'status': 'CONTINUE',
            'report_dispositions': [{'id': rid, 'status': 'ARCHIVED', 'reason': 'Superseded by GitHub decision'}],
            'missions': [{'id': 'NZ-241', 'agent': 'CODEX_1', 'scope': 'LOCAL_AND_GIT', 'prompt': 'Next from GitHub'}],
        })

        def fake_gh(endpoint, *, raw=False, timeout=10.0):
            if endpoint.endswith('/contents/missions'):
                return json.dumps([{'name': '001.json', 'path': 'missions/001.json', 'type': 'file', 'sha': 'sha-001'}])
            if endpoint.endswith('/contents/missions/001.json'):
                return gh_payload
            raise AssertionError(endpoint)

        self.store.set_setting('github_missions_enabled', '1')
        added = poll_github_missions(self.ap, now=100.0, fetch_fn=fake_gh)
        self.assertEqual(added, 1)
        # Re-polling exact same SHA must produce zero duplicates
        self.assertEqual(poll_github_missions(self.ap, now=200.0, fetch_fn=fake_gh), 0)

        # Stale deferred_reply alert is auto-archived, WITHOUT fabricating report_reply:<rid>
        self.assertFalse(self.store.saved_reply_exists(rid))
        self.assertTrue(self.store.saved_reply_exists(rid, dismissed=True))
        self.assertFalse(self.store.get_setting('report_reply:' + rid))

        # Simulate restart + verify UNCERTAIN mission is never retransmitted
        self.store.add_missions([{'id': 'NZ-242', 'agent': 'CODEX_1', 'scope': 'LOCAL_AND_GIT', 'prompt': 'Uncertain test'}],
                                source='coordinator:test', auto_approve=True)
        self.store.mark_dispatched('NZ-242')
        self.store.record_result('NZ-242', '', state='UNCERTAIN', error='Timeout')
        self.bridge.stop()
        self.store.close()
        self.store = nx.OrchestratorStore(self.root / 'orch')
        self.addCleanup(self.store.close)
        self.ap = nx.AutopilotController(self.store, background=False)
        self.ap.enabled = True
        self.bridge = nx.LocalBridgeServer(self.store, desk=self.desk, autopilot=self.ap, port=0)
        self.bridge.start()
        self.addCleanup(self.bridge.stop)

        self.assertEqual(self.store.get('NZ-242')['state'], 'UNCERTAIN')
        self.assertEqual(self.store.get('NZ-242')['attempts'], 1)
        self.assertEqual(self.store.get('NZ-241')['state'], 'APPROVED')
        self.assertFalse(self.store.saved_reply_exists(rid))
        self.assertFalse(self.store.get_setting('report_reply:' + rid))

    def test_04_visible_report_not_deferred_at_45s_and_human_intercalation_no_duplicates(self):
        # 1) When reportVisibleAtBottom and intent_saved=True on /dots/, polling at 50s must NOT call report_defer
        script = r"""
"use strict";
const fs = require("node:fs");
const vm = require("node:vm");
const { jsPath, coordUrl } = JSON.parse(fs.readFileSync(0, "utf8"));
const src = fs.readFileSync(jsPath, "utf8");

let now = 1000;
let pollFn = null;
const defers = [];
function makeEl(tag, attrs = {}, inner = "") {
  return {
    tagName: tag.toUpperCase(),
    nodeType: 1,
    innerText: inner,
    textContent: inner,
    style: {},
    children: [],
    dataset: {},
    classList: { contains: (c) => String(attrs.class || "").split(/\s+/).includes(c) },
    getAttribute: (k) => (Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null),
    appendChild(c) { this.children.push(c); },
    addEventListener() {},
    closest: () => null,
    querySelector: () => null,
    querySelectorAll: () => [],
  };
}
const repId = "REP-visible-dots-1";
const userBody = makeEl("div", { "data-dot-selectable-message": "true" },
  "Raport NX\n\n[NEXUS delivery: " + repId + "]");
const userTurn = makeEl("div", { class: "message-body", "data-message-id": "u-1" },
  "Raport NX\n\n[NEXUS delivery: " + repId + "]");
userTurn.querySelector = (sel) => (sel.includes("data-dot-selectable-message") ? userBody : null);
const composer = makeEl("div", { id: "prompt-textarea", contenteditable: "true" }, "");
const doc = {
  body: makeEl("body"),
  createElement: (t) => makeEl(t),
  addEventListener: () => {},
  getElementById: () => null,
  querySelector: (sel) => (sel === "#prompt-textarea" ? composer : null),
  querySelectorAll: (sel) => {
    if (sel.includes("message-body")) return [userTurn];
    return [];
  },
};
const storeMap = new Map();
const env = {
  document: doc,
  window: { addEventListener: () => {} },
  location: new URL(coordUrl),
  localStorage: { getItem: (k) => storeMap.get(k) ?? null, setItem: (k, v) => storeMap.set(k, v), removeItem: (k) => storeMap.delete(k) },
  sessionStorage: { getItem: (k) => storeMap.get(k) ?? null, setItem: (k, v) => storeMap.set(k, v), removeItem: (k) => storeMap.delete(k) },
  performance: { now: () => now },
  setTimeout: (fn) => { if (fn && fn.name === "createBar") fn(); return 0; },
  clearTimeout: () => {},
  setInterval: (fn) => { if (fn && fn.name === "pollLoop") pollFn = fn; return 0; },
  fetch: async (url, opts = {}) => {
    const p = new URL(url).pathname;
    if (p === "/api/autopilot/report_defer") {
      defers.push(JSON.parse(opts.body));
      return { json: async () => ({ ok: true }) };
    }
    if (p === "/api/autopilot/poll") {
      return {
        json: async () => ({
          ok: true,
          autopilot: true,
          role: "COORDONATOR",
          action: "send_report",
          report_id: repId,
          text: "Raport NX",
          recovery_only: true,
          intent_saved: true,
          guard: { allowed: true, epoch: "e".repeat(64), caps: "r1.atomic.instant.control", version: "0.9.23.0" },
        }),
      };
    }
    return { json: async () => ({ ok: true }) };
  },
};
vm.runInNewContext(src, env);
(async () => {
  await pollFn();
  now += 50000;
  await pollFn();
  const defersAt50s = defers.length;
  now += 135000;
  await pollFn();
  const defersAt185s = defers.length;
  process.stdout.write(JSON.stringify({ defersAt50s, defersAt185s }));
})().catch((e) => { console.error(e); process.exitCode = 1; });
"""
        out = _run_node(script, {'coordUrl': self.coord_url})
        self.assertEqual(out['defersAt50s'], 0)
        self.assertEqual(out['defersAt185s'], 1)

        # 2) Human-intercalated / superseded turn + network/restart must not duplicate missions
        rep = self._make_deferred_report('NZ-245')
        msg_json = json.dumps({
            'status': 'CONTINUE',
            'missions': [{'id': 'NZ-246', 'agent': 'CODEX_1', 'scope': 'LOCAL_AND_GIT', 'prompt': 'No dup test'}],
        })
        r1 = self._post('/api/coordinator/ingest', {
            'report_id': rep['id'],
            'source_delivery': rep['id'],
            'historical': True,
            'prompt': rep['text'],
            'msg_id': 'dot-human-1',
            'prev_msg_id': 'dot-human-0',
            'text': msg_json,
            'structured_only': True,
            'conversation_url': self.coord_url,
        })
        self.assertTrue(r1['ok'])
        self.assertTrue(r1['reconciled'])
        # Duplicate replay / post-restart ingest returns deduplicated and adds 0 duplicates
        r2 = self._post('/api/coordinator/ingest', {
            'report_id': rep['id'],
            'source_delivery': rep['id'],
            'historical': True,
            'prompt': rep['text'],
            'msg_id': 'dot-human-1',
            'prev_msg_id': 'dot-human-0',
            'text': msg_json,
            'structured_only': True,
            'conversation_url': self.coord_url,
        })
        self.assertTrue(r2['ok'])
        self.assertTrue(r2.get('deduplicated'))
        self.assertEqual(len([m for m in self.store.list_missions() if m['id'] == 'NZ-246']), 1)

    def test_05_dots_dedupe_nested_and_mirror_dom_plus_json_chrome(self):
        script = r"""
"use strict";
const fs = require("node:fs");
const vm = require("node:vm");
const { jsPath, coordUrl } = JSON.parse(fs.readFileSync(0, "utf8"));
const src = fs.readFileSync(jsPath, "utf8").replace(
  "  setTimeout(createBar, 1500);",
  "  globalThis.testHooks = { extractMessageText, dedupeExactDouble, stripBareJsonCodeChrome };"
);

function makeEl(tag, attrs = {}, inner = "", text = null, children = []) {
  const n = {
    tagName: tag.toUpperCase(),
    nodeType: 1,
    innerText: inner,
    textContent: text === null ? inner : text,
    style: {},
    children,
    classList: { contains: (c) => String(attrs.class || "").split(/\s+/).includes(c) },
    getAttribute: (k) => (Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null),
    closest: () => null,
    contains(other) {
      if (other === this) return true;
      return this.children.some((c) => c === other || (typeof c.contains === "function" && c.contains(other)));
    },
    querySelector(sel) {
      return this.querySelectorAll(sel)[0] || null;
    },
    querySelectorAll(sel) {
      const out = [];
      const walk = (el) => {
        for (const c of el.children || []) {
          if (sel === '[data-markdown-copy="contents"]' && c.getAttribute("data-markdown-copy") === "contents") out.push(c);
          if (sel === '[data-markdown-text-style="assistant-message"]' && c.getAttribute("data-markdown-text-style") === "assistant-message") out.push(c);
          walk(c);
        }
      };
      walk(this);
      return out;
    },
  };
  return n;
}

const env = {
  document: {
    body: makeEl("body"),
    createElement: (t) => makeEl(t),
    addEventListener: () => {},
    getElementById: () => null,
    querySelector: () => null,
    querySelectorAll: () => [],
  },
  window: { addEventListener: () => {} },
  location: new URL(coordUrl),
  localStorage: { getItem: () => null, setItem: () => {}, removeItem: () => {} },
  sessionStorage: { getItem: () => null, setItem: () => {}, removeItem: () => {} },
  performance: { now: () => 1000 },
  setTimeout: () => 0,
  clearTimeout: () => {},
  setInterval: () => 0,
  fetch: async () => ({ json: async () => ({}) }),
};
vm.runInNewContext(src, env);
const h = env.testHooks;

const jsonBody = JSON.stringify({
  status: "CONTINUE",
  roadmap_complete: false,
  operational_directives: ["RESUME_COMMUNICATION", "CONTINUE_INDEPENDENT"],
  missions: [],
  pending_missions: ["NZ-244", "NZ-245"],
}, null, 2);
const withChrome = "JSON\n" + jsonBody;

// 1) Nested [data-markdown-copy="contents"] must not double-emit text, and bare JSON\n header is stripped on /dots/
const innerCopy = makeEl("div", { "data-markdown-copy": "contents" }, withChrome);
const outerCopy = makeEl("div", { "data-markdown-copy": "contents" }, withChrome, null, [innerCopy]);
const nestedMsg = makeEl("div", { class: "message-body", "data-message-id": "m-nested", "data-chatgpt-assistant-response": "" }, withChrome, null, [outerCopy]);

// 2) Two mirror sibling nodes with identical prose must collapse to one copy
const prose = "Da, reluăm NAZERA de unde am rămas. Prioritizez H03-F01 și R3-B.";
const mirror1 = makeEl("div", { "data-markdown-text-style": "assistant-message" }, prose);
const mirror2 = makeEl("div", { "data-markdown-text-style": "assistant-message" }, prose);
const mirrorMsg = makeEl("div", { class: "message-body", "data-message-id": "m-mirror" }, prose, null, [mirror1, mirror2]);

// 3) Single element whose own innerText is already exact-doubled "JSON\n{...}\n\nJSON\n{...}"
const singleDoubled = makeEl("div", { "data-markdown-copy": "contents" }, withChrome + "\n\n" + withChrome);
const singleDoubledMsg = makeEl("div", { class: "message-body", "data-message-id": "m-dbl", "data-chatgpt-assistant-response": "" }, withChrome + "\n\n" + withChrome, null, [singleDoubled]);

// 4) Genuine distinct paragraphs must NOT be altered
const twoPara = "Primul paragraf despre H03-F01.\n\nAl doilea paragraf despre R3-B.";
const distinct1 = makeEl("div", { "data-markdown-copy": "contents" }, "Primul paragraf despre H03-F01.");
const distinct2 = makeEl("div", { "data-markdown-copy": "contents" }, "Al doilea paragraf despre R3-B.");
const distinctMsg = makeEl("div", { class: "message-body", "data-message-id": "m-dist", "data-chatgpt-assistant-response": "" }, twoPara, null, [distinct1, distinct2]);

// 5) Meaningful prefix before JSON (like ROADMAP_COMPLET) must be preserved
const roadmapText = "ROADMAP_COMPLET\n\n" + jsonBody;
const roadmapEl = makeEl("div", { "data-markdown-copy": "contents" }, roadmapText);
const roadmapMsg = makeEl("div", { class: "message-body", "data-message-id": "m-road", "data-chatgpt-assistant-response": "" }, roadmapText, null, [roadmapEl]);

process.stdout.write(JSON.stringify({
  nestedEqualsCleanJson: h.extractMessageText(nestedMsg) === jsonBody,
  mirrorEqualsSingleProse: h.extractMessageText(mirrorMsg) === prose,
  singleDoubledEqualsCleanJson: h.extractMessageText(singleDoubledMsg) === jsonBody,
  distinctPreserved: h.extractMessageText(distinctMsg) === twoPara,
  roadmapPrefixPreserved: h.extractMessageText(roadmapMsg) === roadmapText,
}));
"""
        out = _run_node(script, {'coordUrl': self.coord_url})
        self.assertTrue(out['nestedEqualsCleanJson'])
        self.assertTrue(out['mirrorEqualsSingleProse'])
        self.assertTrue(out['singleDoubledEqualsCleanJson'])
        self.assertTrue(out['distinctPreserved'])
        self.assertTrue(out['roadmapPrefixPreserved'])

    def test_06_directives_json_chrome_and_truncated_ack_fail_closed(self):
        from nexus_ollama import try_parse_json_missions
        from nexus_operational_directives import parse as parse_directives

        payload = json.dumps({
            'status': 'CONTINUE',
            'roadmap_complete': False,
            'operational_directives': ['RESUME_COMMUNICATION', 'CONTINUE_INDEPENDENT'],
            'missions': [],
            'pending_missions': ['NZ-244', 'NZ-245'],
        }, indent=2)
        with_chrome = 'JSON\n' + payload
        doubled_chrome = with_chrome + '\n\n' + with_chrome

        # 1) Directive parser accepts ChatGPT "JSON\n{...}" and exact DOM-duplicated copy
        self.assertEqual(parse_directives(with_chrome), (('RESUME_COMMUNICATION', 'CONTINUE_INDEPENDENT'), False))
        self.assertEqual(parse_directives(doubled_chrome), (('RESUME_COMMUNICATION', 'CONTINUE_INDEPENDENT'), False))

        # 2) Directive parser rejects mismatched double JSON and contradictory directives (fail closed)
        other_payload = json.dumps({'status': 'PAUSE', 'operational_directives': ['WAIT_FOR_REPORT'], 'missions': []})
        self.assertEqual(parse_directives(with_chrome + '\n\nJSON\n' + other_payload), ((), True))
        self.assertEqual(parse_directives('JSON\n{"missions":[{"prompt":"Reia comunicarea normală."}]}'), ((), False))

        # 3) try_parse_json_missions parses exact doubled JSON cleanly
        parsed_dbl = try_parse_json_missions(doubled_chrome)
        self.assertIsNotNone(parsed_dbl)
        self.assertTrue(parsed_dbl['decision']['structured'])
        self.assertEqual(parsed_dbl['decision']['pending_ids'], ['NZ-244', 'NZ-245'])

        # 4) Truncated root JSON with nested ack or mission_dispositions MUST return None (fail closed)
        truncated_ack = '{"status": "CONTINUE", "ack": {"report_id": "REP-1", "status": "RECEIVED"}, "missions": [{"id": "NZ-999"'
        truncated_disp = 'JSON\n{"status": "CONTINUE", "mission_dispositions": [{"id": "NZ-1", "status": "CLOSED"}], "missions": ['
        truncated_prose = 'Am verificat:\n{"status": "CONTINUE", "ack": {"report_id": "REP-1", "status": "RECEIVED"}, "missions": ['
        self.assertIsNone(try_parse_json_missions(truncated_ack))
        self.assertIsNone(try_parse_json_missions(truncated_disp))
        self.assertIsNone(try_parse_json_missions(truncated_prose))

    def test_07_github_poll_runs_with_background_false_and_revokes_wait_for_report(self):
        from nexus_operational_directives import KEY, quiet

        # Desktop BackendAdapter creates AutopilotController(..., background=False); GitHub polling MUST still run.
        self.assertFalse(self.ap._background)
        self.store.set_setting('github_missions_enabled', '1')
        self.store.set_setting(KEY, json.dumps({
            'version': 195,
            'mode': 'WAIT_FOR_REPORT',
            'state': 'ACTIVE',
            'origin': self.coord_url,
        }))
        self.assertTrue(quiet(self.store))

        gh_244 = json.dumps({
            'status': 'CONTINUE',
            'roadmap_complete': False,
            'operational_directives': ['RESUME_COMMUNICATION', 'CONTINUE_INDEPENDENT'],
            'missions': [
                {'id': 'NZ-244', 'agent': 'ARHITECT_I', 'scope': 'REVIEW', 'prompt': 'Design H03-F01'},
                {'id': 'NZ-245', 'agent': 'ARHITECT_II', 'scope': 'REVIEW', 'prompt': 'Design R3-B'},
            ],
            'pending_missions': [],
        })

        def fake_gh(endpoint, *, raw=False, timeout=10.0):
            if endpoint.endswith('/contents/missions'):
                return json.dumps([{'name': 'NZ-244.json', 'path': 'missions/NZ-244.json', 'type': 'file', 'sha': 'sha-244'}])
            if endpoint.endswith('/contents/missions/NZ-244.json'):
                return gh_244
            raise AssertionError(endpoint)

        # Call via monkeypatched _gh_api (fetch_fn=None) with NEXUS_DISABLE_GITHUB_POLL unset
        # to prove the production default path executes with background=False.
        import os
        import nexus_github_missions as gm
        orig_env = os.environ.pop('NEXUS_DISABLE_GITHUB_POLL', None)
        if orig_env is not None:
            self.addCleanup(os.environ.__setitem__, 'NEXUS_DISABLE_GITHUB_POLL', orig_env)
        orig_gh = gm._gh_api
        gm._gh_api = fake_gh
        self.addCleanup(setattr, gm, '_gh_api', orig_gh)

        added = poll_github_missions(self.ap, now=100.0)
        self.assertEqual(added, 2)
        self.assertFalse(quiet(self.store))
        self.assertEqual(self.store.get('NZ-244')['state'], 'APPROVED')
        self.assertEqual(self.store.get('NZ-245')['state'], 'APPROVED')
        # Re-poll same SHA -> 0 duplicates
        self.assertEqual(poll_github_missions(self.ap, now=200.0), 0)

    def test_08_continuity_unresolved_deferred_ignores_stale_dlg_and_archived(self):
        # Seed ancient non-REP deferred_reply entries (DLG/SYNC) and an archived REP
        self.store.set_setting('deferred_reply:DLG-old123:aaaa', 'Old dialogue text')
        self.store.set_setting('deferred_reply:SYNC-old456:bbbb', '{"status":"WAITING"}')
        self.store.set_setting('deferred_report:REP-oldarch', json.dumps({'id': 'REP-oldarch', 'mission_ids': ['NZ-OLD']}))
        self.store.set_setting('deferred_reply:REP-oldarch:cccc', 'Archived reply')
        self.store.set_setting('coordinator_report_archive:REP-oldarch', json.dumps({'status': 'ARCHIVED'}))

        # Create one genuinely current unresolved REP deferred reply
        rep = self._make_deferred_report('NZ-249')
        rid = rep['id']
        self.store.set_setting(f'deferred_reply:{rid}:dddd', '{"missions": [')
        self.store.set_setting(f'deferred_reply_origin:{rid}:dddd', self.coord_url)

        self.assertTrue(queue_operational_continuity(self.ap, now=1000.0))
        sync_text = self.ap.pending_report['text']
        self.assertIn(rid, sync_text)
        self.assertIn('NZ-249', sync_text)
        self.assertNotIn('DLG-old123', sync_text)
        self.assertNotIn('SYNC-old456', sync_text)
        self.assertNotIn('REP-oldarch', sync_text)

    def test_09_stale_report_authority_auto_defers_and_unblocks_results(self):
        # 1) Queue a SYNC consultation and grant its send_intent (which binds delivery_authority)
        self.assertTrue(queue_operational_continuity(self.ap, now=1000.0))
        sync_rep = dict(self.ap.pending_report)
        sync_id = sync_rep['id']
        self.assertTrue(sync_id.startswith('SYNC-'))
        permit = self._post('/api/autopilot/send_intent',
                            {'delivery_id': sync_id, 'mission_id': sync_id, 'conversation_url': self.coord_url})
        self.assertTrue(permit['granted'])
        self.assertTrue(self.store.get_setting('delivery_authority:' + sync_id))

        # 2) While SYNC is pending, a newer GitHub decision (without ack for SYNC) advances coordinator_last_hash
        self.store.set_setting('github_missions_enabled', '1')
        gh_246 = json.dumps({
            'status': 'CONTINUE',
            'roadmap_complete': False,
            'missions': [{'id': 'NZ-246', 'agent': 'SECURITY', 'scope': 'REVIEW', 'prompt': 'Review Qwen'}],
            'pending_missions': [],
        })

        def fake_gh(endpoint, *, raw=False, timeout=10.0):
            if endpoint.endswith('/contents/missions'):
                return json.dumps([{'name': 'NZ-246.json', 'path': 'missions/NZ-246.json', 'type': 'file', 'sha': 'sha-246'}])
            if endpoint.endswith('/contents/missions/NZ-246.json'):
                return gh_246
            raise AssertionError(endpoint)

        added = poll_github_missions(self.ap, now=200.0, fetch_fn=fake_gh)
        self.assertEqual(added, 1)
        # SYNC was auto-deferred cleanly (no fake ACK, no deadlock)
        self.assertIsNone(self.ap.pending_report)
        self.assertFalse(self.store.get_setting('report_reply:' + sync_id))
        self.assertTrue(self.store.get_setting('deferred_report:' + sync_id))

        # 3) Also verify supervise_pending_report directly defers any stale-authority pending report
        self.store.set_setting('github_missions_enabled', '0')
        self.store.mark_dispatched('NZ-246')
        self.store.record_result('NZ-246', 'Security review complete')
        self.ap.step_once()
        rep = dict(self.ap.pending_report)
        self.assertTrue(rep['id'].startswith('REP-'))
        self.assertEqual(rep['mission_ids'], ['NZ-246'])
        # Now simulate a stale delivery_authority on rep and confirm supervise_pending_report clears it immediately
        self.assertTrue(self.store.claim_send_intent(rep['id'], self.coord_url, report=rep))
        self.store.set_setting('delivery_authority:' + rep['id'], json.dumps({
            'origin': self.coord_url,
            'seq': 0,
            'hash': 'old-hash-before-turn',
        }))
        self.store.set_setting('coordinator_last_hash', 'newer-hash-after-turn')
        self.ap.supervise_pending_report(now=1050.0)
        self.assertIsNone(self.ap.pending_report)
        self.assertFalse(self.store.get_setting('report_reply:' + rep['id']))
        self.assertTrue(self.store.get_setting('deferred_report:' + rep['id']))

    def test_10_dots_right_sidebar_and_custom_dot_name_never_supersede(self):
        script = r"""
"use strict";
const fs = require("node:fs");
const vm = require("node:vm");
const { jsPath, coordUrl } = JSON.parse(fs.readFileSync(0, "utf8"));
const src = fs.readFileSync(jsPath, "utf8").replace(
  "  setTimeout(createBar, 1500);",
  "  globalThis.testHooks = { messageRole, allMessages, allUserMessages, deliverySuperseded };"
);

const byId = new Map();
function makeEl(tag, attrs = {}, inner = "", children = []) {
  const n = {
    tagName: tag.toUpperCase(),
    nodeType: 1,
    innerText: inner,
    textContent: inner,
    style: {},
    parentElement: null,
    children: [],
    classList: { contains: (c) => String(attrs.class || "").split(/\s+/).includes(c) },
    getAttribute: (k) => (Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null),
    matches(sel) {
      return sel.split(",").map((s) => s.trim()).some((part) => {
        if (part === "aside" || part === "nav" || part === "dialog" || part === "main") return this.tagName.toLowerCase() === part;
        if (part === '[role="complementary"]') return this.getAttribute("role") === "complementary";
        if (part === '[data-testid*="sidebar"]') return String(this.getAttribute("data-testid") || "").includes("sidebar");
        if (part === '.message-body[data-message-id]') return this.classList.contains("message-body") && Boolean(this.getAttribute("data-message-id"));
        if (part === '[data-dot-selectable-message="true"]') return this.getAttribute("data-dot-selectable-message") === "true";
        if (part === '[data-markdown-text-style="user-message"]') return this.getAttribute("data-markdown-text-style") === "user-message";
        if (part === '[data-markdown-text-style="assistant-message"]') return this.getAttribute("data-markdown-text-style") === "assistant-message";
        return false;
      });
    },
    closest(sel) {
      let c = this;
      while (c) {
        if (c.matches(sel)) return c;
        c = c.parentElement;
      }
      return null;
    },
    contains(other) {
      if (other === this) return true;
      return this.children.some((c) => c === other || c.contains(other));
    },
    querySelector(sel) {
      return this.querySelectorAll(sel)[0] || null;
    },
    querySelectorAll(sel) {
      const out = [];
      const walk = (el) => {
        for (const c of el.children) {
          if (c.matches(sel)) out.push(c);
          walk(c);
        }
      };
      walk(this);
      return out;
    },
  };
  for (const c of children) {
    c.parentElement = n;
    n.children.push(c);
  }
  if (attrs.id) byId.set(attrs.id, n);
  return n;
}

const dotSenderLabel = makeEl("span", { id: "sender-dot-custom" }, "Audit de securitate NAZERA");
const userSenderLabel = makeEl("span", { id: "sender-user" }, "Tu");

// User turn in main chat column
const userInner = makeEl("div", { "data-dot-selectable-message": "true" }, "GO NZ-262\n\n[NEXUS delivery: NZ-262-ATT-1]");
const userTurn = makeEl("div", { class: "message-body", "data-message-id": "m-u-262", "aria-describedby": "sender-user" }, userInner.innerText, [userInner]);

// Intermediate bubble from custom-named Dot ("Audit de securitate NAZERA") WITHOUT assistant-message style, WITH data-dot-selectable-message
const dotInner = makeEl("div", { "data-dot-selectable-message": "true" }, "Lucrez la calificarea sintetică NZ-262...");
const customDotBubble = makeEl("div", { class: "message-body", "data-message-id": "m-dot-262", "aria-describedby": "sender-dot-custom" }, dotInner.innerText, [dotInner]);

const composer = makeEl("div", { id: "prompt-textarea", contenteditable: "true" }, "");
const composerWrap = makeEl("form", {}, "", [composer]);
const chatColumn = makeEl("div", { class: "dot-chat-column" }, "", [userTurn, customDotBubble, composerWrap]);

// Right-hand "Progres" sidebar drawer opened AFTER chatColumn in DOM (plain <div>, NOT <aside>)
const sidebarInner = makeEl("div", { "data-dot-selectable-message": "true" }, "NZ262: implementare contract B+");
const sidebarFakeMsg = makeEl("div", { class: "message-body", "data-message-id": "m-sidebar-progress" }, sidebarInner.innerText, [sidebarInner]);
const rightProgressSidebar = makeEl("div", { class: "dot-progress-panel" }, "", [sidebarFakeMsg]);

const mainEl = makeEl("main", {}, "", [chatColumn, rightProgressSidebar]);
const bodyEl = makeEl("body", {}, "", [dotSenderLabel, userSenderLabel, mainEl]);

const doc = {
  body: bodyEl,
  documentElement: makeEl("html", {}, "", [bodyEl]),
  createElement: (t) => makeEl(t),
  addEventListener: () => {},
  getElementById: (id) => byId.get(id) || null,
  querySelector: (sel) => (sel === "#prompt-textarea" ? composer : bodyEl.querySelector(sel)),
  querySelectorAll: (sel) => bodyEl.querySelectorAll(sel),
};

const env = {
  document: doc,
  window: { addEventListener: () => {} },
  location: new URL(coordUrl),
  localStorage: { getItem: () => null, setItem: () => {}, removeItem: () => {} },
  sessionStorage: { getItem: () => null, setItem: () => {}, removeItem: () => {} },
  performance: { now: () => 1000 },
  setTimeout: () => 0,
  clearTimeout: () => {},
  setInterval: () => 0,
  fetch: async () => ({ json: async () => ({}) }),
};
vm.runInNewContext(src, env);
const h = env.testHooks;

const customRole = h.messageRole(customDotBubble);
const supersededWithSidebar = h.deliverySuperseded("NZ-262-ATT-1");
const msgCount = h.allMessages().length;
const userCount = h.allUserMessages().length;

// Now append a genuine second user message inside chatColumn -> MUST detect superseded
const nextUserInner = makeEl("div", { "data-dot-selectable-message": "true" }, "Mesaj nou de la operator");
const nextUserTurn = makeEl("div", { class: "message-body", "data-message-id": "m-u-next", "aria-describedby": "sender-user" }, nextUserInner.innerText, [nextUserInner]);
nextUserTurn.parentElement = chatColumn;
chatColumn.children.push(nextUserTurn);
const supersededAfterRealUser = h.deliverySuperseded("NZ-262-ATT-1");

process.stdout.write(JSON.stringify({
  customRole,
  supersededWithSidebar,
  msgCount,
  userCount,
  supersededAfterRealUser,
}));
"""
        out = _run_node(script, {'coordUrl': self.coord_url})
        self.assertEqual(out['customRole'], 'assistant')
        self.assertFalse(out['supersededWithSidebar'])
        self.assertEqual(out['msgCount'], 2)
        self.assertEqual(out['userCount'], 1)
        self.assertTrue(out['supersededAfterRealUser'])

    def test_11_worker_markdown_code_and_diff_never_blocked_by_partial_json(self):
        script = r"""
"use strict";
const fs = require("node:fs");
const vm = require("node:vm");
const { jsPath } = JSON.parse(fs.readFileSync(0, "utf8"));
const src = fs.readFileSync(jsPath, "utf8").replace(
  "  setTimeout(createBar, 1500);",
  "  globalThis.testHooks = { looksLikePartialJson, completionEvidence };"
);

function makeEl(tag, attrs = {}, inner = "", children = []) {
  const n = {
    tagName: tag.toUpperCase(),
    nodeType: 1,
    innerText: inner,
    textContent: inner,
    style: {},
    disabled: false,
    hidden: false,
    parentElement: null,
    children: [],
    classList: { contains: (c) => String(attrs.class || "").split(/\s+/).includes(c) },
    getAttribute: (k) => (Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null),
    matches(sel) {
      return sel.split(",").map((s) => s.trim()).some((part) => {
        if (part === "article") return this.tagName === "ARTICLE";
        if (part === '[data-message-author-role="assistant"]') return this.getAttribute("data-message-author-role") === "assistant";
        if (part === '[data-message-author-role]') return Boolean(this.getAttribute("data-message-author-role"));
        if (part === 'button[data-testid*="copy-turn-action"]') return this.tagName === "BUTTON" && String(this.getAttribute("data-testid") || "").includes("copy-turn-action");
        return false;
      });
    },
    closest(sel) {
      let c = this;
      while (c) {
        if (c.matches(sel)) return c;
        c = c.parentElement;
      }
      return null;
    },
    contains(other) {
      if (other === this) return true;
      return this.children.some((c) => c === other || c.contains(other));
    },
    querySelector(sel) { return this.querySelectorAll(sel)[0] || null; },
    querySelectorAll(sel) {
      const out = [];
      const walk = (el) => {
        for (const c of el.children) {
          if (c.matches(sel)) out.push(c);
          walk(c);
        }
      };
      walk(this);
      return out;
    },
  };
  for (const c of children) {
    c.parentElement = n;
    n.children.push(c);
  }
  return n;
}

const workerReport = [
  "NAZERA SECURITY — NZ-325-ATT-2",
  "Verdict: GO_STATIC_SCOPED, P04 remediat, 0 defecte P0/P1/P2.",
  "```diff",
  "+ if (plan_sha256) {",
  "+   # verify canonical plan before read (\"status\": \"GO_STATIC_SCOPED\")",
  "```",
  'Excerpt: "status": "GO_STATIC_SCOPED" [ref 1',
].join("\n");

const copyBtn = makeEl("button", { "data-testid": "copy-turn-action-button", "aria-label": "Copy" }, "");
const assistantMsg = makeEl("div", { "data-message-author-role": "assistant", "data-message-id": "sec-nz325" }, workerReport);
const turnArticle = makeEl("article", { "data-testid": "conversation-turn-42" }, "", [assistantMsg, copyBtn]);
const composer = makeEl("div", { id: "prompt-textarea", contenteditable: "true" }, "");

const env = {
  document: {
    body: makeEl("body", {}, "", [turnArticle, composer]),
    createElement: (t) => makeEl(t),
    addEventListener: () => {},
    getElementById: () => null,
    querySelector: (sel) => (sel === "#prompt-textarea" ? composer : null),
    querySelectorAll: () => [],
  },
  window: { addEventListener: () => {} },
  location: new URL("https://chatgpt.com/g/g-p-6b10ab8052fc8191bbec35ee44005f85-nazera/c/6b26e59b-5570-83ed-838a-5467d4daf334"),
  localStorage: { getItem: () => null, setItem: () => {}, removeItem: () => {} },
  sessionStorage: { getItem: () => null, setItem: () => {}, removeItem: () => {} },
  performance: { now: () => 1000 },
  setTimeout: () => 0,
  clearTimeout: () => {},
  setInterval: () => 0,
  fetch: async () => ({ json: async () => ({}) }),
};
vm.runInNewContext(src, env);
const h = env.testHooks;

// 1) Normal worker tab (reception=false) MUST complete via VERIFY_COPY immediately, never PARTIAL_JSON_WAIT
const workerEv = h.completionEvidence(assistantMsg, false);

// 2) Python/diff fenced code blocks must NOT falsely trigger looksLikePartialJson
const diffOnly = "Review:\n```diff\n+ if (x) {\n```\nDone.";
const pyOnly = "Review:\n```python\ndef f():\n    return \"unclosed_example\n```\nDone.";
const badJsonFence = "```json\n{\"missions\": [\n```";

process.stdout.write(JSON.stringify({
  workerState: workerEv.state,
  workerComplete: workerEv.complete,
  workerHasCopy: workerEv.hasCopy,
  diffPartial: h.looksLikePartialJson(diffOnly),
  pyPartial: h.looksLikePartialJson(pyOnly),
  badJsonFencePartial: h.looksLikePartialJson(badJsonFence),
}));
"""
        out = _run_node(script, {})
        self.assertEqual(out['workerState'], 'VERIFY_COPY')
        self.assertTrue(out['workerComplete'])
        self.assertTrue(out['workerHasCopy'])
        self.assertFalse(out['diffPartial'])
        self.assertFalse(out['pyPartial'])
        self.assertTrue(out['badJsonFencePartial'])


if __name__ == '__main__':
    unittest.main()
