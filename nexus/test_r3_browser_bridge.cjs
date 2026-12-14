const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const script = fs.readFileSync(path.join(__dirname, "browser_bridge", "content.js"), "utf8");
const hooks = script.replace(
  "  setTimeout(createBar, 1500);",
  "  globalThis.testHooks = { sentTurn, deliverReportReply };",
);
assert.notEqual(hooks, script);

function message(role, text, id) {
  return {
    innerText: text,
    querySelector: () => null,
    getAttribute: (name) => ({
      "data-message-author-role": role,
      "data-message-id": id,
    })[name],
  };
}

function bridgeWithMessages(messages = []) {
  const context = { document: { querySelectorAll: () => messages } };
  vm.runInNewContext(hooks, context);
  return context.testHooks;
}

test("recovery requires the whole prompt and only accepts a following assistant turn", () => {
  const prompt = "Same beginning. Current instructions. Same ending.\n\n[NEXUS delivery: REP-2]";
  const previous = message("assistant", "historical answer", "old");
  const user = message("user", prompt, "u2");
  const messages = [previous, user];
  const { sentTurn } = bridgeWithMessages(messages);

  assert.equal(sentTurn(prompt).previousId, "old");
  assert.equal(sentTurn(prompt).reply, null);
  assert.equal(sentTurn(prompt.replace("Current", "Different")), null);
  assert.equal(sentTurn(prompt.replace("REP-2", "REP-1")), null);

  const reply = message("assistant", "current answer", "new");
  messages.push(reply);
  assert.equal(sentTurn(prompt).reply, reply);
  messages.push(message("user", "newer user turn", "u3"));
  assert.equal(sentTurn(prompt), null);
});

test("interrupted ingest prevents ack, and retry saves the reply before ack", async () => {
  const { deliverReportReply } = bridgeWithMessages();
  const calls = [];
  let interrupted = true;
  const api = async (endpoint, options) => {
    calls.push(endpoint);
    assert.equal(JSON.parse(options.body).report_id, "REP-2");
    if (interrupted) throw new Error("network disconnected");
    return { ok: true };
  };
  await assert.rejects(deliverReportReply(api, "REP-2", "decisions"), /disconnected/);
  assert.deepEqual(calls, ["/api/coordinator/ingest"]);

  interrupted = false;
  await deliverReportReply(api, "REP-2", "decisions");
  assert.deepEqual(calls.slice(1), ["/api/coordinator/ingest", "/api/autopilot/report_ack"]);
});

test("a negative acknowledgement cannot be treated as delivery", async () => {
  const { deliverReportReply } = bridgeWithMessages();
  const api = async (endpoint) => ({ ok: endpoint === "/api/coordinator/ingest" });
  await assert.rejects(deliverReportReply(api, "REP-2", "decisions"), /Confirmarea raportului/);
});
