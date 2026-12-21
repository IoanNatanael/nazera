"""NX-219 Activity B P1 security regressions: strict URL path/query/fragment & unverifiable destination checks."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from nexus_orchestrator import AutopilotController, OrchestratorStore

NEXUS_DIR = Path(__file__).resolve().parent
CONTENT_JS = NEXUS_DIR / "browser_bridge" / "content.js"


def _run_node_bridge_probe(js_body: str) -> dict:
    script = f"""
const fs = require("fs");
const vm = require("vm");
const src = fs.readFileSync({json.dumps(str(CONTENT_JS))}, "utf8");

function sliceFn(name) {{
  const idx = src.indexOf("function " + name + "(");
  if (idx < 0) throw new Error("Missing function " + name);
  const parenEnd = src.indexOf(") {{", idx);
  if (parenEnd < 0) throw new Error("Missing body for " + name);
  let i = parenEnd + 2;
  let depth = 0;
  for (; i < src.length; i++) {{
    if (src[i] === "{{") depth++;
    else if (src[i] === "}}") {{
      depth--;
      if (depth === 0) return src.slice(idx, i + 1);
    }}
  }}
  throw new Error("Unclosed function " + name);
}}

const ctx = {{
  URL,
  location: {{ href: "https://chatgpt.com/c/6b294303-eb74-83ed-a0fe-0ed4da401649" }},
  _turns: [],
  allMessages() {{ return ctx._turns; }},
  messageRole(n) {{ return n && n._role; }},
  messageId(n) {{ return (n && n._msgId) || ""; }},
  visible(n) {{ return Boolean(n && n._visible !== false); }},
  extractMessageText(n) {{ return (n && n.innerText) || ""; }},
  deliverySuperseded() {{ return false; }},
  normalizeConversationUrl(u) {{ return String(u || "").split("?")[0].replace(/\\/+$/, ""); }},
}};
vm.createContext(ctx);
const helpers = [
  "normalizePrompt",
  "isShortenedUrlLabel",
  "hasHttpLinkNode",
  "logicalDomTexts",
  "composerLogicalTexts",
  "normalizeDraftUrlSpacing",
  "canonicalizeProseMirrorLinks",
  "composerDraftMatches",
  "userNodeMatchesPrompt",
  "verifyDeliveredTurn",
  "sentTurn",
  "historicalTurn",
].map(sliceFn).join("\\n");
vm.runInContext(helpers, ctx);

function textNode(v) {{ return {{ nodeType: 3, nodeValue: v }}; }}
function elem(tag, attrs, children) {{
  const map = attrs || {{}};
  const kids = children || [];
  const text = kids.map((c) => (c.nodeType === 3 ? c.nodeValue : c.innerText || c.textContent || "")).join("");
  return {{
    nodeType: 1,
    tagName: tag.toUpperCase(),
    childNodes: kids,
    innerText: text,
    textContent: text,
    getAttribute(k) {{ return Object.prototype.hasOwnProperty.call(map, k) ? map[k] : null; }},
    querySelector(sel) {{
      if (sel === ".whitespace-pre-wrap" && map.class === "whitespace-pre-wrap") return this;
      for (const c of kids) {{
        if (c && c.nodeType === 1 && c.querySelector) {{
          const r = c.querySelector(sel);
          if (r) return r;
        }}
      }}
      return null;
    }},
  }};
}}
ctx.textNode = textNode;
ctx.elem = elem;

const result = (() => {{
{js_body}
}})();
process.stdout.write(JSON.stringify(result));
"""
    proc = subprocess.run(
        ["node", "-e", script],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=20,
        check=True,
    )
    return json.loads(proc.stdout)


class NX219SecurityLinkTests(unittest.TestCase):
    def test_rejects_url_path_case_difference_across_draft_delivery_history(self):
        res = _run_node_bridge_probe(r"""
const origin = "https://chatgpt.com/c/6b294303-eb74-83ed-a0fe-0ed4da401649";
const repId = "REP-nx219case1";
const assistant = Object.assign(elem("div", {}, [textNode('{"status":"CONTINUE","missions":[]}')]), { _role: "assistant", _msgId: "a1" });

// 1a. ProseMirror collapsed pair [Label]\([URL1](URL2)) where URL2 differs in path case
const expectedMd = "Vezi [Issue #153](https://github.com/IoanNatanael/nazera/issues/153).";
const fullMd = expectedMd + "\n\n[NEXUS delivery: " + repId + "]";
const pmCaseDiff = elem("div", { class: "whitespace-pre-wrap" }, [
  textNode(
    "Vezi [Issue #153]\\([https://github.com/IoanNatanael/nazera/issues/153]" +
    "(https://github.com/ioannatanael/nazera/issues/153)).\n\n[NEXUS delivery: " + repId + "]"
  ),
]);
const pmDraft = elem("div", {}, [
  textNode(
    "Vezi [Issue #153]\\([https://github.com/IoanNatanael/nazera/issues/153]" +
    "(https://github.com/ioannatanael/nazera/issues/153))."
  ),
]);
const draftRejectPm = ctx.composerDraftMatches(pmDraft.innerText, expectedMd, pmDraft);
ctx._turns = [Object.assign(elem("div", {}, [pmCaseDiff]), { _role: "user", _msgId: "u1" }), assistant];
const verifyRejectPm = ctx.verifyDeliveredTurn(expectedMd, repId, origin, origin);
const sentRejectPm = ctx.sentTurn(fullMd, repId);
const histRejectPm = ctx.historicalTurn(expectedMd, repId, { report: true });

// 1b. Anchor href differs only by path case while label is uppercase URL
const expectedBare = "URL exact: https://github.com/IoanNatanael/nazera/issues/153";
const fullBare = expectedBare + "\n\n[NEXUS delivery: " + repId + "]";
const anchorCaseBody = elem("div", { class: "whitespace-pre-wrap" }, [
  textNode("URL exact: "),
  elem("a", { href: "https://github.com/ioannatanael/nazera/issues/153" }, [
    textNode("https://github.com/IoanNatanael/nazera/issues/153"),
  ]),
  textNode("\n\n[NEXUS delivery: " + repId + "]"),
]);
const anchorCaseDraft = elem("div", {}, [
  textNode("URL exact: "),
  elem("a", { href: "https://github.com/ioannatanael/nazera/issues/153" }, [
    textNode("https://github.com/IoanNatanael/nazera/issues/153"),
  ]),
]);
const draftRejectAnchor = ctx.composerDraftMatches(anchorCaseDraft.innerText, expectedBare, anchorCaseDraft);
ctx._turns = [Object.assign(elem("div", {}, [anchorCaseBody]), { _role: "user", _msgId: "u2" }), assistant];
const verifyRejectAnchor = ctx.verifyDeliveredTurn(expectedBare, repId, origin, origin);
const sentRejectAnchor = ctx.sentTurn(fullBare, repId);
const histRejectAnchor = ctx.historicalTurn(expectedBare, repId, { report: true });

// 1c. Bare ProseMirror markdown [URL_UPPER](URL_lower)
const pmBareCaseBody = elem("div", { class: "whitespace-pre-wrap" }, [
  textNode(
    "URL exact: [https://github.com/IoanNatanael/nazera/issues/153]" +
    "(https://github.com/ioannatanael/nazera/issues/153)\n\n[NEXUS delivery: " + repId + "]"
  ),
]);
ctx._turns = [Object.assign(elem("div", {}, [pmBareCaseBody]), { _role: "user", _msgId: "u3" }), assistant];
const verifyRejectBarePm = ctx.verifyDeliveredTurn(expectedBare, repId, origin, origin);

return {
  draftRejectPm,
  verifyRejectPm: Boolean(verifyRejectPm),
  sentRejectPm: Boolean(sentRejectPm),
  histRejectPm: Boolean(histRejectPm),
  draftRejectAnchor,
  verifyRejectAnchor: Boolean(verifyRejectAnchor),
  sentRejectAnchor: Boolean(sentRejectAnchor),
  histRejectAnchor: Boolean(histRejectAnchor),
  verifyRejectBarePm: Boolean(verifyRejectBarePm),
};
""")
        for k, v in res.items():
            self.assertFalse(v, f"Expected False for {k}, got True")

    def test_rejects_query_and_fragment_differences_accepts_exact(self):
        res = _run_node_bridge_probe(r"""
const origin = "https://chatgpt.com/c/6b294303-eb74-83ed-a0fe-0ed4da401649";
const repId = "REP-nx219qf1";
const assistant = Object.assign(elem("div", {}, [textNode('{"status":"CONTINUE","missions":[]}')]), { _role: "assistant", _msgId: "a1" });
const expected = "Check [Ticket](https://github.com/IoanNatanael/nazera/issues/153?tab=Timeline#Comment-7) and bare https://github.com/IoanNatanael/nazera?view=Full#Top.";
const full = expected + "\n\n[NEXUS delivery: " + repId + "]";

// Exact match across both anchor + bare representations (pill + markdown)
const exactDraft = elem("div", {}, [
  textNode("Check "),
  elem("a", { href: "https://github.com/IoanNatanael/nazera/issues/153?tab=Timeline#Comment-7" }, [textNode("Ticket")]),
  textNode(" and bare "),
  elem("a", { href: "https://github.com/IoanNatanael/nazera?view=Full#Top" }, [textNode("github.com/IoanNatanael/nazera?view=Full#Top")]),
  textNode("."),
]);
const exactDraftOk = ctx.composerDraftMatches(exactDraft.innerText, expected, exactDraft);

const exactBody = elem("div", { class: "whitespace-pre-wrap" }, [
  textNode("Check [Ticket]\\([https://github.com/IoanNatanael/nazera/issues/153?tab=Timeline#Comment-7](https://github.com/IoanNatanael/nazera/issues/153?tab=Timeline#Comment-7)) and bare [https://github.com/IoanNatanael/nazera?view=Full#Top](https://github.com/IoanNatanael/nazera?view=Full#Top).\n\n[NEXUS delivery: " + repId + "]"),
]);
ctx._turns = [Object.assign(elem("div", {}, [exactBody]), { _role: "user", _msgId: "u_ok" }), assistant];
const exactVerifyOk = Boolean(ctx.verifyDeliveredTurn(expected, repId, origin, origin));
const exactSentOk = Boolean(ctx.sentTurn(full, repId));
const exactHistOk = Boolean(ctx.historicalTurn(expected, repId, { report: true }));

// Tampered query case/value (?tab=timeline or ?tab=Files)
const diffQueryDraft = elem("div", {}, [
  textNode("Check "),
  elem("a", { href: "https://github.com/IoanNatanael/nazera/issues/153?tab=timeline#Comment-7" }, [textNode("Ticket")]),
  textNode(" and bare "),
  elem("a", { href: "https://github.com/IoanNatanael/nazera?view=Full#Top" }, [textNode("github.com/IoanNatanael/nazera?view=Full#Top")]),
  textNode("."),
]);
const diffQueryDraftRejected = !ctx.composerDraftMatches(diffQueryDraft.innerText, expected, diffQueryDraft);

// Tampered fragment (#Comment-7 -> #comment-7 or #Other) in ProseMirror pair
const diffFragBody = elem("div", { class: "whitespace-pre-wrap" }, [
  textNode("Check [Ticket]\\([https://github.com/IoanNatanael/nazera/issues/153?tab=Timeline#Comment-7](https://github.com/IoanNatanael/nazera/issues/153?tab=Timeline#comment-7)) and bare [https://github.com/IoanNatanael/nazera?view=Full#Top](https://github.com/IoanNatanael/nazera?view=Full#Top).\n\n[NEXUS delivery: " + repId + "]"),
]);
ctx._turns = [Object.assign(elem("div", {}, [diffFragBody]), { _role: "user", _msgId: "u_frag" }), assistant];
const diffFragVerifyRejected = !ctx.verifyDeliveredTurn(expected, repId, origin, origin);
const diffFragSentRejected = !ctx.sentTurn(full, repId);
const diffFragHistRejected = !ctx.historicalTurn(expected, repId, { report: true });

// Tampered query in bare URL pair
const diffBareQueryBody = elem("div", { class: "whitespace-pre-wrap" }, [
  textNode("Check [Ticket]\\([https://github.com/IoanNatanael/nazera/issues/153?tab=Timeline#Comment-7](https://github.com/IoanNatanael/nazera/issues/153?tab=Timeline#Comment-7)) and bare [https://github.com/IoanNatanael/nazera?view=Full#Top](https://github.com/IoanNatanael/nazera?view=Compact#Top).\n\n[NEXUS delivery: " + repId + "]"),
]);
ctx._turns = [Object.assign(elem("div", {}, [diffBareQueryBody]), { _role: "user", _msgId: "u_bq" }), assistant];
const diffBareQueryRejected = !ctx.verifyDeliveredTurn(expected, repId, origin, origin);

return {
  exactDraftOk,
  exactVerifyOk,
  exactSentOk,
  exactHistOk,
  diffQueryDraftRejected,
  diffFragVerifyRejected,
  diffFragSentRejected,
  diffFragHistRejected,
  diffBareQueryRejected,
};
""")
        for k, v in res.items():
            self.assertTrue(v, f"Expected True for {k}, got False")

    def test_rejects_relative_javascript_and_missing_href_destinations(self):
        res = _run_node_bridge_probe(r"""
const origin = "https://chatgpt.com/c/6b294303-eb74-83ed-a0fe-0ed4da401649";
const repId = "REP-nx219rel1";
const assistant = Object.assign(elem("div", {}, [textNode('{"status":"CONTINUE"}')]), { _role: "assistant", _msgId: "a1" });
const expected = "Vezi https://github.com/IoanNatanael/nazera/issues/153";
const full = expected + "\n\n[NEXUS delivery: " + repId + "]";

const cases = {
  relative: elem("div", { class: "whitespace-pre-wrap" }, [
    textNode("Vezi "),
    elem("a", { href: "/IoanNatanael/nazera/issues/153" }, [textNode("https://github.com/IoanNatanael/nazera/issues/153")]),
  ]),
  javascript: elem("div", { class: "whitespace-pre-wrap" }, [
    textNode("Vezi "),
    elem("a", { href: "javascript:void(0)" }, [textNode("https://github.com/IoanNatanael/nazera/issues/153")]),
  ]),
  missingHref: elem("div", { class: "whitespace-pre-wrap" }, [
    textNode("Vezi "),
    elem("a", {}, [textNode("https://github.com/IoanNatanael/nazera/issues/153")]),
  ]),
};

const out = {};
for (const [name, body] of Object.entries(cases)) {
  out[name + "_draft"] = !ctx.composerDraftMatches(body.innerText, expected, body);
  const msgBody = elem("div", { class: "whitespace-pre-wrap" }, [...body.childNodes, textNode("\n\n[NEXUS delivery: " + repId + "]")]);
  ctx._turns = [Object.assign(elem("div", {}, [msgBody]), { _role: "user", _msgId: "u_" + name }), assistant];
  out[name + "_verify"] = !ctx.verifyDeliveredTurn(expected, repId, origin, origin);
  out[name + "_sent"] = !ctx.sentTurn(full, repId);
  out[name + "_hist"] = !ctx.historicalTurn(expected, repId, { report: true });
}

// Scheme+host case insensitivity stays valid only when path/query/fragment match strictly
const hostCaseBody = elem("div", { class: "whitespace-pre-wrap" }, [
  textNode("Vezi "),
  elem("a", { href: "HTTPS://GITHUB.COM/IoanNatanael/nazera/issues/153" }, [textNode("https://github.com/IoanNatanael/nazera/issues/153")]),
]);
// Expecting lowercase scheme+host with exact case path:
const expectedExactHostPath = "Vezi https://github.com/IoanNatanael/nazera/issues/153";
// Note logicalDomTexts emits rawHref as-is, so canonicalizeProseMirrorLinks normalizes scheme+host only on bare pair
const hostPairBody = elem("div", { class: "whitespace-pre-wrap" }, [
  textNode("Vezi [HTTPS://GITHUB.COM/IoanNatanael/nazera/issues/153](https://github.com/IoanNatanael/nazera/issues/153)"),
]);
out["schemeHostCaseValid"] = ctx.composerDraftMatches(hostPairBody.innerText, expectedExactHostPath, hostPairBody);
return out;
""")
        for k, v in res.items():
            self.assertTrue(v, f"Expected True for {k}, got False")

    def test_zero_retransmit_after_send_intent(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = OrchestratorStore(Path(tmp) / "orch")
            try:
                ap = AutopilotController(store, background=False)
                ap.enabled = True
                rid = "REP-nx219-noretry"
                origin = "https://chatgpt.com/c/6b294303-eb74-83ed-a0fe-0ed4da401649"
                self.assertTrue(store.claim_send_intent(rid, origin))
                self.assertFalse(store.claim_send_intent(rid, origin))
            finally:
                store.close()


if __name__ == "__main__":
    unittest.main()
