// Fake Chrome MV3 only. No browser, profile, network or message transmission.
const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const path = require("node:path");
const source = fs.readFileSync(path.join(__dirname, "browser_bridge/background.js"), "utf8");
const root = "https://chatgpt.com/g/g-p-"+"a".repeat(32)+"-nazera";
const project = root + "/project", old = root + "/c/test-old", target = root + "/c/test-new";
const open = {type:"NEXUS_ROTATION_OPEN", rotation_id:"ROT-"+"c".repeat(32), role:"WORKER_GPT_I",
              old_url: old + "/?a=b#ref", project_url:project};
const context = {type:"NEXUS_ROTATION_CONTEXT"};
const finish = {type:"NEXUS_ROTATION_FINISH",rotation_id:open.rotation_id,binding:open.rotation_id};
const arm = nonce=>({type:"NEXUS_ROTATION_ARM",rotation_id:open.rotation_id,binding:open.rotation_id,nonce});

function browser() {
  let handler, state = {}, durable = {};
  const actions = [];
  const tabs = {1:{id:1,url:old,windowId:5,active:true},2:{id:2,url:project,windowId:5}};
  const chrome = {
    runtime:{onMessage:{addListener:fn=>{handler=fn;}}},
    storage:{session:{get:async()=>structuredClone(state),set:async values=>{state=structuredClone(values);}},
      local:{get:async()=>structuredClone(durable),set:async values=>{durable=structuredClone(values);actions.push("stored");}}},
    tabs:{
      get:async id=>{if(!tabs[id]) throw Error("missing tab");return {...tabs[id]};},
      query:async()=>Object.values(tabs).map(x=>({...x})),
      create:async options=>{
        if (options.active!==false || options.url!=="about:blank" || options.windowId!==5) throw Error();
        actions.push("create");const id=Object.keys(tabs).length+1;
        return tabs[id]={id,...options};
      },
      update:async(id,options)=>{
        const record = Object.values(durable)[0].find(r=>r.tab_id===id);
        if (!record || record.state!=="bound" || id<3 || Object.keys(options).join()!=="url") throw Error();
        actions.push("navigate");Object.assign(tabs[id],options);
      }
    }
  };
  function restart(browser=false){if(browser) state={};vm.runInNewContext(source,{chrome,URL});}
  restart();
  async function send(msg,id=1,overrides={}){
    const value=await new Promise(resolve=>{
      assert.equal(handler(msg,{tab:{...tabs[id]},frameId:0,...overrides},resolve),true);
    });
    return structuredClone(value);
  }
  return {send,actions,tabs,chrome,restart};
}

test("single new background tab, bound before navigation, survives service worker restarts", async()=>{
  const b=browser();
  const replies=await Promise.all([b.send(open),b.send(open)]);
  assert.deepEqual(replies,[{ok:true,tab_id:3,duplicate:false},{ok:true,tab_id:3,duplicate:true}]);
  assert.deepEqual(b.actions,["stored","create","stored","navigate","stored"]);
  assert.equal(b.tabs[3].url,project);
  assert.equal(b.tabs[1].url,old);
  assert.equal(b.tabs[1].active,true);
  b.restart();
  assert.equal((await b.send(context,2)).rotation,null);
  const expected={rotation_id:open.rotation_id,old_url:old,project_url:project,role:open.role,binding:open.rotation_id};
  assert.deepEqual((await b.send(context,3)).rotation,expected);
  assert.equal((await b.send(finish,3)).ok,false);
  b.tabs[3].url=target+"?demo=1";
  assert.deepEqual((await b.send(context,3)).rotation,expected);
  b.restart();
  assert.equal((await b.send({...finish,rotation_id:"other"},3)).ok,false);
  assert.equal((await b.send(finish,3)).ok,true);
  assert.equal((await b.send(context,3)).rotation,null);
  b.restart();
  assert.equal((await b.send(open)).duplicate,true);
  assert.equal((await b.send({...open,rotation_id:"ROT-"+"f".repeat(32)})).ok,false);
  assert.equal(b.actions.filter(a=>a==="create").length,1);
});

test("rejects other projects, stale tabs, frames and invalid role/rotation metadata",async()=>{
  const b=browser();
  for(const delta of [{rotation_id:"ROT-invalid"},{role:"a/b"},{role:"NEMOTRON"},{role:["ROLE"]},{old_url:target},
      {project_url:project.replace("nazera","other")},{project_url:project.replace("chatgpt.com","example.org")}]){
    assert.equal((await b.send({...open,...delta})).ok,false);
  }
  assert.equal((await b.send(open,1,{frameId:1})).ok,false);
  assert.equal((await b.send(open,2)).ok,false);
  b.tabs[1].pendingUrl=target;
  assert.equal((await b.send(open)).ok,false);
  assert.deepEqual(b.actions,[]);
});

test("no context for a redirected or replaced destination", async()=>{
  const b=browser();
  await b.send(open);
  for (const url of [target, old, target.replace("nazera","other"), "https://chatgpt.com/c/elsewhere"]){
    b.tabs[3].url=url;
    assert.equal((await b.send(context,3)).ok,false);
  }
  b.tabs[3].url=project;
  assert.ok((await b.send(context,3)).rotation);
  b.tabs[3].url=target;
  assert.ok((await b.send(context,3)).rotation);
  b.tabs[3].url=root+"/c/some-other";
  assert.equal((await b.send(context,3)).ok,false);
  assert.equal((await b.send(finish,3)).ok,false);
});

test("ambiguous create cannot be replayed and an unrelated tab is never navigated",async()=>{
  const b=browser();
  b.chrome.tabs.create=async()=>{b.actions.push("create");throw Error();};
  assert.equal((await b.send(open)).ok,false);
  b.restart();
  assert.equal((await b.send(open)).ok,false);
  assert.deepEqual(b.actions,["stored","create"]);
  const c=browser();
  c.chrome.tabs.update=async()=>{throw Error();};
  assert.equal((await c.send(open)).ok,false);
  c.restart();
  c.tabs[3].url="https://chatgpt.com/c/unrelated";
  assert.equal((await c.send(open)).ok,false);
  assert.equal(c.tabs[3].url,"https://chatgpt.com/c/unrelated");
  assert.deepEqual(c.actions,["stored","create","stored"]);
});

test("durable pre-click fence, exact disarm, and restart without replay",async()=>{
  const b=browser(); await b.send(open); await b.send(context,3);
  assert.equal((await b.send(arm("first"),3)).granted,true);
  b.restart();
  assert.equal((await b.send(context,3)).send_state,"attempted");
  assert.equal((await b.send(arm("second"),3)).granted,false);
  await b.send({...arm("wrong"),type:"NEXUS_ROTATION_DISARM"},3);
  assert.equal((await b.send(context,3)).send_state,"attempted");
  await b.send({...arm("first"),type:"NEXUS_ROTATION_DISARM"},3);
  assert.equal((await b.send(context,3)).send_state,"prepared");
  assert.equal((await b.send(arm("next"),3)).granted,true);
  delete b.tabs[2]; // one positively identified restored landing
  b.restart(true);
  assert.equal((await b.send(context,3)).rotation,null);
  assert.equal((await b.send({...context,resume_token:open.rotation_id},3)).send_state,"attempted");
  assert.equal((await b.send(arm("third"),3)).granted,false);
  b.tabs[3].url=target;
  assert.equal((await b.send(context,3)).rotation.binding,open.rotation_id);
  b.restart(true);
  assert.equal((await b.send({...context,resume_token:open.rotation_id},3)).rotation.binding,open.rotation_id);
  assert.equal((await b.send(finish,3)).ok,true);
  assert.equal(b.actions.filter(x=>x==="create").length,1);
});

test("browser restart before click restores only unique matching tab token",async()=>{
  const b=browser(); await b.send(open); await b.send(context,3);
  b.restart(true);
  assert.equal((await b.send({...context,resume_token:open.rotation_id},3)).ok,false);
  delete b.tabs[2];
  assert.equal((await b.send({...context,resume_token:"wrong"},3)).rotation,null);
  assert.equal((await b.send({...context,resume_token:open.rotation_id},3)).send_state,"prepared");
  assert.equal((await b.send(arm("first"),3)).granted,true);
  assert.equal(b.actions.filter(x=>x==="create").length,1);
});
