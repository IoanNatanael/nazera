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
  const actions = [], authority={allowed:true,calls:[],holdAt:0};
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
        if(!record || id<3)throw Error();
        if(Object.keys(options).join()==="active" && options.active===true)actions.push("focus");
        else if(record.state==="bound" && Object.keys(options).join()==="url")actions.push("navigate");
        else throw Error();
        Object.assign(tabs[id],options);
      }
    }
  };
  async function fetch(url,options){
    assert.equal(url,"http://127.0.0.1:8765/api/chat/rotation_context");
    const p=JSON.parse(options.body);authority.calls.push(p);
    assert.equal(p.rotation_id,open.rotation_id);
    assert.equal(p.binding,open.rotation_id);assert.equal(p.old_url,old);
    assert.equal(p.project_url,project);assert.equal(p.role,open.role);assert.equal(p.protocol,2);
    assert.equal(p.page_url,p.stage==="open_authority"?old:project);
    if(authority.calls.length===authority.holdAt){
      authority.waiting=true;
      await new Promise(resolve=>{authority.release=resolve;});
    }
    if(authority.error)throw Error("fixture offline");
    return {ok:true,json:async()=>({ok:true,allowed:authority.allowed,done:false,sent:false,legacy:false})};
  }
  function restart(browser=false){if(browser) state={};vm.runInNewContext(source,{chrome,URL,fetch,AbortController,setTimeout,clearTimeout});}
  restart();
  async function send(msg,id=1,overrides={}){
    const value=await new Promise(resolve=>{
      assert.equal(handler(msg,{tab:{...tabs[id]},frameId:0,...overrides},resolve),true);
    });
    return structuredClone(value);
  }
  return {send,actions,tabs,chrome,restart,authority};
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

async function waitAuthority(a){
  for(let i=0;i<1000;i++){if(a.waiting)return;await Promise.resolve();}
  throw Error("fixture did not reach suspended authority RPC");
}

test("F02: revocation during open and after durable reservation prevents create and allows exact retry",async()=>{
  for(const holdAt of [1,2]){
    const b=browser();b.authority.holdAt=holdAt;
    const run=b.send(open);await waitAuthority(b.authority);
    b.authority.allowed=false;b.authority.release();
    assert.equal((await run).ok,false);
    assert.equal(b.actions.filter(x=>x==="create").length,0);
    b.restart();b.authority.allowed=true;
    assert.equal((await b.send(open)).ok,true);
    assert.equal(b.actions.filter(x=>x==="create").length,1);
    assert.equal(b.tabs[3].url,project);
  }
});

test("F02: STOP after create before navigation retains exact bound blank tab",async()=>{
  const b=browser();b.authority.holdAt=3;
  const run=b.send(open);await waitAuthority(b.authority);
  b.authority.allowed=false;b.authority.release();
  assert.equal((await run).ok,false);
  assert.equal(b.tabs[3].url,"about:blank");
  assert.equal(b.actions.filter(x=>x==="navigate").length,0);
  b.restart();b.authority.allowed=true;
  assert.equal((await b.send(open)).ok,true);
  assert.equal(b.tabs[3].url,project);
  assert.equal(b.actions.filter(x=>x==="create").length,1);
});

test("F02: focus rechecks authority after storage and can resume proven no-focus",async()=>{
  const b=browser();await b.send(open);await b.send(context,3);
  const focus={type:"NEXUS_ROTATION_ACTIVATE",rotation_id:open.rotation_id,binding:open.rotation_id};
  b.authority.holdAt=b.authority.calls.length+2;
  const run=b.send(focus,3);await waitAuthority(b.authority);
  b.authority.allowed=false;b.authority.release();
  assert.equal((await run).granted,false);
  assert.equal(b.actions.filter(x=>x==="focus").length,0);
  b.restart();b.authority.allowed=true;
  assert.equal((await b.send(focus,3)).granted,true);
  assert.equal((await b.send(focus,3)).granted,false);
  assert.equal(b.actions.filter(x=>x==="focus").length,1);
});

test("F02: unavailable authority creates no new tab",async()=>{
  const b=browser();b.authority.error=true;
  assert.equal((await b.send(open)).ok,false);
  assert.equal(b.actions.filter(x=>x==="create").length,0);
});


// F03: the server's allowed reply says nothing about a tab changed during
// that RPC. Exercise the exact final wait with authority still granted.
const changedTab=[
  (b,id)=>{b.tabs[id].url=root+"/c/operator";},
  (b,id)=>{b.tabs[id].pendingUrl=root+"/c/operator";},
  (b,id)=>{b.tabs[id].windowId=9;},
  (b,id)=>{delete b.tabs[id];}
];

test("F03: source identity after authority gates create and releases only unused reservation",async()=>{
  for(const change of changedTab){
    const b=browser();b.authority.holdAt=2;
    const run=b.send(open);await waitAuthority(b.authority);
    const original={...b.tabs[1]};
    change(b,1);b.authority.release();
    const result=await run;
    assert.equal(b.actions.filter(x=>x==="create").length,0);
    assert.equal(result.ok,false);
    // Restore exact source solely in fixture. Proven no-create can retry.
    b.tabs[1]=original;b.restart();
    assert.equal((await b.send(open)).ok,true);
    assert.equal(b.actions.filter(x=>x==="create").length,1);
    assert.equal(b.tabs[3].url,project);
  }
});

test("F03: bound target identity after authority gates navigation without overwriting or duplicate create",async()=>{
  for(const change of changedTab){
    const b=browser();b.authority.holdAt=3;
    const run=b.send(open);await waitAuthority(b.authority);
    const original={...b.tabs[3]};
    change(b,3);
    const changed=b.tabs[3]&&{...b.tabs[3]};
    b.authority.release();const result=await run;
    assert.equal(b.actions.filter(x=>x==="navigate").length,0);
    assert.equal(result.ok,false);
    assert.deepEqual(b.tabs[3],changed);
    assert.equal(b.actions.filter(x=>x==="create").length,1);
    // No overwrite, even on retry with same changed destination.
    b.restart();assert.equal((await b.send(open)).ok,false);
    assert.equal(b.actions.filter(x=>x==="create").length,1);
    assert.equal(b.actions.filter(x=>x==="navigate").length,0);
    if(b.tabs[3]){
      b.tabs[3]=original;
      assert.equal((await b.send(open)).ok,true);
      assert.equal(b.actions.filter(x=>x==="create").length,1);
      assert.equal(b.tabs[3].url,project);
    }
  }
});

test("F03: target identity after authority gates focus and clears only unused focus flag",async()=>{
  for(const change of changedTab){
    const b=browser();await b.send(open);await b.send(context,3);
    const focus={type:"NEXUS_ROTATION_ACTIVATE",rotation_id:open.rotation_id,binding:open.rotation_id};
    b.authority.holdAt=b.authority.calls.length+2;
    const run=b.send(focus,3);await waitAuthority(b.authority);
    const original={...b.tabs[3]};
    change(b,3);b.authority.release();const result=await run;
    assert.equal(b.actions.filter(x=>x==="focus").length,0);
    assert.equal(result.granted,false);
    if(b.tabs[3]){
      b.tabs[3]=original;b.restart();
      assert.equal((await b.send(focus,3)).granted,true);
      assert.equal((await b.send(focus,3)).granted,false);
      assert.equal(b.actions.filter(x=>x==="focus").length,1);
    }
  }
});
