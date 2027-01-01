// NZ147: exercise exact UI session functions and pairing handler in an inert Node VM.
'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const src=fs.readFileSync('static/ui.js','utf8');
// The historical tail-to-EOF slice now crosses private fixture controllers.
// Bound the actual ordinary transport and pairing lifecycle by their current
// source seams; do not execute unrelated presentation modules in this VM.
function exactSlice(start,end){
  const first=src.indexOf(start),last=src.indexOf(end,first+start.length);
  if(first<0||last<=first)throw Error('Missing exact UI fixture seam: '+start);
  return src.slice(first,last)
}
const parts=[
  exactSlice('async function downloadFile','function err('),
  exactSlice('// Pairing is the sole unauthenticated UI request','// NZ503 private candidate surface')
];
const nodes=new Map();
const node=id=>{if(!nodes.has(id))nodes.set(id,{value:'',hidden:false,inert:true,disabled:false});return nodes.get(id)};
const workspace=[node('aside'),node('main')], events={},calls=[],replies=[];
let init=0,stops=0,cancels=0;
const ctx={
  $:node,document:{documentElement:{dataset:{}},querySelectorAll:()=>workspace},
  // Ordinary paired view: selected fixtures have their own whole-HTML tests.
  selectedOfflineRestricted:()=>false,projectHandoffPresented:false,projectCreateLockWarning:false,
  window:{addEventListener:(k,fn)=>events[k]=fn},
  fetch:async(path,options)=>{calls.push({path,options});const r=replies.shift();if(!r)throw Error('unexpected mock request');if(r instanceof Error)throw r;return r},
  refreshProviders:async()=>{init++},refreshMissions:async()=>{init++},
  observeStop:()=>{stops++},cancelObservation:()=>{cancels++},err:()=>{}
};
vm.createContext(ctx);
vm.runInContext('let token=null,pairingBusy=false,pairingInvalid=false;'+parts.join('\n'),ctx);
const state=()=>vm.runInContext('token',ctx);
const reply=(status,json)=>({status,ok:status>=200&&status<300,json:async()=>json});
async function submit(code){node('pairing-code').value=code;await node('pairing-form').onsubmit({preventDefault(){}})}
(async()=>{
  await assert.rejects(vm.runInContext("api('/api/security/status')",ctx),/LOCKED/);
  assert.equal(calls.length,0);
  replies.push(new Error('lost'));await submit('A'.repeat(22));
  assert.equal(calls.length,1);assert.equal(state(),null);assert.equal(node('pairing-code').value,'');
  replies.push(reply(200,{token:'C'.repeat(43)}));await submit('B'.repeat(22));
  assert.equal(state(),'C'.repeat(43));assert.equal(init,2);assert.equal(stops,1);
  assert.equal(calls[1].path,'/api/security/pair');
  assert.equal(calls[1].options.credentials,'omit');
  assert.deepEqual(JSON.parse(calls[1].options.body),{code:'B'.repeat(22)});
  assert.equal(workspace.every(n=>!n.hidden&&!n.inert),true);
  assert(calls.every(c=>c.options.redirect==='error'));
  for(const [request,method] of [
    ["api('/api/security/status')",'GET'],
    ["api('/api/security/emergency-stop',{})",'POST'],
    ["downloadFile('/export')",'GET']
  ]){
    const before=calls.length;
    replies.push(new Error('redirect blocked'));
    await assert.rejects(vm.runInContext(request,ctx),/redirect blocked/);
    assert.equal(calls.length,before+1);
    const {options}=calls.at(-1);
    assert.equal(options.method||'GET',method);
    assert.equal(options.redirect,'error');
    assert.equal(options.headers['X-Studio-Token'],'C'.repeat(43));
    assert.equal(state(),'C'.repeat(43));
  }
  let resolveStop;
  replies.push(new Promise(resolve=>{resolveStop=resolve}));
  const stale=vm.runInContext("api('/api/security/emergency-stop',{})",ctx);
  const sent=calls.length;
  vm.runInContext("token='D'.repeat(43)",ctx);
  resolveStop(reply(403,{}));
  await assert.rejects(stale,/\u00eenchis\u0103/);
  assert.equal(state(),'D'.repeat(43));assert.equal(calls.length,sent);
  replies.push(reply(403,{error:'Token invalid'}));
  await assert.rejects(vm.runInContext("api('/api/security/status')",ctx),/invalid/);
  assert.equal(state(),null);assert.equal(workspace.every(n=>n.hidden&&n.inert),true);
  const count=calls.length;
  await assert.rejects(vm.runInContext("api('/api/security/emergency-stop',{})",ctx),/LOCKED/);
  await submit('B'.repeat(22));assert.equal(calls.length,count);assert.equal(cancels,1);
  events.pagehide();events.pageshow({persisted:true});assert.equal(state(),null);
  assert(!src.includes('localStorage')&&!src.includes('sessionStorage')&&!src.includes('document.cookie'));
  // Exact existing non-credential clipboard actions; no new use for pairing.
  assert.deepEqual(src.split('\n').filter(line=>line.includes('navigator.clipboard')),
    ["$('copy-prompt').onclick=async()=>{try{await navigator.clipboard.writeText($('manual-prompt').value)}catch(e){$('manual-prompt').select();err(Error('Copiază cu Ctrl+C.'))}};","$('benchmark-copy').onclick=()=>navigator.clipboard.writeText($('benchmark-result').textContent).catch(()=>err(Error('Selectează textul și copiază manual.')));","$('il-provider').onchange=ilModels;$('il-model').oninput=ilQuota;$('il-test').onchange=ilPrompt;$('il-copy').onclick=()=>navigator.clipboard.writeText($('il-prompt').textContent).catch(()=>err(Error('Copiază textul manual.')));"]);
  assert(parts.every(part=>!part.includes('navigator.clipboard')));
  assert(src.includes("if(!token||polling||!selected)return")&&src.includes("if(!token||agentPolling"));
  console.log('UI mock PASS: 1 body, locked/no egress, lost response, pairing, rotation denial, reload, no STOP replay');
})().catch(e=>{console.error(e);process.exitCode=1});
