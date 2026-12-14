const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const original = fs.readFileSync(path.join(__dirname, 'browser_bridge', 'content.js'), 'utf8');
const hooked = original.replace('  setTimeout(createBar, 1500);',
  '  globalThis.artifactHooks = { promisedZipNames };');
assert.notEqual(hooked, original);

test('browser detector recognizes varied ZIP offers and several files', () => {
  const context = {};
  vm.runInNewContext(hooked, context);
  const names = context.artifactHooks.promisedZipNames(
    'Descarcă first.zip\nDescarcă arhiva: second.zip\n' +
    'Fișierul third.zip este disponibil pentru descărcare\n' +
    'Download `fourth.zip`\n[Arhivă](sandbox:/mnt/data/fifth.zip)');
  assert.deepEqual(Array.from(names), ['first.zip', 'second.zip', 'third.zip', 'fourth.zip', 'fifth.zip']);
});

function downloadHarness() {
  const background = fs.readFileSync(path.join(__dirname, 'browser_bridge', 'background.js'), 'utf8');
  const listeners = { created: new Set(), changed: new Set() };
  const items = new Map();
  let handler;
  let nextId = 0;
  const event = (set) => ({ addListener: (fn) => set.add(fn), removeListener: (fn) => set.delete(fn) });
  const chrome = {
    runtime: { onMessage: { addListener: (fn) => { handler = fn; } } },
    downloads: {
      onCreated: event(listeners.created), onChanged: event(listeners.changed),
      search: ({id}, cb) => cb(items.has(id) ? [items.get(id)] : []),
    },
  };
  vm.runInNewContext(background, { chrome, URL, Date,
    setTimeout: (fn, ms) => { const timer = setTimeout(fn, ms); timer.unref(); return timer; }, clearTimeout,
    crypto: { randomUUID: () => `watch-${++nextId}` } });
  const send = (msg, tab) => {
    let response;
    handler(msg, {tab}, (r) => { response = r; });
    return () => response;
  };
  const created = (item) => { items.set(item.id, item); for (const fn of [...listeners.created]) fn(item); };
  const changed = (id, state, bytesReceived) => {
    Object.assign(items.get(id), {state, bytesReceived});
    for (const fn of [...listeners.changed]) fn({id, state: {current: state}});
  };
  return { send, created, changed };
}

test('simultaneous agents bind by exact referrer and completed download ID', () => {
  const h = downloadHarness();
  const a = {id: 10, url: 'https://chatgpt.com/c/agent-a'};
  const b = {id: 11, url: 'https://chatgpt.com/c/agent-b'};
  const armA = h.send({type:'NEXUS_WATCH_DOWNLOAD', conversation_url:a.url,
    expected_name:'same.zip', expected_url:'blob:https://chatgpt.com/a'}, a)();
  const armB = h.send({type:'NEXUS_WATCH_DOWNLOAD', conversation_url:b.url,
    expected_name:'same.zip', expected_url:'blob:https://chatgpt.com/b'}, b)();
  const waitA = h.send({type:'NEXUS_WAIT_DOWNLOAD', watch_id:armA.watch_id}, a);
  const waitB = h.send({type:'NEXUS_WAIT_DOWNLOAD', watch_id:armB.watch_id}, b);
  const now = new Date().toISOString();
  h.created({id: 1, referrer:'https://chatgpt.com/', url:'blob:https://chatgpt.com/b', filename:'same.zip',
    startTime:now, state:'in_progress', totalBytes:3, bytesReceived:1});
  h.created({id: 2, referrer:'https://chatgpt.com/', url:'blob:https://chatgpt.com/a', filename:'same.zip',
    startTime:now, state:'in_progress', totalBytes:2, bytesReceived:1});
  h.changed(1, 'complete', 3);
  h.changed(2, 'complete', 2);
  assert.equal(waitA().id, 2);
  assert.equal(waitB().id, 1);
  assert.notEqual(waitA().url, waitB().url);
});

test('interrupted and incomplete downloads never count as transferred', () => {
  for (const [state, bytes, expected] of [['interrupted', 1, 'întreruptă'], ['complete', 1, 'incompletă']]) {
    const h = downloadHarness();
    const tab = {id: 1, url:'https://chatgpt.com/c/agent-a'};
    const arm = h.send({type:'NEXUS_WATCH_DOWNLOAD', conversation_url:tab.url, expected_name:'one.zip',
      expected_url:'blob:https://chatgpt.com/a'}, tab)();
    const wait = h.send({type:'NEXUS_WAIT_DOWNLOAD', watch_id:arm.watch_id}, tab);
    h.created({id:1, referrer:'https://chatgpt.com/', url:'blob:https://chatgpt.com/a', filename:'one.zip',
      startTime:new Date().toISOString(), state:'in_progress', totalBytes:2, bytesReceived:1});
    h.changed(1, state, bytes);
    assert.equal(wait().ok, false);
    assert.match(wait().error, new RegExp(expected));
  }
});

test('missing referrer and another agent download are not accepted', () => {
  const h = downloadHarness();
  const tab = {id: 1, url:'https://chatgpt.com/c/agent-a'};
  const arm = h.send({type:'NEXUS_WATCH_DOWNLOAD', conversation_url:tab.url, expected_name:'one.zip',
    expected_url:'blob:https://chatgpt.com/a'}, tab)();
  const wait = h.send({type:'NEXUS_WAIT_DOWNLOAD', watch_id:arm.watch_id}, tab);
  h.created({id:1, referrer:'', url:'blob:https://chatgpt.com/a', filename:'one.zip',
    startTime:new Date().toISOString(), state:'complete', totalBytes:2, bytesReceived:2});
  h.created({id:2, referrer:'https://chatgpt.com/c/agent-b', url:'blob:https://chatgpt.com/b',
    filename:'one.zip', startTime:new Date().toISOString(), state:'complete', totalBytes:2, bytesReceived:2});
  assert.equal(wait(), undefined);
});
