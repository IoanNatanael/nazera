'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {spawnSync}=require('node:child_process');
const {createHash,webcrypto}=require('node:crypto');
const path=require('node:path');
const vm=require('node:vm');
const root=path.resolve(__dirname,'..');
function generate(){
  const p=spawnSync('python3',['-I','-S','-B','tools/operator_rehearsal/controlled_diagnostic_result_preview.py'],{
    cwd:root,encoding:'utf8',timeout:20000});
  assert.equal(p.status,0,p.stderr);assert.equal(p.stderr,'');return p.stdout;
}
let html;
function documentFixture(crypto=webcrypto){
  const nodes=new Map();
  const events=new Map(), windowEvents=new Map();
  const document={hidden:false,getElementById:id=>nodes.get(id),createElement:tag=>node(tag),
    addEventListener:(name,fn)=>events.set(name,fn)};
  const node=tag=>({tag,ownerDocument:document,hidden:false,textContent:'',value:'',
    children:[],attributes:{},selectionStart:0,selectionEnd:0,disabled:false,
    setAttribute(k,v){this.attributes[k]=v;},replaceChildren(...v){this.children=v;},
    append(...v){this.children.push(...v);},setSelectionRange(a,b){this.selectionStart=a;this.selectionEnd=b;}});
  for(const match of html.matchAll(/<([a-z][a-z0-9]*)[^<>]*\bid="([^"]+)"[^<>]*>/gi)){
    assert.equal(nodes.has(match[2]),false,'duplicate DOM id');nodes.set(match[2],node(match[1]));
  }
  const realm=vm.createContext({document,window:{addEventListener:(n,f)=>windowEvents.set(n,f)},TextEncoder,setTimeout,clearTimeout,crypto});
  const script=html.match(/<script>([\s\S]*?)<\/script>/)[1];
  vm.runInContext(script,realm);
  return {n:id=>nodes.get(id),document,events,windowEvents,realm};
}
test('actual experiment rerun and protected file readback generate exact single HTML',()=>{
  html=generate();assert.match(html,/connect-src 'none'/);
  const {realm,n}=documentFixture();
  const data=JSON.parse(vm.runInContext('JSON.stringify(visualFixtureData.diagnostic)',realm));
  const fs=require('node:fs');
  const source=fs.readFileSync(path.join(root,'docs/examples/nz532-g3-plc-reference/diagnostic_experiment.py'));
  const report=fs.readFileSync(path.join(root,'docs/examples/nz532-g3-plc-reference/diagnostic_results.md'));
  assert.equal(data.source_sha256,createHash('sha256').update(source).digest('hex'));
  assert.equal(data.artifact.sha256,createHash('sha256').update(report).digest('hex'));
  assert.equal(data.artifact.text,report.toString('utf8'));assert.equal(data.artifact.size,report.length);
  assert.equal(data.status,'NECONFIRMAT');assert.equal(data.operational_authority,false);
  assert.equal(n('diagnostic-card').hidden,true);
  for(const [tag,directive] of [['script','script-src'],['style','style-src']]){
    const body=html.match(new RegExp('<'+tag+'>([\\s\\S]*?)<\\/'+tag+'>'))[1];
    assert.ok(html.includes(directive+" 'sha256-"+createHash('sha256').update(body).digest('base64')+"'"));
  }
});
function selectResearch(n){n('project-conversations').children.find(x=>x.textContent==='Diagnostic G3-PLC').onclick();}
test('actual selected project conversation reveals negative result only on manual SHA check',async()=>{
  const {n}=documentFixture();selectResearch(n);
  assert.equal(n('diagnostic-card').hidden,false);assert.equal(n('diagnostic-report').hidden,true);
  await n('diagnostic-verify').onclick();
  const status=n('diagnostic-status').textContent;
  assert.match(status,/74.5% → 79.5%/);assert.match(status,/−1.5…\+10.5 pp, NECONFIRMAT/);
  assert.match(status,/congestie 95% → 60%/);assert.match(status,/hardware NOT_RUN/);
  assert.equal(n('diagnostic-report').hidden,false);assert.match(n('diagnostic-report').textContent,/NOT_RUN/);
  n('project-list').children[1].onclick();assert.equal(n('diagnostic-card').hidden,true);
  assert.equal(n('diagnostic-report').textContent,'');
});
test('tampered report is refused even with matching declared hash',async()=>{
  const {n,realm}=documentFixture();
  vm.runInContext("visualFixtureData.diagnostic.artifact.text+='x';visualFixtureData.diagnostic.artifact.size++",realm);
  selectResearch(n);await n('diagnostic-verify').onclick();
  assert.match(n('diagnostic-status').textContent,/HOLD/);assert.equal(n('diagnostic-report').hidden,true);
});
test('selection generation, visibility, STOP and late hash result clear report',async()=>{
  let finish;
  const {n,document,events}=documentFixture({subtle:{digest:(...args)=>new Promise(resolve=>finish=()=>resolve(webcrypto.subtle.digest(...args)))}});
  selectResearch(n);const flight=n('diagnostic-verify').onclick();
  n('project-refresh').onclick();finish();await flight;
  assert.equal(n('diagnostic-report').hidden,true);assert.doesNotMatch(n('diagnostic-status').textContent,/74.5/);
  const again=n('diagnostic-verify').onclick();document.hidden=true;events.get('visibilitychange')();finish();await again;
  assert.equal(n('diagnostic-card').hidden,true);assert.equal(n('diagnostic-report').textContent,'');
  document.hidden=false;events.get('visibilitychange')();n('emergency-stop').onclick();
  assert.equal(n('diagnostic-card').hidden,true);assert.equal(n('diagnostic-verify').disabled,true);
});
