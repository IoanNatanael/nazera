'use strict';
// NZ567 dedicated host-only synthetic panel. Never loaded by ordinary ui.js.
// The trusted already-paired test/host seam assigns the lexical token once
// and explicitly activates the panel. No pairing, polling or ambient fetch.
let token=null;
const projectImport=(()=>{
  const root=document.documentElement,body=document.body;
  const get=id=>document.getElementById(id);
  const names=['project-sidebar','project-file-tree-panel','project-file-tree-title',
    'project-file-import-panel','project-file-import-title','project-file-import-preview',
    'project-file-import-details','project-file-import-name','project-file-import-size',
    'project-file-import-destination','project-file-import-collision','project-file-import-confirm',
    'project-file-import-cancel','project-file-import-status','project-file-import-reconcile',
    'project-file-import-observation','project-file-import-guide','project-file-import-guide-title',
    'security-state','emergency-stop'];
  const nodes=Object.fromEntries(names.map(id=>[id,get(id)]));
  const n=s=>nodes['project-file-import-'+s];
  const aside=document.querySelector('body > aside'),main=document.querySelector('body > main');
  const guards=[...document.querySelectorAll('[data-import-isolated-hidden]')];
  const fixed=[root,body,aside,main,...Object.values(nodes),...guards].filter(Boolean);
  const parents=fixed.map(x=>x.parentNode);
  const shellParents=[body,aside,main,main?.querySelector('header'),nodes['project-sidebar'],
    nodes['project-file-tree-panel'],nodes['project-file-import-panel'],nodes['project-file-import-guide']].filter(Boolean);
  const shellChildren=shellParents.map(x=>[...x.children]);
  const keys=['project','agent','projectFileImportFixture','projectFileImportRoute'];
  let prefix=root?.dataset?.projectFileImportRoute;
  let captured=null,activated=false,invalid=false,stopped=false,stopSent=false;
  let previewAttempt=false,confirmAttempt=false,readAttempt=false,cancelled=false;
  let preview=null,flight=null,generation=0;

  const canonicalRoute=value=>{
    if(typeof value!=='string')return false;
    const m=/^\/api\/projects\/([a-f0-9]{32})\/conversations\/([a-f0-9]{32})\/file-import\/(0|[1-9][0-9]{0,18})\/([a-f0-9]{32})$/.exec(value);
    return !!m&&m[0]===value&&m[1]!=='0'.repeat(32)&&m[2]!=='0'.repeat(32)
      &&m[4]!=='0'.repeat(32)&&(m[3].length<19||m[3]<='9223372036854775807');
  };
  const eligibleToken=v=>typeof v==='string'&&v.length>=1&&v.length<=128&&/^[!-~]+$/.exec(v)?.[0]===v;
  const marker=()=>root===document.documentElement&&body===document.body
    &&root?.dataset?.projectFileImportFixture==='1'
    &&root?.dataset?.projectFileImportRoute===prefix&&canonicalRoute(prefix)
    &&root.getAttribute('data-project-file-import-fixture')==='1'
    &&root.getAttribute('data-project-file-import-route')===prefix
    &&Object.keys(root.dataset).length===keys.length&&keys.every(k=>Object.hasOwn(root.dataset,k));
  const visible=x=>{
    if(!x)return false;
    for(let p=x;p;p=p.parentNode)if(p.hidden||p.inert)return false;
    return true;
  };
  const attached=()=>aside===document.querySelector('body > aside')&&main===document.querySelector('body > main')
    &&names.every(id=>nodes[id]&&get(id)===nodes[id])
    &&fixed.every((x,i)=>x.parentNode===parents[i])
    &&shellParents.every((x,i)=>{const a=[...x.children],b=shellChildren[i];return a.length===b.length&&a.every((v,j)=>v===b[j]);})
    &&(()=>{const now=[...document.querySelectorAll('[data-import-isolated-hidden]')];
      return now.length===guards.length&&now.every((x,i)=>x===guards[i]&&x.hidden===true&&x.inert===true
        &&x.getAttribute('data-import-isolated-hidden')==='1');})()
    &&[aside,main,n('panel'),n('guide'),nodes['emergency-stop'],nodes['security-state'],
      n('preview'),n('confirm'),n('cancel'),n('reconcile'),n('status'),n('observation')].every(visible)
    &&n('panel').parentNode===nodes['project-file-tree-panel']
    &&nodes['project-file-tree-panel'].parentNode===nodes['project-sidebar']
    &&nodes['project-sidebar'].parentNode===aside;
  const structure=()=>marker()&&attached()&&!document.hidden&&document.visibilityState!=='hidden';
  const baseCurrent=()=>!invalid&&!stopped&&activated&&eligibleToken(captured)&&token===captured&&structure();
  const status=value=>{if(n('status'))n('status').textContent=value;};
  const observation=value=>{if(n('observation'))n('observation').textContent=value;};
  const clearDetails=()=>{
    preview=null;
    for(const id of ['name','size','destination','collision'])if(n(id))n(id).textContent='';
    if(n('details'))n('details').hidden=true;
  };
  function controls(){
    const current=baseCurrent(),idle=!flight;
    if(n('preview'))n('preview').disabled=!(current&&idle&&!previewAttempt&&!cancelled);
    if(n('confirm'))n('confirm').disabled=!(current&&idle&&preview!==null&&!confirmAttempt&&!cancelled);
    if(n('cancel'))n('cancel').disabled=!(current&&!confirmAttempt&&!cancelled);
    if(n('reconcile'))n('reconcile').disabled=!(current&&idle&&confirmAttempt&&!readAttempt&&!cancelled);
    if(nodes['emergency-stop'])nodes['emergency-stop'].disabled=!(current&&!stopSent);
  }
  function invalidate(message=null){
    if(invalid)return;
    if(message===null)message=confirmAttempt?'UNCERTAIN · context pierdut după confirmare. Efectul poate exista. Nu relua.':
      'HOLD · contextul nu mai este actual. Nu relua.';
    invalid=true;generation++;
    if(flight){clearTimeout(flight.timer);flight.controller.abort();flight=null;}
    clearDetails();observation('');status(message);
    if(root===document.documentElement&&root.getAttribute('data-project-file-import-route')===prefix)
      root.removeAttribute('data-project-file-import-route');
    prefix=null;captured=null;token=null;
    controls();
  }
  function check(){
    if(!baseCurrent()){
      if(activated&&!invalid)invalidate();
      return false;
    }
    return true;
  }
  function activate(){
    if(activated||invalid){invalidate();return false;}
    if(!structure()||!eligibleToken(token)){invalidate();return false;}
    captured=token;activated=true;status('Alege explicit previzualizarea.');observation('');
    controls();return true;
  }
  function current(op){
    return check()&&flight===op&&op.generation===generation&&!op.controller.signal.aborted;
  }
  function finish(op){
    if(flight!==op)return false;
    clearTimeout(op.timer);flight=null;controls();return true;
  }
  function failed(op){
    if(flight!==op)return;
    if(!check())return;
    op.controller.abort();
    if(op.kind==='preview'){clearDetails();status('HOLD · previzualizare indisponibilă. Nu relua.');}
    else if(op.kind==='confirm'){clearDetails();status('UNCERTAIN · efect necunoscut. Nu relua importul.');}
    else observation('HOLD · observație indisponibilă. Nu relua.');
    finish(op);
  }
  function begin(kind){
    if(!check()||flight)return null;
    const op={kind,generation,controller:new AbortController(),timer:null};
    flight=op;controls();
    op.timer=setTimeout(()=>{
      if(flight!==op)return;
      op.controller.abort();failed(op);
    },10000);
    return op;
  }
  const portable=v=>typeof v==='string'&&v.length<=100
    &&/^[A-Za-z0-9_][A-Za-z0-9_.-]*$/.exec(v)?.[0]===v&&!v.endsWith('.')
    &&!(/^(CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|COM[0-9]|LPT[0-9])$/i.test(v.split('.')[0]));
  const validRelative=(relative,name)=>{
    if(typeof relative!=='string'||!portable(name)||!name.endsWith('.txt')&&!name.endsWith('.md'))return false;
    const parts=relative===''?[]:relative.split('/');
    return parts.length+1<=5&&parts.every(portable)&&[...parts,name].join('/').length<=512;
  };
  const sizeOK=v=>Number.isSafeInteger(v)&&v>=1&&v<=65536;
  const exact=(value,raw,expected)=>value&&typeof value==='object'&&!Array.isArray(value)
    &&JSON.stringify(expected)===raw;
  const previewValue=raw=>{
    const v=JSON.parse(raw);
    if(!v||!sizeOK(v.size)||!validRelative(v.relative_dir,v.name)||v.collision!==false
      ||v.status!=='PREVIEW_READY'||v.operational_authority!==false)return null;
    const result={name:v.name,size:v.size,relative_dir:v.relative_dir,collision:false,
      status:'PREVIEW_READY',operational_authority:false};
    return exact(v,raw,result)?Object.freeze(result):null;
  };
  const confirmed=(raw,p)=>{
    const v=JSON.parse(raw);
    return !!v&&sizeOK(v.size)&&v.name===p.name&&v.size===p.size&&v.status==='IMPORTED_VERIFIED'
      &&v.operational_authority===false&&exact(v,raw,{name:p.name,size:p.size,
        status:'IMPORTED_VERIFIED',operational_authority:false});
  };
  const labels=Object.freeze({
    OBSERVED_VERIFIED_PUBLICATION:'Observație: publicare exactă verificată acum.',
    OBSERVED_PARTIAL_PUBLICATION:'Observație: publicare parțială; efectul rămâne neînchis.',
    OBSERVED_NO_OWN_PUBLICATION:'Observație: nicio publicare proprie confirmată.'
  });
  const observed=raw=>{
    const v=JSON.parse(raw);
    return v&&typeof v.status==='string'&&Object.hasOwn(labels,v.status)&&v.operational_authority===false
      &&exact(v,raw,{status:v.status,operational_authority:false})?labels[v.status]:null;
  };
  function show(p){
    clearDetails();preview=p;
    n('name').textContent=p.name;n('size').textContent=String(p.size)+' B';
    n('destination').textContent=p.relative_dir===''?'Rădăcina selectată':p.relative_dir;
    n('collision').textContent='Nu';n('details').hidden=false;
  }
  function samePreview(){
    const p=preview;
    return p&&visible(n('details'))&&n('name').textContent===p.name&&n('size').textContent===String(p.size)+' B'
      &&n('destination').textContent===(p.relative_dir===''?'Rădăcina selectată':p.relative_dir)
      &&n('collision').textContent==='Nu';
  }
  async function wire(response,op,collision=false){
    if(!current(op)||response?.redirected!==false||response.status!==(collision?409:200)
      ||response.ok!==!collision||response.headers.get('content-type')!=='application/json; charset=utf-8'
      ||response.headers.get('content-disposition')!==null||response.headers.get('content-encoding')!==null)throw Error('HOLD');
    const header=response.headers.get('content-length');
    if(typeof header!=='string'||/^[1-9][0-9]{0,3}$/.exec(header)?.[0]!==header)throw Error('HOLD');
    const count=Number(header);
    if(count>2048||!response.body||typeof response.body.getReader!=='function')throw Error('HOLD');
    const reader=response.body.getReader(),raw=new Uint8Array(count);let offset=0,steps=0,done=false;
    try{
      while(!done){
        if(!current(op)||++steps>2049)throw Error('HOLD');
        const part=await reader.read();
        if(!current(op)||!part||typeof part.done!=='boolean')throw Error('HOLD');
        if(part.done){if(part.value!==undefined)throw Error('HOLD');done=true;break;}
        if(!(part.value instanceof Uint8Array)||part.value.length===0||offset+part.value.length>count)throw Error('HOLD');
        raw.set(part.value,offset);offset+=part.value.length;
      }
      if(offset!==count||!current(op))throw Error('HOLD');
      return new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(raw);
    }finally{
      if(!done)try{const p=reader.cancel();if(p?.catch)p.catch(()=>{});}catch(_){}
      try{reader.releaseLock();}catch(_){if(done)throw Error('HOLD');}
    }
  }
  function options(op,post=false){
    return {method:post?'POST':'GET',headers:post?{'X-Studio-Token':captured,'Content-Type':'application/json'}:
      {'X-Studio-Token':captured},...(post?{body:'{"confirm":true}'}:{}),
      cache:'no-store',redirect:'error',credentials:'omit',signal:op.controller.signal};
  }
  const explicit=(e,button)=>e?.isTrusted===true&&button&&!button.disabled&&visible(button)&&check();
  async function clickPreview(e){
    if(!explicit(e,n('preview'))||previewAttempt||flight||cancelled)return;
    previewAttempt=true;clearDetails();status('Se verifică metadatele...');const op=begin('preview');
    if(!op)return;
    try{
      if(!current(op))throw Error('HOLD');
      const response=await fetch(prefix+'/preview',options(op));
      if(!current(op))throw Error('HOLD');
      const collision=response.status===409,raw=await wire(response,op,collision);
      if(!current(op))throw Error('HOLD');
      if(collision){
        if(raw!=='{"status":"HOLD_COLLISION","operational_authority":false}')throw Error('HOLD');
        status('HOLD · coliziune. Nu se suprascrie și nu se reia.');
      }else{
        const p=previewValue(raw);if(!p)throw Error('HOLD');
        show(p);status('Metadate verificate. Confirmare separată și consimțământ independent al gazdei necesare.');
      }
      finish(op);
    }catch(_){failed(op);}
  }
  function clickCancel(e){
    if(!explicit(e,n('cancel'))||confirmAttempt||cancelled)return;
    cancelled=true;generation++;
    if(flight){clearTimeout(flight.timer);flight.controller.abort();flight=null;}
    clearDetails();observation('');status('Anulat local · confirmarea nu a fost trimisă.');controls();
  }
  async function clickConfirm(e){
    if(!explicit(e,n('confirm'))||confirmAttempt||flight||cancelled)return;
    if(!samePreview()){invalidate();return;}
    const p=preview;confirmAttempt=true;status('Import solicitat · nu relua.');
    const op=begin('confirm');if(!op)return;
    try{
      if(!current(op)||!samePreview())throw Error('HOLD');
      const response=await fetch(prefix+'/confirm',options(op,true));
      const raw=await wire(response,op);
      if(!current(op)||!samePreview()||!confirmed(raw,p))throw Error('HOLD');
      status('IMPORTED_VERIFIED · import verificat în fixture. Fără indexare.');finish(op);
    }catch(_){failed(op);}
  }
  async function clickRead(e){
    if(!explicit(e,n('reconcile'))||!confirmAttempt||readAttempt||flight||cancelled)return;
    readAttempt=true;observation('Se solicită observația cu permis independent...');
    const op=begin('reconcile');if(!op)return;
    try{
      if(!current(op))throw Error('HOLD');
      const response=await fetch(prefix+'/reconcile',options(op));
      const raw=await wire(response,op);
      if(!current(op))throw Error('HOLD');
      const value=observed(raw);if(!value)throw Error('HOLD');
      observation(value+' Rezultatul original nu se schimbă.');finish(op);
    }catch(_){failed(op);}
  }
  async function clickStop(e){
    if(!explicit(e,nodes['emergency-stop'])||stopSent)return;
    const paired=captured;stopSent=true;stopped=true;
    invalidate('STOP solicitat · efectul importului, persistența și terminarea rămân neconfirmate.');
    nodes['security-state'].textContent='STOP solicitat · neconfirmat';
    const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),10000);
    try{await fetch('/api/security/emergency-stop',{method:'POST',
      headers:{'X-Studio-Token':paired,'Content-Type':'application/json'},body:'{}',
      cache:'no-store',redirect:'error',credentials:'omit',signal:controller.signal});}
    catch(_){}finally{clearTimeout(timer);}
  }
  // No observer-induced request. A transient marker/ancestor/guard loss
  // invalidates even if the same node is reattached before delivery.
  if(structure()&&typeof MutationObserver==='function'){
    const trackedVisibility=new Set([...fixed,...shellParents].filter(x=>x!==n('details')));
    const observer=new MutationObserver(records=>{
      if(invalid)return;
      for(const r of records){
        if(r.type==='attributes'&&((r.target===root&&String(r.attributeName).startsWith('data-'))
          ||trackedVisibility.has(r.target)&&['hidden','inert','data-import-isolated-hidden'].includes(r.attributeName))){
          invalidate();return;
        }
        if(r.type==='childList'&&(shellParents.includes(r.target)||[...r.removedNodes].some(x=>fixed.some(y=>x===y||x.contains?.(y))))){
          invalidate();return;
        }
      }
      if(!structure())invalidate();
    });
    observer.observe(document,{subtree:true,childList:true,attributes:true,attributeOldValue:true});
    document.addEventListener('visibilitychange',()=>{if(document.hidden||document.visibilityState==='hidden')invalidate();});
    window.addEventListener('pagehide',()=>invalidate());
    window.addEventListener('pageshow',e=>{if(e.persisted)invalidate();});
    if(n('preview'))n('preview').onclick=clickPreview;
    if(n('confirm'))n('confirm').onclick=clickConfirm;
    if(n('cancel'))n('cancel').onclick=clickCancel;
    if(n('reconcile'))n('reconcile').onclick=clickRead;
    if(nodes['emergency-stop'])nodes['emergency-stop'].onclick=clickStop;
    status('HOLD · așteaptă sesiunea deja asociată.');
  }else invalidate();
  controls();
  return Object.freeze({activate,invalidate});
})();
function projectImportActivatePaired(){return projectImport.activate();}
