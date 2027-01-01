'use strict';
// NZ471 whole actual UI with the actual HTML-derived DOM. Removed indexed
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
function fixture({offline=false,paired=true,marker=false,appendMarker=false,draftMarker=false,cMarker=false}={}){
  const {doc,ids,body,root}=dom(),calls=[],queue=[],timers=new Map(),allTimers=[],intervals=[],events={};
  if(offline)doc.documentElement.dataset.offlineDemo='1';
  if(marker)doc.documentElement.dataset.projectCreateFixture='1';
  if(appendMarker)doc.documentElement.dataset.projectAppendFixture='1';
  if(draftMarker)doc.documentElement.dataset.projectDraftFixture='1';
  if(cMarker)doc.documentElement.dataset.budgetPreviewFixture='1';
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
test('NZ471-01 independent marker, explicit read only, literal text and generic API deny',async()=>{
  for(const opts of [{},{marker:true,appendMarker:true},{draftMarker:true,cMarker:true}]){
    const f=fixture(opts);await ready(f);assert(!f.visible('project-draft-panel'));
    await getDraft(f);assert(!f.pathList().includes(dp()));f.finish()
  }
  const f=fixture({draftMarker:true});await ready(f,{select:false});
  assert(!f.visible('project-draft-panel'));await chat(f);
  assert(f.visible('project-draft-panel'));assert.equal(field(f).value,'');
  assert(!f.pathList().includes(dp()));
  await assert.rejects(f.run("api('"+dp()+"')"));await assert.rejects(f.run("api('"+dp()+"',{text:'x'})"));
  queueLoad(f,'<img onerror=alert(1)> ș🙂');await getDraft(f);
  assert.equal(field(f).value,'<img onerror=alert(1)> ș🙂');
  assert(f.get('project-draft-save').disabled);assert(!f.get('project-draft-discard').disabled);
  assert.equal(f.calls.filter(x=>x.path===dp()).length,1);f.finish()
});
test('NZ471-02 dirty blocks reload/switch/legacy/create/append; cancel local only; explicit save + reopen/discard',async()=>{
  const f=fixture({draftMarker:true,marker:true,appendMarker:true});await ready(f);
  queueLoad(f);await getDraft(f);edit(f,'new ș🙂');
  assert(f.get('project-create-submit').disabled);assert(f.get('project-append-submit').disabled);
  const n=f.calls.length;await create(f);await append(f);
  await f.run("projectOpen('"+B+"')");await f.get('project-refresh').click();await f.get('legacy-nav').click();await getDraft(f);
  assert.equal(f.calls.length,n);assert.equal(field(f).value,'new ș🙂');assert(f.visible('project-draft-panel'));
  assert.match(f.get('project-draft-status').textContent,/nesalvate/);
  await f.get('project-draft-cancel').click();assert.equal(field(f).value,'Saved draft');assert.equal(f.calls.length,n);
  edit(f,'new ș🙂');queueSave(f,'new ș🙂');await save(f);
  assert.equal(posts(f).length,1);assert.deepEqual(JSON.parse(posts(f)[0].options.body),{expected_revision:2,text:'new ș🙂'});
  assert.equal(field(f).value,'new ș🙂');assert.equal(f.get('project-conversation-revision').textContent,'Revizia 3');
  queueSave(f,'',A,C,4);await discard(f);
  assert.equal(field(f).value,'');assert.deepEqual(JSON.parse(posts(f)[1].options.body),{expected_revision:3,text:''});
  assert.equal(f.get('project-conversation-revision').textContent,'Revizia 4');
  await chat(f,A,C,row(A,C,4));assert.equal(field(f).value,'');assert(f.get('project-draft-save').disabled);
  f.finish()
});
test('NZ471-03 strict bounded JSON, framing, duplicate keys, unsafe revision, foreign scope and text',async()=>{
  const f=fixture({draftMarker:true});await ready(f);
  const valid=draft(row(),'good');
  for(const r of [
    reply(200,valid,'{"conversation":'+JSON.stringify(row())+',"draft":"x","dr\\u0061ft":"y"}'),
    reply(200,draft(row(B,C),'foreign')),
    reply(200,draft(row(A,C,3),'stale')),
    reply(200,valid,'{"conversation":'+JSON.stringify(row()).replace('"revision":2','"revision":2e0')+',"draft":"x"}'),
    reply(200,draft(row(),'x'.repeat(16385))),
    reply(200,valid,'{"conversation":'+JSON.stringify(row())+',"draft":"\\ud800"}'),
    reply(200,valid,null,{headers:{get:k=>k==='Content-Length'?'100001':k==='Content-Type'?'application/json; charset=utf-8':null}}),
    reply(200,valid,null,{headers:{get:k=>k==='Content-Length'?'2':k==='Content-Type'?'application/json; charset=utf-8':null}}),
  ]){
    f.expect(dp(),r);await getDraft(f);assert.equal(field(f).value,'');assert(f.get('project-draft-save').disabled)
  }
  let normalized=field(f).value;
  Object.defineProperty(field(f),'value',{configurable:true,get:()=>normalized,set:v=>{normalized=v.replace(/\r\n?/g,'\n')}});
  queueLoad(f,'a\r\nb');await getDraft(f);assert.equal(field(f).value,'');assert(f.get('project-draft-save').disabled);
  queueLoad(f,'ok');await getDraft(f);edit(f,'x'.repeat(16385));await save(f);
  assert.equal(posts(f).length,0);assert.equal(field(f).value.length,16385);
  const max='\x01'.repeat(16384);edit(f,max);queueSave(f,max);await save(f);
  assert.equal(field(f).value,max);assert(new TextEncoder().encode(posts(f)[0].options.body).length>98000);
  assert(new TextEncoder().encode(posts(f)[0].options.body).length<=100000);f.finish()
});
test('NZ471-04 one busy request; no optimistic revision; receipt then two exact GETs, lost/malformed remains HOLD',async()=>{
  const f=fixture({draftMarker:true,marker:true,appendMarker:true});await ready(f);queueLoad(f);await getDraft(f);edit(f,'next');
  const pending=deferred();f.expect(dp(),pending.promise,'POST');const saving=save(f);await flush();
  assert.equal(posts(f).length,1);assert.equal(f.get('project-conversation-revision').textContent,'Revizia 2');
  await save(f);await create(f);await append(f);assert.equal(posts(f).length,1);
  pending.resolve(reply(200,saveReceipt()));f.expect(dp(),reply(200,draft(row(A,C,3),'WRONG')));
  await saving;assert.equal(field(f).value,'');assert.match(f.get('project-draft-status').textContent,/HOLD/);
  assert(f.get('project-create-submit').disabled);assert(f.get('project-append-submit').disabled);
  queueLoad(f,'actual',A,C,3);f.expect(chatPath(A,C),reply(200,hist(row(A,C,3))));
  await f.get('project-draft-reconcile').click();assert.equal(field(f).value,'actual');
  assert(f.get('project-draft-save').disabled);assert.match(f.get('project-draft-status').textContent,/rămâne neconfirmată/);
  await save(f);assert.equal(posts(f).length,1);f.finish()
});
test('NZ471-05 switch during read or mutation; stale 403 never locks different selection; original target only',async()=>{
  const f=fixture({draftMarker:true,marker:true});await ready(f,{conversations:[row(),row(A,D,1)]});
  const pending=deferred();f.expect(dp(),pending.promise);const loading=getDraft(f);await flush();
  await chat(f,A,D,row(A,D,1));pending.resolve(reply(403,{error:'Token invalid'}));await loading;
  assert.equal(f.run('token'),TOKEN);assert.equal(field(f).value,'');assert(!f.pathList().includes(dp(A,D)));
  queueLoad(f,'D draft',A,D,1);await getDraft(f);edit(f,'D dirty');
  const post=deferred();f.expect(dp(A,D),post.promise,'POST');const saving=save(f);await flush();
  await chat(f,A,C,row());post.resolve(reply(200,saveReceipt(A,D,2)));await saving;
  assert.equal(field(f).value,'');assert(f.get('project-draft-reconcile').hidden);
  assert(f.get('project-create-submit').disabled);assert.equal(posts(f).length,1);
  await chat(f,A,D,row(A,D,2));assert(!f.get('project-draft-reconcile').hidden);
  queueLoad(f,'D confirmed current',A,D,2);f.expect(chatPath(A,D),reply(200,hist(row(A,D,2))));
  await f.get('project-draft-reconcile').click();assert.match(f.get('project-draft-status').textContent,/HOLD/);
  assert(f.get('project-draft-save').disabled);f.finish()
});
test('NZ471-06 definite conflict needs manual read; append clears saved draft; STOP/lock clear dirty without prompt',async()=>{
  const f=fixture({draftMarker:true,marker:true,appendMarker:true});await ready(f);queueLoad(f);await getDraft(f);edit(f,'not saved');
  f.expect(dp(),reply(409,{error:'CONFLICT'}),'POST');await save(f);
  assert.equal(field(f).value,'');assert.match(f.get('project-draft-status').textContent,/Revizie/);
  queueLoad(f,'current',A,C,3);f.expect(chatPath(A,C),reply(200,hist(row(A,C,3))));
  await f.get('project-draft-reconcile').click();assert.equal(field(f).value,'current');
  f.expect(postPath(A,C),reply(201,receipt(A,C,4,2)),'POST');
  f.expect(chatPath(A,C),reply(200,hist(row(A,C,4),[...old,{seq:2,text:'Local ș🙂'}])));
  await append(f);assert.equal(field(f).value,'');assert(f.get('project-draft-save').disabled);
  queueLoad(f,'',A,C,4);await getDraft(f);edit(f,'private unsaved');
  f.expect(STOP,reply(200,{state:'STOP_REQUESTED'}),'POST');
  f.expect(STATUS,reply(200,{state:'STOP_REQUESTED',persistence:'PERSISTENCE_RECORDED'}));
  await f.get('emergency-stop').click();assert.equal(field(f).value,'');assert(!f.visible('project-draft-panel'));f.finish()
});
test('NZ471-07 pagehide/DOM removal during mutation and timeout preserve warning, no stale data',async()=>{
  for(const how of ['pagehide','offline','timeout']){
    const f=fixture({draftMarker:true});await ready(f);queueLoad(f);await getDraft(f);edit(f,'secret synthetic');
    const p=deferred(),oldField=field(f);f.expect(dp(),p.promise,'POST');const saving=save(f);await flush();
    if(how==='pagehide')f.events.pagehide();
    else if(how==='offline'){f.doc.documentElement.dataset.offlineDemo='1';f.run('showOfflineDemo()')}
    else {const timer=f.allTimers.filter(t=>t.ms===10000).at(-1);timer.fn()}
    p.resolve(reply(200,saveReceipt()));await saving;
    assert.equal(oldField.value,'');assert.equal(posts(f).length,1);
    if(how==='offline')assert.equal(f.get('project-draft-text'),null);
    if(how==='timeout')assert.match(f.get('project-draft-status').textContent,/HOLD/);
    else assert(f.run('projectCreateLockWarning'));
    f.finish()
  }
});


test('NZ747 active workspace tab does not disturb an explicitly loaded dirty draft or bypass manual navigation guard',async()=>{
  const f=fixture({draftMarker:true,marker:true,appendMarker:true});await ready(f);
  queueLoad(f);await getDraft(f);edit(f,'local unsaved note');const n=f.calls.length;
  const generation=f.run('projectGeneration'),status=f.get('project-draft-status').textContent;
  await f.get('projects-nav').click();assert.equal(f.calls.length,n);
  assert.equal(f.run('projectGeneration'),generation);assert.equal(field(f).value,'local unsaved note');
  assert.equal(f.get('project-draft-status').textContent,status);assert(!f.get('project-draft-save').disabled);
  await f.get('project-refresh').click();assert.equal(f.calls.length,n);assert.equal(field(f).value,'local unsaved note');
  assert.match(f.get('project-draft-status').textContent,/nesalvate/);assert.equal(posts(f).length,0);f.finish()
});

test('NZ751 pending explicit draft GET announces reading, not creation or instructions to load again',async()=>{
  const f=fixture({draftMarker:true,marker:true});await ready(f);
  const pending=deferred();f.expect(dp(),pending.promise);const loading=getDraft(f);await flush();
  assert.match(f.get('project-draft-status').textContent,/citire draft în curs/i);
  assert.doesNotMatch(f.get('project-create-status').textContent,/Creare în curs/);
  assert(f.get('project-draft-load').disabled);assert(f.get('project-create-submit').disabled);assert.equal(posts(f).length,0);
  pending.resolve(reply(200,draft(row(),'Saved draft')));await loading;
  assert.equal(field(f).value,'Saved draft');assert.match(f.get('project-draft-status').textContent,/citit explicit/);f.finish()
});
test('NZ751 read-only timeout announces HOLD and allows a new explicit read even if old transport has not settled',async()=>{
  const f=fixture({draftMarker:true});await ready(f);
  const pending=deferred();f.expect(dp(),pending.promise);const loading=getDraft(f);await flush();
  const oldSignal=f.calls.at(-1).options.signal;const timer=f.allTimers.filter(t=>t.ms===10000).at(-1);timer.fn();
  assert(oldSignal.aborted);assert.match(f.get('project-draft-status').textContent,/HOLD.*expirat/i);
  assert.equal(f.get('project-draft-load').disabled,false,'expired GET must not indefinitely block manual read');
  assert.equal(field(f).value,'');assert.equal(posts(f).length,0);assert.equal(f.calls.filter(x=>x.path===dp()).length,1);
  queueLoad(f,'current explicit draft');await getDraft(f);assert.equal(field(f).value,'current explicit draft');
  pending.resolve(reply(200,draft(row(),'old late response')));await loading;
  assert.equal(field(f).value,'current explicit draft');assert.equal(f.get('project-conversation-revision').textContent,'Revizia 2');
  assert.equal(f.calls.filter(x=>x.path===dp()).length,2);assert.equal(posts(f).length,0);f.finish()
});

test('NZ751 expired read in a prior conversation releases only that flight without labeling the current draft',async()=>{
  const f=fixture({draftMarker:true});await ready(f,{conversations:[row(),row(A,D,1)]});
  const pending=deferred();f.expect(dp(),pending.promise);const loading=getDraft(f);await flush();
  const timer=f.allTimers.filter(t=>t.ms===10000).at(-1),oldSignal=f.calls.at(-1).options.signal;
  await chat(f,A,D,row(A,D,1));assert(oldSignal.aborted);assert.match(f.get('project-draft-status').textContent,/anterioară/);
  timer.fn();assert.doesNotMatch(f.get('project-draft-status').textContent,/expirat/);
  assert.equal(f.get('project-draft-load').disabled,false);queueLoad(f,'D draft',A,D,1);await getDraft(f);
  pending.resolve(reply(403,{error:'Token invalid'}));await loading;
  assert.equal(f.run('token'),TOKEN);assert.equal(field(f).value,'D draft');assert.equal(posts(f).length,0);f.finish()
});
test('NZ751 timed-out sent draft remains uncertain and cannot use the read-only release path',async()=>{
  const f=fixture({draftMarker:true,marker:true});await ready(f);queueLoad(f);await getDraft(f);edit(f,'new unsaved');
  const pending=deferred();f.expect(dp(),pending.promise,'POST');const saving=save(f);await flush();
  assert.match(f.get('project-draft-status').textContent,/Salvare draft în curs/);
  const flight=f.run('projectDraftFlight'),timer=f.allTimers.filter(t=>t.ms===10000).at(-1);timer.fn();
  assert.ok(f.run('projectDraftFlight')===flight);assert(flight.controller.signal.aborted);
  assert.match(f.get('project-draft-status').textContent,/HOLD.*neconfirmată/);assert(f.get('project-draft-save').disabled);assert(f.get('project-draft-load').disabled);
  await save(f);await getDraft(f);assert.equal(posts(f).length,1);assert.equal(f.calls.filter(x=>x.path===dp()&&x.method==='GET').length,1);
  pending.resolve(reply(200,saveReceipt()));await saving;assert.match(f.get('project-draft-status').textContent,/HOLD/);assert.equal(posts(f).length,1);f.finish()
});
