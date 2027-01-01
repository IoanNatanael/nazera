'use strict';
// NZ461 whole actual UI with the actual HTML-derived DOM. Removed indexed
// IDs are genuinely absent from lookup; no lazy node creation, browser,
// server, process, storage or real fetch. Source P fixture model adapted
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
function fixture({offline=false,paired=true,marker=false,appendMarker=false}={}){
  const {doc,ids,body,root}=dom(),calls=[],queue=[],timers=new Map(),allTimers=[],intervals=[],events={};
  if(offline)doc.documentElement.dataset.offlineDemo='1';
  if(marker)doc.documentElement.dataset.projectCreateFixture='1';
  if(appendMarker)doc.documentElement.dataset.projectAppendFixture='1';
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
async function ready(f,{p=A,conversations=[row(p)],select=true,messages=old,refresh=false}={}){
  f.expect(STATUS,reply(200,{available:true,stopped:false}));await f.run('observeStop(false)');
  f.expect(BASE,reply(200,{projects:[prA,prB]}));await f.get(refresh?'project-refresh':'projects-nav').click();
  await open(f,p,conversations);
  if(select)await chat(f,p,conversations[0].id,conversations[0],messages)
}
const append=(f,text='Local ș🙂')=>{f.get('project-append-text').value=text;return f.get('project-append-form').onsubmit({preventDefault(){}})};
const create=(f,name='New chat')=>{f.get('project-create-name').value=name;return f.get('project-create-form').onsubmit({preventDefault(){}})};
const posts=f=>f.calls.filter(x=>x.method==='POST'&&x.path.startsWith(BASE));
const warning=f=>f.get('project-append-status')?.textContent||'';
test('NZ461-01 independent marker, validated selection, cap, offline and STOP unknown',async()=>{
  for(const marker of [false,true]){
    const f=fixture({marker});await ready(f);f.doc.documentElement.dataset.projectAppendFixture='1';
    assert(!f.visible('project-append-form'));await append(f);assert.equal(posts(f).length,0);f.finish()
  }
  const f=fixture({appendMarker:true});await ready(f,{select:false});
  assert(!f.visible('project-append-form'));await append(f);
  await chat(f);assert(f.visible('project-append-form'));assert(!f.visible('project-create-form'));
  assert.equal(posts(f).length,0);f.finish();
  const g=fixture({appendMarker:true});const full=Array.from({length:256},(_,i)=>({seq:i+1,text:'x'}));
  await ready(g,{conversations:[row(A,C,256)],messages:full});assert(!g.visible('project-append-form'));
  await append(g);assert.equal(posts(g).length,0);g.finish();
  const h=fixture({appendMarker:true});h.expect(BASE,reply(200,{projects:[prA]}));await h.get('projects-nav').click();
  await open(h);await chat(h);assert(!h.visible('project-append-form'));await append(h);assert.equal(posts(h).length,0);h.finish();
  const k=fixture({appendMarker:true,offline:true,paired:false});await k.pair();
  assert.equal(k.get('project-append-form'),null);assert.equal(posts(k).length,0);k.finish()
});
test('NZ461-02 exact bounded note + single 201 readback, no optimistic or HTML rendering',async()=>{
  const f=fixture({appendMarker:true});await ready(f);
  for(const v of [' ','\u0000','\ud800','ș'.repeat(8193)])await append(f,v);
  assert.equal(posts(f).length,0);
  const prefix='<img src=x onerror=alert(1)>\n';
  const note=prefix+'x'.repeat(16384-new TextEncoder().encode(prefix).length);
  assert.equal(new TextEncoder().encode(note).length,16384);
  const pending=deferred();f.expect(postPath(A,C),reply(201,receipt()),'POST');
  f.expect(chatPath(A,C),pending.promise);const work=append(f,note);await flush();
  assert.equal(posts(f).length,1);const call=posts(f)[0];
  assert.equal(call.path,postPath(A,C));assert.deepEqual(JSON.parse(call.options.body),{expected_revision:2,text:note});
  assert.equal(call.options.headers['Content-Type'],'application/json');
  assert(!f.get('project-messages').textContent.includes('<img'));
  await append(f,'double click');assert.equal(posts(f).length,1);
  pending.resolve(reply(200,hist(row(A,C,3),[...old,{seq:2,text:note}])));await work;
  assert.equal(f.get('project-messages').children[1].children[1].textContent,note);
  assert.equal(f.get('project-conversation-revision').textContent,'Revizia 3');
  assert.match(warning(f),/verificată/);
  await assert.rejects(f.run("api('"+postPath(A,C)+"',{expected_revision:3,text:'generic'})"),/HOLD/);
  f.run('projectExit()');await assert.rejects(f.run("api('"+postPath(A,C)+"',{expected_revision:3,text:'generic'})"),/HOLD/);
  assert.equal(posts(f).length,1);f.finish()
});
test('NZ461-03 shared busy and uncertainty cross create/append in both directions',async()=>{
  const f=fixture({marker:true,appendMarker:true});await ready(f);
  const a=deferred();f.expect(postPath(A,C),a.promise,'POST');const work=append(f);await flush();
  assert(f.get('project-create-submit').disabled);await create(f);await append(f);
  assert.equal(posts(f).length,1);a.resolve(reply(503,{error:'HOLD_DENIED',outcome:'UNCERTAIN'}));await work;
  assert(!f.visible('project-create-form')&&!f.visible('project-append-form'));await create(f);assert.equal(posts(f).length,1);f.finish();
  const g=fixture({marker:true,appendMarker:true});await ready(g);
  const b=deferred();g.expect(list(A),b.promise,'POST');const work2=create(g);await flush();
  assert(g.get('project-append-submit').disabled);await append(g);assert.equal(posts(g).length,1);
  b.resolve(reply(503,{error:'HOLD_DENIED',outcome:'UNCERTAIN'}));await work2;
  assert(!g.visible('project-create-form')&&!g.visible('project-append-form'));await append(g);assert.equal(posts(g).length,1);g.finish()
});
test('NZ461-04 stale CAS definite conflict needs fresh exact GET before next intentional note',async()=>{
  const f=fixture({appendMarker:true});await ready(f);
  f.expect(postPath(A,C),reply(409,{error:'CONFLICT'}),'POST');await append(f);
  assert.match(warning(f),/Revizie/);assert(f.visible('project-append-reconcile'));
  await append(f);assert.equal(posts(f).length,1);
  f.expect(chatPath(A,C),reply(200,hist(row(A,C,3))));await f.get('project-append-reconcile').click();
  assert(f.visible('project-append-form'));assert.equal(posts(f).length,1);
  f.expect(postPath(A,C),reply(201,receipt(A,C,4,2)),'POST');
  f.expect(chatPath(A,C),reply(200,hist(row(A,C,4),[...old,{seq:2,text:'Second intent'}])));
  await append(f,'Second intent');assert.equal(posts(f).length,2);
  assert.equal(JSON.parse(posts(f)[1].options.body).expected_revision,3);f.finish()
});
test('NZ461-05 lost/malformed/ambiguous 201 or readback HOLD, manual exact GET never enables',async()=>{
  for(const kind of ['lost','timeout','duplicate','readback','wrong-note']){
    const f=fixture({marker:true,appendMarker:true});await ready(f);
    let timed=null;
    if(kind==='lost')f.expect(postPath(A,C),Promise.reject(Error('lost')),'POST');
    else if(kind==='timeout'){timed=deferred();f.expect(postPath(A,C),timed.promise,'POST')}
    else if(kind==='duplicate'){
      const raw=JSON.stringify(receipt()).replace('"seq":2','"seq":1,"seq":2');
      f.expect(postPath(A,C),{status:201,ok:true,text:async()=>raw},'POST')
    }else{
      f.expect(postPath(A,C),reply(201,receipt()),'POST');
      f.expect(chatPath(A,C),kind==='readback'?reply(503,{error:'HOLD_DENIED'}):
        reply(200,hist(row(A,C,3),[...old,{seq:2,text:'wrong'}])))
    }
    const work=append(f);
    if(timed){await flush();const expiry=f.allTimers.findLast(t=>t.ms===10000);assert(expiry);await expiry.fn();assert(posts(f)[0].options.signal.aborted);timed.resolve(reply(201,receipt()))}
    await work;
    assert.match(warning(f),/neconfirmat/);assert(!f.get('project-messages').textContent.includes('Local ș'));
    assert(f.visible('project-append-reconcile'));await append(f);await create(f);assert.equal(posts(f).length,1);
    f.expect(chatPath(A,C),reply(503,{error:'HOLD_DENIED'}));await f.get('project-append-reconcile').click();
    // Existing read failure clears selection; explicitly reload and reselect exact project/conversation.
    await ready(f,{refresh:true});assert.match(warning(f),/neconfirmat/);
    f.expect(chatPath(A,C),reply(200,hist(row(A,C,3),[...old,{seq:2,text:'Local ș🙂'}])));
    await f.get('project-append-reconcile').click();
    assert.match(warning(f),/citită manual/);assert(!f.visible('project-create-form')&&!f.visible('project-append-form'));
    assert.equal(posts(f).length,1);f.finish()
  }
});
test('NZ461-06 conversation/project stale 403 and current token invalid / pagehide never leak',async()=>{
  const f=fixture({appendMarker:true});await ready(f,{conversations:[row(A,C),row(A,D,0,'Other')]});
  const pending=deferred();f.expect(postPath(A,C),pending.promise,'POST');const work=append(f,'SECRET_A');await flush();
  await chat(f,A,D,row(A,D,0,'Other'),[]);assert(posts(f)[0].options.signal.aborted);
  await open(f,B,[row(B,C,0)]);await chat(f,B,C,row(B,C,0),[]);
  pending.resolve(reply(403,{error:'Token invalid'}));await work;
  assert.equal(f.run('token'),TOKEN);assert(!f.root.textContent.includes('SECRET_A'));
  assert(!f.visible('project-append-reconcile'));assert.match(warning(f),/neconfirmat/);f.finish();
  const g=fixture({appendMarker:true});await ready(g);g.expect(postPath(A,C),reply(403,{error:'Token invalid'}),'POST');
  await append(g);assert.equal(g.run('token'),null);assert(!g.visible('project-append-form'));g.finish();
  const k=fixture({appendMarker:true});await ready(k);const q=deferred();k.expect(postPath(A,C),q.promise,'POST');
  const w=append(k,'PRIVATE_NOTE');await flush();k.events.pagehide();k.events.pageshow({persisted:true});
  q.resolve(reply(201,receipt()));await w;assert.equal(k.run('token'),null);assert(!k.root.textContent.includes('PRIVATE_NOTE'));
  assert.equal(k.run('projectAppendUncertain'),null);assert.equal(posts(k).length,1);k.finish()
});
test('NZ461-07 STOP during pending readback and actual D DOM removal never restores note',async()=>{
  const f=fixture({marker:true,appendMarker:true});await ready(f);
  const pending=deferred();f.expect(postPath(A,C),reply(201,receipt()),'POST');f.expect(chatPath(A,C),pending.promise);
  const work=append(f,'PRIVATE_STOP');await flush();
  f.expect(STOP,reply(202,{state:'STOP_REQUESTED'}),'POST');f.expect(STATUS,reply(200,{available:true,stopped:true,state:'STOP_REQUESTED',persistence:'PERSISTENCE_RECORDED'}));
  await f.get('emergency-stop').click();assert(posts(f)[0].options.signal.aborted);assert(!f.visible('project-append-form'));
  f.run('showOfflineDemo()');assert.equal(f.get('project-append-form'),null);assert(f.get('emergency-stop'));
  assert.match(f.doc.querySelector('body > main').textContent,/operație fixture anterioară neconfirmată/);
  pending.resolve(reply(403,{error:'Token invalid'}));await work;
  assert.equal(f.run('token'),TOKEN);assert(!f.root.textContent.includes('PRIVATE_STOP'));
  f.events.pagehide();f.events.pageshow({persisted:true});for(const t of f.allTimers)await t.fn();
  assert.equal(posts(f).length,1);assert.equal(f.pathList().filter(p=>p===STOP).length,1);f.finish()
});
