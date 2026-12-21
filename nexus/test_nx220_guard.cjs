"use strict";
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const source = fs.readFileSync(path.join(__dirname,"browser_bridge/content.js"),"utf8")
  .replace("  setTimeout(createBar, 1500);", "  globalThis.guard = {observeGuard, guardClock, positiveEvidence};");
const page = "https://chatgpt.com/c/fixture";
function fixture() {
  const storage = new Map();
  const state = {now:0, models:["Instant"], levels:["Instant"], notices:[], editor:{closest:()=>null}};
  const ctx = {URL, location:{href:page}, performance:{now:()=>state.now}, Date:{now:()=>state.now},
    sessionStorage:{getItem:k=>storage.get(k), setItem:(k,v)=>storage.set(k,v),removeItem:k=>storage.delete(k)},
    document:{
      querySelector:s=>s==="#prompt-textarea" ? state.editor : null,
      querySelectorAll:s=>(s.includes("model-switcher") ? state.models :
        s.startsWith('[data-testid="reasoning-effort"]') ? state.levels :
        s.includes("alertdialog") ? state.notices : []).map(x=>typeof x==="string"?{innerText:x,tagName:"BUTTON",getAttribute:k=>({"aria-pressed":"true","aria-controls":"prompt-textarea"})[k]}:x)
    }};
  vm.runInNewContext(source,ctx);
  return Object.assign(state,{ctx, read:(...args)=>ctx.guard.observeGuard(page,...args), clock:ctx.guard.guardClock});
}
test("Instant, exact origin, visible selector, usable editor",()=>{
  const f=fixture();
  assert.equal(f.read().admitted,true);
  f.ctx.location.href=page+"2";
  assert.equal(f.read().block_reason,"IDENTITY");
  f.ctx.location.href=page;
  f.editor.disabled=true;
  assert.equal(f.read().admitted,false);
});
for (const level of ["Medium","High","Extra High","Pro","Thinking","Auto","Foarte ridicată"]) {
  test("reject "+level+" on independent effort control",()=>{
    const f=fixture();
    f.levels=[level];
    assert.equal(f.read().block_reason,"REASONING");
    f.levels=["Instant"];
    assert.equal(f.read().admitted,false);
  });
}
test("unknown, absent, spoofed, disabled and multiple models fail closed",()=>{
  for (const models of [[],["Instant","Instant"],["Other Instant"],["GPT-5"],["Unrecognized"],
      [{innerText:"Instant",closest:()=>true}],[{innerText:"Instant",disabled:true}],
      [{innerText:"Instant",getAttribute:k=>k==="title"?"Pro":null}]]) {
    const f=fixture();f.models=models;assert.equal(f.read().admitted,false);
  }
});
test("quota signals, ambiguous notice and opaque reset",()=>{
  for(const [text,kind] of [["Usage limit reached","EXHAUSTED"],["Conversation locked","LOCKED"],
    ["Upgrade plan","UPGRADE"],["Purchase more credits","CREDITS"],["Temporarily unavailable","TEMPORARY"],
    ["Unclassified restriction","UNKNOWN"]]) {
    const f=fixture();f.notices=[text];
    assert.equal(f.read().quota_state,kind);
    assert.equal(f.read(null,false,true).admitted,false);
  }
  const f=fixture();f.notices=["Usage limit reached. Resets at 12:30"];
  assert.equal(f.read().reset_display,"12:30");
  f.now=86400000;
  assert.equal(f.read().admitted,false);
  f.notices=[];
  assert.equal(f.read().block_reason,"RECHECK_REQUIRED");
  assert.equal(f.read(null,false,true).admitted,false);
  assert.equal(f.read(null,false,f.ctx.guard.positiveEvidence).admitted,true);
  assert.equal(f.clock.unobserved_ms,86400000);
});
test("message content cannot act as a quota banner",()=>{
  const f=fixture();f.notices=[{innerText:"upgrade",closest:()=>true}];
  assert.equal(f.read().admitted,true);
});
test("six synthetic hours with a 30 minute hold and an explicit recheck",()=>{
  const f=fixture();
  let ready=0;
  for(let second=0;second<=21600;second+=3){
    f.now=second*1000;
    f.notices=second>=7200 && second<8700?["Quota reached"]:[];
    const obs=f.read(null,false,second===9000 && f.ctx.guard.positiveEvidence);
    assert.equal(obs.admitted,second<7200 || second>=9000);
    if(second<21600 && obs.admitted) ready++;
  }
  assert.equal(ready,6600);
  assert.equal(f.clock.ready_ms,19800000);
  assert.equal(f.clock.standby_ms,1800000);
  assert.equal(f.clock.unobserved_ms,0);
});
test("R1 rejects unbound, contradictory, translated and disabled selector fixtures",()=>{
  const attrs={"aria-controls":"prompt-textarea","aria-pressed":"true"};
  for(const change of [{"aria-pressed":"false"},{"aria-controls":"other"},{"aria-label":"Unknown"},
                       {title:"Raționament mediu"},{"data-model":"other"},{"data-value":"Auto"}]){
    const f=fixture();
    f.models=[{innerText:"Instant",tagName:"BUTTON",getAttribute:k=>({...attrs,...change})[k]}];
    assert.equal(f.read().admitted,false);
  }
  for(const setup of [f=>f.levels=[],f=>f.editor.closest=s=>s.includes("inert")?{}:null,
                      f=>f.editor.getAttribute=k=>k==="contenteditable"?"false":null,
                      f=>f.models=[{innerText:"Instant"}]]) {
    const f=fixture();setup(f);assert.equal(f.read().admitted,false);
  }
});
