'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const src=fs.readFileSync('static/ui.js','utf8');
const code=src.slice(src.indexOf('async function refreshMissions()'),src.indexOf('async function openMission('))+
  src.slice(src.indexOf('async function render(id)'),src.indexOf("$('new').onclick"));
const node=(tag='div',text='')=>({tag,textContent:String(text??''),children:[],style:{},hidden:false,
  append(...x){this.children.push(...x)},replaceChildren(...x){this.children=[...x]},
  get firstChild(){return this.children[0]}});
const nodes=new Map(),$=id=>{if(!nodes.has(id))nodes.set(id,node(id));return nodes.get(id)};
const entry=(root,title,desc,status)=>{const r=node('div'),c=node('div',title);c.append(node('small',desc),node('small',status));r.append(c);root.append(r);return r};
const calls=[],opened=[],errors=[],downloads=[];
const mid='a'.repeat(12),old='b'.repeat(12),token='c'.repeat(64),logical='classic-task-'+'d'.repeat(64),handle='artifact-v1-'+'e'.repeat(64);
const tasks=[{id:'a',title:'work',provider:'gemini',deps:[],kind:'work',status:'done',prompt:'work'},
             {id:'b',title:'review',provider:'gemini',deps:['a'],kind:'review',status:'done',prompt:'review',review:{verdict:'revise'}}];
const plain={id:old,title:'fixture',goal:'synthetic',mode:'live',status:'interrupted',tasks,events:[],artifacts:[],models:[],budget:5};
const successor={...plain,id:mid,status:'approval',revision:{logical_id:logical,historical_id:old,current_id:mid,history:[{state:'REVISE'},{state:'HOLD'}],
                    remaining:{calls:2},routes:['gemini:a','gemini:c'],start_approval:token}};
let current=successor,yes=false;
const ctx={$:nodeId=>$(nodeId),el:node,entry,shortTitle:m=>m.title,labels:{},identity:{agent:'synthetic'},
  selected:mid,activeMission:null,configMission:null,
  confirm:()=>yes,err:x=>errors.push(x),openMission:async id=>opened.push(id),
  downloadFile:async(path,name)=>downloads.push([path,name]),
  api:async(path,body)=>{calls.push([path,body]);if(body===undefined)return path==='/api/missions'?[current]:current;
    if(path.endsWith('/revision-preview'))return {proposal_sha256:token,successor:mid};
    if(path.endsWith('/revision-prepare'))return successor;
    if(path.endsWith('/revision-start'))return successor;throw Error('unexpected path');}};
vm.createContext(ctx);vm.runInContext(code,ctx);
function find(root,text){if(root.textContent===text)return root;for(const child of root.children||[]){const result=find(child,text);if(result)return result}}
(async()=>{
  await ctx.render(mid);
  assert.equal($('count').textContent,'1 sarcină logică · HOLD');
  assert($('approve').hidden&&$('retry').hidden&&$('datasets').hidden&&$('mission-config').hidden);
  assert(find($('tasks'),'Versiuni și dovezi'));
  const start=find($('tasks'),'Aprobă pornirea versiunii 2');assert(start);
  await start.onclick();assert.equal(calls.filter(c=>c[0].endsWith('revision-start')).length,0);
  yes=true;await start.onclick();
  assert.equal(calls.find(c=>c[0].endsWith('revision-start'))[0],'/api/missions/'+mid+'/revision-start');
  assert.equal(calls.find(c=>c[0].endsWith('revision-start'))[1].approval,token);
  current={...successor,status:'done',revision:{...successor.revision,history:[{state:'REVISE'},{state:'PASS'}],start_approval:null},
           artifacts:[handle],artifact_names:{[handle]:'result.md'}};
  await ctx.render(mid);assert.equal($('count').textContent,'1 sarcină logică · PASS');assert(!find($('tasks'),'Aprobă pornirea versiunii 2'));
  find($('files'),'result.md').onclick({preventDefault(){}});assert.equal(downloads[0][0],'/api/missions/'+mid+'/files/'+handle);
  await ctx.refreshMissions();assert.equal($('missions').children.length,1);
  current=plain;ctx.selected=old;await ctx.render(old);
  const prep=find($('tasks'),'Pregătește revizuire B+');assert(prep);yes=false;await prep.onclick();
  assert.equal(calls.filter(c=>c[0].endsWith('revision-prepare')).length,0);
  yes=true;await prep.onclick();assert.equal(opened[0],mid);
  assert.equal(calls.find(c=>c[0].endsWith('revision-prepare'))[0],'/api/missions/'+old+'/revision-prepare');
  current={...plain,status:'approval',tasks:tasks.map(t=>({...t,status:'pending',review:undefined}))};await ctx.render(old);
  assert.equal($('approve').hidden,false);assert.equal($('count').textContent,'0 / 2 sarcini');assert.equal(errors.length,0);
  console.log('NZ262 UI VM PASS: identity, versions, explicit confirmation, history, opaque download, ordinary legacy');
})().catch(err=>{console.error(err);process.exitCode=1});
