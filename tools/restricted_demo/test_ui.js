// Standalone Node fixture. Only the in-memory fetch spy is visible to the UI.
'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const src=fs.readFileSync('static/ui.js','utf8');
async function fixture(stopped){
  const nodes=new Map(),calls=[],timers=[];
  function node(id){
    if(!nodes.has(id))nodes.set(id,{
      value:'',hidden:true,disabled:false,addEventListener(){},setCustomValidity(){},
      querySelector:node,querySelectorAll:()=>[],
      replaceChildren(...items){this.children=items}
    });
    return nodes.get(id);
  }
  const ctx={
    document:{documentElement:{dataset:{offlineDemo:'1'}},getElementById:node,
      querySelector:node,querySelectorAll:()=>[],createElement:node},
    window:{addEventListener(){}},AbortController,confirm:()=>true,
    setInterval:f=>timers.push(f),setTimeout:()=>1,clearTimeout(){},
    fetch:async(path,options)=>{
      calls.push(path);
      const data=path==='/api/security/pair'?{token:'A'.repeat(43)}:
        path==='/api/security/emergency-stop'?{state:'STOP_REQUESTED'}:{available:true,stopped};
      return {ok:true,status:200,json:async()=>data};
    }
  };
  vm.runInNewContext(src,ctx);
  assert.deepEqual(calls,[]);
  node('pairing-code').value='B'.repeat(22);
  await node('pairing-form').onsubmit({preventDefault(){}});
  await new Promise(resolve=>setImmediate(resolve));
  for(const timer of timers)await timer();
  const status='/api/security/status';
  assert.deepEqual(calls,['/api/security/pair',status]);
  const [header,button,result]=node('body > main').children;
  assert.equal(header,node('header'));
  await button.onclick();
  if(stopped!==false)assert.equal(result.textContent,'Demo blocat');
  else {
    assert.match(result.textContent,/0 m · 1\.2250.*\n1000 m · 1\.1116.*\n2000 m · 1\.0065/);
    await node('emergency-stop').onclick();
  }
  assert.deepEqual(calls,['/api/security/pair',status,status,
    ...(stopped!==false?[]:['/api/security/emergency-stop',status])]);
}
fixture(false).then(()=>fixture(true)).then(()=>fixture(undefined))
  .then(()=>console.log('Offline UI fixture PASS'));
