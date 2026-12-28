'use strict';
// NZ477 whole actual UI with the actual HTML-derived DOM. Removed indexed
// IDs are genuinely absent from lookup; no lazy node creation, browser,
// server, process, storage or real fetch. Source P fixture model adapted
// only in this new test; original VM tests retained exactly.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const {test}=require('node:test');
const src=fs.readFileSync('static/ui.js','utf8');
const html=fs.readFileSync('static/index.html','utf8');
const TOKEN='T'.repeat(43),CODE='B'.repeat(22),A='a'.repeat(32),B='b'.repeat(32),C='c'.repeat(32),D='d'.repeat(32);
const BASE='/api/projects',STATUS='/api/security/status',STOP='/api/security/emergency-stop',PAIR='/api/security/pair';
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
  focus(){this.focused=true}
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
function fixture({offline=false,paired=true,marker=false,appendMarker=false,draftMarker=false,cMarker=false,contextMarker=false,registerMarker=true}={}){
  const {doc,ids,body,root}=dom(),calls=[],queue=[],timers=new Map(),allTimers=[],intervals=[],events={};
  if(offline)doc.documentElement.dataset.offlineDemo='1';
  if(marker)doc.documentElement.dataset.projectCreateFixture='1';
  if(appendMarker)doc.documentElement.dataset.projectAppendFixture='1';
  if(draftMarker)doc.documentElement.dataset.projectDraftFixture='1';
  if(cMarker)doc.documentElement.dataset.budgetPreviewFixture='1';
  if(contextMarker)doc.documentElement.dataset.projectContextFixture='1';
  if(registerMarker)doc.documentElement.dataset.projectRegisterFixture='1';
  let timer=0,unexpected=0;
  const get=id=>doc.getElementById(id);
  const ctx=vm.createContext({
    document:doc,window:{addEventListener:(k,fn)=>events[k]=fn,scrollTo(){},confirm:()=>true},
    confirm:()=>true,AbortController,TextEncoder,TextDecoder,Uint8Array,
    setTimeout:(fn,ms)=>{const entry={fn,ms,id:++timer};timers.set(timer,entry);allTimers.push(entry);return timer},
    clearTimeout:id=>timers.delete(id),
    setInterval:(fn,ms)=>{intervals.push({fn,ms});return intervals.length},
    async fetch(path,options){
      const method=options.method||'GET';calls.push({path,method,options});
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
  return {doc,ids,body,root,get,run,calls,expect,submit,pair,pathList,visible,finish,allTimers,intervals,events,timers}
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
  f.expect(STATUS,reply(200,{available:true,stopped:false}));await f.run('observeStop(false)');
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
const cp=(p=A,c=C)=>chatPath(p,c)+'/context-preview';
const click=f=>f.get('project-context-check').click();
const output=f=>f.get('project-context-values')?.textContent||'';
const flag=f=>f.get('project-context-status')?.textContent||'';
const card=f=>f.get('project-context-panel');
const values={memory_hit_count:3,skill_id:'evidence-validation',memory_token_upper_bound:192,skill_token_upper_bound:96,
  context_window:1024,occupied:256,generation_reserve:128,framing_reserve:16,combined_token_upper_bound:688,fits_context_window:true};
const val=(v=values,status='SYNTHETIC_DATA_ONLY')=>({scope:'SYNTHETIC_FIXTURE',operational_authority:false,status,actual_token_count:'UNKNOWN',preview:v});
const wire=(code,j)=>reply(code,j);
const count=f=>f.calls.filter(x=>x.path.endsWith('/context-preview')).length;

const SLOT='8'.repeat(32),SP=BASE+'/registration-slot',P='9'.repeat(32),NAME='Atelier ș';
const regSlot={slots:[{slot:SLOT,label:'Rădăcină demo disponibilă'}]},regProject={id:P,name:NAME,root_status:'VERIFIED'};
const n=(f,k)=>f.get('project-register-'+k);
const openReg=async(f,result=reply(200,regSlot))=>{f.expect(SP,result);await n(f,'open').click()};
const prepare=f=>{n(f,'name').value='  '+NAME+'  ';n(f,'name').oninput();n(f,'slot').checked=true;n(f,'slot').onchange();n(f,'confirm').checked=true;n(f,'confirm').onchange()};
const submitReg=f=>n(f,'submit').click();
const queueSuccess=f=>{f.expect(BASE,reply(200,{project:regProject}),'POST');f.expect(BASE+'/'+P,reply(200,{project:regProject}));f.expect(list(P),reply(200,{conversations:[]}))};
const regPosts=f=>f.calls.filter(x=>x.path===BASE&&x.method==='POST');
test('NZ484-01 explicit marker, one GET, no preselection, exact POST/readback empty project',async()=>{
  const f=fixture({marker:true});await ready(f);assert(n(f,'open')&&!n(f,'open').disabled);
  assert(!f.pathList().includes(SP));await openReg(f);
  assert.equal(n(f,'slot').checked,false);assert.equal(n(f,'confirm').checked,false);assert(n(f,'submit').disabled);
  n(f,'name').value=NAME;n(f,'name').oninput();await submitReg(f);assert.equal(regPosts(f).length,0);
  prepare(f);assert(!n(f,'submit').disabled);queueSuccess(f);await submitReg(f);
  assert.deepEqual(JSON.parse(regPosts(f)[0].options.body),{name:NAME,slot:SLOT});
  assert.equal(f.run('projectSelected'),P);assert.equal(f.run('projectConversation'),null);
  assert.equal(f.get('project-heading').textContent,NAME);assert.match(f.get('project-read-status').textContent,/nu are conversații/);
  assert(n(f,'panel').hidden);assert.equal(n(f,'name').value,'');
  assert.equal(f.pathList().filter(x=>x===SP).length,1);assert.equal(regPosts(f).length,1);f.finish()
});
test('NZ484-02 default/legacy/offline/mixed and generic api denied; cancel, empty inventory',async()=>{
  for(const opts of [{registerMarker:false},{cMarker:true},{paired:false},{offline:true}]){
    const f=fixture(opts);if(!opts.paired&&opts.paired!==false&&!opts.offline)await ready(f);
    if(n(f,'open'))await n(f,'open').click();assert.equal(f.pathList().filter(x=>x===SP).length,0);f.finish()
  }
  const f=fixture();await ready(f);await assert.rejects(f.run("api('/api/projects',{name:'x',slot:'x'})"));
  await assert.rejects(f.run("api('/api/projects/registration-slot')"));
  await openReg(f);prepare(f);
  let prevented=false;n(f,'name').onkeydown({key:'Enter',preventDefault(){prevented=true}});assert(prevented);
  n(f,'cancel').click();assert.equal(regPosts(f).length,0);assert.equal(n(f,'name').value,'');assert(n(f,'panel').hidden);
  f.expect(BASE,reply(200,{projects:[]}));await f.get('project-refresh').click();
  assert(!n(f,'open').disabled);await openReg(f,reply(200,{slots:[]}));assert(n(f,'submit').disabled);assert.match(n(f,'status').textContent,/HOLD.*disponibil/);f.finish()
});
test('NZ484-03 strict slot shape, duplicate keys, utf8/size and no write',async()=>{
  for(const x of [reply(200,{slots:[{slot:SLOT,label:'private path'}]}),reply(200,{slots:[{slot:SLOT,label:regSlot.slots[0].label,path:'x'}]}),
    reply(200,null,'{"slots":[],"slots":[]}'),reply(200,null,' '.repeat(4097)),reply(403,{error:'HOLD_DENIED'})]){
    const f=fixture();await ready(f);await openReg(f,x);prepare(f);await submitReg(f);assert.equal(regPosts(f).length,0);f.finish()
  }
});
test('NZ484-04 shared busy, draft dirty, no overwrite or double request',async()=>{
  const f=fixture({marker:true,appendMarker:true,draftMarker:true,contextMarker:true});await ready(f);
  queueLoad(f,'Saved');await getDraft(f);edit(f,'unsaved');await n(f,'open').click();assert.equal(field(f).value,'unsaved');assert(!f.pathList().includes(SP));
  f.get('project-draft-cancel').click();await openReg(f);prepare(f);
  assert(f.get('project-create-submit').disabled);assert(f.get('project-append-submit').disabled);assert(f.get('project-context-check').disabled);
  const pending=deferred();f.expect(BASE,pending.promise,'POST');const one=submitReg(f);await flush();await submitReg(f);await append(f);assert.equal(regPosts(f).length,1);
  pending.resolve(reply(503,{error:'HOLD_DENIED',outcome:'UNCERTAIN'}));await one;
  assert.match(n(f,'status').textContent,/HOLD/);assert(n(f,'open').disabled);f.finish()
});
test('NZ484-05 malformed receipt or readback, manual GET only retains HOLD',async()=>{
  for(const bad of ['receipt','foreign','nonempty','conflict']){
    const f=fixture();await ready(f);await openReg(f);prepare(f);
    f.expect(BASE,bad==='conflict'?reply(409,{error:'CONFLICT'}):reply(200,{project:bad==='receipt'?{...regProject,id:A}:regProject}),'POST');
    if(bad==='foreign')f.expect(BASE+'/'+P,reply(200,{project:prB}));
    if(bad==='nonempty'){f.expect(BASE+'/'+P,reply(200,{project:regProject}));f.expect(list(P),reply(200,{conversations:[row(P)]}))}
    await submitReg(f);assert.equal(f.run('projectSelected'),A);assert(n(f,'open').disabled);
    f.expect(BASE,reply(200,{projects:bad==='nonempty'?[prA,prB,regProject]:[prA,prB]}));
    if(bad==='nonempty'){f.expect(BASE+'/'+P,reply(200,{project:regProject}));f.expect(list(P),reply(200,{conversations:[]}))}
    await n(f,'reconcile').click();
    assert.match(n(f,'status').textContent,/neconfirmat|conflict/);assert(n(f,'open').disabled);assert.equal(regPosts(f).length,1);f.finish()
  }
});
test('NZ484-06 late response on switch, lock, detached nodes and marker change never renders or retries',async()=>{
  for(const kind of ['switch','lock','detach','marker']){
    const f=fixture();await ready(f);await openReg(f);prepare(f);
    const pending=deferred();f.expect(BASE,pending.promise,'POST');const work=submitReg(f);await flush();
    const name=n(f,'name');
    if(kind==='switch')await open(f,B,[row(B,D)]);
    if(kind==='lock')f.run('lockSession()');
    if(kind==='detach')f.get('project-workspace').replaceChildren();
    if(kind==='marker')delete f.doc.documentElement.dataset.projectRegisterFixture;
    pending.resolve(reply(403,{error:'Token invalid'}));await work;
    assert.equal(name.value,'');assert.equal(regPosts(f).length,1);
    if(kind==='switch'){assert.equal(f.run('projectSelected'),B);assert.equal(f.run('token'),TOKEN)}
    if(kind!=='lock')assert.equal(f.run('token'),TOKEN);
    f.finish()
  }
});
test('NZ484-07 STOP and deadline independent, no automatic retry',async()=>{
  const f=fixture();await ready(f);await openReg(f);prepare(f);
  const pending=deferred();f.expect(BASE,pending.promise,'POST');const work=submitReg(f);await flush();
  f.expect(STOP,reply(202,{state:'STOP_REQUESTED'}),'POST');
  f.expect(STATUS,reply(200,{available:true,stopped:true,state:'STOP_REQUESTED',persistence:'PERSISTENCE_RECORDED'}));
  await f.get('emergency-stop').click();pending.resolve(reply(200,{project:regProject}));await work;
  assert.equal(regPosts(f).length,1);assert(f.pathList().includes(STOP));assert.equal(f.run('projectSelected'),A);assert(n(f,'panel').hidden);f.finish()
  const g=fixture();await ready(g);await openReg(g);prepare(g);
  const late=deferred();g.expect(BASE,late.promise,'POST');const send=submitReg(g);await flush();
  const timer=[...g.timers.values()].find(x=>x.ms===10000);assert(timer);timer.fn();
  late.resolve(reply(200,{project:regProject}));await send;
  assert.equal(g.run('projectSelected'),A);assert.match(n(g,'status').textContent,/HOLD/);
  assert.equal(regPosts(g).length,1);g.finish()
});
