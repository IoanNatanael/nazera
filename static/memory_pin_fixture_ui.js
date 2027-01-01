/* NZ651: isolated trusted-note fixture UI only. Never loaded by the live app.
 * Host MUST supply its receipt-derived source and fresh scope/control observer,
 * call refresh synchronously on context/STOP/session/source/visibility changes,
 * and supply only a protected fixture confirmation callback. Never derive a
 * source from {seq,text}, expose a receipt, add a route, or infer authority.
 */
'use strict';
const memoryPinFixtureUI = (function () {
  const selector = typeof module !== 'undefined' && module.exports
    ? require('./memory_pin_selection.js').selectMemoryPin : selectMemoryPin;
  const sourceKeys = ['project','conversation','message','revision','role','text'];
  const stateKeys = ['fixture','project','conversation','generation','session',
    'stop','enabled','visible','source'];
  const id = /^[a-f0-9]{32}$/;
  function shape(v, keys) {
    return !!v && Object.getPrototypeOf(v) === Object.prototype &&
      Reflect.ownKeys(v).length === keys.length && keys.every(k => {
        const d = Object.getOwnPropertyDescriptor(v,k);
        return d && Object.hasOwn(d,'value');
      });
  }
  function same(a,b,keys) {
    return !!a && !!b && keys.every(k => a[k] === b[k]);
  }
  function snapshot(observe) {
    try {
      const s = observe();
      if (!shape(s,stateKeys) || s.fixture !== 'TRUSTED_NOTE_PIN_FIXTURE' ||
          s.stop !== false || s.enabled !== true || s.visible !== true ||
          typeof s.project !== 'string' || !id.test(s.project) ||
          typeof s.conversation !== 'string' || !id.test(s.conversation) ||
          !Number.isSafeInteger(s.generation) || s.generation < 0 ||
          typeof s.session !== 'string' || !s.session.length ||
          !shape(s.source,sourceKeys)) return null;
      const n = {...s.source};
      if (n.project !== s.project || n.conversation !== s.conversation ||
          typeof n.message !== 'string' || !id.test(n.message) ||
          !Number.isSafeInteger(n.revision) || n.revision < 1 ||
          n.role !== 'user' || typeof n.text !== 'string' || !n.text.trim() ||
          !n.text.isWellFormed() || n.text.includes('\0') ||
          new TextEncoder().encode(n.text).length > 16384) return null;
      return {...s,source:Object.freeze(n)};
    } catch { return null; }
  }
  function equal(a,b) {
    return same(a,b,stateKeys.filter(k=>k!=='source')) &&
      same(a.source,b.source,sourceKeys);
  }
  const descriptions = Object.freeze({
    HOLD:'HOLD · selecția nu este disponibilă sau salvarea nu a fost confirmată.',
    READY:'Selectează textul exact din nota locală verificată.',
    PIN_CONFIRMATION_REQUIRED:'Confirmă separat fragmentul afișat.',
    SAVING:'Se verifică salvarea în fixture.',
    STORED:'Fragment salvat în fixture.',
    UNCHANGED:'Fragmentul identic era deja salvat în fixture.',
    UNCERTAIN:'Salvare neconfirmată. Nu retrimite; este necesară verificare independentă.'
  });
  function resultStatus(v) {
    try {
      return shape(v,['status','operational_authority']) &&
        v.operational_authority === false &&
        ['STORED','UNCHANGED','HOLD','UNCERTAIN'].includes(v.status) ? v.status : 'UNCERTAIN';
    } catch { return 'UNCERTAIN'; }
  }
  function createMemoryPinFixtureController({observe,confirmPin,deadlineMs=10000}) {
    if (typeof observe !== 'function' || typeof confirmPin !== 'function' ||
        !Number.isSafeInteger(deadlineMs) || deadlineMs<1 || deadlineMs>10000) throw Error('HOLD');
    let current=null, pending=null, running=null, status='HOLD', uncertain=false, epoch=0, closed=false;
    // A one-shot confirmed source stays consumed in this controller lifetime.
    const used=new Set();
    function key(s) { return s.source.project+':'+s.source.conversation+':'+s.source.message+':'+s.source.revision; }
    function refresh() {
      const now=closed?null:snapshot(observe);
      if (!equal(now,current)) {
        pending=null; epoch++;
        if (running) { running.invalidated=true; uncertain=true; }
        status=uncertain?'UNCERTAIN':now?'READY':'HOLD';
        current=now;
      }
      if (uncertain) status='UNCERTAIN';
      return view();
    }
    function view() {
      return Object.freeze({status,epoch,description:descriptions[status],
        sourceText:current&&!uncertain?current.source.text:null,
        fragment:pending&&!uncertain?pending.payload.fragment:null,
        canSelect:!!current&&!running&&!uncertain&&!used.has(key(current)),
        canConfirm:!!pending&&!running&&!uncertain,
        operational_authority:false});
    }
    function select(start,end) {
      refresh();
      pending=null;
      if (!current || running || uncertain || used.has(key(current))) return view();
      const p=selector({...current.source,start,end},current.source,{stop:false,enabled:true});
      if (p.status!=='PIN_CONFIRMATION_REQUIRED') {status='HOLD';return view();}
      pending={context:current,payload:Object.freeze(p)};
      status=p.status;
      return view();
    }
    function cancel() {
      refresh();
      if (pending) {pending=null;status=current?'READY':'HOLD';}
      return view();
    }
    async function confirm(start,end) {
      refresh();
      if (!pending || running || uncertain) return view();
      const op=pending;
      if (start!==op.payload.start || end!==op.payload.end || !equal(current,op.context)){
        return cancel();
      }
      // Consume independently of the endpoint's success. Never auto-replay.
      used.add(key(current)); pending=null;
      running={invalidated:false}; const flight=running;
      status='SAVING';
      let r='UNCERTAIN', timer;
      // Deadline marks an unknown result, never cancels or retries a possible
      // fixture commit. The protected host must independently reconcile.
      try {
        const deadline=new Promise(resolve=>{
          timer=setTimeout(()=>resolve(null),deadlineMs);
        });
        r=resultStatus(await Promise.race([confirmPin(op.payload),deadline]));
      } catch {} finally { clearTimeout(timer); }
      refresh();
      if (flight.invalidated || uncertain || !equal(current,op.context)) r='UNCERTAIN';
      running=null;
      if (r==='UNCERTAIN') uncertain=true;
      status=r;
      return view();
    }
    function dispose() { closed=true; refresh(); }
    return Object.freeze({refresh,select,cancel,confirm,view,dispose});
  }

  // DOM adapter is deliberately separate from static/ui.js and index.html.
  // Mount only into an isolated fixture container after host qualification.
  function mountMemoryPinFixture(root, options) {
    const controller=createMemoryPinFixtureController(options);
    const doc=root.ownerDocument;
    const element=(tag,label)=>{const n=doc.createElement(tag); n.textContent=label;return n;};
    const title=element('h3','⭐ Reține din nota verificată · fixture');
    const source=element('textarea',''); source.readOnly=true;
    source.setAttribute('aria-label','Nota verificată, selectează textul');
    const select=element('button','⭐ Selectează fragmentul');
    const preview=element('p','');
    preview.setAttribute('aria-label','Fragment pentru confirmare');
    const confirm=element('button','Confirmă salvarea');
    const cancel=element('button','Anulează selecția');
    const status=element('p',''); status.setAttribute('role','status');
    for (const b of [select,confirm,cancel]) b.type='button';
    root.replaceChildren(title,source,select,preview,confirm,cancel,status);
    let shownSource=null, shownEpoch=-1, disposed=false;
    function paint(v) {
      if (disposed) return;
      if (shownSource!==v.sourceText || shownEpoch!==v.epoch) {
        source.value=v.sourceText??''; source.setSelectionRange(0,0);
        shownSource=v.sourceText; shownEpoch=v.epoch;
      }
      source.hidden=v.sourceText===null;
      preview.textContent=v.fragment??'';
      preview.hidden=v.fragment===null;
      select.disabled=!v.canSelect;
      confirm.disabled=!v.canConfirm;
      cancel.disabled=!v.canConfirm;
      status.textContent=v.description;
    }
    function refresh(){paint(controller.refresh());}
    select.onclick=()=>paint(controller.select(source.selectionStart,source.selectionEnd));
    source.onselect=()=>{if(controller.view().canConfirm)paint(controller.cancel());};
    cancel.onclick=()=>paint(controller.cancel());
    confirm.onclick=async()=> {
      const result=controller.confirm(source.selectionStart,source.selectionEnd);
      paint(controller.view());paint(await result);
    };
    refresh();
    return Object.freeze({refresh,dispose(){
      disposed=true; controller.dispose(); root.replaceChildren();
      select.onclick=confirm.onclick=cancel.onclick=source.onselect=null;
    }});
  }
  return Object.freeze({createMemoryPinFixtureController,mountMemoryPinFixture});
})();
if (typeof module !== 'undefined' && module.exports) module.exports=memoryPinFixtureUI;
