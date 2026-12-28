'use strict';
// NZ488 whole actual UI with the actual HTML-derived DOM. Removed indexed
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
function fixture({offline=false,paired=true,marker=false,appendMarker=false,draftMarker=false,cMarker=false,contextMarker=true,goalMarker=true,registerMarker=false}={}){
  const {doc,ids,body,root}=dom(),calls=[],queue=[],timers=new Map(),allTimers=[],intervals=[],events={};
  if(offline)doc.documentElement.dataset.offlineDemo='1';
  if(marker)doc.documentElement.dataset.projectCreateFixture='1';
  if(appendMarker)doc.documentElement.dataset.projectAppendFixture='1';
  if(draftMarker)doc.documentElement.dataset.projectDraftFixture='1';
  if(cMarker)doc.documentElement.dataset.budgetPreviewFixture='1';
  if(contextMarker)doc.documentElement.dataset.projectContextFixture='1';
  if(goalMarker)doc.documentElement.dataset.projectGoalPreflightFixture='1';
  if(registerMarker)doc.documentElement.dataset.projectRegisterFixture='1';
  let timer=0,unexpected=0;const observers=[];
  doc.addEventListener=(k,fn)=>events[k]=fn;
  const get=id=>doc.getElementById(id);
  const ctx=vm.createContext({
    document:doc,window:{addEventListener:(k,fn)=>events[k]=fn,scrollTo(){},confirm:()=>true},
    confirm:()=>true,AbortController,TextEncoder,TextDecoder,Uint8Array,
    MutationObserver:class {constructor(fn){observers.push(fn)} observe(){}} ,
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
  return {doc,ids,body,root,get,run,calls,expect,submit,pair,pathList,visible,finish,allTimers,intervals,events,timers,observers}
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
const expected={"software":{"version":"project_goal_preflight_v1","status":"DATA_ONLY","category":"SOFTWARE","operational_authority":false,"actual_budget":"UNKNOWN","semantic_assessment":"NOT_PERFORMED","prerequisite_status":"UNCONFIRMED_TYPES_ONLY","checklist":["Define exact inputs, expected outputs, failure cases and acceptance tests before implementation.","Prepare the smallest implementation and self-authored tests; isolated lab only after separate qualification and approval.","Compare independent test outcomes with expected results; document version, usage and limitations before finalizing."],"deliverable_types":["SOURCE_CHANGE","ACCEPTANCE_TESTS","TEST_LOG","USAGE_AND_LIMITS"],"evidence_types":["EXPECTED_ORACLES","ACTUAL_TEST_RESULTS","ARTIFACT_INTEGRITY","INDEPENDENT_REVIEW"],"missing_prerequisite_types":["AUTHORIZED_SOURCE_SCOPE","EXPLICIT_ACCEPTANCE_CRITERIA","QUALIFIED_ISOLATED_LAB","SEPARATE_EXECUTION_APPROVAL","CONFIRMED_BUDGET"],"capability_concepts":["lab","inspect","review","finish","stop"]},"engineering":{"version":"project_goal_preflight_v1","status":"DATA_ONLY","category":"ENGINEERING","operational_authority":false,"actual_budget":"UNKNOWN","semantic_assessment":"NOT_PERFORMED","prerequisite_status":"UNCONFIRMED_TYPES_ONLY","checklist":["Specify units, input ranges, assumptions, analytical reference and tolerance; separate assumptions from measured data.","Prepare a bounded calculation; choose ISA or an approved simulation template only when applicable and separately authorized.","Independently compare calculated values with the reference; prepare tables/graphs, report deviations and model limitations."],"deliverable_types":["PARAMETERS_WITH_UNITS","CALCULATION_OR_SIMULATION_RESULTS","TABLE_OR_GRAPH","ENGINEERING_REPORT"],"evidence_types":["ANALYTICAL_REFERENCE","INPUT_ASSUMPTIONS","NUMERIC_DELTAS_AND_TOLERANCES","ARTIFACT_INTEGRITY"],"missing_prerequisite_types":["UNIT_AND_RANGE_DEFINITION","REFERENCE_AND_TOLERANCE","QUALIFIED_TEMPLATE_IF_REQUIRED","SEPARATE_EXECUTION_APPROVAL","CONFIRMED_BUDGET"],"capability_concepts":["calculate","isa","simulate","inspect","review","finish","stop"]},"research":{"version":"project_goal_preflight_v1","status":"DATA_ONLY","category":"RESEARCH","operational_authority":false,"actual_budget":"UNKNOWN","semantic_assessment":"NOT_PERFORMED","prerequisite_status":"UNCONFIRMED_TYPES_ONLY","checklist":["Define the research question, inclusion criteria and source types; obtain separate consent for any public query.","Record bibliographic metadata, publisher/DOI identity and source provenance; distinguish metadata from accessed full text.","Compare agreement, contradictions and limitations; prepare citations and report only evidence-supported claims."],"deliverable_types":["RESEARCH_QUESTION_AND_CRITERIA","SOURCE_CATALOGUE","EVIDENCE_COMPARISON","CITATION_REPORT"],"evidence_types":["SOURCE_IDENTITY","METADATA_VERSUS_FULL_TEXT_STATUS","CONTRADICTIONS_AND_LIMITATIONS","CITATION_TRACE"],"missing_prerequisite_types":["INCLUSION_CRITERIA","APPROVED_PUBLIC_QUERY_IF_NEEDED","FULL_TEXT_ACCESS_IF_NEEDED","SEPARATE_EXECUTION_APPROVAL","CONFIRMED_BUDGET"],"capability_concepts":["research","inspect","review","finish","stop"]}};
const gp=(cat='software',p=A,c=C)=>chatPath(p,c)+'/goal-preflight/'+cat;
const count=f=>f.calls.filter(x=>x.path.includes('/goal-preflight/')).length;
const card=f=>f.get('project-goal-panel'),category=f=>f.get('project-goal-category');
const status=f=>f.get('project-goal-status')?.textContent||'',output=f=>f.get('project-goal-values')?.textContent||'';
const click=f=>f.get('project-goal-check').click();
function choose(f,cat){category(f).value=cat;category(f).onchange()}
async function loaded(f,text='Private local saved goal'){queueLoad(f,text);await getDraft(f)}
async function setup(opts={}){const f=fixture({draftMarker:true,...opts});await ready(f);return f}
const ok=(cat='software')=>reply(200,expected[cat]);
function assertEmpty(f){assert.equal(output(f),'');assert.equal(status(f),'')}

test('NZ488-01 independent marker / pair / D / C / no automatic or generic request',async()=>{
  for(const opts of [{goalMarker:false},{draftMarker:false},{cMarker:true}]){
    const f=await setup(opts);
    if(opts.draftMarker!==false&&!opts.cMarker)await loaded(f);
    await click(f);assert(!f.visible('project-goal-panel'));assert.equal(count(f),0);f.finish()
  }
  for(const opts of [{offline:true},{paired:false}]){
    const f=fixture({draftMarker:true,...opts});
    await click(f);assert(!f.visible('project-goal-panel'));assert.equal(f.calls.length,0);f.finish()
  }
  const f=await setup();assert(!f.visible('project-goal-panel'));await click(f);await loaded(f);
  assert(f.visible('project-goal-panel'));assert.equal(category(f).value,'');assert(f.get('project-goal-check').disabled);
  await click(f);assert.equal(count(f),0);
  await assert.rejects(f.run("api('"+gp()+"')"));await assert.rejects(f.run("api('"+gp()+"',{})"));
  choose(f,'other');await click(f);assert.equal(count(f),0);f.finish()
});

test('NZ488-02 all three exact typed fixed templates; one explicit bounded GET and literal output',async()=>{
  const f=await setup();await loaded(f);assert.equal(count(f),0);
  for(const cat of ['software','engineering','research']){
    choose(f,cat);assertEmpty(f);assert(!f.get('project-goal-check').disabled);
    const pending=deferred();f.expect(gp(cat),pending.promise);const before=count(f);
    const a=click(f),b=click(f);assert.equal(count(f),before+1);
    assert(f.get('project-goal-check').disabled);pending.resolve(ok(cat));await Promise.all([a,b]);
    assert.match(status(f),/DATA_ONLY.*UNKNOWN.*Nu este plan Director/);
    for(const key of ['checklist','deliverable_types','evidence_types','missing_prerequisite_types','capability_concepts'])
      for(const value of expected[cat][key])assert(output(f).includes(value));
    assert(!output(f).includes('Private local saved goal'));assert.equal(field(f).value,'Private local saved goal');
    const req=f.calls.findLast(x=>x.path===gp(cat));assert.equal(req.method,'GET');assert(req.options.signal);assert.equal(req.options.body,undefined);
    assert.equal(card(f).parent,f.get('project-workspace'))
  }
  assert.equal(count(f),3);assert.equal(posts(f).length,0);f.finish()
});

test('NZ488-03 exact shape/type/cardinality, bounded UTF8 and generic neutral HOLD',async()=>{
  const f=await setup();await loaded(f);choose(f,'software');
  const raw=JSON.stringify(expected.software);
  const bad=[reply(200,{...expected.software,operational_authority:0}),reply(200,{...expected.software,actual_budget:'REAL'}),
    reply(200,{...expected.software,goal:'SECRET'}),reply(200,{...expected.software,checklist:['<script>']}),
    reply(200,{...expected.software,deliverable_types:[]}),reply(200,expected.engineering),
    reply(200,null,raw.replace('"status":','"\\u0073tatus":"DATA_ONLY","status":')),
    reply(200,null,' '.repeat(4097)),reply(200,null,raw+'x'),
    reply(200,null,raw,{headers:{get:k=>k.toLowerCase()==='content-type'?'text/plain':String(raw.length)}}),
    reply(200,null,raw,{headers:{get:k=>k.toLowerCase()==='content-type'?'application/json; charset=utf-8':'1'}}),
    reply(200,null,raw,{body:{getReader:()=>({read:async()=>({done:false,value:new Uint8Array([0xff])}),cancel(){},releaseLock(){}})}}),
    reply(503,{error:'HOLD_DENIED'}),reply(404,{error:'NOT_FOUND'}),reply(403,{error:'Token invalid'})];
  for(const r of bad){
    f.expect(gp(),r);await click(f);assert.match(status(f),/HOLD/);assert.equal(output(f),'');assert.equal(field(f).value,'Private local saved goal')
  }
  assert.equal(count(f),bad.length);assert.equal(f.run('token'),TOKEN);assert.equal(posts(f).length,0);f.finish()
});

test('NZ488-04 unloaded/blank/dirty/busy/uncertain and deliberate fresh explicit load after save',async()=>{
  const f=await setup({marker:true,appendMarker:true});await loaded(f,'   ');assert(!f.visible('project-goal-panel'));await click(f);
  await loaded(f,'First saved');choose(f,'software');
  edit(f,'Changed local');assert(!f.visible('project-goal-panel'));await click(f);
  f.get('project-draft-cancel').click();assert(f.visible('project-goal-panel'));assert.equal(category(f).value,'');
  edit(f,'Explicit save');queueSave(f,'Explicit save');await save(f);
  assert(!f.visible('project-goal-panel'));await click(f);queueLoad(f,'Explicit save',A,C,3);await getDraft(f);
  assert(f.visible('project-goal-panel'));choose(f,'software');
  const pending=deferred();f.expect(dp(),pending.promise);const load=getDraft(f);await click(f);assert(!f.visible('project-goal-panel'));
  pending.resolve(reply(200,draft(row(A,C,3),'Explicit save')));await load;
  f.run("projectCreateUncertain={project:'"+A+"',session:token};projectCreateControls()");
  await click(f);assert(!f.visible('project-goal-panel'));assert.equal(count(f),0);f.finish()
});

test('NZ488-05 stale category switch / newer result / abort single flight',async()=>{
  const f=await setup();await loaded(f);choose(f,'software');const pending=deferred();
  f.expect(gp(),pending.promise);const old=click(f);choose(f,'research');
  assertEmpty(f);assert(f.calls.findLast(x=>x.path===gp()).options.signal.aborted);
  f.expect(gp('research'),ok('research'));await click(f);const displayed=output(f);
  pending.resolve(reply(403,{error:'Token invalid'}));await old;
  assert.equal(output(f),displayed);assert.equal(f.run('token'),TOKEN);assert.equal(count(f),2);f.finish()
});

test('NZ488-06 selection/history/draft edit and reload invalidate without replay',async()=>{
  const f=await setup();await loaded(f);choose(f,'engineering');const pending=deferred();
  f.expect(gp('engineering'),pending.promise);const first=click(f);edit(f,'unsaved');
  assertEmpty(f);assert(!f.visible('project-goal-panel'));pending.resolve(ok('engineering'));await first;assertEmpty(f);
  f.get('project-draft-cancel').click();choose(f,'research');f.expect(gp('research'),ok('research'));await click(f);
  assert(output(f));await chat(f);assertEmpty(f);assert(!f.visible('project-goal-panel'));
  await loaded(f);choose(f,'software');const late=deferred();f.expect(gp(),late.promise);const q=click(f);
  await open(f,B,[row(B,D)]);await chat(f,B,D,row(B,D));late.resolve(ok());await q;
  assertEmpty(f);assert(!f.visible('project-goal-panel'));assert.equal(count(f),3);f.finish()
});

test('NZ488-07 STOP/pagehide/lock and marker/DOM removal discard stale results',async()=>{
  for(const mode of ['stop','pagehide','lock','marker','dom','visibility']){
    const f=await setup();await loaded(f);choose(f,'software');const pending=deferred(),oldCard=card(f),oldValues=f.get('project-goal-values');
    f.expect(gp(),pending.promise);const req=click(f);
    if(mode==='stop'){
      f.expect(STOP,reply(200,{state:'STOP_REQUESTED'}),'POST');f.expect(STATUS,reply(200,{available:true,stopped:true,state:'STOP_REQUESTED',persistence:'PERSISTENCE_RECORDED'}));
      await f.get('emergency-stop').click()
    }else if(mode==='pagehide')f.events.pagehide();
    else if(mode==='lock')f.run('lockSession()');
    else if(mode==='marker'){delete f.doc.documentElement.dataset.projectGoalPreflightFixture;f.observers.at(-1)([{target:f.doc.documentElement,attributeName:'data-project-goal-preflight-fixture'}])}
    else if(mode==='dom'){oldCard.parent.children=oldCard.parent.children.filter(x=>x!==oldCard);oldCard.parent=null;f.observers.at(-1)([])}
    else {f.doc.hidden=true;f.events.visibilitychange()}
    assert(f.calls.findLast(x=>x.path===gp()).options.signal.aborted);
    pending.resolve(ok());await req;assert.equal(oldValues.textContent,'');assert.equal(count(f),1);f.finish()
  }
});

test('NZ488-08 timeout no retry; preserve draft/context/registration panels and normal project STOP',async()=>{
  const f=await setup({marker:true,appendMarker:true,registerMarker:true});await loaded(f);
  assert(f.visible('project-context-panel'));assert(f.visible('project-register-open'));assert(f.visible('project-draft-panel'));
  assert.equal(field(f).value,'Private local saved goal');assert(!f.get('emergency-stop').disabled);
  choose(f,'software');const pending=deferred();f.expect(gp(),pending.promise);const req=click(f);
  const timer=f.allTimers.findLast(t=>t.ms===10000);timer.fn();assert.match(status(f),/HOLD/);
  assert(f.calls.findLast(x=>x.path===gp()).options.signal.aborted);pending.resolve(ok());await req;
  assert.equal(count(f),1);assert.equal(output(f),'');assert.equal(field(f).value,'Private local saved goal');
  assert(f.visible('project-draft-panel'));assert(f.visible('project-context-panel'));assert(!f.get('emergency-stop').disabled);f.finish()
});
