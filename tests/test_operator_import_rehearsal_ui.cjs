'use strict';
// Entire actual locked/enrolled HTML and original wire bodies via anonymous
// trusted harness pipe only. No raw bearer persistence/logging.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const {test}=require('node:test');
const {webcrypto,createHash}=require('node:crypto');
const source=fs.readFileSync('static/project_file_import_ui.js','utf8');
// The historical synchronous fd 0 read waits forever if the producer
// never closes its pipe. Keep the actual anonymous capture contract, but
// bound both bytes and time and never echo a malformed bearer-bearing input.
const CAPTURE_BYTES=2*1024*1024,CAPTURE_MS=5000;
function readCapture(){
  return new Promise((resolve,reject)=>{
    const stream=process.stdin,chunks=[];let size=0,finished=false;
    const release=()=>{
      clearTimeout(timer);
      stream.removeListener('data',onData);
      stream.removeListener('end',onEnd);
      stream.removeListener('error',onError);
      stream.pause()
    };
    const fail=()=>{
      if(finished)return;finished=true;release();chunks.length=0;
      stream.destroy();reject(Error('HOLD_CAPTURE_INPUT'))
    };
    const onData=chunk=>{
      if(!Buffer.isBuffer(chunk)||size+chunk.length>CAPTURE_BYTES)return fail();
      size+=chunk.length;chunks.push(chunk)
    };
    const onError=()=>fail();
    const onEnd=()=>{
      if(finished)return;finished=true;release();
      try{
        if(!size)throw Error('empty');
        const raw=new TextDecoder('utf-8',{fatal:true}).decode(Buffer.concat(chunks));
        chunks.length=0;
        resolve(JSON.parse(raw))
      }catch{reject(Error('HOLD_CAPTURE_INPUT'))}
    };
    const timer=setTimeout(fail,CAPTURE_MS);
    if(stream.isTTY)return fail();
    stream.on('data',onData);stream.once('end',onEnd);stream.once('error',onError);stream.resume()
  })
}
readCapture().then(register).catch(()=>{console.error('HOLD_CAPTURE_INPUT');process.exitCode=1});
function register(input){
const decode=k=>Buffer.from(input[k],'base64');
function wire(key){
  const raw=decode(key),sep=raw.indexOf('\r\n\r\n');
  if(sep<=0)throw Error('wire');
  const lines=raw.subarray(0,sep).toString('ascii').split('\r\n');
  const status=Number(lines.shift().split(' ')[1]);
  const headers=Object.fromEntries(lines.map(l=>{const i=l.indexOf(':');return [l.slice(0,i).toLowerCase(),l.slice(i+1).trim()]}));
  const bytes=raw.subarray(sep+4);
  if(Number(headers['content-length'])!==bytes.length)throw Error('length');
  return {status,headers,bytes};
}
const locked=wire('locked'),page=wire('page'),pair=wire('pair');
const secret=JSON.parse(pair.bytes.toString()).token,challenge=decode('challenge').toString('ascii');
const prefix=/data-project-file-import-route="([^"]+)"/.exec(page.bytes.toString())[1];
function reply(input,overrides={}){
  const bytes=new Uint8Array(input.bytes),headers={...input.headers},status=input.status;
  let offset=0;
  return {status,ok:status>=200&&status<300,redirected:false,
    headers:{get:k=>headers[k.toLowerCase()]??null},
    body:{getReader:()=>({read:async()=>offset<bytes.length?{done:false,value:bytes.slice(offset,offset+=Math.min(19,bytes.length-offset))}:{done:true},
      cancel(){},releaseLock(){}})},...overrides};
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
    const exact=/^([a-zA-Z0-9-]+)\[([a-zA-Z0-9_-]+)="([^"]+)"\]$/.exec(s);
    if(exact)return n.tag===exact[1]&&n.getAttribute(exact[2])===exact[3];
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

function setup(){
  const observers=new Set(),docEvents={},events={},calls=[],queue=[],timers=new Map();
  let pending=false,records=[],timer=0;
  function notify(r){if(!observers.size)return;records.push(r);if(!pending){pending=true;queueMicrotask(()=>{
    const rs=records;records=[];pending=false;for(const cb of observers)cb(rs);
  })}}
  const {doc}=dom(locked.bytes.toString(),notify);
  doc.currentScript=doc.querySelector('script[src="/rehearsal/import/controller.js"]');
  doc.addEventListener=(k,cb)=>(docEvents[k]??=[]).push(cb);
  doc.removeEventListener=(k,cb)=>{docEvents[k]=(docEvents[k]??[]).filter(fn=>fn!==cb)};
  const window={addEventListener:(k,cb)=>(events[k]??=[]).push(cb),
    removeEventListener:(k,cb)=>{events[k]=(events[k]??[]).filter(fn=>fn!==cb)}};
  const ctx=vm.createContext({document:doc,window,AbortController,TextEncoder,TextDecoder,Uint8Array,
    crypto:webcrypto,MutationObserver:class{constructor(cb){this.cb=cb}observe(){observers.add(this.cb)}disconnect(){observers.delete(this.cb)}},
    setTimeout:(fn,ms)=>{if(ms!==10000)throw Error('timeout');timers.set(++timer,fn);return timer},
    clearTimeout:id=>timers.delete(id),setInterval(){throw Error('poll')},
    async fetch(path,opts){
      calls.push(path);
      const next=queue.shift();
      if(!next||next.path!==path||next.method!==opts.method||opts.cache!=='no-store'||opts.redirect!=='error'||opts.credentials!=='omit')throw Error('unexpected request');
      if(path.endsWith('/pair')){
        if(opts.body!==JSON.stringify({code:challenge})||opts.headers['X-Studio-Token']!==undefined)throw Error('pair shape');
      }else if(opts.headers['X-Studio-Token']!==secret)throw Error('token mismatch');
      return next.result;
    }
  },{codeGeneration:{strings:false,wasm:false}});
  const get=id=>doc.getElementById(id),n=s=>get('project-file-import-'+s);
  vm.runInContext(source,ctx,{timeout:1000});assert.equal(calls.length,0);
  const expect=(path,method,key,result=reply(wire(key)))=>queue.push({path,method,result});
  async function submit(){get('pairing-code').value=challenge;await get('pairing-form').onsubmit({isTrusted:true,preventDefault(){}});}
  async function pairNow(){
    expect('/rehearsal/import/pair','POST','pair');expect('/rehearsal/import','GET','page');await submit();
    if(doc.documentElement.getAttribute('data-project-file-import-route')!==prefix)throw Error('enrollment HOLD');
  }
  return {doc,get,n,calls,queue,expect,submit,pairNow,events,timers};
}
test('real locked page, actual pair/enrolled wire and explicit captured C operations',async()=>{
  assert.equal(wire('css').status,200);assert.equal(wire('js').status,200);
  assert(wire('js').bytes.equals(Buffer.from(source)));
  for(const name of ['css','js']){
    const sri='sha256-'+createHash('sha256').update(wire(name).bytes).digest('base64');
    assert(locked.bytes.includes(Buffer.from('integrity="'+sri+'"')));
    assert(page.bytes.includes(Buffer.from('integrity="'+sri+'"')));
  }
  assert(locked.headers['content-security-policy'].includes("default-src 'none'"));
  assert(!locked.headers['content-security-policy'].includes('unsafe-inline'));
  assert.equal(locked.headers['cache-control'],'no-store');
  const f=setup();await f.pairNow();
  assert.equal(f.calls.length,2);assert.equal(f.n('preview').disabled,false);
  assert.equal(f.n('confirm').disabled,true);
  f.expect(prefix+'/preview','GET','preview');await f.n('preview').click();
  assert.match(f.n('status').textContent,/Metadate verificate/);
  f.expect(prefix+'/confirm','POST','confirm');await f.n('confirm').click();
  assert.match(f.n('status').textContent,wire('confirm').status===200?/IMPORTED_VERIFIED/:/UNCERTAIN/);
  f.expect(prefix+'/reconcile','GET','reconcile');await f.n('reconcile').click();
  assert.match(f.n('observation').textContent,wire('confirm').status===200?/publicare exactă verificată/:/publicare parțială/);
  for(const name of ['preview','confirm','reconcile'])await f.n(name).click();
  assert.equal(f.calls.length,5);assert.equal(f.queue.length,0);
});
test('bad enrolled body digest and no repeat',async()=>{
  const f=setup();f.expect('/rehearsal/import/pair','POST','pair');
  const altered={...page,bytes:Buffer.from(page.bytes.toString().replace('Fișiere','Xisiere'))};
  altered.headers={...page.headers,'content-length':String(altered.bytes.length)};
  f.expect('/rehearsal/import','GET','page',reply(altered));await f.submit();
  assert.match(f.get('pairing-status').textContent,/HOLD/);
  await f.submit();assert.equal(f.calls.length,2);
});
test('cancel after actual pairing and preview never confirms',async()=>{
  const f=setup();await f.pairNow();f.expect(prefix+'/preview','GET','preview');
  await f.n('preview').click();await f.n('cancel').click();await f.n('confirm').click();
  assert.equal(f.calls.length,3);assert.equal(f.n('confirm').disabled,true);
});
test('malformed token response cannot enroll or retry',async()=>{
  const f=setup();
  const bytes=new TextEncoder().encode('{"token":"wrong"}');
  f.expect('/rehearsal/import/pair','POST','pair',reply({status:200,bytes,
    headers:{'content-type':'application/json; charset=utf-8','content-length':String(bytes.length)}}));
  await f.submit();assert.match(f.get('pairing-status').textContent,/HOLD/);
  await f.submit();assert.equal(f.calls.length,1);
});
test('pagehide aborts pending explicit pair and no new request',async()=>{
  const f=setup();let resolve;
  const pending=new Promise(r=>resolve=r);
  f.expect('/rehearsal/import/pair','POST','pair',pending);
  const op=f.submit();
  for(const cb of f.events.pagehide??[])cb({});
  resolve(reply(pair));await op;
  assert.match(f.get('pairing-status').textContent,/HOLD/);
  assert.equal(f.calls.length,1);
});

}
