/* Explicit one-read metadata panel for actual prepared LOCAL V2 context.
 * No normal index loading, route, raw prompt, response, send or START.
 */
'use strict';
const directorPreparedPreviewFixtureUI=(()=>{
  const id=/^[a-f0-9]{32}$/;
  const keys=['project','conversation','revision','generation','session','enabled','stop','visible'];
  const meta=['version','project','conversation','revision','generation','session','role','route','data_class','model',
    'input_bytes','overhead_tokens','input_limit','output_limit','context_window','actual_token_count','transport_started',
    'cloud_export','billing_inference','runtime_admission','limits','used'];
  function shape(v,k){return !!v&&Object.getPrototypeOf(v)===Object.prototype&&Reflect.ownKeys(v).length===k.length&&
    k.every(x=>{const d=Object.getOwnPropertyDescriptor(v,x);return d&&Object.hasOwn(d,'value');});}
  const scopeKeys=keys.slice(0,5),same=(a,b)=>!!a&&!!b&&keys.every(k=>a[k]===b[k]);
  const uint=(n,min,max)=>Number.isSafeInteger(n)&&n>=min&&n<=max;
  function current(observe){
    try{const s=observe();return shape(s,keys)&&['project','conversation','session'].every(k=>typeof s[k]==='string'&&id.test(s[k]))&&
      uint(s.revision,0,Number.MAX_SAFE_INTEGER)&&uint(s.generation,0,Number.MAX_SAFE_INTEGER)&&s.enabled===true&&s.stop===false&&s.visible===true?Object.freeze({...s}):null;}catch{return null;}
  }
  function valid(r,s){
    try{
      if(!shape(r,['status','operational_authority','preview'])||r.status!=='PREPARED_NOT_SENT'||r.operational_authority!==false||!shape(r.preview,meta))return null;
      const p=r.preview;
      if(!scopeKeys.every(k=>p[k]===s[k])||p.version!=='director_prepared_preview_fixture_v1'||p.role!=='director'||p.route!=='local'||p.data_class!=='LOCAL'||p.model!=='fixture-inert'||
        !uint(p.input_bytes,1,4800)||!uint(p.overhead_tokens,0,256)||!uint(p.input_limit,1,4800)||p.input_bytes+p.overhead_tokens>p.input_limit||
        p.output_limit!==3000||p.context_window!==8192||p.input_limit+p.output_limit>8192||p.actual_token_count!=='UNKNOWN'||
        p.transport_started!==false||p.cloud_export!==false||p.billing_inference!==false||p.runtime_admission!=='NOT_AUTHORIZED_NEW_PROTECTED_POLICY_REQUIRED'||
        !shape(p.limits,['steps','local','cloud','tool','seconds'])||!shape(p.used,['steps','local','cloud','tool'])||
        !Object.entries({steps:4,local:1,cloud:0,tool:1,seconds:600}).every(([k,v])=>p.limits[k]===v)||
        !Object.values(p.used).every(x=>x===0))return null;
      // Only presentation metadata, no identity or opaque request material.
      return Object.freeze({input_bytes:p.input_bytes,overhead_tokens:p.overhead_tokens,input_limit:p.input_limit,
        output_limit:p.output_limit,context_window:p.context_window,local:p.limits.local,cloud:p.limits.cloud,steps:p.limits.steps,tool:p.limits.tool,seconds:p.limits.seconds});
    }catch{return null;}
  }
  function create({observe,readPreview,deadlineMs=10000}){
    if(typeof observe!=='function'||typeof readPreview!=='function'||!uint(deadlineMs,1,10000))throw Error('HOLD');
    let active=null,shown=null,flight=null,closed=false,status='HOLD';
    const used=new Set(),key=s=>scopeKeys.map(k=>s[k]).join(':');
    function view(){return Object.freeze({status,metadata:shown,canRead:!!active&&!flight&&!used.has(key(active)),operational_authority:false});}
    function refresh(){
      const now=closed?null:current(observe);
      if(!same(now,active)){if(flight)flight.invalid=true;active=now;shown=null;status=active?'READY':'HOLD';}
      return view();
    }
    async function read(){
      refresh();if(!active||flight||used.has(key(active)))return view();
      const op={scope:active,invalid:false};flight=op;used.add(key(active));shown=null;status='READING';
      let result=null,timer;
      try{const deadline=new Promise(resolve=>{timer=setTimeout(()=>resolve(null),deadlineMs);});
        result=await Promise.race([readPreview(Object.freeze(Object.fromEntries(scopeKeys.map(k=>[k,op.scope[k]])))),deadline]);}
      catch{}finally{clearTimeout(timer);}
      refresh();if(!op.invalid&&same(active,op.scope)){shown=valid(result,op.scope);status=shown?'PREPARED_NOT_SENT':'HOLD';}
      else{shown=null;status='HOLD';}
      flight=null;return view();
    }
    function dispose(){closed=true;refresh();}
    return Object.freeze({refresh,read,view,dispose});
  }
  function mount(root,options){
    const c=create(options),doc=root.ownerDocument;
    const node=(tag,text)=>{const n=doc.createElement(tag);n.textContent=text;return n;};
    const title=node('h3','Director LOCAL · cerere pregătită (fixture)'),button=node('button','Verifică sumarul cererii'),
      status=node('p',''),grid=node('div','');
    button.type='button';status.setAttribute('role','status');grid.className='budget-grid';
    root.replaceChildren(title,button,status,grid);let disposed=false;
    function paint(v){
      if(disposed)return;button.disabled=!v.canRead;grid.replaceChildren();
      status.textContent=v.status==='PREPARED_NOT_SENT'?'PREPARED_NOT_SENT · fără transport sau răspuns AI.':
        v.status==='READING'?'Se verifică sumarul…':v.status==='READY'?'Așteaptă verificarea explicită.':'HOLD · nicio cerere afișată.';
      if(v.metadata){
        const m=v.metadata;
        for(const [label,value] of [['Rol / rută','Director / LOCAL'],['Model','fixture-inert (nu a rulat)'],
          ['Intrare (octeți UTF-8)',m.input_bytes],['Overhead conservator',m.overhead_tokens],['Cap intrare (conservator)',m.input_limit],
          ['Limită ieșire',m.output_limit],['Fereastră context',m.context_window],['Tokeni reali','Necunoscuți'],
          ['Apeluri locale 0 / limită',m.local],['Apeluri cloud 0 / limită',m.cloud],['Pași 0 / limită',m.steps],['Tool 0 / limită',m.tool],
          ['Durată maximă (s)',m.seconds],['Admitere runtime','NEAUTORIZATĂ'],['Cost real','Necunoscut / fără apel']]){
          const row=node('div','');row.append(node('small',label),node('strong',String(value)));grid.append(row);}
      }
    }
    const refresh=()=>paint(c.refresh());
    button.onclick=async()=>{const p=c.read();paint(c.view());paint(await p);};
    refresh();return Object.freeze({refresh,dispose(){disposed=true;c.dispose();root.replaceChildren();button.onclick=null;}});
  }
  return Object.freeze({create,mount});
})();
if(typeof module!=='undefined'&&module.exports)module.exports=directorPreparedPreviewFixtureUI;
