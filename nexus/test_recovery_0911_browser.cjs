const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const test = require('node:test');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname,'browser_bridge','content.js'),'utf8');
const hooks = source.replace('  setTimeout(createBar, 1500);','  globalThis.testHooks = { completionEvidence, isGenerating, isReconnectingOrReasoning, latestAssistant, lastAssistantText, deliverySuperseded, sentTurn };');
function node({role='',text='',id='',hidden=false,insideCode=false,disabled=false}={}) {
  return {innerText:text, textContent:text, hidden, disabled, getClientRects:()=>hidden?[]:[{}],
    getAttribute:k=>({'data-message-author-role':role,'data-message-id':id})[k]||'',
    matches:()=>false, querySelector:()=>null,
    closest:sel=>insideCode && /pre|code|markdown/.test(sel)?{}:null};
}
function environment() {
  const s={messages:[],stops:[],notices:[],copy:[],feedback:[],composer:node()};
  const assistant=node({role:'assistant',text:'Example: reconnecting is a possible state.',id:'answer'});
  const user=node({role:'user',text:'Task [NEXUS delivery: A-1]',id:'user'});
  const turn={querySelectorAll:sel=>sel.includes('copy-turn')?s.copy:sel.includes('good-response')?s.feedback:[]};
  assistant.closest=sel=>sel.includes('article')?turn:null;
  s.messages=[user,assistant];
  const document={querySelectorAll:sel=>sel.includes('stop-button')?s.stops:sel.includes('aria-live')?s.notices:sel.includes('data-message-author-role')?(sel.includes('assistant')?s.messages:s.messages.filter(n=>n.getAttribute('data-message-author-role')==='user')):[],querySelector:sel=>sel==='#prompt-textarea'?s.composer:null};
  const ctx={document}; vm.runInNewContext(hooks,ctx); return {s,assistant,user,...ctx.testHooks};
}
test('visible stop button wins over copy, hidden stop is ignored',()=>{
  const e=environment(); e.s.copy=[node()]; e.s.stops=[node()];
  assert.equal(e.completionEvidence(e.assistant).complete,false);
  e.s.stops=[node({hidden:true})]; assert.equal(e.completionEvidence(e.assistant).complete,true);
});
test('copy inside code and disabled copy are not completion evidence',()=>{
  const e=environment(); e.s.copy=[node({insideCode:true}),node({disabled:true})];
  assert.equal(e.completionEvidence(e.assistant).complete,false);
});
test('feedback plus ready composer can replace Copy, with longer stabilization',()=>{
  const e=environment(); e.s.feedback=[node(),node()];
  assert.equal(e.completionEvidence(e.assistant).complete,true);
  assert.equal(e.completionEvidence(e.assistant).stableMs,8000);
  e.s.composer=null; assert.equal(e.completionEvidence(e.assistant).complete,false);
});
test('quoted reconnection text does not block; real status does',()=>{
  const e=environment(); e.s.copy=[node()];
  assert.equal(e.isReconnectingOrReasoning(),false);
  e.s.notices=[node({text:'Reconnecting'})];
  assert.equal(e.isReconnectingOrReasoning(),true);
  assert.equal(e.completionEvidence(e.assistant).complete,false);
});
test('new user turn prevents historical assistant capture and marks delivery superseded',()=>{
  const e=environment(); assert.equal(e.sentTurn('', 'A-1').reply,e.assistant);
  e.s.messages.push(node({role:'user',text:'New task',id:'next'}));
  assert.equal(e.lastAssistantText(),''); assert.equal(e.sentTurn('', 'A-1'),null);
  assert.equal(e.deliverySuperseded('A-1'),true);
});
test('delivery identifier quoted inside a longer prompt is not a match',()=>{
  const e=environment(); e.user.innerText='Quote [NEXUS delivery: A-1] and then new instruction';
  assert.equal(e.sentTurn('', 'A-1'),null);
});
