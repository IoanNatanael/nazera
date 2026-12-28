'use strict';
// NZ466 whole actual UI with the actual HTML-derived DOM. Removed indexed
// IDs are genuinely absent from lookup; no lazy node creation, browser,
// server, process, storage or real fetch. Source existing fixture DOM model adapted
// only in this new test; original VM tests retained exactly.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const {test}=require('node:test');
const src=fs.readFileSync('static/ui.js','utf8');
const html=fs.readFileSync('static/index.html','utf8');
const TOKEN='T'.repeat(43),CODE='B'.repeat(22),A='a'.repeat(32),B='b'.repeat(32),C='c'.repeat(32),D='d'.repeat(32);
const BASE='/api/projects',STATUS='/api/security/status',STOP='/api/security/emergency-stop',PAIR='/api/security/pair';
const reply=(status,value)=>({status,ok:status>=200&&status<300,text:async()=>JSON.stringify(value),json:async()=>value});
function deferred(){let resolve,reject;const promise=new Promise((r,j)=>{resolve=r;reject=j});return {promise,resolve,reject}}
const flush=()=>new Promise(resolve=>setImmediate(resolve));
class Node {
  constructor(tag,attrs={}){
    this.tag=tag;if(tag==='a')this.download='';this.attrs=new Map(Object.entries(attrs));this.children=[];this.parent=null;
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
  get isConnected(){let n=this;while(n.parent)n=n.parent;return n.tag==='document'}
  remove(){if(this.parent){this.parent.children.splice(this.parent.children.indexOf(this),1);this.parent=null}}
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
  click(){if(this.tag==='a'){if(this.onDownload)this.onDownload(this);return}return this.onclick?.({isTrusted:true,preventDefault(){}})}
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
function fixture({offline=false,paired=true,marker=false,appendMarker=false,budgetMarker=false,unsupported=false,clickFailure=false}={}){
  const {doc,ids,body,root}=dom(),calls=[],queue=[],timers=new Map(),allTimers=[],intervals=[],events={};
  const downloads=[],created=[],revoked=[],blobs=new Map();
  const originalCreate=doc.createElement;
  doc.createElement=tag=>{const n=originalCreate(tag);if(tag==='a')n.onDownload=a=>{assert.equal(a.parentNode,body);assert(blobs.has(a.href));if(clickFailure)throw Error('download failure');downloads.push({name:a.download,href:a.href,blob:blobs.get(a.href)})};return n};
  if(offline)doc.documentElement.dataset.offlineDemo='1';
  if(budgetMarker)doc.documentElement.dataset.budgetPreviewFixture='1';
  if(marker)doc.documentElement.dataset.projectCreateFixture='1';
  if(appendMarker)doc.documentElement.dataset.projectAppendFixture='1';
  let timer=0,unexpected=0;
  const get=id=>doc.getElementById(id);
  const ctx=vm.createContext({
    document:doc,window:{addEventListener:(k,fn)=>events[k]=fn,scrollTo(){},confirm:()=>true},
    Blob:unsupported?undefined:Blob,performance,URL:{createObjectURL(blob){const url='blob:fixture/'+(created.length+1);created.push(url);blobs.set(url,blob);return url},
      revokeObjectURL(url){assert(blobs.delete(url));revoked.push(url)}},
    Option:function(text,value){let n=new Node("option");n.textContent=text;n.value=value;return n},confirm:()=>true,AbortController,TextEncoder,TextDecoder,Uint8Array,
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
  return {doc,ids,body,root,get,run,calls,expect,submit,pair,pathList,visible,finish,allTimers,intervals,events,timers,downloads,created,revoked,blobs}
}
const positive={stopped:false,pending:0,available:true};
const wire=(status,data,raw=false)=>{
  const payload=new TextEncoder().encode(raw?data:JSON.stringify(data));
  let i=0;
  return {status,ok:status===200,body:{getReader:()=>({
    async read(){if(i>=payload.length)return {done:true};const value=payload.slice(i,i+11);i+=value.length;return {done:false,value}},
    cancel:async()=>{},releaseLock(){}})}}
};
const main=f=>f.doc.querySelector('body > main');
const calc=f=>main(f).children[1],result=f=>main(f).children[2],save=f=>main(f).children[3];
const label='Salvează referința ISA (CSV, sintetic)';
const csv='# SYNTHETIC_ISA_REFERENCE; dry standard atmosphere; no measurements; T0=288.15 K; p0=101325 Pa; lapse=0.0065 K/m; g=9.80665 m/s^2; R=287.05287 J/(kg K)\r\n'+
  'altitude_m,density_kg_m3\r\n0,1.2250\r\n1000,1.1116\r\n2000,1.0065\r\n';
async function ready(opts={}){
  const f=fixture({offline:true,paired:false,...opts});await f.pair(positive);
  assert.equal(save(f).textContent,label);assert(save(f).hidden);assert(save(f).disabled);
  f.expect(STATUS,reply(200,positive));await calc(f).click();
  assert.match(result(f).textContent,/ISA sintetic · fără măsurători\n0 m · 1\.2250 kg\/m³\n1000 m · 1\.1116 kg\/m³\n2000 m · 1\.0065 kg\/m³/);
  assert.equal(f.downloads.length,0);return f
}
const statusCalls=f=>f.calls.filter(x=>x.path===STATUS).length;
const cleanup=f=>{assert.equal(f.body.children.filter(n=>n.tag==='a').length,0);const timer=[...f.timers.values()].find(x=>x.ms===1000);assert(timer);timer.fn();assert.equal(f.blobs.size,0);assert.deepEqual(f.revoked,f.created)};
test('NZ466-01 real HTML D calculation then explicit one-shot CSV with exact bytes and cleanup',async()=>{
  const f=await ready();assert(!save(f).hidden);assert(!save(f).disabled);
  assert.deepEqual(f.pathList(),[PAIR,STATUS,STATUS]);
  // Arbitrary DOM text is never exported.
  result(f).textContent='PRIVATE arbitrary input / path / token '+TOKEN;
  await save(f).onclick({isTrusted:false});assert.equal(statusCalls(f),2);
  const d=deferred();f.expect(STATUS,d.promise);const a=save(f).click(),b=save(f).click();
  assert.equal(statusCalls(f),3);assert(save(f).disabled);
  d.resolve(wire(200,positive));await Promise.all([a,b]);
  assert.equal(f.downloads.length,1);const item=f.downloads[0];
  assert.equal(item.name,'isa-synthetic-reference.csv');assert.equal(item.blob.type,'text/csv;charset=utf-8');
  assert.equal(await item.blob.text(),csv);assert.equal(item.blob.size,Buffer.byteLength(csv));assert(item.blob.size<=256);
  assert(!save(f).disabled);cleanup(f);f.finish()
});
test('NZ466-02 ordinary, P, C and unpaired D: no exposed control or requests',async()=>{
  for(const opts of [{paired:true},{marker:true,paired:true},{appendMarker:true,paired:true},{budgetMarker:true,paired:true},{offline:true,paired:false}]){
    const f=fixture(opts);assert(!descendants(f.root).some(n=>n.textContent===label));assert.equal(f.calls.length,0);f.finish()
  }
  for(const opts of [{marker:true},{appendMarker:true},{budgetMarker:true}]){
    const f=await ready(opts);assert(save(f).hidden);await save(f).click();assert.equal(statusCalls(f),2);f.finish()
  }
});
test('NZ466-03 failed calculation, unavailable authority and disabled or pending STOP deny',async()=>{
  for(const state of [{stopped:true,pending:0,available:true},{stopped:false,pending:0,available:false},{}]){
    const f=fixture({offline:true,paired:false});await f.pair(positive);f.expect(STATUS,reply(200,state));await calc(f).click();
    assert.equal(result(f).textContent,'Demo blocat');assert(save(f).hidden);await save(f).click();assert.equal(statusCalls(f),2);f.finish()
  }
  for(const mode of ['disabled','pending']){
    const f=await ready();if(mode==='disabled')f.get('emergency-stop').disabled=true;else f.run('stopPending=true');
    await save(f).click();assert.equal(statusCalls(f),2);assert.equal(f.downloads.length,0);f.finish()
  }
});
test('NZ466-04 bounded exact positive status only; malformed, unknown, STOP, transport refusal',async()=>{
  const negatives=[wire(200,{...positive,stopped:true}),wire(200,{...positive,pending:1}),wire(200,{available:true,stopped:false}),
    wire(200,'{"stopped":true,"stopped":false,"pending":0,"available":true}',true),wire(200,' '.repeat(257),true),
    wire(200,{...positive,available:false}),wire(503,{}),wire(200,{...positive,state:'STOP_REQUESTED'})];
  for(const r of negatives){const f=await ready();f.expect(STATUS,r);await save(f).click();assert.equal(f.downloads.length,0);assert(save(f).disabled);await save(f).click();assert.equal(statusCalls(f),3);f.finish()}
  const f=await ready();f.expect(STATUS,Promise.reject(Error('loss')));await save(f).click();assert.equal(f.downloads.length,0);assert(save(f).hidden);f.finish()
});
test('NZ466-05 current 403 locks, stale 403 after pagehide/replaced view must not lock or download',async()=>{
  let f=await ready();f.expect(STATUS,wire(403,{}));await save(f).click();assert.equal(f.run('token'),null);assert.equal(f.downloads.length,0);f.finish();
  for(const reason of ['pagehide','replacement','removed','lock']){
    f=await ready();const d=deferred(),old=save(f);f.expect(STATUS,d.promise);const call=old.click();
    if(reason==='pagehide')f.events.pagehide();
    if(reason==='replacement')f.run('showOfflineDemo()');
    if(reason==='removed')main(f).replaceChildren(main(f).children[0]);
    if(reason==='lock')f.run('lockSession()');
    const before=f.run('token');d.resolve(wire(403,{}));await call;
    assert.equal(f.run('token'),before);assert.equal(f.downloads.length,0);
    if(reason==='replacement')assert(save(f).hidden);f.finish()
  }
  f=fixture({offline:true,paired:false});await f.pair(positive);
  const oldResult=result(f),awaitCalc=deferred();f.expect(STATUS,awaitCalc.promise);const pending=calc(f).click();
  const priorText=oldResult.textContent;main(f).replaceChildren(main(f).children[0]);
  awaitCalc.resolve(reply(200,positive));await pending;assert.equal(oldResult.textContent,priorText);assert.equal(f.downloads.length,0);f.finish()
});
test('NZ466-06 awaited STOP, deadline, detached body stream, and URL lifecycle on pagehide',async()=>{
  let f=await ready(),d=deferred();f.expect(STATUS,d.promise);let call=save(f).click();
  f.expect(STOP,reply(202,{state:'STOP_REQUESTED'}),'POST');f.expect(STATUS,reply(200,{state:'STOP_REQUESTED',persistence:'PERSISTENCE_RECORDED'}));
  await f.get('emergency-stop').onclick();d.resolve(wire(200,positive));await call;
  assert.equal(f.downloads.length,0);assert(save(f).hidden);f.finish();
  f=await ready();d=deferred();f.expect(STATUS,d.promise);call=save(f).click();
  const timer=[...f.timers.values()].find(x=>x.ms===3000);assert(timer);timer.fn();d.resolve(wire(200,positive));await call;
  assert.equal(f.downloads.length,0);assert(save(f).hidden);f.finish();
  f=await ready();d=deferred();let reading=false;f.expect(STATUS,{status:200,ok:true,body:{getReader:()=>({read(){reading=true;return d.promise},cancel:async()=>{},releaseLock(){}})}});
  call=save(f).click();await flush();assert(reading);const old=save(f);main(f).replaceChildren(main(f).children[0]);d.resolve({done:true});await call;assert.equal(f.downloads.length,0);assert.equal(old.parentNode,null);f.finish();
  f=await ready();f.expect(STATUS,wire(200,positive));await save(f).click();assert.equal(f.blobs.size,1);f.events.pagehide();assert.equal(f.blobs.size,0);assert.deepEqual(f.created,f.revoked);assert.equal(f.body.children.filter(n=>n.tag==='a').length,0);f.finish()
});

test('NZ466-07 unsupported local Blob or failed click: no fallback, link and URL cleanup',async()=>{
  let f=await ready({unsupported:true});await save(f).click();
  assert.equal(statusCalls(f),2);assert.equal(f.downloads.length,0);assert(save(f).hidden);f.finish();
  f=await ready({clickFailure:true});f.expect(STATUS,wire(200,positive));await save(f).click();
  assert.equal(statusCalls(f),3);assert.equal(f.downloads.length,0);assert.equal(f.blobs.size,0);
  assert.deepEqual(f.created,f.revoked);assert.equal(f.body.children.filter(n=>n.tag==='a').length,0);
  assert(save(f).hidden);await save(f).click();assert.equal(statusCalls(f),3);f.finish()
});
