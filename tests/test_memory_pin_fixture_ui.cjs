'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {createMemoryPinFixtureController:create,mountMemoryPinFixture:mount}=require('../static/memory_pin_fixture_ui.js');
const original=Object.freeze({
  project:'a'.repeat(32),conversation:'b'.repeat(32),message:'c'.repeat(32),
  revision:1,role:'user',text:'Mașină roșie cu jante aurii 👩‍💻 <b>literal</b>'
});
const outcome=status=>({status,operational_authority:false});
function setup(handler=()=>outcome('STORED')) {
  let state={fixture:'TRUSTED_NOTE_PIN_FIXTURE',project:original.project,conversation:original.conversation,
    generation:9,session:'fixture-session-A',stop:false,enabled:true,visible:true,source:original};
  const calls=[];
  const opts={observe:()=>state,confirmPin:p=>{calls.push(p);return handler(p);}};
  const c=create(opts);
  return {c,calls,opts, get state(){return state;},update:s=>state={...state,...s}};
}
test('exact explicit second confirmation not selection; derived message identity unchanged',async()=>{
  const {c,calls}=setup();
  assert.equal(c.refresh().status,'READY');
  assert.equal(c.select(0,original.text.indexOf(' 👩')).fragment,'Mașină roșie cu jante aurii');
  assert.equal(calls.length,0);
  assert.equal((await c.confirm(0,original.text.indexOf(' 👩'))).status,'STORED');
  assert.deepEqual(calls,[{status:'PIN_CONFIRMATION_REQUIRED',project:original.project,
    conversation:original.conversation,message:original.message,revision:1,start:0,end:27,
    fragment:'Mașină roșie cu jante aurii',operational_authority:false}]);
  assert.equal(c.view().canSelect,false);
  await c.confirm(0,27);assert.equal(calls.length,1);
});
test('existing {seq,text} history never becomes trusted source',()=>{
  const h=setup();h.update({source:{seq:1,text:original.text}});
  assert.equal(h.c.refresh().sourceText,null);
  assert.equal(h.c.select(0,3).status,'HOLD');
});
test('unverified receipt, assistant source and foreign scope refused',()=>{
  for (const change of [{fixture:'live'},{source:{...original,role:'assistant'}},
    {source:{...original,receipt:{}}},{source:{...original,revision:0}},{project:'d'.repeat(32)}]) {
    const h=setup();h.update(change);assert.equal(h.c.refresh().canSelect,false);
  }
});
test('project, conversation, generation, session, source, visibility, STOP and OFF invalidate preview',async()=>{
  for (const change of [{project:'d'.repeat(32)},{conversation:'d'.repeat(32)},{generation:10},
    {session:'other'},{source:{...original,text:'different'}},{visible:false},{stop:true},{enabled:false}]) {
    const h=setup();h.c.select(0,6);h.update(change);h.c.refresh();
    assert.equal(h.c.view().fragment,null);
    assert.equal((await h.c.confirm(0,6)).canConfirm,false);
    assert.equal(h.calls.length,0);
  }
});
test('transient STOP observed then cleared still invalidates consent',async()=>{
  const h=setup();h.c.select(0,6);h.update({stop:true});h.c.refresh();
  h.update({stop:false});h.c.refresh();await h.c.confirm(0,6);
  assert.equal(h.calls.length,0);assert.equal(h.c.view().canSelect,true);
});
test('grapheme split and changed offsets refused',async()=>{
  const h=setup();const i=original.text.indexOf('👩‍💻');
  assert.equal(h.c.select(i,i+1).status,'HOLD');
  h.c.select(0,6);await h.c.confirm(1,6);
  assert.equal(h.calls.length,0);
});
test('cancel and observer failure never call protected fixture',async()=>{
  const h=setup();h.c.select(0,6);h.c.cancel();await h.c.confirm(0,6);assert.equal(h.calls.length,0);
  const c=create({observe:()=>{throw Error('private');},confirmPin:()=>{throw Error('must not run');}});
  assert.equal(c.select(0,3).status,'HOLD');assert.equal(c.view().sourceText,null);
});
test('truthful fixed statuses and malformed or rejected response uncertain',async()=>{
  for (const [response,expected] of [
    [outcome('UNCHANGED'),'UNCHANGED'],[outcome('HOLD'),'HOLD'],
    [outcome('UNCERTAIN'),'UNCERTAIN'],[{status:'STORED',operational_authority:true},'UNCERTAIN'],
    [{...outcome('STORED'),extra:'secret'},'UNCERTAIN'],[undefined,'UNCERTAIN']]) {
    const h=setup(()=>response);h.c.select(0,6);
    assert.equal((await h.c.confirm(0,6)).status,expected);
    assert.equal(h.c.view().canSelect,false);
  }
  const h=setup(()=>Promise.reject(Error('private')));h.c.select(0,6);
  assert.equal((await h.c.confirm(0,6)).status,'UNCERTAIN');
});
test('late success after generation switch is suppressed, no replay even in new context',async()=>{
  let done; const h=setup(()=>new Promise(r=>done=r));
  h.c.select(0,6);const p=h.c.confirm(0,6);assert.equal(h.c.view().status,'SAVING');
  h.update({generation:10});h.c.refresh();
  done(outcome('STORED'));assert.equal((await p).status,'UNCERTAIN');
  h.update({generation:11});h.c.refresh();assert.equal(h.c.view().canSelect,false);
  h.c.select(0,6);await h.c.confirm(0,6);assert.equal(h.calls.length,1);
});
test('double confirmation while pending uses exactly one call',async()=>{
  let done;const h=setup(()=>new Promise(r=>done=r));
  h.c.select(0,6);const p=h.c.confirm(0,6);
  await h.c.confirm(0,6);done(outcome('STORED'));await p;
  assert.equal(h.calls.length,1);
});
function fakeDOM() {
  const doc={createElement(tag){return {tag,textContent:'',value:'',selectionStart:0,selectionEnd:0,
    setAttribute(k,v){this[k]=v;}, setSelectionRange(a,b){this.selectionStart=a;this.selectionEnd=b;}};}};
  return {ownerDocument:doc,replaceChildren(...nodes){this.children=nodes;}};
}
test('fixture DOM renders literal text and separate explicit action, no HTML parsing',async()=>{
  const h=setup();const root=fakeDOM();const ui=mount(root,h.opts);
  const [title,source,select,preview,confirm,cancel,status]=root.children;
  assert.match(title.textContent,/⭐/);assert.equal(source.readOnly,true);assert.equal(source.value,original.text);
  const i=original.text.indexOf('<b>');
  source.setSelectionRange(i,original.text.length);select.onclick();
  assert.equal(preview.textContent,'<b>literal</b>');assert.equal(h.calls.length,0);
  assert.equal(confirm.disabled,false);await confirm.onclick();
  assert.equal(status.textContent,'Fragment salvat în fixture.');assert.equal(h.calls.length,1);
  ui.dispose();assert.equal(root.children.length,0);
});
test('fixture DOM switch same text resets offsets, STOP clears source, pending disabled',()=>{
  const h=setup(),root=fakeDOM(),ui=mount(root,h.opts);
  const [,source,select,preview,confirm]=root.children;
  source.setSelectionRange(0,6);select.onclick();h.update({generation:10});ui.refresh();
  assert.equal(source.selectionEnd,0);assert.equal(preview.hidden,true);assert.equal(confirm.disabled,true);
  h.update({stop:true});ui.refresh();assert.equal(source.hidden,true);assert.equal(source.value,'');
});
test('selection change invalidates DOM preview and dispose prevents late result rendering',async()=>{
  let done;const h=setup(()=>new Promise(r=>done=r)),root=fakeDOM(),ui=mount(root,h.opts);
  const [,source,select,,confirm]=root.children;
  source.setSelectionRange(0,6);select.onclick();source.onselect();assert.equal(confirm.disabled,true);
  select.onclick();const flight=confirm.onclick();ui.dispose();done(outcome('STORED'));await flight;
  assert.equal(root.children.length,0);assert.equal(h.calls.length,1);
});
test('browser classic scripts load only when explicit isolated fixture host loads both',()=>{
  const fs=require('node:fs'),vm=require('node:vm');
  const realm=vm.createContext({TextEncoder});
  for (const name of ['memory_pin_selection.js','memory_pin_fixture_ui.js'])
    vm.runInContext(fs.readFileSync(require.resolve('../static/'+name),'utf8'),realm);
  assert.equal(vm.runInContext('typeof memoryPinFixtureUI.mountMemoryPinFixture',realm),'function');
  assert.equal(fs.readFileSync(require.resolve('../static/index.html'),'utf8').includes('memory_pin_fixture_ui.js'),false);
});
test('bounded deadline reports UNCERTAIN without retrying possible commit',async()=>{
  let done; const h=setup(()=>new Promise(r=>done=r));
  const c=create({...h.opts,deadlineMs:5});c.select(0,6);
  assert.equal((await c.confirm(0,6)).status,'UNCERTAIN');
  done(outcome('STORED'));await Promise.resolve();
  assert.equal(c.view().status,'UNCERTAIN');
  await c.confirm(0,6);assert.equal(h.calls.length,1);
});
