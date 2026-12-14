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
const finish = {type:"NEXUS_ROTATION_FINISH",rotation_id:open.rotation_id};

function browser() {
  let handler, state = {};
  const actions = [];
  const tabs = {1:{id:1,url:old,windowId:5,active:true},2:{id:2,url:project,windowId:5}};
  const chrome = {
    runtime:{onMessage:{addListener:fn=>{handler=fn;}}},
    storage:{session:{get:async()=>structuredClone(state),set:async values=>{
      state=structuredClone(values);actions.push("stored");
    }}},
    tabs:{
      get:async id=>({...tabs[id]}),
      create:async options=>{
        if (options.active!==false || options.url!=="about:blank" || options.windowId!==5) throw Error();
        actions.push("create");const id=Object.keys(tabs).length+1;
        return tabs[id]={id,...options};
      },
      update:async(id,options)=>{
        const record = Object.values(state)[0].find(r=>r.tab_id===id);
        if (!record || record.state!=="bound" || id<3 || Object.keys(options).join()!=="url") throw Error();
        actions.push("navigate");Object.assign(tabs[id],options);
      }
    }
  };
  function restart(){vm.runInNewContext(source,{chrome,URL});}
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
  const expected={rotation_id:open.rotation_id,old_url:old,project_url:project,role:open.role};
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
