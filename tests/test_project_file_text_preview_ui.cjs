'use strict';
// NZ561 whole actual rendered HTML and captured NZ560 HTTP bodies. Removed indexed
// IDs are genuinely absent from lookup; no lazy node creation, browser,
// server, process, storage or real fetch. Source P fixture model adapted
// only in this new test; original VM tests retained exactly.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const {test}=require('node:test');
const src=fs.readFileSync('static/ui.js','utf8');
const captures=require('./project_file_ui_capture.cjs').captureFolders('text');
const alpha=readCapture(captures[0]),beta=readCapture(captures[1]),limit=readCapture(captures[2]);
function readCapture(folder){const out={};for(const n of ['page.html','projects.json','project.json','conversations.json','history.json','peer-project.json','peer-conversations.json','peer-history.json','root.json','sub.json','empty.json','text-root.json','text-sub.json']){if(fs.existsSync(folder+'/'+n))out[n]=fs.readFileSync(folder+'/'+n,'utf8')}return out}
const TOKEN='T'.repeat(43),CODE='B'.repeat(22),A='a'.repeat(32),B='b'.repeat(32),C='c'.repeat(32),D='d'.repeat(32);
const BASE='/api/projects',STATUS='/api/security/status',STOP='/api/security/emergency-stop',PAIR='/api/security/pair';
const reply=(status,value,raw=null,overrides={})=>{
  const text=raw===null?JSON.stringify(value):raw,bytes=new TextEncoder().encode(text);
  let offset=0;
  return {status,ok:status>=200&&status<300,redirected:false,text:async()=>text,json:async()=>value,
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
function dom(html){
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
function fixture({offline=false,paired=true,marker=true,textMarker=true,cMarker=false,data=alpha}={}){
  const {doc,ids,body,root}=dom(data['page.html']),calls=[],queue=[],timers=new Map(),allTimers=[],intervals=[],events={},observers=[],docEvents={};
  doc.hidden=false;doc.addEventListener=(k,cb)=>(docEvents[k]??=[]).push(cb);
  if(!marker)delete doc.documentElement.dataset.projectFileTreeFixture;
  if(!textMarker)delete doc.documentElement.dataset.projectFileTextPreviewFixture;
  if(offline)doc.documentElement.dataset.offlineDemo='1';
  if(cMarker)doc.documentElement.dataset.budgetPreviewFixture='1';
  let timer=0,unexpected=0;
  const get=id=>doc.getElementById(id);
  const ctx=vm.createContext({
    document:doc,window:{addEventListener:(k,fn)=>events[k]=fn,scrollTo(){},confirm:()=>true},
    confirm:()=>true,AbortController,TextEncoder,TextDecoder,Uint8Array,
    MutationObserver:class{constructor(cb){this.cb=cb}observe(){observers.push(this.cb)}},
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
  return {doc,ids,body,root,get,run,calls,expect,submit,pair,pathList,visible,finish,allTimers,intervals,events,timers,data,
    notify:r=>{for(const cb of observers)cb(r)},visibility:()=>{for(const cb of docEvents.visibilitychange||[])cb()}}
}
const captured=(f,name)=>reply(200,null,f.data[name+'.json']);
const parseCaptured=(f,name)=>JSON.parse(f.data[name+'.json']);
const scope=(f,peer=false)=>parseCaptured(f,peer?'peer-history':'history').conversation;
const chatPath=(p,c)=>BASE+'/'+p+'/conversations/'+c;
const treePath=(f,suffix='',peer=false)=>{const s=scope(f,peer);return chatPath(s.project_id,s.id)+'/file-tree/'+s.revision+(suffix?'/'+suffix:'')};
async function navigate(f,peer=false){
  const prefix=peer?'peer-':'',s=scope(f,peer),p=s.project_id,c=s.id;
  f.expect(BASE+'/'+p,captured(f,prefix+'project'));
  f.expect(BASE+'/'+p+'/conversations',captured(f,prefix+'conversations'));
  await f.run("projectOpen('"+p+"')");
  f.expect(chatPath(p,c),captured(f,prefix+'history'));
  await f.run("projectOpenChat('"+p+"','"+c+"')")
}
async function ready(f){
  f.expect(STATUS,reply(200,{available:true,stopped:false}));await f.run('observeStop(false)');
  f.expect(BASE,captured(f,'projects'));await f.get('projects-nav').click();await navigate(f)
}
const elId=(f,k)=>f.get('project-file-tree-'+k);
const rows=f=>elId(f,'rows');
const status=f=>elId(f,'status').textContent;
const crumb=f=>elId(f,'breadcrumb').textContent;
const seen=f=>f.calls.filter(x=>x.path.includes('/file-tree/'));
const rootClick=f=>elId(f,'root').click();
function folder(f,name){return descendants(rows(f)).find(n=>n.tag==='button'&&n.textContent===name)}
function rootData(f){f.expect(treePath(f),captured(f,'root'));return rootClick(f)}
function noRows(f){assert.equal(rows(f)?.textContent||'','');assert.equal(crumb(f),'')}
const textId=(f,k)=>f.get('project-file-text-'+k);
const textSeen=f=>f.calls.filter(x=>x.path.includes('/file-text/'));
const textPath=(f,name,relative='')=>{const s=scope(f);return chatPath(s.project_id,s.id)+'/file-text/'+s.revision+'/'+(relative?relative+'/':'')+name};
const textButton=(f,name)=>folder(f,name);
const textStatus=f=>textId(f,'status').textContent;
const noText=f=>assert.equal(textId(f,'body')?.textContent||'','');
const closed=f=>{noText(f);assert(!f.visible('project-file-text-panel'));assert.equal(textId(f,'name')?.textContent||'','')};
async function selectedFixture(opts={}){
  const f=fixture(opts);await ready(f);await rootData(f);return f
}
async function requestRoot(f,name='notes.txt',response=captured(f,'text-root')){
  const btn=textButton(f,name);assert(btn&&!btn.disabled);f.expect(textPath(f,name),response);await btn.click();return btn
}
test('actual Alpha metadata and exact literal root/sub preview, close/back/empty, spent stays denied',async()=>{
  const f=await selectedFixture();assert.equal(f.doc.documentElement.dataset.projectFileTextPreviewFixture,'1');
  closed(f);assert.equal(textSeen(f).length,0);
  const old=await requestRoot(f);const literal=parseCaptured(f,'text-root').text;
  assert.equal(textId(f,'body').textContent,literal);assert.match(literal,/<script>/);
  assert.equal(textId(f,'body').children.length,0);assert.match(textId(f,'name').textContent,/notes.txt/);
  assert.equal(textSeen(f).length,1);await old.click();assert.equal(textSeen(f).length,1);
  await textId(f,'close').click();closed(f);await old.click();assert.equal(textSeen(f).length,1);
  f.expect(treePath(f,'sub'),captured(f,'sub'));await folder(f,'sub').click();closed(f);await old.click();
  const child=textButton(f,'child.md');f.expect(textPath(f,'child.md','sub'),captured(f,'text-sub'));await child.click();
  assert.equal(textId(f,'body').textContent,parseCaptured(f,'text-sub').text);assert.equal(textSeen(f).length,2);
  f.expect(treePath(f),captured(f,'root'));await elId(f,'back').click();closed(f);await child.click();
  assert(textButton(f,'notes.txt').disabled);await textButton(f,'notes.txt').click();assert.equal(textSeen(f).length,2);
  f.expect(treePath(f,'empty'),captured(f,'empty'));await folder(f,'empty').click();closed(f);assert.match(status(f),/gol/);
  assert(textSeen(f).every(x=>x.method==='GET'&&!x.options.body&&x.options.redirect==='error'&&x.options.credentials==='omit'));
  assert.equal(f.calls.filter(x=>x.path.includes('/files/')||x.method!=='GET').length,0);f.finish()
});
test('actual independent Beta and 65536-byte max escaped text',async()=>{
  for(const [data,name] of [[beta,'peer-only.txt'],[limit,'limit.txt']]){
    const f=await selectedFixture({data});closed(f);await requestRoot(f,name);
    const j=parseCaptured(f,'text-root');assert.equal(textId(f,'body').textContent,j.text);
    assert.equal(new TextEncoder().encode(j.text).length,j.size);
    if(data===limit){assert.equal(j.size,65536);assert.equal(new TextEncoder().encode(data['text-root.json']).length,131181)}
    assert.equal(textSeen(f).length,1);await textId(f,'close').click();closed(f);f.finish()
  }
});
test('metadata-only without text marker; late marker, mixed, unpaired cannot enable',async()=>{
  const f=await selectedFixture({textMarker:false});assert(!textButton(f,'notes.txt'));closed(f);
  f.doc.documentElement.dataset.projectFileTextPreviewFixture='1';f.run('projectCreateControls()');await rootData(f);
  assert(!textButton(f,'notes.txt'));assert.equal(textSeen(f).length,0);f.finish();
  for(const opts of [{marker:false},{cMarker:true},{offline:true},{paired:false}]){
    const g=fixture(opts);if(!opts.offline&&opts.paired!==false)await ready(g);
    await rootClick(g);closed(g);assert.equal(textSeen(g).length,0);g.finish()
  }
});
test('unapproved valid row requests once, unsupported size/path not buttons and forged row rejected',async()=>{
  const f=await selectedFixture();await requestRoot(f,'A.txt',reply(404,{error:'private reason'}));
  noText(f);assert.match(textStatus(f),/HOLD/);assert.doesNotMatch(textStatus(f),/private/);await textId(f,'close').click();
  assert(textButton(f,'A.txt').disabled);await textButton(f,'A.txt').click();assert.equal(textSeen(f).length,1);
  const rowsGood={status:'SYNTHETIC_FILE_METADATA_ONLY',operational_authority:false,entries:[
    {name:'a.txt',kind:'FILE',size:0},{name:'b.txt',kind:'FILE',size:65537},{name:'c.TXT',kind:'FILE',size:1},
    {name:'d.py',kind:'FILE',size:1},{name:'e.txt',kind:'FILE',size:2}]};
  f.expect(treePath(f),reply(200,rowsGood));await rootClick(f);
  for(const name of ['a.txt','b.txt','c.TXT','d.py'])assert(!textButton(f,name));
  const e=textButton(f,'e.txt');e.textContent='forged.txt';await e.click();assert.equal(textSeen(f).length,1);
  f.expect(treePath(f),reply(200,{...rowsGood,entries:[{name:'../secret.txt',kind:'FILE',size:1}]}));
  await rootClick(f);assert.equal(rows(f).textContent,'');closed(f);f.finish()
});
test('strict complete compact wire, malformed/header/size/surrogate/control responses never display',async()=>{
  const raw=alpha['text-root.json'],j=JSON.parse(raw);
  const enc=new TextEncoder(),header=(key,value)=>({get:k=>k.toLowerCase()===key.toLowerCase()?value:
    k.toLowerCase()==='content-type'?'application/json; charset=utf-8':k.toLowerCase()==='content-length'?String(enc.encode(raw).length):null});
  const bad=[
    reply(200,{...j,name:'foreign.txt'}),reply(200,{...j,size:j.size+1}),reply(200,{...j,size:true}),
    reply(200,{...j,text:'x'}),reply(200,{...j,operational_authority:true}),reply(200,{...j,status:'OTHER'}),
    reply(200,{...j,extra:'private'}),reply(200,null,raw+' '),
    reply(200,null,raw.replace('"name":"notes.txt"','"name":"notes.txt","name":"notes.txt"')),
    reply(200,null,raw.replace('"size":88','"size":88.0')),reply(200,{size:j.size,name:j.name,text:j.text,status:j.status,operational_authority:false}),
    reply(200,{...j,text:'\ufeff'+j.text}),reply(200,{...j,text:'\u0000'+j.text}),reply(200,{...j,text:'\u0085'+j.text}),
    reply(200,{...j,text:'\ud800'+j.text}),reply(200,null,raw.slice(0,-1)),
    reply(200,null,raw,{redirected:true}),reply(200,null,raw,{headers:header('Content-Type','text/plain')}),
    reply(200,null,raw,{headers:header('Content-Length','026')}),
    reply(200,null,raw,{headers:header('Content-Length','262145')}),
    reply(200,null,raw,{headers:header('Content-Length',String(enc.encode(raw).length+1))}),
    reply(200,null,raw,{headers:header('Content-Disposition','attachment')}),
    reply(200,null,raw,{headers:header('Content-Encoding','gzip')}),
    reply(200,null,raw,{body:{getReader:()=>({read:async()=>({done:false,value:new Uint8Array([0xc3,0x28])}),cancel(){},releaseLock(){}})}}),
    reply(200,null,raw,{body:{getReader:()=>({read:async()=>({done:true,value:new Uint8Array([0x61])}),cancel(){},releaseLock(){}})}}),
    reply(200,null,'x'.repeat(262145)),reply(403,{error:'private reason'}),reply(503,{error:'private reason'})
  ];
  for(const r of bad){
    const f=await selectedFixture();const b=await requestRoot(f,'notes.txt',r);
    noText(f);assert.match(textStatus(f),/HOLD/);assert.doesNotMatch(textStatus(f),/private/);
    await b.click();assert.equal(textSeen(f).length,1);f.finish()
  }
});
test('one flight, timeout and close while pending cannot retry; late response inert',async()=>{
  for(const kind of ['timeout','close','root']){
    const f=await selectedFixture();const b=textButton(f,'notes.txt'),p=deferred();
    f.expect(textPath(f,'notes.txt'),p.promise);const request=b.click();
    await b.click();await textButton(f,'A.txt').click();assert.equal(textSeen(f).length,1);noText(f);
    if(kind==='timeout'){f.allTimers.findLast(t=>t.ms===10000).fn();assert.match(textStatus(f),/HOLD/)}
    else if(kind==='close'){await textId(f,'close').click();closed(f)}
    else{await rootData(f);closed(f)}
    assert(textSeen(f)[0].options.signal.aborted);p.resolve(captured(f,'text-root'));await request;
    noText(f);await b.click();await textButton(f,'notes.txt').click();assert.equal(textSeen(f).length,1);f.finish()
  }
});
test('stale project, revision, or session abort and discard pending literal content',async()=>{
  for(const kind of ['project','revision','session']){
    const f=await selectedFixture();const old=textButton(f,'notes.txt'),p=deferred();
    f.expect(textPath(f,'notes.txt'),p.promise);const request=old.click();
    if(kind==='project')await navigate(f,true);
    else if(kind==='revision')f.run('projectHistory={...projectHistory,revision:projectHistory.revision+1};projectChats.set(projectConversation,{...projectChats.get(projectConversation),revision:projectHistory.revision});projectCreateControls()');
    else f.run("token='U'.repeat(43);projectCreateControls()");
    p.resolve(captured(f,'text-root'));await request;await old.click();closed(f);
    assert(textSeen(f)[0].options.signal.aborted);assert.equal(textSeen(f).length,1);f.finish()
  }
});
test('marker, fixed nodes, detached row, transient hidden/inert, lock and lifecycle invalidate',async()=>{
  for(const kind of ['marker','tree-marker','node','row','hidden','inert','panel-hidden','close-hidden','lock','pagehide','visibility','legacy']){
    const f=await selectedFixture();const old=textButton(f,'notes.txt'),p=deferred();
    f.expect(textPath(f,'notes.txt'),p.promise);const request=old.click(),oldBody=textId(f,'body'),oldPanel=textId(f,'panel');
    if(kind==='marker'||kind==='tree-marker'){
      const key=kind==='marker'?'projectFileTextPreviewFixture':'projectFileTreeFixture';
      delete f.doc.documentElement.dataset[key];f.doc.documentElement.dataset[key]='1';
      f.notify([{target:f.doc.documentElement,attributeName:kind==='marker'?'data-project-file-text-preview-fixture':'data-project-file-tree-fixture',removedNodes:[]}])
    }else if(kind==='node'){
      const panel=elId(f,'panel');panel.replaceChildren(...panel.children.filter(n=>n!==oldPanel));f.notify([{target:panel,removedNodes:[oldPanel]}])
    }else if(kind==='row'){
      const li=old.parentNode;rows(f).replaceChildren(...rows(f).children.filter(n=>n!==li));rows(f).append(li);f.notify([{target:rows(f),removedNodes:[li]}])
    }else if(kind==='hidden'||kind==='inert'){
      const side=f.get('project-sidebar');side[kind]=true;side[kind]=false;
      f.notify([{target:side,attributeName:kind,removedNodes:[],oldValue:null}])
    }else if(kind==='panel-hidden'){
      oldPanel.hidden=true;oldPanel.hidden=false;f.notify([{target:oldPanel,attributeName:'hidden',oldValue:null,removedNodes:[]}])
    }else if(kind==='close-hidden'){const n=textId(f,'close');n.hidden=true;n.hidden=false;f.notify([{target:n,attributeName:'hidden',oldValue:null,removedNodes:[]}])
    }else if(kind==='lock')f.run('lockSession()');
    else if(kind==='pagehide')f.events.pagehide();
    else if(kind==='visibility'){f.doc.hidden=true;f.visibility()}
    else {f.expect('/api/missions',reply(200,[]));f.get('legacy-nav').click();await flush()}
    p.resolve(captured(f,'text-root'));await request;await old.click();
    assert.equal(oldBody.textContent,'');assert(textSeen(f)[0].options.signal.aborted);
    assert.equal(textSeen(f).length,1);closed(f);f.finish()
  }
});
test('STOP and unknown authority abort, canonical STOP preserved; shown text promptly cleared',async()=>{
  for(const unknown of [false,true]){
    const f=await selectedFixture();const old=textButton(f,'notes.txt'),p=deferred();
    f.expect(textPath(f,'notes.txt'),p.promise);const request=old.click();
    if(unknown){f.expect(STATUS,reply(200,{available:false,stopped:false}));await f.run('observeStop(false)')}
    else{f.expect(STOP,reply(200,{state:'STOP_REQUESTED'}),'POST');f.expect(STATUS,reply(200,{state:'STOP_REQUESTED',persistence:'PERSISTENCE_RECORDED'}));await f.get('emergency-stop').click()}
    p.resolve(captured(f,'text-root'));await request;closed(f);assert(textSeen(f)[0].options.signal.aborted);
    if(!unknown)assert.equal(f.calls.filter(x=>x.path===STOP).length,1);f.finish()
  }
  const f=await selectedFixture();await requestRoot(f);
  f.doc.hidden=true;f.visibility();closed(f);f.doc.hidden=false;f.visibility();closed(f);f.finish()
});
test('bounded volatile attempts fail closed at 128, never evict to permit rerequest',async()=>{
  const f=await selectedFixture();const entries=Array.from({length:128},(_,i)=>({name:'f'+String(i).padStart(3,'0')+'.txt',kind:'FILE',size:1}));
  f.expect(treePath(f),reply(200,{status:'SYNTHETIC_FILE_METADATA_ONLY',operational_authority:false,entries}));await rootClick(f);
  for(const row of entries){const btn=textButton(f,row.name);assert(btn&&!btn.disabled);f.expect(textPath(f,row.name),reply(404,{error:'NOT_FOUND'}));await btn.click()}
  assert.equal(textSeen(f).length,128);await rootData(f);closed(f);assert(textButton(f,'notes.txt').disabled);
  await textButton(f,'notes.txt').click();assert.equal(textSeen(f).length,128);f.finish()
});

test('second different explicit click clears shown text and never replays first leaf',async()=>{
  const f=await selectedFixture();await requestRoot(f);assert(textId(f,'body').textContent.length>0);
  const a=textButton(f,'A.txt'),pending=deferred();f.expect(textPath(f,'A.txt'),pending.promise);const request=a.click();
  noText(f);pending.resolve(reply(404,{error:'NOT_FOUND'}));await request;
  noText(f);assert.match(textStatus(f),/HOLD/);await textId(f,'close').click();closed(f);
  await textButton(f,'notes.txt').click();await a.click();assert.equal(textSeen(f).length,2);f.finish()
});

test('normal own hidden/inert removal is not a stale visibility record',async()=>{
  const f=await selectedFixture(),btn=textButton(f,'notes.txt'),pending=deferred();
  f.expect(textPath(f,'notes.txt'),pending.promise);const request=btn.click();
  const panel=textId(f,'panel');f.notify([{target:panel,attributeName:'hidden',oldValue:'',removedNodes:[]},
    {target:panel,attributeName:'inert',oldValue:'',removedNodes:[]}]);
  assert(!textSeen(f)[0].options.signal.aborted);pending.resolve(captured(f,'text-root'));await request;
  assert.equal(textId(f,'body').textContent,parseCaptured(f,'text-root').text);f.finish()
});
