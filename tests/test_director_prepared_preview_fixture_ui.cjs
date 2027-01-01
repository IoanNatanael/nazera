'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {create,mount}=require('../static/director_prepared_preview_fixture_ui.js');
const scope=Object.freeze({project:'a'.repeat(32),conversation:'b'.repeat(32),revision:2,generation:7,session:'c'.repeat(32),enabled:true,stop:false,visible:true});
const result=Object.freeze({status:'PREPARED_NOT_SENT',operational_authority:false,preview:{
  version:'director_prepared_preview_fixture_v1',project:scope.project,conversation:scope.conversation,
  revision:scope.revision,generation:scope.generation,session:scope.session,role:'director',route:'local',
  data_class:'LOCAL',model:'fixture-inert',input_bytes:3200,overhead_tokens:128,input_limit:4800,
  output_limit:3000,context_window:8192,actual_token_count:'UNKNOWN',transport_started:false,cloud_export:false,
  billing_inference:false,runtime_admission:'NOT_AUTHORIZED_NEW_PROTECTED_POLICY_REQUIRED',
  limits:{steps:4,local:1,cloud:0,tool:1,seconds:600},used:{steps:0,local:0,cloud:0,tool:0}}});
function fixture(callback=()=>result){
  let s=scope;const calls=[];const opts={observe:()=>s,readPreview:p=>{calls.push(p);return callback(p);}};
  return {c:create(opts),opts,calls,update:x=>s={...s,...x}};
}
test('manual one-use request only; exact metadata, no prompt or source IDs in view',async()=>{
  const h=fixture();assert.equal(h.c.refresh().status,'READY');assert.equal(h.calls.length,0);
  const v=await h.c.read();assert.equal(v.status,'PREPARED_NOT_SENT');assert.equal(v.metadata.input_bytes,3200);
  assert.deepEqual(h.calls,[{project:scope.project,conversation:scope.conversation,revision:scope.revision,generation:scope.generation,session:scope.session}]);
  assert.equal(v.metadata.cloud,0);assert.equal(v.metadata.local,1);assert.equal(v.metadata.context_window,8192);
  assert.equal(JSON.stringify(v).includes(scope.project),false);await h.c.read();assert.equal(h.calls.length,1);
});
test('malformed/foreign metadata, false actual token or cloud/sent flags reject',async()=>{
  for(const x of [{project:'d'.repeat(32)},{generation:8},{input_bytes:4800},{actual_token_count:10},
    {transport_started:true},{cloud_export:true},{request_body:'private text'},{used:{steps:1,local:0,cloud:0,tool:0}}]){
    const h=fixture(()=>({...result,preview:{...result.preview,...x}}));assert.equal((await h.c.read()).status,'HOLD');
    assert.equal(h.c.view().metadata,null);
  }
});
test('STOP, project, conversation, revision, generation, session, visibility clear metadata',async()=>{
  for(const x of [{stop:true},{project:'d'.repeat(32)},{conversation:'d'.repeat(32)},{revision:3},{generation:8},{session:'d'.repeat(32)},{visible:false}]){
    const h=fixture();await h.c.read();h.update(x);assert.equal(h.c.refresh().metadata,null);
  }
});
test('late response on stale scope, timeout and disposal suppress metadata; no replay',async()=>{
  let done;const h=fixture(()=>new Promise(r=>done=r)),p=h.c.read();h.update({stop:true});h.c.refresh();done(result);
  assert.equal((await p).metadata,null);h.update({stop:false});await h.c.read();assert.equal(h.calls.length,1);
  const t=fixture(()=>new Promise(()=>{}));const c=create({...t.opts,deadlineMs:5});
  assert.equal((await c.read()).status,'HOLD');assert.equal(c.view().canRead,false);
});
test('actual mount renders no raw data and explicit read, clears on STOP',async()=>{
  const h=fixture(),doc={createElement(tag){return {tag,textContent:'',children:[],setAttribute(){},append(...x){this.children.push(...x);},replaceChildren(...x){this.children=x;}};}};
  const root={ownerDocument:doc,replaceChildren(...x){this.children=x;}};
  const ui=mount(root,h.opts),[,button,status,grid]=root.children;
  assert.equal(h.calls.length,0);await button.onclick();
  assert.match(status.textContent,/PREPARED_NOT_SENT/);
  const text=grid.children.flatMap(n=>n.children.map(x=>x.textContent)).join(' ');
  assert.match(text,/Tokeni reali Necunoscuți/);assert.match(text,/Apeluri cloud 0 \/ limită 0/);
  assert.doesNotMatch(text,/request_body|prompt|credential|model response/);
  h.update({stop:true});ui.refresh();assert.equal(grid.children.length,0);assert.equal(button.disabled,true);
  ui.dispose();assert.equal(root.children.length,0);
});
test('normal live index not modified to load optional preview',()=>{
  const fs=require('node:fs');assert.equal(fs.readFileSync(require.resolve('../static/index.html'),'utf8').includes('director_prepared_preview_fixture_ui.js'),false);
});
