'use strict';
// NZ544 whole actual UI with actual HTML-derived DOM. Removed indexed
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


const PATH=BASE+'/'+A+'/conversations/'+B+'/pump-input';
const A_PARAMS={density_g_m3:998000,diameter_um:25000,efficiency_ppm:650000,friction_ppm:25000,hstatic_mm:8000,length_mm:30000,points:5,qmax_l_h:2000,sum_k_milli:5000};
const B_PARAMS={...A_PARAMS,diameter_um:32000};
const AH='ae9392d4bf825cbac3c6f0534c99df5850315f3984791890290f6046061dbec6';
const BH='7fd5804854d381f142dc743430b372b3de308c12caf2596686c753515e4282b4';
const EMPTY={revision:0,draft_sha256:'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',parameters:null,operational_authority:false};
const proof=(p,h,r=1)=>({revision:r,draft_sha256:h,parameters:p,operational_authority:false});
const saved=(h,r=1)=>({status:'INPUT_SAVED',revision:r,draft_sha256:h,operational_authority:false});
function wire(bytes,mime='application/json; charset=utf-8',name=null,overrides={}){
  let offset=0;
  return {status:200,ok:true,redirected:false,
    headers:{get:k=>({'content-type':mime,'content-length':String(bytes.length),
      'content-disposition':name===null?null:'attachment; filename="'+name+'"'})[k.toLowerCase()]??null},
    body:{getReader:()=>({read:async()=>offset<bytes.length?{done:false,value:bytes.slice(offset,offset+=Math.min(4096,bytes.length-offset))}:{done:true},
      cancel(){},releaseLock(){}})},...overrides}
}
const projection=(value,raw=null,overrides={})=>wire(new TextEncoder().encode(raw===null?JSON.stringify(value):raw),'application/json; charset=utf-8',null,overrides);
function fixture({marker=true,paired=true,extra={},mount=true,crypto=webcrypto,phase='OLD'}={}){
  const {doc,body,root}=dom(),calls=[],queue=[],timers=new Map(),intervals=[],events={},observers=[],downloads=[],revoked=[];
  if(marker)Object.assign(doc.documentElement.dataset,{selectedPumpInputFixture:'1',selectedPumpInputProject:A,selectedPumpInputConversation:B,selectedPumpInputPhase:phase});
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
      if(path===PATH){assert.equal(options.credentials,'omit');if(method==='POST')assert.equal(options.headers['Content-Type'],'application/json')}
      return next.result
    }
  },{codeGeneration:{strings:false,wasm:false}});
  const run=code=>vm.runInContext(code,ctx,{timeout:1000});
  run(src);assert.equal(calls.length,0);
  if(paired)run("token='"+TOKEN+"'");
  const mounted=mount?run('pumpInputMount()'):false;
  const n=k=>get('selected-pump-input-'+k);
  const expect=(path,result,method='GET')=>queue.push({path,result,method});
  const click=(k,trusted=true)=>n(k).onclick({isTrusted:trusted});
  const read=async(value=EMPTY)=>{expect(PATH,projection(value));await click('read')};
  const set=(key,value)=>{n(key).value=value;n(key).oninput({isTrusted:true})};
  const confirm=()=>{n('confirm').checked=true;n('confirm').onchange({isTrusted:true})};
  const notify=records=>observers.forEach(fn=>fn(records||[]));
  const finish=()=>{assert.equal(queue.length,0);assert.equal(unexpected,0)};
  return {doc,get,n,run,calls,expect,click,read,set,confirm,notify,events,timers,intervals,downloads,revoked,blobs,mounted,finish}
}

const valid=async(f,which='a')=>{await f.read();await f.click('example');if(which==='b')f.set('diameter_um','0.032');f.confirm();assert.equal(f.n('save').disabled,false)};
test('544-01 private initial exact marker, no mount read, no default, no fallback',async()=>{
  for(const opts of [{marker:false},{paired:false},{crypto:{}},{extra:{offlineDemo:'1'}},{extra:{budgetPreviewFixture:'1'}},
    {extra:{selectedPumpFixture:'1'}},{extra:{selectedResearchFixture:'1'}},{extra:{selectedSoftwareFixture:'1'}},{extra:{selectedOfflineFixture:'1'}},
    {extra:{selectedPumpInputPhase:'PENDING'}},{extra:{selectedPumpInputProject:'../bad'}},{extra:{selectedPumpInputMid:C}}]){
    const f=fixture(opts);assert.equal(f.mounted,false);assert.equal(f.n('panel').hidden,true);assert.equal(f.calls.length,0)
  }
  const f=fixture();assert.equal(f.mounted,true);assert.equal(f.n('panel').hidden,false);assert.equal(f.n('diameter_um').value,'');
  assert(f.n('save').disabled);assert(f.n('example').disabled);assert.equal(f.intervals.length,0);
  await f.click('read',false);await f.click('example');await f.click('save');
  await assert.rejects(f.run("api('/api/autonomous')"));await assert.rejects(f.run("api('"+PATH+"')"));
  await f.get('pairing-form').onsubmit({preventDefault(){}});f.run('projectEnter();showOfflineDemo()');assert.equal(f.calls.length,0);f.finish()
});
for(const [which,params,hash] of [['a',A_PARAMS,AH],['b',B_PARAMS,BH]])test('544-actual wire '+which,async()=>{
  const f=fixture();await valid(f,which);
  f.expect(PATH,projection(saved(hash)),'POST');await f.click('save');
  assert.equal(f.calls[1].options.body,JSON.stringify({expected_revision:0,parameters:params}));
  assert(f.n('save').disabled);assert.match(f.n('status').textContent,/Răspuns de salvare verificat/);
  await f.click('save');assert.equal(f.calls.length,2);
  await f.read(proof(params,hash));assert.match(f.n('status').textContent,/confirmată prin citire independentă/);
  assert.equal(f.n('diameter_um').value,which==='a'?'0.025':'0.032');assert(f.n('save').disabled);f.finish()
});
test('544-04 lexical conversion third case no rounding, cancel and confirm invalidation',async()=>{
  const f=fixture();await valid(f);f.set('diameter_um','0.031001');assert(f.n('save').disabled);
  f.set('points','17');f.set('qmax_l_h','4');f.confirm();assert.equal(f.n('save').disabled,false);
  const third={...A_PARAMS,diameter_um:31001,points:17,qmax_l_h:4000};
  const {createHash}=require('node:crypto'),hash=createHash('sha256').update('PUMP_SYSTEM_DEMAND_V1\n'+JSON.stringify(third)).digest('hex');
  for(const bad of ['0.0310011','1e-2','-0.03','0,03',' 0.03','0.03 ','NaN','0.','０.０３','5.000001','999999999999999999999999','0.03\n']){
    f.set('diameter_um',bad);f.confirm();assert(f.n('save').disabled,bad)
  }
  f.set('diameter_um','0.031001');f.set('points','17\n');f.confirm();assert(f.n('save').disabled);
  f.set('points','17');await f.click('cancel');assert.equal(f.n('diameter_um').value,'');assert(f.n('save').disabled);
  await f.click('example');f.set('diameter_um','0.031001');f.set('points','17');f.set('qmax_l_h','4');f.confirm();
  f.expect(PATH,projection(saved(hash)),'POST');await f.click('save');
  assert.equal(f.calls[1].options.body,JSON.stringify({expected_revision:0,parameters:third}));f.finish()
});
test('544-05 strict GET canonical shape, lengths, MIME, hash, stale typed data',async()=>{
  for(const bad of [projection({...EMPTY,revision:true}),projection({...EMPTY,revision:1}),projection({...EMPTY,draft_sha256:AH}),
    projection(EMPTY,JSON.stringify(EMPTY).replace('"revision":0','"revision":0,"revision":0')),
    projection(EMPTY,' '+JSON.stringify(EMPTY)),projection({...EMPTY,extra:1}),projection(EMPTY,null,{redirected:true}),
    wire(new TextEncoder().encode(JSON.stringify(EMPTY)),'text/html'),projection(EMPTY,null,{headers:{get:()=>null}}),
    projection(proof({...A_PARAMS,points:22},AH)),projection(proof(A_PARAMS,BH))]){
    const f=fixture();f.expect(PATH,bad);await f.click('read');assert(f.n('save').disabled);assert.equal(f.n('diameter_um').value,'');
    assert.match(f.n('status').textContent,/HOLD/);f.finish()
  }
});
test('544-06 lost or malformed POST locks, manual matching GET only',async()=>{
  for(const bad of [projection(saved(BH)),projection(saved(AH,2)),projection(saved(AH),JSON.stringify(saved(AH)).replace('"revision":1','"revision":1,"revision":1')),projection(saved(AH),null,{status:503,ok:false})]){
    const f=fixture();await valid(f);f.expect(PATH,bad,'POST');await f.click('save');assert.match(f.n('status').textContent,/UNCERTAIN/);
    await f.click('save');assert.equal(f.calls.length,2);
    await f.read(EMPTY);assert.match(f.n('status').textContent,/UNCERTAIN/);assert(f.n('save').disabled);
    await f.read(proof(A_PARAMS,AH));assert.match(f.n('status').textContent,/confirmată prin citire independentă/);f.finish()
  }
});
test('544-07 NEW renderer and old read noncanonical cannot save',async()=>{
  const f=fixture({phase:'NEW'});assert(f.mounted);assert.equal(f.n('diameter_um').value,'');await f.read(proof(B_PARAMS,BH));
  f.confirm();await f.click('save');assert(f.n('save').disabled);assert.match(f.n('status').textContent,/salvarea rămâne blocată/);assert.equal(f.calls.length,1);f.finish()
});
test('544-08 late marker, root, node, token, hidden, pagehide and lock abort pending read',async()=>{
  for(const change of [f=>{f.doc.documentElement.dataset.selectedPumpInputPhase='NEW';f.notify([{target:f.doc.documentElement,attributeName:'data-selected-pump-input-phase'}])},
    f=>{f.doc.documentElement.dataset.selectedPumpFixture='1';f.notify([])},f=>{f.n('diameter_um').remove();f.notify([])},
    f=>{f.doc.documentElement=new Node('html');f.notify([])},
    f=>{f.run("token='rotated'");f.notify([])},f=>{f.doc.hidden=true;f.events.visibilitychange()},f=>f.events.pagehide(),f=>f.run('lockSession()')]){
    const f=fixture();const d=deferred();f.expect(PATH,d.promise);const p=f.click('read');await flush();const old=f.n('status');
    change(f);d.resolve(projection(EMPTY));await p;assert(f.calls[0].options.signal.aborted);assert.match(old.textContent,/HOLD/);
    assert.equal(f.n('save').disabled,true);f.finish()
  }
});
test('544-09 STOP while goal hash pending: no POST, canonical STOP one request',async()=>{
  const hash=deferred(),started=deferred();let count=0;
  const crypto={subtle:{digest:(alg,bytes)=>++count===1?webcrypto.subtle.digest(alg,bytes):(started.resolve(),hash.promise.then(()=>webcrypto.subtle.digest(alg,bytes)))}};
  const f=fixture({crypto});await valid(f);const pending=f.click('save');await started.promise;
  f.expect(STOP,reply(202,{state:'STOP_REQUESTED',stopped:true,persisted:false,persistence:'PERSISTENCE_UNCONFIRMED',pending:null,cleanup:'UNCONFIRMED'}),'POST');
  await f.get('emergency-stop').onclick();hash.resolve();await pending;assert.deepEqual(f.calls.map(x=>x.path),[PATH,STOP]);
  assert.match(f.get('security-state').textContent,/terminare neconfirmate/);assert(f.n('save').disabled);f.finish()
});
test('544-10 bounded timeout and late POST response: no replay, manual GET',async()=>{
  const f=fixture();await valid(f);const d=deferred();f.expect(PATH,d.promise,'POST');
  const pending=f.click('save');while(f.calls.length<2)await flush();
  const timer=[...f.timers.values()].find(x=>x.ms===5000);timer.fn();d.resolve(projection(saved(AH)));await pending;
  assert.match(f.n('status').textContent,/UNCERTAIN/);assert(f.calls[1].options.signal.aborted);await f.click('save');
  await f.read(proof(A_PARAMS,AH));assert.equal(f.calls.length,3);assert.match(f.n('status').textContent,/confirmată prin citire independentă/);f.finish()
});
test('544-12 hidden field ancestor and stale programmatic edit cannot write',async()=>{
  const f=fixture();await valid(f);
  f.n('diameter_um').value='0.032';await f.click('save');assert.equal(f.calls.length,1);
  f.set('diameter_um','0.025');f.confirm();
  f.n('diameter_um').parentNode.parentNode.hidden=true;f.notify([]);
  await f.click('save');assert.equal(f.calls.length,1);assert(f.n('save').disabled);f.finish()
});
test('544-11 late partial marker cannot remount or enter old routes',async()=>{
  const f=fixture({marker:false});
  f.doc.documentElement.dataset.selectedPumpInputFixture='1';f.notify([{target:f.doc.documentElement,attributeName:'data-selected-pump-input-fixture'}]);
  delete f.doc.documentElement.dataset.selectedPumpInputFixture;
  assert.equal(f.run('pumpInputMount()'),false);await assert.rejects(f.run("api('/api/projects')"));
  assert.equal(f.calls.length,0);f.finish()
});
