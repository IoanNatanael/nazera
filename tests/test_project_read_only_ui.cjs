'use strict';
// NZ438 whole actual ui.js in an inert Node VM. Minimal HTML-derived DOM:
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
  get textContent(){return this._text+this.children.map(n=>n.textContent).join('')}
  set textContent(s){this.replaceChildren();this._text=String(s)}
  set innerHTML(_){assert.fail('HTML injection sink used')}
  get innerHTML(){assert.fail('HTML injection sink read')}
  get firstChild(){return this.children[0]}
  get options(){return this.children.filter(n=>n.tag==='option')}
  append(...nodes){for(const v of nodes){let n=typeof v==='string'?new Node('#text'):v;if(typeof v==='string')n._text=v;n.parent=this;this.children.push(n)}}
  replaceChildren(...nodes){
    const root=rootOf(this),focused=root.focused;
    if(this.children.some(n=>n===focused||descendants(n).includes(focused)))root.focused=null;
    for(const n of this.children)n.parent=null;this.children=[];this._text='';this.append(...nodes)
  }
  focus(){
    for(let n=this;n;n=n.parent)if(n.hidden||n.inert||n.disabled)return;
    const root=rootOf(this);if(root.tag==='document')root.focused=this
  }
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
function rootOf(n){while(n.parent)n=n.parent;return n}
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
  const doc={documentElement:docEl,body,get activeElement(){return root.focused||body},getElementById:id=>ids.get(id)||null,
    createElement:tag=>new Node(tag),createTextNode:text=>{let n=new Node('#text');n._text=text;return n},
    querySelectorAll:s=>root.querySelectorAll(s),querySelector:s=>root.querySelector(s)};
  return {doc,ids,body}
}
function fixture({paired=true}={}){
  const {doc,ids,body}=dom(),calls=[],queue=[],timers=new Map(),intervals=[],events={};
  let timer=0,unexpected=0;
  const get=id=>{assert(ids.has(id),'missing DOM id '+id);return ids.get(id)};
  const ctx=vm.createContext({
    document:doc,window:{addEventListener:(k,fn)=>events[k]=fn,scrollTo(){},confirm:()=>true},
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
  run(src);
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
  return {get,run,click,row,calls,expect,visible,finish,enter,open,openChat,intervals,events,timers,body,active:()=>doc.activeElement}
}
function hold(f){assert.match(f.get('project-read-status').textContent,/^HOLD/);assert.equal(f.get('project-messages').children.length,0);assert.equal(f.get('project-heading').textContent,'Proiecte');assert.equal(f.get('project-conversations').children.length,0);assert.equal(f.get('project-list').children.length,0);assert.equal(f.get('project-conversation-revision').textContent,'');}
function projectOnly(f){assert(f.visible('project-workspace'));assert(f.visible('project-sidebar'));assert(!f.visible('legacy-navigation'));assert(!f.visible('legacy-workspace'));assert(!f.visible('crossref-consent'));assert(!f.visible('missions'));assert(f.visible('emergency-stop'));assert(f.visible('legacy-nav'));assert.equal(f.get('projects-nav').getAttribute('aria-current'),'page')}

test('01 locked initial shell, ordinary backend OFF HOLD does not fake data or invalidate valid pairing',async()=>{
  const locked=fixture({paired:false});await locked.click('projects-nav');assert.equal(locked.calls.length,0);assert(!locked.visible('project-workspace'));locked.finish();
  const f=fixture(),pending=deferred();f.expect(BASE,pending.promise);const work=f.click('projects-nav');
  projectOnly(f);assert.match(f.get('project-read-status').textContent,/încarcă/);
  pending.resolve(reply(403,{error:'HOLD_DENIED'}));await work;hold(f);assert.equal(f.run('token'),TOKEN);
  assert.equal(f.calls.length,1);assert(f.visible('emergency-stop'));f.finish()
});
test('02 exact four GETs through auth, names/status and hostile-looking text remain literal DOM data',async()=>{
  const f=fixture(),p=proj(A,'<img src=x onerror=alert(1)>'),c=chat(A,C,'<script>test</script>');
  const text='</p><img src=x onerror=alert(1)>\nhttps://example.invalid/path';
  await f.enter(p,proj(B));assert.deepEqual(f.get('project-list').children.map(n=>n.textContent),[p.name+'VERIFIED','Proiect bVERIFIED']);
  f.expect(BASE+'/'+A,reply(200,{project:p}));f.expect(BASE+'/'+A+'/conversations',reply(200,convos(c)));
  await f.row('project-list').click();
  assert.equal(f.get('project-heading').textContent,p.name);assert.equal(f.get('project-root-status').textContent,'Rădăcină: VERIFIED');
  f.expect(BASE+'/'+A+'/conversations/'+C,reply(200,details(c,text,'al doilea')));
  await f.row('project-conversations').click();
  assert.equal(f.get('project-conversation-heading').textContent,c.name);assert.equal(f.get('project-conversation-revision').textContent,'Revizia 2');
  const message=f.get('project-messages').children[0];assert.equal(message.tag,'li');assert.deepEqual(message.children.map(n=>n.tag),['small','p']);assert.equal(message.children[1].textContent,text);assert.equal(message.children[1].children.length,0);
  assert.deepEqual(f.calls.map(x=>[x.method,x.path]),[['GET',BASE],['GET',BASE+'/'+A],['GET',BASE+'/'+A+'/conversations'],['GET',BASE+'/'+A+'/conversations/'+C]]);
  assert(f.calls.every(x=>x.options.signal instanceof AbortSignal));projectOnly(f);f.finish()
});
test('03 manual refresh, empty project inventory, empty conversations and empty history distinctly',async()=>{
  const f=fixture(),p=proj(A),c=chat(A,C,undefined,0);
  await f.enter();assert.match(f.get('project-read-status').textContent,/Nu există proiecte/);assert.equal(f.calls.length,1);
  f.expect(BASE,reply(200,list(p)));await f.click('project-refresh');await f.open(p);
  assert.match(f.get('project-read-status').textContent,/nu are conversații/);assert.equal(f.get('project-messages').children.length,0);
  f.expect(BASE,reply(200,list(p)));await f.click('project-refresh');await f.open(p,c);await f.openChat(c);
  assert.match(f.get('project-read-status').textContent,/Conversația este goală/);assert.equal(f.get('project-conversation-heading').textContent,c.name);f.finish()
});
test('04 inventory exact schemas, invalid IDs, duplicates, unknown statuses and bounds fail closed',async()=>{
  for(const bad of [{projects:null},{projects:[proj(A+'\n')]},{projects:[proj(A.toUpperCase())]},
    {projects:[proj(A),proj(A)]},{projects:[{...proj(A),root_path:'secret-path'}]},
    {projects:[proj(A,'ok','UNKNOWN')]},{projects:[proj(A,'\u0000')]},
    {projects:[proj(A,'x'.repeat(81))]},{projects:Array.from({length:33},(_,i)=>proj(i.toString(16).padStart(32,'0')))}, {projects:[],extra:'secrets'}]){
    const f=fixture();f.expect(BASE,reply(200,bad));await f.click('projects-nav');hold(f);assert.equal(f.calls.length,1);assert(!f.get('project-read-status').textContent.includes('secret-path'));f.finish()
  }
});
test('05 project identity and root denial before conversation query, no fallback on unknown ID',async()=>{
  for(const response of [reply(200,{project:proj(B)}),reply(200,{project:proj(A,'Changed name')}),reply(200,{project:proj(A,undefined,'HOLD_CHANGED')}),reply(409,{error:'HOLD_MISSING'}),reply(404,{error:'NOT_FOUND'}),reply(503,{error:'HOLD_DENIED'})]){
    const f=fixture();await f.enter(proj(A));f.expect(BASE+'/'+A,response);await f.row('project-list').click();hold(f);assert.equal(f.calls.length,2);f.finish()
  }
  const f=fixture();await f.enter(proj(A));await f.run("projectOpen('"+B+"')");hold(f);assert.equal(f.calls.length,1);f.finish();
});
test('06 exact conversation ownership/inventory before selected read',async()=>{
  for(const bad of [convos(chat(B,C)),convos(chat(A,C),chat(A,C)),convos(chat(A,C,undefined,-1)),
    convos(chat(A,C,undefined,Number.MAX_SAFE_INTEGER+1)),convos({...chat(A,C),draft:'secret'}),
    convos(...Array.from({length:17},(_,i)=>chat(A,i.toString(16).padStart(32,'0'))))]){
    const f=fixture(),p=proj(A);await f.enter(p);f.expect(BASE+'/'+A,reply(200,{project:p}));f.expect(BASE+'/'+A+'/conversations',reply(200,bad));await f.row('project-list').click();hold(f);assert.equal(f.calls.length,3);f.finish()
  }
});
test('07 invalid selected conversation or any message rejects entire response and clears previous data',async()=>{
  const c=chat(A,C);
  for(const bad of [details(chat(B,C),'foreign'),details(chat(A,D),'wrong ID'),details({...c,name:'different'},'wrong name'),
    details({...c,revision:1},'stale revision'),{conversation:c,messages:[{seq:1,text:'valid prefix'},{seq:3,text:'bad'}]},
    {conversation:c,messages:[{seq:1,text:'valid prefix'},{seq:1,text:'duplicate'}]},
    details(c,'x'.repeat(16385)),details(c,'\uD800'),details(c,'   '),
    {conversation:c,messages:[{seq:1,text:'x',href:'https://example.invalid'}]},
    {conversation:{...c,revision:257},messages:Array.from({length:257},(_,i)=>({seq:i+1,text:'x'}))}]){
    const f=fixture(),p=proj(A);await f.enter(p);await f.open(p,c);await f.openChat(c,'old message');
    f.expect(BASE+'/'+A+'/conversations/'+C,reply(200,bad));await f.row('project-conversations').click();hold(f);
    assert(!f.get('project-read-status').textContent.includes('valid prefix'));assert.equal(f.calls.length,5);f.finish()
  }
});
test('08 project switch aborts previous generation, late detail response cannot publish or issue next GET',async()=>{
  const f=fixture(),p=proj(A),q=proj(B),pending=deferred();await f.enter(p,q);
  f.expect(BASE+'/'+A,pending.promise);const a=f.row('project-list',0).click(),signal=f.calls.at(-1).options.signal;
  f.expect(BASE+'/'+B,reply(200,{project:q}));f.expect(BASE+'/'+B+'/conversations',reply(200,convos(chat(B,D))));
  await f.row('project-list',1).click();assert(signal.aborted);assert.equal(f.get('project-heading').textContent,q.name);
  pending.resolve(reply(200,{project:p}));await a;assert.equal(f.get('project-heading').textContent,q.name);
  assert.equal(f.get('project-conversations').children[0].textContent,'Conversație d');assert.equal(f.calls.length,4);f.finish()
});
test('09 project switch clears history immediately and discards late conversation-list response',async()=>{
  const f=fixture(),p=proj(A),q=proj(B),c=chat(A,C);await f.enter(p,q);await f.open(p,c);await f.openChat(c,'old project secret');
  const delayed=deferred();f.expect(BASE+'/'+B,reply(200,{project:q}));f.expect(BASE+'/'+B+'/conversations',delayed.promise);
  const b=f.row('project-list',1).click();
  assert.equal(f.get('project-messages').textContent,'');assert.equal(f.get('project-conversation-heading').textContent,'Alege o conversație');
  await flush();const oldSignal=f.calls.at(-1).options.signal;
  f.expect(BASE+'/'+A,reply(200,{project:p}));f.expect(BASE+'/'+A+'/conversations',reply(200,convos(c)));await f.row('project-list',0).click();
  assert(oldSignal.aborted);delayed.resolve(reply(200,convos(chat(B,D,'foreign stale'))));await b;
  assert.equal(f.get('project-heading').textContent,p.name);assert.equal(f.get('project-conversations').children[0].textContent,c.name);
  assert(!f.get('project-workspace').textContent.includes('old project secret'));f.finish()
});
test('10 conversation switch during late body decode: stale 403 cannot lock newer selection',async()=>{
  const f=fixture(),p=proj(A),c=chat(A,C),d=chat(A,D);await f.enter(p);await f.open(p,c,d);await f.openChat(c,'old history');
  const body=deferred();f.expect(BASE+'/'+A+'/conversations/'+C,{status:403,ok:false,text:()=>body.promise});
  const old=f.row('project-conversations',0).click();await flush();const first=f.calls.at(-1).options.signal;
  assert.equal(f.get('project-messages').textContent,'');
  f.expect(BASE+'/'+A+'/conversations/'+D,reply(200,details(d,'new history')));await f.row('project-conversations',1).click();
  assert(first.aborted);body.resolve(JSON.stringify({error:'Token invalid'}));await old;
  assert.equal(f.run('token'),TOKEN);assert.equal(f.get('project-conversation-heading').textContent,d.name);assert.match(f.get('project-messages').textContent,/new history/);assert(!f.get('project-messages').textContent.includes('old history'));f.finish()
});
test('11 wrong associated conversation and detached stale navigation never send a foreign GET',async()=>{
  const f=fixture(),p=proj(A),q=proj(B),c=chat(A,C);await f.enter(p,q);
  const stale=f.row('project-list',0);
  f.expect(BASE,reply(200,list(q)));await f.click('project-refresh');await stale.click();
  assert.equal(f.calls.length,2);
  await f.open(q,chat(B,D));
  await f.run("projectOpenChat('"+A+"','"+C+"')");hold(f);assert.equal(f.calls.length,4);f.finish()
});
test('12 real current 403 token invalid locks, aborts, clears and denies future navigation',async()=>{
  const f=fixture(),p=proj(A),c=chat(A,C);await f.enter(p);await f.open(p,c);
  f.expect(BASE+'/'+A+'/conversations/'+C,reply(403,{error:'Token invalid'}));await f.row('project-conversations').click();
  assert.equal(f.run('token'),null);assert(!f.visible('project-workspace'));assert(!f.visible('project-sidebar'));assert(f.visible('pairing-panel'));
  assert.equal(f.get('project-list').children.length,0);assert.equal(f.get('project-conversations').children.length,0);assert.equal(f.get('project-messages').children.length,0);
  assert(f.calls.at(-1).options.signal.aborted);await f.click('projects-nav');assert.equal(f.calls.length,4);f.finish()
});
test('13 pagehide/page restore and explicit Legacy exit discard outstanding project data',async()=>{
  const f=fixture(),p=proj(A),pending=deferred();await f.enter(p);
  f.expect(BASE+'/'+A,pending.promise);const run=f.row('project-list').click();const signal=f.calls.at(-1).options.signal;
  f.expect('/api/missions',reply(200,[]));f.click('legacy-nav');await flush();assert(signal.aborted);assert(f.visible('legacy-workspace'));assert(!f.visible('project-workspace'));
  pending.resolve(reply(200,{project:p}));await run;assert.equal(f.get('project-list').children.length,0);assert.equal(f.get('project-messages').children.length,0);
  assert(f.visible('new')&&f.visible('agent-nav')&&f.visible('settings-nav'));
  const delayed=deferred();f.expect(BASE,delayed.promise);const next=f.click('projects-nav');const second=f.calls.at(-1).options.signal;
  f.events.pagehide();assert(second.aborted);assert.equal(f.run('token'),null);delayed.resolve(reply(200,list(p)));await next;f.events.pageshow({persisted:true});
  assert(!f.visible('project-workspace'));assert.equal(f.get('project-list').children.length,0);assert(f.visible('pairing-panel'));f.finish()
});
test('14 in-flight legacy/autonomous polls cannot re-show detail, no new polling calls in project view',async()=>{
  const f=fixture(),p=proj(A),legacy=deferred(),agent=deferred();
  f.run("selected='legacy';agentSelected='agent';$('autonomous').hidden=false");
  f.get('title').textContent='previous legacy private';f.get('goal-full').textContent='previous legacy objective';
  f.get('agent-evidence').textContent='previous autonomous private';f.get('manual-prompt').value='previous private prompt';
  f.expect('/api/missions/legacy',legacy.promise);f.expect('/api/autonomous/agent',agent.promise);
  assert.equal(f.intervals.length,2);const jobs=f.intervals.map(t=>t.fn());
  await f.enter(p);projectOnly(f);assert.equal(f.run('selected'),null);assert.equal(f.run('agentSelected'),null);
  for(const id of ['title','goal-full','agent-evidence'])assert.equal(f.get(id).textContent,'');
  assert.equal(f.get('manual-prompt').value,'');
  legacy.resolve(reply(200,{title:'legacy private'}));agent.resolve(reply(200,{title:'autonomous private'}));await Promise.all(jobs);
  for(const tick of f.intervals)await tick.fn();
  assert.equal(f.calls.length,3);assert(!f.visible('detail')&&!f.visible('agent-detail'));assert(!f.get('project-workspace').textContent.includes('private'));f.finish()
});
test('15 project view blocks legacy routes, arbitrary project aliases, POST and exports before fetch',async()=>{
  const f=fixture();await f.enter(proj(A));const n=f.calls.length;
  for(const code of ["api('/api/missions')","api('/api/autonomous')","api('/api/projects',{})","api('/api/projects/"+A+"?x=1')",
    "api('/api/projects/"+A+"\\n')","api('/api/projects/%61')","api('/api/providers')","downloadFile('/export','x')"])
    await assert.rejects(f.run(code));
  assert.equal(f.calls.length,n);f.finish()
});
test('16 actual global STOP handler remains reachable with project view, no repeat or real dispatch',async()=>{
  const f=fixture();await f.enter(proj(A));projectOnly(f);
  f.expect('/api/security/emergency-stop',reply(202,{state:'STOP_REQUESTED'}),'POST');
  f.expect('/api/security/status',reply(200,{state:'STOP_REQUESTED',persistence:'PERSISTENCE_RECORDED'}));
  await f.click('emergency-stop');
  assert.match(f.get('security-state').textContent,/persistență înregistrată; terminare neconfirmată/);
  assert(f.get('emergency-stop').disabled);await f.click('emergency-stop');assert.equal(f.calls.length,3);
  assert.equal(f.calls.filter(x=>x.method==='POST').length,1);projectOnly(f);f.finish()
});
test('17 exact response byte boundary, overlimit and malformed body sanitized HOLD',async()=>{
  const p=proj(A),raw=JSON.stringify(list(p));
  for(const extra of [0,1]){
    const f=fixture(),body=raw+' '.repeat(262144-Buffer.byteLength(raw)+extra);
    f.expect(BASE,reply(200,null,body));await f.click('projects-nav');
    if(extra){hold(f);assert.match(f.get('project-read-status').textContent,/limita/)}else assert.equal(f.get('project-list').children.length,1);
    f.finish()
  }
  const f=fixture();f.expect(BASE,reply(200,null,'not JSON private'));await f.click('projects-nav');hold(f);assert(!f.get('project-read-status').textContent.includes('private'));f.finish()
});

test('18 STOP observation timeout remains uncertain, late positive read cannot normalize it',async()=>{
  const f=fixture();await f.enter(proj(A));
  const pending={state:'STOP_REQUESTED',persistence:'PERSISTENCE_UNCONFIRMED'};
  f.expect('/api/security/emergency-stop',reply(202,pending),'POST');f.expect('/api/security/status',reply(200,pending));
  await f.click('emergency-stop');
  const delayed=deferred();f.expect('/api/security/status',delayed.promise);
  function tick(ms){const item=[...f.timers].find(([,v])=>v.ms===ms);assert(item);f.timers.delete(item[0]);item[1].fn()}
  tick(500);await flush();const signal=f.calls.at(-1).options.signal;tick(5000);
  assert(signal.aborted);assert.match(f.get('security-state').textContent,/persistență și terminare neconfirmate/);
  delayed.resolve(reply(200,{state:'STOP_REQUESTED',persistence:'PERSISTENCE_RECORDED'}));await flush();
  assert.match(f.get('security-state').textContent,/persistență și terminare neconfirmate/);
  assert(f.get('emergency-stop').disabled);await f.click('emergency-stop');
  assert.equal(f.calls.filter(x=>x.method==='POST').length,1);projectOnly(f);f.finish()
});
test('19 lost STOP acknowledgement never retries POST and retains bounded observation',async()=>{
  const f=fixture();await f.enter(proj(A));
  f.expect('/api/security/emergency-stop',Promise.reject(Error('synthetic transport loss')),'POST');
  f.expect('/api/security/status',reply(200,{state:'STOP_REQUESTED',persistence:'PERSISTENCE_UNCONFIRMED'}));
  await f.click('emergency-stop');await flush();
  assert(f.get('emergency-stop').disabled);assert.match(f.get('security-state').textContent,/neconfirmate/);
  const item=[...f.timers].find(([,v])=>v.ms===5000);assert(item);f.timers.delete(item[0]);item[1].fn();
  await f.click('emergency-stop');assert.equal(f.calls.filter(x=>x.method==='POST').length,1);assert.match(f.get('security-state').textContent,/neconfirmate/);
  projectOnly(f);f.finish()
});
test('20 STOP observation is bounded to ten negative reads without a new POST',async()=>{
  const f=fixture();await f.enter(proj(A));const pending={state:'STOP_REQUESTED',persistence:'PERSISTENCE_UNCONFIRMED'};
  f.expect('/api/security/emergency-stop',reply(202,pending),'POST');
  for(let i=0;i<10;i++)f.expect('/api/security/status',reply(200,pending));
  await f.click('emergency-stop');
  for(let i=0;i<9;i++){
    const item=[...f.timers].find(([,v])=>v.ms===500);assert(item);
    f.timers.delete(item[0]);item[1].fn();await flush()
  }
  assert.equal(f.calls.filter(x=>x.path==='/api/security/status').length,10);
  assert.equal(f.calls.filter(x=>x.method==='POST').length,1);
  assert.equal(f.timers.size,0);assert.match(f.get('security-state').textContent,/neconfirmate/);
  projectOnly(f);f.finish()
});


test('21 keyboard focus stays on the exact project and conversation row through guarded asynchronous rerenders',async()=>{
  const f=fixture(),p=proj(A),q=proj(B),c=chat(A,C),d=chat(A,D);
  await f.enter(p,q);
  const pending=deferred(),first=f.row('project-list',0);
  first.focus();assert.ok(f.active()===first,"unexpected keyboard focus");
  f.expect(BASE+'/'+A,pending.promise);f.expect(BASE+'/'+A+'/conversations',reply(200,convos(c,d)));
  const opening=first.click();
  assert.notEqual(f.row('project-list',0),first);assert.ok(f.active()===f.row('project-list',0),"unexpected keyboard focus");
  assert.equal(f.active().getAttribute('aria-current'),null,'loading is not a verified selection');
  pending.resolve(reply(200,{project:p}));await opening;
  assert.ok(f.active()===f.row('project-list',0),"unexpected keyboard focus");assert.equal(f.active().getAttribute('aria-current'),'true');
  const chatPending=deferred(),chatFirst=f.row('project-conversations',1);
  chatFirst.focus();f.expect(BASE+'/'+A+'/conversations/'+D,chatPending.promise);
  const chatOpening=chatFirst.click();
  assert.notEqual(f.row('project-conversations',1),chatFirst);assert.ok(f.active()===f.row('project-conversations',1),"unexpected keyboard focus");
  assert.equal(f.active().getAttribute('aria-current'),null);
  chatPending.resolve(reply(200,details(d,'second conversation')));await chatOpening;
  assert.ok(f.active()===f.row('project-conversations',1),"unexpected keyboard focus");assert.equal(f.active().getAttribute('aria-current'),'true');
  assert.equal(f.row('project-conversations',0).getAttribute('aria-current'),null);f.finish()
});
test('22 navigation never steals moved focus or restores detached focus after HOLD or session clear',async()=>{
  const f=fixture(),p=proj(A),c=chat(A,C),pending=deferred();await f.enter(p);
  const first=f.row('project-list');first.focus();f.expect(BASE+'/'+A,pending.promise);f.expect(BASE+'/'+A+'/conversations',reply(200,convos(c)));
  const opening=first.click();f.get('emergency-stop').focus();pending.resolve(reply(200,{project:p}));await opening;
  assert.ok(f.active()===f.get('emergency-stop'),"unexpected keyboard focus");
  const row=f.row('project-conversations');row.focus();f.expect(BASE+'/'+A+'/conversations/'+C,reply(404,{error:'NOT_FOUND'}));await row.click();
  hold(f);assert.ok(f.active()===f.body,"unexpected keyboard focus");
  f.expect(BASE,reply(200,list(p)));await f.click('project-refresh');const again=f.row('project-list');again.focus();const late=deferred();f.expect(BASE+'/'+A,late.promise);const out=again.click();
  f.run('projectSessionClear()');assert.ok(f.active()===f.body,"unexpected keyboard focus");
  late.resolve(reply(200,{project:p}));await out;assert.ok(f.active()===f.body,"unexpected keyboard focus");assert(!f.visible('project-workspace'));f.finish()
});

test('23 exact identity survives focus movement within the rail; explicit STOP is not refocused into navigation',async()=>{
  const f=fixture(),p=proj(A,'Same title'),q=proj(B,'Same title'),pending=deferred();await f.enter(p,q);
  const first=f.row('project-list',0);first.focus();f.expect(BASE+'/'+A,pending.promise);f.expect(BASE+'/'+A+'/conversations',reply(200,convos()));
  const opening=first.click();f.row('project-list',1).focus();pending.resolve(reply(200,{project:p}));await opening;
  assert.ok(f.active()===f.row('project-list',1),'focus follows exact row, not duplicate title or selected project');
  assert.equal(f.row('project-list',0).getAttribute('aria-current'),'true');assert.equal(f.active().getAttribute('aria-current'),null);
  const late=deferred(),second=f.row('project-list',1);f.expect(BASE+'/'+B,late.promise);const switchRun=second.click();
  f.get('emergency-stop').focus();
  f.expect('/api/security/emergency-stop',reply(202,{state:'STOP_REQUESTED'}),'POST');
  f.expect('/api/security/status',reply(200,{state:'STOP_REQUESTED',persistence:'PERSISTENCE_RECORDED'}));
  await f.click('emergency-stop');assert(f.get('emergency-stop').disabled);
  f.expect(BASE+'/'+B+'/conversations',reply(200,convos()));late.resolve(reply(200,{project:q}));await switchRun;
  assert.ok(f.active()===f.get('emergency-stop'),'read-only response must not steal STOP focus');
  assert.equal(f.calls.filter(x=>x.method==='POST').length,1);f.finish()
});

test('24 reselecting the already active Projects tab preserves named conversation and does not reload implicitly',async()=>{
  const f=fixture(),p=proj(A,'Atlas'),c=chat(A,C,'Plan');await f.enter(p);await f.open(p,c);await f.openChat(c,'saved history');
  const calls=f.calls.length,generation=f.run('projectGeneration'),previous=f.get('project-read-status').textContent;
  const project=f.row('project-list'),conversation=f.row('project-conversations');
  await f.click('projects-nav');
  assert.equal(f.calls.length,calls,'active workspace tab must not issue an implicit inventory GET');
  assert.equal(f.run('projectGeneration'),generation);assert.equal(f.get('project-heading').textContent,p.name);
  assert.equal(f.get('project-conversation-heading').textContent,c.name);assert.equal(f.get('project-messages').textContent,'Mesaj 1saved history');
  assert.equal(f.get('project-read-status').textContent,previous);assert.ok(f.row('project-list')===project&&f.row('project-conversations')===conversation);
  assert.equal(conversation.getAttribute('aria-current'),'true');projectOnly(f);
  // The explicitly labeled manual reload remains the only way to clear and refresh.
  f.expect(BASE,reply(200,list(p)));await f.click('project-refresh');assert.equal(f.calls.length,calls+1);
  assert.equal(f.get('project-conversation-heading').textContent,'Alege o conversație');assert.equal(f.get('project-messages').textContent,'');f.finish()
});
test('25 repeat active-tab click during initial loading never aborts or duplicates the pending read',async()=>{
  const f=fixture(),p=proj(A),pending=deferred();f.expect(BASE,pending.promise);const first=f.click('projects-nav');
  const signal=f.calls[0].options.signal,generation=f.run('projectGeneration');
  await f.click('projects-nav');assert.equal(f.calls.length,1,'active tab must not duplicate pending GET');
  assert.equal(signal.aborted,false);assert.equal(f.run('projectGeneration'),generation);assert.match(f.get('project-read-status').textContent,/încarcă/);
  pending.resolve(reply(200,list(p)));await first;assert.equal(f.get('project-list').children.length,1);f.finish()
});

test('26 active Projects tab retains a current HOLD message; retry is explicit through Reîncarcă',async()=>{
  const f=fixture(),p=proj(A);f.expect(BASE,reply(403,{error:'HOLD_DENIED'}));await f.click('projects-nav');hold(f);
  const previous=f.get('project-read-status').textContent,generation=f.run('projectGeneration');
  await f.click('projects-nav');assert.equal(f.calls.length,1);assert.equal(f.get('project-read-status').textContent,previous);
  assert.equal(f.run('projectGeneration'),generation);assert.equal(f.run('token'),TOKEN);
  f.expect(BASE,reply(200,list(p)));await f.click('project-refresh');assert.equal(f.calls.length,2);
  assert.equal(f.row('project-list').textContent,p.name+'VERIFIED');assert.match(f.get('project-read-status').textContent,/Alege un proiect/);f.finish()
});
