/* Explicit opt-in metadata-only V3 HYBRID preview. No normal index, fetch,
 * request body, source identity, provider, reservation, response or START. */
'use strict';
const directorHybridPreparedPreviewFixtureUI=(()=>{
  const marker='DIRECTOR_HYBRID_PREPARED_PREVIEW_V1',version='director_prepared_preview_fixture_v2_hybrid';
  const keys=['fixture','binding_sha256','enabled','stop','visible'];
  const meta=['version','binding_sha256','role','route','data_class','model','input_bytes','overhead_tokens','input_limit',
    'output_limit','context_window','actual_token_count','factual_reserve_bytes','proof_reserve_bytes','selected_accepted',
    'selected_pending_unconfirmed','semantic_only','no_shared_word_analogies','selected_stars','proof_state','proof_reason',
    'independent_proof_count','proof_metadata_count','transport_started','cloud_export','billing_inference','runtime_admission',
    'v3_reservation','v1_ready_reference_limits','v1_ready_reference_used'];
  const reasons=new Set(['MISSING_OR_INVALID_EVIDENCE','INSUFFICIENT_INDEPENDENT_EVIDENCE','EXPIRED_OR_FUTURE_PROOF',
    'CONFLICT_OR_INVALIDATION','UNVERIFIED_PROOF']);
  const shape=(v,k)=>!!v&&Object.getPrototypeOf(v)===Object.prototype&&Reflect.ownKeys(v).length===k.length&&k.every(x=>{
    const d=Object.getOwnPropertyDescriptor(v,x);return d&&Object.hasOwn(d,'value');});
  const same=(a,b)=>!!a&&!!b&&keys.every(k=>a[k]===b[k]);
  const uint=(n,min,max)=>Number.isSafeInteger(n)&&n>=min&&n<=max;
  function current(observe){try{const s=observe();return shape(s,keys)&&s.fixture===marker&&typeof s.binding_sha256==='string'&&/^[a-f0-9]{64}$/.test(s.binding_sha256)&&
    s.enabled===true&&s.stop===false&&s.visible===true?Object.freeze({...s}):null;}catch{return null;}}
  function valid(r,s){
    try{
      if(!shape(r,['status','operational_authority','preview'])||r.status!=='PREPARED_NOT_SENT'||r.operational_authority!==false||!shape(r.preview,meta))return null;
      const p=r.preview;
      if(p.version!==version||p.binding_sha256!==s.binding_sha256||p.role!=='director'||p.route!=='local'||p.data_class!=='LOCAL'||p.model!=='fixture-inert'||
        !uint(p.input_bytes,1,4800)||!uint(p.overhead_tokens,0,256)||!uint(p.input_limit,1,4800)||p.input_bytes+p.overhead_tokens>p.input_limit||
        p.output_limit!==3000||p.context_window!==8192||p.input_limit+p.output_limit>8192||p.actual_token_count!=='UNKNOWN'||
        !uint(p.factual_reserve_bytes,1,3072)||!uint(p.proof_reserve_bytes,1,1536)||
        !uint(p.selected_accepted,0,5)||!uint(p.selected_pending_unconfirmed,0,3)||!uint(p.semantic_only,0,p.selected_accepted)||
        !uint(p.no_shared_word_analogies,0,p.semantic_only)||!uint(p.selected_stars,0,p.selected_accepted)||
        !(p.proof_state==='REUSE_FACT'&&p.proof_reason==='EXACT_VERIFIED_PROOFS'&&uint(p.independent_proof_count,2,256)&&p.proof_metadata_count===2||
          p.proof_state==='REVERIFY_SPECIFIC'&&reasons.has(p.proof_reason)&&p.independent_proof_count===0&&p.proof_metadata_count===0)||
        p.transport_started!==false||p.cloud_export!==false||p.billing_inference!==false||p.runtime_admission!=='NOT_AUTHORIZED_NEW_PROTECTED_POLICY_REQUIRED'||
        p.v3_reservation!=='NOT_RESERVED'||!shape(p.v1_ready_reference_limits,['steps','local','cloud','tool','seconds'])||
        !shape(p.v1_ready_reference_used,['steps','local','cloud','tool'])||
        !Object.entries({steps:4,local:1,cloud:0,tool:1,seconds:600}).every(([k,v])=>p.v1_ready_reference_limits[k]===v)||
        !Object.values(p.v1_ready_reference_used).every(x=>x===0))return null;
      // Do not expose the correlation digest or any opaque identity to display.
      return Object.freeze(Object.fromEntries(['input_bytes','overhead_tokens','input_limit','output_limit','context_window',
        'factual_reserve_bytes','proof_reserve_bytes','selected_accepted','selected_pending_unconfirmed','semantic_only',
        'no_shared_word_analogies','selected_stars','proof_state','proof_reason','independent_proof_count','proof_metadata_count'].map(k=>[k,p[k]])));
    }catch{return null;}
  }
  function create({observe,readPreview,deadlineMs=10000}){
    if(typeof observe!=='function'||typeof readPreview!=='function'||!uint(deadlineMs,1,10000))throw Error('HOLD');
    let active=null,shown=null,flight=null,closed=false,status='HOLD';const used=new Set();
    function view(){return Object.freeze({status,metadata:shown,canRead:!!active&&!flight&&!used.has(active.binding_sha256),operational_authority:false});}
    function refresh(){
      const now=closed?null:current(observe);
      if(!same(now,active)){if(flight)flight.invalid=true;active=now;shown=null;status=active?'READY':'HOLD';}
      return view();
    }
    async function read(){
      refresh();if(!active||flight||used.has(active.binding_sha256))return view();
      const op={scope:active,invalid:false};flight=op;used.add(active.binding_sha256);shown=null;status='READING';let result=null,timer;
      try{const deadline=new Promise(resolve=>{timer=setTimeout(()=>resolve(null),deadlineMs);});
        result=await Promise.race([readPreview(Object.freeze({fixture:marker,binding_sha256:op.scope.binding_sha256})),deadline]);}
      catch{}finally{clearTimeout(timer);}
      refresh();if(!op.invalid&&same(active,op.scope)){shown=valid(result,op.scope);status=shown?'PREPARED_NOT_SENT':'HOLD';}
      else{shown=null;status='HOLD';}flight=null;return view();
    }
    function dispose(){closed=true;refresh();}
    return Object.freeze({refresh,read,view,dispose});
  }
  function mount(root,options){
    const c=create(options),doc=root.ownerDocument,node=(tag,text)=>{const n=doc.createElement(tag);n.textContent=text;return n;};
    const title=node('h3','Director LOCAL V3 · memorie hibridă (fixture)'),button=node('button','Verifică sumarul pregătit'),status=node('p',''),grid=node('div','');
    button.type='button';status.setAttribute('role','status');grid.className='budget-grid';root.replaceChildren(title,button,status,grid);let disposed=false;
    function paint(v){if(disposed)return;button.disabled=!v.canRead;grid.replaceChildren();
      status.textContent=v.status==='PREPARED_NOT_SENT'?'PREPARED_NOT_SENT · fără transport sau răspuns AI.':v.status==='READING'?'Se verifică sumarul…':v.status==='READY'?'Așteaptă verificarea explicită.':'HOLD · nicio cerere afișată.';
      if(!v.metadata)return;const m=v.metadata;
      for(const [label,value] of [['Rol / rută','Director / LOCAL'],['Model','fixture-inert (nu a rulat)'],
        ['Fapte acceptate selectate',m.selected_accepted],['Propuneri neconfirmate selectate',m.selected_pending_unconfirmed],
        ['Doar semantic',m.semantic_only],['Analogii fără cuvinte comune',m.no_shared_word_analogies],['⭐ Note explicite selectate',m.selected_stars],
        ['Dovezi reutilizabile (fixture)',m.proof_state],['Motiv verificare',m.proof_reason],['Dovezi independente',m.independent_proof_count],
        ['Metadate dovezi incluse',m.proof_metadata_count],['Inferență facturare','NU'],
        ['Intrare (octeți UTF-8)',m.input_bytes],['Overhead conservator',m.overhead_tokens],['Cap intrare (conservator)',m.input_limit],
        ['Limită ieșire',m.output_limit],['Fereastră context',m.context_window],['Rezervă factuală (octeți)',m.factual_reserve_bytes],
        ['Rezervă dovezi (octeți)',m.proof_reserve_bytes],['Tokeni reali','Necunoscuți'],['Rezervare execuție V3','NEREZERVATĂ'],
        ['Referință V1 READY · apeluri locale','0 / 1'],['Referință V1 READY · apeluri cloud','0 / 0'],['Admitere runtime','NEAUTORIZATĂ']]){
        const row=node('div','');row.append(node('small',label),node('strong',String(value)));grid.append(row);}
    }
    const refresh=()=>paint(c.refresh());button.onclick=async()=>{const p=c.read();paint(c.view());paint(await p);};refresh();
    return Object.freeze({refresh,dispose(){disposed=true;c.dispose();root.replaceChildren();button.onclick=null;}});
  }
  return Object.freeze({create,mount});
})();
if(typeof module!=='undefined'&&module.exports)module.exports=directorHybridPreparedPreviewFixtureUI;
