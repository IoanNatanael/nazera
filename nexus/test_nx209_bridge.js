// Real content.js in an isolated JS context. No real tab, extension or provider.
// The parent test supplies a disposable bridge on an ephemeral loopback port.
"use strict";
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const {port, origin, report, text, scenario} = JSON.parse(fs.readFileSync(0, "utf8"));
assert(Number.isInteger(port) && port > 0 && port < 65536 && port !== 8765);

async function run() {
  let now = 100, poll, busy = false;
  const posts = [], errors = [], cache = new Map();
  function element(role, id, innerText = "") {
    return {role, id, innerText, style: {}, children: [],
      getAttribute(k) {
        return k === "data-message-author-role" ? role : k === "data-message-id" ? this.id : null;
      },
      appendChild(child) { this.children.push(child); },
      addEventListener() {}, closest() { return null; }, querySelector() { return null; },
      querySelectorAll() { return []; }
    };
  }
  const composer = element(), copy = element(null, null, "Copy");
  const user = element("user", "prompt", report.text.trim() + "\n\n[NEXUS delivery: " + report.id + "]");
  const turns = [element("assistant", "old", "Previous"), user];
  const reply = element("assistant", "new", text), article = element();
  reply.closest = sel => sel.startsWith("article,") ? article : null;
  article.querySelectorAll = sel => {
    if (sel === "[data-message-author-role]") return [reply];
    if (sel.includes("copy-turn-action") && scenario !== "noCopy") return [copy];
    return [];
  };
  const doc = {
    body: element(), createElement: () => element(), addEventListener() {}, getElementById() { return null; },
    querySelector: sel => sel === "#prompt-textarea" ? composer : null,
    querySelectorAll(sel) {
      if (sel === '[data-message-author-role="user"]') return turns.filter(t => t.role === "user");
      if (sel.startsWith('[data-message-author-role="user"],')) return turns;
      if (sel.includes("thinking") && busy) return [element(null, null, "Thinking...")];
      return [];
    }
  };
  const storage = {getItem: k => cache.get(k) ?? null, setItem: (k,v) => cache.set(k,v),
                   removeItem: k => cache.delete(k)};
  const env = {
    document: doc, window: {addEventListener() {}}, location: new URL(origin),
    localStorage: storage, sessionStorage: storage, performance: {now: () => now},
    setTimeout(fn) { if (fn.name === "createBar") fn(); }, clearTimeout() {},
    setInterval(fn) { if (fn.name === "pollLoop") poll = fn; },
    fetch: async (url, opts = {}) => {
      const u = new URL(url);
      if (u.pathname === "/api/coordinator/ingest") posts.push(JSON.parse(opts.body));
      else if (u.pathname !== "/api/autopilot/poll") {
        errors.push(u.pathname);
        throw Error("Unexpected route");
      }
      return fetch("http://127.0.0.1:" + port + u.pathname + u.search,
                   {...opts, redirect: "error", signal: AbortSignal.timeout(4000)});
    }
  };
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, "browser_bridge", "content.js"), "utf8"), env);
  const tick = async ms => { now += ms; await poll(); };
  await tick(0); // periodic history scan, before the answer is present
  if (scenario === "ambiguous") turns.push(element("user", "dup", user.innerText));
  if (scenario === "wrongPrompt") user.innerText = "Altered " + user.innerText;
  turns.push(reply);
  await tick(3000);
  if (scenario === "busy") {
    busy = true;
    await tick(10000);
    busy = false;
    await tick(3000);
    reply.id = "final";
    await tick(9000);
    assert.equal(posts.length, 0);
    await tick(9000);
  } else {
    await tick(3000);
    await tick(3000);
    if (scenario === "exact") assert.equal(posts.length, 0, "generic watcher won the race");
    await tick(3000);
    await tick(3000);
  }
  assert.deepEqual(errors, []);
  if (["exact", "busy"].includes(scenario)) {
    assert.equal(posts.length, 1, doc.body.children[0].children[2].textContent);
    const body = posts[0];
    assert.equal(body.historical, true);
    assert.equal(body.source_delivery, report.id);
    assert.equal(body.report_id, report.id);
    assert.equal(body.prompt, report.text);
    assert.equal(body.text, text);
    assert.equal(body.msg_id, reply.id);
    assert.equal(body.prev_msg_id, "old");
    assert.equal(body.conversation_url, origin);
  } else {
    assert(!posts.some(b => b.historical), "ambiguous turn presented as historical");
  }
}
run().catch(e => { console.error(e); process.exitCode = 1; });
