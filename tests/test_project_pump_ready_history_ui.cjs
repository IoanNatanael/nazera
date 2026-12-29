'use strict';
// NZ529 whole actual UI with actual HTML-derived DOM. Removed indexed
// IDs are genuinely absent from lookup; no lazy node creation, browser,
// server, process, storage or real fetch. Source P fixture model adapted
// only in this new test; original VM tests retained exactly.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const {test}=require('node:test');
const {webcrypto}=require('node:crypto');
const src=fs.readFileSync('static/ui.js','utf8');
const dir=process.argv[2];assert.ok(dir,'explicit disposable capture directory required');
const html=fs.readFileSync(dir+'/page.html','utf8');
const mark=html.match(/<html [^>]+>/)[0];
const ids=Object.fromEntries([...mark.matchAll(/data-selected-pump-([a-z]+)="([^"]*)"/g)].map(m=>[m[1],m[2]]));
assert.deepEqual(Object.keys(ids),['fixture','project','conversation','mid']);assert.equal(ids.fixture,'1');
const TOKEN='T'.repeat(43),CODE='B'.repeat(22),A=ids.project,B=ids.conversation,C=ids.mid,D='d'.repeat(32);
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
  docEl.dataset=Object.fromEntries([...docEl.attrs].filter(([k])=>k.startsWith('data-')).map(([k,v])=>[k.slice(5).replace(/-([a-z])/g,(_,x)=>x.toUpperCase()),v]));
  const doc={documentElement:docEl,body,getElementById:id=>descendants(root).find(n=>n.getAttribute('id')===id)||null,
    createElement:tag=>new Node(tag),createTextNode:text=>{let n=new Node('#text');n._text=text;return n},
    querySelectorAll:s=>root.querySelectorAll(s),querySelector:s=>root.querySelector(s)};
  return {doc,ids,body,root}
}

const PATH=BASE+'/'+A+'/conversations/'+B+'/missions/'+C+'/pump-result';
const names={curve:['curve.csv','text/csv; charset=utf-8'],svg:['curve.svg','image/svg+xml'],report:['report.md','text/markdown; charset=utf-8'],verification:['verification.json','application/json']};

const rawTerminal=Uint8Array.from(fs.readFileSync(dir+'/terminal.json'));
const actual=JSON.parse(new TextDecoder().decode(rawTerminal));
const samples=Object.fromEntries(Object.values(names).map(([name])=>[name,Uint8Array.from(fs.readFileSync(dir+'/'+name))]));
const {createHash}=require('node:crypto');
assert.equal(actual.status,'PUMP_ARTIFACTS_VERIFIED');assert.equal(actual.operational_authority,false);
for(const row of actual.artifacts){assert.equal(samples[row.name].length,row.bytes);assert.equal(createHash('sha256').update(samples[row.name]).digest('hex'),row.sha256)}
function wire(bytes,mime='application/json; charset=utf-8',name=null,overrides={}){
  let offset=0;
  return {status:200,ok:true,redirected:false,
    headers:{get:k=>({'content-type':mime,'content-length':String(bytes.length),
      'content-disposition':name===null?null:'attachment; filename="'+name+'"'})[k.toLowerCase()]??null},
    body:{getReader:()=>({read:async()=>offset<bytes.length?{done:false,value:bytes.slice(offset,offset+=Math.min(4096,bytes.length-offset))}:{done:true},
      cancel(){},releaseLock(){}})},...overrides}
}

const terminal=()=>wire(rawTerminal);
function artifact(key){const [name,mime]=names[key];return wire(samples[name],mime,name)}
function fixture({marker=false,paired=true,extra={},mount=true,crypto=webcrypto}={}){
  const {doc,body,root}=dom(),calls=[],queue=[],timers=new Map(),intervals=[],events={},observers=[],downloads=[],revoked=[];
  assert.equal(marker,false); // actual renderer supplied the markers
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
  const mounted=mount?run('pumpResultMount()'):false;
  const n=k=>get('selected-pump-'+k);
  const expect=(path,result,method='GET')=>queue.push({path,result,method});
  const click=(k,trusted=true)=>n(k).onclick({isTrusted:trusted});
  const verify=async()=>{expect(PATH,terminal());await click('verify');assert.equal(n('curve').disabled,false)};
  const notify=records=>observers.forEach(fn=>fn(records||[]));
  const finish=()=>{assert.equal(queue.length,0);assert.equal(unexpected,0)};
  return {doc,get,n,run,calls,expect,click,verify,notify,events,timers,intervals,downloads,revoked,blobs,mounted,finish}
}

test('actual private rendered page and actual terminal/4 attachment bodies',async()=>{
  const f=fixture();assert.equal(f.mounted,true);assert.equal(f.calls.length,0);
  assert.equal(f.get('selected-pump-input-panel').hidden,true);assert.equal(f.n('curve').disabled,true);
  await f.verify();assert.match(f.n('values').textContent,/Ipoteze de model/);
  assert.ok(f.n('values').textContent.includes(String(actual.last.head_m)+' m'));
  for(const [key,[name]] of Object.entries(names)){
    f.expect(PATH+'/artifacts/'+name,artifact(key));await f.click(key);
    const d=f.downloads.at(-1);assert.equal(d.name,name);
    assert.deepEqual(new Uint8Array(await f.blobs.get(d.href).arrayBuffer()),samples[name])
  }
  assert.equal(f.downloads.length,4);assert.equal(f.calls.length,5);
  f.expect(STOP,reply(202,{state:'STOP_REQUESTED',stopped:true,persisted:false,persistence:'PERSISTENCE_UNCONFIRMED',pending:null,cleanup:'UNCONFIRMED'}),'POST');
  await f.get('emergency-stop').onclick();assert.equal(f.blobs.size,0);
  assert.equal(f.n('curve').disabled,true);assert.equal(f.calls.length,6);f.finish()
});
test('actual page late marker drift invalidates in-flight terminal',async()=>{
  const f=fixture(),d=deferred();f.expect(PATH,d.promise);const pending=f.click('verify');await flush();
  delete f.doc.documentElement.dataset.selectedPumpMid;
  f.notify([{target:f.doc.documentElement,attributeName:'data-selected-pump-mid'}]);
  f.doc.documentElement.dataset.selectedPumpMid=C;
  d.resolve(terminal());await pending;
  assert.equal(f.downloads.length,0);assert.equal(f.n('curve').disabled,true);
  assert.equal(f.n('values').textContent,'');assert.equal(f.run('pumpResultMount()'),false);
  assert.equal(f.calls.length,1);f.finish()
});
