const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, 'browser_bridge', 'content.js'), 'utf8');
const hooks = source.replace(
  '  setTimeout(createBar, 1500);',
  '  globalThis.testHooks = { messageRole, messageId, extractMessageText, latestAssistant, lastAssistantText, lastAssistantMsgId, completionEvidence, sentTurn, isComposerSendButton, visible };'
);
assert.notEqual(hooks, source);

function makeNode(attrs = {}, text = '', children = []) {
  const node = {
    tagName: attrs.tag || 'DIV',
    innerText: text,
    textContent: text,
    parentElement: null,
    childElementCount: children.length,
    getAttribute: (k) => (k in attrs ? attrs[k] : null),
    getClientRects: () => (attrs._zeroRect ? [] : [{}]),
    closest: (sel) => {
      let cur = node;
      while (cur) {
        if (cur._matches && cur._matches(sel)) return cur;
        cur = cur.parentElement;
      }
      return null;
    },
    matches: (sel) => Boolean(node._matches && node._matches(sel)),
    contains: (other) => {
      let cur = other;
      while (cur) {
        if (cur === node) return true;
        cur = cur.parentElement;
      }
      return false;
    },
    querySelector: (sel) => node.querySelectorAll(sel)[0] || null,
    querySelectorAll: (sel) => {
      const out = [];
      const walk = (n) => {
        for (const c of n._children || []) {
          if (c._matches && c._matches(sel)) out.push(c);
          walk(c);
        }
      };
      walk(node);
      return out;
    },
    _children: children,
  };
  for (const c of children) c.parentElement = node;
  return node;
}

test('detects modern 2026 ChatGPT DOM messages, IDs, clean text, Copy and Feedback controls', () => {
  const userInner = makeNode({ 'data-content-search-unit-key': 'u1:0:user' }, 'Genereaza JSON\n\n[NEXUS delivery: REP-9]');
  const userOuter = makeNode({ 'data-chatgpt-search-unit-key': 'u1:0:user', 'data-accepted-prompt-id': 'u1' }, 'Genereaza JSON\n\n[NEXUS delivery: REP-9]', [userInner]);

  const bodyNode = makeNode({ 'data-response-body': 'msg-acc9' }, '{"missions":[{"id":"M-046"}]}');
  bodyNode._matches = (s) => s.includes('data-response-body');
  const copyBtn = makeNode({ tag: 'BUTTON', 'aria-label': 'Copiază' });
  copyBtn._matches = (s) => s.includes('Copiază') || s.includes('button');
  const fbBtn = makeNode({ tag: 'BUTTON', 'aria-label': 'Feedback' });
  fbBtn._matches = (s) => s.includes('Feedback') || s.includes('button');
  const actionBar = makeNode({ 'data-markdown-copy': 'exclude' }, '', [copyBtn, fbBtn]);
  actionBar._matches = (s) => s.includes('exclude');

  const assistantOuter = makeNode(
    {
      'data-final-response': '',
      'data-chatgpt-assistant-response': '',
      'data-chatgpt-search-unit-key': 'u1:2:assistant',
      'data-chatgpt-search-message-ids': 'msg-acc9 msg-acc9',
    },
    'ChatGPT a spus:\n\n{"missions":[{"id":"M-046"}]}',
    [bodyNode, actionBar]
  );
  assistantOuter._matches = (s) => s.includes('data-chatgpt-assistant-response') || s.includes('data-chatgpt-search-unit-key');
  const turnWrapper = makeNode({}, '', [assistantOuter]);
  assistantOuter.parentElement = turnWrapper;

  const composer = makeNode({ contenteditable: 'true', role: 'textbox', 'aria-label': 'Începe să scrii' });

  const document = {
    querySelectorAll: (sel) => {
      if (sel.includes('data-message-author-role')) return [];
      if (sel.includes('data-chatgpt-search-unit-key')) return [userOuter, userInner, assistantOuter];
      return [];
    },
    querySelector: (sel) => (sel.includes('textbox') ? composer : null),
  };

  const ctx = { document, getComputedStyle: () => ({ display: 'block', visibility: 'visible' }) };
  vm.runInNewContext(hooks, ctx);
  const h = ctx.testHooks;

  assert.equal(h.latestAssistant(), assistantOuter);
  assert.equal(h.lastAssistantMsgId(), 'msg-acc9');
  assert.equal(h.lastAssistantText(), '{"missions":[{"id":"M-046"}]}');
  const ev = h.completionEvidence(assistantOuter);
  assert.equal(ev.hasCopy, true);
  assert.equal(ev.feedback, true);
  assert.equal(ev.complete, true);
  assert.equal(ev.stableMs, 3000);
  assert.equal(h.sentTurn('', 'REP-9').reply, assistantOuter);
});

test('recognizes modern submit button and display:contents containers', () => {
  const ctx = {
    document: { querySelectorAll: () => [], querySelector: () => null },
    getComputedStyle: (n) => ({ display: n._display || 'block', visibility: 'visible' }),
  };
  vm.runInNewContext(hooks, ctx);
  const h = ctx.testHooks;

  assert.equal(h.isComposerSendButton(makeNode({ tag: 'BUTTON', type: 'submit' })), true);
  assert.equal(h.isComposerSendButton(makeNode({ tag: 'BUTTON', type: 'submit', 'data-composer-voice-start': 'true' })), false);
  const contentsNode = makeNode({ _zeroRect: true }, 'Text vizibil');
  contentsNode._display = 'contents';
  assert.equal(h.visible(contentsNode), true);
});
