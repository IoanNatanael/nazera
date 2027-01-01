'use strict';
// NZ673 whole actual ui.js in an inert Node VM (adapted NZ438 harness). Minimal HTML-derived DOM:
// no browser, storage, network API, scheduler or server. Only queued replies
// are possible; unexpected paths/methods fail the test, not a real request.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const {test}=require('node:test');
const src=fs.readFileSync('static/ui.js','utf8');
const html=fs.readFileSync('static/index.html','utf8');
const A='a'.repeat(32),B='b'.repeat(32),C='c'.repeat(32),D='d'.repeat(32);
const TOKEN='T'.repeat(43),BASE='/api/projects';
const proj=(id,name='Proiect '+id[0],root_status='VERIFIED')=>({id,name,root_status});
const chat=(p,id,name='Conversație '+id[0],revision=2)=>({id,project_id:p,name,revision});
const list=(...projects)=>({projects}),convos=(...conversations)=>({conversations});
const details=(conversation,...texts)=>({conversation,messages:texts.map((text,i)=>({seq:i+1,text}))});
const reply=(status,value,raw=null)=>({status,ok:status>=200&&status<300,
  text:async()=>raw===null?JSON.stringify(value):raw,json:async()=>value});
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
  get parentNode(){return this.parent}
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
  const doc={documentElement:docEl,body,getElementById:id=>ids.get(id)||null,hidden:false,listeners:{},
    addEventListener(name,fn){this.listeners[name]=fn;},createElement:tag=>{const n=new Node(tag);n.ownerDocument=doc;return n;},createTextNode:text=>{let n=new Node('#text');n._text=text;return n},
    querySelectorAll:s=>root.querySelectorAll(s),querySelector:s=>root.querySelector(s)};
  return {doc,ids,body}
}
function fixture({paired=true,marker=true}={}){
  const {doc,ids,body}=dom(),calls=[],queue=[],timers=new Map(),intervals=[],events={};
  let timer=0,unexpected=0;
  const get=id=>{assert(ids.has(id),'missing DOM id '+id);return ids.get(id)};
  const ctx=vm.createContext({
    document:doc,window:{addEventListener:(k,fn)=>events[k]=events[k]?((previous)=>event=>{previous(event);fn(event)})(events[k]):fn,scrollTo(){},confirm:()=>true},
    confirm:()=>true,AbortController,TextEncoder,TextDecoder,
    setTimeout:(fn,ms)=>{timers.set(++timer,{fn,ms});return timer},clearTimeout:id=>timers.delete(id),
    setInterval:(fn,ms)=>{intervals.push({fn,ms});return intervals.length},
    async fetch(path,options){
      const method=options.method||'GET';calls.push({path,method,options});
      const next=queue.shift();
      if(!next||next.path!==path||next.method!==method){unexpected++;throw Error('UNEXPECTED fixture request')}
      assert.equal(options.cache,'no-store');assert.equal(options.redirect,'error');
      assert.equal(options.headers['X-Studio-Token'],TOKEN);
      if(method==='GET')assert.equal(options.body,undefined);
      return next.result
    }
  },{codeGeneration:{strings:false,wasm:false}});
  const run=code=>vm.runInContext(code,ctx,{timeout:1000});
  if(marker)Object.assign(doc.documentElement.dataset,{projectMemoryManagementFixture:'1',projectMemoryManagementSession:'e'.repeat(32)});
  run(src);
  run(fs.readFileSync('static/memory_management_fixture_ui.js','utf8'));
  run(fs.readFileSync('static/project_memory_management_host_fixture.js','utf8'));
  assert.equal(calls.length,0,'UI initialization has no requests');
  assert.equal(run("typeof process+' '+typeof require+' '+typeof WebSocket"),'undefined undefined undefined');
  if(paired){
    run("token='"+TOKEN+"'");
    for(const n of doc.querySelectorAll('body > aside, body > main')){n.hidden=false;n.inert=false}
    get('pairing-panel').hidden=true
  }
  const expect=(path,result,method='GET')=>queue.push({path,result,method});
  const visible=id=>{for(let n=get(id);n;n=n.parent)if(n.hidden||n.inert)return false;return true};
  const click=(id)=>get(id).click();
  const row=(id,index=0)=>get(id).children[index];
  const finish=()=>{assert.equal(queue.length,0,'unused expected fixture requests');assert.equal(unexpected,0,'unexpected network attempts')};
  const enter=async(...projects)=>{expect(BASE,reply(200,list(...projects)));await click('projects-nav')};
  const open=async(p,...chats)=>{expect(BASE+'/'+p.id,reply(200,{project:p}));expect(BASE+'/'+p.id+'/conversations',reply(200,convos(...chats)));await run("projectOpen('"+p.id+"')")};
  const openChat=async(c,...texts)=>{expect(BASE+'/'+c.project_id+'/conversations/'+c.id,reply(200,details(c,...texts)));await run("projectOpenChat('"+c.project_id+"','"+c.id+"')")};
  return {get,run,click,row,calls,expect,visible,finish,enter,open,openChat,intervals,events,timers,body,doc}
}
const OLD='mașină roșie cu jante aurii',NEW='mașină albastră cu jante argintii';
function install(f){
  return f.run(`let hostCalls=0,projectionCalls=0,hostValue='${OLD}',hostRevision=1,holdProjection=false,hostPending=null,hostFinish=null;
    const host={marker:'1',session:'${'e'.repeat(32)}',
    observeProjection:s=>{projectionCalls++;if(holdProjection)return {status:'HOLD',operational_authority:false};
      return {status:'DATA_READY',operational_authority:false,selection:{fixture:'MEMORY_MANAGEMENT_FIXTURE',...s,
        enabled:true,stop:false,visible:true,record:{source:'${'f'.repeat(32)}',revision:hostRevision,value:hostValue,
        status:'active',provenance:'USER_REPORTED',canCorrect:hostValue==='${OLD}',canForget:true}}};},
    confirmChange:async p=>{hostCalls++;hostPending=p;return await new Promise(resolve=>hostFinish=resolve);}};
    installProjectMemoryManagementFixture(host)`);
}
function panel(f){return f.get('project-workspace').children.find(n=>n.getAttribute('aria-label')==='Memorie proiect · fixture explicit');}
async function selected(f){
  const p=proj(A),c=chat(A,C);
  await f.enter(p,proj(B));await f.open(p,c);await f.openChat(c,'historical literal only');
  f.run('projectCreateStopReady=true;projectCreateControls()');
}
test('normal index and absent marker deny host and do not read projection',async()=>{
  const f=fixture({marker:false});
  assert.equal(install(f),false);await selected(f);
  assert.equal(panel(f),undefined);assert.equal(f.run('projectionCalls'),0);assert.equal(f.calls.length,4);f.finish();
});
test('actual project navigation mounts exact provided projection only when STOP ready; no automatic mutations',async()=>{
  const f=fixture();assert.equal(install(f),true);
  assert.equal(panel(f).hidden,true);assert.equal(f.run('projectionCalls'),0);
  await selected(f);
  const p=panel(f);assert.equal(p.hidden,false);assert.equal(p.inert,false);
  assert.match(p.textContent,/mașină roșie/);assert.doesNotMatch(p.textContent,/historical literal only/);
  const [,record,inspect,edit,forget,proposal,confirm]=p.children;
  assert.equal(confirm.disabled,true);edit.click();assert.match(proposal.textContent,/→/);
  assert.equal(f.run('hostCalls'),0);
  const flight=confirm.click();assert.equal(f.run('hostCalls'),1);
  assert.equal(f.run('hostPending.generation'),f.run('projectGeneration'));
  assert.equal(f.run('hostPending.session'),'e'.repeat(32));assert.notEqual(f.run('hostPending.session'),TOKEN);
  f.run(`hostValue='${NEW}';hostRevision=2;hostFinish({status:'SAVED_VERIFIED',operational_authority:false})`);
  await flight;assert.match(record.textContent,/albastră/);assert.match(p.textContent,/salvată și recitită/);
  assert.equal(f.calls.length,4);assert.equal(f.run('hostCalls'),1);f.finish();
});
test('actual navigation generation invalidates pending before any callback',async()=>{
  const f=fixture();install(f);await selected(f);
  const p=panel(f),edit=p.children[3],confirm=p.children[6];edit.click();assert.equal(confirm.disabled,false);
  const other=proj(B),c=chat(B,D);await f.open(other,c);
  assert.equal(p.hidden,true);assert.equal(confirm.disabled,true);await confirm.click();assert.equal(f.run('hostCalls'),0);
  await f.openChat(c,'foreign historical');assert.equal(p.hidden,false);assert.equal(confirm.disabled,true);
  f.finish();
});
test('actual STOP observation readiness loss, hide and lock clear source and pending',async()=>{
  const f=fixture();install(f);await selected(f);
  const p=panel(f),edit=p.children[3],confirm=p.children[6];
  edit.click();f.run('projectCreateStopReady=false;projectCreateInvalidate()');
  assert.equal(p.hidden,true);assert.equal(confirm.disabled,true);assert.doesNotMatch(p.textContent,/mașină/);
  f.run('projectCreateStopReady=true;projectCreateControls()');edit.click();
  f.doc.hidden=true;f.doc.listeners.visibilitychange();assert.equal(p.hidden,true);assert.equal(confirm.disabled,true);
  f.doc.hidden=false;f.doc.listeners.visibilitychange();edit.click();
  f.run('lockSession()');assert.equal(p.hidden,true);assert.equal(p.children.length,0);assert.equal(f.run('hostCalls'),0);f.finish();
});
test('late result after actual project change no success published',async()=>{
  const f=fixture();install(f);await selected(f);
  const p=panel(f);p.children[3].click();const flight=p.children[6].click();
  f.run('projectInvalidate()');
  f.run("hostFinish({status:'SAVED_VERIFIED',operational_authority:false})");await flight;
  assert.equal(p.hidden,true);assert.doesNotMatch(p.textContent,/salvată și recitită/);assert.equal(f.run('hostCalls'),1);f.finish();
});

test('marker drift permanently closes and cannot remount; default index unchanged',async()=>{
  const f=fixture();install(f);await selected(f);
  assert.equal(fs.readFileSync('static/index.html','utf8').includes('project_memory_management_host_fixture.js'),false);
  f.doc.documentElement.dataset.projectMemoryManagementFixture='0';f.run('projectCreateControls()');
  assert.equal(panel(f).hidden,true);assert.equal(panel(f).children.length,0);
  f.doc.documentElement.dataset.projectMemoryManagementFixture='1';f.run('projectCreateControls()');
  assert.equal(panel(f).children.length,0);assert.equal(f.run('installProjectMemoryManagementFixture(host)'),false);
  f.finish();
});

// NZ722 explicit optional extension, actual Python-produced selected records and
// exact UI payload readback against a fresh deterministic disposable SQLite fixture.
function crossPython(mode,generation,input){
  const {spawnSync}=require('node:child_process');
  const p=spawnSync('python3',['-I','-S','-B','tests/test_project_factual_cross_correction_ui_fixture.py',mode,String(generation)],
    {encoding:'utf8',input:input===undefined?undefined:JSON.stringify(input),timeout:10000,maxBuffer:16384});
  assert.equal(p.status,0,p.stderr);assert.equal(p.stderr,'');return JSON.parse(p.stdout);
}
function crossInstall(f,oldReady=false){
  f.run(fs.readFileSync('static/memory_cross_source_correction_fixture_ui.js','utf8'));
  return f.run(`let crossCalls=0,crossReads=0,crossProjectionValue=null,crossRequest=null,crossDone=null;
    let oldCalls=0,oldDone=null;
    const crossHost={marker:'1',session:'${'e'.repeat(32)}',observeProjection:s=>${oldReady}?{status:'DATA_READY',operational_authority:false,selection:{fixture:'MEMORY_MANAGEMENT_FIXTURE',...s,enabled:true,stop:false,visible:true,record:{source:'${'f'.repeat(32)}',revision:1,value:'${OLD}',status:'active',provenance:'USER_REPORTED',canCorrect:true,canForget:true}}}:{status:'HOLD',operational_authority:false},
      confirmChange:()=>{oldCalls++;return new Promise(resolve=>oldDone=resolve);},crossCorrection:{
        observeProjection:()=>{crossReads++;return crossProjectionValue;},
        confirmCorrection:p=>{crossCalls++;crossRequest=p;return new Promise(resolve=>crossDone=resolve);}}};
    installProjectMemoryManagementFixture(crossHost)`);
}
function crossPanel(f){return panel(f).children.at(-1);}
async function crossSelected(f){
  await selected(f);const generation=f.run('projectGeneration'),projection=crossPython('projection',generation);
  f.run(`crossProjectionValue=${JSON.stringify(projection)};projectCreateControls()`);assert.equal(f.run('crossReads'),0);
  crossPanel(f).children[4].click();assert(f.run('crossReads')>0);return {generation,projection};
}
test('NZ722 optional host compares actual selected cross-message literals and confirms one exact actual Python correction',async()=>{
  const f=fixture();assert.equal(crossInstall(f),true);assert.equal(f.run('crossReads'),0);
  const {generation,projection}=await crossSelected(f),section=crossPanel(f);
  const [,notice,old,next,,propose,confirm,cancel,status]=section.children;
  assert.match(notice.textContent,/întreaga notă veche/);assert.match(notice.textContent,/Nu combină atribute/);
  assert.match(old.textContent,/roșie cu jante aurii/);assert.match(next.textContent,/acum o vreau albastră/);
  assert.equal(old.tag,'pre');assert.equal(next.tag,'pre');assert.equal(old.getAttribute('tabindex'),'0');
  assert(!next.textContent.includes('aurii'));assert(old.textContent.includes(projection.selection.old.sha256));
  assert.equal(confirm.disabled,true);propose.click();assert.equal(confirm.disabled,false);cancel.click();assert.equal(confirm.disabled,true);assert.equal(f.run('crossCalls'),0);
  propose.click();const flight=confirm.click();assert.equal(f.run('crossCalls'),1);await confirm.click();assert.equal(f.run('crossCalls'),1);
  const payload=JSON.parse(f.run('JSON.stringify(crossRequest)'));assert.equal(payload.generation,generation);assert.equal(payload.new.value,'acum o vreau albastră');
  const outcome=crossPython('confirm',generation,payload);assert.equal(outcome.result.status,'CORRECTED_AND_RETIRED');assert.equal(outcome.verified,true);
  f.run(`crossProjectionValue={status:'HOLD',operational_authority:false};crossDone(${JSON.stringify(outcome.result)})`);await flight;
  assert.match(status.textContent,/retrasă logic, recitire verificată/);assert.equal(old.textContent,'');assert.equal(next.textContent,'');
  assert.equal(confirm.disabled,true);assert.equal(f.calls.length,4);f.finish();
});
test('NZ722 explicit marker, selected generation, STOP and late result remain default-denied and never replay',async()=>{
  const normal=fixture({marker:false});assert.equal(crossInstall(normal),false);await selected(normal);assert.equal(normal.run('crossReads'),0);normal.finish();
  const f=fixture();assert.equal(crossInstall(f),true);await crossSelected(f);const section=crossPanel(f),propose=section.children[5],confirm=section.children[6],status=section.children[8];
  propose.click();f.run('projectCreateStopReady=false;projectCreateInvalidate()');assert.equal(confirm.disabled,true);assert.equal(f.run('crossCalls'),0);
  f.run('projectCreateStopReady=true;projectCreateControls()');section.children[4].click();propose.click();const flight=confirm.click();assert.equal(f.run('crossCalls'),1);
  f.run('projectCreateStopReady=false;projectCreateInvalidate()');f.run("crossDone({status:'CORRECTED_AND_RETIRED',operational_authority:false})");await flight;
  assert.match(status.textContent,/neconfirmat/);assert.equal(section.children[2].textContent,'');
  f.run('projectCreateStopReady=true;projectCreateControls()');propose.click();await confirm.click();assert.equal(f.run('crossCalls'),1);f.finish();
});

test('NZ722 detached comparison controls cannot dispatch even if old project scope remains current',async()=>{
  const f=fixture();assert.equal(crossInstall(f),true);await crossSelected(f);const p=panel(f),section=crossPanel(f),propose=section.children[5],confirm=section.children[6];
  propose.click();assert.equal(confirm.disabled,false);p.replaceChildren(...p.children.filter(n=>n!==section));
  await confirm.click();assert.equal(f.run('crossCalls'),0);assert.equal(section.children[2].textContent,'');f.finish();
});

test('NZ722 stale projection or mismatched success cannot be shown as verified; no repeated action',async()=>{
  for(const [result,clear] of [['CORRECTED_AND_RETIRED',false],['CORRECTED_ACCEPTED',true]]){
    const f=fixture();assert.equal(crossInstall(f),true);await crossSelected(f);const section=crossPanel(f),propose=section.children[5],confirm=section.children[6];
    propose.click();const flight=confirm.click();if(clear)f.run("crossProjectionValue={status:'HOLD',operational_authority:false}");
    f.run(`crossDone({status:'${result}',operational_authority:false})`);await flight;
    assert.match(section.children[8].textContent,/neconfirmat/);assert.equal(section.children[2].textContent,'');
    propose.click();await confirm.click();assert.equal(f.run('crossCalls'),1);f.finish();
  }
});
test('NZ722 optional host serializes existing memory change and cross correction callbacks',async()=>{
  const f=fixture();assert.equal(crossInstall(f,true),true);await crossSelected(f);const p=panel(f),section=crossPanel(f);
  p.children[3].click();const oldFlight=p.children[6].click();assert.equal(f.run('oldCalls'),1);
  section.children[5].click();await section.children[6].click();assert.equal(f.run('crossCalls'),0);
  f.run("oldDone({status:'HOLD',operational_authority:false})");await oldFlight;
  section.children[5].click();await section.children[6].click();assert.equal(f.run('crossCalls'),0);f.finish();
});
