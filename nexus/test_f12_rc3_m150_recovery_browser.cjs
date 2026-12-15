const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const test=require('node:test');
const content=fs.readFileSync(path.join(__dirname,'browser_bridge','content.js'),'utf8');
const background=fs.readFileSync(path.join(__dirname,'browser_bridge','background.js'),'utf8');
const ORIGIN='https://chatgpt.com/c/original';
const ATTEMPT='M-TEST-ATT-1';
function node(role,text,id,links=[]) {
  return {innerText:text,textContent:text,hidden:false,disabled:false,
    getClientRects:()=>[{}],getAttribute:k=>({'data-message-author-role':role,'data-message-id':id})[k]||'',
    querySelector:()=>null,querySelectorAll:s=>s==='a, button'?links:[],matches:()=>false,closest:()=>null};
}
function link(href,name) {
  return {tagName:'A',innerText:'Download '+name,textContent:'Download '+name,
    getAttribute:k=>({href,download:name})[k]||'',hasAttribute:k=>k==='download'};
}
function fixture(href='blob:https://chatgpt.com/original-file') {
  const first=node('user','Fixture prompt [NEXUS delivery: '+ATTEMPT+']','u1');
  const answer=node('assistant','Download result.zip','a1',[link(href,'result.zip')]);
  const later=node('user','Unrelated prompt','u2');
  const unrelated=node('assistant','Download unrelated.zip','a2',[link('blob:https://chatgpt.com/unrelated','unrelated.zip')]);
  const messages=[first,answer,later,unrelated];
  const copy=node('','Copy','');
  for(const a of [answer,unrelated]) a.closest=s=>s.includes('article')?{querySelectorAll:sel=>sel.includes('copy-turn')?[copy]:[]}:null;
  const document={querySelectorAll:s=>s.includes('data-message-author-role')?
    (s.includes('assistant')?messages:messages.filter(n=>n.getAttribute('data-message-author-role')==='user')):[],
    querySelector:()=>null};
  const calls=[];
  const ctx={document,location:{href:ORIGIN,pathname:'/c/original'},AbortSignal:{timeout:()=>undefined},
    crypto:{subtle:{digest:async()=>new Uint8Array(32).buffer}},btoa:s=>s==='abc'?'YWJj':'fixture',
    fetch:async(url,options)=>{
      calls.push({url,options});
      if(url===href) return {ok:true,headers:{get:()=> 'application/zip'},arrayBuffer:async()=>new Uint8Array([97,98,99]).buffer};
      if(url.endsWith('/api/artifact/ingest')) return {json:async()=>({ok:true,artifact_id:'ART-fixture'})};
      throw Error('Unexpected fixture fetch');
    }};
  const hooked=content.replace('  setTimeout(createBar, 1500);','  globalThis.hooks={historicalTurn,historicalEvidence,captureAssistantArtifacts};');
  assert.notEqual(hooked,content);
  vm.runInNewContext(hooked,ctx);
  return {...ctx.hooks,messages,first,answer,calls};
}
test('exact original assistant and actual file adapter, not latest unrelated turn',async()=>{
  const e=fixture();
  const turn=e.historicalEvidence('Fixture prompt',ATTEMPT);
  assert.equal(turn.reply,e.answer);
  assert.equal(turn.filesPending,true);
  const a=await e.captureAssistantArtifacts('M-TEST','ARHITECT_II',{},'a1',ATTEMPT,{prompt:'Fixture prompt'});
  assert.equal(a.failedErrors.length,0);
  assert.equal(a.uploaded[0],'ART-fixture');
  assert.equal(e.calls.length,2);
  assert.equal(e.calls[0].url,'blob:https://chatgpt.com/original-file');
  const payload=JSON.parse(e.calls[1].options.body);
  assert.equal(payload.historical,true);
  assert.equal(payload.msg_id,'a1');
  assert.equal(payload.attempt_id,ATTEMPT);
  assert.equal(payload.content_b64,'YWJj');
});
test('duplicate original prompt is not a recoverable turn',()=>{
  const e=fixture();
  e.messages.push(e.first,node('assistant','Different answer','a3'));
  assert.equal(e.historicalTurn('Fixture prompt',ATTEMPT),null);
});
test('untrusted artifact URL is partial and never fetched',async()=>{
  const e=fixture('https://example.invalid/result.zip');
  const a=await e.captureAssistantArtifacts('M-TEST','ARHITECT_II',{},'a1',ATTEMPT,{prompt:'Fixture prompt'});
  assert.equal(a.uploaded.length,0);
  assert.equal(a.failedErrors.length>0,true);
  assert.equal(e.calls.length,0);
});
test('already verified exact-turn file is not downloaded twice',async()=>{
  const e=fixture();
  const a=await e.captureAssistantArtifacts('M-TEST','ARHITECT_II',{},'a1',ATTEMPT,
    {prompt:'Fixture prompt',verifiedFiles:[{id:'ART-existing',name:'result.zip'}]});
  assert.equal(a.uploaded[0],'ART-existing');
  assert.equal(a.failedErrors.length,0);
  assert.equal(e.calls.length,0);
});
test('original project tab opens once in background, other project excluded',async()=>{
  const p='https://chatgpt.com/g/g-p-'+'a'.repeat(32)+'-nazera/c/';
  const other='https://chatgpt.com/g/g-p-'+'b'.repeat(32)+'-nazera/c/other';
  const current={id:1,windowId:2,url:p+'current'};
  const created=[],storage={};
  let handler;
  const chrome={runtime:{onMessage:{addListener:fn=>{handler=fn;}}},
    tabs:{get:async()=>current,query:async()=>[current],create:async x=>{created.push(x);return {id:3};}},
    storage:{session:{get:async k=>({[k]:storage[k]}),set:async v=>Object.assign(storage,v)}}};
  vm.runInNewContext(background,{chrome,Date});
  const send=()=>new Promise(resolve=>handler({type:'NEXUS_RECOVERY_ORIGINS',urls:[other,p+'old']},{tab:current,frameId:0},resolve));
  assert.equal((await send()).opened,true);
  assert.equal((await send()).opened,false);
  assert.equal(created.length,1);
  assert.equal(created[0].url,p+'old');
  assert.equal(created[0].active,false);
});
