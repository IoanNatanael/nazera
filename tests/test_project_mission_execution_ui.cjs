'use strict';
// NZ503 whole actual UI with actual HTML-derived DOM. Removed indexed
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
  remove(){if(this.parent){this.parent.children=this.parent.children.filter(x=>x!==this);this.parent=null}}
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

const PATH=BASE+'/'+A+'/conversations/'+B+'/missions/'+C+'/offline-demo';
const HANDLE='e'.repeat(32);
const EXPECTED={status:'completed_unreviewed',execution:'TERMINAL_NO_FURTHER_DISPATCH',mode:'demo',
  operational_authority:false,events:15,receipts:3,used:{steps:3,tool:2,local:0,cloud:0},
  artifacts:['parameters.json','wind.csv','report.md']};
const names={parameters:['parameters.json','application/json; charset=utf-8'],wind:['wind.csv','text/csv; charset=utf-8'],report:['report.md','text/markdown; charset=utf-8']};
function artifact(name,mime,text){
  return reply(200,null,text,{headers:{get:k=>({'content-type':mime,'content-length':String(new TextEncoder().encode(text).length),'content-disposition':'attachment; filename="'+name+'"'})[k.toLowerCase()]??null}})
}
function fixture({marker=true,paired=true,extra={},mount=true}={}){
  const {doc,body,root}=dom(),calls=[],queue=[],timers=new Map(),intervals=[],events={},observers=[],downloads=[],revoked=[];
  if(marker)Object.assign(doc.documentElement.dataset,{selectedOfflineFixture:'1',selectedOfflineProject:A,selectedOfflineConversation:B,selectedOfflineMid:C});
  Object.assign(doc.documentElement.dataset,extra);
  const get=id=>doc.getElementById(id);
  const create=doc.createElement;doc.createElement=tag=>{
    const n=create(tag);if(tag==='a')n.click=()=>downloads.push({href:n.href,name:n.download});return n
  };
  doc.addEventListener=(k,fn)=>events[k]=fn;doc.hidden=false;
  let id=0,unexpected=0;
  const blobs=new Map();
  const ctx=vm.createContext({
    document:doc,window:{addEventListener:(k,fn)=>events[k]=fn,scrollTo(){},confirm:()=>true},
    confirm:()=>true,AbortController,TextEncoder,TextDecoder,Uint8Array,Blob,
    URL:{createObjectURL:blob=>{let url='blob:fixture-'+(++id);blobs.set(url,blob);return url},revokeObjectURL:url=>{revoked.push(url);blobs.delete(url)}},
    MutationObserver:class {constructor(fn){observers.push(fn)} observe(){}} ,
    setTimeout:(fn,ms)=>{let key=++id;timers.set(key,{fn,ms});return key},clearTimeout:key=>timers.delete(key),
    setInterval:(fn,ms)=>{intervals.push({fn,ms});return intervals.length},
    async fetch(path,options){
      const method=options.method||'GET';calls.push({path,method,options:{...options,headers:{...options.headers}}});
      const next=queue.shift();
      if(!next||next.path!==path||next.method!==method){unexpected++;throw Error('UNEXPECTED')}
      assert.equal(options.cache,'no-store');assert.equal(options.redirect,'error');
      assert.equal(options.headers['X-Studio-Token'],TOKEN);
      if(method==='GET')assert.equal(options.body,undefined);
      if(path===STOP)assert.deepEqual(JSON.parse(options.body),{});
      return next.result
    }
  },{codeGeneration:{strings:false,wasm:false}});
  const run=code=>vm.runInContext(code,ctx,{timeout:1000});
  run(src);assert.equal(calls.length,0);
  if(paired)run("token='"+TOKEN+"'");
  const mounted=mount?run('selectedOfflineMount()'):false;
  const n=k=>get('selected-offline-'+k);
  const expect=(path,result,method='GET')=>queue.push({path,result,method});
  const enable=()=>{n('handle').value=HANDLE;n('handle').oninput();n('confirm').checked=true;n('confirm').onchange()};
  const click=k=>n(k).onclick();
  const verify=async()=>{expect(PATH,reply(200,EXPECTED));await click('verify')};
  const notify=records=>observers.forEach(fn=>fn(records||[]));
  const finish=()=>{assert.equal(queue.length,0);assert.equal(unexpected,0)};
  return {doc,get,n,run,calls,expect,enable,click,verify,notify,events,timers,intervals,downloads,revoked,blobs,mounted,finish}
}
test('503-01 private initial marker and paired mount only; no pair or pollution',async()=>{
  for(const opts of [{marker:false},{paired:false},{extra:{offlineDemo:'1'}},{extra:{budgetPreviewFixture:'1'}},
                      {extra:{projectMissionHandoffFixture:'1'}},{extra:{selectedOfflineMid:'../bad'}}]){
    const f=fixture(opts);assert.equal(f.mounted,false);assert.equal(f.n('panel').hidden,true);assert.equal(f.calls.length,0)
  }
  const f=fixture({paired:false});await f.get('pairing-form').onsubmit({preventDefault(){}});assert.equal(f.calls.length,0);
  const late=fixture({marker:false});Object.assign(late.doc.documentElement.dataset,{selectedOfflineFixture:'1',selectedOfflineProject:A,selectedOfflineConversation:B,selectedOfflineMid:C});
  assert.equal(late.run('selectedOfflineMount()'),false);
  const good=fixture();assert.equal(good.mounted,true);assert.equal(good.n('panel').hidden,false);assert.equal(good.intervals.length,0);
  assert.equal(good.get('legacy-workspace').hidden,true);assert.equal(good.get('project-workspace').hidden,true);
  await assert.rejects(good.run("api('/api/autonomous')"));await assert.rejects(good.run("api('"+PATH+"',{})"));good.finish()
});
test('503-02 one exact POST with masked handle; manual GET gates artifacts',async()=>{
  const f=fixture();assert(f.n('run').disabled);f.enable();assert.equal(f.n('run').disabled,false);
  const d=deferred();f.expect(PATH,d.promise,'POST');const p=f.click('run');await flush();
  assert.equal(f.n('handle').value,'');assert.equal(f.n('confirm').checked,false);
  await f.click('run');assert.equal(f.calls.length,1);assert.deepEqual(JSON.parse(f.calls[0].options.body),{consent_handle:HANDLE});
  assert.equal(f.get('emergency-stop').disabled,false);d.resolve(reply(200,EXPECTED));await p;
  assert.equal(f.n('parameters').disabled,true);assert.match(f.n('values').textContent,/15 evenimente/);
  await f.verify();assert.equal(f.n('parameters').disabled,false);assert(f.n('run').disabled);
  assert.deepEqual(f.calls.map(x=>[x.path,x.method]),[[PATH,'POST'],[PATH,'GET']]);f.finish()
});
test('503-03 4xx malformed/noncanonical wire UNCERTAIN, never retry; manual GET',async()=>{
  for(const bad of [reply(403,{error:'HOLD_DENIED'}),reply(200,EXPECTED,JSON.stringify(EXPECTED).replace('"events":15','"events":15,"events":15')),
    reply(200,{...EXPECTED,events:true}),reply(200,{...EXPECTED,mission_id:C}),
    reply(200,EXPECTED,' '+JSON.stringify(EXPECTED)),reply(200,EXPECTED,null,{headers:{get:()=>null}})]){
    const f=fixture();f.enable();f.expect(PATH,bad,'POST');await f.click('run');assert.match(f.n('status').textContent,/UNCERTAIN/);
    await f.click('run');assert.equal(f.calls.length,1);await f.verify();assert.equal(f.n('report').disabled,false);f.finish()
  }
});
test('503-04 three fixed downloads; MIME, disposition and bytes exactly',async()=>{
  const f=fixture();await f.verify();
  for(const [key,[name,mime]] of Object.entries(names)){
    const raw='fixture '+name;f.expect(PATH+'/artifacts/'+name,artifact(name,mime,raw));await f.click(key);
    const d=f.downloads.at(-1);assert.equal(d.name,name);assert.equal(await f.blobs.get(d.href).text(),raw)
  }
  for(const timer of f.timers.values())if(timer.ms===1000)timer.fn();
  assert.equal(f.blobs.size,0);assert.equal(f.revoked.length,3);assert.equal(f.downloads.length,3);f.finish()
});
test('503-05 invalid artifact MIME/disposition/size and no injected filename',async()=>{
  for(const bad of [artifact('other.md','text/markdown; charset=utf-8','x'),artifact('report.md','text/html','x'),
    artifact('report.md','text/markdown; charset=utf-8','x'.repeat(65537)),
    artifact('report.md','text/markdown; charset=utf-8','bad text')]){
    const f=fixture();await f.verify();f.expect(PATH+'/artifacts/report.md',bad);await f.click('report');
    assert.equal(f.downloads.length,0);assert(f.n('report').disabled);assert.match(f.n('status').textContent,/HOLD/);f.finish()
  }
});
test('503-06 STOP during POST aborts, canonical STOP only, no status polling',async()=>{
  const f=fixture();f.enable();const d=deferred();f.expect(PATH,d.promise,'POST');const p=f.click('run');await flush();
  f.expect(STOP,reply(202,{state:'STOP_REQUESTED',stopped:true,persisted:false,persistence:'PERSISTENCE_UNCONFIRMED',pending:null,cleanup:'UNCONFIRMED'}),'POST');
  await f.get('emergency-stop').onclick();assert(f.calls[0].options.signal.aborted);d.resolve(reply(200,EXPECTED));await p;
  assert.deepEqual(f.calls.map(x=>x.path),[PATH,STOP]);assert.match(f.get('security-state').textContent,/terminare neconfirmate/);
  assert.equal(f.n('values').textContent,'');assert(f.n('report').disabled);f.finish()
});
test('503-07 marker foreign, DOM and session drift discard late data',async()=>{
  for(const change of [f=>{f.doc.documentElement.dataset.selectedOfflineMid=D;f.notify([{target:f.doc.documentElement,attributeName:'data-selected-offline-mid'}])},
      f=>{f.n('panel').remove();f.notify([])},f=>{f.run("token='rotated'");f.notify([])},f=>{f.run('lockSession()')}]){
    const f=fixture();const d=deferred();f.expect(PATH,d.promise);const p=f.click('verify');await flush();const old=f.n('values');
    change(f);d.resolve(reply(200,EXPECTED));await p;assert.equal(old.textContent,'');assert(f.calls[0].options.signal.aborted);assert.equal(f.downloads.length,0);f.finish()
  }
});
test('503-08 visibility, timeout and pagehide preserve no-replay; manual reconciliation',async()=>{
  const f=fixture();f.enable();let d=deferred();f.expect(PATH,d.promise,'POST');let p=f.click('run');await flush();
  const deadline=[...f.timers.values()].find(x=>x.ms===185000);deadline.fn();d.resolve(reply(200,EXPECTED));await p;
  assert(f.n('run').disabled);assert.match(f.n('status').textContent,/UNCERTAIN/);await f.verify();
  f.doc.hidden=true;f.events.visibilitychange();assert.equal(f.n('values').textContent,'');assert(f.n('report').disabled);
  f.doc.hidden=false;f.events.visibilitychange();assert(f.n('run').disabled);await f.verify();assert.equal(f.n('report').disabled,false);
  f.events.pagehide();assert.equal(f.n('values').textContent,'');assert(f.n('report').disabled);f.finish()
});
