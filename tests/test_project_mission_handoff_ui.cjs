'use strict';
// NZ493 whole actual UI with the actual HTML-derived DOM. Removed indexed
// IDs are genuinely absent from lookup; no lazy node creation, browser,
// server, process, storage or real fetch. Source P fixture model adapted
// only in this new test; original VM tests retained exactly.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const {test}=require('node:test');
const {webcrypto}=require('node:crypto');
const src=fs.readFileSync('static/ui.js','utf8');
const html=fs.readFileSync('static/index.html','utf8');
const TOKEN='T'.repeat(43),CODE='B'.repeat(22),A='a'.repeat(32),B='b'.repeat(32),C='c'.repeat(32),D='d'.repeat(32);
const BASE='/api/projects',STATUS='/api/security/status',STOP='/api/security/emergency-stop',PAIR='/api/security/pair';
const scopedStatus=(clear=true)=>({stopped:true,available:false,pending:null,fixture:'READY_ONLY',
  fixture_stop_clear:clear,operational_authority:false});
const reply=(status,value,raw=null,overrides={})=>{
  const text=raw===null?JSON.stringify(value):raw,bytes=new TextEncoder().encode(text);
  let offset=0;
  return {status,ok:status>=200&&status<300,text:async()=>text,json:async()=>value,
    headers:{get:k=>k.toLowerCase()==='content-type'?'application/json; charset=utf-8':
      k.toLowerCase()==='content-length'?String(bytes.length):null},
    body:{getReader:()=>({read:async()=>offset<bytes.length?{done:false,value:bytes.slice(offset,offset+=Math.min(4096,bytes.length-offset))}:{done:true},
      cancel(){},releaseLock(){}})},...overrides}
};
function deferred(){let resolve,reject;const promise=new Promise((r,j)=>{resolve=r;reject=j});return {promise,resolve,reject}}
const flush=()=>new Promise(resolve=>setImmediate(resolve));
class Node {
  constructor(tag,attrs={}){
    this.tag=tag;this.attrs=new Map(Object.entries(attrs));this.children=[];this.parent=null;
    this.hidden=this.attrs.has('hidden');this.inert=this.attrs.has('inert');this.disabled=this.attrs.has('disabled');
    this.checked=this.attrs.has('checked');this.open=this.attrs.has('open');
    this.value=this.attrs.get('value')||'';this.style={};this.dataset={};this._text='';
    this.className=this.attrs.get('class')||'';this.listeners={};
    this.classList={toggle:(name,on)=>{let x=new Set(this.className.split(/\s+/).filter(Boolean));on?x.add(name):x.delete(name);this.className=[...x].join(' ')}};
  }
  get textContent(){return this._text+this.children.map(n=>n.textContent).join('')}
  set textContent(s){this.replaceChildren();this._text=String(s)}
  set innerHTML(_){assert.fail('HTML injection sink used')}
  get innerHTML(){assert.fail('HTML injection sink read')}
  get parentNode(){return this.parent}
  get isConnected(){for(let n=this;n;n=n.parent)if(n.tag==='document')return true;return false}
  get firstChild(){return this.children[0]}
  get options(){return this.children.filter(n=>n.tag==='option')}
  append(...nodes){for(const v of nodes){let n=typeof v==='string'?new Node('#text'):v;if(typeof v==='string')n._text=v;n.parent=this;this.children.push(n)}}
  replaceChildren(...nodes){for(const n of this.children)n.parent=null;this.children=[];this._text='';this.append(...nodes)}
  setAttribute(k,v){this.attrs.set(k,String(v))}
  getAttribute(k){return this.attrs.get(k)??null}
  removeAttribute(k){this.attrs.delete(k)}
  addEventListener(k,fn){this.listeners[k]=fn}
  setCustomValidity(_){}
  scrollIntoView(){}
  close(){this.open=false}
  showModal(){this.open=true}
  reset(){}
  click(){return this.onclick?.({preventDefault(){}})}
  querySelectorAll(selector){return descendants(this).filter(n=>selector.split(',').some(s=>matches(n,s.trim())))}
  querySelector(selector){return this.querySelectorAll(selector)[0]||null}
}
function descendants(n){return n.children.flatMap(x=>[x,...descendants(x)])}
function matches(n,s){
  if(s==='body > aside'||s==='body > main')return n.parent?.tag==='body'&&n.tag===s.split(' ').at(-1);
  const m=s.match(/^([a-zA-Z0-9-]+)?(?:\[([a-zA-Z0-9_-]+)(?:(\^?=)"?([^"\]]+)"?)?\])?(?::(checked))?$/);
  if(!m)return false;
  const [,tag,key,op,value,checked]=m;
  if(tag&&n.tag!==tag||checked&&!n.checked)return false;
  if(key){
    const v=n.getAttribute(key);
    if(v===null)return false;
    if(op==='='&&v!==value||op==='^='&&!v.startsWith(value))return false;
  }
  return true
}
function dom(){
  const root=new Node('document'),stack=[root],ids=new Map();
  const voids=new Set(['meta','link','input','br','hr','img','area','base','col','embed','param','source','track','wbr']);
  for(const match of html.matchAll(/<!--[^]*?-->|<\/?[a-zA-Z][^>]*>/g)){
    const tok=match[0];if(tok.startsWith('<!--'))continue;
    const tag=tok.match(/^<\/?([a-zA-Z][\w-]*)/)[1].toLowerCase();
    if(tok.startsWith('</')){
      const i=stack.map(n=>n.tag).lastIndexOf(tag);
      if(i>0)stack.length=i;
      continue
    }
    const attrs={};
    for(const a of tok.slice(tag.length+1,-1).matchAll(/([\w:-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?/g))
      attrs[a[1]]=a[2]??a[3]??a[4]??'';
    const node=new Node(tag,attrs);stack.at(-1).append(node);
    if(attrs.id){assert(!ids.has(attrs.id),'duplicate HTML id');ids.set(attrs.id,node)}
    if(!voids.has(tag))stack.push(node)
  }
  const docEl=root.querySelector('html'),body=root.querySelector('body');
  docEl.dataset={project:'synthetic',agent:'synthetic'};
  const doc={documentElement:docEl,body,getElementById:id=>descendants(root).find(n=>n.getAttribute('id')===id)||null,
    createElement:tag=>new Node(tag),createTextNode:text=>{let n=new Node('#text');n._text=text;return n},
    querySelectorAll:s=>root.querySelectorAll(s),querySelector:s=>root.querySelector(s)};
  return {doc,ids,body,root}
}
function fixture({offline=false,paired=true,marker=false,appendMarker=false,draftMarker=false,cMarker=false,contextMarker=true,goalMarker=true,registerMarker=false,handoffMarker=true}={}){
  const {doc,ids,body,root}=dom(),calls=[],queue=[],timers=new Map(),allTimers=[],intervals=[],events={};
  if(offline)doc.documentElement.dataset.offlineDemo='1';
  if(marker)doc.documentElement.dataset.projectCreateFixture='1';
  if(appendMarker)doc.documentElement.dataset.projectAppendFixture='1';
  if(draftMarker)doc.documentElement.dataset.projectDraftFixture='1';
  if(cMarker)doc.documentElement.dataset.budgetPreviewFixture='1';
  if(contextMarker)doc.documentElement.dataset.projectContextFixture='1';
  if(goalMarker)doc.documentElement.dataset.projectGoalPreflightFixture='1';
  if(registerMarker)doc.documentElement.dataset.projectRegisterFixture='1';
  if(handoffMarker)doc.documentElement.dataset.projectMissionHandoffFixture='1';
  let timer=0,unexpected=0;const observers=[];
  doc.addEventListener=(k,fn)=>events[k]=fn;
  const get=id=>doc.getElementById(id);
  const ctx=vm.createContext({
    document:doc,window:{addEventListener:(k,fn)=>events[k]=fn,scrollTo(){},confirm:()=>true},
    confirm:()=>true,AbortController,TextEncoder,TextDecoder,Uint8Array,crypto:webcrypto,
    MutationObserver:class {constructor(fn){observers.push(fn)} observe(){}} ,
    setTimeout:(fn,ms)=>{const entry={fn,ms,id:++timer};timers.set(timer,entry);allTimers.push(entry);return timer},
    clearTimeout:id=>timers.delete(id),
    setInterval:(fn,ms)=>{intervals.push({fn,ms});return intervals.length},
    async fetch(path,options){
      const method=options.method||'GET';calls.push({path,method,options:{...options}});
      const next=queue.shift();
      if(!next||next.path!==path||next.method!==method){unexpected++;throw Error('UNEXPECTED fixture request')}
      assert.equal(options.cache,'no-store');assert.equal(options.redirect,'error');
      if(path===PAIR){
        assert.equal(options.credentials,'omit');assert.equal(options.headers['X-Studio-Token'],undefined);
        assert.deepEqual(JSON.parse(options.body),{code:CODE})
      }else{
        assert.equal(options.headers['X-Studio-Token'],TOKEN);
        if(method==='GET')assert.equal(options.body,undefined);
        if(path===STOP)assert.deepEqual(JSON.parse(options.body),{})
      }
      return next.result
    }
  },{codeGeneration:{strings:false,wasm:false}});
  const run=code=>vm.runInContext(code,ctx,{timeout:1000});
  run(src);assert.equal(calls.length,0);
  assert.equal(run("typeof process+' '+typeof require+' '+typeof WebSocket"),'undefined undefined undefined');
  if(paired){
    run("token='"+TOKEN+"'");
    for(const n of doc.querySelectorAll('body > aside, body > main')){n.hidden=false;n.inert=false}
    get('pairing-panel').hidden=true
  }
  const expect=(path,result,method='GET')=>queue.push({path,result,method});
  const submit=async()=>{get('pairing-code').value=CODE;await get('pairing-form').onsubmit({preventDefault(){}});await flush()};
  const pair=async(state={available:true,stopped:false})=>{
    expect(PAIR,reply(200,{token:TOKEN}),'POST');expect(STATUS,reply(200,state));await submit()
  };
  const pathList=()=>calls.map(x=>x.path);
  const visible=id=>{let n=get(id);if(!n)return false;for(;n;n=n.parent)if(n.hidden||n.inert)return false;return true};
  const finish=()=>{assert.equal(queue.length,0);assert.equal(unexpected,0)};
  return {doc,ids,body,root,get,run,calls,expect,submit,pair,pathList,visible,finish,allTimers,intervals,events,timers,observers}
}
const prA={id:A,name:'Atlas',root_status:'VERIFIED'},prB={id:B,name:'Lumen',root_status:'VERIFIED'};
const list=p=>BASE+'/'+p+'/conversations',chatPath=(p,c)=>list(p)+'/'+c,postPath=(p,c)=>chatPath(p,c)+'/messages';
const row=(p=A,id=C,revision=2,name='Jurnal')=>({id,project_id:p,name,revision});
const old=[{seq:1,text:'Prior note'}];
const hist=(conversation,messages=old)=>({conversation,messages});
const receipt=(p=A,c=C,revision=3,seq=2,name='Jurnal')=>({conversation:row(p,c,revision,name),message:{seq}});
async function open(f,p=A,conversations=[row(p)]){
  const pr=p===A?prA:prB;
  f.expect(BASE+'/'+p,reply(200,{project:pr}));
  f.expect(list(p),reply(200,{conversations}));
  await f.run("projectOpen('"+p+"')")
}
async function chat(f,p=A,c=C,conversation=row(p,c),messages=old){
  f.expect(chatPath(p,c),reply(200,hist(conversation,messages)));
  await f.run("projectOpenChat('"+p+"','"+c+"')")
}
async function ready(f,{p=A,conversations=[row(p)],select=true,messages=old}={}){
  f.expect(STATUS,reply(200,f.doc.documentElement.dataset.projectMissionHandoffFixture==='1'?scopedStatus():{available:true,stopped:false}));await f.run('observeStop(false)');
  f.expect(BASE,reply(200,{projects:[prA,prB]}));await f.get('projects-nav').click();
  await open(f,p,conversations);
  if(select)await chat(f,p,conversations[0].id,conversations[0],messages)
}
const append=(f,text='Local ș🙂')=>{f.get('project-append-text').value=text;return f.get('project-append-form').onsubmit({preventDefault(){}})};
const create=(f,name='New chat')=>{f.get('project-create-name').value=name;return f.get('project-create-form').onsubmit({preventDefault(){}})};
const posts=f=>f.calls.filter(x=>x.method==='POST'&&x.path.startsWith(BASE));
const warning=f=>f.get('project-append-status')?.textContent||'';
const dp=(p=A,c=C)=>chatPath(p,c)+'/draft';
const draft=(conversation,text)=>({conversation,draft:text});
const saveReceipt=(p=A,c=C,revision=3)=>({conversation:{id:c,project_id:p,revision}});
const getDraft=f=>f.get('project-draft-load').click();
const save=f=>f.get('project-draft-save').click();
const discard=f=>f.get('project-draft-discard').click();
const field=f=>f.get('project-draft-text');
function edit(f,value){field(f).value=value;field(f).oninput()}
function queueLoad(f,text='Saved draft',p=A,c=C,revision=2){
  f.expect(dp(p,c),reply(200,draft(row(p,c,revision),text)))
}
function queueSave(f,text,p=A,c=C,revision=3){
  f.expect(dp(p,c),reply(200,saveReceipt(p,c,revision)),'POST');
  f.expect(dp(p,c),reply(200,draft(row(p,c,revision),text)));
  f.expect(chatPath(p,c),reply(200,hist(row(p,c,revision))))
}
const GOAL='DEMO offline: calculează densitatea ISA la 0, 1000 și 2000 m; demonstrează recuperarea după o operație numerică invalidă. Nu sunt date măsurate.';
const HANDLE='e'.repeat(32),MID='f'.repeat(32);
const mp=(p=A,c=C)=>chatPath(p,c)+'/mission-preparation';
const success=(p=A,c=C,rev=2,mid=MID)=>({status:'READY',execution:'HOLD_NOT_STARTED',operational_authority:false,
  mission_id:mid,project_id:p,conversation_id:c,saved_revision:rev,mode:'demo',used:{steps:0,local:0,cloud:0,tool:0}});
const n=(f,k)=>f.get('project-handoff-'+k);
const requests=f=>f.calls.filter(x=>x.path.includes('/mission-preparation'));
const prepare=f=>n(f,'prepare').click();
const verify=f=>n(f,'verify').click();
const input=(f,value=HANDLE)=>{n(f,'handle').value=value;n(f,'handle').oninput();n(f,'confirm').checked=true;n(f,'confirm').onchange()};
const mid=(f,value=MID)=>{n(f,'mid').value=value;n(f,'mid').oninput()};
const warningText=f=>n(f,'warning').textContent;
const result=f=>n(f,'values').textContent;
async function loaded(f,text=GOAL,p=A,c=C,rev=2){queueLoad(f,text,p,c,rev);await getDraft(f)}
async function setup(opts={}){const f=fixture({draftMarker:true,...opts});await ready(f);return f}
async function waitRequest(f,num){for(let i=0;i<200&&requests(f).length<num;i++)await new Promise(resolve=>setTimeout(resolve,5));assert.equal(requests(f).length,num)}
function gone(f){assert.equal(n(f,'handle').value,'');assert.equal(n(f,'confirm').checked,false);assert.equal(result(f),'')}
test('NZ493-01 marker ordinary C D and no auto request',async()=>{
  for(const opts of [{handoffMarker:false},{draftMarker:false},{cMarker:true}]){
    const f=await setup(opts);if(opts.draftMarker!==false&&!opts.cMarker)await loaded(f);
    await prepare(f);await verify(f);assert(!f.visible('project-handoff-panel'));assert.equal(requests(f).length,0);f.finish()
  }
  for(const opts of [{offline:true},{paired:false}]){
    const f=fixture({draftMarker:true,...opts});await prepare(f);await verify(f);assert(!f.visible('project-handoff-panel'));assert.equal(f.calls.length,0);f.finish()
  }
  const f=await setup();assert(f.visible('project-handoff-panel'));assert(n(f,'prepare').disabled);assert(n(f,'confirm').checked===false);
  assert.equal(n(f,'handle').getAttribute('type'),'password');
  await prepare(f);await verify(f);await assert.rejects(f.run("api('"+mp()+"',{})"));
  await assert.rejects(f.run("api('"+mp()+"/"+MID+"')"));assert.equal(requests(f).length,0);f.finish()
});
test('NZ493-02 scoped unavailable STOP status stays HOLD',async()=>{
  const f=fixture({draftMarker:true});
  f.expect(STATUS,reply(200,scopedStatus(false)));await f.run('observeStop(false)');
  f.expect(BASE,reply(200,{projects:[prA,prB]}));await f.get('projects-nav').click();await open(f);await chat(f);
  assert(!f.visible('project-handoff-panel'));assert.match(warningText(f),/HOLD.*STOP/);assert(f.get('project-draft-load').parent.hidden);
  await prepare(f);await verify(f);assert.equal(requests(f).length,0);f.finish()
});
test('NZ493-03 requires exact demo loaded explicitly clean and confirmation',async()=>{
  const f=await setup();await loaded(f,'OTHER');input(f);await prepare(f);assert.equal(requests(f).length,0);
  edit(f,GOAL);await prepare(f);assert.equal(requests(f).length,0);
  f.get('project-draft-cancel').click();await loaded(f);n(f,'handle').value=HANDLE;n(f,'handle').oninput();
  assert(n(f,'prepare').disabled);await prepare(f);assert.equal(requests(f).length,0);
  n(f,'confirm').checked=true;n(f,'confirm').onchange();assert(!n(f,'prepare').disabled);
  edit(f,GOAL+' changed');gone(f);await prepare(f);assert.equal(requests(f).length,0);f.finish()
});
test('NZ493-04 one exact POST then explicit one GET, zero counters, no START',async()=>{
  const f=await setup();await loaded(f);input(f);const pending=deferred();f.expect(mp(),pending.promise,'POST');
  const a=prepare(f),b=prepare(f);await waitRequest(f,1);assert.equal(n(f,'handle').value,'');assert(!n(f,'confirm').checked);
  assert.deepEqual(JSON.parse(requests(f)[0].options.body),{consent_handle:HANDLE});assert(n(f,'prepare').disabled);
  pending.resolve(reply(200,success()));await Promise.all([a,b]);
  assert.match(n(f,'status').textContent,/READY \/ HOLD_NOT_STARTED/);assert(result(f).includes(MID));assert(!result(f).includes(HANDLE));
  assert.equal(n(f,'mid').value,MID);input(f);await prepare(f);assert.equal(requests(f).length,1);
  mid(f);f.expect(mp()+'/'+MID,reply(200,success()));await verify(f);assert.equal(requests(f).length,2);
  assert.equal(requests(f)[1].method,'GET');assert.match(n(f,'status').textContent,/istoric/);f.finish()
});
test('NZ493-05 malformed, nonpositive and handle echo are uncertain, no retry',async()=>{
  const good=success(),raw=JSON.stringify(good);
  for(const bad of [reply(503,{error:'HOLD_DENIED',outcome:'UNCERTAIN'}),reply(403,{error:'HOLD_DENIED'}),
    reply(200,{...good,operational_authority:0}),reply(200,{...good,used:{...good.used,local:false}}),
    reply(200,{...good,project_id:B}),reply(200,{...good,saved_revision:3}),reply(200,{...good,mission_id:HANDLE}),
    reply(200,null,raw.replace('"status":','"status":"READY","status":')),reply(200,null,'x'.repeat(4097)),
    reply(200,{...good,extra:'SECRET'})]){
    const f=await setup();await loaded(f);input(f);f.expect(mp(),bad,'POST');await prepare(f);
    assert.match(warningText(f),/UNCERTAIN/);assert.equal(result(f),'');assert.equal(n(f,'handle').value,'');
    input(f);await prepare(f);assert.equal(requests(f).length,1);f.finish()
  }
});
test('NZ493-06 selection drift in flight and sticky no replay after refresh',async()=>{
  const f=await setup();await loaded(f);input(f);const pending=deferred();f.expect(mp(),pending.promise,'POST');
  const click=prepare(f);await waitRequest(f,1);await open(f,B,[row(B,D)]);await chat(f,B,D,row(B,D));
  pending.resolve(reply(200,success()));await click;gone(f);assert.match(warningText(f),/UNCERTAIN/);
  await open(f,A);await chat(f);input(f);await prepare(f);assert.equal(requests(f).length,1);f.finish()
});
test('NZ493-07 timeout, manual GET after uncertainty independent mid',async()=>{
  const f=await setup();await loaded(f);input(f);const pending=deferred();f.expect(mp(),pending.promise,'POST');
  const click=prepare(f);await waitRequest(f,1);
  f.allTimers.filter(t=>t.ms===10000).at(-1).fn();pending.reject(Error('lost'));await click;
  assert.match(warningText(f),/UNCERTAIN/);mid(f);f.expect(mp()+'/'+MID,reply(200,success()));await verify(f);
  assert.match(n(f,'status').textContent,/istoric/);assert.match(warningText(f),/UNCERTAIN/);
  input(f);await prepare(f);assert.equal(requests(f).length,2);f.finish()
});
test('NZ493-08 historic GET permits lower rev, wrong mid/higher rev rejected',async()=>{
  const f=await setup();await chat(f,A,C,row(A,C,5));mid(f);
  f.expect(mp()+'/'+MID,reply(200,success(A,C,2)));await verify(f);assert(result(f).includes('Revizie salvată: 2'));
  mid(f);f.expect(mp()+'/'+MID,reply(200,success(A,C,2,D)));await verify(f);assert.equal(result(f),'');assert.match(n(f,'status').textContent,/HOLD/);
  mid(f);f.expect(mp()+'/'+MID,reply(200,success(A,C,6)));await verify(f);assert.equal(result(f),'');
  assert.equal(requests(f).every(x=>x.method==='GET'),true);f.finish()
});
test('NZ493-09 local STOP, lock, visibility and detached DOM clear secret/results',async()=>{
  for(const drift of ['stop','lock','hide','dom','category']){
    const f=await setup();await loaded(f);input(f);const pending=deferred();f.expect(mp(),pending.promise,'POST');
    const click=prepare(f);await waitRequest(f,1);const detached=n(f,'handle');
    if(drift==='stop'){f.run('projectCreateStopReady=false;projectCreateInvalidate()')}
    if(drift==='lock')f.run('lockSession()');
    if(drift==='hide'){f.doc.hidden=true;f.events.visibilitychange()}
    if(drift==='dom'){const panel=n(f,'panel');panel.parent.children=panel.parent.children.filter(x=>x!==panel);panel.parent=null;for(const ob of f.observers)ob([{target:f.doc.documentElement,attributeName:null}])}
    if(drift==='category'){f.get('project-goal-category').value='research';f.get('project-goal-category').onchange()}
    pending.resolve(reply(200,success()));await click;
    assert.equal(detached.value,'');assert(!n(f,'values')||result(f)==='');assert.equal(f.run('projectHandoffAttempted'),true);assert.equal(f.run('projectHandoffUncertain'),true);f.finish()
  }
});
test('NZ493-10 unsent handle cleared on DOM removal and marker drift',async()=>{
  const f=await setup();await loaded(f);input(f);const field=n(f,'handle'),panel=n(f,'panel');
  panel.parent.children=panel.parent.children.filter(x=>x!==panel);panel.parent=null;
  for(const ob of f.observers)ob([{target:f.doc.documentElement,attributeName:null}]);
  assert.equal(field.value,'');assert.equal(requests(f).length,0);f.finish();
  const g=await setup();await loaded(g);input(g);delete g.doc.documentElement.dataset.projectMissionHandoffFixture;
  for(const ob of g.observers)ob([{target:g.doc.documentElement,attributeName:'data-project-mission-handoff-fixture'}]);
  gone(g);await prepare(g);assert.equal(requests(g).length,0);g.finish()
});

test('NZ494-11 exact scoped clearance label, generic status unchanged',async()=>{
  const f=await setup();
  assert.equal(f.get('security-state').textContent,'Fixture pregătire disponibilă · execuție blocată');
  assert.equal(f.get('emergency-stop').disabled,false);assert.equal(f.run('projectCreateStopReady'),true);
  assert(f.visible('project-draft-load'));await loaded(f);assert(n(f,'prepare').disabled);f.finish();
  const g=await setup({handoffMarker:false});
  assert.equal(g.get('security-state').textContent,'Execuție autorizabilă');g.finish()
});
test('NZ494-12 generic or malformed positive never opens READY_ONLY',async()=>{
  for(const [v,raw] of [[{available:true,stopped:false},null],
    [{...scopedStatus(),available:true},null],[{...scopedStatus(),stopped:false},null],
    [{...scopedStatus(),fixture_stop_clear:1},null],[{...scopedStatus(),operational_authority:0},null],
    [{...scopedStatus(),extra:true},null],[{...scopedStatus(),fixture:'OTHER'},null],
    [scopedStatus(),JSON.stringify(scopedStatus()).replace('"fixture_stop_clear":true','"fixture_stop_clear":false,"fixture_stop_clear":true')]]){
    const f=fixture({draftMarker:true});f.expect(STATUS,reply(200,v,raw));await f.run('observeStop(false)');
    assert.equal(f.run('projectCreateStopReady'),false);assert.equal(f.get('emergency-stop').disabled,false);
    assert.notEqual(f.get('security-state').textContent,'Execuție autorizabilă');await prepare(f);await verify(f);
    assert.equal(requests(f).length,0);f.finish()
  }
});
test('NZ494-13 late marker drift and actual STOP latch status remove clearance',async()=>{
  const f=await setup();await loaded(f);input(f);
  delete f.doc.documentElement.dataset.projectMissionHandoffFixture;
  for(const ob of f.observers)ob([{target:f.doc.documentElement,attributeName:'data-project-mission-handoff-fixture'}]);
  assert.equal(f.run('projectCreateStopReady'),false);
  assert.match(f.get('security-state').textContent,/HOLD/);
  f.expect(STATUS,reply(200,scopedStatus()));await f.run('observeStop(false)');
  assert.equal(f.run('projectCreateStopReady'),false);gone(f);await prepare(f);assert.equal(requests(f).length,0);f.finish();
  const g=await setup();await loaded(g);input(g);g.expect(STOP,reply(202,{state:'STOP_REQUESTED'}),'POST');
  g.expect(STATUS,reply(200,scopedStatus(false)));await g.get('emergency-stop').click();
  assert.equal(g.run('projectCreateStopReady'),false);gone(g);await prepare(g);await verify(g);
  assert.equal(requests(g).length,0);assert.match(g.get('security-state').textContent,/neconfirmate/);g.finish()
});
