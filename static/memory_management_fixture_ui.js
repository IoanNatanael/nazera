/* NZ670: detached fixed-synthetic memory management component.
 * The cooperating fixture host supplies independently observed selection
 * and the protected confirmed-action adapter. No live loading or persistence.
 */
'use strict';
const memoryManagementFixtureUI=(()=>{
  const id=/^[a-f0-9]{32}$/;
  const fixed='mașină roșie cu jante aurii', correction='mașină albastră cu jante argintii';
  const stateKeys=['fixture','project','conversation','generation','session','enabled','stop','visible','record'];
  const recordKeys=['source','revision','value','status','provenance','canCorrect','canForget'];
  function shape(v,keys){
    return !!v&&Object.getPrototypeOf(v)===Object.prototype&&Reflect.ownKeys(v).length===keys.length&&keys.every(k=>{
      const d=Object.getOwnPropertyDescriptor(v,k);return d&&Object.hasOwn(d,'value');
    });
  }
  function same(a,b,keys){return !!a&&!!b&&keys.every(k=>a[k]===b[k]);}
  function context(a,b){return same(a,b,stateKeys.filter(k=>k!=='record'));}
  function equal(a,b){return context(a,b)&&same(a.record,b.record,recordKeys);}
  function snapshot(observe){
    try{
      const s=observe();
      if(!shape(s,stateKeys)||s.fixture!=='MEMORY_MANAGEMENT_FIXTURE'||s.enabled!==true||s.stop!==false||s.visible!==true||
        !['project','conversation','session'].every(k=>typeof s[k]==='string'&&id.test(s[k]))||
        !Number.isSafeInteger(s.generation)||s.generation<0||!shape(s.record,recordKeys))return null;
      const r=s.record;
      if(typeof r.source!=='string'||!id.test(r.source)||!Number.isSafeInteger(r.revision)||r.revision<1||
        r.provenance!=='USER_REPORTED'||typeof r.value!=='string'||r.value.length>1024||!r.value.isWellFormed()||
        typeof r.canCorrect!=='boolean'||typeof r.canForget!=='boolean'||
        !(r.status==='active'&&r.value.trim()||r.status==='deleted'&&r.value===''&&!r.canCorrect&&!r.canForget)||
        (r.canCorrect&&r.value!==fixed)||(r.canForget&&![fixed,correction].includes(r.value)))return null;
      return {...s,record:Object.freeze({...r})};
    }catch{return null;}
  }
  const descriptions=Object.freeze({
    HOLD:'HOLD · memoria sau modificarea nu este disponibilă.',
    READY:'Memorie declarată de utilizator · fixture sintetic.',
    CONFIRM:'Confirmă separat modificarea exactă afișată.',
    SAVING:'Se verifică tranzacția fixture.',
    SAVED_VERIFIED:'Modificare salvată și recitită în fixture.',
    UNCERTAIN:'Efect posibil, neconfirmat. Nu retrimite; verificare independentă necesară.'
  });
  function statusOf(v){
    try{return shape(v,['status','operational_authority'])&&v.operational_authority===false&&
      ['HOLD','UNCERTAIN','SAVED_VERIFIED'].includes(v.status)?v.status:'UNCERTAIN';}catch{return 'UNCERTAIN';}
  }
  function create({observe,confirmChange,deadlineMs=10000}){
    if(typeof observe!=='function'||typeof confirmChange!=='function'||!Number.isSafeInteger(deadlineMs)||deadlineMs<1||deadlineMs>10000)throw Error('HOLD');
    let current=null,pending=null,running=null,uncertain=false,closed=false,status='HOLD',awaitReadback=null;
    const consumed=new Set();
    function key(s){return [s.project,s.conversation,s.record.source,s.record.revision].join(':');}
    function view(){
      const stale=!!current&&awaitReadback===key(current);
      const record=current&&!uncertain&&!stale?current.record:null;
      const allowed=!!record&&!running&&!consumed.has(key(current))&&!uncertain;
      return Object.freeze({status,description:descriptions[status],record,
        proposal:pending?Object.freeze({operation:pending.request.operation,original:pending.request.original,proposed:pending.request.proposed}):null,
        canCorrect:allowed&&record.canCorrect,canForget:allowed&&record.canForget,
        canConfirm:!!pending&&!running&&!uncertain,operational_authority:false});
    }
    function refresh(){
      const next=closed?null:snapshot(observe);
      if(!equal(current,next)){
        pending=null;
        if(running){
          // A verified backend update may advance just the selected record
          // while confirmation is in flight; never accept scope/control drift.
          const prev=running.context?.record,expected=running.expected;
          const validAdvance=context(next,current)&&prev&&next.record.source===prev.source&&next.record.revision===prev.revision+1&&
            next.record.value===expected.proposed&&next.record.status===(expected.operation==='CORRECT'?'active':'deleted');
          if(!validAdvance) {running.invalidated=true;uncertain=true;}
        }
        status=uncertain?'UNCERTAIN':running?'SAVING':next?'READY':'HOLD';
        current=next;
      }
      if(uncertain)status='UNCERTAIN';
      return view();
    }
    function propose(operation){
      refresh();pending=null;
      if(!current||running||uncertain||consumed.has(key(current))||
        (operation==='CORRECT'?!current.record.canCorrect:operation==='FORGET'?!current.record.canForget:true))return view();
      const request=Object.freeze({status:'MEMORY_CHANGE_CONFIRMATION_REQUIRED',operational_authority:false,
        operation,project:current.project,conversation:current.conversation,generation:current.generation,
        session:current.session,source:current.record.source,revision:current.record.revision,
        original:current.record.value,proposed:operation==='CORRECT'?correction:''});
      pending={context:current,request};status='CONFIRM';return view();
    }
    function cancel(){refresh();if(pending){pending=null;status=current?'READY':'HOLD';}return view();}
    async function confirm(){
      refresh();if(!pending||running||uncertain)return view();
      const op=pending;pending=null;
      consumed.add(key(op.context));running={context:op.context,expected:op.request,invalidated:false};
      const flight=running;status='SAVING';let result='UNCERTAIN',timer;
      try{
        const deadline=new Promise(resolve=>{timer=setTimeout(()=>resolve(null),deadlineMs);});
        result=statusOf(await Promise.race([confirmChange(op.request),deadline]));
      }catch{}finally{clearTimeout(timer);}
      refresh();
      if(flight.invalidated||uncertain||!context(current,op.context))result='UNCERTAIN';
      // A stale old read cannot appear as current after verified write.
      if(result==='SAVED_VERIFIED')awaitReadback=key(op.context);
      if(result==='HOLD'&&!equal(current,op.context))result='UNCERTAIN';
      running=null;if(result==='UNCERTAIN')uncertain=true;
      status=result;return view();
    }
    function dispose(){closed=true;refresh();}
    return Object.freeze({refresh,view,propose,cancel,confirm,dispose});
  }
  function mount(root,options){
    const c=create(options),doc=root.ownerDocument;
    const node=(tag,label)=>{const n=doc.createElement(tag);n.textContent=label;return n;};
    const title=node('h3','Memorie proiect · fixture'),record=node('p',''),proposal=node('p',''),
      inspect=node('button','Inspectează memoria'),edit=node('button','Propune corecția demo'),forget=node('button','Propune uitarea logică'),
      confirm=node('button','Confirmă modificarea'),cancel=node('button','Anulează'),status=node('p','');
    status.setAttribute('role','status');proposal.setAttribute('aria-label','Modificare propusă');
    for(const b of [inspect,edit,forget,confirm,cancel])b.type='button';
    root.replaceChildren(title,record,inspect,edit,forget,proposal,confirm,cancel,status);
    let disposed=false;
    function paint(v){
      if(disposed)return;
      record.textContent=v.record?(v.record.status==='deleted'?'Memorie activă goală · revizie '+v.record.revision:
        'Revizie '+v.record.revision+' · '+v.record.value):'';
      proposal.textContent=v.proposal?(v.proposal.operation==='CORRECT'?v.proposal.original+' → '+v.proposal.proposed:
        'Uitare logică: '+v.proposal.original+'. Nota din istoric rămâne; nu este ștergere fizică.'):'';
      proposal.hidden=!v.proposal;edit.disabled=!v.canCorrect;forget.disabled=!v.canForget;
      confirm.disabled=cancel.disabled=!v.canConfirm;status.textContent=v.description;
    }
    const refresh=()=>paint(c.refresh());
    inspect.onclick=refresh;edit.onclick=()=>paint(c.propose('CORRECT'));forget.onclick=()=>paint(c.propose('FORGET'));
    cancel.onclick=()=>paint(c.cancel());
    confirm.onclick=async()=>{const p=c.confirm();paint(c.view());paint(await p);};
    refresh();
    return Object.freeze({refresh,dispose(){disposed=true;c.dispose();root.replaceChildren();
      inspect.onclick=edit.onclick=forget.onclick=confirm.onclick=cancel.onclick=null;}});
  }
  return Object.freeze({create,mount});
})();
if(typeof module!=='undefined'&&module.exports)module.exports=memoryManagementFixtureUI;
