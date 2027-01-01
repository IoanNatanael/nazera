'use strict';
// NZ558 whole actual rendered HTML and captured NZ557 HTTP bodies. Removed indexed
// IDs are genuinely absent from lookup; no lazy node creation, browser,
// server, process, storage or real fetch. Source P fixture model adapted
// only in this new test; original VM tests retained exactly.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const {test}=require('node:test');
const src=fs.readFileSync('static/ui.js','utf8');
const captures=require('./project_file_ui_capture.cjs').captureFolders('tree');
const alpha=readCapture(captures[0]),beta=readCapture(captures[1]);
function readCapture(folder){const out={};for(const n of ['page.html','projects.json','project.json','conversations.json','history.json','peer-project.json','peer-conversations.json','peer-history.json','root.json','sub.json','empty.json']){if(fs.existsSync(folder+'/'+n))out[n]=fs.readFileSync(folder+'/'+n,'utf8')}return out}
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
function fixture({offline=false,paired=true,marker=true,cMarker=false,data=alpha}={}){
  const {doc,ids,body,root}=dom(data['page.html']),calls=[],queue=[],timers=new Map(),allTimers=[],intervals=[],events={},observers=[],docEvents={};
  doc.hidden=false;doc.addEventListener=(k,cb)=>(docEvents[k]??=[]).push(cb);
  if(!marker)delete doc.documentElement.dataset.projectFileTreeFixture;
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
test('actual rendered Alpha and captured root/sub/empty, manual back and reload',async()=>{
  const f=fixture();assert(f.doc.documentElement.dataset.projectFileTreeFixture==='1');await ready(f);
  assert(f.visible('project-file-tree-panel'));assert.equal(seen(f).length,0);
  await rootData(f);assert.match(rows(f).textContent,/A.txtFișier · 3 B/);assert.match(rows(f).textContent,/zeta.txtFișier · 6 B/);
  assert.equal(crumb(f),'Rădăcină');assert(!folder(f,'A.txt'));
  const stale=folder(f,'sub');f.expect(treePath(f,'sub'),captured(f,'sub'));await stale.click();
  assert.match(rows(f).textContent,/child.mdFișier · 5 B/);assert.equal(crumb(f),'Rădăcină / sub');
  await stale.click();assert.equal(seen(f).length,2);
  f.expect(treePath(f),captured(f,'root'));await elId(f,'back').click();
  f.expect(treePath(f,'empty'),captured(f,'empty'));await folder(f,'empty').click();assert.match(status(f),/gol/);assert.equal(rows(f).textContent,'');
  await rootData(f);assert.equal(seen(f).length,5);
  assert(seen(f).every(x=>x.method==='GET'&&!x.options.body&&x.options.redirect==='error'&&x.options.credentials==='omit'));
  assert.equal(f.calls.filter(x=>x.path.includes('/files/')).length,0);f.finish()
});
test('separate Beta actual marker and root',async()=>{
  const f=fixture({data:beta});await ready(f);await rootData(f);
  assert.match(rows(f).textContent,/peer-only.txtFișier · 12 B/);assert.equal(seen(f).length,1);f.finish()
});
test('missing/mixed marker is not a capability; late marker cannot enable',async()=>{
  for(const opts of [{marker:false},{cMarker:true},{offline:true},{paired:false}]){
    const f=fixture(opts);
    if(!opts.offline&&opts.paired!==false)await ready(f);
    await rootClick(f);assert.equal(seen(f).length,0);assert(!f.visible('project-file-tree-panel'));
    f.doc.documentElement.dataset.projectFileTreeFixture='1';f.run('projectCreateControls()');await rootClick(f);assert.equal(seen(f).length,0);f.finish()
  }
});
test('strict canonical metadata and 128/129, all errors neutral',async()=>{
  const f=fixture();await ready(f);const good=parseCaptured(f,'root'),raw=f.data['root.json'];
  const bad=[reply(200,{...good,operational_authority:true}),reply(200,{...good,root:'PRIVATE'}),
    reply(200,{...good,entries:[{name:'CON.txt',kind:'FILE',size:1}]}),
    reply(200,{...good,entries:[{name:'../x',kind:'FILE',size:1}]}),
    reply(200,{...good,entries:[{name:'a\n',kind:'FILE',size:1}]}),
    reply(200,{...good,entries:[{name:'A',kind:'FILE',size:true}]}),
    reply(200,{...good,entries:[{name:'A',kind:'DIRECTORY',size:1}]}),
    reply(200,{...good,entries:[{name:'A',kind:'FILE',size:1},{name:'a',kind:'FILE',size:1}]}),
    reply(200,{...good,entries:good.entries.slice().reverse()}),
    reply(200,null,raw.replace('"name":"A.txt"','"name":"A.txt","name":"A.txt"')),
    reply(200,null,raw.replace('"size":3','"size":3.0')),reply(200,null,raw+' '),
    reply(200,null,' '.repeat(32769)),reply(200,null,raw,{redirected:true}),
    reply(200,null,raw,{body:{getReader:()=>({read:async()=>({done:false,value:new Uint8Array([0xc3,0x28])}),cancel(){},releaseLock(){}})}}),
    reply(403,{error:'PRIVATE'}),reply(404,{error:'PRIVATE'}),reply(503,{error:'PRIVATE'})];
  for(const r of bad){f.expect(treePath(f),r);await rootClick(f);noRows(f);assert.match(status(f),/HOLD/);assert.doesNotMatch(status(f),/PRIVATE/)}
  const many=n=>({...good,entries:Array.from({length:n},(_,i)=>({name:'f'+String(i).padStart(3,'0'),kind:'FILE',size:1}))});
  f.expect(treePath(f),reply(200,many(128)));await rootClick(f);assert.equal(rows(f).children.length,128);
  f.expect(treePath(f),reply(200,many(129)));await rootClick(f);noRows(f);assert.match(status(f),/HOLD/);
  assert.equal(f.run('projectFilePath(["a","b","c","d","e","f"])'),false);f.finish()
});
test('one flight and timeout no retry, stale directory response discarded',async()=>{
  const f=fixture();await ready(f);await rootData(f);const btn=folder(f,'sub'),pending=deferred();
  f.expect(treePath(f,'sub'),pending.promise);const request=btn.click();await rootClick(f);await btn.click();
  assert.equal(seen(f).length,2);noRows(f);
  f.allTimers.findLast(t=>t.ms===10000).fn();assert.match(status(f),/HOLD/);assert(seen(f).at(-1).options.signal.aborted);
  await rootData(f);pending.resolve(captured(f,'sub'));await request;
  assert.equal(crumb(f),'Rădăcină');assert.match(rows(f).textContent,/zeta.txt/);assert.equal(seen(f).length,3);f.finish()
});
test('stale project and revision, old directory button cannot request or publish',async()=>{
  for(const kind of ['project','revision']){
    const f=fixture();await ready(f);await rootData(f);
    const old=folder(f,'sub'),pending=deferred();f.expect(treePath(f,'sub'),pending.promise);const request=old.click();
    if(kind==='project')await navigate(f,true);
    else f.run('projectHistory={...projectHistory,revision:projectHistory.revision+1};projectChats.set(projectConversation,{...projectChats.get(projectConversation),revision:projectHistory.revision});projectCreateControls()');
    pending.resolve(captured(f,'sub'));await request;await old.click();noRows(f);
    assert(seen(f).at(-1).options.signal.aborted);assert.equal(seen(f).length,2);f.finish()
  }
});
test('marker/root node replacement, hide, inert, lock, pagehide and Legacy invalidate',async()=>{
  for(const kind of ['marker','node','hidden','inert','lock','pagehide','legacy','visibility']){
    const f=fixture();await ready(f);const pending=deferred();f.expect(treePath(f),pending.promise);const request=rootClick(f);
    const oldRows=rows(f),oldPanel=elId(f,'panel');
    if(kind==='marker'){
      delete f.doc.documentElement.dataset.projectFileTreeFixture;
      f.notify([{target:f.doc.documentElement,attributeName:'data-project-file-tree-fixture',removedNodes:[]}]);
      f.doc.documentElement.dataset.projectFileTreeFixture='1';f.run('projectCreateControls()')
    }else if(kind==='node'){
      const side=f.get('project-sidebar');side.replaceChildren(...side.children.filter(n=>n!==oldPanel));
      f.notify([{target:side,removedNodes:[oldPanel]}])
    }else if(kind==='hidden'||kind==='inert'){
      const panel=f.get('project-sidebar');panel[kind]=true;f.notify([{target:panel,attributeName:kind,removedNodes:[]}])
    }else if(kind==='lock')f.run('lockSession()');
    else if(kind==='pagehide')f.events.pagehide();
    else if(kind==='visibility'){f.doc.hidden=true;f.visibility()}
    else {f.expect('/api/missions',reply(200,[]));f.get('legacy-nav').click();await flush()}
    pending.resolve(captured(f,'root'));await request;
    assert.equal(oldRows.textContent,'');assert(seen(f).at(-1).options.signal.aborted);assert.equal(seen(f).length,1);f.finish()
  }
});
test('STOP and unknown status abort while retaining canonical STOP',async()=>{
  for(const unknown of [false,true]){
    const f=fixture();await ready(f);const pending=deferred();f.expect(treePath(f),pending.promise);const request=rootClick(f);
    if(unknown){f.expect(STATUS,reply(200,{available:false,stopped:false}));await f.run('observeStop(false)')}
    else{f.expect(STOP,reply(200,{state:'STOP_REQUESTED'}),'POST');f.expect(STATUS,reply(200,{state:'STOP_REQUESTED',persistence:'PERSISTENCE_RECORDED'}));await f.get('emergency-stop').click()}
    pending.resolve(captured(f,'root'));await request;noRows(f);assert(seen(f).at(-1).options.signal.aborted);
    if(!unknown)assert.equal(f.calls.filter(x=>x.path===STOP).length,1);f.finish()
  }
});

test('transient hidden/restore and marker restore records cannot publish old response',async()=>{
  for(const kind of ['hidden','marker']){
    const f=fixture();await ready(f);const pending=deferred();f.expect(treePath(f),pending.promise);const request=rootClick(f);
    if(kind==='hidden'){
      const side=f.get('project-sidebar');side.hidden=true;side.hidden=false;
      f.notify([{target:side,attributeName:'hidden',removedNodes:[]},{target:side,attributeName:'hidden',removedNodes:[]}])
    }else{
      const rt=f.doc.documentElement;delete rt.dataset.projectFileTreeFixture;rt.dataset.projectFileTreeFixture='1';
      f.notify([{target:rt,attributeName:'data-project-file-tree-fixture',removedNodes:[]}])
    }
    pending.resolve(captured(f,'root'));await request;noRows(f);assert(seen(f).at(-1).options.signal.aborted);
    if(kind==='marker'){f.run('projectCreateControls()');assert(!f.visible('project-file-tree-panel'))}
    f.finish()
  }
});

test('NZ766 failed child directory read keeps Back as explicit fresh parent read, never displays stale rows',async()=>{
  const f=fixture();await ready(f);await rootData(f);const old=folder(f,'sub');
  f.expect(treePath(f,'sub'),reply(404,{error:'NOT_FOUND'}));await old.click();
  noRows(f);assert.match(status(f),/HOLD/);assert.equal(seen(f).length,2);
  assert.equal(elId(f,'back').disabled,false,'known parent must remain reachable by explicit Back');
  await old.click();assert.equal(seen(f).length,2);
  f.expect(treePath(f),captured(f,'root'));await elId(f,'back').click();
  assert.equal(crumb(f),'Rădăcină');assert.match(rows(f).textContent,/zeta.txt/);assert.equal(seen(f).length,3);f.finish()
});
test('NZ766 expired child read retains only parent recovery and rejects the late child response after manual Back',async()=>{
  const f=fixture();await ready(f);await rootData(f);const old=folder(f,'sub'),pending=deferred();
  f.expect(treePath(f,'sub'),pending.promise);const request=old.click();f.allTimers.findLast(t=>t.ms===10000).fn();
  assert(seen(f).at(-1).options.signal.aborted);noRows(f);assert.match(status(f),/HOLD/);
  assert.equal(elId(f,'back').disabled,false,'expired child read must not strand parent navigation');
  f.expect(treePath(f),captured(f,'root'));await elId(f,'back').click();pending.resolve(captured(f,'sub'));await request;
  assert.equal(crumb(f),'Rădăcină');assert.match(rows(f).textContent,/zeta.txt/);assert.equal(seen(f).length,3);f.finish()
});

test('NZ766 nested failed child returns to exact known parent, not root or failed leaf',async()=>{
  const f=fixture();await ready(f);await rootData(f);
  const nested={status:'SYNTHETIC_FILE_METADATA_ONLY',operational_authority:false,entries:[{name:'deep',kind:'DIRECTORY',size:0}]};
  f.expect(treePath(f,'sub'),reply(200,nested));await folder(f,'sub').click();assert.equal(crumb(f),'Rădăcină / sub');
  f.expect(treePath(f,'sub/deep'),reply(503,{error:'HOLD_DENIED'}));await folder(f,'deep').click();
  noRows(f);assert.match(status(f),/HOLD.*părinte/);assert(!elId(f,'back').disabled);
  f.expect(treePath(f,'sub'),captured(f,'sub'));await elId(f,'back').click();
  assert.equal(crumb(f),'Rădăcină / sub');assert.match(rows(f).textContent,/child.md/);
  assert.deepEqual(seen(f).map(x=>x.path),[treePath(f),treePath(f,'sub'),treePath(f,'sub/deep'),treePath(f,'sub')]);f.finish()
});
test('NZ766 failed-directory recovery is discarded by selected scope, transient visibility or STOP',async()=>{
  for(const kind of ['scope','revision','visibility','STOP']){
    const f=fixture();await ready(f);await rootData(f);
    f.expect(treePath(f,'sub'),reply(404,{error:'NOT_FOUND'}));await folder(f,'sub').click();assert(!elId(f,'back').disabled);
    const back=elId(f,'back');
    if(kind==='scope')await navigate(f,true);
    else if(kind==='revision')f.run('projectHistory={...projectHistory,revision:projectHistory.revision+1};projectChats.set(projectConversation,{...projectChats.get(projectConversation),revision:projectHistory.revision});projectCreateControls()');
    else if(kind==='visibility'){
      const side=f.get('project-sidebar');side.hidden=true;side.hidden=false;
      f.notify([{target:side,attributeName:'hidden',removedNodes:[]},{target:side,attributeName:'hidden',removedNodes:[]}]);
    }else{
      f.expect(STOP,reply(200,{state:'STOP_REQUESTED'}),'POST');f.expect(STATUS,reply(200,{state:'STOP_REQUESTED',persistence:'PERSISTENCE_RECORDED'}));await f.get('emergency-stop').click();
    }
    assert(back.disabled);await back.click();noRows(f);assert.equal(seen(f).length,2);f.finish()
  }
});
