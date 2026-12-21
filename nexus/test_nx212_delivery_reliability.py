"""NX-212 — Deterministic adverse delivery reliability and automatic recovery qualification."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import unittest
import nx220_fixture
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from nexus_conversations import Desk
import nexus_orchestrator as nx
from nexus_rotation import VERSION

ROOT = 'https://chatgpt.com/g/g-p-' + 'c' * 32 + '-nazera'
COORD_URL = ROOT + '/c/nx212-coord'
OTHER_URL = ROOT + '/c/nx212-other'
WORKER_URL = ROOT + '/c/nx212-worker'
CONTENT_JS = Path(__file__).resolve().parent / 'browser_bridge' / 'content.js'
MANIFEST_JSON = Path(__file__).resolve().parent / 'browser_bridge' / 'manifest.json'


def _run_node(script, payload, timeout=30):
    node = shutil.which('node')
    if not node:
        raise RuntimeError('Node.js runtime required for NX-212 delivery tests')
    proc = subprocess.run(
        [node, '-e', script],
        input=json.dumps({**payload, 'jsPath': str(CONTENT_JS)}),
        text=True, capture_output=True, timeout=timeout,
    )
    if proc.returncode != 0:
        raise AssertionError(f'Node failed ({proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}')
    return proc.stdout.strip()


class NX212DeliveryReliabilityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.store = nx.OrchestratorStore(self.root / 'orch')
        self.desk = Desk(self.root / 'desk')
        self.desk.register('COORDONATOR', COORD_URL)
        self.desk.register('WORKER_GPT_I', WORKER_URL)
        self.ap = nx.AutopilotController(self.store, background=False)
        self.ap.enabled = True
        self.bridge = nx.LocalBridgeServer(self.store, desk=self.desk, autopilot=self.ap, port=0)
        self.bridge.start()
        self.addCleanup(self._cleanup_runtime)

    def _cleanup_runtime(self):
        for fn in (self.bridge.stop, self.ap.stop, self.store.close, self.desk.close):
            try:
                fn()
            except Exception:
                pass

    def _http_post(self, path, body):
        nx220_fixture.attach(self.bridge, path, body)
        req = Request(
            f'http://127.0.0.1:{self.bridge.port}{path}',
            data=json.dumps(body).encode('utf-8'),
            headers={'Content-Type': 'application/json'},
        )
        try:
            with urlopen(req, timeout=5) as resp:
                return resp.status, json.load(resp)
        except HTTPError as exc:
            return exc.code, json.loads(exc.read().decode('utf-8'))

    def _http_poll(self, url, **params):
        q = urlencode({**nx220_fixture.proof(self.bridge, url), 'url': url, 'bridge_version': VERSION, 'protocol': '0912', **params})
        with urlopen(f'http://127.0.0.1:{self.bridge.port}/api/autopilot/poll?{q}', timeout=5) as resp:
            return json.load(resp)

    def _restart(self):
        self.bridge.stop()
        self.ap.stop()
        self.store.close()
        self.store = nx.OrchestratorStore(self.root / 'orch')
        self.ap = nx.AutopilotController(self.store, background=False)
        self.ap.enabled = True
        self.bridge = nx.LocalBridgeServer(self.store, desk=self.desk, autopilot=self.ap, port=0)
        self.bridge.start()

    def test_01_bridge_version_is_coherent_0_9_22_7(self):
        manifest = json.loads(MANIFEST_JSON.read_text(encoding='utf-8'))
        content = CONTENT_JS.read_text(encoding='utf-8')
        self.assertEqual(VERSION, '0.9.23.0')
        self.assertEqual(manifest['version'], '0.9.23.0')
        self.assertIn('const BRIDGE_VERSION = "0.9.23.0";', content)
        self.assertNotIn('waitForSubmissionEffect', content)
        self.assertNotIn('fallbackTriggered', content)

    def test_02_latencies_2_5_15_30_60s_and_delayed_dom_single_submit_no_duplicates(self):
        script = r"""
"use strict";
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const {jsPath} = JSON.parse(fs.readFileSync(0, "utf8"));
const src = fs.readFileSync(jsPath, "utf8");
const hooks = src.replace(
  "  setTimeout(createBar, 1500);",
  "  guardEpoch='a'.repeat(64); globalThis.testHooks = { DELIVERY_STATES, sendAndWaitForReply, clickSendButton, verifyDeliveredTurn, classifyDeliveryState };"
);
assert.notEqual(hooks, src);

async function runLatencyCase(latencyMs, keepDraftUntilTurnMounts, change = "") {
  let model = "Instant";
  let now = 1000;
  let clickCount = 0;
  let requestSubmitCount = 0;
  let enterCount = 0;
  let intentCount = 0;
  let clickedAt = -1;
  let settled = false;
  const turns = [];
  const storage = new Map();
  const observedStates = [];

  const copyBtn = { disabled: false, hidden: false, getAttribute: k => k === "data-testid" ? "copy-turn-action-button" : null, getClientRects: () => [{}], closest: () => null };
  const makeTurn = (role, id, txt) => ({
    innerText: txt, textContent: txt, hidden: false,
    getAttribute: k => k === "data-message-author-role" ? role : k === "data-message-id" ? id : null,
    getClientRects: () => [{}], querySelector: () => null, closest: () => null, matches: () => false,
    querySelectorAll: sel => (role === "assistant" && sel.includes("copy-turn")) ? [copyBtn] : [],
  });

  const sendBtn = {
    tagName: "BUTTON", isConnected: true, hidden: false, disabled: false,
    getAttribute: k => k === "data-testid" ? "send-button" : null,
    getClientRects: () => [{}], closest: () => null, focus() {}, dispatchEvent() {},
    click() {
      clickCount++;
      if (change === "after") model = "Thinking High";
      clickedAt = now;
      if (!keepDraftUntilTurnMounts) composer.value = "";
    },
  };
  const form = {
    tagName: "FORM", isConnected: true, contains: () => true,
    querySelectorAll: sel => sel === "button" ? [sendBtn] : [],
    requestSubmit() { requestSubmitCount++; },
  };
  class Textarea {
    constructor() { this.tagName = "TEXTAREA"; this.value = ""; this.hidden = false; }
    getAttribute() { return null; }
    getClientRects() { return [{}]; }
    closest(sel) { return sel === "form" ? form : null; }
    focus() {}
    dispatchEvent(ev) { if (ev?.type === "keydown" && ev.key === "Enter") enterCount++; }
  }
  const composer = new Textarea();

  const maybeMountDelayedTurn = () => {
    if (!settled && clickedAt >= 0 && now - clickedAt >= latencyMs) {
      settled = true;
      const did = storage.get("last_did");
      const fullPrompt = "Latency report\n\n[NEXUS delivery: " + did + "]";
      composer.value = "";
      turns.push(makeTurn("user", "u-1", fullPrompt));
      turns.push(makeTurn("assistant", "a-1", '{"status":"CONTINUE","missions":[]}'));
    }
  };

  const doc = {
    querySelector: sel => sel === "#prompt-textarea" ? composer : null,
    querySelectorAll: sel => {
      if (sel.includes("model-switcher-dropdown-button") || sel.startsWith('[data-testid="reasoning-effort"]'))
        return [{tagName:"BUTTON",getAttribute:k=>({"aria-pressed":"true","aria-controls":"prompt-textarea"})[k],innerText:sel.includes("reasoning-effort")?"Instant":model}];
      maybeMountDelayedTurn();
      if (sel === '[data-message-author-role="user"]') return turns.filter(t => t.getAttribute("data-message-author-role") === "user");
      if (sel.includes("data-message-author-role")) return turns;
      return [];
    },
  };
  const statusLbl = {
    _t: "",
    set textContent(v) { this._t = v; observedStates.push(v); },
    get textContent() { return this._t; },
  };
  const ctx = {
    document: doc,
    window: { HTMLTextAreaElement: Textarea, getSelection: () => ({ removeAllRanges(){}, addRange(){} }) },
    Event: class { constructor(type, opts) { this.type = type; Object.assign(this, opts); } },
    KeyboardEvent: class { constructor(type, opts) { this.type = type; Object.assign(this, opts); } },
    location: { href: "https://chatgpt.com/c/nx212-coord", pathname: "/c/nx212-coord" },
    sessionStorage: { getItem: k => storage.get(k) ?? null, setItem: (k, v) => storage.set(k, String(v)), removeItem: k => storage.delete(k) },
    getComputedStyle: () => ({ display: "block", visibility: "visible" }),
    performance: { now: () => now }, Date: { now: () => now }, console: { warn() {} },
    setTimeout: (fn, ms) => { now += Number(ms || 0); Promise.resolve().then(fn); return 1; },
    clearTimeout() {},
    fetch: async (url, opts) => {
      if (url.endsWith("/api/autopilot/send_intent")) {
        intentCount++;
        if (change === "before") model = "GPT-5 Instant";
        storage.set("last_did", JSON.parse(opts.body).delivery_id);
        return { json: async () => ({ ok: true, granted: true, guard:{allowed:true,version:"0.9.23.0",caps:"r1.atomic.instant.control",epoch:"a".repeat(64)} }) };
      }
      if (url.includes("/api/autopilot/poll?")) return { json: async () => ({ ok: true }) };
      throw Error("Unexpected fetch: " + url);
    },
  };
  vm.runInNewContext(hooks, ctx);
  if (change === "before") {
    await assert.rejects(ctx.testHooks.sendAndWaitForReply("Latency report", statusLbl, [], "REP-L", "REP-L", false), /RECOVERY_PENDING/);
    assert.equal(clickCount, 0);
    assert.equal(intentCount, 1);
    assert.equal(storage.get("nexus:reasoning_guard_v1:hold"), "MODEL_CHANGED");
    return;
  }
  const res = await ctx.testHooks.sendAndWaitForReply("Latency report", statusLbl, [], "REP-L", "REP-L", false);
  assert.equal(clickCount, 1, "latency=" + latencyMs + " must click once");
  assert.equal(requestSubmitCount, 0);
  assert.equal(enterCount, 0);
  assert.equal(intentCount, 1);
  if (change === "after") assert.equal(storage.get("nexus:reasoning_guard_v1:hold"), "REASONING");
  assert.equal(res.deliveryState, "DELIVERY_CONFIRMED");
  assert.equal(res.text, '{"status":"CONTINUE","missions":[]}');
}

(async () => {
  for (const sec of [2, 5, 15, 30, 60]) {
    await runLatencyCase(sec * 1000, false);
  }
  // Delayed DOM where draft lingers visually for 10s before turn mounts
  await runLatencyCase(10000, true);
  await runLatencyCase(2000, false, "before");
  await runLatencyCase(2000, false, "after");
})().catch(e => { console.error(e); process.exitCode = 1; });
"""
        _run_node(script, {}, timeout=45)

    def test_03_state_classification_never_false_confirms_without_verified_user_turn(self):
        script = r"""
"use strict";
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const {jsPath} = JSON.parse(fs.readFileSync(0, "utf8"));
const src = fs.readFileSync(jsPath, "utf8");
const hooks = src.replace(
  "  setTimeout(createBar, 1500);",
  "  guardEpoch='a'.repeat(64); globalThis.testHooks = { DELIVERY_STATES, classifyDeliveryState, verifyDeliveredTurn };"
);

const st = { url: "https://chatgpt.com/c/nx212-coord", composerText: "Msg\n\n[NEXUS delivery: REP-1]", hasComposer: true, reconnecting: false, limit: false, turns: [] };
const msgNode = (role, txt) => ({
  innerText: txt, textContent: txt, hidden: false,
  getAttribute: k => k === "data-message-author-role" ? role : "m1",
  getClientRects: () => [{}], querySelector: () => null, querySelectorAll: () => [], closest: () => null, matches: () => false,
});
const composer = {
  get value() { return st.composerText; },
  innerText: "", textContent: "",
  getClientRects: () => [{}], getAttribute: () => null, closest: () => null,
};
const doc = {
  querySelector: sel => (sel === "#prompt-textarea" && st.hasComposer) ? composer : null,
  querySelectorAll: sel => {
    if (sel.includes("reconnect") && st.reconnecting) return [{ innerText: "Reconnecting", textContent: "Reconnecting", getClientRects: () => [{}], closest: () => null, matches: () => false, querySelector: () => null, querySelectorAll: () => [] }];
    if (sel.includes('[role="alert"]') && st.limit) return [{ innerText: "Ai atins lungimea maximă permisă pentru această conversație", getClientRects: () => [{}], closest: () => null, querySelector: () => null }];
    if (sel.includes("data-message-author-role")) return st.turns;
    return [];
  },
};
const ctx = {
  document: doc,
  getComputedStyle: () => ({ display: "block", visibility: "visible" }),
  location: { get href() { return st.url; }, get pathname() { return new URL(st.url).pathname; } },
};
vm.runInNewContext(hooks, ctx);
const { DELIVERY_STATES, classifyDeliveryState, verifyDeliveredTurn } = ctx.testHooks;
const baseArgs = { attempted: true, expectedText: "Msg\n\n[NEXUS delivery: REP-1]", deliveryId: "REP-1", expectedOrigin: "https://chatgpt.com/c/nx212-coord" };

// 0. Not attempted
assert.equal(classifyDeliveryState({ ...baseArgs, attempted: false }), DELIVERY_STATES.NOT_ATTEMPTED);
// 1. Draft still present, no user turn yet -> SUBMIT_ATTEMPTED (not confirmed), timedOut -> DELIVERY_UNCERTAIN
assert.equal(classifyDeliveryState({ ...baseArgs }), DELIVERY_STATES.SUBMIT_ATTEMPTED);
assert.equal(classifyDeliveryState({ ...baseArgs, timedOut: true }), DELIVERY_STATES.DELIVERY_UNCERTAIN);
// 2. Draft disappeared without user turn -> DELIVERY_UNCERTAIN (never confirmed!)
st.composerText = "";
assert.equal(classifyDeliveryState({ ...baseArgs }), DELIVERY_STATES.DELIVERY_UNCERTAIN);
// 3. Manual modification of draft -> DELIVERY_UNCERTAIN
st.composerText = "Operator modified draft";
assert.equal(classifyDeliveryState({ ...baseArgs }), DELIVERY_STATES.DELIVERY_UNCERTAIN);
// 4. Composer missing / DOM changed -> DELIVERY_UNCERTAIN
st.hasComposer = false;
assert.equal(classifyDeliveryState({ ...baseArgs }), DELIVERY_STATES.DELIVERY_UNCERTAIN);
// 5. Reconnecting without turn -> DELIVERY_UNCERTAIN
st.hasComposer = true; st.composerText = "Msg\n\n[NEXUS delivery: REP-1]"; st.reconnecting = true;
assert.equal(classifyDeliveryState({ ...baseArgs }), DELIVERY_STATES.DELIVERY_UNCERTAIN);
// 6. Conversation limit without turn -> DELIVERY_UNCERTAIN
st.reconnecting = false; st.limit = true;
assert.equal(classifyDeliveryState({ ...baseArgs }), DELIVERY_STATES.DELIVERY_UNCERTAIN);
// 7. Verified turn on DIFFERENT conversation URL -> must NOT confirm!
st.limit = false;
st.turns = [msgNode("user", "Msg\n\n[NEXUS delivery: REP-1]")];
st.url = "https://chatgpt.com/c/other-chat";
assert.equal(verifyDeliveredTurn("Msg", "REP-1", "https://chatgpt.com/c/nx212-coord", st.url), null);
assert.equal(classifyDeliveryState({ ...baseArgs }), DELIVERY_STATES.DELIVERY_UNCERTAIN);
// 8. Verified turn on EXACT origin with full content + deliveryId -> DELIVERY_CONFIRMED!
st.url = "https://chatgpt.com/c/nx212-coord";
assert.equal(verifyDeliveredTurn("Msg", "REP-1", "https://chatgpt.com/c/nx212-coord", st.url).confirmed, true);
assert.equal(classifyDeliveryState({ ...baseArgs }), DELIVERY_STATES.DELIVERY_CONFIRMED);
"""
        _run_node(script, {})

    def test_04_adverse_dom_navigation_reconnect_draft_stay_or_vanish_and_replaced_button(self):
        script = r"""
"use strict";
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const {jsPath} = JSON.parse(fs.readFileSync(0, "utf8"));
const src = fs.readFileSync(jsPath, "utf8");
const hooks = src.replace(
  "  setTimeout(createBar, 1500);",
  "  guardEpoch='a'.repeat(64); globalThis.testHooks = { sendAndWaitForReply, clickSendButton, DELIVERY_STATES };"
);

async function runAdverse(scenario) {
  let now = 1000;
  let clickCount = 0;
  let currentUrl = "https://chatgpt.com/c/nx212-coord";
  let reconnecting = false;
  let replacedButton = false;
  const store = new Map();
  const turns = [];

  const sendBtn1 = {
    tagName: "BUTTON", isConnected: true, hidden: false, disabled: false,
    getAttribute: k => k === "data-testid" ? "send-button" : null,
    getClientRects: () => [{}], closest: () => null, focus() {}, dispatchEvent() {},
    click() {
      clickCount++;
      if (scenario === "draft_vanished") composer.value = "";
      if (scenario === "manual_edit_after_click") composer.value = "Operator changed manually";
      if (scenario === "reconnect") reconnecting = true;
      if (scenario === "nav_away") currentUrl = "https://chatgpt.com/c/other-chat";
    },
  };
  const sendBtn2 = { ...sendBtn1, click() { clickCount++; } };
  const form = {
    tagName: "FORM", isConnected: true, contains: () => true,
    querySelectorAll: sel => sel === "button" ? [replacedButton ? sendBtn2 : sendBtn1] : [],
    requestSubmit() { clickCount++; },
  };
  class Textarea {
    constructor() { this.tagName = "TEXTAREA"; this.value = ""; this.hidden = false; }
    getAttribute() { return null; }
    getClientRects() { return [{}]; }
    closest(sel) { return sel === "form" ? form : null; }
    focus() {} dispatchEvent() {}
  }
  const composer = new Textarea();
  const doc = {
    querySelector: sel => sel === "#prompt-textarea" ? composer : null,
    querySelectorAll: sel => {
      if (sel.includes("model-switcher-dropdown-button") || sel.startsWith('[data-testid="reasoning-effort"]'))
        return [{tagName:"BUTTON",getAttribute:k=>({"aria-pressed":"true","aria-controls":"prompt-textarea"})[k],innerText:sel.includes("reasoning-effort")?"Instant":"Instant"}];
      if (sel.includes("reconnect") && reconnecting) return [{ innerText: "Reconnecting", getClientRects: () => [{}], closest: () => null, matches: () => false, querySelector: () => null, querySelectorAll: () => [] }];
      if (sel.includes("data-message-author-role")) return turns;
      return [];
    },
  };
  const ctx = {
    document: doc,
    window: { HTMLTextAreaElement: Textarea, getSelection: () => ({ removeAllRanges(){}, addRange(){} }) },
    Event: class { constructor(type, opts) { this.type = type; Object.assign(this, opts); } },
    KeyboardEvent: class { constructor(type, opts) { this.type = type; Object.assign(this, opts); } },
    location: { get href() { return currentUrl; }, get pathname() { return new URL(currentUrl).pathname; } },
    sessionStorage: { getItem: k => store.get(k) ?? null, setItem: (k, v) => store.set(k, String(v)), removeItem: k => store.delete(k) },
    getComputedStyle: () => ({ display: "block", visibility: "visible" }),
    performance: { now: () => now }, Date: { now: () => now }, console: { warn() {} },
    setTimeout: (fn, ms) => { now += Number(ms || 0); Promise.resolve().then(fn); return 1; },
    clearTimeout() {},
    fetch: async (url) => {
      if (url.endsWith("/api/autopilot/send_intent")) {
        if (scenario === "replace_button_during_fence") {
          replacedButton = true;
          sendBtn1.isConnected = false;
        }
        return { json: async () => ({ ok: true, granted: true, guard:{allowed:true,version:"0.9.23.0",caps:"r1.atomic.instant.control",epoch:"a".repeat(64)} }) };
      }
      if (url.includes("/api/autopilot/poll?")) return { json: async () => ({ ok: true }) };
      throw Error("Unexpected fetch: " + url);
    },
  };
  vm.runInNewContext(hooks, ctx);
  const statusLbl = { textContent: "" };

  if (scenario === "replace_button_during_fence") {
    await assert.rejects(
      ctx.testHooks.sendAndWaitForReply("Button swap", statusLbl, [], "REP-SWAP", "REP-SWAP", false),
      /RECOVERY_PENDING: SEND_GUARD_CHANGED/
    );
    assert.equal(clickCount, 0);
    return;
  }
  await assert.rejects(
    ctx.testHooks.sendAndWaitForReply("Adverse test", statusLbl, [], "REP-ADV", "REP-ADV", false),
    scenario === "nav_away" ? /RECOVERY_PENDING: ORIGIN_CHANGED/ : /RECOVERY_PENDING/
  );
  assert.equal(clickCount, 1, "must never click more than once in scenario " + scenario);
  assert.equal(store.get("nexus_sent:/c/nx212-coord:REP-ADV"), "1");
}

(async () => {
  for (const s of ["draft_stays", "draft_vanished", "manual_edit_after_click", "reconnect", "nav_away", "replace_button_during_fence"]) {
    await runAdverse(s);
  }
})().catch(e => { console.error(e); process.exitCode = 1; });
"""
        _run_node(script, {}, timeout=45)

    def test_05_refresh_tab_reopen_late_reply_and_no_premature_operator_prompt(self):
        self._session_probe(False)

    def test_09_guard_standby_control_ingest(self):
        self._session_probe(True)

    def _session_probe(self, blocked):
        nx220_fixture.proof(self.bridge, COORD_URL)
        # End-to-end real LocalBridgeServer + SQLite + Orchestrator + simulated refresh & closed/reopened tab
        self.store.add_missions([
            {'id': 'NZ-LATE', 'agent': 'CODEX_1', 'scope': 'LOCAL_AND_GIT', 'prompt': 'Check late'}
        ], source='coordinator:test', auto_approve=True)
        self.store.mark_dispatched('NZ-LATE')
        self.store.record_result('NZ-LATE', 'Verified output [Issue #160](https://github.com/IoanNatanael/nazera/issues/160#issuecomment-1).')
        self.ap.step_once()
        rep = self.ap.pending_report
        rid = rep['id']

        reply_json = json.dumps({
            'status': 'CONTINUE',
            'ack': {'report_id': rid, 'mission_id': 'NZ-LATE', 'status': 'RECEIVED'},
            'missions': [{'id': 'NZ-NEXT', 'agent': 'WORKER_GPT_I', 'scope': 'REVIEW', 'prompt': 'Next after late recovery'}],
        })

        script = r"""
"use strict";
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const {jsPath, baseUrl, coordUrl, reportId, reportText, replyJson, blocked} = JSON.parse(fs.readFileSync(0, "utf8"));

function runTabSession(phase, initialStorage = {}) {
  let now = 10000;
  let pollFn = null, submit;
  const clicks = [];
  const statuses = [];
  const storage = new Map(Object.entries(initialStorage));
  const turns = [];
  let showCopy = true;
  const copyBtn = { disabled: false, hidden: false, getAttribute: k => k === "data-testid" ? "copy-turn-action-button" : null, getClientRects: () => [{}], closest: () => null };
  const makeTurn = (role, id, txt) => ({
    innerText: txt, textContent: txt, hidden: false,
    getAttribute: k => k === "data-message-author-role" ? role : k === "data-message-id" ? id : null,
    getClientRects: () => [{}], querySelector: () => null, closest: () => null, matches: () => false,
    querySelectorAll: sel => (showCopy && role === "assistant" && sel.includes("copy-turn")) ? [copyBtn] : [],
  });
  const sendBtn = {
    tagName: "BUTTON", isConnected: true, hidden: false, disabled: false,
    getAttribute: k => k === "data-testid" ? "send-button" : null,
    getClientRects: () => [{}], closest: () => null, focus() {}, dispatchEvent() {},
    click() {
      clicks.push(now);
      if (phase === "initial_slow_uncertain") {
        // Click happened on client, but DOM has not updated yet
        composer.value = "";
      }
    },
  };
  const form = { tagName: "FORM", isConnected: true, contains: () => true, querySelectorAll: sel => sel === "button" ? [sendBtn] : [] };
  class Textarea {
    constructor() { this.tagName = "TEXTAREA"; this.value = ""; this.hidden = false; }
    getAttribute() { return null; } getClientRects() { return [{}]; }
    closest(sel) { return sel === "form" ? form : null; } focus() {} dispatchEvent() {}
  }
  const composer = new Textarea();
  const statusEl = {
    _t: "", style: {},
    set textContent(v) { this._t = v; statuses.push(v); },
    get textContent() { return this._t; },
    addEventListener() {},
  };
  let barChildren = [];
  const doc = {
    body: { appendChild() {} },
    createElement: (tag) => {
      const n = { tagName: tag, style: {}, children: [], addEventListener() {}, appendChild(c) { this.children.push(c); return c; } };
      if (barChildren.length === 0) barChildren.push(n);
      return n;
    },
    addEventListener(name, fn) { if(name==="click" && fn.name==="markControlSubmission") submit=fn; },
    getElementById: () => null,
    querySelector: sel => sel === "#prompt-textarea" ? composer : null,
    querySelectorAll: sel => {
      if (blocked && sel.includes("model-switcher")) return [];
      if (blocked && sel.includes("alertdialog")) return [{innerText:"Quota reached"}];
      if (sel.includes("model-switcher-dropdown-button") || sel.startsWith('[data-testid="reasoning-effort"]'))
        return [{tagName:"BUTTON",getAttribute:k=>({"aria-pressed":"true","aria-controls":"prompt-textarea"})[k],innerText:sel.includes("reasoning-effort")?"Instant":"Instant"}];
      if (sel === '[data-message-author-role="user"]') return turns.filter(t => t.getAttribute("data-message-author-role") === "user");
      if (sel.includes("data-message-author-role")) return turns;
      return [];
    },
  };
  const env = {
    document: doc,
    window: { HTMLTextAreaElement: Textarea, addEventListener() {}, getSelection: () => ({ removeAllRanges(){}, addRange(){} }) },
    Event: class { constructor(type, opts) { this.type = type; Object.assign(this, opts); } },
    KeyboardEvent: class { constructor(type, opts) { this.type = type; Object.assign(this, opts); } },
    location: new URL(coordUrl),
    localStorage: { getItem: k => storage.get("L:" + k) ?? null, setItem: (k, v) => storage.set("L:" + k, String(v)), removeItem: k => storage.delete("L:" + k) },
    sessionStorage: { getItem: k => storage.get("S:" + k) ?? null, setItem: (k, v) => storage.set("S:" + k, String(v)), removeItem: k => storage.delete("S:" + k) },
    getComputedStyle: () => ({ display: "block", visibility: "visible" }),
    performance: { now: () => now }, Date: { now: () => Date.now() }, console: { warn() {} },
    setTimeout(fn, ms) {
      if (fn?.name === "createBar") {
        // Intercept third child created as statusLbl via createBar wrapper
        fn();
        return 1;
      }
      now += Number(ms || 0);
      Promise.resolve().then(fn);
      return 1;
    },
    clearTimeout() {},
    setInterval(fn) { if (fn?.name === "pollLoop") pollFn = fn; },
    fetch: (url, opts = {}) => fetch(baseUrl + new URL(url).pathname + new URL(url).search, opts),
  };
  vm.runInNewContext(fs.readFileSync(jsPath, "utf8"), env);
  return {
    poll: async (dt = 0) => { now += dt; await pollFn(); },
    decision: async (status, copy=true) => {
      showCopy = copy;
      if (status==="PAUSE" || status==="STOP") {
        composer.value="Independent control";
        submit({isTrusted:true,type:"click",target:{closest:()=>true}});
        composer.value="";
      }
      turns.push(makeTurn("user","q-"+status+copy,"Independent control"));
      if(status==="CONTINUE") await pollFn();
      turns.push(makeTurn("assistant","a-"+status+copy, JSON.stringify({status,missions:[]})));
      if (status==="STOP") {
        // Fresh content script, same session, both nodes already visible before /turn.
        assert.ok(env.sessionStorage.getItem("nx_pending_control_v1"));
        vm.runInNewContext(fs.readFileSync(jsPath, "utf8"), {...env,
          setTimeout(fn, ms) { return fn.name==="pollLoop" ? 1 : env.setTimeout(fn, ms); }
        });
      }
    },
    addTurnsNow: () => {
      turns.push(makeTurn("user", "u-orig", reportText.trim() + "\n\n[NEXUS delivery: " + reportId + "]"));
      turns.push(makeTurn("assistant", "a-orig", replyJson));
    },
    clicks: () => clicks.length,
    statusText: () => doc.body.children?.[0]?.textContent || "",
  };
}

(async () => {
  // Tab 1: clicks ONCE, ChatGPT does not reflect turn within idleLimit -> defers cleanly WITHOUT resending or demanding manual UI click
  const tab1 = runTabSession("initial_slow_uncertain");
  if (blocked) {
    await tab1.decision("CONTINUE",false);
    await tab1.poll(0);
    await tab1.poll(31000);
    for(const state of ["STOP","PAUSE","CONTINUE"]){
      await tab1.decision(state);
      await tab1.poll(0);
      await tab1.poll(9000);
      assert.equal(tab1.clicks(),0);
    }
    return;
  }
  await tab1.poll(0);
  assert.equal(tab1.clicks(), 1);

  // Simulate closing Tab 1 completely and opening brand new Tab 2 (fresh empty sessionStorage!) on same URL
  const tab2 = runTabSession("reopened_tab", {});
  // First poll: turn not mounted yet
  await tab2.poll(0);
  assert.equal(tab2.clicks(), 0, "reopened tab must NEVER re-click!");
  // User turn + late reply mount after 62s -> two stable polls (8s apart) recover automatically!
  tab2.addTurnsNow();
  await tab2.poll(62000);
  await tab2.poll(9000);
  assert.equal(tab2.clicks(), 0, "automatic history recovery must never re-click");
})().catch(e => { console.error(e); process.exitCode = 1; });
"""
        _run_node(script, {
            'blocked': blocked, 'baseUrl': f'http://127.0.0.1:{self.bridge.port}',
            'coordUrl': COORD_URL,
            'reportId': rid,
            'reportText': rep['text'],
            'replyJson': reply_json,
        }, timeout=30)

        if blocked:
            controls = [row[0] for row in self.store.db.execute(
                "SELECT detail FROM events WHERE event='GUARD_CONTROL' ORDER BY rowid")]
            self.assertEqual(controls, ['STOP','PAUSE','CONTINUE'])
            self.assertEqual(rep, self.ap.pending_report)
            self.assertFalse(self.store.get_setting('delivery_intent:'+rid))
            return
        # Verify server reconciled NZ-LATE -> REPORTED and imported NZ-NEXT once without manual action
        self.assertEqual(self.store.get('NZ-LATE')['state'], 'REPORTED')
        self.assertIsNotNone(self.store.get('NZ-NEXT'))
        self.assertEqual(self.store.get('NZ-NEXT')['state'], 'APPROVED')
        self.assertEqual(self.store.get_setting('report_reply:' + rid), hashlib.sha256(reply_json.encode()).hexdigest())
        self.assertIsNone(self.ap.pending_report)

    def test_06_two_concurrent_polls_and_restart_after_send_intent(self):
        # 1. Server-level concurrent /api/autopilot/send_intent race -> exactly 1 grant
        self.store.add_missions([
            {'id': 'NZ-RACE', 'agent': 'CODEX_1', 'scope': 'LOCAL_AND_GIT', 'prompt': 'Race check'}
        ], source='coordinator:test', auto_approve=True)
        self.store.mark_dispatched('NZ-RACE')
        self.store.record_result('NZ-RACE', 'Done cleanly')
        self.ap.step_once()
        rep = self.ap.pending_report
        rid = rep['id']

        for status in ("STOP", "PAUSE"):
            self.store.set_setting("coordinator_last_receipt", json.dumps({"control_status": status}))
            _, denied = self._http_post("/api/autopilot/send_intent", {
                "delivery_id": rid, "mission_id": rid, "conversation_url": COORD_URL})
            self.assertFalse(denied.get("granted"))
            self.assertEqual(self.ap.pending_report, rep)
            self.assertFalse(self.store.get_setting("delivery_intent:" + rid))
        self.store.set_setting("coordinator_last_receipt", json.dumps({"control_status": "CONTINUE"}))
        barrier = threading.Barrier(2)
        def fire():
            barrier.wait(timeout=5)
            return self._http_post('/api/autopilot/send_intent', {
                'delivery_id': rid, 'mission_id': rid, 'conversation_url': COORD_URL,
            })

        with ThreadPoolExecutor(max_workers=2) as pool:
            r1, r2 = [f.result(timeout=10) for f in (pool.submit(fire), pool.submit(fire))]
        grants = [r[1].get('granted') for r in (r1, r2)]
        self.assertEqual(sorted(grants), [False, True])

        # 2. Restart server & controller after send_intent -> recovery_only preserved, never resends
        self._restart()
        poll_after_restart = self._http_poll(COORD_URL, scan_reports='1')
        self.assertEqual(poll_after_restart['action'], 'send_report')
        self.assertEqual(poll_after_restart['report_id'], rid)
        self.assertTrue(poll_after_restart['intent_saved'])
        code, deny = self._http_post('/api/autopilot/send_intent', {
            'delivery_id': rid, 'mission_id': rid, 'conversation_url': COORD_URL,
        })
        self.assertEqual(code, 200)
        self.assertFalse(deny['granted'])

    def test_07_concurrent_worker_polls_and_stop_pause_during_delivery(self):
        # Worker mission M-W1 under concurrent polls & PAUSE/STOP gating
        self.store.add_missions([
            {'id': 'NZ-W1', 'agent': 'WORKER_GPT_I', 'scope': 'REVIEW', 'prompt': 'Check [Issue #160](https://github.com/IoanNatanael/nazera/issues/160)'}
        ], source='coordinator:test', auto_approve=True)

        p1 = self._http_poll(WORKER_URL)
        self.assertEqual(p1['action'], 'send_prompt')
        aid = p1['attempt_id']
        # Second poll while awaiting UI -> recovery_only or quiet without double dispatch
        p2 = self._http_poll(WORKER_URL, resume_attempt=aid, observe='0')
        self.assertEqual(p2['attempt_id'], aid)

        # PAUSE arrives before send_intent -> pre-click blocked cleanly
        self.store.set_setting('coordinator_last_receipt', json.dumps({'control_status': 'PAUSE'}))
        code, pause_deny = self._http_post('/api/autopilot/send_intent', {
            'delivery_id': aid, 'mission_id': 'NZ-W1', 'conversation_url': WORKER_URL,
        })
        self.assertEqual(code, 400)
        self.assertFalse(pause_deny['ok'])

        # Resume CONTINUE -> single send_intent granted
        self.store.set_setting('coordinator_last_receipt', json.dumps({'control_status': 'CONTINUE'}))
        code, ok_permit = self._http_post('/api/autopilot/send_intent', {
            'delivery_id': aid, 'mission_id': 'NZ-W1', 'conversation_url': WORKER_URL,
        })
        self.assertEqual((code, ok_permit['granted']), (200, True))

        # Subsequent STOP mid-wait -> poll heartbeat reports autopilot=False & requeue marks UNCERTAIN with attempts=1
        self.ap.enabled = False
        self.store.set_setting('coordinator_last_receipt', json.dumps({'control_status': 'STOP'}))
        hb = self._http_poll(WORKER_URL, heartbeat='1', stage='WAITING_COMPLETION', mission_id='NZ-W1', delivery_id=aid)
        self.assertFalse(hb['autopilot'])
        self._http_post('/api/worker/requeue', {
            'id': 'NZ-W1', 'attempt_id': aid, 'conversation_url': WORKER_URL,
            'error': 'Livrare incertă: STOP în timpul așteptării',
        })
        row = self.store.get('NZ-W1')
        self.assertEqual((row['state'], row['attempts']), ('UNCERTAIN', 1))
        # Even after re-enabling autopilot, UNCERTAIN NZ-W1 is NEVER auto-redispatched
        self.ap.enabled = True
        self.store.set_setting('coordinator_last_receipt', json.dumps({'control_status': 'CONTINUE'}))
        self.assertIsNone(self.store.next_for_agent('WORKER_GPT_I', claim=True))
        self.assertEqual(self.store.get('NZ-W1')['attempts'], 1)

    def test_08_worker_and_sync_and_dialog_github_rich_url_pills_all_paths(self):
        script = r"""
"use strict";
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const {jsPath} = JSON.parse(fs.readFileSync(0, "utf8"));
const src = fs.readFileSync(jsPath, "utf8");
const hooks = src.replace(
  "  setTimeout(createBar, 1500);",
  "  guardEpoch='a'.repeat(64); globalThis.testHooks = { sendAndWaitForReply, composerDraftMatches, verifyDeliveredTurn };"
);

for (const [mid, did, rawPrompt] of [
  ["NZ-WORK-1", "NZ-WORK-1-ATT-1", "Worker task [Issue #160](https://github.com/IoanNatanael/nazera/issues/160#issuecomment-1)"],
  ["SYNC-111", "SYNC-111", "SYNC check blocker NZ-006 [Issue #160](https://github.com/IoanNatanael/nazera/issues/160)"],
  ["DLG-222", "DLG-222", "Dialog check [PR #161](https://github.com/IoanNatanael/nazera/pull/161)"],
]) {
  let clicks = 0;
  let innerDivHtml = "";
  const turns = [];
  const store = new Map();
  const copyBtn = { disabled: false, hidden: false, getAttribute: k => k === "data-testid" ? "copy-turn-action-button" : null, getClientRects: () => [{}], closest: () => null };
  const makeTurn = (role, id, txt) => ({
    innerText: txt, textContent: txt, hidden: false,
    getAttribute: k => k === "data-message-author-role" ? role : k === "data-message-id" ? id : null,
    getClientRects: () => [{}], querySelector: () => null, closest: () => null, matches: () => false,
    querySelectorAll: sel => (role === "assistant" && sel.includes("copy-turn")) ? [copyBtn] : [],
  });
  const composer = {
    tagName: "DIV", hidden: false, _children: [],
    get innerHTML() { return innerDivHtml; },
    set innerHTML(v) { innerDivHtml = v; if (!v) this._children = []; },
    get innerText() { return this._children.map(p => p.innerText).join("\n"); },
    get textContent() { return this.innerText; },
    appendChild(p) { this._children.push(p); },
    getAttribute: k => k === "id" ? "prompt-textarea" : k === "contenteditable" ? "true" : null,
    getClientRects: () => [{}],
    closest: sel => sel === "form" ? form : null,
    focus() {},
    dispatchEvent() {},
  };
  const sendBtn = {
    tagName: "BUTTON", isConnected: true, hidden: false, disabled: false,
    getAttribute: k => k === "id" ? "composer-submit-button" : k === "aria-label" ? "Trimiteți promptul" : null,
    getClientRects: () => [{}], closest: () => null, focus() {}, dispatchEvent() {},
    click() {
      clicks++;
      const full = rawPrompt + "\n\n[NEXUS delivery: " + did + "]";
      composer._children = [];
      turns.push(makeTurn("user", "u-" + mid, full));
      turns.push(makeTurn("assistant", "a-" + mid, '{"status":"CONTINUE","missions":[]}'));
    },
  };
  const form = { tagName: "FORM", isConnected: true, contains: () => true, querySelectorAll: sel => sel === "button" ? [sendBtn] : [] };
  const doc = {
    createElement: (tag) => {
      const el = { tagName: tag.toUpperCase(), _children: [], get innerText() { return this._children.map(c => c.nodeValue || "").join(""); }, appendChild(c) { this._children.push(c); } };
      return el;
    },
    createTextNode: (t) => ({ nodeType: 3, nodeValue: t }),
    querySelector: sel => sel === "#prompt-textarea" ? composer : null,
    querySelectorAll: sel => {
      if (sel.includes("model-switcher-dropdown-button") || sel.startsWith('[data-testid="reasoning-effort"]'))
        return [{tagName:"BUTTON",getAttribute:k=>({"aria-pressed":"true","aria-controls":"prompt-textarea"})[k],innerText:sel.includes("reasoning-effort")?"Instant":"Instant"}];
      if (sel === '[data-message-author-role="user"]') return turns.filter(t => t.getAttribute("data-message-author-role") === "user");
      if (sel.includes("data-message-author-role")) return turns;
      return [];
    },
  };
  let now = 1000;
  const ctx = {
    document: doc,
    window: { HTMLTextAreaElement: function() {}, getSelection: () => ({ removeAllRanges(){}, addRange(){} }) },
    Event: class { constructor(type, opts) { this.type = type; Object.assign(this, opts); } },
    KeyboardEvent: class { constructor(type, opts) { this.type = type; Object.assign(this, opts); } },
    InputEvent: class { constructor(type, opts) { this.type = type; Object.assign(this, opts); } },
    location: { href: "https://chatgpt.com/c/nx212-path", pathname: "/c/nx212-path" },
    sessionStorage: { getItem: k => store.get(k) ?? null, setItem: (k, v) => store.set(k, String(v)), removeItem: k => store.delete(k) },
    getComputedStyle: () => ({ display: "block", visibility: "visible" }),
    performance: { now: () => now }, Date: { now: () => now }, console: { warn() {} },
    setTimeout: (fn, ms) => { now += Number(ms || 0); Promise.resolve().then(fn); return 1; },
    clearTimeout() {},
    fetch: async (url) => {
      if (url.endsWith("/api/autopilot/send_intent")) return { json: async () => ({ ok: true, granted: true, guard:{allowed:true,version:"0.9.23.0",caps:"r1.atomic.instant.control",epoch:"a".repeat(64)} }) };
      if (url.includes("/api/autopilot/poll?")) return { json: async () => ({ ok: true }) };
      throw Error("Unexpected fetch: " + url);
    },
  };
  vm.runInNewContext(hooks, ctx);
  // Async invoke via IIFE synchronously collected before return
  globalThis.__pending = (globalThis.__pending || []).concat(
    ctx.testHooks.sendAndWaitForReply(rawPrompt, { textContent: "" }, [], mid, did, false).then(res => {
      assert.equal(clicks, 1);
      assert.equal(res.deliveryState, "DELIVERY_CONFIRMED");
    })
  );
}
Promise.all(globalThis.__pending).catch(e => { console.error(e); process.exitCode = 1; });
"""
        _run_node(script, {})


if __name__ == '__main__':
    unittest.main()
