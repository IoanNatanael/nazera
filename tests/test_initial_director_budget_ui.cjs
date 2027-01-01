'use strict';
// NZ475 whole actual UI with the actual HTML-derived DOM. Removed indexed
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
function fixture({offline=false,paired=true,marker=false,appendMarker=false,draftMarker=false,budgetMarker=true,kind='initial'}={}){
  const {doc,ids,body,root}=dom(),calls=[],queue=[],timers=new Map(),allTimers=[],intervals=[],events={};
  if(offline)doc.documentElement.dataset.offlineDemo='1';
  if(budgetMarker)doc.documentElement.dataset.budgetPreviewFixture='1';
  if(kind!==null)doc.documentElement.dataset.budgetPreviewKind=kind;
  if(draftMarker)doc.documentElement.dataset.projectDraftFixture='1';
  if(marker)doc.documentElement.dataset.projectCreateFixture='1';
  if(appendMarker)doc.documentElement.dataset.projectAppendFixture='1';
  let timer=0,unexpected=0;
  const get=id=>doc.getElementById(id);
  const ctx=vm.createContext({
    document:doc,window:{addEventListener:(k,fn)=>events[k]=fn,scrollTo(){},confirm:()=>true},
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
  return {doc,ids,body,root,get,run,calls,expect,submit,pair,pathList,visible,finish,allTimers,intervals,events,timers}
}
const path=mid=>'/api/autonomous/'+mid+'/budget-preview';
const mid=A,other=B;
const hard={mission_steps:12,mission_local:12,mission_cloud:0,mission_tool:10,grant_actions:24,grant_calls:12,grant_tokens:393216,
  project_steps:60,project_local:60,project_cloud:60,project_tool:60,project_actions:120,project_calls:100,project_tokens:3276800,deadline_seconds:600};
const val=(status='ADVISORY_CONTINUE',reason='ADVISORY',preview={estimated_calls:1,estimated_tokens:3208,estimated_seconds:240,soft_remaining:2,hard_remaining:hard})=>
  ({scope:'SYNTHETIC_FIXTURE',operational_authority:false,status,reason,preview});
function bytes(status,raw){
  const payload=typeof raw==='string'?new TextEncoder().encode(raw):raw;
  let sent=false;
  return {status,ok:status>=200&&status<300,body:{getReader:()=>({read:async()=>sent?{done:true}:(sent=true,{done:false,value:payload}),cancel:async()=>{},releaseLock(){}})}};
}
const wire=(status,obj)=>bytes(status,JSON.stringify(obj));
const card=f=>f.get('budget-preview');
const output=f=>f.get('budget-preview-values')?.textContent||'';
const flag=f=>f.get('budget-preview-status')?.textContent||'';
const click=f=>f.get('budget-preview-check').click();
function selected(f,id=mid,returned=id){
  f.get('autonomous').hidden=false;f.get('agent-form').hidden=true;f.get('agent-detail').hidden=false;
  f.run("agentSelected="+JSON.stringify(id)+";agentCurrent={id:"+JSON.stringify(returned)+",status:'running',used:{steps:0,local:0,cloud:0,tool:0}};budgetControls()")
}
const mission=id=>({id,title:'Fixture mission',status:'running',reason:'',director:'local',local_model:'synthetic',mode:'live',
  goal:'Synthetic',routes:[],limits:{steps:12,local:12,cloud:0,tool:10},used:{steps:0,local:0,cloud:0,tool:0},
  uncertain:[],evidence:[],diagnostics:[],reviews:[],events:[]});
async function ready(f,id=mid){
  f.expect(STATUS,reply(200,{available:true,stopped:false}));await f.run('observeStop(false)');
  f.get('autonomous').hidden=false;f.get('agent-form').hidden=true;f.get('agent-detail').hidden=false;
  f.run('agentSelected='+JSON.stringify(id));
  f.expect('/api/autonomous/'+id,reply(200,mission(id)));await f.run('agentRender('+JSON.stringify(id)+')')
}
test('NZ475-01 fixed initial card only paired current running zero history and no automatic request',async()=>{
  for(const opts of [{budgetMarker:false,kind:null},{budgetMarker:false},{paired:false},{kind:'continuation'},{kind:''},{kind:'unknown'},{marker:true},{appendMarker:true},{draftMarker:true},{offline:true}]){
    const f=fixture(opts);selected(f);assert(!f.visible('budget-preview'));await click(f);assert.equal(f.calls.length,0);f.finish()
  }
  const f=fixture();selected(f);assert(!f.visible('budget-preview'));
  await ready(f);assert(f.visible('budget-preview'));
  assert.match(f.get('budget-preview-title').textContent,/Estimare inițială · înaintea primei decizii NAZENT.*fixture sintetic, fără cotă reală sau autorizare/);
  assert.equal(card(f).parent,f.get('agent-detail'));
  assert.equal(f.calls.filter(x=>x.path.endsWith('/budget-preview')).length,0);
  f.run('agentCurrent.used.steps=1;budgetControls()');assert(!f.visible('budget-preview'));await click(f);
  selected(f,mid,other);assert(!f.visible('budget-preview'));await click(f);f.finish()
});
test('NZ475-02 exact one explicit GET and literal aggregate, dynamic bounded estimate and all 15 counts',async()=>{
  const f=fixture();await ready(f);let wait=deferred();f.expect(path(mid),wait.promise);
  const a=click(f),b=click(f);assert.equal(f.calls.filter(x=>x.path===path(mid)).length,1);
  wait.resolve(wire(200,val()));await Promise.all([a,b]);
  assert.match(flag(f),/ADVISORY_CONTINUE.*fără autorizare/);
  for(const v of [/Apeluri estimate1/,/Tokeni estimați3208/,/Timeout per apel \(s\)240/,/Țintă soft rămasă2/,/393216/,/3276800/])assert.match(output(f),v);
  const details=f.get('budget-preview-values').children.find(x=>x.tag==='details');assert.equal(details.children[1].children.length,15);
  f.expect('/api/autonomous/'+mid,reply(200,mission(mid)));await f.run('agentRender('+JSON.stringify(mid)+')');
  assert.equal(f.calls.filter(x=>x.path===path(mid)).length,1);
  f.expect(path(mid),wire(200,val('ADVISORY_CONTINUE','ADVISORY',{...val().preview,estimated_tokens:1234,estimated_seconds:200})));await click(f);
  assert.match(output(f),/Tokeni estimați1234/);assert.match(output(f),/Timeout per apel \(s\)200/);
  assert(!f.calls.some(x=>x.method==='POST'));f.finish()
});
test('NZ475-03 initial and continuation cross-shape, bounded parser and malformed output never render values',async()=>{
  const f=fixture();await ready(f);const valid=JSON.stringify(val()),v=val().preview;
  const bad=[wire(200,val('ADVISORY_CONTINUE','ADVISORY',{...v,soft_remaining:1})),
    wire(200,val('PARTIAL_HOLD','HARD_CAP',{...v,estimated_tokens:null,estimated_calls:null,estimated_seconds:null,soft_remaining:0})),
    wire(200,val('HOLD','STALE',null)),wire(200,{...val(),operational_authority:true}),
    wire(200,{...val(),route:'local'}),wire(200,val('ADVISORY_CONTINUE','ADVISORY',{...v,estimated_tokens:32769})),
    wire(200,val('ADVISORY_CONTINUE','ADVISORY',{...v,estimated_seconds:241})),
    wire(200,val('ADVISORY_CONTINUE','ADVISORY',{...v,estimated_calls:true})),
    wire(200,val('ADVISORY_CONTINUE','ADVISORY',{...v,hard_remaining:{...hard,mission_cloud:1}})),
    wire(200,val('ADVISORY_CONTINUE','ADVISORY',{...v,hard_remaining:{...hard,deadline_seconds:239}})),
    wire(200,val('ADVISORY_CONTINUE','ADVISORY',{...v,hard_remaining:{...hard,account:9}})),
    wire(503,val()),bytes(200,valid.replace('"scope":','"\\u0073cope":"SYNTHETIC_FIXTURE","scope":')),
    bytes(200,valid.replace('"estimated_calls":1','"estimated_calls":1.0')),
    bytes(200,new Uint8Array([0xc3,0x28])),bytes(200,' '.repeat(4097)),bytes(200,valid+'x')];
  for(const r of bad){f.expect(path(mid),r);await click(f);assert.match(flag(f),/HOLD/);assert.equal(output(f),'')}
  f.finish();
  const c=fixture({kind:null});await ready(c);c.expect(path(mid),wire(200,val()));await click(c);
  assert.match(flag(c),/HOLD/);assert.equal(output(c),'');
  c.expect(path(mid),wire(200,val('ADVISORY_CONTINUE','ADVISORY',{...v,soft_remaining:1})));await click(c);
  assert.match(output(c),/Țintă soft rămasă1/);c.finish()
});
test('NZ475-04 both late and declared generic 503 neutral, no lock except exact current 403',async()=>{
  const f=fixture();await ready(f);
  for(const r of [wire(503,val('HOLD','UNCONFIRMED',null)),wire(503,{error:'HOLD_DENIED'}),
      wire(503,val('HOLD','UNCONFIRMED',val().preview)),wire(403,{error:'HOLD_DENIED'}),wire(404,{error:'NOT_FOUND'}),wire(403,{error:'Token invalid',extra:true})]){
    f.expect(path(mid),wire(200,val()));await click(f);assert.match(output(f),/3208/);
    f.expect(path(mid),r);await click(f);assert.match(flag(f),/HOLD/);assert.equal(output(f),'');assert.equal(f.run('token'),TOKEN)
  }
  f.expect(path(mid),wire(403,{error:'Token invalid'}));await click(f);assert.equal(f.run('token'),null);assert(!f.visible('budget-preview'));f.finish()
});
test('NZ475-05 changed/missing marker or kind permanently invalidates page and aborts stale wire',async()=>{
  for(const mutate of [ds=>delete ds.budgetPreviewKind,ds=>ds.budgetPreviewKind='unknown',ds=>delete ds.budgetPreviewFixture,ds=>ds.budgetPreviewFixture='0']){
    const f=fixture();await ready(f);const pending=deferred();f.expect(path(mid),pending.promise);const request=click(f);
    mutate(f.doc.documentElement.dataset);f.run('budgetControls()');
    pending.resolve(wire(403,{error:'Token invalid'}));await request;
    assert.equal(f.run('token'),TOKEN);assert.equal(output(f),'');assert(!f.visible('budget-preview'));
    assert(f.calls.find(x=>x.path===path(mid)).options.signal.aborted);
    f.doc.documentElement.dataset.budgetPreviewKind='initial';f.doc.documentElement.dataset.budgetPreviewFixture='1';
    f.run('budgetControls()');await click(f);assert(!f.visible('budget-preview'));f.finish()
  }
  const c=fixture({kind:null});await ready(c);c.doc.documentElement.dataset.budgetPreviewKind='initial';c.run('budgetControls()');
  assert(!c.visible('budget-preview'));await click(c);c.finish()
});
test('NZ475-06 stale selection and body cannot render or lock a new mission',async()=>{
  const f=fixture();await ready(f);
  for(const r of [wire(200,val()),wire(403,{error:'Token invalid'})]){
    selected(f);const pending=deferred();f.expect(path(mid),pending.promise);const request=click(f);
    f.expect('/api/autonomous/'+other,reply(200,mission(other)));f.expect('/api/autonomous',reply(200,[]));
    await f.run('agentOpen('+JSON.stringify(other)+')');
    pending.resolve(r);await request;assert.equal(output(f),'');assert.equal(f.run('token'),TOKEN);
    assert(f.calls.findLast(x=>x.path===path(mid)).options.signal.aborted)
  }
  selected(f);const bodyPending=deferred();
  f.expect(path(mid),{status:403,body:{getReader:()=>({read:()=>bodyPending.promise,cancel:async()=>{},releaseLock(){}})}});
  const old=click(f);await flush();f.run('hideAgent()');selected(f,other);
  bodyPending.resolve({done:false,value:new TextEncoder().encode('{"error":"Token invalid"}')});await old;
  assert.equal(f.run('token'),TOKEN);assert.equal(output(f),'');f.finish()
});
test('NZ475-07 STOP, timeout, project, lock, pagehide and actual D DOM removal never replay',async()=>{
  for(const action of ['hideAgent()','agentNew()','projectEnter()','projectSessionClear()','observeStop(false)','pagehide','STOP','timeout','legacy','lockSession()','showOfflineDemo()']){
    const f=fixture();await ready(f);f.expect(path(mid),wire(200,val()));await click(f);assert.match(output(f),/3208/);
    const pending=deferred();f.expect(path(mid),pending.promise);const a=click(f);
    if(action==='pagehide')f.events.pagehide();
    else if(action==='timeout'){f.allTimers.findLast(x=>x.ms===10000).fn();assert.match(flag(f),/HOLD/)}
    else if(action==='STOP'){
      f.expect(STOP,reply(202,{state:'STOP_REQUESTED'}),'POST');f.expect(STATUS,reply(200,{state:'STOP_REQUESTED',persistence:'PERSISTENCE_RECORDED'}));
      await f.get('emergency-stop').click();assert.equal(f.calls.filter(x=>x.path===STOP).length,1)
    }else if(action==='observeStop(false)'){f.expect(STATUS,reply(200,{available:false,stopped:false}));await f.run(action)}
    else if(action==='projectEnter()'){f.expect(BASE,reply(200,{projects:[]}));await f.run(action)}
    else if(action==='legacy'){f.expect('/api/missions',reply(200,[]));f.get('legacy-nav').click();await flush()}
    else await Promise.resolve(f.run(action));
    pending.resolve(wire(200,val()));await a;
    assert.equal(output(f),'');assert(f.calls.findLast(x=>x.path===path(mid)).options.signal.aborted);
    if(action!=='timeout')assert(!f.visible('budget-preview'));
    if(action==='showOfflineDemo()')assert.equal(card(f),null);
    assert.equal(f.calls.filter(x=>x.path===path(mid)).length,2);f.finish()
  }
});
test('NZ700-05 initial advisory cannot display impossible full model reservation',async()=>{
  const f=fixture();await ready(f);
  for(const delta of [{grant_tokens:32767},{project_tokens:32767},{mission_local:0},
                      {project_local:0},{grant_calls:0},{project_calls:0}]){
    f.expect(path(mid),wire(200,val('ADVISORY_CONTINUE','ADVISORY',
      {...val().preview,hard_remaining:{...hard,...delta}})));await click(f);
    assert.match(flag(f),/HOLD/);assert.equal(output(f),'');
  }
  f.finish()
});
