"""NX-214 focused regressions: F01 Browser Bridge 0.9.22.8, F02 Antigravity 1.6.1/1.5.32, F04 Codex Windows sandbox."""
from types import SimpleNamespace
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

import nexus_antigravity_admission as admission
import nexus_antigravity_executor as agy_exec
import nexus_antigravity_quota as quota
import nexus_orchestrator as no
from nexus_opencode_project import Result
from nexus_rotation import VERSION as ROTATION_VERSION


NEXUS_DIR = Path(__file__).resolve().parent
CONTENT_JS = NEXUS_DIR / "browser_bridge" / "content.js"
MANIFEST_JSON = NEXUS_DIR / "browser_bridge" / "manifest.json"


def _run_bridge_node(snippet: str) -> dict:
    script = f"""
const fs = require('fs');
const vm = require('vm');
const src = fs.readFileSync({json.dumps(str(CONTENT_JS))}, 'utf8');

class FakeNode {{
  constructor(tag, attrs = {{}}, children = [], text = '') {{
    this.nodeType = tag === '#text' ? 3 : 1;
    this.tagName = tag === '#text' ? undefined : tag.toUpperCase();
    this.nodeValue = tag === '#text' ? text : null;
    this._attrs = {{ ...attrs }};
    this.childNodes = children;
    this._children = children;
    this.hidden = false;
    this.parentElement = null;
    for (const c of children) {{ if (c && typeof c === 'object') c.parentElement = this; }}
  }}
  getAttribute(k) {{ return Object.prototype.hasOwnProperty.call(this._attrs, k) ? this._attrs[k] : null; }}
  get innerText() {{
    if (this.nodeType === 3) return this.nodeValue || '';
    return (this.childNodes || []).map(c => c.innerText || '').join('');
  }}
  get textContent() {{ return this.innerText; }}
  get childElementCount() {{ return (this.childNodes || []).filter(c => c.nodeType === 1).length; }}
  closest(sel) {{ return null; }}
  contains(other) {{
    if (other === this) return true;
    return (this.childNodes || []).some(c => c && typeof c.contains === 'function' && c.contains(other));
  }}
  querySelector(sel) {{
    const all = this.querySelectorAll(sel);
    return all[0] || null;
  }}
  querySelectorAll(sel) {{
    const out = [];
    const match = (n) => {{
      if (n.nodeType !== 1) return false;
      for (const part of sel.split(',').map(s => s.trim())) {{
        if (part === '.whitespace-pre-wrap' && (n._attrs.class || '').includes('whitespace-pre-wrap')) return true;
        if (part === '[data-message-author-role="user"]' && n._attrs['data-message-author-role'] === 'user') return true;
        if (part === '[data-message-author-role="assistant"]' && n._attrs['data-message-author-role'] === 'assistant') return true;
        if (part === '[data-message-author-role]' && n._attrs['data-message-author-role']) return true;
        if (part === '[data-content-search-unit-key]' && n._attrs['data-content-search-unit-key']) return true;
        if (part === 'a, button' && (n.tagName === 'A' || n.tagName === 'BUTTON')) return true;
      }}
      return false;
    }};
    const walk = (n) => {{
      for (const c of (n.childNodes || [])) {{
        if (match(c)) out.push(c);
        walk(c);
      }}
    }};
    walk(this);
    return out;
  }}
}}

const txt = (s) => new FakeNode('#text', {{}}, [], s);
const el = (tag, attrs, children) => new FakeNode(tag, attrs, children);

const state = {{ turns: [] }};
const document = {{
  querySelectorAll(sel) {{
    if (sel.includes('data-message-author-role="user"') && sel.includes('data-message-author-role="assistant"')) {{
      return state.turns;
    }}
    if (sel === '[data-message-author-role="user"]') {{
      return state.turns.filter(n => n.getAttribute('data-message-author-role') === 'user');
    }}
    return [];
  }},
  querySelector() {{ return null; }},
  addEventListener() {{}},
}};

const sandbox = {{
  console, URL, Set, Map, Promise, JSON, Object, Array, String, Number, Boolean, RegExp, Error,
  setTimeout: () => 0, clearTimeout: () => {{}}, setInterval: () => 0, clearInterval: () => {{}},
  performance: {{ now: () => 1000 }},
  location: {{ href: 'https://chatgpt.com/c/nx214-test-chat', origin: 'https://chatgpt.com', pathname: '/c/nx214-test-chat' }},
  sessionStorage: {{ getItem: () => null, setItem: () => {{}}, removeItem: () => {{}} }},
  document,
  window: {{ addEventListener: () => {{}} }},
  getComputedStyle: () => ({{ display: 'block', visibility: 'visible' }}),
  FakeNode, txt, el, state,
}};

const instrumented = src.replace(
  'setTimeout(createBar, 1500);',
  'globalThis.__nx214 = {{ BRIDGE_VERSION, composerDraftMatches, userNodeMatchesPrompt, verifyDeliveredTurn, historicalTurn, sentTurn }};'
);
vm.runInNewContext(instrumented, sandbox);
const api = sandbox.__nx214;
const res = (() => {{
{snippet}
}})();
process.stdout.write(JSON.stringify(res));
"""
    proc = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=15)
    return json.loads(proc.stdout)


class F01BrowserBridgeMarkdownTests(unittest.TestCase):
    def test_bridge_version_09228_coherent(self):
        manifest = json.loads(MANIFEST_JSON.read_text(encoding="utf-8"))
        self.assertEqual(manifest["version"], "0.9.23.0")
        self.assertEqual(ROTATION_VERSION, "0.9.23.0")
        self.assertIn('const BRIDGE_VERSION = "0.9.23.0";', CONTENT_JS.read_text(encoding="utf-8"))

    def test_markdown_anchor_rich_pill_multiple_links_and_mixed_text(self):
        res = _run_bridge_node("""
const deliveryId = 'REP-nx214md01';
const prompt = [
  'Raport NEXUS:',
  'Vezi [Issue #153](https://github.com/IoanNatanael/nazera/issues/153) si [Issue #160](https://github.com/IoanNatanael/nazera/issues/160#issuecomment-7876843613).',
  'URL simplu: https://github.com/IoanNatanael/nazera/issues/157',
  `[NEXUS delivery: ${deliveryId}]`,
].join('\\n\\n');

// Case 1: User turn where Markdown links rendered as <a>label</a> and bare URL as shortened pill
const userMixed = el('div', { 'data-message-author-role': 'user', 'data-message-id': 'u1' }, [
  el('div', { class: 'whitespace-pre-wrap' }, [
    txt('Raport NEXUS:\\n\\nVezi '),
    el('a', { href: 'https://github.com/IoanNatanael/nazera/issues/153' }, [txt('Issue #153')]),
    txt(' si [Issue #160]('),
    el('a', { href: 'https://github.com/IoanNatanael/nazera/issues/160#issuecomment-7876843613' }, [txt('github.com/IoanNatanael/nazera/issues/160...')]),
    txt(').\\n\\nURL simplu: '),
    el('a', { href: 'https://github.com/IoanNatanael/nazera/issues/157' }, [txt('github.com/IoanNatanael/nazera/issues/157')]),
    txt(`\\n\\n[NEXUS delivery: ${deliveryId}]`),
  ]),
]);
const asst = el('div', { 'data-message-author-role': 'assistant', 'data-message-id': 'a1' }, [txt('{"status":"CONTINUE"}')]);
state.turns = [userMixed, asst];

const verified = api.verifyDeliveredTurn(prompt, deliveryId, 'https://chatgpt.com/c/nx214-test-chat');
const histCheck = { report: true };
const hist = api.historicalTurn(prompt.replace(`\\n\\n[NEXUS delivery: ${deliveryId}]`, ''), deliveryId, histCheck);
const sent = api.sentTurn(prompt, deliveryId);

// Case 2: Composer with rich URL pill + anchor matches draft
const draftOk = api.composerDraftMatches(userMixed.innerText, prompt, userMixed.querySelector('.whitespace-pre-wrap'));

// Case 3: Negative — wrong URL must NEVER match
const badUrlUser = el('div', { 'data-message-author-role': 'user', 'data-message-id': 'u2' }, [
  el('div', { class: 'whitespace-pre-wrap' }, [
    txt('Raport NEXUS:\\n\\nVezi '),
    el('a', { href: 'https://github.com/IoanNatanael/nazera/issues/999' }, [txt('Issue #153')]),
    txt(' si [Issue #160]('),
    el('a', { href: 'https://github.com/IoanNatanael/nazera/issues/160#issuecomment-7876843613' }, [txt('github.com/IoanNatanael/nazera/issues/160...')]),
    txt(').\\n\\nURL simplu: '),
    el('a', { href: 'https://github.com/IoanNatanael/nazera/issues/157' }, [txt('github.com/IoanNatanael/nazera/issues/157')]),
    txt(`\\n\\n[NEXUS delivery: ${deliveryId}]`),
  ]),
]);
state.turns = [badUrlUser, asst];
const badUrlVerified = api.verifyDeliveredTurn(prompt, deliveryId, 'https://chatgpt.com/c/nx214-test-chat');
const badHistCheck = { report: true };
const badHist = api.historicalTurn(prompt.replace(`\\n\\n[NEXUS delivery: ${deliveryId}]`, ''), deliveryId, badHistCheck);

// Case 4: Negative — wrong label must NEVER match
const badLabelUser = el('div', { 'data-message-author-role': 'user', 'data-message-id': 'u3' }, [
  el('div', { class: 'whitespace-pre-wrap' }, [
    txt('Raport NEXUS:\\n\\nVezi '),
    el('a', { href: 'https://github.com/IoanNatanael/nazera/issues/153' }, [txt('Issue #999')]),
    txt(' si [Issue #160]('),
    el('a', { href: 'https://github.com/IoanNatanael/nazera/issues/160#issuecomment-7876843613' }, [txt('github.com/IoanNatanael/nazera/issues/160...')]),
    txt(').\\n\\nURL simplu: '),
    el('a', { href: 'https://github.com/IoanNatanael/nazera/issues/157' }, [txt('github.com/IoanNatanael/nazera/issues/157')]),
    txt(`\\n\\n[NEXUS delivery: ${deliveryId}]`),
  ]),
]);
state.turns = [badLabelUser, asst];
const badLabelVerified = api.verifyDeliveredTurn(prompt, deliveryId, 'https://chatgpt.com/c/nx214-test-chat');

// Case 5: Negative — wrong origin must NEVER match
state.turns = [userMixed, asst];
const badOriginVerified = api.verifyDeliveredTurn(prompt, deliveryId, 'https://chatgpt.com/c/other-chat');

return {
  version: api.BRIDGE_VERSION,
  verified: Boolean(verified && verified.confirmed && verified.userMsgId === 'u1'),
  histOk: Boolean(hist && hist.msgId === 'a1'),
  sentOk: Boolean(sent && sent.reply === asst),
  draftOk,
  badUrlRejected: badUrlVerified === null && badHist === null && badHistCheck.reason === 'PROMPT_MISMATCH',
  badLabelRejected: badLabelVerified === null,
  badOriginRejected: badOriginVerified === null,
};
""")
        self.assertEqual(res["version"], "0.9.23.0")
        self.assertTrue(res["verified"])
        self.assertTrue(res["histOk"])
        self.assertTrue(res["sentOk"])
        self.assertTrue(res["draftOk"])
        self.assertTrue(res["badUrlRejected"])
        self.assertTrue(res["badLabelRejected"])
        self.assertTrue(res["badOriginRejected"])


class F02Antigravity161Tests(unittest.TestCase):
    SAMPLE_161 = {
        "conversation_id": "",
        "status": "SUCCESS",
        "response": "Gemini Models\tWeekly Limit Remaining\t49%\t2026-12-23T13:54:57Z\n",
        "duration_seconds": 0,
        "num_turns": 0,
        "usage": {"input_tokens": 0, "output_tokens": 0, "thinking_tokens": 0, "cache_read_tokens": 0, "total_tokens": 0},
        "command": {
            "name": "usage",
            "data": {
                "description": "Shared limits",
                "groups": [
                    {
                        "name": "Gemini Models",
                        "buckets": [
                            {"id": "gemini-weekly", "name": "Weekly Limit Remaining", "window": "weekly", "remaining_fraction": 0.494, "reset_time": "2026-12-23T13:54:57Z"},
                            {"id": "gemini-5h", "name": "Five Hour Limit Remaining", "window": "5h", "remaining_fraction": 0.657, "reset_time": "2026-12-21T02:28:39Z"},
                        ],
                    },
                    {
                        "name": "Claude and GPT models",
                        "buckets": [
                            {"id": "3p-weekly", "name": "Weekly Limit Remaining", "window": "weekly", "remaining_fraction": 1},
                            {"id": "3p-5h", "name": "Five Hour Limit Remaining", "window": "5h", "remaining_fraction": 1},
                        ],
                    },
                ],
            },
        },
    }

    def test_parse_161_valid_usage_and_balances(self):
        raw = json.dumps(self.SAMPLE_161).encode("utf-8")
        obs = quota.parse_usage(raw, observed_at=1797800000.0)
        self.assertEqual(obs.reason, "OBSERVED")
        self.assertEqual(obs.billing, "UNKNOWN")
        bal = quota.balances(obs, now=1797800100.0)
        self.assertEqual(bal, {"gemini": "POSITIVE_BALANCE", "3p": "POSITIVE_BALANCE"})

    def test_incomplete_or_missing_reset_fails_closed(self):
        # Partial remaining_fraction (< 1.0) with omitted reset_time MUST fail closed
        bad = json.loads(json.dumps(self.SAMPLE_161))
        del bad["command"]["data"]["groups"][0]["buckets"][0]["reset_time"]
        obs = quota.parse_usage(json.dumps(bad).encode("utf-8"), observed_at=1797800000.0)
        self.assertEqual(obs.reason, "INVALID_USAGE")
        self.assertEqual(quota.balances(obs, now=1797800100.0), {"gemini": "UNKNOWN", "3p": "UNKNOWN"})

        # Missing second group MUST fail closed
        missing_group = json.loads(json.dumps(self.SAMPLE_161))
        missing_group["command"]["data"]["groups"] = missing_group["command"]["data"]["groups"][:1]
        obs2 = quota.parse_usage(json.dumps(missing_group).encode("utf-8"), observed_at=1797800000.0)
        self.assertEqual(obs2.reason, "INVALID_USAGE")

        # Non-bytes input MUST fail closed
        self.assertEqual(quota.parse_usage(json.dumps(self.SAMPLE_161), observed_at=1797800000.0).reason, "OUTPUT_LIMIT_OR_TYPE")

    def test_supported_versions_and_unknown_version_fail_closed(self):
        self.assertTrue(quota.is_supported_version("1.5.32"))
        self.assertTrue(quota.is_supported_version("1.6.1"))
        for bad in ("1.5.31", "1.6.0", "1.6.2", "2.0.0", "", None):
            self.assertFalse(quota.is_supported_version(bad))
            self.assertEqual(quota.read_usage("agy", verified_version=bad).reason, "UNVERIFIED_VERSION")

    def test_pin_validation_161_vs_1532_and_cross_mismatch(self):
        with tempfile.TemporaryDirectory() as td:
            fake_exe = Path(td) / "agy.exe"
            fake_exe.write_bytes(b"nx214-fake-agy-161")
            fake_sha = hashlib.sha256(fake_exe.read_bytes()).hexdigest()
            with patch.dict(admission.PILOT_EXE_PINS, {"1.6.1": fake_sha}):
                env_ok = {
                    "NEXUS_AGY_QUOTA_VERSION": "1.6.1",
                    "NEXUS_AGY_QUOTA_EXE": str(fake_exe),
                    "NEXUS_AGY_QUOTA_SHA256": fake_sha,
                }
                self.assertEqual(admission.native_cli(env_ok), fake_exe.resolve())

                # Cross-version pin mismatch (1.5.32 with 1.6.1 hash) MUST fail closed
                env_cross = dict(env_ok, NEXUS_AGY_QUOTA_VERSION="1.5.32")
                with self.assertRaisesRegex(ValueError, "AGY_EXECUTABLE_PIN"):
                    admission.native_cli(env_cross)

                # Unknown version MUST fail closed
                env_unk = dict(env_ok, NEXUS_AGY_QUOTA_VERSION="1.6.9")
                with self.assertRaisesRegex(ValueError, "AGY_VERSION_PIN"):
                    admission.native_cli(env_unk)

    def test_executor_normalize_accepts_161_blocked_result(self):
        job = {"mission_id": "NX214-T", "attempt_id": "NX214-T-ATT-1"}
        res = Result(
            "BLOCKED", "NONE", True, agy_exec.BLOCKER,
            cli_version="1.6.1", provider="antigravity",
            evidence={"mission_id": "NX214-T", "attempt_id": "NX214-T-ATT-1", "launch_started": False},
        )
        norm = agy_exec.normalize_result(res, job)
        self.assertEqual(norm.status, "BLOCKED")
        self.assertTrue(norm.fallback_safe)


class F04CodexWindowsSandboxTests(unittest.TestCase):
    def test_windows_sandbox_elevated_flag_preserves_sandbox_and_ignore_user_config(self):
        captured = {}

        def fake_runner(args, **kwargs):
            captured["args"] = list(args)
            return subprocess.CompletedProcess(args, 0, stdout=b'{"type":"thread.started","thread_id":"01a295b3-0000-0000-0000-000000000001"}\n', stderr=b"")

        with tempfile.TemporaryDirectory() as td, \
             patch.object(no, "find_codex", return_value="codex.exe"), \
             patch.object(no, "os", SimpleNamespace(name="nt", environ=no.os.environ)):
            store = no.OrchestratorStore(td)
            self.addCleanup(store.close)
            store.set_setting("manual_codex_policy", "ALLOW")
            store.set_setting("codex_1_profile_dir", td)
            store.set_setting("codex_1_account_id", "synthetic-1")
            from nexus_executor_resources import ResourceRegistry
            ResourceRegistry(store).configure_codex_profile('CODEX_1', td, account_id='synthetic-1', identity_verified=True)
            no.run_codex_mission("Check file", workspace=td, sandbox="workspace-write", runner=fake_runner,
                                 policy_store=store)
            store.close()

        args = captured["args"]
        self.assertIn("--ignore-user-config", args)
        self.assertIn("--ask-for-approval", args)
        self.assertIn("never", args)
        self.assertIn("--sandbox", args)
        self.assertIn("workspace-write", args)
        self.assertIn('windows.sandbox="elevated"', args)


if __name__ == "__main__":
    unittest.main()
