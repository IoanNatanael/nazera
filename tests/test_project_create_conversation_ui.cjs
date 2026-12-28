'use strict';
// NZ459 whole actual UI with the actual HTML-derived DOM. Removed indexed
// IDs are genuinely absent from lookup; no lazy node creation, browser,
// server, process, storage or real fetch. Source P fixture model adapted
// only in this new test; original VM tests retained exactly.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const {test}=require('node:test');
const src=fs.readFileSync('static/ui.js','utf8');
const html=fs.readFileSync('static/index.html','utf8');
const TOKEN='T'.repeat(43),CODE='B'.repeat(22),A='a'.repeat(32),B='b'.repeat(32),C='c'.repeat(32);
const BASE='/api/projects',STATUS='/api/security/status',STOP='/api/security/emergency-stop',PAIR='/api/security/pair';
const reply=(status,value)=>({status,ok:status>=200&&status<300,text:async()=>JSON.stringify(value),json:async()=>value});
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
function fixture({offline=false,paired=true,marker=false}={}){
  const {doc,ids,body,root}=dom(),calls=[],queue=[],timers=new Map(),allTimers=[],intervals=[],events={};
  if(offline)doc.documentElement.dataset.offlineDemo='1';
  if(marker)doc.documentElement.dataset.projectCreateFixture='1';
  let timer=0,unexpected=0;
  const get=id=>doc.getElementById(id);
  const ctx=vm.createContext({
    document:doc,window:{addEventListener:(k,fn)=>events[k]=fn,scrollTo(){},confirm:()=>true},
    confirm:()=>true,AbortController,TextEncoder,TextDecoder,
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
const list=p=>BASE+'/'+p+'/conversations';
const row=(p,name='Jurnal ș',id=C)=>({id,project_id:p,name,revision:0});
async function open(f,p=A,conversations=[]){
  const pr=p===A?prA:prB;
  f.expect(BASE+'/'+p,reply(200,{project:pr}));
  f.expect(list(p),reply(200,{conversations}));
  await f.run("projectOpen('"+p+"')")
}
async function ready(f,p=A,conversations=[]){
  f.expect(STATUS,reply(200,{available:true,stopped:false}));await f.run('observeStop(false)');
  f.expect(BASE,reply(200,{projects:[prA,prB]}));await f.get('projects-nav').click();
  await open(f,p,conversations)
}
const submit=(f,name='Jurnal ș')=>{f.get('project-create-name').value=name;return f.get('project-create-form').onsubmit({preventDefault(){}})};
const posts=f=>f.calls.filter(x=>x.method==='POST'&&x.path.startsWith(BASE));
const warning=f=>f.get('project-create-status').textContent;
test('NZ459-01 default/read-only/forged-later and offline no action; cap/STOP unknown deny',async()=>{
  for(const marker of [false,true]){
    const f=fixture({marker});await ready(f,A,Array.from({length:16},(_,i)=>row(A,'Chat '+i,i.toString(16).padStart(32,'0'))));
    assert(!f.visible('project-create-form'));await submit(f);assert.equal(posts(f).length,0);f.finish()
  }
  const f=fixture();await ready(f);f.doc.documentElement.dataset.projectCreateFixture='1';
  await submit(f);assert(!f.visible('project-create-form'));assert.equal(posts(f).length,0);f.finish();
  const g=fixture({marker:true});g.expect(BASE,reply(200,{projects:[prA,prB]}));await g.get('projects-nav').click();await open(g);
  assert(!g.visible('project-create-form'));await submit(g);assert.equal(posts(g).length,0);g.finish();
  const h=fixture({marker:true,offline:true,paired:false});await h.pair();assert(!h.visible('project-create-form'));
  await submit(h);assert.equal(posts(h).length,0);h.finish()
});
test('NZ459-02 valid literal name, one exact scoped POST even on duplicate submit',async()=>{
  const f=fixture({marker:true});await ready(f);assert(f.visible('project-create-form'));
  const pending=deferred();f.expect(list(A),pending.promise,'POST');
  const work=submit(f,'  Jurnal ș  ');await flush();
  assert(f.get('project-create-submit').disabled);
  await submit(f,'duplicate');assert.equal(posts(f).length,1);
  const x=posts(f)[0];assert.equal(x.path,list(A));assert.deepEqual(JSON.parse(x.options.body),{name:'Jurnal ș'});
  assert.equal(x.options.headers['Content-Type'],'application/json');
  pending.resolve(reply(201,{conversation:row(A)}));await work;
  assert.match(f.get('project-conversations').textContent,/Jurnal ș/);
  assert.match(warning(f),/creată/);assert(!f.get('project-create-submit').disabled);
  await assert.rejects(f.run("api('"+list(A)+"',{name:'forged generic'})"),/HOLD/);
  f.run('projectExit()');await assert.rejects(f.run("api('"+list(A)+"',{name:'forged legacy'})"),/HOLD/);
  assert.equal(posts(f).length,1);f.finish()
});
test('NZ459-03 exact known rejection, HOLD vs token invalid, malformed duplicate 201 uncertain',async()=>{
  const f=fixture({marker:true});await ready(f);
  f.expect(list(A),reply(409,{error:'CONFLICT'}),'POST');await submit(f);
  assert.match(warning(f),/există/);assert(!f.get('project-create-submit').disabled);
  f.expect(list(A),reply(403,{error:'HOLD_DENIED'}),'POST');await submit(f,'Other');
  assert.equal(f.run('token'),TOKEN);assert(!f.visible('project-create-form'));assert.match(warning(f),/indisponibilă/);f.finish();
  const g=fixture({marker:true});await ready(g);
  const raw='{"conversation":{"id":"'+C+'","project_id":"'+A+'","name":"wrong","name":"Jurnal ș","revision":0}}';
  g.expect(list(A),{status:201,ok:true,text:async()=>raw},'POST');await submit(g);
  assert.match(warning(g),/neconfirmat/);assert(!g.get('project-conversations').textContent.includes('Jurnal'));g.finish()
  const h=fixture({marker:true});await ready(h);
  h.expect(list(A),reply(503,{error:'HOLD_DENIED',outcome:'UNCERTAIN'}),'POST');await submit(h);
  assert.match(warning(h),/neconfirmat/);await submit(h);assert.equal(posts(h).length,1);h.finish()
});
test('NZ459-04 lost response, manual exact GET reconciliation only, failure remains HOLD',async()=>{
  const f=fixture({marker:true});await ready(f);
  f.expect(list(A),Promise.reject(Error('synthetic lost')),'POST');await submit(f);
  assert.match(warning(f),/neconfirmat/);assert(f.visible('project-create-reconcile'));
  await submit(f);assert.equal(posts(f).length,1);
  f.expect(list(A),reply(503,{error:'HOLD_DENIED'}));await f.get('project-create-reconcile').click();
  assert.match(warning(f),/neconfirmat/);
  f.expect(list(A),reply(200,{conversations:[row(A)]}));await f.get('project-create-reconcile').click();
  assert.match(f.get('project-conversations').textContent,/Jurnal ș/);assert.match(warning(f),/citită manual/);
  assert(!f.visible('project-create-form'));assert.equal(posts(f).length,1);f.finish()
});
test('NZ459-05 stale A to B cannot publish name or lock for late 403; only original manual GET',async()=>{
  const f=fixture({marker:true});await ready(f);
  const pending=deferred();f.expect(list(A),pending.promise,'POST');const work=submit(f,'SECRET_A');await flush();
  await open(f,B);assert(posts(f)[0].options.signal.aborted);await submit(f,'NEW_B');
  pending.resolve(reply(403,{error:'Token invalid'}));await work;
  assert.equal(f.run('token'),TOKEN);assert(!f.root.textContent.includes('SECRET_A'));
  assert(!f.visible('project-create-reconcile'));assert.match(warning(f),/neconfirmat/);
  await open(f,A);assert(f.visible('project-create-reconcile'));
  f.expect(list(A),reply(200,{conversations:[]}));await f.get('project-create-reconcile').click();
  assert.equal(posts(f).length,1);assert(!f.visible('project-create-form'));f.finish()
});
test('NZ459-06 current token invalid locks; pagehide pending abort and persisted pageshow never replay',async()=>{
  const f=fixture({marker:true});await ready(f);
  f.expect(list(A),reply(403,{error:'Token invalid'}),'POST');await submit(f);assert.equal(f.run('token'),null);
  assert(!f.visible('project-create-form'));f.finish();
  const g=fixture({marker:true});await ready(g);const pending=deferred();g.expect(list(A),pending.promise,'POST');
  const work=submit(g,'PRIVATE_PENDING');await flush();g.events.pagehide();g.events.pageshow({persisted:true});
  assert(posts(g)[0].options.signal.aborted);pending.resolve(reply(201,{conversation:row(A,'PRIVATE_PENDING')}));await work;
  assert.equal(g.run('token'),null);assert(!g.root.textContent.includes('PRIVATE_PENDING'));
  assert.equal(g.run('projectCreateUncertain'),null);assert.equal(posts(g).length,1);g.finish()
});
test('NZ459-07 STOP while pending and D actual DOM removal preserve header and no write replay',async()=>{
  const f=fixture({marker:true});await ready(f);
  const pending=deferred();f.expect(list(A),pending.promise,'POST');const work=submit(f,'PRIVATE_STOP');await flush();
  f.expect(STOP,reply(202,{state:'STOP_REQUESTED'}),'POST');f.expect(STATUS,reply(200,{available:true,stopped:true,state:'STOP_REQUESTED',persistence:'PERSISTENCE_RECORDED'}));
  await f.get('emergency-stop').click();assert(posts(f)[0].options.signal.aborted);assert(!f.visible('project-create-form'));
  pending.resolve(reply(201,{conversation:row(A,'PRIVATE_STOP')}));await work;
  assert(!f.root.textContent.includes('PRIVATE_STOP'));assert.match(warning(f),/neconfirmat/);
  f.run('showOfflineDemo()');assert.equal(f.get('project-workspace'),null);assert(f.get('emergency-stop'));
  assert(!f.visible('project-create-form'));f.events.pagehide();f.events.pageshow({persisted:true});
  for(const t of f.allTimers)await t.fn();
  assert.equal(posts(f).length,1);assert.equal(f.pathList().filter(p=>p===STOP).length,1);f.finish()
});
