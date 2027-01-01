// INT02. Reuse NZ147's inert setup, excluding its test driver.
'use strict';
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const fixture = fs.readFileSync('tests/test_operator_pairing_ui.js', 'utf8');
const start = fixture.indexOf('const src=');
const end = fixture.indexOf('async function submit');
assert(start >= 0 && end > start);
const {ctx,src,calls,replies,reply,state,workspace} = vm.runInNewContext(
  fixture.slice(start, end) + '({ctx,src,calls,replies,reply,state,workspace})',
  {fs, vm, Error}
);
const timers = [], renders = [];
Object.assign(ctx, {
  setInterval: fn => timers.push(fn),
  selected:'classic', agentSelected:'agent', polling:false, agentPolling:false,
  render: id => renders.push(id), agentRender: id => renders.push(id)
});
const run = code => vm.runInContext(code, ctx);
// Current actual pollers include the private-fixture guard before the
// existing token gate. Keep both gates in the code under test.
const intervals = src.match(/if\(!selectedOfflineRestricted\(\)\)setInterval\(async\(\)=>\{if\(offlineDemoActive\(\)\|\|selectedOfflineRestricted\(\)\)return;if\(!token\|\|(?:agentPolling|polling).*?\},1800\);/g);
assert.equal(intervals?.length, 2);
run(intervals.join('\n'));

async function int02() {
  run("token='C'.repeat(43)");
  for (const tick of timers) await tick();
  assert.deepEqual(renders.sort(), ['agent','classic']);
  replies.push(reply(403,{error:'Token invalid'}));
  await assert.rejects(run("api('/api/security/status')"), /invalid/);
  assert.equal(state(), null);
  assert(workspace.every(n => n.hidden && n.inert));
  assert.equal(calls.length, 1);
  await assert.rejects(run("downloadFile('/export','file')"), /LOCKED/);
  for (const tick of timers) await tick();
  assert.equal(renders.length, 2);
  assert.equal(calls.length, 1);
  console.log('INT02 PASS');
}
int02().catch(error => { console.error(error); process.exitCode = 1; });
