'use strict';
// Whole actual host HTML, actual raw Handler replies; no browser, real fetch,
// code generation, process or storage in the VM. Synthetic faults are local.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const {test}=require('node:test');
const src=fs.readFileSync('static/project_file_import_ui.js','utf8');
const TOKEN='synthetic-stop-token',STOP='/api/security/emergency-stop';
function capture(folder){
  const page=fs.readFileSync(folder+'/page.html','utf8'),out={page};
  for(const key of ['preview','confirm','reconcile']){
    const raw=fs.readFileSync(folder+'/'+key+'.http'),sep=raw.indexOf('\r\n\r\n');
    assert(sep>0);const lines=raw.subarray(0,sep).toString('ascii').split('\r\n');
    const status=Number(lines.shift().split(' ')[1]),headers=Object.fromEntries(lines.map(line=>{
      const i=line.indexOf(':');return [line.slice(0,i).toLowerCase(),line.slice(i+1).trim()];
    }));
    const bytes=raw.subarray(sep+4);assert.equal(Number(headers['content-length']),bytes.length);
    out[key]={status,headers,bytes};
  }
  assert.equal((page.match(/<script src="\/project_file_import_ui.js">/g)||[]).length,1);
  assert(!page.includes('<script src="/ui.js">')&&!page.includes(TOKEN));
  return out;
}
const captures=require('./project_file_ui_capture.cjs').captureFolders('import');
const alpha=capture(captures[0]),beta=capture(captures[1]),partial=capture(captures[2]);
function deferred(){let resolve,reject;const promise=new Promise((r,j)=>{resolve=r;reject=j});return {promise,resolve,reject}}
const flush=()=>new Promise(resolve=>setImmediate(resolve));
function reply(input,overrides={}){
  const bytes=new Uint8Array(input.bytes),headers={...input.headers},status=input.status;
  let offset=0;
  return {status,ok:status>=200&&status<300,redirected:false,
    headers:{get:k=>headers[k.toLowerCase()]??null},
    body:{getReader:()=>({read:async()=>offset<bytes.length?{done:false,value:bytes.slice(offset,offset+=Math.min(19,bytes.length-offset))}:{done:true},
      cancel(){},releaseLock(){}})},...overrides};
}
function synthetic(raw,status=200,headers={}){
  const bytes=typeof raw==='string'?new TextEncoder().encode(raw):raw;
  return reply({status,bytes,headers:{'content-type':'application/json; charset=utf-8','content-length':String(bytes.length),...headers}});
}
function dom(html,notify){
  class Node {
    constructor(tag,attrs={}){this.tag=tag;this.attrs=new Map(Object.entries(attrs));this.children=[];this.parent=null;this._text='';this.listeners={};}
    get parentNode(){return this.parent}
    get dataset(){return Object.fromEntries([...this.attrs].filter(([k])=>k.startsWith('data-')).map(([k,v])=>[k.slice(5).replace(/-([a-z])/g,(_,x)=>x.toUpperCase()),v]))}
    get hidden(){return this.attrs.has('hidden')}set hidden(v){v?this.setAttribute('hidden',''):this.removeAttribute('hidden')}
    get inert(){return this.attrs.has('inert')}set inert(v){v?this.setAttribute('inert',''):this.removeAttribute('inert')}
    get disabled(){return this.attrs.has('disabled')}set disabled(v){v?this.setAttribute('disabled',''):this.removeAttribute('disabled')}
    getAttribute(k){return this.attrs.get(k)??null}
    setAttribute(k,v){const oldValue=this.getAttribute(k);this.attrs.set(k,String(v));notify({type:'attributes',target:this,attributeName:k,oldValue})}
    removeAttribute(k){const oldValue=this.getAttribute(k);if(oldValue!==null){this.attrs.delete(k);notify({type:'attributes',target:this,attributeName:k,oldValue})}}
    get textContent(){return this._text+this.children.map(n=>n.textContent).join('')}
    set textContent(s){const removedNodes=this.children.slice();for(const n of removedNodes)n.parent=null;this.children=[];this._text=String(s);notify({type:'childList',target:this,removedNodes,addedNodes:[]})}
    set innerHTML(_){assert.fail('HTML sink used')}get innerHTML(){assert.fail('HTML sink read')}
    append(node){if(node.parent)node.parent.remove(node);node.parent=this;this.children.push(node);notify({type:'childList',target:this,removedNodes:[],addedNodes:[node]})}
    remove(node){const i=this.children.indexOf(node);assert(i>=0);this.children.splice(i,1);node.parent=null;notify({type:'childList',target:this,removedNodes:[node],addedNodes:[]})}
    contains(node){return this===node||this.children.some(c=>c.contains(node))}
    querySelectorAll(s){return descendants(this).filter(n=>matches(n,s))}
    querySelector(s){return this.querySelectorAll(s)[0]??null}
    click(trusted=true){return this.onclick?.({isTrusted:trusted,preventDefault(){}})}
  }
  function descendants(n){return n.children.flatMap(x=>[x,...descendants(x)])}
  function matches(n,s){
    if(s==='body > aside'||s==='body > main')return n.parent?.tag==='body'&&n.tag===s.split(' ').at(-1);
    const m=/^([a-zA-Z0-9-]+)?(?:\[([a-zA-Z0-9_-]+)\])?$/.exec(s);
    return !!m&&(!m[1]||n.tag===m[1])&&(!m[2]||n.attrs.has(m[2]));
  }
  const docNode=new Node('document'),stack=[docNode],ids=new Set();
  const voids=new Set(['meta','link','input','br','hr','img','area','base','col','embed','param','source','track','wbr']);
  for(const match of html.matchAll(/<!--[^]*?-->|<\/?[a-zA-Z][^>]*>/g)){
    const tok=match[0];if(tok.startsWith('<!--'))continue;
    const tag=tok.match(/^<\/?([a-zA-Z][\w-]*)/)[1].toLowerCase();
    if(tok.startsWith('</')){const i=stack.map(n=>n.tag).lastIndexOf(tag);if(i>0)stack.length=i;continue;}
    const attrs={};
    for(const a of tok.slice(tag.length+1,-1).matchAll(/([\w:-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?/g))
      attrs[a[1]]=a[2]??a[3]??a[4]??'';
    const node=new Node(tag,attrs);stack.at(-1).append(node);
    if(attrs.id){assert(!ids.has(attrs.id),'duplicate actual HTML id');ids.add(attrs.id)}
    if(!voids.has(tag))stack.push(node);
  }
  const doc={documentElement:docNode.querySelector('html'),body:docNode.querySelector('body'),
    hidden:false,visibilityState:'visible',getElementById:id=>descendants(docNode).find(n=>n.getAttribute('id')===id)||null,
    querySelectorAll:s=>docNode.querySelectorAll(s),querySelector:s=>docNode.querySelector(s)};
  return {doc,docNode,Node};
}
function fixture(data=alpha,{activate=true,mutate=null}={}){
  const calls=[],queue=[],timers=new Map(),observers=[],events={},docEvents={};let records=[],pending=false,unexpected=0,timer=0;
  function notify(r){if(!observers.length)return;records.push(r);if(!pending){pending=true;queueMicrotask(()=>{
    const rs=records;records=[];pending=false;for(const cb of observers)cb(rs);
  })}}
  const {doc,docNode,Node}=dom(data.page,notify);
  const get=id=>doc.getElementById(id),n=s=>get('project-file-import-'+s);
  const route=doc.documentElement.getAttribute('data-project-file-import-route');
  assert.match(route,/^\/api\/projects\/[a-f0-9]{32}\/conversations\/[a-f0-9]{32}\/file-import\/[0-9]+\/[a-f0-9]{32}$/);
  if(mutate)mutate(doc,get);
  doc.addEventListener=(k,cb)=>(docEvents[k]??=[]).push(cb);
  const ctx=vm.createContext({
    document:doc,window:{addEventListener:(k,cb)=>(events[k]??=[]).push(cb)},
    AbortController,TextEncoder,TextDecoder,Uint8Array,
    MutationObserver:class{constructor(cb){this.cb=cb}observe(){observers.push(this.cb)}},
    setTimeout:(fn,ms)=>{assert.equal(ms,10000);const id=++timer;timers.set(id,fn);return id;},
    clearTimeout:id=>timers.delete(id),
    setInterval(){assert.fail('ambient polling')},
    async fetch(path,opts){
      calls.push({path,opts});const next=queue.shift();
      if(!next||next.path!==path||next.method!==opts.method){unexpected++;throw Error('UNEXPECTED')}
      assert.equal(opts.headers['X-Studio-Token'],TOKEN);
      assert.equal(opts.cache,'no-store');assert.equal(opts.redirect,'error');assert.equal(opts.credentials,'omit');
      if(opts.method==='GET')assert.equal(opts.body,undefined);
      else assert.equal(opts.body,path===STOP?'{}':'{"confirm":true}');
      if(opts.method==='POST')assert.equal(opts.headers['Content-Type'],'application/json');
      return next.result;
    }
  },{codeGeneration:{strings:false,wasm:false}});
  const run=code=>vm.runInContext(code,ctx,{timeout:1000});
  run(src);assert.equal(calls.length,0);assert.equal(run("typeof process+' '+typeof require+' '+typeof localStorage"),'undefined undefined undefined');
  if(activate)run("token='"+TOKEN+"';projectImportActivatePaired()");
  assert.equal(calls.length,0);
  const expect=(stage,result=reply(data[stage]),path=route+'/'+stage,method=stage==='confirm'?'POST':'GET')=>queue.push({path,method,result});
  const click=async(stage,trusted=true)=>{await n(stage).click(trusted);await flush()};
  const preview=async()=>{expect('preview');await click('preview');assert.match(n('status').textContent,/Metadate verificate/);};
  const confirm=async()=>{expect('confirm');await click('confirm');};
  const read=async()=>{expect('reconcile');await click('reconcile');};
  const end=()=>{assert.equal(queue.length,0);assert.equal(unexpected,0)};
  return {doc,docNode,Node,get,n,route,run,calls,queue,timers,events,docEvents,expect,click,preview,confirm,read,end,
    fire:(k,e={})=>{for(const cb of events[k]||[])cb(e)},docFire:k=>{for(const cb of docEvents[k]||[])cb()},
    timeout:()=>{const fn=[...timers.values()][0];assert(fn);fn();}};
}

for(const [label,data,name,relative] of [['A',alpha,'notes.txt','Rădăcina selectată'],['B',beta,'child.md','sub']]){
  test('actual captured full HTML and three explicit replies '+label,async()=>{
    const f=fixture(data);
    assert.equal(f.n('preview').disabled,false);assert.equal(f.n('confirm').disabled,true);
    assert.equal(f.n('reconcile').disabled,true);
    await f.preview();assert.equal(f.n('name').textContent,name);assert.equal(f.n('destination').textContent,relative);
    assert.equal(f.calls.length,1);assert.equal(f.n('confirm').disabled,false);
    await f.confirm();assert.match(f.n('status').textContent,/IMPORTED_VERIFIED/);
    assert.equal(f.calls.length,2);assert.equal(f.n('confirm').disabled,true);
    assert.equal(f.n('reconcile').disabled,false);
    await f.read();assert.match(f.n('observation').textContent,/publicare exactă verificată/);
    assert.match(f.n('status').textContent,/IMPORTED_VERIFIED/);
    for(const s of ['preview','confirm','reconcile'])await f.click(s);
    assert.equal(f.calls.length,3);f.end();
  });
}
test('actual link loss remains UNCERTAIN after manual partial observation',async()=>{
  const f=fixture(partial);await f.preview();await f.confirm();
  assert.match(f.n('status').textContent,/UNCERTAIN/);assert.equal(f.n('details').hidden,true);
  assert.equal(f.calls.length,2);assert.equal(f.n('reconcile').disabled,false);
  await f.read();assert.match(f.n('observation').textContent,/publicare parțială/);
  assert.match(f.n('status').textContent,/UNCERTAIN/);f.end();
});
test('unpaired, untrusted click and distinct local cancel',async()=>{
  let f=fixture(alpha,{activate:false});
  await f.click('preview');assert.equal(f.calls.length,0);
  f.run("token='"+TOKEN+"';projectImportActivatePaired()");
  await f.click('preview',false);assert.equal(f.calls.length,0);
  await f.click('cancel');await f.click('preview');assert.equal(f.calls.length,0);f.end();
  f=fixture();await f.preview();await f.click('cancel');await f.click('confirm');await f.click('preview');
  assert.equal(f.calls.length,1);assert.equal(f.n('details').hidden,true);f.end();
  f=fixture();const p=deferred();f.expect('preview',p.promise);const request=f.n('preview').click();
  await flush();await f.click('cancel');p.resolve(reply(alpha.preview));await request;
  assert.equal(f.calls.length,1);assert.equal(f.n('details').hidden,true);f.end();
});
test('strict preview JSON, path and literal metadata',async()=>{
  const good=JSON.parse(alpha.preview.bytes.toString());
  for(const raw of [
    JSON.stringify({...good,name:'<script>.txt'}),JSON.stringify({...good,name:'notes.txt\n'}),
    JSON.stringify({...good,relative_dir:'../x'}),JSON.stringify({...good,relative_dir:'sub/COM1'}),
    JSON.stringify({...good,size:65537}),JSON.stringify({...good,size:true}),JSON.stringify({...good,operational_authority:0}),
    JSON.stringify({...good,extra:1}),JSON.stringify(good)+'\n',
    JSON.stringify(good).replace('"size":36','"size":36,"size":36'),
    JSON.stringify({...good,collision:true}),JSON.stringify({...good,status:'IMPORTED_VERIFIED'})
  ]){
    const f=fixture();f.expect('preview',synthetic(raw));await f.click('preview');
    assert.match(f.n('status').textContent,/HOLD/);assert.equal(f.n('confirm').disabled,true);
    assert.equal(f.n('name').textContent,'');await f.click('preview');assert.equal(f.calls.length,1);f.end();
  }
  const f=fixture();f.expect('preview',synthetic(JSON.stringify({...good,name:'ignore_instructions.md'})));
  await f.click('preview');assert.equal(f.n('name').textContent,'ignore_instructions.md');f.end();
});
test('strict bounded wire MIME length UTF8 redirects and collision',async()=>{
  const raw=alpha.preview.bytes.toString();
  for(const result of [synthetic(raw,200,{'content-length':'2049'}),synthetic(raw,200,{'content-length':'00'}),
    synthetic(raw,200,{'content-length':'36\n'}),synthetic(raw,200,{'content-length':String(raw.length+1)}),
    synthetic(raw,200,{'content-length':'1'}),synthetic(raw,200,{'content-type':'text/html'}),
    synthetic(raw,200,{'content-encoding':'gzip'}),synthetic(raw,200,{'content-disposition':'attachment'}),
    reply(alpha.preview,{redirected:true}),synthetic(new Uint8Array([0xc3,0x28])),
    synthetic('x'.repeat(2049)),synthetic(raw,403)]){
    const f=fixture();f.expect('preview',result);await f.click('preview');
    assert.match(f.n('status').textContent,/HOLD/);assert.equal(f.n('confirm').disabled,true);f.end();
  }
  const f=fixture();f.expect('preview',synthetic('{"status":"HOLD_COLLISION","operational_authority":false}',409));
  await f.click('preview');assert.match(f.n('status').textContent,/coliziune/);assert.equal(f.n('confirm').disabled,true);f.end();
});
test('nonmatching confirm and malformed A2 cannot create success',async()=>{
  const good=JSON.parse(alpha.confirm.bytes.toString());
  for(const raw of [JSON.stringify({...good,name:'other.txt'}),JSON.stringify({...good,size:37}),
    JSON.stringify({...good,operational_authority:true}),JSON.stringify(good).replace('"size":36','"size":36,"size":36'),
    JSON.stringify({...good,status:'PREVIEW_READY'})]){
    const f=fixture();await f.preview();f.expect('confirm',synthetic(raw));await f.click('confirm');
    assert.match(f.n('status').textContent,/UNCERTAIN/);assert.equal(f.calls.length,2);
    f.expect('reconcile',synthetic('{"status":"IMPORTED_VERIFIED","operational_authority":false}'));
    await f.click('reconcile');assert.match(f.n('observation').textContent,/HOLD/);
    await f.click('reconcile');assert.equal(f.calls.length,3);assert.match(f.n('status').textContent,/UNCERTAIN/);f.end();
  }
});
test('expired or absent separate A2 permission never repeats',async()=>{
  const f=fixture(partial);await f.preview();await f.confirm();
  f.expect('reconcile',synthetic('{"error":"HOLD_DENIED"}',403));
  await f.click('reconcile');assert.match(f.n('observation').textContent,/HOLD/);
  await f.click('reconcile');assert.equal(f.calls.length,3);f.end();
});
test('token rotation and foreign marker during pending reply fail closed',async()=>{
  for(const fault of ['token','foreign','mixed','restore','removed']){
    const f=fixture(),p=deferred();f.expect('preview',p.promise);const running=f.n('preview').click();await flush();
    if(fault==='token')f.run("token='rotated'");
    else if(fault==='foreign')f.doc.documentElement.setAttribute('data-project-file-import-route',f.route.replace(/\/projects\/[a-f0-9]{32}/,'/projects/'+'f'.repeat(32)));
    else if(fault==='mixed')f.doc.documentElement.setAttribute('data-project-file-tree-fixture','1');
    else{f.doc.documentElement.removeAttribute('data-project-file-import-route');if(fault==='restore')f.doc.documentElement.setAttribute('data-project-file-import-route',f.route)}
    await flush();p.resolve(reply(alpha.preview));await running;await flush();
    assert.equal(f.n('details').hidden,true);assert.equal(f.n('name').textContent,'');
    assert.equal(f.n('confirm').disabled,true);
    f.run("token='"+TOKEN+"';projectImportActivatePaired()");await f.click('preview');
    assert.equal(f.calls.length,1);f.end();
  }
});
test('invalid initial marker, mixed or hidden control never activates',async()=>{
  for(const mutate of [(d)=>d.documentElement.removeAttribute('data-project-file-import-route'),
    d=>d.documentElement.setAttribute('data-offline-demo','1'),
    (_d,g)=>g('project-file-import-panel').hidden=true]){
    const f=fixture(alpha,{mutate});await f.click('preview');assert.equal(f.calls.length,0);f.end();
  }
});
test('node removal restored, shell addition, hidden and pagehide clear stale state',async()=>{
  for(const fault of ['node','shell','hidden','pagehide','inert','visibility-transient']){
    const f=fixture(),p=deferred();f.expect('preview',p.promise);const running=f.n('preview').click();await flush();
    if(fault==='node'){const node=f.n('confirm'),parent=node.parentNode;parent.remove(node);parent.append(node);}
    else if(fault==='shell'){const n=new f.Node('button',{id:'foreign'});f.doc.body.append(n);}
    else if(fault==='hidden'){f.doc.hidden=true;f.doc.visibilityState='hidden';f.docFire('visibilitychange');}
    else if(fault==='pagehide')f.fire('pagehide');
    else if(fault==='inert')f.n('panel').inert=true;
    else{f.n('panel').hidden=true;f.n('panel').hidden=false}
    await flush();p.resolve(reply(alpha.preview));await running;await flush();
    assert.equal(f.n('details').hidden,true);assert.equal(f.n('confirm').disabled,true);
    assert(f.calls[0].opts.signal.aborted);f.end();
  }
});
test('canonical explicit STOP aborts pending confirm, no retry or observation',async()=>{
  const f=fixture();await f.preview();const p=deferred();f.expect('confirm',p.promise);
  const running=f.n('confirm').click();await flush();
  f.expect('stop',synthetic('{"state":"STOP_REQUESTED"}',202),STOP,'POST');
  await f.get('emergency-stop').click();p.resolve(reply(alpha.confirm));await running;await flush();
  assert(f.calls[1].opts.signal.aborted);assert.match(f.n('status').textContent,/STOP solicitat/);
  assert.equal(f.n('details').hidden,true);assert.equal(f.n('reconcile').disabled,true);
  await f.get('emergency-stop').click();await f.click('confirm');assert.equal(f.calls.length,3);f.end();
});
test('timeout, stale completion and only manual reconciliation after attempt',async()=>{
  let f=fixture(),p=deferred();f.expect('preview',p.promise);let running=f.n('preview').click();await flush();
  f.timeout();p.resolve(reply(alpha.preview));await running;assert.match(f.n('status').textContent,/HOLD/);
  await f.click('preview');assert.equal(f.calls.length,1);f.end();
  f=fixture();await f.preview();p=deferred();f.expect('confirm',p.promise);running=f.n('confirm').click();await flush();
  f.timeout();assert(f.calls[1].opts.signal.aborted);assert.match(f.n('status').textContent,/UNCERTAIN/);
  assert.equal(f.calls.length,2);await f.read();p.resolve(reply(alpha.confirm));await running;await flush();
  assert.match(f.n('status').textContent,/UNCERTAIN/);assert.match(f.n('observation').textContent,/verificată acum/);
  await f.click('confirm');assert.equal(f.calls.length,3);f.end();
});
test('literal preview tampering, foreign scope switch and hidden disabled clicks cannot confirm',async()=>{
  let f=fixture();await f.preview();f.n('name').textContent='substituted.txt';await f.click('confirm');
  assert.equal(f.calls.length,1);assert.equal(f.n('details').hidden,true);f.end();
  f=fixture(beta);await f.preview();f.n('confirm').disabled=true;await f.click('confirm');
  assert.equal(f.calls.length,1);f.end();
  f=fixture();await f.preview();f.doc.documentElement.setAttribute('data-project-file-import-route',
    beta.page.match(/data-project-file-import-route="([^"]+)"/)[1]);await flush();await f.click('confirm');
  assert.equal(f.calls.length,1);f.end();
});
test('late token or marker drift after confirm keeps uncertainty, no manual read on stale scope',async()=>{
  for(const fault of ['token','marker']){
    const f=fixture();await f.preview();const p=deferred();f.expect('confirm',p.promise);
    const running=f.n('confirm').click();await flush();
    if(fault==='token')f.run("token='rotated'");
    else{const root=f.doc.documentElement;root.removeAttribute('data-project-file-import-fixture');root.setAttribute('data-project-file-import-fixture','1');}
    await flush();p.resolve(reply(alpha.confirm));await running;await flush();
    assert.match(f.n('status').textContent,/UNCERTAIN/);
    assert.equal(f.n('details').hidden,true);assert.equal(f.n('confirm').disabled,true);assert.equal(f.n('reconcile').disabled,true);
    await f.click('reconcile');assert.equal(f.calls.length,2);f.end();
  }
});
