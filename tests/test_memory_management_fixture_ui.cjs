'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {create,mount}=require('../static/memory_management_fixture_ui.js');
const old='mașină roșie cu jante aurii',next='mașină albastră cu jante argintii';
const rec=Object.freeze({source:'a'.repeat(32),revision:1,value:old,status:'active',provenance:'USER_REPORTED',canCorrect:true,canForget:true});
function setup(callback=()=>({status:'SAVED_VERIFIED',operational_authority:false})){
  let s={fixture:'MEMORY_MANAGEMENT_FIXTURE',project:'b'.repeat(32),conversation:'c'.repeat(32),generation:1,
    session:'d'.repeat(32),enabled:true,stop:false,visible:true,record:rec};
  const calls=[],opts={observe:()=>s,confirmChange:p=>{calls.push(p);return callback(p);}};
  return {c:create(opts),opts,calls,update:x=>s={...s,...x}};
}
test('exact explicit correction then verified status no stale old display',async()=>{
  const h=setup();assert.equal(h.c.refresh().record.value,old);
  assert.deepEqual(h.c.propose('CORRECT').proposal,{operation:'CORRECT',original:old,proposed:next});
  assert.equal(h.calls.length,0);
  assert.equal((await h.c.confirm()).status,'SAVED_VERIFIED');assert.equal(h.c.view().record,null);
  assert.deepEqual(h.calls,[{status:'MEMORY_CHANGE_CONFIRMATION_REQUIRED',operational_authority:false,
    operation:'CORRECT',project:'b'.repeat(32),conversation:'c'.repeat(32),generation:1,session:'d'.repeat(32),
    source:rec.source,revision:1,original:old,proposed:next}]);
  await h.c.confirm();assert.equal(h.calls.length,1);
  h.update({record:{...rec,revision:2,value:next,canCorrect:false}});
  assert.equal(h.c.refresh().record.value,next);assert.equal(h.c.view().canForget,true);
});
test('logical forget and actual observed revision advance during confirmation',async()=>{
  let h;h=setup(()=>{h.update({record:{...rec,status:'deleted',revision:2,value:'',canCorrect:false,canForget:false}});
    return {status:'SAVED_VERIFIED',operational_authority:false};});
  h.c.propose('FORGET');assert.equal(h.c.view().proposal.proposed,'');
  assert.equal((await h.c.confirm()).status,'SAVED_VERIFIED');
  assert.equal(h.c.view().record.status,'deleted');assert.equal(h.c.view().record.value,'');assert.equal(h.c.view().canForget,false);
});
test('selection, STOP, session, generation, visibility, record changes invalidate',async()=>{
  for(const x of [{project:'e'.repeat(32)},{conversation:'e'.repeat(32)},{session:'e'.repeat(32)},
    {generation:2},{enabled:false},{stop:true},{visible:false},{record:{...rec,revision:2}}]){
    const h=setup();h.c.propose('CORRECT');h.update(x);h.c.refresh();await h.c.confirm();assert.equal(h.calls.length,0);
  }
});
test('cancel and untrusted provenance or forbidden capability do not execute',async()=>{
  const h=setup();h.c.propose('FORGET');h.c.cancel();await h.c.confirm();assert.equal(h.calls.length,0);
  for(const record of [{...rec,provenance:'INFERRED_CANDIDATE'},{...rec,value:'foreign',canCorrect:false,canForget:false},
    {seq:1,text:old},{...rec,status:'deleted'}]){
    h.update({record});h.c.propose('FORGET');await h.c.confirm();assert.equal(h.calls.length,0);
  }
});
test('late result after STOP or unrelated content advance uncertain no retry',async()=>{
  for(const x of [{stop:true},{record:{...rec,revision:2,value:'foreign',canCorrect:false,canForget:false}}]){
    let finish;const h=setup(()=>new Promise(r=>finish=r));
    h.c.propose('FORGET');const p=h.c.confirm();h.update(x);h.c.refresh();
    finish({status:'SAVED_VERIFIED',operational_authority:false});
    assert.equal((await p).status,'UNCERTAIN');assert.equal(h.c.view().record,null);
    h.c.propose('FORGET');await h.c.confirm();assert.equal(h.calls.length,1);
  }
});
test('bad response, uncertainty and timeout not claimed saved',async()=>{
  for(const response of [{status:'HOLD',operational_authority:false},{status:'SAVED_VERIFIED',operational_authority:true},
    {status:'UNCERTAIN',operational_authority:false},null]){
    const h=setup(()=>response);h.c.propose('FORGET');const v=await h.c.confirm();
    assert.equal(v.status,response?.status==='HOLD'?'HOLD':'UNCERTAIN');assert.equal(v.canForget,false);
  }
  const h=setup(()=>new Promise(()=>{}));const c=create({...h.opts,deadlineMs:5});
  c.propose('CORRECT');assert.equal((await c.confirm()).status,'UNCERTAIN');
});
function dom(){
  const doc={createElement(tag){return {tag,textContent:'',setAttribute(k,v){this[k]=v;}};}};
  return {ownerDocument:doc,replaceChildren(...nodes){this.children=nodes;}};
}
test('actual mount renders literal memory, separate confirmation and cancel controls',async()=>{
  const h=setup(),root=dom(),ui=mount(root,h.opts);
  const [,record,inspect,edit,forget,proposal,confirm,cancel,status]=root.children;
  assert.match(record.textContent,/mașină roșie/);assert.equal(confirm.disabled,true);
  edit.onclick();assert.match(proposal.textContent,/→/);assert.equal(confirm.disabled,false);
  cancel.onclick();assert.equal(confirm.disabled,true);assert.equal(h.calls.length,0);
  forget.onclick();assert.match(proposal.textContent,/nu este ștergere fizică/);
  await confirm.onclick();assert.match(status.textContent,/salvată și recitită/);assert.equal(record.textContent,'');
  h.update({stop:true});inspect.onclick();assert.equal(record.textContent,'');assert.equal(edit.disabled,true);
  ui.dispose();assert.equal(root.children.length,0);
});
test('no default live app module loading',()=>{
  const fs=require('node:fs');assert.equal(fs.readFileSync(require.resolve('../static/index.html'),'utf8').includes('memory_management_fixture_ui.js'),false);
});
