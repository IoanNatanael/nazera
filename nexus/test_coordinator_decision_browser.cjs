const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");
const script = fs.readFileSync(path.join(__dirname, "browser_bridge", "content.js"), "utf8");
const hooks = script.replace("  setTimeout(createBar, 1500);", "  globalThis.testHooks = { coordinatorReceiptLabel, isComposerSendButton };");
const context = {};
vm.runInNewContext(hooks, context);
const label = context.testHooks.coordinatorReceiptLabel;
const isComposerSendButton = context.testHooks.isComposerSendButton;
const button = (attrs = {}) => ({ getAttribute: (name) => attrs[name] || null });
test("resume label reports missing mission without suggesting a dispatch", () => {
    assert.equal(label({ok:true,decision:{message:"Reluare: nicio misiune nouă · lipsesc din registru: M-044"}}),
      "Reluare: nicio misiune nouă · lipsesc din registru: M-044");
});
test("duplicate receipt is explicit", () => {
    assert.equal(label({ok:true,deduplicated:true,decision:{message:"Coordonator: așteptare"}}),
      "Deja recepționat · Coordonator: așteptare");
});
test("old bridge fallback uses actual additions, not parsed count", () => {
    assert.equal(label({ok:true,parsed:2,added:[],skipped:["M-1","M-2"]}),
      "Recepționat · 0 noi · 2 existente");
});
test("errors are not displayed as successful receipts", () => {
    assert.equal(label({ok:false,error:"Offline"}),"Offline");
});
test("ChatGPT send button is recognized by current and alternate selectors", () => {
    for (const candidate of [
        button({"data-testid":"send-button"}),
        button({"data-testid":"composer-send-button"}),
        button({"aria-label":"Send prompt"}),
        button({"aria-label":"Send message"}),
        button({"aria-label":"Trimite"}),
        button({title:"Trimite mesajul"}),
    ]) assert.equal(isComposerSendButton(candidate), true);
});
test("ChatGPT non-send controls are not mistaken for the send button", () => {
    assert.equal(isComposerSendButton(button({"aria-label":"Stop generating"})), false);
    assert.equal(isComposerSendButton(button({"aria-label":"Start a new chat"})), false);
});
