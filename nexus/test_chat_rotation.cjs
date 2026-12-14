const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const source = fs.readFileSync(require('node:path').join(__dirname,'browser_bridge','content.js'),'utf8');
const lib = source.slice(source.indexOf('  function rotationURL()'),source.indexOf('  function createBar()'));
const base='/g/g-p-'+'a'.repeat(32)+'-nazera', origin='https://chatgpt.com';
const record={role:'WORKER_GPT_I',rotation_id:'ROT-'+'1'.repeat(32),old_url:origin+base+'/c/old',project_url:origin+base+'/project'};
const prompt='WORKER_GPT_I\nNAZERA', ack='NEXUS READY WORKER_GPT_I '+record.rotation_id;
function fixture(){
  const s={path:base+'/c/old',attached:false,limited:true,turns:[],busy:false,now:0,draft:'',calls:[],messages:[],clicked:0,done:[],issued:false};
  const ctx={location:{origin,get pathname(){return s.path}},BRIDGE_VERSION:'0.9.22.4',
    isConversationLimitReached:()=>s.limited,screenBusy:()=>s.busy,findComposer:()=>({closest:()=>null}),
    performance:{now:()=>s.now},enabled:()=>true,visible:()=>true,composerText:()=>s.draft,
    normalizePrompt:x=>String(x||'').trim().replace(/\s+/g,' '),allMessages:()=>s.turns,messageRole:n=>n.role,
    messageId:n=>n.id,extractMessageText:n=>n.text,completionEvidence:()=>({active:false,complete:true,stableMs:3000}),
    sleep:async()=>{},setComposerText:text=>{s.draft=text;return true},
    clickSendButton:async(text,cb,guard)=>{if(!guard())return false;s.clicked++;return true;},
    chrome:{runtime:{sendMessage:async msg=>{
      s.messages.push(msg.type); return {ok:true,rotation:s.attached?record:null};
    }}},
    apiJson:async(url,opts)=>{
      const data=JSON.parse(opts.body); s.calls.push([url,data]);
      let granted=false;if(url.endsWith('rotation_intent')){granted=!s.issued;s.issued=true;}
      return {ok:true,rotation:record,prompt,ack,sent:s.issued,granted};
    }};
  vm.runInNewContext(lib,ctx);
  s.make=()=>ctx.projectTransfer(()=>{},r=>s.done.push(r));
  s.land=()=>{s.path=base+'/project';s.limited=false;};
  s.answer=()=>{s.path=base+'/c/new';s.draft='';s.turns=[{role:'user',text:prompt,id:'u1'},{role:'assistant',text:ack,id:'a1'}]};
  return s;
}
test('automatic NAZERA handover sends once, observes the exact stable reply and registers only its URL',async()=>{
  const s=fixture(),t=s.make();
  await t.open(record.role);await t.open(record.role);
  assert.deepEqual(s.messages,['NEXUS_ROTATION_OPEN']);
  s.land();s.attached=true;await t.resume();await t.resume();
  assert.equal(s.clicked,1);
  s.answer();await t.resume();s.now+=2900;await t.resume();
  assert.equal(s.done.length,0);s.now+=110;await t.resume();
  assert.deepEqual(s.done,[record.role]);
  const finish=s.calls.filter(([url])=>url.endsWith('rotate_new'));
  assert.equal(finish.length,1);assert.equal(finish[0][1].new_url,origin+base+'/c/new');
  assert.equal(finish[0][1].msg_id,'a1');
  assert.equal(s.messages.at(-1),'NEXUS_ROTATION_FINISH');
});
test('unassigned project, drafts, busy state, old conversation and ambiguous acknowledgements are inert',async()=>{
  const s=fixture();s.land();assert.equal(await s.make().resume(),false);
  s.attached=true;const t=s.make();
  s.draft='operator';await t.resume();assert.equal(s.draft,'operator');
  s.draft='';s.busy=true;await t.resume();s.busy=false;
  s.turns=[{}];await t.resume();assert.equal(s.clicked,0);
  s.answer();s.path=base+'/c/old';await t.resume();s.now+=5000;await t.resume();
  s.answer();s.turns[1].text='NEXUS READY someone else';await t.resume();s.now+=5000;await t.resume();
  s.answer();s.turns.push(s.turns[1]);await t.resume();s.now+=5000;await t.resume();
  assert.equal(s.done.length,0);assert.equal(s.clicked,0);
});
test('reloading after a saved intent cannot send a second initialization',async()=>{
  const s=fixture();s.attached=true;s.land();s.issued=true;
  await s.make().resume();await s.make().resume();
  assert.equal(s.clicked,0);
});
