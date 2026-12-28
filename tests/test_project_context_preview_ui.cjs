'use strict';
// NZ477 whole actual UI with the actual HTML-derived DOM. Removed indexed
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
function fixture({offline=false,paired=true,marker=false,appendMarker=false,draftMarker=false,cMarker=false,contextMarker=true}={}){
  const {doc,ids,body,root}=dom(),calls=[],queue=[],timers=new Map(),allTimers=[],intervals=[],events={};
  if(offline)doc.documentElement.dataset.offlineDemo='1';
  if(marker)doc.documentElement.dataset.projectCreateFixture='1';
  if(appendMarker)doc.documentElement.dataset.projectAppendFixture='1';
  if(draftMarker)doc.documentElement.dataset.projectDraftFixture='1';
  if(cMarker)doc.documentElement.dataset.budgetPreviewFixture='1';
  if(contextMarker)doc.documentElement.dataset.projectContextFixture='1';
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
const cp=(p=A,c=C)=>chatPath(p,c)+'/context-preview';
const click=f=>f.get('project-context-check').click();
const output=f=>f.get('project-context-values')?.textContent||'';
const flag=f=>f.get('project-context-status')?.textContent||'';
const card=f=>f.get('project-context-panel');
const values={memory_hit_count:3,skill_id:'evidence-validation',memory_token_upper_bound:192,skill_token_upper_bound:96,
  context_window:1024,occupied:256,generation_reserve:128,framing_reserve:16,combined_token_upper_bound:688,fits_context_window:true};
const val=(v=values,status='SYNTHETIC_DATA_ONLY')=>({scope:'SYNTHETIC_FIXTURE',operational_authority:false,status,actual_token_count:'UNKNOWN',preview:v});
const wire=(code,j)=>reply(code,j);
const count=f=>f.calls.filter(x=>x.path.endsWith('/context-preview')).length;

test('NZ477-01 independent marker, selected project root history, no default/D/C/auto or generic call',async()=>{
  for(const opts of [{contextMarker:false},{contextMarker:false,marker:true,draftMarker:true},{cMarker:true}]){
    const f=fixture(opts);await ready(f);assert(!f.visible('project-context-panel'));await click(f);assert.equal(count(f),0);f.finish()
  }
  for(const opts of [{offline:true},{paired:false}]){
    const f=fixture(opts);await click(f);assert(!f.visible('project-context-panel'));assert.equal(f.calls.length,0);f.finish()
  }
  const mixed=fixture({cMarker:true});
  mixed.expect(STATUS,reply(200,{available:true,stopped:false}));await mixed.run('observeStop(false)');
  mixed.get('autonomous').hidden=false;mixed.get('agent-detail').hidden=false;
  mixed.run("agentSelected='"+A+"';agentCurrent={id:'"+A+"'};budgetControls()");
  assert(!mixed.visible('budget-preview'));await mixed.get('budget-preview-check').click();
  mixed.doc.documentElement.dataset.projectContextFixture='malformed';mixed.run('budgetControls()');
  assert(!mixed.visible('budget-preview'));await mixed.get('budget-preview-check').click();
  assert.equal(mixed.calls.length,1);mixed.finish();
  const f=fixture();await ready(f,{select:false});assert(!f.visible('project-context-panel'));await chat(f);
  assert(f.visible('project-context-panel'));assert.equal(count(f),0);
  await assert.rejects(f.run("api('"+cp()+"')"));await assert.rejects(f.run("api('"+cp()+"',{})"));
  f.run("projectInventory.set('"+A+"',{id:'"+A+"',name:'Atlas',root_status:'HOLD_MISSING'});projectCreateControls()");
  assert(!f.visible('project-context-panel'));await click(f);assert.equal(count(f),0);f.finish()
});
test('NZ477-02 literal summary, one explicit GET, dynamic aggregate and no raw data',async()=>{
  const f=fixture();await ready(f);const pending=deferred();f.expect(cp(),pending.promise);
  const a=click(f),b=click(f);assert.equal(count(f),1);assert(f.get('project-context-check').disabled);
  pending.resolve(wire(200,val()));await Promise.all([a,b]);
  assert.match(flag(f),/Sumar sintetic.*fără autorizare/);
  for(const v of [/Rezultate din memoria proiectului3/,/evidence-validation/,/688\/1024/,/Tokeni realiNecunoscuți/])assert.match(output(f),v);
  assert.equal(card(f).parent,f.get('project-workspace'));
  await chat(f);assert.equal(output(f),'');assert.equal(count(f),1);
  f.expect(cp(),wire(200,val({...values,memory_hit_count:0,skill_id:'python-review',memory_token_upper_bound:128,combined_token_upper_bound:624})));
  await click(f);assert.match(output(f),/proiectului0/);assert.match(output(f),/python-review/);assert.match(output(f),/624\/1024/);
  assert(!posts(f).length);f.finish()
});
test('NZ477-03 strict bounded duplicate-key grammar, skill allowlist, sum and types',async()=>{
  const f=fixture();await ready(f);const s=JSON.stringify(val());
  const bad=[wire(200,{...val(),operational_authority:true}),wire(200,{...val(),actual_token_count:688}),
    wire(200,{...val(),query:'PRIVATE'}),wire(200,val({...values,skill_id:'foreign-skill'})),
    wire(200,val({...values,skill_id:'<script>'})),wire(200,val({...values,memory_hit_count:6})),
    wire(200,val({...values,memory_hit_count:true})),wire(200,val({...values,occupied:-1})),
    wire(200,val({...values,generation_reserve:0})),wire(200,val({...values,context_window:687})),
    wire(200,val({...values,context_window:8193})),wire(200,val({...values,combined_token_upper_bound:687})),
    wire(200,val({...values,fits_context_window:false})),wire(200,val({...values,raw_text:'SECRET'})),
    reply(200,null,s.replace('"scope":','"\\u0073cope":"SYNTHETIC_FIXTURE","scope":')),
    reply(200,null,s.replace('"memory_hit_count":3','"memory_hit_count":3.0')),
    reply(200,null,' '.repeat(4097)),reply(200,null,s+'x'),
    reply(200,null,null,{body:{getReader:()=>({read:async()=>({done:false,value:new Uint8Array([0xc3,0x28])}),cancel(){},releaseLock(){}})}})];
  for(const r of bad){f.expect(cp(),r);await click(f);assert.match(flag(f),/HOLD/);assert.equal(output(f),'');assert.doesNotMatch(flag(f),/SECRET|PRIVATE|foreign/)}
  f.finish()
});
test('NZ477-04 neutral HOLD, fixed late transport error, 400/403/404 and no values on bad wire',async()=>{
  const f=fixture();await ready(f);
  for(const r of [wire(503,val(null,'HOLD')),wire(503,{error:'HOLD_DENIED'}),wire(503,val()),
      wire(400,{error:'INVALID'}),wire(403,{error:'Token invalid'}),wire(404,{error:'NOT_FOUND'}),wire(200,val(null,'HOLD'))]){
    f.expect(cp(),wire(200,val()));await click(f);assert.match(output(f),/688\/1024/);
    f.expect(cp(),r);await click(f);assert.match(flag(f),/HOLD/);assert.equal(output(f),'');assert.equal(f.run('token'),TOKEN)
  }
  f.finish()
});
test('NZ477-05 stale selection, detached DOM and marker loss cannot render or lock later view',async()=>{
  for(const kind of ['switch','history','marker','dom','lock','pagehide']){
    const f=fixture();await ready(f);const pending=deferred();f.expect(cp(),pending.promise);const request=click(f);
    const oldCard=card(f),oldValues=f.get('project-context-values');
    if(kind==='switch'){await open(f,B,[row(B,D)]);await chat(f,B,D,row(B,D))}
    else if(kind==='history')await chat(f);
    else if(kind==='marker'){delete f.doc.documentElement.dataset.projectContextFixture;f.run('projectCreateControls()')}
    else if(kind==='dom'){const w=f.get('project-workspace');w.replaceChildren(...w.children.filter(x=>x!==oldCard));f.run('projectCreateControls()')}
    else if(kind==='lock')f.run('lockSession()');
    else f.events.pagehide();
    pending.resolve(wire(403,{error:'Token invalid'}));await request;
    assert.equal(output(f),'');assert.equal(oldValues.textContent,'');assert(f.calls.find(x=>x.path===cp()).options.signal.aborted);
    if(!['lock','pagehide'].includes(kind))assert.equal(f.run('token'),TOKEN);
    if(kind==='marker'){f.doc.documentElement.dataset.projectContextFixture='1';f.run('projectCreateControls()');assert(!f.visible('project-context-panel'));await click(f);assert.equal(count(f),1)}
    f.finish()
  }
});
test('NZ477-06 mutations and dirty draft invalidate context without blocking existing operations',async()=>{
  const f=fixture({marker:true,appendMarker:true,draftMarker:true});await ready(f);
  f.expect(cp(),wire(200,val()));await click(f);assert.match(output(f),/688\/1024/);
  const pending=deferred();f.expect(dp(),pending.promise);const loaded=getDraft(f);assert.equal(output(f),'');assert(!f.visible('project-context-panel'));
  pending.resolve(reply(200,draft(row(),'Saved draft')));await loaded;assert(f.visible('project-context-panel'));
  f.expect(cp(),wire(200,val()));await click(f);edit(f,'dirty');assert(!f.visible('project-context-panel'));assert.equal(output(f),'');await click(f);
  await f.get('project-draft-cancel').click();assert(f.visible('project-context-panel'));
  f.expect(cp(),wire(200,val()));await click(f);
  const writing=deferred();f.expect(postPath(A,C),writing.promise,'POST');const work=append(f,'Local note');
  assert(!f.visible('project-context-panel'));assert.equal(output(f),'');
  f.expect(chatPath(A,C),reply(200,hist(row(A,C,3),[...old,{seq:2,text:'Local note'}])));
  writing.resolve(reply(201,receipt()));await work;
  assert(f.visible('project-context-panel'));assert.equal(output(f),'');assert.equal(posts(f).length,1);assert.equal(count(f),3);f.finish()
});
test('NZ477-07 STOP known/unknown, timeout, Legacy and real modeled D removal abort no replay',async()=>{
  for(const kind of ['STOP','unknown','timeout','legacy','D']){
    const f=fixture();await ready(f);const pending=deferred();f.expect(cp(),pending.promise);const a=click(f);
    if(kind==='STOP'){
      f.expect(STOP,reply(200,{state:'STOP_REQUESTED'}),'POST');f.expect(STATUS,reply(200,{state:'STOP_REQUESTED',persistence:'PERSISTENCE_RECORDED'}));
      await f.get('emergency-stop').click();assert.equal(f.calls.filter(x=>x.path===STOP).length,1)
    }else if(kind==='unknown'){f.expect(STATUS,reply(200,{available:false,stopped:false}));await f.run('observeStop(false)')}
    else if(kind==='timeout'){f.allTimers.findLast(x=>x.ms===10000).fn();assert.match(flag(f),/HOLD/)}
    else if(kind==='legacy'){f.expect('/api/missions',reply(200,[]));f.get('legacy-nav').click();await flush()}
    else {f.run('showOfflineDemo()');assert.equal(card(f),null)}
    pending.resolve(wire(200,val()));await a;
    assert.equal(output(f),'');assert(f.calls.find(x=>x.path===cp()).options.signal.aborted);
    if(kind!=='timeout')assert(!f.visible('project-context-panel'));assert.equal(count(f),1);f.finish()
  }
});
