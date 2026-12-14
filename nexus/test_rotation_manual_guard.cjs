const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const test = require('node:test');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname,'browser_bridge','content.js'),'utf8');
const hooks = source.replace('  setTimeout(createBar, 1500);','  globalThis.testHooks = { isConversationLimitReached, rotationHold, sendGuardDiagnostic, clickSendButton };');
assert.notEqual(hooks,source);
function node(text='', extra={}) {
  return {innerText:text,textContent:text,getAttribute:()=>null,getClientRects:()=>[{}],closest:()=>null,querySelector:()=>null,querySelectorAll:()=>[],...extra};
}
function env({pathname='/c/test', notices=[], composer=null, stops=[], dialogs=[],buttons=[]}={}) {
  const doc = {querySelectorAll:sel=>sel.includes('stop-button')?stops:sel.includes('aria-modal')?dialogs:sel.startsWith('[role="alert"]')?notices:sel.startsWith('button,')?buttons:[],querySelector:sel=>sel==='#prompt-textarea'?composer:null};
  const context={document:doc,location:{pathname},getComputedStyle:()=>({display:'block',visibility:'visible'})};
  vm.runInNewContext(hooks,context); return context.testHooks;
}
const text='Ai atins lungimea maximă permisă pentru această conversație';
test('generic new chat action is not a limit',()=>assert.equal(env({notices:[node('Start a new chat')]}).isConversationLimitReached(),false));
test('explicit notice on established chat is recognized',()=>assert.equal(env({notices:[node(text)]}).isConversationLimitReached(),true));
test('Romanian plain banner next to the button works outside chat messages only',()=>{
  let parent=node(text+' Începe un chat nou');
  const btn=node('Începe un chat nou',{parentElement:parent});
  assert.equal(env({buttons:[btn]}).isConversationLimitReached(),true);
  parent.closest=()=>({});assert.equal(env({buttons:[btn]}).isConversationLimitReached(),false);
  assert.equal(env({buttons:[node('Începe un chat nou')]}).isConversationLimitReached(),false);
});
test('project page is not a conversation limit',()=>assert.equal(env({pathname:'/g/project-id/project',notices:[node(text)]}).isConversationLimitReached(),false));
test('draft and hidden notices cannot trigger a limit',()=>{
  assert.equal(env({notices:[node(text,{closest:()=>({})}),node(text,{hidden:true}),node(text,{querySelector:()=>({})})]}).isConversationLimitReached(),false);
});
test('rotation record remains on hold even after expiry',()=>{
  const h=env(); const raw=JSON.stringify({role:'ARHITECT_II',old_url:'https://chatgpt.com/c/old',ts:1000});
  assert.equal(h.rotationHold(raw,'/g/project-id/project',1001).code,'ROTATION_PENDING_MANUAL');
  assert.equal(h.rotationHold(raw,'/c/new',200000).code,'ROTATION_EXPIRED_PRESERVED');
  assert.equal(h.rotationHold('{','/c/old',1001).code,'ROTATION_RECORD_INVALID');
});
test('project landing stays manual; ordinary conversation is unaffected',()=>{
  const h=env(); assert.equal(h.rotationHold(null,'/g/project-id/project').code,'PROJECT_LANDING_MANUAL'); assert.equal(h.rotationHold(null,'/g/project-id/c/old'),null);
});
test('send diagnostic gives precise flags without prompt contents',async()=>{
  const h=env({composer:node('different secret text')}); let evidence;
  assert.equal(await h.clickSendButton('expected private text',x=>evidence=x),false);
  assert.equal(evidence.code,'SEND_DRAFT_MISMATCH'); assert.equal(evidence.sameText,false);
  assert.ok(!JSON.stringify(evidence).includes('secret')); assert.ok(!JSON.stringify(evidence).includes('private'));
  assert.equal(env().sendGuardDiagnostic('x').code,'SEND_COMPOSER_MISSING');
  assert.equal(env({composer:node('x'),stops:[node()]}).sendGuardDiagnostic('x').code,'SEND_UI_BUSY');
  assert.equal(env({composer:node('x')}).sendGuardDiagnostic('x').code,'SEND_GUARDS_OK');
});
test('manual project pages remain protected and only Autopilot starts a verified rotation',()=>{
  assert.ok(!source.includes('clickNewChatButton'));
  assert.ok(source.includes('await transfer.resume()'));
  assert.ok(source.includes('await rotationPost("rotate_new"'));
  assert.ok(!source.includes('sessionStorage.removeItem("nexus_pending_rotate")'));
  assert.ok(!source.includes('sessionStorage.setItem(\n                  "nexus_pending_rotate"'));
  const start=source.indexOf('async function pollLoop()'); const stop=source.indexOf('if (!data.autopilot)',start);
  assert.ok(stop>start && stop<source.indexOf('await transfer.open(',start));
});
