/* Optional selected-memory fixture; only literal comparison and explicit confirmation. */
'use strict';
const memoryCrossSourceCorrectionFixtureUI=(()=>{
  const id=/^[a-f0-9]{32}$/,sha=/^[a-f0-9]{64}$/;
  const scopeKeys=['project','conversation','generation','session'],recordKeys=['source','revision','sha256','value'];
  const selectionKeys=[...scopeKeys,'new_state','old','new','fixture','enabled','stop','visible'];
  const requestKeys=[...scopeKeys,'new_state','old','new','status','operational_authority'];
  const shape=(v,keys)=>!!v&&Object.getPrototypeOf(v)===Object.prototype&&Reflect.ownKeys(v).length===keys.length&&keys.every(k=>{
    const d=Object.getOwnPropertyDescriptor(v,k);return d&&Object.hasOwn(d,'value');});
  const same=(a,b,keys)=>!!a&&!!b&&keys.every(k=>a[k]===b[k]);
  const scopeOK=s=>shape(s,scopeKeys)&&['project','conversation','session'].every(k=>typeof s[k]==='string'&&id.test(s[k]))&&Number.isSafeInteger(s.generation)&&s.generation>=0;
  const recordOK=r=>shape(r,recordKeys)&&typeof r.source==='string'&&id.test(r.source)&&Number.isSafeInteger(r.revision)&&r.revision>=1&&
    typeof r.sha256==='string'&&sha.test(r.sha256)&&typeof r.value==='string'&&r.value.length<=1024&&r.value.trim()&&
    r.value.isWellFormed()&&new TextEncoder().encode(r.value).length<=1024&&!/[\x00-\x1f\x7f]/.test(r.value);
  const eq=(a,b)=>same(a,b,[...scopeKeys,'new_state'])&&same(a.old,b.old,recordKeys)&&same(a.new,b.new,recordKeys);
  function read(scope,projection){
    try{const p=projection();if(!scopeOK(scope)||!shape(p,['status','operational_authority','selection'])||p.status!=='DATA_READY'||p.operational_authority!==false)return null;
      const s=p.selection;if(!shape(s,selectionKeys)||s.fixture!=='CROSS_SOURCE_CORRECTION_FIXTURE'||s.enabled!==true||s.stop!==false||s.visible!==true||
        !same(s,scope,scopeKeys)||!['pending','accepted'].includes(s.new_state)||!recordOK(s.old)||!recordOK(s.new)||s.old.source===s.new.source)return null;
      return Object.freeze({...s,old:Object.freeze({...s.old}),new:Object.freeze({...s.new})});
    }catch{return null;}
  }
  function matchesRequest(p,s){return shape(p,requestKeys)&&p.status==='CROSS_SOURCE_CONFIRMATION_REQUIRED'&&p.operational_authority===false&&
    recordOK(p.old)&&recordOK(p.new)&&eq(p,s);}
  function create({observeScope,observeProjection,confirmCorrection,deadlineMs=10000}){
    if(![observeScope,observeProjection,confirmCorrection].every(f=>typeof f==='function')||!Number.isSafeInteger(deadlineMs)||deadlineMs<1||deadlineMs>10000)throw Error('HOLD');
    let current=null,pending=null,flight=null,boundScope=null,inspected=false,closed=false,uncertain=false,status='HOLD';const spent=new Set();
    const key=s=>[s.project,s.old.source,s.old.revision,s.old.sha256,s.new.source,s.new.revision,s.new.sha256,s.new_state].join(':');
    const scope=()=>{try{const s=closed?null:observeScope();return scopeOK(s)?{...s}:null;}catch{return null;}};
    function view(){return Object.freeze({status,selection:current&&!uncertain&&!spent.has(key(current))?current:null,
      canInspect:!!scope()&&!flight&&!uncertain,canPropose:!!current&&!pending&&!flight&&!uncertain&&!spent.has(key(current)),canConfirm:!!pending&&!flight&&!uncertain,proposal:!!pending,operational_authority:false});}
    function refresh(){
      const before=scope();
      if(boundScope&&!same(boundScope,before,scopeKeys)){boundScope=null;inspected=false;pending=null;status='HOLD';}
      const next=inspected&&before?read(before,observeProjection):null,after=scope();
      const stable=same(before,after,scopeKeys);
      if(!stable){boundScope=null;inspected=false;pending=null;status='HOLD';}
      const valid=stable?next:null;
      if(flight&&(!same(flight.scope,after,scopeKeys)||(valid&&!eq(valid,flight.selection))))uncertain=true;
      if(pending&&!eq(pending,valid))pending=null;
      current=valid;
      if(uncertain)status='UNCERTAIN';else if(flight)status='SAVING';else if(pending)status='CONFIRM';
      else if(current&&!spent.has(key(current)))status='READY';else if(!['CORRECTED_AND_RETIRED','CORRECTED_ACCEPTED','ROLLED_BACK','ROLLED_BACK_STOP','HOLD'].includes(status))status='HOLD';
      return view();
    }
    function inspect(){
      const chosen=scope();if(!chosen||flight||uncertain)return refresh();
      boundScope=chosen;inspected=true;pending=null;status='HOLD';return refresh();
    }
    function propose(){refresh();if(view().canPropose){pending=current;status='CONFIRM';}return view();}
    function cancel(){pending=null;status='HOLD';return refresh();}
    async function confirm(){
      refresh();if(!pending||flight||uncertain)return view();const selected=pending;pending=null;
      const request=Object.freeze(Object.fromEntries(requestKeys.map(k=>[k,k==='status'?'CROSS_SOURCE_CONFIRMATION_REQUIRED':k==='operational_authority'?false:selected[k]])));
      spent.add(key(selected));flight={selection:selected,scope:scope()};status='SAVING';let result='UNCERTAIN',timer;
      try{const r=await Promise.race([confirmCorrection(request),new Promise(resolve=>{timer=setTimeout(()=>resolve(null),deadlineMs);})]);
        if(shape(r,['status','operational_authority'])&&r.operational_authority===false&&['HOLD','UNCERTAIN','ROLLED_BACK','ROLLED_BACK_STOP','CORRECTED_AND_RETIRED','CORRECTED_ACCEPTED'].includes(r.status))result=r.status;
      }catch{}finally{clearTimeout(timer);}
      refresh();
      const expectedSuccess=selected.new_state==='pending'?'CORRECTED_AND_RETIRED':'CORRECTED_ACCEPTED';
      if(uncertain||!same(flight.scope,scope(),scopeKeys)||
        (result.startsWith('CORRECTED_')&&(result!==expectedSuccess||!!current)))result='UNCERTAIN';
      flight=null;current=null;inspected=false;uncertain=result==='UNCERTAIN';status=result;return view();
    }
    function dispose(){closed=true;refresh();}
    return Object.freeze({view,refresh,inspect,propose,cancel,confirm,dispose});
  }
  function mount(root,options){
    const c=create(options),doc=root.ownerDocument,node=(tag,text)=>{const n=doc.createElement(tag);n.textContent=text;return n;};
    const title=node('h3','Înlocuire explicită între două note · fixture'),old=node('pre',''),next=node('pre',''),notice=node('p','Înlocuiește întreaga notă veche. Nu combină atribute lipsă; istoricul conversației nu este șters.'),
      inspect=node('button','Compară notele selectate'),propose=node('button','Propune înlocuirea integrală'),confirm=node('button','Confirmă o singură dată'),cancel=node('button','Anulează'),status=node('p','');
    status.setAttribute('role','status');old.setAttribute('aria-label','Nota veche exactă');next.setAttribute('aria-label','Nota nouă exactă');
    for(const n of [old,next]){n.setAttribute('tabindex','0');n.className='project-cross-correction-literal';}
    for(const n of [inspect,propose,confirm,cancel])n.type='button';root.replaceChildren(title,notice,old,next,inspect,propose,confirm,cancel,status);
    const desc={HOLD:'HOLD · alege Compară notele selectate când selecția este disponibilă.',READY:'Compară literal cele două note; alegerea nu modifică memoria.',CONFIRM:'Confirmă explicit înlocuirea integrală afișată.',SAVING:'Tranzacție fixture în verificare.',CORRECTED_AND_RETIRED:'Memorie nouă acceptată și nota veche retrasă logic, recitire verificată.',CORRECTED_ACCEPTED:'Memoria nouă existentă păstrată și nota veche retrasă logic, recitire verificată.',ROLLED_BACK:'Tranzacție anulată; nu retrimite.',ROLLED_BACK_STOP:'STOP · tranzacție anulată; nu retrimite.',UNCERTAIN:'Efect neconfirmat. Nu retrimite; verificare independentă.'};
    let disposed=false;
    function paint(v){if(disposed)return;const s=v.selection;
      const label=r=>'Sursă '+r.source+' · revizia '+r.revision+' · SHA256 '+r.sha256+'\n'+r.value;
      old.textContent=s?label(s.old):'';next.textContent=s?label(s.new):'';
      inspect.disabled=!v.canInspect;propose.disabled=!v.canPropose;confirm.disabled=cancel.disabled=!v.canConfirm;status.textContent=desc[v.status];}
    const refresh=()=>paint(c.refresh());inspect.onclick=()=>paint(c.inspect());propose.onclick=()=>paint(c.propose());cancel.onclick=()=>paint(c.cancel());
    confirm.onclick=async()=>{const p=c.confirm();paint(c.view());paint(await p);};refresh();
    return Object.freeze({refresh,dispose(){disposed=true;c.dispose();root.replaceChildren();inspect.onclick=propose.onclick=confirm.onclick=cancel.onclick=null;}});
  }
  return Object.freeze({create,mount,read,matchesRequest});
})();
if(typeof module!=='undefined'&&module.exports)module.exports=memoryCrossSourceCorrectionFixtureUI;
