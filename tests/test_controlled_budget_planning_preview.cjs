'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {spawnSync}=require('node:child_process');
const {createHash}=require('node:crypto');
const path=require('node:path');
const vm=require('node:vm');
const root=path.resolve(__dirname,'..');
let html;
function fixture(){
  const nodes=new Map(),events=new Map(),windowEvents=new Map();
  const doc={hidden:false,getElementById:id=>nodes.get(id),createElement:tag=>node(tag),addEventListener:(k,f)=>events.set(k,f)};
  const node=tag=>({tag,textContent:'',disabled:false,children:[],append(...x){this.children.push(...x);},replaceChildren(...x){this.children=x;}});
  for(const [,tag,id] of html.matchAll(/<([a-z][a-z0-9]*)[^<>]*\bid="([^"]+)"[^<>]*>/gi))nodes.set(id,node(tag));
  const realm=vm.createContext({document:doc,window:{addEventListener:(k,f)=>windowEvents.set(k,f)}});
  vm.runInContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],realm);
  return {n:id=>nodes.get(id),doc,events,windowEvents,realm};
}
test('real typed V2 and historical SQLite generator emits bounded offline CSP artifact',()=>{
  const p=spawnSync('python3',['-I','-S','-B','tools/operator_rehearsal/controlled_budget_planning_preview.py'],{cwd:root,encoding:'utf8',timeout:20000});
  assert.equal(p.status,0,p.stderr);html=p.stdout;
  assert.match(html,/connect-src 'none'/);assert.doesNotMatch(html,/<script[^>]+src=|<link[^>]+href=/);
  for(const [tag,directive] of [['script','script-src'],['style','style-src']]){
    const body=html.match(new RegExp('<'+tag+'>([\\s\\S]*?)<\\/'+tag+'>'))[1];
    assert.ok(html.includes(directive+" 'sha256-"+createHash('sha256').update(body).digest('base64')+"'"));
  }
  const {realm,n}=fixture(),data=JSON.parse(vm.runInContext('JSON.stringify(budgetFixtureData)',realm));
  assert.equal(data.provider_usage,'NOT_RUN');assert.equal(data.production_admission,false);
  assert.deepEqual(data.scenarios.map(s=>s.stages.at(-1)),[
    {director:5,specialist:5,total_calls:10,reserved_tokens:327680,observed_tokens:1000},
    {director:6,specialist:6,total_calls:12,reserved_tokens:393216,observed_tokens:1200}]);
  assert.equal(data.history.jobs,5);assert.equal(n('rows').children.length,0);
});
test('manual selected budget table shows 2 to 5/6 and hard cap, no mixed project display',()=>{
  const {n}=fixture();
  for(const [button,last] of [['scenario3',5],['scenario4',6]]){
    n(button).onclick();assert.equal(n('rows').children.length,0);n('inspect').onclick();
    assert.match(n('status').textContent,new RegExp('2 → '+last+'; total '+last*2+'/'+last*2));
    const table=n('rows').children[0];assert.equal(table.children.at(-1).children[1].textContent,String(last));
    assert.match(n('rows').children[1].textContent,/FIX/);assert.match(n('rows').children[3].textContent,/HOLD/);
  }
  n('history').onclick();assert.equal(n('rows').children.length,0);n('inspect').onclick();
  assert.match(n('status').textContent,/ADVISORY_ONLY/);const table=n('rows').children[0];
  assert.deepEqual(table.children[1].children.map(x=>x.textContent),['Observat P90','4','640','80']);
  assert.deepEqual(table.children[2].children.map(x=>x.textContent),['Rezervat P90','4','131072','720']);
});
test('malformed/cross-scope tamper refuses summary',()=>{
  for(const expr of ['budgetFixtureData.scenarios[0].global_cap=99','budgetFixtureData.scenarios[0].project="f".repeat(32)','budgetFixtureData.history.hard.calls=100','budgetFixtureData.production_admission=true']){
    const {n,realm}=fixture();n('scenario3').onclick();vm.runInContext(expr,realm);n('inspect').onclick();
    assert.match(n('status').textContent,/HOLD/);assert.equal(n('rows').children.length,0);
  }
});
test('STOP and visibility invalidate selection; no resuming stopped fixture',()=>{
  const {n,doc,events}=fixture();n('scenario4').onclick();n('inspect').onclick();
  doc.hidden=true;events.get('visibilitychange')();assert.equal(n('rows').children.length,0);
  doc.hidden=false;events.get('visibilitychange')();n('inspect').onclick();assert.equal(n('rows').children.length,0);
  n('scenario4').onclick();n('inspect').onclick();n('stop').onclick();
  assert.match(n('status').textContent,/STOP/);assert.equal(n('rows').children.length,0);
  n('scenario3').onclick();n('inspect').onclick();assert.equal(n('rows').children.length,0);
});
