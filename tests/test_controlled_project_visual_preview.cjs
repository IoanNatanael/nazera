'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {spawnSync}=require('node:child_process');
const {createHash}=require('node:crypto');
const path=require('node:path');
const vm=require('node:vm');
const root=path.resolve(__dirname,'..');
function generate(){
  const p=spawnSync('python3',['-I','-S','-B','tools/operator_rehearsal/controlled_project_visual_preview.py'],{
    cwd:root,encoding:'utf8',timeout:20000});
  assert.equal(p.status,0,p.stderr);assert.equal(p.stderr,'');return p.stdout;
}
let html;
function documentFixture(){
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
  const realm=vm.createContext({document,window:{addEventListener:(n,f)=>windowEvents.set(n,f)},TextEncoder,setTimeout,clearTimeout});
  const script=html.match(/<script>([\s\S]*?)<\/script>/)[1];
  vm.runInContext(script,realm);
  return {n:id=>nodes.get(id),document,events,windowEvents,realm};
}
test('real protected fixture generator emits offline single HTML with exact CSP hashes',()=>{
  html=generate();
  assert.match(html,/HOLD_CURRENT_START/);
  assert.match(html,/connect-src 'none'/);assert.match(html,/default-src 'none'/);
  for(const [tag,directive] of [['script','script-src'],['style','style-src']]){
    const body=html.match(new RegExp('<'+tag+'>([\\s\\S]*?)<\\/'+tag+'>'))[1];
    const hash=createHash('sha256').update(body).digest('base64');
    assert.ok(html.includes(directive+" 'sha256-"+hash+"'"));
  }
  assert.equal(/<script[^>]+src=|<link[^>]+href=/.test(html),false);
  assert.equal(/<iframe|<form|<input[^>]+type="file"/.test(html),false);
  assert.equal(html.includes('/tmp/nz556'),false);
});
test('exact generated script executes actual mounted component with real synthetic history, no provenance inventions',()=>{
  const {n,realm}=documentFixture();
  const data=JSON.parse(vm.runInContext('JSON.stringify(visualFixtureData)',realm));
  assert.equal(data.fixture,'VISUAL_PREVIEW_ONLY');
  assert.equal(data.projects.length,2);
  assert.equal(data.source.role,'user');
  assert.match(data.source.text,/mașină roșie cu jante aurii/);
  for(const p of data.projects)for(const c of p.conversations){
    assert.ok(c.messages.length>0);
    for(const m of c.messages)assert.deepEqual(Object.keys(m).sort(),['seq','text']);
  }
  assert.equal(n('project-heading').textContent,'Atlas');
  assert.equal(n('project-messages').children.length,2);
  assert.equal(n('project-messages').children[0].children[1].textContent,'Atlas: observație inițială.');
  assert.equal(n('preview-pin-card').hidden,false);
  const [,source,select,preview,confirm]=n('preview-pin').children;
  assert.equal(source.readOnly,true);assert.match(source.value,/mașină roșie cu jante aurii/);
  assert.equal(preview.hidden,true);assert.equal(confirm.disabled,true);
  assert.equal(confirm.textContent,'Confirmă selecția (fără salvare)');
});
test('actual mount preview exact substring, explicit confirmation can never claim saved',async()=>{
  const {n}=documentFixture();
  const [,source,select,preview,confirm,,status]=n('preview-pin').children;
  const start=source.value.indexOf('mașină'),end=source.value.indexOf('aurii')+5;
  source.setSelectionRange(start,end);select.onclick();
  assert.equal(preview.textContent,'mașină roșie cu jante aurii');assert.equal(confirm.disabled,false);
  await confirm.onclick();
  assert.match(status.textContent,/HOLD/);assert.equal(confirm.disabled,true);assert.equal(select.disabled,true);
  assert.equal(preview.hidden,true);
});
test('switch project isolates rendered history/files and never enables pin for other historical note',()=>{
  const {n}=documentFixture();
  const oldFile=n('project-file-tree-rows').children[0].children[0];
  oldFile.onclick();
  assert.equal(n('project-file-text-body').textContent,'Atlas: 12 V.\n');
  n('project-list').children[1].onclick();
  assert.equal(n('project-heading').textContent,'Lumen');
  assert.equal(n('project-messages').children[0].children[1].textContent,'Lumen: observație inițială.');
  assert.equal(n('preview-pin-card').hidden,true);
  assert.equal(n('project-file-text-panel').hidden,true);
  oldFile.onclick();assert.equal(n('project-file-text-panel').hidden,true);
  n('project-file-tree-rows').children[0].children[0].onclick();
  assert.equal(n('project-file-text-body').textContent,'Lumen: 24 V.\n');
  n('project-list').children[0].onclick();
  assert.equal(n('project-heading').textContent,'Atlas');
  assert.equal(n('preview-pin-card').hidden,false);
  n('project-conversations').children[1].onclick();
  assert.equal(n('project-conversation-heading').textContent,'Plan demo');
  assert.equal(n('preview-pin-card').hidden,true);
  assert.equal(n('project-messages').children[0].children[1].textContent,'Plan sintetic: verificare offline.');
});
test('session renew, generation change, visibility and STOP invalidate pending selection',async()=>{
  const {n,document,events}=documentFixture();
  const [,source,select,preview,confirm]=n('preview-pin').children;
  const choose=()=>{source.setSelectionRange(0,4);select.onclick();assert.equal(confirm.disabled,false);};
  choose();n('project-refresh').onclick();
  assert.equal(confirm.disabled,true);assert.equal(preview.hidden,true);assert.equal(source.selectionEnd,0);
  choose();document.hidden=true;events.get('visibilitychange')();
  assert.equal(confirm.disabled,true);assert.equal(source.value,'');
  document.hidden=false;events.get('visibilitychange')();choose();
  n('emergency-stop').onclick();
  assert.equal(n('preview-pin-card').hidden,true);
  assert.equal(n('project-messages').children.length,0);
  assert.equal(n('project-file-tree-rows').children.length,0);
  assert.equal(n('project-refresh').disabled,true);
  assert.equal(n('emergency-stop').disabled,true);
  assert.match(n('security-state').textContent,/STOP preview.*HOLD_CURRENT_START/);
  n('project-list').children[1].onclick();assert.equal(n('project-heading').textContent,'Atlas');
  await confirm.onclick();assert.equal(confirm.disabled,true);
});
test('pagehide discards fixture selection and never resumes',()=>{
  const {n,windowEvents}=documentFixture();
  const [,source,select,preview,confirm]=n('preview-pin').children;
  source.setSelectionRange(0,6);select.onclick();assert.equal(confirm.disabled,false);
  windowEvents.get('pagehide')();assert.equal(confirm.disabled,true);assert.equal(preview.hidden,true);assert.equal(source.value,'');
});
