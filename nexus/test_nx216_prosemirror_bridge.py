"""NX-216 focused regressions: Browser Bridge 0.9.22.9 ProseMirror link canonicalization and href integrity."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from nexus_orchestrator import AutopilotController, OrchestratorStore
from nexus_rotation import VERSION as ROTATION_VERSION

NEXUS_DIR = Path(__file__).resolve().parent
CONTENT_JS = NEXUS_DIR / "browser_bridge" / "content.js"
MANIFEST_JSON = NEXUS_DIR / "browser_bridge" / "manifest.json"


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

const verMatch = src.match(/const BRIDGE_VERSION = "([^"]+)";/);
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
ctx.BRIDGE_VERSION = verMatch ? verMatch[1] : "";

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


class NX216ProseMirrorBridgeTests(unittest.TestCase):
    def test_version_coherent_0_9_22_9(self):
        manifest = json.loads(MANIFEST_JSON.read_text(encoding="utf-8"))
        self.assertEqual(manifest["version"], "0.9.22.9")
        self.assertEqual(ROTATION_VERSION, "0.9.22.9")
        self.assertIn('const BRIDGE_VERSION = "0.9.22.9";', CONTENT_JS.read_text(encoding="utf-8"))

    def test_prosemirror_live_format_and_multi_link_mixed(self):
        res = _run_node_bridge_probe(r"""
const origin = "https://chatgpt.com/c/6b294303-eb74-83ed-a0fe-0ed4da401649";
const repId = "REP-nx216live1";
const expectedSingle =
  "PROBA LIVE [GITHUB_MARKDOWN_LINK].\n" +
  "Referință verificată: [Issue #153](https://github.com/IoanNatanael/nazera/issues/153).";
const fullSingle = expectedSingle + "\n\n[NEXUS delivery: " + repId + "]";

// Exact ProseMirror serialization observed live in ChatGPT user bubble (with newlines)
const pmBody = elem("div", { class: "whitespace-pre-wrap" }, [
  textNode(
    "PROBA LIVE [GITHUB_MARKDOWN_LINK].\n" +
    "Referință verificată: [Issue #153]\\\n" +
    "([https://github.com/IoanNatanael/nazera/issues/153]\n" +
    "(https://github.com/IoanNatanael/nazera/issues/153)).\n\n" +
    "[NEXUS delivery: " + repId + "]"
  ),
]);
const userSingle = Object.assign(elem("div", {}, [pmBody]), { _role: "user", _msgId: "u1" });
const assistantSingle = Object.assign(
  elem("div", {}, [textNode('{"status":"CONTINUE","missions":[]}')]),
  { _role: "assistant", _msgId: "a1" }
);
ctx._turns = [userSingle, assistantSingle];
const verifiedSingle = ctx.verifyDeliveredTurn(expectedSingle, repId, origin, origin);
const sentSingle = ctx.sentTurn(fullSingle, repId);
const histCheck = { report: true };
const histSingle = ctx.historicalTurn(expectedSingle, repId, histCheck);

// Multi-link mixed: ProseMirror escaped link + rich anchor pill + bare URL + prose
const repId2 = "REP-nx216multi2";
const expectedMulti =
  "Referințe multiple: [Issue #153](https://github.com/IoanNatanael/nazera/issues/153), " +
  "[Raport NX-214](https://github.com/IoanNatanael/nazera/issues/153#issuecomment-7896486437) " +
  "și URL simplu https://github.com/IoanNatanael/nazera în text mixt.";
const multiBody = elem("div", { class: "whitespace-pre-wrap" }, [
  textNode(
    "Referințe multiple: [Issue #153]\\([https://github.com/IoanNatanael/nazera/issues/153]" +
    "(https://github.com/IoanNatanael/nazera/issues/153)), "
  ),
  elem("a", { href: "https://github.com/IoanNatanael/nazera/issues/153#issuecomment-7896486437" }, [
    textNode("Raport NX-214"),
  ]),
  textNode(" și URL simplu "),
  elem("a", { href: "https://github.com/IoanNatanael/nazera" }, [
    textNode("github.com/IoanNatanael/nazera"),
  ]),
  textNode(" în text mixt.\n\n[NEXUS delivery: " + repId2 + "]"),
]);
const userMulti = Object.assign(elem("div", {}, [multiBody]), { _role: "user", _msgId: "u2" });
const assistantMulti = Object.assign(
  elem("div", {}, [textNode('{"status":"CONTINUE","missions":[]}')]),
  { _role: "assistant", _msgId: "a2" }
);
ctx._turns = [userMulti, assistantMulti];
const verifiedMulti = ctx.verifyDeliveredTurn(expectedMulti, repId2, origin, origin);
const histMulti = ctx.historicalTurn(expectedMulti, repId2, { report: true });

return {
  version: ctx.BRIDGE_VERSION,
  singleConfirmed: Boolean(verifiedSingle && verifiedSingle.confirmed),
  sentSingleOk: Boolean(sentSingle && sentSingle.reply === assistantSingle),
  histSingleOk: Boolean(histSingle && histSingle.msgId === "a1"),
  multiConfirmed: Boolean(verifiedMulti && verifiedMulti.confirmed),
  histMultiOk: Boolean(histMulti && histMulti.msgId === "a2"),
};
""")
        self.assertEqual(res["version"], "0.9.22.9")
        self.assertTrue(res["singleConfirmed"])
        self.assertTrue(res["sentSingleOk"])
        self.assertTrue(res["histSingleOk"])
        self.assertTrue(res["multiConfirmed"])
        self.assertTrue(res["histMultiOk"])

    def test_rejects_modified_url_spoofed_href_wrong_delivery_id_and_backslash_tamper(self):
        res = _run_node_bridge_probe(r"""
const origin = "https://chatgpt.com/c/6b294303-eb74-83ed-a0fe-0ed4da401649";
const repId = "REP-nx216neg1";
const expected = "Referință: [Issue #153](https://github.com/IoanNatanael/nazera/issues/153).";
const assistant = Object.assign(elem("div", {}, [textNode('{"status":"CONTINUE"}')]), { _role: "assistant", _msgId: "a1" });

// 1. Same label, different real href in anchor
const spoofLabelBody = elem("div", { class: "whitespace-pre-wrap" }, [
  textNode("Referință: "),
  elem("a", { href: "https://evil.example/nazera/issues/153" }, [textNode("Issue #153")]),
  textNode(".\n\n[NEXUS delivery: " + repId + "]"),
]);
ctx._turns = [Object.assign(elem("div", {}, [spoofLabelBody]), { _role: "user", _msgId: "u1" }), assistant];
const spoofLabel = ctx.verifyDeliveredTurn(expected, repId, origin, origin);

// 2. Same visible URL text inside anchor, different real href
const spoofHrefBody = elem("div", { class: "whitespace-pre-wrap" }, [
  textNode("Referință: [Issue #153]("),
  elem("a", { href: "https://evil.example/nazera/issues/153" }, [
    textNode("https://github.com/IoanNatanael/nazera/issues/153"),
  ]),
  textNode(").\n\n[NEXUS delivery: " + repId + "]"),
]);
ctx._turns = [Object.assign(elem("div", {}, [spoofHrefBody]), { _role: "user", _msgId: "u2" }), assistant];
const spoofHref = ctx.verifyDeliveredTurn(expected, repId, origin, origin);

// 3. Mismatched ProseMirror pair [URL1](URL2)
const mismatchPmBody = elem("div", { class: "whitespace-pre-wrap" }, [
  textNode(
    "Referință: [Issue #153]\\([https://github.com/IoanNatanael/nazera/issues/153]" +
    "(https://evil.example/nazera/issues/153)).\n\n[NEXUS delivery: " + repId + "]"
  ),
]);
ctx._turns = [Object.assign(elem("div", {}, [mismatchPmBody]), { _role: "user", _msgId: "u3" }), assistant];
const mismatchPm = ctx.verifyDeliveredTurn(expected, repId, origin, origin);

// 4. Wrong delivery_id
const validPmBody = elem("div", { class: "whitespace-pre-wrap" }, [
  textNode(
    "Referință: [Issue #153]\\([https://github.com/IoanNatanael/nazera/issues/153]" +
    "(https://github.com/IoanNatanael/nazera/issues/153)).\n\n[NEXUS delivery: REP-other999]"
  ),
]);
ctx._turns = [Object.assign(elem("div", {}, [validPmBody]), { _role: "user", _msgId: "u4" }), assistant];
const wrongIdVerify = ctx.verifyDeliveredTurn(expected, repId, origin, origin);
const wrongIdHist = ctx.historicalTurn(expected, repId, { report: true });

// 5. Arbitrary backslash in prose must NOT be stripped
const bsExpected = "Path C:foo bar";
const bsBody = elem("div", { class: "whitespace-pre-wrap" }, [
  textNode("Path C:\\foo bar\n\n[NEXUS delivery: " + repId + "]"),
]);
ctx._turns = [Object.assign(elem("div", {}, [bsBody]), { _role: "user", _msgId: "u5" }), assistant];
const backslashTamper = ctx.verifyDeliveredTurn(bsExpected, repId, origin, origin);

return {
  spoofLabel: Boolean(spoofLabel),
  spoofHref: Boolean(spoofHref),
  mismatchPm: Boolean(mismatchPm),
  wrongIdVerify: Boolean(wrongIdVerify),
  wrongIdHist: Boolean(wrongIdHist),
  backslashTamper: Boolean(backslashTamper),
};
""")
        self.assertFalse(res["spoofLabel"])
        self.assertFalse(res["spoofHref"])
        self.assertFalse(res["mismatchPm"])
        self.assertFalse(res["wrongIdVerify"])
        self.assertFalse(res["wrongIdHist"])
        self.assertFalse(res["backslashTamper"])

    def test_no_retransmit_after_send_intent_preserved(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        store = OrchestratorStore(Path(tmp.name) / "orch")
        self.addCleanup(store.close)
        ap = AutopilotController(store, background=False)
        ap.enabled = True
        rid = "REP-nx216-noretry"
        origin = "https://chatgpt.com/c/6b294303-eb74-83ed-a0fe-0ed4da401649"
        self.assertTrue(store.claim_send_intent(rid, origin))
        # Second claim for same delivery_id must be rejected (zero retransmit)
        self.assertFalse(store.claim_send_intent(rid, origin))


if __name__ == "__main__":
    unittest.main()
