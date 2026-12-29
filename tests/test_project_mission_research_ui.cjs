'use strict';
// NZ529 whole actual UI with actual HTML-derived DOM. Removed indexed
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

const PATH=BASE+'/'+A+'/conversations/'+B+'/missions/'+C+'/research-result';
const EXPECTED={status:'BIBLIOGRAPHIC_ARTIFACTS_VERIFIED',execution:'PAUSED_NO_FURTHER_DISPATCH',mode:'demo',
  operational_authority:false,evidence_status:'UNVERIFIED_METADATA',scientific_validation:'UNCONFIRMED',events:7,receipts:1,used:{steps:1,tool:1,local:0,cloud:0},
  artifacts:['sources.json','report.md','verification.json','fixture-response.json'],captured_files:6};
const names={sources:['sources.json','application/json'],report:['report.md','text/markdown; charset=utf-8'],
  verification:['verification.json','application/json'],fixture:['fixture-response.json','application/json']};
const samples=Object.fromEntries(Object.values(names).map(([name])=>[name,Uint8Array.from(fs.readFileSync('docs/examples/nz527-selected-research/'+name))]));
function wire(bytes,mime='application/json; charset=utf-8',name=null,overrides={}){
  let offset=0;
  return {status:200,ok:true,redirected:false,
    headers:{get:k=>({'content-type':mime,'content-length':String(bytes.length),
      'content-disposition':name===null?null:'attachment; filename="'+name+'"'})[k.toLowerCase()]??null},
    body:{getReader:()=>({read:async()=>offset<bytes.length?{done:false,value:bytes.slice(offset,offset+=Math.min(4096,bytes.length-offset))}:{done:true},
      cancel(){},releaseLock(){}})},...overrides}
}
const terminal=(value=EXPECTED,raw=null,overrides={})=>wire(new TextEncoder().encode(raw===null?JSON.stringify(value):raw),'application/json; charset=utf-8',null,overrides);
function artifact(key,override={}){const [name,mime]=names[key];return wire(samples[name],mime,name,override)}
function fixture({marker=true,paired=true,extra={},mount=true,crypto=webcrypto}={}){
  const {doc,body,root}=dom(),calls=[],queue=[],timers=new Map(),intervals=[],events={},observers=[],downloads=[],revoked=[];
  if(marker)Object.assign(doc.documentElement.dataset,{selectedResearchFixture:'1',selectedResearchProject:A,selectedResearchConversation:B,selectedResearchMid:C});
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
    confirm:()=>true,AbortController,TextEncoder,TextDecoder,Uint8Array,Blob,crypto,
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
      if(method==='GET'){assert.equal(options.body,undefined);assert.equal(options.credentials,'omit')}
      if(path===STOP)assert.deepEqual(JSON.parse(options.body),{});
      return next.result
    }
  },{codeGeneration:{strings:false,wasm:false}});
  const run=code=>vm.runInContext(code,ctx,{timeout:1000});
  run(src);assert.equal(calls.length,0);
  if(paired)run("token='"+TOKEN+"'");
  const mounted=mount?run('researchResultMount()'):false;
  const n=k=>get('selected-research-'+k);
  const expect=(path,result,method='GET')=>queue.push({path,result,method});
  const click=(k,trusted=true)=>n(k).onclick({isTrusted:trusted});
  const verify=async()=>{expect(PATH,terminal());await click('verify');assert.equal(n('sources').disabled,false)};
  const notify=records=>observers.forEach(fn=>fn(records||[]));
  const finish=()=>{assert.equal(queue.length,0);assert.equal(unexpected,0)};
  return {doc,get,n,run,calls,expect,click,verify,notify,events,timers,intervals,downloads,revoked,blobs,mounted,finish}
}
test('529-01 private initial exact marker, already paired and mixed denial',async()=>{
  for(const opts of [{marker:false},{paired:false},{crypto:{}},{extra:{offlineDemo:'1'}},{extra:{budgetPreviewFixture:'1'}},
    {extra:{projectMissionHandoffFixture:'1'}},{extra:{selectedOfflineFixture:'1'}},{extra:{selectedSoftwareFixture:'1'}},{extra:{selectedResearchMid:'../bad'}}]){
    const f=fixture(opts);assert.equal(f.mounted,false);assert.equal(f.n('panel').hidden,true);assert.equal(f.calls.length,0)
  }
  const f=fixture({paired:false});await f.get('pairing-form').onsubmit({preventDefault(){}});assert.equal(f.calls.length,0);
  const late=fixture({marker:false});
  Object.assign(late.doc.documentElement.dataset,{selectedResearchFixture:'1',selectedResearchProject:A,selectedResearchConversation:B,selectedResearchMid:C});
  late.notify([{target:late.doc.documentElement,attributeName:'data-selected-research-fixture'}]);
  assert.equal(late.run('researchResultMount()'),false);
  delete late.doc.documentElement.dataset.selectedResearchFixture;delete late.doc.documentElement.dataset.selectedResearchProject;
  delete late.doc.documentElement.dataset.selectedResearchConversation;delete late.doc.documentElement.dataset.selectedResearchMid;
  await assert.rejects(late.run("api('/api/autonomous')"));late.finish();
  const good=fixture();assert.equal(good.mounted,true);assert.equal(good.n('panel').hidden,false);assert.equal(good.intervals.length,0);
  assert.equal(good.get('legacy-workspace').hidden,true);assert.equal(good.get('project-workspace').hidden,true);
  await assert.rejects(good.run("api('/api/autonomous')"));await assert.rejects(good.run("api('"+PATH+"')"));
  await assert.rejects(good.run("downloadFile('/api/missions/x/files/x','x')"));
  good.run('projectEnter();showOfflineDemo()');assert.equal(good.calls.length,0);
  await good.get('pairing-form').onsubmit({preventDefault(){}});assert.equal(good.calls.length,0);good.finish()
});
test('529-02 manual terminal and four exact byte downloads via real WebCrypto',async()=>{
  const f=fixture();
  await f.click('sources');await f.click('verify',false);assert.equal(f.calls.length,0);
  await f.verify();assert.match(f.n('values').textContent,/Integritatea fișierelor · verificată/);
  assert.match(f.n('values').textContent,/1 pas · 1 instrument · 0 modele/);
  assert.match(f.n('values').textContent,/UNVERIFIED_METADATA · Fără căutare live/);
  assert.match(f.n('values').textContent,/NECONFIRMATĂ/);
  for(const [key,[name]] of Object.entries(names)){
    f.expect(PATH+'/artifacts/'+name,artifact(key));await f.click(key);
    const d=f.downloads.at(-1);assert.equal(d.name,name);
    assert.deepEqual(new Uint8Array(await f.blobs.get(d.href).arrayBuffer()),samples[name])
  }
  for(const timer of [...f.timers.values()])if(timer.ms===1000)timer.fn();
  assert.equal(f.blobs.size,0);assert.equal(f.downloads.length,4);assert.equal(f.revoked.length,4);
  assert.equal(f.calls.length,5);assert(!f.n('values').textContent.includes(TOKEN));f.finish()
});
test('529-03 strict terminal canonical ordered shape and no auto retry',async()=>{
  for(const bad of [terminal({...EXPECTED,events:true}),terminal({...EXPECTED,scientific_validation:'VERIFIED'}),terminal({...EXPECTED,evidence_status:'VERIFIED'}),terminal(EXPECTED,JSON.stringify(EXPECTED).replace('"events":7','"events":7,"events":7')),
    terminal({...EXPECTED,mission_id:C}),terminal(EXPECTED,' '+JSON.stringify(EXPECTED)),terminal(EXPECTED,null,{redirected:true}),
    terminal(EXPECTED,null,{headers:{get:()=>null}}),
    terminal(EXPECTED,null,{body:{getReader:()=>({read:async()=>({done:true,value:new Uint8Array([1])}),releaseLock(){},cancel(){}})}}),wire(new TextEncoder().encode(JSON.stringify(EXPECTED)),'application/json; charset=utf-8','other')]){
    const f=fixture();f.expect(PATH,bad);await f.click('verify');
    assert.equal(f.n('sources').disabled,true);assert.match(f.n('status').textContent,/HOLD/);
    await f.click('sources');assert.equal(f.calls.length,1);f.finish()
  }
});
test('529-04 attachment strict length MIME disposition UTF8 and SHA mismatch',async()=>{
  const [name,mime]=names.sources,raw=samples[name];
  const changed=raw.slice();changed[0]^=1;const invalid=raw.slice();invalid[0]=255;
  for(const bad of [wire(raw,'text/html',name),wire(raw,mime,'other.py'),wire(raw.slice(0,-1),mime,name),
    wire(changed,mime,name),wire(invalid,mime,name),wire(raw,mime,name,{redirected:true}),
    wire(raw,mime,name,{headers:{get:k=>({'content-type':mime,'content-length':String(raw.length),'content-disposition':'attachment; filename=+name+','content-encoding':'gzip'})[k.toLowerCase()]??null}}),
    wire(raw,mime,name,{headers:{get:k=>({'content-type':mime,'content-length':'704','content-disposition':'attachment; filename="'+name+'"'})[k.toLowerCase()]??null}})]){
    const f=fixture();await f.verify();f.expect(PATH+'/artifacts/'+name,bad);await f.click('sources');
    assert.equal(f.downloads.length,0);assert(f.n('sources').disabled);assert.match(f.n('status').textContent,/HOLD/);f.finish()
  }
});
test('529-05 late marker DOM lock and session drift invalidate before terminal body',async()=>{
  for(const change of [f=>{f.doc.documentElement.dataset.selectedResearchMid=D;f.notify([{target:f.doc.documentElement,attributeName:'data-selected-research-mid'}])},
    f=>{f.n('panel').remove();f.notify([])},f=>{f.run("token='rotated'");f.notify([])},f=>f.run('lockSession()')]){
    const f=fixture();const d=deferred();f.expect(PATH,d.promise);const p=f.click('verify');await flush();const old=f.n('values');
    change(f);d.resolve(terminal());await p;assert.equal(old.textContent,'');assert(f.calls[0].options.signal.aborted);assert.equal(f.downloads.length,0);f.finish()
  }
});
test('529-06 STOP during GET pending body, canonical STOP only',async()=>{
  const f=fixture();const d=deferred();f.expect(PATH,d.promise);const p=f.click('verify');await flush();
  f.expect(STOP,reply(202,{state:'STOP_REQUESTED',stopped:true,persisted:false,persistence:'PERSISTENCE_UNCONFIRMED',pending:null,cleanup:'UNCONFIRMED'}),'POST');
  await f.get('emergency-stop').onclick();assert(f.calls[0].options.signal.aborted);d.resolve(terminal());await p;
  assert.deepEqual(f.calls.map(x=>x.path),[PATH,STOP]);assert.match(f.get('security-state').textContent,/terminare neconfirmate/);
  assert.equal(f.n('values').textContent,'');assert(f.n('sources').disabled);f.finish()
});
test('529-07 STOP and visibility during guarded WebCrypto digest',async()=>{
  for(const stop of [true,false]){
    const hash=deferred(),started=deferred(),crypto={subtle:{digest:(alg,bytes)=>{started.resolve();return hash.promise.then(()=>webcrypto.subtle.digest(alg,bytes))}}};
    const f=fixture({crypto});await f.verify();f.expect(PATH+'/artifacts/sources.json',artifact('sources'));const p=f.click('sources');await started.promise;
    if(stop){
      f.expect(STOP,reply(202,{state:'STOP_REQUESTED',stopped:true,persisted:false,persistence:'PERSISTENCE_UNCONFIRMED',pending:null,cleanup:'UNCONFIRMED'}),'POST');
      await f.get('emergency-stop').onclick()
    }else{f.doc.hidden=true;f.events.visibilitychange()}
    hash.resolve();await p;assert.equal(f.downloads.length,0);assert(f.calls[1].options.signal.aborted);assert(f.n('sources').disabled);f.finish()
  }
});
test('529-08 timeout pagehide and hash rejection, no retry or leaked URL',async()=>{
  for(const action of ['timeout','pagehide','reject']){
    const hash=deferred(),started=deferred(),crypto={subtle:{digest:(alg,bytes)=>{started.resolve();return hash.promise.then(()=>webcrypto.subtle.digest(alg,bytes))}}};
    const f=fixture({crypto});await f.verify();f.expect(PATH+'/artifacts/sources.json',artifact('sources'));const p=f.click('sources');await started.promise;
    if(action==='timeout'){[...f.timers.values()].find(x=>x.ms===10000).fn();hash.resolve()}
    else if(action==='pagehide'){f.events.pagehide();hash.resolve()}else hash.reject(Error('digest denied'));
    await p;assert.equal(f.downloads.length,0);assert(f.n('sources').disabled);assert.equal(f.blobs.size,0);f.finish()
  }
});
test('529-09 revoke previous URL on hidden, verify explicitly after return',async()=>{
  const f=fixture();await f.verify();f.expect(PATH+'/artifacts/report.md',artifact('report'));await f.click('report');
  assert.equal(f.blobs.size,1);f.doc.hidden=true;f.events.visibilitychange();assert.equal(f.blobs.size,0);
  f.doc.hidden=false;f.events.visibilitychange();assert(f.n('report').disabled);assert.equal(f.calls.length,2);
  await f.verify();assert.equal(f.calls.length,3);f.finish()
});

test('529-10 pending body abort and pre-mount marker restore remains closed',async()=>{
  const f=fixture();const part=deferred(),started=deferred();let canceled=false;
  f.expect(PATH,terminal(EXPECTED,null,{body:{getReader:()=>({read:()=>{started.resolve();return part.promise},cancel(){canceled=true},releaseLock(){}})}}));
  const pending=f.click('verify');await started.promise;
  f.events.pagehide();part.resolve({done:false,value:new TextEncoder().encode(JSON.stringify(EXPECTED))});await pending;
  assert(canceled);assert.equal(f.n('values').textContent,'');assert(f.n('sources').disabled);f.finish();
  const g=fixture({mount:false});
  g.doc.documentElement.dataset.selectedResearchMid=D;g.notify([{target:g.doc.documentElement,attributeName:'data-selected-research-mid'}]);
  g.doc.documentElement.dataset.selectedResearchMid=C;g.notify([{target:g.doc.documentElement,attributeName:'data-selected-research-mid'}]);
  assert.equal(g.run('researchResultMount()'),false);assert.equal(g.calls.length,0);g.finish()
});

test('529-11 local freshness expiry invalidates pending download and revokes URLs',async()=>{
  const f=fixture();await f.verify();
  f.expect(PATH+'/artifacts/report.md',artifact('report'));await f.click('report');
  assert.equal(f.blobs.size,1);
  const d=deferred();f.expect(PATH+'/artifacts/sources.json',d.promise);const pending=f.click('sources');await flush();
  [...f.timers.values()].find(x=>x.ms===30000).fn();
  d.resolve(artifact('sources'));await pending;
  assert.equal(f.blobs.size,0);assert.equal(f.downloads.length,1);assert(f.n('sources').disabled);
  assert.match(f.n('status').textContent,/HOLD/);f.finish()
});
test('529-12 late research marker excludes already mounted SOFTWARE',async()=>{
  const f=fixture({marker:false,mount:false,extra:{selectedSoftwareFixture:'1',selectedSoftwareProject:A,selectedSoftwareConversation:B,selectedSoftwareMid:C}});
  assert.equal(f.run('softwareResultMount()'),true);
  f.doc.documentElement.dataset.selectedResearchFixture='1';
  f.notify([{target:f.doc.documentElement,attributeName:'data-selected-research-fixture'}]);
  delete f.doc.documentElement.dataset.selectedResearchFixture;
  assert.equal(f.get('selected-software-panel').hidden,true);
  assert.equal(f.run('softwareResultMount()'),false);
  await assert.rejects(f.run("api('/api/security/status')"));
  await assert.rejects(f.run("downloadFile('/api/missions/x/files/x','x')"));
  f.finish()
});
