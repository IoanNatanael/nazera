// Real shared content.js composer/send/rotation functions; synthetic DOM and RPC only.
const test=require("node:test");
const assert=require("node:assert/strict");
const vm=require("node:vm");
const fs=require("node:fs");
const path=require("node:path");
const source=fs.readFileSync(path.join(__dirname,"browser_bridge","content.js"),"utf8");
const hooks=source.replace("  setTimeout(createBar, 1500);",
  "  globalThis.testHooks={projectTransfer,clickSendButton,rotationRename};");
assert.notEqual(hooks,source);
const origin="https://chatgpt.com",base="/g/g-p-"+"a".repeat(32)+"-nazera";
const record={role:"WORKER_GPT_I",rotation_id:"ROT-"+"1".repeat(32),
  binding:"ROT-"+"1".repeat(32),old_url:origin+base+"/c/old",project_url:origin+base+"/project"};
const prompt="WORKER_GPT_I\nNAZERA\n"+record.rotation_id;
const ack="NEXUS READY WORKER_GPT_I "+record.rotation_id;
const target=origin+base+"/c/new";

function fixture(){
  const s={now:100000,path:base+"/c/old",attached:false,limited:true,busy:false,
    allowed:true,turns:[],clicked:0,inputEvents:0,readyAt:0,phase:"prepared",
    armCount:0,intent:false,prepared:false,submitted:null,done:false,finished:false,
    renameCount:0,renameStatus:"PENDING",renameSuccess:true,title:"Generated title",
    menu:false,editor:false,messages:[],calls:[],mapped:[],storage:{},nonce:0,contextCount:0};
  const node=(text="",attrs={},extra={})=>({innerText:text,textContent:text,hidden:false,
    getAttribute:k=>attrs[k]??null,getClientRects:()=>[{}],closest:()=>null,
    querySelector:()=>null,querySelectorAll:()=>[],...extra});
  class Input {
    constructor(){this._value="";this.tagName="TEXTAREA";this.isConnected=true;}
    get value(){return this._value;}
    set value(x){this._value=x;}
    getAttribute(){return null;}
    getClientRects(){return [{}];}
    closest(sel){return sel==="form"?form:null;}
    focus(){}
    dispatchEvent(ev){if(ev.type==="input")s.inputEvents++;}
  }
  const composer=new Input();
  const send=node("",{"data-testid":"send-button"},{isConnected:true,click(){
    s.clicked++;
    if(s.clickThrows)throw Error("fixture click acknowledgement lost");
  }});
  Object.defineProperty(send,"disabled",{get:()=>s.now<s.readyAt});
  const form=node("",{},{querySelectorAll:sel=>sel==="button"?[send]:[],
    querySelector:sel=>sel==='input[type="file"]'&&s.attachment?{files:[{}]}:null});
  const stop=node(),copy=node(),banner=node("Ai atins lungimea maximă permisă pentru această conversație");
  const titleInput=new Input();
  titleInput.tagName="INPUT";
  const menuButton=node("",{"aria-haspopup":"menu","aria-controls":"rename-menu","data-testid":"history-item-menu","aria-label":"Conversation options"},{click(){s.menu=true;}});
  const option=node("Rename",{},{click(){s.menu=false;s.editor=true;titleInput.value=s.title;}});
  const menu=node("",{},{id:"rename-menu",querySelectorAll:()=>[option],
    dispatchEvent(){s.menu=false;}});
  const save=node("Save",{},{click(){if(s.renameSuccess)s.title=titleInput.value;s.editor=false;}});
  const link=node("",{href:target});
  Object.defineProperty(link,"innerText",{get:()=>s.title});
  Object.defineProperty(link,"textContent",{get:()=>s.title});
  const row=node("",{role:"group"},{querySelectorAll(sel){
    if(sel==="a[href]")return [link];
    if(sel.includes("history-item-menu"))return [menuButton];
    if(sel.startsWith("input"))return s.editor?[titleInput]:[];
    if(sel==="button")return [menuButton,save];
    return [];
  }});
  link.parentElement=row;
  const document={
    hasFocus:()=>true,
    querySelector:sel=>sel==="#prompt-textarea"&&!s.noComposer?composer:null,
    querySelectorAll(sel){
      if (sel.includes("model-switcher-dropdown-button") || sel.startsWith('[data-testid="reasoning-effort"]'))
        return [{tagName:"BUTTON",getAttribute:k=>({"aria-pressed":"true","aria-controls":"prompt-textarea"})[k],innerText:sel.includes("reasoning-effort")?"Instant":"Instant"}];
      if(sel.includes("data-message-author-role=\"user\"")&&sel.includes("data-message-author-role=\"assistant\""))return s.turns;
      if(sel.includes("stop-button"))return s.busy?[stop]:[];
      if(sel.startsWith('[role="alert"]'))return s.limited?[banner]:[];
      if(sel.startsWith("nav a[href]"))return s.path===base+"/c/new"&&!s.noTitleLink?[link]:[];
      if(sel==='[role="menu"]')return s.menu?[menu]:[];
      return [];
    }
  };
  const msgNode=(role,id,body)=>node(body,{"data-message-author-role":role,"data-message-id":id},
    {querySelectorAll:sel=>role==="assistant"&&sel.includes("copy-turn-action")?[copy]:[]});
  function state(extra={}){
    return {ok:true,guard:{allowed:true,version:"0.9.23.0",caps:"r1.atomic.instant.control",epoch:"a".repeat(64)},allowed:s.allowed,prompt,ack,sent:!!s.submitted,intent:s.intent,
      legacy:!!s.legacy,action_id:s.intent?record.binding:null,done:s.done,
      mapping_committed:false,title:record.role,rename_status:s.renameStatus,
      rename_attempts:s.renameCount,rename_limit:3,...extra};
  }
  function api(msg,cb){
    const endpoint=msg.url.split("/api/chat/")[1],p=JSON.parse(msg.options.body);
    s.calls.push([endpoint,p]);
    let response;
    const respond=val=>{
      // Suspend a specific context RPC after computing its response, allowing
      // operator input/navigation while the authorization is in flight.
      if(endpoint==="rotation_context" && p.stage==="context" &&
         ++s.contextCount===s.suspendContext) {
        s.contextWaiting=true;
        s.releaseContext=()=>cb({ok:true,text:JSON.stringify(val)});
        return;
      }
      cb({ok:true,text:JSON.stringify(val)});
    };
    const lost=()=>cb({ok:false,error:"fixture response lost"});
    if(endpoint==="limit_reached")return respond({ok:true,rotation:record,sent:!!s.submitted});
    if(p.role!==record.role||p.binding!==record.binding||p.protocol!==2)return respond({ok:false});
    if(endpoint==="rotation_intent"){
      if(!s.allowed||!s.prepared||p.action_id!==record.binding)return respond({ok:false});
      s.intent=true;
      if(s.losePermit){s.losePermit=false;return lost();}
      return respond(state({granted:true}));
    }
    if(endpoint==="rotate_new"){
      if(!s.allowed||!s.submitted||p.new_url!==target||p.user_msg_id!=="u1"||p.msg_id!=="a1"||p.reply!==ack||p.prompt!==prompt)
        return respond({ok:false});
      s.done=true;
      if(s.loseMapping){s.loseMapping=false;return lost();}
      return respond(state());
    }
    if(p.stage==="context" && s.phase==="attempted" && s.loseFinalContext){
      s.loseFinalContext=false;return lost();
    }
    if(p.stage==="prepared"){if(!s.allowed)return respond({ok:false});s.prepared=true;}
    if(p.stage==="submitted"){if(p.new_url!==target||p.user_msg_id!=="u1"||p.prompt!==prompt)return respond({ok:false});s.submitted=p;}
    if(p.stage==="rename_attempt"){
      const grant=s.allowed&&s.renameCount<3;
      if(grant)s.renameCount++;
      return respond(state({granted:grant}));
    }
    if(p.stage==="title_verified"){if(p.title!==record.role)return respond({ok:false});s.renameStatus="VERIFIED";}
    response=state();
    return respond(response);
  }
  const chrome={runtime:{sendMessage(msg,cb){
    if(msg.type==="NEXUS_FETCH")return api(msg,cb);
    s.messages.push(msg.type);
    if(msg.type==="NEXUS_ROTATION_OPEN")return Promise.resolve({ok:true});
    if(msg.type==="NEXUS_ROTATION_CONTEXT")return Promise.resolve({ok:true,
      rotation:s.attached&&!s.finished?record:null,send_state:s.phase,arm_count:s.armCount});
    if(msg.binding!==record.binding)return Promise.resolve({ok:false});
    if(msg.type==="NEXUS_ROTATION_ARM"){
      if(s.phase!=="prepared")return Promise.resolve({ok:true,granted:false});
      s.phase="attempted";s.armNonce=msg.nonce;s.armCount++;
      if(s.changeGuard){s.changeGuard=false;composer.value="operator changed draft";}
      if(s.loseArm){s.loseArm=false;return Promise.reject(Error("fixture arm response lost"));}
      if(s.suspendArm) {
        s.suspendArm=false;s.armWaiting=true;
        return new Promise(resolve=>{s.releaseArm=()=>resolve({ok:true,granted:true});});
      }
      return Promise.resolve({ok:true,granted:true});
    }
    if(msg.type==="NEXUS_ROTATION_DISARM"){
      if(s.armNonce===msg.nonce)s.phase="prepared";
      return Promise.resolve({ok:true});
    }
    if(msg.type==="NEXUS_ROTATION_FINISH")s.finished=true;
    return Promise.resolve({ok:true});
  }}};
  const context={document,chrome,URL,location:{origin,get pathname(){return s.path;}},
    window:{HTMLTextAreaElement:Input,HTMLInputElement:Input},
    Event:class{constructor(type,opts){this.type=type;Object.assign(this,opts);}},
    KeyboardEvent:class{constructor(type,opts){this.type=type;Object.assign(this,opts);}},
    getComputedStyle:()=>({display:"block",visibility:"visible"}),
    Date:{now:()=>s.now},performance:{now:()=>s.now},crypto:{randomUUID:()=>"nonce-"+(++s.nonce)},
    sessionStorage:{getItem:k=>s.storage[k]??null,setItem:(k,v)=>{s.storage[k]=v;},removeItem:k=>delete s.storage[k]},
    setTimeout(fn,ms){if(ms<=1000){s.now+=ms;Promise.resolve().then(fn);}return 1;},clearTimeout(){}};
  vm.runInNewContext(hooks,context);
  s.make=()=>context.testHooks.projectTransfer(x=>{s.status=x;},role=>s.mapped.push(role));
  s.land=()=>{s.path=base+"/project";s.limited=false;s.attached=true;};
  s.answer=(reply=ack)=>{s.path=base+"/c/new";composer.value="";
    s.turns=[msgNode("user","u1",prompt),msgNode("assistant","a1",reply)];};
  s.user=()=>{s.path=base+"/c/new";composer.value="";s.turns=[msgNode("user","u1",prompt)];};
  s.advance=()=>{s.now+=16000;};
  s.composer=composer;
  return s;
}

test("actual shared composer waits for real enabled button, then resumes same draft and maps/title",async()=>{
  const s=fixture(),t=s.make();
  await t.open(record.role);await t.open(record.role);
  assert.equal(s.messages.filter(x=>x==="NEXUS_ROTATION_OPEN").length,1);
  s.land();s.readyAt=s.now+100000;
  await t.resume();
  assert.equal(s.composer.value,prompt);
  assert.equal(s.inputEvents,1);
  assert.equal(s.clicked,0);
  assert.equal(s.intent,false);
  assert.equal(s.calls.some(([name])=>name==="rotation_intent"),false);
  assert.equal(s.status.includes("SEND_BUTTON_NOT_CONFIRMED"),true);
  s.advance();s.readyAt=0;
  const restarted=s.make();await restarted.resume();
  assert.equal(s.clicked,1);assert.equal(s.inputEvents,1);
  await restarted.resume();assert.equal(s.clicked,1);
  s.user();await restarted.resume();assert.ok(s.submitted);assert.equal(s.done,false);
  s.answer();await restarted.resume();s.advance();
  assert.equal(await restarted.resume(),false);
  assert.equal(s.done,true);assert.equal(s.title,record.role);assert.equal(s.renameStatus,"VERIFIED");
  assert.deepEqual(s.mapped,[record.role]);assert.equal(s.finished,true);
});

test("lost server permit and lost arm receipt before click can safely resume",async()=>{
  for(const field of ["losePermit","loseArm"]){
    const s=fixture();s.land();s[field]=true;
    await assert.rejects(s.make().resume());
    assert.equal(s.clicked,0);assert.equal(s.phase,"prepared");
    s.advance();await s.make().resume();
    assert.equal(s.clicked,1);assert.equal(s.inputEvents,1);
    await s.make().resume();assert.equal(s.clicked,1);
  }
});

test("guard changed after persisted arm releases only proven no-click; preserves operator draft",async()=>{
  const s=fixture();s.land();s.changeGuard=true;
  await s.make().resume();
  assert.equal(s.clicked,0);assert.equal(s.phase,"prepared");
  assert.equal(s.composer.value,"operator changed draft");
  s.advance();await s.make().resume();
  assert.equal(s.composer.value,"operator changed draft");assert.equal(s.clicked,0);
});

test("click invocation with lost acknowledgement is never replayed, mapping response loss reconciles",async()=>{
  const s=fixture();s.land();s.clickThrows=true;
  await assert.rejects(s.make().resume());
  assert.equal(s.phase,"attempted");assert.equal(s.clicked,1);
  s.advance();await s.make().resume();assert.equal(s.clicked,1);
  s.answer();s.loseMapping=true;
  const t=s.make();await t.resume();s.advance();await assert.rejects(t.resume());
  assert.equal(s.done,true);assert.equal(s.clicked,1);
  assert.equal(await s.make().resume(),false);
  assert.equal(s.title,record.role);assert.equal(s.finished,true);
});

test("unassigned tab, unrelated draft, busy UI, wrong ACK, pause and legacy uncertainty are inert",async()=>{
  const s=fixture();s.land();s.attached=false;
  assert.equal(await s.make().resume(),false);s.attached=true;
  s.composer.value="operator";await s.make().resume();assert.equal(s.composer.value,"operator");
  s.composer.value="";s.busy=true;await s.make().resume();s.busy=false;
  s.allowed=false;await s.make().resume();assert.equal(s.composer.value,"");
  s.allowed=true;s.legacy=true;await s.make().resume();assert.equal(s.clicked,0);
  s.legacy=false;s.intent=true;s.phase="attempted";s.answer("NEXUS READY WRONG");
  const t=s.make();await t.resume();s.advance();await t.resume();
  assert.equal(s.done,false);assert.equal(s.clicked,0);
});

test("rename failure leaves verified mapping usable and bounded cosmetic retries",async()=>{
  const s=fixture();s.land();await s.make().resume();s.answer();
  s.renameSuccess=false;
  const t=s.make();await t.resume();s.advance();assert.equal(await t.resume(),false);
  assert.equal(s.done,true);assert.equal(s.renameStatus,"PENDING");assert.equal(s.title,"Generated title");
  assert.equal(s.finished,false);
  s.advance();assert.equal(await t.resume(),false);
  s.advance();assert.equal(await t.resume(),false);
  assert.equal(s.renameCount,3);assert.equal(s.finished,true);assert.equal(s.clicked,1);
});

async function waitFixture(predicate){
  for(let i=0;i<1000;i++){if(predicate())return;await Promise.resolve();}
  throw Error("fixture did not reach suspended RPC");
}

test("F01: delayed positive context cannot overwrite operator draft, changed page, attachments or busy state",async()=>{
  for(const change of [
    s=>{s.composer.value="operator's draft";},
    s=>{s.path=base+"/c/unrelated";},
    s=>{s.attachment=true;},
    s=>{s.busy=true;},
    s=>{s.turns=[{hidden:false}];},
    s=>{s.noComposer=true;}
  ]){
    const s=fixture();s.land();s.suspendContext=2;
    const run=s.make().resume();
    await waitFixture(()=>s.contextWaiting);
    change(s);
    const draft=s.composer.value;
    s.releaseContext();await run;
    assert.equal(s.composer.value,draft);
    assert.equal(s.inputEvents,0);assert.equal(s.clicked,0);
    assert.equal(s.intent,false);
  }
  const s=fixture();s.land();s.suspendContext=2;
  const run=s.make().resume();await waitFixture(()=>s.contextWaiting);
  s.releaseContext();await run;
  assert.equal(s.inputEvents,1);assert.equal(s.clicked,1);
});

test("F02: STOP/PAUSE or coordinator directive during ARM suppresses click; own no-click may resume",async()=>{
  for(const reason of ["STOP","PAUSE","COORDINATOR_DIRECTIVE"]){
    const s=fixture();s.land();s.suspendArm=true;
    const run=s.make().resume();await waitFixture(()=>s.armWaiting);
    s.allowed=false;s.revocation=reason;s.releaseArm();await run;
    assert.equal(s.clicked,0,reason);
    assert.equal(s.phase,"prepared");assert.equal(s.composer.value,prompt);
    assert.equal(s.messages.filter(x=>x==="NEXUS_ROTATION_DISARM").length,1);
    // Fresh authority + same draft, no extra insertion or duplicate send.
    s.allowed=true;s.advance();await s.make().resume();
    assert.equal(s.clicked,1);assert.equal(s.inputEvents,1);
    await s.make().resume();assert.equal(s.clicked,1);
  }
});

test("F02: final context unavailable after ARM does not click or replay uncertain effects",async()=>{
  const s=fixture();s.land();s.suspendArm=true;
  const run=s.make().resume();await waitFixture(()=>s.armWaiting);
  s.loseFinalContext=true;s.releaseArm();
  await assert.rejects(run);
  assert.equal(s.clicked,0);assert.equal(s.phase,"prepared");
  s.allowed=false;s.advance();await s.make().resume();assert.equal(s.clicked,0);
  s.allowed=true;s.advance();await s.make().resume();assert.equal(s.clicked,1);
});

test("M181: duplicate sidebar links for same conversation and depth-4 group menu rename cleanly; ambiguity/draft/auth fail closed",async()=>{
  const s=fixture();s.land();await s.make().resume();s.answer();
  const target=origin+base+"/c/new";
  // Simulate observed ChatGPT sidebar DOM: 2 visible links (project + history) for exact same path/title,
  // and menu button at depth 4 inside div[role="group"].
  const makeNode=(text="",attrs={},extra={})=>({innerText:text,textContent:text,hidden:false,
    getAttribute:k=>attrs[k]??null,getClientRects:()=>[{}],closest:()=>null,
    querySelector:()=>null,querySelectorAll:()=>[],...extra});
  let currentTitle="Confirmare rol NEXUS";
  let menuOpen=false,editorOpen=false,clicks=0;
  const titleInput={tagName:"INPUT",hidden:false,disabled:false,value:currentTitle,isConnected:true,
    getAttribute:()=>null,getClientRects:()=>[{}],focus(){},dispatchEvent(){}};
  const menuBtn=makeNode("",{"aria-haspopup":"menu","aria-controls":"m181-menu","aria-label":"Acțiuni pentru conversație"},
    {click(){clicks++;menuOpen=true;}});
  const renameOpt=makeNode("Redenumește",{},{click(){menuOpen=false;editorOpen=true;titleInput.value=currentTitle;}});
  const menuEl=makeNode("",{},{id:"m181-menu",isConnected:true,
    querySelectorAll:()=>[renameOpt],dispatchEvent(){menuOpen=false;}});
  const saveBtn=makeNode("Salvează",{},{click(){currentTitle=titleInput.value;editorOpen=false;}});

  function buildSidebarLink(href){
    const a=makeNode("",{href,"aria-label":currentTitle});
    Object.defineProperty(a,"innerText",{get:()=>currentTitle});
    Object.defineProperty(a,"textContent",{get:()=>currentTitle});
    const d1=makeNode("",{},{querySelectorAll:sel=>sel==="a[href]"?[a]:[]});
    const d2=makeNode("",{},{querySelectorAll:sel=>sel==="a[href]"?[a]:[]});
    const d3=makeNode("",{},{querySelectorAll:sel=>sel==="a[href]"?[a]:[]});
    const d4=makeNode("",{role:"group"},{querySelectorAll:sel=>{
      if(sel==="a[href]") return [a];
      if(sel.includes("aria-haspopup")) return [menuBtn];
      if(sel.startsWith("input")) return editorOpen?[titleInput]:[];
      if(sel==="button") return [menuBtn,saveBtn];
      return [];
    }});
    a.parentElement=d1; d1.parentElement=d2; d2.parentElement=d3; d3.parentElement=d4; d4.parentElement=null;
    return a;
  }

  let sidebarLinks=[buildSidebarLink(base+"/c/new"),buildSidebarLink("/c/new")];
  const vm=require("node:vm"),doc={
    location:{origin,href:target,pathname:base+"/c/new"},
    querySelectorAll(sel){
      if(sel.includes("nav a[href]")) return sidebarLinks;
      if(sel==='[role="menu"]') return menuOpen?[menuEl]:[];
      if(sel.includes('[role="dialog"]')) return [];
      return [];
    },
    querySelector:()=>null
  };
  const ctx=vm.createContext({
    location:doc.location,document:doc,window:{HTMLInputElement:function(){}},
    URL,Event,KeyboardEvent:class{constructor(t,o){this.type=t;Object.assign(this,o);}},
    sessionStorage:{getItem:()=>null,setItem(){},removeItem(){}},
    setTimeout:fn=>{fn();return 1;},clearTimeout(){},
    chrome:{runtime:{sendMessage(_m,cb){cb&&cb({});}}},
    fetch:async()=>({ok:true,json:async()=>({ok:true})}),
    getComputedStyle:()=>({display:"block",visibility:"visible"})
  });
  Object.defineProperty(ctx.window.HTMLInputElement.prototype,"value",{set(v){this.value=v;},configurable:true});
  vm.runInContext(hooks,ctx);

  // 1. Ambiguous titles across the 2 links must fail closed without clicking menu.
  const otherLink=buildSidebarLink("/c/new");
  Object.defineProperty(otherLink,"innerText",{get:()=>"Different Title"});
  Object.defineProperty(otherLink,"textContent",{get:()=>"Different Title"});
  sidebarLinks=[buildSidebarLink(base+"/c/new"),otherLink];
  assert.equal(await ctx.testHooks.rotationRename(target,"WORKER_GPT_I",async()=>true),false);
  assert.equal(clicks,0);

  // 2. Unanimous duplicate links + depth-4 group menu must rename cleanly.
  sidebarLinks=[buildSidebarLink(base+"/c/new"),buildSidebarLink("/c/new")];
  assert.equal(await ctx.testHooks.rotationRename(target,"WORKER_GPT_I",async()=>true),true);
  assert.equal(currentTitle,"WORKER_GPT_I");
  assert.equal(clicks,1);

  // 3. Revoked authority, draft in composer, or changed page must fail closed without clicking menu.
  currentTitle="Confirmare rol NEXUS";clicks=0;
  assert.equal(await ctx.testHooks.rotationRename(target,"WORKER_GPT_I",async()=>false),false);
  assert.equal(clicks,0);
  doc.querySelector=sel=>sel==="#prompt-textarea"?makeNode("operator draft"):null;
  assert.equal(await ctx.testHooks.rotationRename(target,"WORKER_GPT_I",async()=>true),false);
  assert.equal(clicks,0);
  doc.querySelector=()=>null;
  doc.location.href=origin+base+"/c/other";
  doc.location.pathname=base+"/c/other";
  assert.equal(await ctx.testHooks.rotationRename(target,"WORKER_GPT_I",async()=>true),false);
  assert.equal(clicks,0);
});

test("M183-F01: generic depth-4/5 ancestors and stale ownership across 3 async waits must not mutate wrong target; legitimate depth-4/5 duplicates pass",async()=>{
  const vm=require("node:vm");
  const target=origin+base+"/c/new";
  const makeNode=(text="",attrs={},extra={})=>({innerText:text,textContent:text,hidden:false,isConnected:true,
    getAttribute:k=>attrs[k]??null,getClientRects:()=>[{}],closest:()=>null,
    querySelector:()=>null,querySelectorAll:()=>[],...extra});

  function setupHarness(){
    const state={
      targetTitle:"Confirmare rol NEXUS",
      wrongTitle:"Confirmare rol NEXUS",
      menuOpen:false,
      editorOpen:false,
      wrongMenuClicks:0,
      wrongOptionClicks:0,
      wrongSaveClicks:0,
      rightMenuClicks:0,
      rightSaveClicks:0,
      cancelEvents:0,
      sidebarLinks:[],
      menus:[],
      dialogs:[],
    };
    const doc={
      location:{origin,href:target,pathname:base+"/c/new"},
      querySelectorAll(sel){
        if(sel.includes("nav a[href]")) return state.sidebarLinks;
        if(sel==='[role="menu"]') return state.menuOpen?state.menus:[];
        if(sel.includes('[role="dialog"]')) return state.editorOpen?state.dialogs:[];
        return [];
      },
      querySelector:()=>null
    };
    const ctx=vm.createContext({
      location:doc.location,document:doc,window:{HTMLInputElement:function(){}},
      URL,Event,KeyboardEvent:class{constructor(t,o){this.type=t;Object.assign(this,o);}},
      sessionStorage:{getItem:()=>null,setItem(){},removeItem(){}},
      setTimeout:fn=>{fn();return 1;},clearTimeout(){},
      chrome:{runtime:{sendMessage(_m,cb){cb&&cb({});}}},
      fetch:async()=>({ok:true,json:async()=>({ok:true})}),
      getComputedStyle:()=>({display:"block",visibility:"visible"})
    });
    Object.defineProperty(ctx.window.HTMLInputElement.prototype,"value",{set(v){this.value=v;},configurable:true});
    vm.runInContext(hooks,ctx);
    return {state,doc,rename:ctx.testHooks.rotationRename};
  }

  function buildDeepRow({href,depth,rowAttrs,btnAttrs,getTitle,onMenu,onOpt,onSave,menuId="m183-menu"}){
    const a=makeNode("",{href,"aria-label":getTitle()});
    Object.defineProperty(a,"innerText",{get:getTitle});
    Object.defineProperty(a,"textContent",{get:getTitle});
    const input={tagName:"INPUT",hidden:false,disabled:false,value:getTitle(),isConnected:true,
      getAttribute:()=>null,getClientRects:()=>[{}],focus(){},dispatchEvent(){}};
    const btn=makeNode("",btnAttrs,{click(){onMenu();}});
    const opt=makeNode("Redenumește",{},{click(){onOpt(input);}});
    const menu=makeNode("",{},{id:menuId,isConnected:true,querySelectorAll:()=>[opt],dispatchEvent(){}});
    const save=makeNode("Salvează",{},{click(){onSave(input.value);}});
    let cur=a;
    for(let d=1;d<=depth;d++){
      const isTop=d===depth;
      const node=makeNode("",isTop?rowAttrs:{},{
        querySelectorAll:sel=>{
          if(sel==="a[href]") return [a];
          if(isTop && sel.includes("aria-haspopup")) return [btn];
          if(isTop && sel.startsWith("input")) return input._open?[input]:[];
          if(isTop && sel==="button") return [btn,save];
          return [];
        }
      });
      cur.parentElement=node;
      cur=node;
    }
    cur.parentElement=null;
    return {a,row:cur,btn,opt,menu,save,input};
  }

  // 1 & 2: Generic depth-4 and depth-5 ancestors (no role="group", generic button) must NOT be clicked or mutate wrongTitle.
  for(const depth of [4,5]){
    const h=setupHarness();
    const generic=buildDeepRow({
      href:base+"/c/new",depth,rowAttrs:{},btnAttrs:{"aria-haspopup":"menu","aria-label":"Project options"},
      getTitle:()=>h.state.wrongTitle,
      onMenu(){h.state.wrongMenuClicks++;h.state.menuOpen=true;},
      onOpt(inp){h.state.wrongOptionClicks++;h.state.menuOpen=false;h.state.editorOpen=true;inp._open=true;inp.value=h.state.wrongTitle;},
      onSave(v){h.state.wrongSaveClicks++;h.state.wrongTitle=v;h.state.editorOpen=false;}
    });
    h.state.sidebarLinks=[generic.a];
    h.state.menus=[generic.menu];
    const ok=await h.rename(target,"WORKER_GPT_I",async()=>true);
    assert.equal(ok,false,`depth-${depth} generic ancestor must fail`);
    assert.equal(h.state.wrongMenuClicks,0,`depth-${depth} generic menu clicked`);
    assert.equal(h.state.wrongSaveClicks,0,`depth-${depth} generic save clicked`);
    assert.equal(h.state.wrongTitle,"Confirmare rol NEXUS",`depth-${depth} wrongTitle mutated`);
  }

  // Positive control: legitimate depth-4 & depth-5 duplicate rows with role="group" + conversation action rename cleanly.
  for(const depth of [4,5]){
    const h=setupHarness();
    const r1=buildDeepRow({
      href:base+"/c/new",depth,
      rowAttrs:{role:"group","aria-label":"Confirmare rol NEXUS"},
      btnAttrs:{"aria-haspopup":"menu","aria-controls":"m183-menu","aria-label":"Acțiuni pentru conversație"},
      getTitle:()=>h.state.targetTitle,
      onMenu(){h.state.rightMenuClicks++;h.state.menuOpen=true;},
      onOpt(inp){h.state.menuOpen=false;h.state.editorOpen=true;inp._open=true;inp.value=h.state.targetTitle;},
      onSave(v){h.state.rightSaveClicks++;h.state.targetTitle=v;h.state.editorOpen=false;}
    });
    const r2=buildDeepRow({
      href:"/c/new",depth,
      rowAttrs:{role:"group","aria-label":"Confirmare rol NEXUS"},
      btnAttrs:{"aria-haspopup":"menu","aria-controls":"m183-menu","aria-label":"Acțiuni pentru conversație"},
      getTitle:()=>h.state.targetTitle,
      onMenu(){},onOpt(){},onSave(){}
    });
    h.state.sidebarLinks=[r1.a,r2.a];
    h.state.menus=[r1.menu];
    const ok=await h.rename(target,"WORKER_GPT_I",async()=>true);
    assert.equal(ok,true,`legitimate depth-${depth} duplicate must succeed`);
    assert.equal(h.state.targetTitle,"WORKER_GPT_I");
    assert.equal(h.state.rightMenuClicks,1);
    assert.equal(h.state.rightSaveClicks,1);
  }

  // 3, 4, 5: Stale ownership across each of the 3 async authorize() waits must not mutate wrongTitle.
  for(const waitIdx of [1,2,3]){
    const h=setupHarness();
    const otherLink=makeNode("",{href:base+"/c/other"});
    const recycled=buildDeepRow({
      href:base+"/c/new",depth:4,
      rowAttrs:{role:"group","aria-label":"Confirmare rol NEXUS"},
      btnAttrs:{"aria-haspopup":"menu","aria-controls":"m183-menu","aria-label":"Acțiuni pentru conversație"},
      getTitle:()=>h.state.wrongTitle,
      onMenu(){h.state.wrongMenuClicks++;h.state.menuOpen=true;},
      onOpt(inp){h.state.wrongOptionClicks++;h.state.menuOpen=false;h.state.editorOpen=true;inp._open=true;inp.value=h.state.wrongTitle;},
      onSave(v){h.state.wrongSaveClicks++;h.state.wrongTitle=v;h.state.editorOpen=false;}
    });
    const fresh=buildDeepRow({
      href:base+"/c/new",depth:4,
      rowAttrs:{role:"group","aria-label":"Confirmare rol NEXUS"},
      btnAttrs:{"aria-haspopup":"menu","aria-controls":"m183-menu","aria-label":"Acțiuni pentru conversație"},
      getTitle:()=>h.state.targetTitle,
      onMenu(){},onOpt(){},onSave(){}
    });
    h.state.sidebarLinks=[recycled.a];
    h.state.menus=[recycled.menu];
    let authCall=0;
    const ok=await h.rename(target,"WORKER_GPT_I",async()=>{
      authCall++;
      if(authCall===waitIdx){
        // Reassign recycled row to another conversation while target link moves to fresh row.
        recycled.row.querySelectorAll=sel=>{
          if(sel==="a[href]") return [otherLink];
          if(sel.includes("aria-haspopup")) return [recycled.btn];
          if(sel.startsWith("input")) return recycled.input._open?[recycled.input]:[];
          if(sel==="button") return [recycled.btn,recycled.save];
          return [];
        };
        h.state.sidebarLinks=[fresh.a];
      }
      return true;
    });
    assert.equal(ok,false,`stale wait #${waitIdx} must fail`);
    assert.equal(authCall,waitIdx,`stale wait #${waitIdx} must reach wait #${waitIdx}`);
    if(waitIdx===1) assert.equal(h.state.wrongMenuClicks,0,"wait #1 clicked recycled menu");
    if(waitIdx===2) assert.equal(h.state.wrongOptionClicks,0,"wait #2 clicked recycled rename option");
    assert.equal(h.state.wrongSaveClicks,0,`wait #${waitIdx} clicked recycled save`);
    assert.equal(h.state.wrongTitle,"Confirmare rol NEXUS",`wait #${waitIdx} mutated wrongTitle`);
    assert.equal(h.state.targetTitle,"Confirmare rol NEXUS",`wait #${waitIdx} mutated targetTitle`);
  }
});

function m185Harness(){
  const vm=require("node:vm");
  const target=origin+base+"/c/new";
  const makeNode=(text="",attrs={},extra={})=>({innerText:text,textContent:text,hidden:false,isConnected:true,
    getAttribute:k=>attrs[k]??null,getClientRects:()=>[{}],closest:()=>null,
    querySelector:()=>null,querySelectorAll:()=>[],...extra});
  const state={
    targetTitle:"Confirmare rol NEXUS",
    wrongTitle:"Confirmare rol NEXUS",
    menuOpen:false,
    editorOpen:false,
    wrongMenuClicks:0,
    wrongOptionClicks:0,
    wrongSaveClicks:0,
    rightMenuClicks:0,
    rightSaveClicks:0,
    sidebarLinks:[],
    menus:[],
    dialogs:[],
  };
  const doc={
    location:{origin,href:target,pathname:base+"/c/new"},
    querySelectorAll(sel){
      if(sel.includes("nav a[href]")) return state.sidebarLinks;
      if(sel==='[role="menu"]') return state.menuOpen?state.menus:[];
      if(sel.includes('[role="dialog"]')) return state.editorOpen?state.dialogs:[];
      return [];
    },
    querySelector:()=>null
  };
  const ctx=vm.createContext({
    location:doc.location,document:doc,window:{HTMLInputElement:function(){}},
    URL,Event,KeyboardEvent:class{constructor(t,o){this.type=t;Object.assign(this,o);}},
    sessionStorage:{getItem:()=>null,setItem(){},removeItem(){}},
    setTimeout:fn=>{fn();return 1;},clearTimeout(){},
    chrome:{runtime:{sendMessage(_m,cb){cb&&cb({});}}},
    fetch:async()=>({ok:true,json:async()=>({ok:true})}),
    getComputedStyle:()=>({display:"block",visibility:"visible"})
  });
  Object.defineProperty(ctx.window.HTMLInputElement.prototype,"value",{set(v){this.value=v;},configurable:true});
  vm.runInContext(hooks,ctx);
  function buildRow({href,depth,rowAttrs,btnAttrs,getTitle,onMenu,onOpt,onSave,menuId="m185-menu"}){
    const a=makeNode("",{href,"aria-label":getTitle()});
    Object.defineProperty(a,"innerText",{get:getTitle});
    Object.defineProperty(a,"textContent",{get:getTitle});
    const input={tagName:"INPUT",hidden:false,disabled:false,value:getTitle(),isConnected:true,
      getAttribute:()=>null,getClientRects:()=>[{}],focus(){},dispatchEvent(){}};
    const btn=makeNode("",btnAttrs,{click(){onMenu();}});
    const opt=makeNode("Redenumește",{},{click(){onOpt(input);}});
    const menu=makeNode("",{},{id:menuId,isConnected:true,querySelectorAll:()=>[opt],dispatchEvent(){}});
    const save=makeNode("Salvează",{},{click(){onSave(input.value);}});
    let cur=a;
    for(let d=1;d<=depth;d++){
      const isTop=d===depth;
      const node=makeNode("",isTop?rowAttrs:{},{
        querySelectorAll:sel=>{
          if(sel==="a[href]") return [a];
          if(isTop && sel.includes("aria-haspopup")) return [btn];
          if(isTop && sel.startsWith("input")) return input._open?[input]:[];
          if(isTop && sel==="button") return [btn,save];
          return [];
        }
      });
      cur.parentElement=node;
      cur=node;
    }
    cur.parentElement=null;
    return {a,row:cur,btn,opt,menu,save,input};
  }
  return {target,state,doc,makeNode,buildRow,rename:ctx.testHooks.rotationRename};
}

test("M185-R1: unlabeled generic direct parent depth-1 must not be clicked; legitimate duplicate row succeeds",async()=>{
  const h=m185Harness();
  const generic=h.buildRow({
    href:base+"/c/new",depth:1,rowAttrs:{},btnAttrs:{"aria-haspopup":"menu","aria-controls":"wrong-menu"},
    getTitle:()=>h.state.targetTitle,menuId:"wrong-menu",
    onMenu(){h.state.wrongMenuClicks++;h.state.menuOpen=true;h.state.menus=[generic.menu];},
    onOpt(inp){h.state.wrongOptionClicks++;h.state.menuOpen=false;h.state.editorOpen=true;inp._open=true;inp.value=h.state.wrongTitle;},
    onSave(v){h.state.wrongSaveClicks++;h.state.wrongTitle=v;h.state.editorOpen=false;}
  });
  const legit=h.buildRow({
    href:"/c/new",depth:4,
    rowAttrs:{role:"group","aria-label":"Confirmare rol NEXUS"},
    btnAttrs:{"aria-haspopup":"menu","aria-controls":"right-menu","aria-label":"Acțiuni pentru conversație"},
    getTitle:()=>h.state.targetTitle,menuId:"right-menu",
    onMenu(){h.state.rightMenuClicks++;h.state.menuOpen=true;h.state.menus=[legit.menu];},
    onOpt(inp){h.state.menuOpen=false;h.state.editorOpen=true;inp._open=true;inp.value=h.state.targetTitle;},
    onSave(v){h.state.rightSaveClicks++;h.state.targetTitle=v;h.state.editorOpen=false;}
  });
  h.state.sidebarLinks=[generic.a];
  assert.equal(await h.rename(h.target,"WORKER_GPT_I",async()=>true),false);
  assert.equal(h.state.wrongMenuClicks,0);
  assert.equal(h.state.wrongSaveClicks,0);
  assert.equal(h.state.wrongTitle,"Confirmare rol NEXUS");
  h.state.sidebarLinks=[generic.a,legit.a];
  const ok=await h.rename(h.target,"WORKER_GPT_I",async()=>true);
  assert.equal(ok,true);
  assert.equal(h.state.wrongMenuClicks,0);
  assert.equal(h.state.wrongSaveClicks,0);
  assert.equal(h.state.wrongTitle,"Confirmare rol NEXUS");
  assert.equal(h.state.targetTitle,"WORKER_GPT_I");
});

test("M185-R2: broad row-testid-only depth-4 container with unlabeled button must not be clicked; legitimate duplicate succeeds",async()=>{
  const h=m185Harness();
  const generic=h.buildRow({
    href:base+"/c/new",depth:4,
    rowAttrs:{"data-testid":"conversation-list"},
    btnAttrs:{"aria-haspopup":"menu"},
    getTitle:()=>h.state.targetTitle,menuId:"wrong-menu",
    onMenu(){h.state.wrongMenuClicks++;h.state.menuOpen=true;h.state.menus=[generic.menu];},
    onOpt(inp){h.state.wrongOptionClicks++;h.state.menuOpen=false;h.state.editorOpen=true;inp._open=true;inp.value=h.state.wrongTitle;},
    onSave(v){h.state.wrongSaveClicks++;h.state.wrongTitle=v;h.state.editorOpen=false;}
  });
  const legit=h.buildRow({
    href:"/c/new",depth:4,
    rowAttrs:{role:"group","aria-label":"Confirmare rol NEXUS"},
    btnAttrs:{"aria-haspopup":"menu","aria-controls":"right-menu","aria-label":"Acțiuni pentru conversație"},
    getTitle:()=>h.state.targetTitle,menuId:"right-menu",
    onMenu(){h.state.rightMenuClicks++;h.state.menuOpen=true;h.state.menus=[legit.menu];},
    onOpt(inp){h.state.menuOpen=false;h.state.editorOpen=true;inp._open=true;inp.value=h.state.targetTitle;},
    onSave(v){h.state.rightSaveClicks++;h.state.targetTitle=v;h.state.editorOpen=false;}
  });
  h.state.sidebarLinks=[generic.a];
  assert.equal(await h.rename(h.target,"WORKER_GPT_I",async()=>true),false);
  assert.equal(h.state.wrongMenuClicks,0);
  assert.equal(h.state.wrongSaveClicks,0);
  assert.equal(h.state.wrongTitle,"Confirmare rol NEXUS");
  h.state.sidebarLinks=[generic.a,legit.a];
  const ok=await h.rename(h.target,"WORKER_GPT_I",async()=>true);
  assert.equal(ok,true);
  assert.equal(h.state.wrongMenuClicks,0);
  assert.equal(h.state.wrongSaveClicks,0);
  assert.equal(h.state.wrongTitle,"Confirmare rol NEXUS");
  assert.equal(h.state.targetTitle,"WORKER_GPT_I");
});

test("M185-R3: cached menu/option ownership changed during await 2 (aria-controls & option removed) must not mutate wrong target",async()=>{
  const h=m185Harness();
  let curControl="old-menu",oldMenuHasOpt=true;
  const r=h.buildRow({
    href:base+"/c/new",depth:4,
    rowAttrs:{role:"group","aria-label":"Confirmare rol NEXUS"},
    btnAttrs:{"aria-haspopup":"menu","aria-label":"Acțiuni pentru conversație"},
    getTitle:()=>h.state.targetTitle,menuId:"old-menu",
    onMenu(){h.state.rightMenuClicks++;h.state.menuOpen=true;},
    onOpt(){},
    onSave(){}
  });
  r.btn.getAttribute=k=>k==="aria-controls"?curControl:({"aria-haspopup":"menu","aria-label":"Acțiuni pentru conversație"}[k]??null);
  const wrongOpt=h.makeNode("Redenumește",{},{click(){h.state.wrongOptionClicks++;h.state.wrongSaveClicks++;h.state.wrongTitle="WORKER_GPT_I";}});
  r.menu.querySelectorAll=()=>oldMenuHasOpt?[wrongOpt]:[];
  let cancelEvents=0;
  r.menu.dispatchEvent=()=>{cancelEvents++;};
  h.state.sidebarLinks=[r.a];
  h.state.menus=[r.menu];
  let authCall=0;
  const ok=await h.rename(h.target,"WORKER_GPT_I",async()=>{
    authCall++;
    if(authCall===2){
      curControl="fresh-menu";
      oldMenuHasOpt=false;
    }
    return true;
  });
  assert.equal(ok,false);
  assert.equal(h.state.wrongOptionClicks,0);
  assert.equal(h.state.wrongSaveClicks,0);
  assert.equal(h.state.wrongTitle,"Confirmare rol NEXUS");
  assert.equal(h.state.targetTitle,"Confirmare rol NEXUS");
  assert.equal(cancelEvents,0);
});

test("M185-R4: cached/unlinked or repurposed dialog during await 3 and post-input DOM mutation must not mutate wrong target or cancel unowned UI",async()=>{
  const h=m185Harness();
  let dlgLabel="Rename",dlgCancels=0;
  const dlgInput={tagName:"INPUT",hidden:false,disabled:false,value:"Confirmare rol NEXUS",isConnected:true,
    getAttribute:()=>null,getClientRects:()=>[{}],focus(){},dispatchEvent(ev){if(ev?.key==="Escape")dlgCancels++;}};
  const dlgSave=h.makeNode("Save",{},{click(){h.state.wrongSaveClicks++;h.state.wrongTitle=dlgInput.value;}});
  const dlg=h.makeNode("",{},{
    isConnected:true,
    getAttribute:k=>k==="aria-label"?dlgLabel:null,
    querySelectorAll:sel=>{
      if(sel.startsWith("input")) return [dlgInput];
      if(sel==="button") return [dlgSave];
      return [];
    }
  });
  const r=h.buildRow({
    href:base+"/c/new",depth:4,
    rowAttrs:{role:"group","aria-label":"Confirmare rol NEXUS"},
    btnAttrs:{"aria-haspopup":"menu","aria-controls":"m185-menu","aria-label":"Acțiuni pentru conversație"},
    getTitle:()=>h.state.targetTitle,menuId:"m185-menu",
    onMenu(){h.state.rightMenuClicks++;h.state.menuOpen=true;},
    onOpt(){h.state.menuOpen=false;h.state.editorOpen=true;},
    onSave(){}
  });
  h.state.sidebarLinks=[r.a];
  h.state.menus=[r.menu];
  h.state.dialogs=[dlg];
  // 1) Unlinked portal dialog (even with aria-label="Rename") must fail closed.
  assert.equal(await h.rename(h.target,"WORKER_GPT_I",async()=>true),false);
  assert.equal(h.state.wrongSaveClicks,0);
  assert.equal(dlgCancels,0);
  // 2) Linked dialog repurposed during await 3 must fail closed without save or cancel on repurposed dialog.
  r.row.contains=x=>x===dlg;
  let authCall=0;
  const ok=await h.rename(h.target,"WORKER_GPT_I",async()=>{
    authCall++;
    if(authCall===3) dlgLabel="Rename project";
    return true;
  });
  assert.equal(ok,false);
  assert.equal(h.state.wrongSaveClicks,0);
  assert.equal(dlgCancels,0);
  assert.equal(h.state.wrongTitle,"Confirmare rol NEXUS");
  assert.equal(h.state.targetTitle,"Confirmare rol NEXUS");
  // 3) Synchronous input handler disconnecting input before Save must abort Save.
  dlgLabel="Rename";
  dlgInput.dispatchEvent=ev=>{if(ev?.type==="input") dlgInput.isConnected=false;};
  assert.equal(await h.rename(h.target,"WORKER_GPT_I",async()=>true),false);
  assert.equal(h.state.wrongSaveClicks,0);
  assert.equal(h.state.wrongTitle,"Confirmare rol NEXUS");
});

test("M187-B1: unbound visible menu (no aria-controls/owns and not contained in row) must fail closed without clicking Rename",async()=>{
  const h=m185Harness();
  const wrongOpt=h.makeNode("Redenumește",{},{click(){h.state.wrongOptionClicks++;}});
  const wrongMenu=h.makeNode("",{},{id:"unrelated-menu",isConnected:true,
    querySelectorAll:()=>[wrongOpt],
    dispatchEvent(){}});
  const r=h.buildRow({
    href:base+"/c/new",depth:4,
    rowAttrs:{role:"group","aria-label":"Confirmare rol NEXUS"},
    btnAttrs:{"aria-haspopup":"menu","aria-label":"Acțiuni pentru conversație"},
    getTitle:()=>h.state.targetTitle,
    onMenu(){h.state.rightMenuClicks++;h.state.menuOpen=true;},
    onOpt(){},onSave(){}
  });
  h.state.sidebarLinks=[r.a];
  h.state.menus=[wrongMenu];
  const ok=await h.rename(h.target,"WORKER_GPT_I",async()=>true);
  assert.equal(ok,false);
  assert.equal(h.state.rightMenuClicks,1);
  assert.equal(h.state.wrongOptionClicks,0);
});

test("M187-B2: unbound visible menu with denied authority at await 2 must fail closed without dispatching Escape to unrelated menu",async()=>{
  const h=m185Harness();
  let wrongMenuCancels=0;
  const wrongMenu=h.makeNode("",{},{id:"unrelated-menu",isConnected:true,
    querySelectorAll:()=>[h.makeNode("Redenumește",{},{click(){h.state.wrongOptionClicks++;}})],
    dispatchEvent(ev){if(ev?.key==="Escape")wrongMenuCancels++;}});
  const r=h.buildRow({
    href:base+"/c/new",depth:4,
    rowAttrs:{role:"group","aria-label":"Confirmare rol NEXUS"},
    btnAttrs:{"aria-haspopup":"menu","aria-label":"Acțiuni pentru conversație"},
    getTitle:()=>h.state.targetTitle,
    onMenu(){h.state.rightMenuClicks++;h.state.menuOpen=true;},
    onOpt(){},onSave(){}
  });
  h.state.sidebarLinks=[r.a];
  h.state.menus=[wrongMenu];
  let authCall=0;
  const ok=await h.rename(h.target,"WORKER_GPT_I",async()=>{authCall++;return authCall!==2;});
  assert.equal(ok,false);
  assert.equal(h.state.wrongOptionClicks,0);
  assert.equal(wrongMenuCancels,0);
});

test("M187-B3: unlinked Rename dialog with incidental target URL anchor must not write input or mutate wrong title",async()=>{
  const h=m185Harness();
  let writes=0;
  const dlgInput={tagName:"INPUT",hidden:false,disabled:false,value:"Confirmare rol NEXUS",isConnected:true,
    getAttribute:()=>null,getClientRects:()=>[{}],focus(){},dispatchEvent(){}};
  const anchor=h.makeNode("Confirmare rol NEXUS",{href:base+"/c/new"});
  const dlgSave=h.makeNode("Save",{},{click(){h.state.wrongSaveClicks++;h.state.wrongTitle=dlgInput.value;}});
  const dlg=h.makeNode("",{"aria-label":"Rename"},{
    isConnected:true,
    querySelectorAll:sel=>{
      if(sel==="a[href]") return [anchor];
      if(sel.startsWith("input")) return [dlgInput];
      if(sel==="button") return [dlgSave];
      return [];
    }
  });
  const r=h.buildRow({
    href:base+"/c/new",depth:4,
    rowAttrs:{role:"group","aria-label":"Confirmare rol NEXUS"},
    btnAttrs:{"aria-haspopup":"menu","aria-controls":"m187-menu","aria-label":"Acțiuni pentru conversație"},
    getTitle:()=>h.state.targetTitle,menuId:"m187-menu",
    onMenu(){h.state.rightMenuClicks++;h.state.menuOpen=true;},
    onOpt(){h.state.menuOpen=false;h.state.editorOpen=true;},
    onSave(){}
  });
  h.state.sidebarLinks=[r.a];
  h.state.menus=[r.menu];
  h.state.dialogs=[dlg];
  const origFocus=dlgInput.focus;
  dlgInput.focus=()=>{writes++;origFocus();};
  const ok=await h.rename(h.target,"WORKER_GPT_I",async()=>true);
  assert.equal(ok,false);
  assert.equal(writes,0);
  assert.equal(h.state.wrongSaveClicks,0);
  assert.equal(h.state.wrongTitle,"Confirmare rol NEXUS");
});

test("M187-B4: synchronous focus handler invalidating input/ownership before setter must abort setter, input, change, Save and Escape",async()=>{
  const h=m185Harness();
  const events=[];
  const otherLink=h.makeNode("",{href:base+"/c/other"});
  const r=h.buildRow({
    href:base+"/c/new",depth:4,
    rowAttrs:{role:"group","aria-label":"Confirmare rol NEXUS"},
    btnAttrs:{"aria-haspopup":"menu","aria-controls":"m187-menu","aria-label":"Acțiuni pentru conversație"},
    getTitle:()=>h.state.targetTitle,menuId:"m187-menu",
    onMenu(){h.state.rightMenuClicks++;h.state.menuOpen=true;},
    onOpt(inp){h.state.menuOpen=false;h.state.editorOpen=true;inp._open=true;inp.value=h.state.targetTitle;},
    onSave(v){h.state.wrongSaveClicks++;h.state.wrongTitle=v;}
  });
  let focused=false,setterVal=r.input.value;
  r.input.focus=()=>{
    focused=true;
    events.push("focus");
    r.input.isConnected=false;
    r.row.querySelectorAll=sel=>sel==="a[href]"?[otherLink]:[];
  };
  r.input.dispatchEvent=ev=>events.push(ev?.key||ev?.type||"ev");
  Object.defineProperty(r.input,"value",{
    get:()=>setterVal,
    set(v){if(focused)events.push("set:"+v);setterVal=v;},
    configurable:true
  });
  h.state.sidebarLinks=[r.a];
  h.state.menus=[r.menu];
  const ok=await h.rename(h.target,"WORKER_GPT_I",async()=>true);
  assert.equal(ok,false);
  assert.deepEqual(events,["focus"]);
  assert.equal(h.state.wrongSaveClicks,0);
  assert.equal(h.state.wrongTitle,"Confirmare rol NEXUS");
});

test("M187-B5: synchronous input handler invalidating ownership before change event must abort change, Save and Escape",async()=>{
  const h=m185Harness();
  const events=[];
  const otherLink=h.makeNode("",{href:base+"/c/other"});
  const r=h.buildRow({
    href:base+"/c/new",depth:4,
    rowAttrs:{role:"group","aria-label":"Confirmare rol NEXUS"},
    btnAttrs:{"aria-haspopup":"menu","aria-controls":"m187-menu","aria-label":"Acțiuni pentru conversație"},
    getTitle:()=>h.state.targetTitle,menuId:"m187-menu",
    onMenu(){h.state.rightMenuClicks++;h.state.menuOpen=true;},
    onOpt(inp){h.state.menuOpen=false;h.state.editorOpen=true;inp._open=true;inp.value=h.state.targetTitle;},
    onSave(v){h.state.wrongSaveClicks++;h.state.wrongTitle=v;}
  });
  r.input.focus=()=>events.push("focus");
  r.input.dispatchEvent=ev=>{
    const name=ev?.key||ev?.type||"ev";
    events.push(name);
    if(name==="input"){
      r.input.isConnected=false;
      r.row.querySelectorAll=sel=>sel==="a[href]"?[otherLink]:[];
    }
  };
  h.state.sidebarLinks=[r.a];
  h.state.menus=[r.menu];
  const ok=await h.rename(h.target,"WORKER_GPT_I",async()=>true);
  assert.equal(ok,false);
  assert.deepEqual(events,["focus","input"]);
  assert.equal(h.state.wrongSaveClicks,0);
  assert.equal(h.state.wrongTitle,"Confirmare rol NEXUS");
});
