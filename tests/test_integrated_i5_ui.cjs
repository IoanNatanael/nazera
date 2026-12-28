'use strict';
// NZ456 whole actual UI with the actual HTML-derived DOM. Removed indexed
// IDs are genuinely absent from lookup; no lazy node creation, browser,
// server, process, storage or real fetch. Source P fixture model adapted
// only in this test. NZ472 revises the NZ466 fourth-control contract;
// all five original I5 scenarios and their historical failed evidence remain.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const {test}=require('node:test');
const src=fs.readFileSync('static/ui.js','utf8');
const html=fs.readFileSync('static/index.html','utf8');
const TOKEN='T'.repeat(43),CODE='B'.repeat(22),A='a'.repeat(32),C='c'.repeat(32);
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
  // Same actual tree-derived connectivity used by the NZ466 CSV oracle.
  get parentNode(){return this.parent}
  get isConnected(){let n=this;while(n.parent)n=n.parent;return n.tag==='document'}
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
function fixture({offline=true,paired=false}={}){
  const {doc,ids,body,root}=dom(),calls=[],queue=[],timers=new Map(),allTimers=[],intervals=[],events={};
  const originalHeader=doc.querySelector('body > main').querySelector('header');
  const create=doc.createElement;let implicitLinks=0;
  doc.createElement=tag=>{if(tag==='a')implicitLinks++;return create(tag)};
  if(offline)doc.documentElement.dataset.offlineDemo='1';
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
  const finish=()=>{assert.equal(queue.length,0);assert.equal(unexpected,0);assert.equal(implicitLinks,0,'no automatic download link')};
  return {doc,ids,body,root,get,run,calls,expect,submit,pair,pathList,visible,finish,allTimers,intervals,events,timers,originalHeader}
}
function verifyDemo(f){
  const main=f.doc.querySelector('body > main'),aside=f.doc.querySelector('body > aside');
  // Exact ordered allowlist, not a relaxed child-count ceiling.
  assert.deepEqual(main.children.map(n=>n.tag),['header','button','pre','button']);
  const [header,calculate,result,csv]=main.children;
  assert.equal(header,f.originalHeader);
  assert(header.querySelector('button[id="emergency-stop"]')===f.ids.get('emergency-stop'));
  assert.equal(calculate.textContent,'Demo ISA · Restricted · Learning OFF · Free-only');
  assert.equal(typeof calculate.onclick,'function');
  assert.equal(result.tag,'pre');
  assert.equal(csv.textContent,'Salvează referința ISA (CSV, sintetic)');
  assert.equal(csv.type,'button');assert.equal(typeof csv.onclick,'function');
  assert(csv.hidden&&csv.disabled,'CSV unavailable before successful current calculation or after invalidation');
  assert([header,calculate,result,csv].every(n=>n.parentNode===main&&n.isConnected));
  for(const id of ['project-workspace','project-messages','project-read-status','legacy-workspace','autonomous','error','connections',
      'project-draft-panel','project-draft-load','project-draft-text','project-draft-save','project-draft-discard',
      'project-draft-cancel','project-draft-reconcile','project-draft-status','project-append-form','project-append-text',
      'project-append-submit','project-append-status','project-append-reconcile']){
    assert(f.ids.has(id),'HTML fixture contains '+id);
    assert.equal(f.get(id),null,'DOM child genuinely removed: '+id);
  }
  assert(aside.hidden&&aside.inert);
  assert(f.get('emergency-stop'));
  assert.equal(f.run("projectMode"),false);
  assert.equal(f.run("projectRun"),null);
  assert.equal(f.run("projectInventory.size+projectChats.size"),0);
  assert.equal(f.run("projectSelected"),null);assert.equal(f.run("projectConversation"),null);
  assert.equal(f.get('project-list').children.length,0);
  assert.equal(f.get('project-conversations').children.length,0);
  return main
}
async function inactiveEntries(f){
  const before=f.calls.length;
  // Actual surviving hidden aside nodes, not synthetic replacement lookups.
  for(const id of ['projects-nav','project-refresh','legacy-nav','new','settings-nav','external-nav','eco-nav','intel-nav','agent-nav'])
    await f.get(id).click();
  for(const fn of ['refreshProviders()','refreshMissions()','render("stale")','agentRoutes()','agentList()','agentRender("stale")','agentOpen("stale")','openMission("stale")'])
    await f.run(fn);
  if(f.run('token')){
    await assert.rejects(f.run("api('/api/projects')"),/HOLD/);
    await assert.rejects(f.run("api('/api/missions')"),/HOLD/);
    await assert.rejects(f.run("downloadFile('/export')"),/HOLD/);
  }
  // Simulate stale selections observed by timer callbacks: offline check must
  // happen before touching missing autonomous/legacy nodes.
  f.run("selected='old';agentSelected='old'");
  for(const x of f.intervals)await x.fn();
  f.run("selected=null;agentSelected=null");
  assert.equal(f.calls.length,before)
}
test('I506 actual removed DOM after successful offline pairing, only allowable requests and legacy/project entries inert',async()=>{
  const f=fixture();await f.pair();const main=verifyDemo(f);
  assert(f.visible('emergency-stop'));assert.equal(f.get('pairing-panel').hidden,true);
  assert.deepEqual(f.pathList(),[PAIR,STATUS]);
  await inactiveEntries(f);assert.equal(verifyDemo(f),main);
  f.finish()
});
test('I507 fixed ISA preview and actual global STOP header remain usable after main replacement',async()=>{
  const f=fixture();await f.pair();const main=verifyDemo(f),button=main.children[1],result=main.children[2],csv=main.children[3];
  f.expect(STATUS,reply(200,{available:true,stopped:false}));await button.click();
  assert.match(result.textContent,/0 m · 1\.2250.*\n1000 m · 1\.1116.*\n2000 m · 1\.0065/);
  // Paired current connected D view + positive observed STOP state only.
  assert.equal(f.run('offlineIsaReady(offlineIsaView)'),true);
  assert(!csv.hidden&&!csv.disabled);
  assert.equal(f.run('offlineIsaView.url'),null);
  assert.deepEqual(f.pathList(),[PAIR,STATUS,STATUS]);
  f.expect(STOP,reply(202,{state:'STOP_REQUESTED'}),'POST');
  f.expect(STATUS,reply(200,{available:true,stopped:true,state:'STOP_REQUESTED',persistence:'PERSISTENCE_RECORDED'}));
  await f.get('emergency-stop').click();
  assert(f.get('emergency-stop').disabled);assert.match(f.get('security-state').textContent,/terminare neconfirmată/);
  assert(csv.hidden&&csv.disabled);
  assert.deepEqual(f.pathList(),[PAIR,STATUS,STATUS,STOP,STATUS]);
  for(const x of f.allTimers)await x.fn();await inactiveEntries(f);f.finish()
});
test('I508 403 lock, pagehide and persisted pageshow after real deletion, no replay or dereference',async()=>{
  const f=fixture();await f.pair();verifyDemo(f);
  f.expect(STATUS,reply(403,{error:'Token invalid'}));await assert.rejects(f.run("api('/api/security/status')"),/Sesiune invalidă/);
  assert.equal(f.run('token'),null);assert.equal(f.run('pairingInvalid'),true);
  assert(f.get('pairing-form').hidden);assert(!f.visible('emergency-stop'));
  f.events.pagehide();f.events.pageshow({persisted:true});f.events.pagehide();
  verifyDemo(f);await f.submit();await inactiveEntries(f);
  for(const x of f.allTimers)await x.fn();
  assert.deepEqual(f.pathList(),[PAIR,STATUS,STATUS]);f.finish()
});
test('I509 pending P body abort before offline removal; stale 403 cannot lock or publish and legacy timer cannot dereference',async()=>{
  // Separate non-demo synthetic project fixture. Switch via the exact D
  // presentation function only to exercise an adversarial pending read.
  const f=fixture({offline:false,paired:true});
  const pr={id:A,name:'Atlas',root_status:'VERIFIED'},chat={id:C,project_id:A,name:'Jurnal',revision:2};
  f.expect(BASE,reply(200,{projects:[pr]}));await f.get('projects-nav').click();
  f.expect(BASE+'/'+A,reply(200,{project:pr}));
  f.expect(BASE+'/'+A+'/conversations',reply(200,{conversations:[chat]}));
  await f.run("projectOpen('"+A+"')");
  const path=BASE+'/'+A+'/conversations/'+C;
  f.expect(path,reply(200,{conversation:chat,messages:[{seq:1,text:'SYNTHETIC_OLD_HISTORY'},{seq:2,text:'x'}]}));
  await f.run("projectOpenChat('"+A+"','"+C+"')");
  assert.match(f.get('project-messages').textContent,/SYNTHETIC_OLD_HISTORY/);
  f.run("err(Error('synthetic prior legacy timer'))");
  const pending=deferred();f.expect(path,{status:403,ok:false,text:()=>pending.promise});
  const work=f.run("projectOpenChat('"+A+"','"+C+"')");await flush();
  const signal=f.calls.at(-1).options.signal;assert(!signal.aborted);
  f.doc.documentElement.dataset.offlineDemo='1';f.run("showOfflineDemo()");
  verifyDemo(f);assert(signal.aborted);
  // Remove attribute to prove this document remains offline after replacement.
  delete f.doc.documentElement.dataset.offlineDemo;
  pending.resolve(JSON.stringify({error:'Token invalid'}));await work;
  assert.equal(f.run('token'),TOKEN);
  assert(!f.root.textContent.includes('SYNTHETIC_OLD_HISTORY'));
  const count=f.calls.length;for(const x of f.allTimers)await x.fn();await inactiveEntries(f);
  assert.equal(f.calls.length,count);verifyDemo(f);
  f.events.pagehide();f.events.pageshow({persisted:true});assert.equal(f.run('token'),null);verifyDemo(f);f.finish()
});
test('I510 lost STOP/status and locked offline page never restore project or legacy shell',async()=>{
  const f=fixture();await f.pair();verifyDemo(f);
  f.expect(STOP,Promise.reject(Error('synthetic lost response')),'POST');
  // STOP catch observes status once, not another POST.
  f.expect(STATUS,reply(200,{available:false,stopped:true,state:'STOP_REQUESTED',persistence:'PERSISTENCE_UNCONFIRMED'}));
  await f.get('emergency-stop').click();await flush();
  assert(f.get('emergency-stop').disabled);
  assert.match(f.get('security-state').textContent,/neconfirmate/);
  f.events.pagehide();f.events.pageshow({persisted:true});
  for(const x of f.allTimers)await x.fn();
  assert.equal(f.pathList().filter(x=>x===STOP).length,1);
  verifyDemo(f);f.finish()
});
