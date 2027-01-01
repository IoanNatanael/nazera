// Offline fixture for the actual transport and STOP handlers, mounted without dashboard effects.
const assert=require('node:assert/strict')
const vm=require('node:vm')
const ui=require('node:fs').readFileSync('static/ui.js','utf8')
function exactSlice(start,end){
  const first=ui.indexOf(start),last=ui.indexOf(end,first+start.length)
  assert(first>=0&&last>first,'Missing exact UI fixture seam: '+start)
  return ui.slice(first,last)
}
// api is now multiline and uses the existing session helpers. Keep those
// actual implementations with the actual STOP block, not a truncated line.
const source=exactSlice('async function downloadFile','function err(')+'\n'+
  exactSlice('// STOP status observation','// End STOP status observation')
const pending={state:'STOP_REQUESTED',persistence:'PERSISTENCE_UNCONFIRMED'}
const recorded={...pending,persistence:'PERSISTENCE_RECORDED'}
const flush=()=>new Promise(resolve=>setImmediate(resolve))

async function scenario(mode){
  const button={}, label={}, timers=new Map(), calls=[]
  let signal
  const context=vm.createContext({
    AbortController,token:'synthetic',confirm:()=>true,err:e=>{throw e},
    document:{documentElement:{dataset:{}}},
    projectCreateStopReady:false,projectCreateInvalidate:()=>{},projectCreateControls:()=>{},
    $:id=>id==='emergency-stop'?button:label,
    setTimeout(fn,ms){timers.set(fn,ms);return fn},
    clearTimeout(fn){timers.delete(fn)},
    async fetch(path,options){
      const method=options.method||'GET'
      calls.push(method)
      assert.equal(path,'/api/security/'+(method==='POST'?'emergency-stop':'status'))
      const reply=data=>({status:method==='POST'?202:200,ok:true,json:async()=>data})
      if(method==='POST')return reply(pending)
      if(calls.length===1)return reply({available:true,stopped:false})
      signal=options.signal
      if(calls.length===3)return reply(pending)
      if(mode==='error')throw Error('offline')
      if(mode==='timeout')return new Promise(()=>{})
      return reply(mode==='limit'?pending:recorded)
    }
  })
  vm.runInContext(source,context)
  // Initial status is now called by successful pairing rather than as an
  // ambient startup side effect. Exercise the already-paired ordinary view.
  await vm.runInContext('observeStop(false)',context)
  await flush()
  await button.onclick()
  assert.match(label.textContent,/neconfirmate/)
  assert.equal(button.disabled,true)
  await button.onclick()
  function tick(ms){
    const [fn]=[...timers].find(([,delay])=>ms===delay)
    timers.delete(fn)
    fn()
  }
  tick(500)
  await flush()
  if(mode==='timeout'){tick(5000);assert.ok(signal.aborted)}
  if(mode==='limit')for(let i=0;i<8;i++){tick(500);await flush()}
  assert.deepEqual(calls,['GET','POST',...Array(mode==='limit'?10:2).fill('GET')])
  assert.match(label.textContent,mode==='recorded'?/înregistrată; terminare neconfirmată/:/neconfirmate/)
  assert.equal(timers.size,0)
  assert.equal(button.disabled,true)
  console.log(mode,calls.join(' '),'timers=0 PASS')
}
;(async()=>{for(const mode of ['recorded','timeout','error','limit'])await scenario(mode)})()
