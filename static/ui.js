const identity = document.documentElement.dataset;
// NZ673 optional fixture marker: normal index never loads the host module.
const projectMemoryManagementInitial=Object.freeze({root:document.documentElement,marker:identity.projectMemoryManagementFixture,session:identity.projectMemoryManagementSession,keys:Object.freeze(Object.keys(identity))});
const selectedOfflineKeys=['selectedOfflineFixture','selectedOfflineProject','selectedOfflineConversation','selectedOfflineMid'];
const selectedOfflineInitial=selectedOfflineKeys.map(k=>identity[k]);
const selectedOfflinePresented=selectedOfflineKeys.some(k=>Object.prototype.hasOwnProperty.call(identity,k));
const pumpInputKeys=['selectedPumpInputFixture','selectedPumpInputProject','selectedPumpInputConversation','selectedPumpInputPhase'];
const pumpInputRoot=document.documentElement;
const pumpInputInitial=pumpInputKeys.map(k=>identity[k]);
const pumpInputOwn=ds=>Object.keys(ds||{}).filter(k=>k.startsWith('selectedPumpInput'));
const pumpInputPresented=pumpInputOwn(identity).length>0;
const pumpInputConflicts=[...selectedOfflineKeys,'selectedPumpFixture','selectedPumpProject','selectedPumpConversation','selectedPumpMid','selectedResearchFixture','selectedResearchProject','selectedResearchConversation','selectedResearchMid','selectedSoftwareFixture','selectedSoftwareProject','selectedSoftwareConversation','selectedSoftwareMid','offlineDemo','budgetPreviewFixture','budgetPreviewKind','projectMissionHandoffFixture','projectCreateFixture','projectAppendFixture','projectDraftFixture','projectContextFixture','projectGoalPreflightFixture','projectRegisterFixture','projectFileTreeFixture','projectFileTextPreviewFixture'];
const pumpInputInitialValid=pumpInputPresented&&pumpInputOwn(identity).length===pumpInputKeys.length&&pumpInputInitial[0]==='1'&&pumpInputInitial.slice(1,3).every(x=>typeof x==='string'&&/^[0-9a-f]{32}$/.test(x))&&['OLD','NEW'].includes(pumpInputInitial[3])&&!pumpInputConflicts.some(k=>Object.prototype.hasOwnProperty.call(identity,k));
let pumpInputSeen=pumpInputPresented;
function pumpInputRestricted(){
  if(pumpInputOwn(document.documentElement.dataset).length)pumpInputSeen=true;
  return pumpInputSeen
}
if(typeof MutationObserver==='function'){
  const all=[...pumpInputKeys,...pumpInputConflicts].map(k=>'data-'+k.replace(/[A-Z]/g,m=>'-'+m.toLowerCase()));
  new MutationObserver(records=>{
    if(pumpInputOwn(document.documentElement.dataset).length||
       records.some(r=>r.attributeName?.startsWith('data-selected-pump-input-')||Array.from(r.addedNodes||[]).some(n=>n.dataset&&pumpInputOwn(n.dataset).length)))pumpInputSeen=true;
    if(pumpInputView&&pumpInputClosed)return;
    if(!pumpInputView){
      if(pumpInputPresented&&(document.documentElement!==pumpInputRoot||records.some(r=>r.target===pumpInputRoot&&(all.includes(r.attributeName)||r.attributeName?.startsWith('data-selected-pump-input-'))||Array.from(r.removedNodes||[]).some(n=>pumpResultWithin(pumpInputRoot,n)))))pumpInputClosed=true;
      if(pumpInputSeen&&!pumpInputPresented&&!pumpInputClosed){pumpInputClosed=true;pumpResultQuarantine()}
      return
    }
    const v=pumpInputView,watched=[v.main,v.aside,v.header,v.stop,...Object.values(v.nodes)];
    if(records.some(r=>r.target===pumpInputRoot&&(all.includes(r.attributeName)||r.attributeName?.startsWith('data-selected-pump-input-'))||Array.from(r.removedNodes||[]).some(n=>watched.some(w=>pumpResultWithin(w,n))))||
       !pumpInputCurrent())pumpInputInvalidate()
  }).observe(document,{subtree:true,childList:true,attributes:true})
}
const pumpResultKeys=['selectedPumpFixture','selectedPumpProject','selectedPumpConversation','selectedPumpMid'];
const pumpResultRoot=document.documentElement;
const pumpResultInitial=pumpResultKeys.map(k=>identity[k]);
const pumpResultPresented=pumpResultKeys.some(k=>Object.prototype.hasOwnProperty.call(identity,k));
const pumpResultConflictKeys=[...pumpInputKeys,...selectedOfflineKeys,'selectedResearchFixture','selectedResearchProject','selectedResearchConversation','selectedResearchMid','selectedSoftwareFixture','selectedSoftwareProject','selectedSoftwareConversation','selectedSoftwareMid','offlineDemo','budgetPreviewFixture','budgetPreviewKind','projectMissionHandoffFixture','projectCreateFixture','projectAppendFixture','projectDraftFixture','projectContextFixture','projectGoalPreflightFixture','projectRegisterFixture','projectFileTreeFixture','projectFileTextPreviewFixture'];
const pumpResultInitialValid=pumpResultPresented&&pumpResultInitial[0]==='1'&&pumpResultInitial.slice(1).every(x=>typeof x==='string'&&/^[0-9a-f]{32}$/.test(x))&&!pumpResultConflictKeys.some(k=>Object.prototype.hasOwnProperty.call(identity,k));
let pumpResultSeen=pumpResultPresented;
function pumpResultRestricted(){
  if(pumpResultKeys.some(k=>Object.prototype.hasOwnProperty.call(document.documentElement.dataset,k)))pumpResultSeen=true;
  return pumpResultSeen
}
if(typeof MutationObserver==='function'){
  const markerAttrs=[...pumpResultKeys,...pumpResultConflictKeys].map(k=>'data-'+k.replace(/[A-Z]/g,m=>'-'+m.toLowerCase()));
  new MutationObserver(records=>{
    if(pumpResultKeys.some(k=>Object.prototype.hasOwnProperty.call(document.documentElement.dataset,k))||
       records.some(r=>pumpResultKeys.some(k=>r.attributeName==='data-'+k.replace(/[A-Z]/g,m=>'-'+m.toLowerCase()))||
         Array.from(r.addedNodes||[]).some(n=>n.dataset&&pumpResultKeys.some(k=>Object.prototype.hasOwnProperty.call(n.dataset,k)))))pumpResultSeen=true;
    if(!pumpResultView){
      if(pumpResultPresented&&(document.documentElement!==pumpResultRoot||records.some(r=>Array.from(r.removedNodes||[]).some(n=>pumpResultWithin(pumpResultRoot,n)))))pumpResultClosed=true;
      if(pumpResultPresented&&records.some(r=>r.target===pumpResultRoot&&markerAttrs.includes(r.attributeName)))pumpResultClosed=true;
      if(pumpResultSeen&&!pumpResultPresented&&!pumpResultClosed){
        pumpResultClosed=true;
        // A late/partial marker is never a presentation capability. Stop
        // all old views and hide their content, but keep the fixed STOP header.
        pumpResultQuarantine()
      }
      return
    }
    const v=pumpResultView,watched=[v.main,v.aside,v.header,v.stop,...Object.values(v.nodes)];
    if(records.some(r=>r.target===pumpResultRoot&&markerAttrs.includes(r.attributeName)||
       Array.from(r.removedNodes||[]).some(n=>watched.some(w=>pumpResultWithin(w,n))))||
       !document.hidden&&!pumpResultCurrent())pumpResultInvalidate()
  }).observe(document,{subtree:true,childList:true,attributes:true,attributeFilter:[...markerAttrs,'hidden','inert']})
}

const researchResultKeys=['selectedResearchFixture','selectedResearchProject','selectedResearchConversation','selectedResearchMid'];
const researchResultRoot=document.documentElement;
const researchResultInitial=researchResultKeys.map(k=>identity[k]);
const researchResultPresented=researchResultKeys.some(k=>Object.prototype.hasOwnProperty.call(identity,k));
const researchResultConflictKeys=[...pumpInputKeys,...selectedOfflineKeys,...pumpResultKeys,'selectedSoftwareFixture','selectedSoftwareProject','selectedSoftwareConversation','selectedSoftwareMid','offlineDemo','budgetPreviewFixture','budgetPreviewKind','projectMissionHandoffFixture','projectCreateFixture','projectAppendFixture','projectDraftFixture','projectContextFixture','projectGoalPreflightFixture','projectRegisterFixture','projectFileTreeFixture','projectFileTextPreviewFixture'];
const researchResultInitialValid=researchResultPresented&&researchResultInitial[0]==='1'&&researchResultInitial.slice(1).every(x=>typeof x==='string'&&/^[0-9a-f]{32}$/.test(x))&&!researchResultConflictKeys.some(k=>Object.prototype.hasOwnProperty.call(identity,k));
let researchResultSeen=researchResultPresented;
function researchResultRestricted(){
  if(researchResultKeys.some(k=>Object.prototype.hasOwnProperty.call(document.documentElement.dataset,k)))researchResultSeen=true;
  return researchResultSeen
}
if(typeof MutationObserver==='function'){
  const markerAttrs=[...researchResultKeys,...researchResultConflictKeys].map(k=>'data-'+k.replace(/[A-Z]/g,m=>'-'+m.toLowerCase()));
  new MutationObserver(records=>{
    if(researchResultKeys.some(k=>Object.prototype.hasOwnProperty.call(document.documentElement.dataset,k))||
       records.some(r=>researchResultKeys.some(k=>r.attributeName==='data-'+k.replace(/[A-Z]/g,m=>'-'+m.toLowerCase()))||
         Array.from(r.addedNodes||[]).some(n=>n.dataset&&researchResultKeys.some(k=>Object.prototype.hasOwnProperty.call(n.dataset,k)))))researchResultSeen=true;
    if(!researchResultView){
      if(researchResultPresented&&records.some(r=>r.target===researchResultRoot&&markerAttrs.includes(r.attributeName)))researchResultClosed=true;
      if(researchResultSeen&&!researchResultPresented&&!researchResultClosed){
        researchResultClosed=true;
        // A late/partial marker is never a presentation capability. Stop
        // all old views and hide their content, but keep the fixed STOP header.
        researchResultQuarantine()
      }
      return
    }
    const v=researchResultView,watched=[v.main,v.aside,v.header,v.stop,...Object.values(v.nodes)];
    if(records.some(r=>r.target===researchResultRoot&&markerAttrs.includes(r.attributeName)||
       Array.from(r.removedNodes||[]).some(n=>watched.some(w=>researchResultWithin(w,n))))||
       !document.hidden&&!researchResultCurrent())researchResultInvalidate()
  }).observe(document,{subtree:true,childList:true,attributes:true,attributeFilter:[...markerAttrs,'hidden','inert']})
}

const softwareResultKeys=['selectedSoftwareFixture','selectedSoftwareProject','selectedSoftwareConversation','selectedSoftwareMid'];
const softwareResultRoot=document.documentElement;
const softwareResultInitial=softwareResultKeys.map(k=>identity[k]);
const softwareResultPresented=softwareResultKeys.some(k=>Object.prototype.hasOwnProperty.call(identity,k));
const softwareResultConflictKeys=[...pumpInputKeys,...selectedOfflineKeys,...pumpResultKeys,...researchResultKeys,'offlineDemo','budgetPreviewFixture','budgetPreviewKind','projectMissionHandoffFixture','projectCreateFixture','projectAppendFixture','projectDraftFixture','projectContextFixture','projectGoalPreflightFixture','projectRegisterFixture','projectFileTreeFixture','projectFileTextPreviewFixture'];
const softwareResultInitialValid=softwareResultPresented&&softwareResultInitial[0]==='1'&&softwareResultInitial.slice(1).every(x=>typeof x==='string'&&/^[0-9a-f]{32}$/.test(x))&&!softwareResultConflictKeys.some(k=>Object.prototype.hasOwnProperty.call(identity,k));
let softwareResultSeen=softwareResultPresented;
function softwareResultRestricted(){
  if(softwareResultKeys.some(k=>Object.prototype.hasOwnProperty.call(document.documentElement.dataset,k)))softwareResultSeen=true;
  return softwareResultSeen
}
function selectedOfflineRestricted(){return pumpInputRestricted()||pumpResultRestricted()||researchResultRestricted()||softwareResultRestricted()||selectedOfflinePresented||selectedOfflineKeys.some(k=>Object.prototype.hasOwnProperty.call(document.documentElement.dataset,k))}

if(typeof MutationObserver==='function'){
  const markerAttrs=[...softwareResultKeys,...softwareResultConflictKeys].map(k=>'data-'+k.replace(/[A-Z]/g,m=>'-'+m.toLowerCase()));
  new MutationObserver(records=>{
    if(records.some(r=>r.target===softwareResultRoot&&softwareResultKeys.some(k=>r.attributeName==='data-'+k.replace(/[A-Z]/g,m=>'-'+m.toLowerCase()))))softwareResultSeen=true;
    if(!softwareResultView){
      if(softwareResultPresented&&records.some(r=>r.target===softwareResultRoot&&markerAttrs.includes(r.attributeName)))softwareResultClosed=true;
      return
    }
    const v=softwareResultView,watched=[v.main,v.aside,v.header,v.stop,...Object.values(v.nodes)];
    if(records.some(r=>r.target===softwareResultRoot&&markerAttrs.includes(r.attributeName)||
       Array.from(r.removedNodes||[]).some(n=>watched.some(w=>softwareResultWithin(w,n))))||
       !document.hidden&&!softwareResultCurrent())softwareResultInvalidate()
  }).observe(document,{subtree:true,childList:true,attributes:true,attributeFilter:[...markerAttrs,'hidden','inert']})
}


const $=id=>document.getElementById(id); let token=null, pairingBusy=false, pairingInvalid=false; let selected=null, providers={}, polling=false; let projectMode=false, offlineView=identity.offlineDemo==='1';
const labels={planning:'Planificare',approval:'Așteaptă aprobarea',running:'În execuție',done:'Finalizat',failed:'Eșuat',interrupted:'Întrerupt',pending:'În așteptare',waiting:'Așteaptă ChatGPT'};
async function downloadFile(path,name){if(typeof selectedOfflineRestricted==='function'&&selectedOfflineRestricted())throw Error('HOLD · fixture selectat');if(offlineDemoActive())throw Error('HOLD · demo offline');if(typeof projectMode!=='undefined'&&projectMode)throw Error('HOLD · vizualizare doar în citire');const current=requireSession();let r=await fetch(path,{headers:{'X-Studio-Token':current},cache:'no-store',redirect:'error'});if(offlineDemoActive()||current!==token||typeof projectMode!=='undefined'&&projectMode)throw Error('Sesiune închisă');if(r.status===503)throw Error('Server local ocupat; reîncearcă manual.');if(!r.ok){let j=await r.json();checkSessionResponse(r,j,current);throw Error(j.error||'Export blocat')}let blob=await r.blob();if(offlineDemoActive()||current!==token||typeof projectMode!=='undefined'&&projectMode)throw Error('Sesiune închisă');let href=URL.createObjectURL(blob);let a=document.createElement('a');a.href=href;a.download=name||'export';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(href),1000)}
function offlineDemoActive(){return (typeof pumpInputRestricted==='function'&&pumpInputRestricted())||(typeof pumpResultRestricted==='function'&&pumpResultRestricted())||(typeof researchResultRestricted==='function'&&researchResultRestricted())||(typeof softwareResultRestricted==='function'&&softwareResultRestricted())||(typeof offlineView!=='undefined'&&offlineView)||document.documentElement?.dataset?.offlineDemo==='1'}
function requireSession(){if(!token)throw Error('LOCKED · asociere necesară');return token}
function lockSession(){
  if(typeof pumpInputRestricted==='function'&&pumpInputRestricted())pumpInputInvalidate();else if(typeof pumpResultInvalidate==='function'&&typeof pumpResultRestricted==='function'&&pumpResultRestricted())pumpResultInvalidate();else if(typeof researchResultInvalidate==='function'&&typeof researchResultRestricted==='function'&&researchResultRestricted())researchResultInvalidate();else if(typeof softwareResultInvalidate==='function'&&typeof softwareResultRestricted==='function'&&softwareResultRestricted())softwareResultInvalidate();else if(typeof selectedOfflineInvalidate==='function'&&typeof selectedOfflineRestricted==='function'&&selectedOfflineRestricted())selectedOfflineInvalidate();
  token=null;pairingInvalid=true;cancelObservation();if(typeof offlineIsaClear==='function')offlineIsaClear();
  if(typeof projectSessionClear==='function')projectSessionClear();
  for(const node of document.querySelectorAll('body > aside, body > main')){node.inert=true;node.hidden=true}
  $('pairing-panel').hidden=false;$('pairing-form').hidden=true;
  $('pairing-status').textContent=(typeof pumpResultRestricted==='function'&&pumpResultRestricted()||typeof researchResultRestricted==='function'&&researchResultRestricted())?'LOCKED · prezentare privată; asocierea este furnizată independent. Nu se retrimite STOP.':
    'LOCKED · sesiune invalidă sau refuzată. Reîncarcă pagina și cere un cod nou. Nu se retrimite STOP.'+(projectCreateLockWarning?' Operația anterioară este neconfirmată; verifică manual datele inițiale. Nu retrimite.':'');
}
function checkSessionResponse(r,j,current){
  if(current!==token)throw Error('Sesiune închisă');
  if(r.status===403){lockSession();throw Error('Sesiune invalidă')}
}
function projectReadPath(path){
  return typeof path==='string'&&path===path.trim()&&/^\/api\/projects(?:\/[0-9a-f]{32}(?:\/conversations(?:\/[0-9a-f]{32})?)?)?$/.test(path)
}
async function api(path,body,signal){
  const current=requireSession(),projectRead=body===undefined&&projectReadPath(path);
  if(typeof path==='string'&&path.startsWith('/api/projects/')&&!projectReadPath(path))throw Error('HOLD · operație fixture dedicată');
  if(body!==undefined&&typeof path==='string'&&(path==='/api/projects'||path.startsWith('/api/projects/')))throw Error('HOLD · operație fixture dedicată');
  const globalStop=path==='/api/security/status'&&body===undefined||path==='/api/security/emergency-stop'&&body!==undefined;
  const checkView=()=>{
    if(current!==token||projectRead&&signal?.aborted)throw Error('Sesiune închisă');
    if(typeof selectedOfflineRestricted==='function'&&selectedOfflineRestricted()&&!(path==='/api/security/emergency-stop'&&body!==undefined))throw Error('HOLD · fixture selectat');
    if(typeof pumpInputRestricted==='function'&&pumpInputRestricted()&&!(path==='/api/security/emergency-stop'&&body&&typeof body==='object'&&!Array.isArray(body)&&Object.keys(body).length===0))throw Error('HOLD · input PUMP');
    if(typeof pumpResultRestricted==='function'&&pumpResultRestricted()&&!(path==='/api/security/emergency-stop'&&body&&typeof body==='object'&&!Array.isArray(body)&&Object.keys(body).length===0))throw Error('HOLD · fixture PUMP');
    if(typeof researchResultRestricted==='function'&&researchResultRestricted()&&!(path==='/api/security/emergency-stop'&&body&&typeof body==='object'&&!Array.isArray(body)&&Object.keys(body).length===0))throw Error('HOLD · fixture RESEARCH');
    if(typeof softwareResultRestricted==='function'&&softwareResultRestricted()&&!(path==='/api/security/emergency-stop'&&body&&typeof body==='object'&&!Array.isArray(body)&&Object.keys(body).length===0))throw Error('HOLD · fixture SOFTWARE');
    if(offlineDemoActive()&&!globalStop)throw Error('HOLD · demo offline');
    if(typeof projectMode!=='undefined'&&(projectMode?!projectRead&&!globalStop:projectRead))throw Error('HOLD · vizualizare doar în citire');
  };
  checkView();
  let r=await fetch(path,body===undefined?{signal,cache:'no-store',redirect:'error',headers:{'X-Studio-Token':current}}:{method:'POST',cache:'no-store',redirect:'error',headers:{'Content-Type':'application/json','X-Studio-Token':current},body:JSON.stringify(body)});
  checkView();
  if(r.status===503)throw Error('Server local ocupat; reîncearcă manual.');
  if(projectRead){
    // NZ433 default OFF is a specific authorized 403, not invalid pairing.
    // Other 403s retain the existing lock behavior. Never let an aborted
    // stale project request lock or publish into a later selection.
    const raw=await r.text();checkView();
    let j;
    try{
      if(typeof raw!=='string'||raw.length>262144||new TextEncoder().encode(raw).length>262144)throw Error('LIMIT');
      j=JSON.parse(raw);
    }catch(e){
      checkSessionResponse(r,null,current);throw Error(e?.message==='LIMIT'?'LIMIT':'HOLD')
    }
    const code=j&&typeof j==='object'&&!Array.isArray(j)&&Object.keys(j).length===1&&typeof j.error==='string'?j.error:null;
    if(r.status===403&&code==='HOLD_DENIED')throw Error('HOLD_DENIED');
    checkSessionResponse(r,j,current);
    if(!r.ok){
      const known=r.status===404&&code==='NOT_FOUND'||r.status===413&&code==='LIMIT'||
        r.status===409&&['HOLD_MISSING','HOLD_DENIED','HOLD_CHANGED','HOLD_UNSUPPORTED'].includes(code);
      throw Error(known?code:'HOLD')
    }
    return j
  }
  let j=await r.json();checkView();checkSessionResponse(r,j,current);if(!r.ok)throw Error(j.error);return j
}
function err(e){const node=$('error');if(!node||offlineDemoActive())return;node.textContent=e.message;node.hidden=false;setTimeout(()=>{if($('error')===node)node.hidden=true},7000)}
function el(tag,txt,cls){let a=document.createElement(tag);if(txt!==undefined)a.textContent=txt;if(cls)a.className=cls;return a}
function entry(parent,title,sub,status){let r=el('div',undefined,'entry'),l=el('div');l.append(el('div',title));if(sub)l.append(el('small',sub));r.append(l);if(status)r.append(el('span',labels[status]||status,'state '+status));parent.append(r);return r}
let initialized=false;
function shortTitle(m){if(m.title)return m.title;let lines=m.goal.split(/\n/).map(x=>x.trim()).filter(Boolean);let t=lines[0]||'Misiune';if(/^misiune de cercetare/i.test(t)&&lines.length>1)t=lines[1];return t.length>100?t.slice(0,97)+'…':t}
function quotaEditor(qs){let root=$('quota-edit');root.replaceChildren();let head=el('div',undefined,'quota-row quota-heading');for(let t of ['Model','RPM','TPM intrare','RPD','Externe azi'])head.append(el('span',t));root.append(head);for(let q of qs){let r=el('div',undefined,'quota-row');r.dataset.model=q.model;r.append(el('span',q.model));for(let [k,v] of [['rpm',q.limits[0]],['tpm',q.limits[1]],['rpd',q.limits[2]],['external',q.external||0]]){let x=el('input');x.type='number';x.min='0';x.max='1000000000';x.required=true;x.value=v;x.dataset.key=k;x.setAttribute('aria-label',q.model+' '+k);r.append(x)}root.append(r)}}
$('quota-form').onsubmit=async ev=>{ev.preventDefault();let rows={};for(let r of $('quota-edit').querySelectorAll('[data-model]'))rows[r.dataset.model]=Object.fromEntries([...r.querySelectorAll('input')].map(x=>[x.dataset.key,Number(x.value)]));try{await api('/api/quotas/config',{rows});await refreshProviders();$('gemini-info').textContent='Limite salvate.'}catch(e){err(e)}};
let editingTask=null, activeMission=null, configMission=null;
function goalLength(){$('advisor').checked=false;let n=$('goal').value.length;$('goal-length').textContent=n.toLocaleString('ro-RO')+' / 200.000 caractere'+(n>200000?' · text prea lung, nu va fi trunchiat automat':'');$('goal').setCustomValidity(n>200000?'Maximum 200.000 caractere.':'')}
$('goal').addEventListener('input',goalLength);$('checks').addEventListener('change',()=>$('advisor').checked=false);$('profiles').addEventListener('change',()=>$('advisor').checked=false);goalLength();
$('settings-nav').onclick=()=>{if(offlineDemoActive())return;compose();$('connections').open=true;$('quota-settings').open=true;$('connections').scrollIntoView({behavior:'smooth'})};
$('mission-config-form').onsubmit=async ev=>{ev.preventDefault();try{await api('/api/missions/'+selected+'/config',{profile:$('mission-profile').value,budget:Number($('mission-budget').value),use_current_models:$('mission-model-refresh').checked});configMission=null;await render(selected)}catch(e){err(e)}};
$('duplicate').onclick=()=>{if(!activeMission)return;let goal=activeMission.goal;compose();$('goal').value=goal;goalLength();document.querySelector('input[name=mode][value=live]').checked=true;$('providerselect').hidden=false;window.scrollTo(0,0)};

function editParams(id,t){editingTask={id,tid:t.id};$('params-text').value=JSON.stringify(t.params||{},null,2);$('params-error').textContent='';$('params-dialog').showModal()}
$('params-close').onclick=()=>$('params-dialog').close();$('params-form').onsubmit=async ev=>{ev.preventDefault();try{await api('/api/missions/'+editingTask.id+'/params/'+editingTask.tid,{params:JSON.parse($('params-text').value)});$('params-dialog').close();await render(editingTask.id)}catch(e){$('params-error').textContent=e.message}};

async function refreshProviders(){if(offlineDemoActive())return;$('advisor').checked=false;let chosen=[...$('checks').querySelectorAll('input:checked')].map(x=>x.value);const snapshot=await api('/api/providers');if(offlineDemoActive())return;providers=snapshot;$('advisor').checked=false;$('providers').replaceChildren();$('checks').replaceChildren();let g=providers.gemini_status;for(let p of ['ollama','chatgpt','gemini','research','python','lab','codex','claude','external_ai','memory','data']){let names={ollama:'Ollama · '+providers.model,chatgpt:'ChatGPT · asistat',gemini:'Gemini / Gemma · router',research:'Crossref · bibliografie',python:'Python · ISA',lab:'Python · laborator general',codex:'Codex',claude:'Claude',external_ai:'Router multi-furnizor',memory:'Memorie semantică locală',data:'NASA POWER · date reale'};let subtitles={ollama:identity.agent+' · manager local',chatgpt:'Transfer manual',gemini:'API direct · '+g.verified.length+' modele testate în sesiune',research:'Metadate DOI, nu text integral',python:'Calcule ISA deterministe',lab:providers.lab_status.reason,codex:'CLI opțional',claude:'CLI opțional',external_ai:'Numai rute autorizate',memory:'EmbeddingGemma local',data:'Descărcări publice, proveniență'};let st=p==='chatgpt'?'Asistat':p==='gemini'?(g.configured?(g.persisted?'Salvat · conectare automată':'Configurat'):'Neconfigurat'):p==='lab'&&!providers[p]?'Blocat · calificare necesară':providers[p]?'Disponibil':'Nedetectat';entry($('providers'),names[p],subtitles[p],st);if(p!=='ollama'){let l=el('label'),i=el('input');i.type='checkbox';i.value=p;i.disabled=!providers[p];i.checked=!!providers[p]&&(chosen.includes(p)||(!initialized&&['gemini','research','python','lab','codex'].includes(p)));l.append(i,document.createTextNode(' '+names[p]));$('checks').append(l)}}
let prev=$('gemini-model').value||g.model;let selectedModels=[...$('model-choices').querySelectorAll('input:checked')].map(x=>x.value);$('gemini-model').replaceChildren();$('model-choices').replaceChildren();$('quota-list').replaceChildren();for(let q of g.quotas){let op=el('option',q.model);op.value=q.model;$('gemini-model').append(op);let l=el('label'),i=el('input');i.type='checkbox';i.value=q.model;i.checked=(initialized?selectedModels:g.enabled).includes(q.model);i.disabled=q.limits.some(x=>x===0)||!!(g.registry?.catalog?.[q.model]&&(!g.registry.catalog[q.model].present||!g.registry.catalog[q.model].candidate||g.registry.catalog[q.model].alias));if(i.disabled)i.checked=false;l.append(i,document.createTextNode(' '+q.model+(q.confirmed?' · testat anterior':'')));$('model-choices').append(l);let r=entry($('quota-list'),q.model,`${q.rpm}/${q.limits[0]} RPM · ${q.tpm.toLocaleString()}/${q.limits[1].toLocaleString()} TPM intrare`+(q.cooldown_seconds?' · '+q.cooldown_reason+' / '+q.cooldown_seconds+'s':''),`${q.rpd+(q.external||0)}/${q.limits[2]} RPD`);let pr=el('progress');pr.max=Math.max(1,q.limits[2]);pr.value=q.rpd+(q.external||0);r.firstChild.append(pr)}quotaEditor(g.quotas);$('gemini-model').value=prev; if(!$('gemini-model').value)$('gemini-model').value=g.model;$('free-confirm').checked=g.free_confirmed||$('free-confirm').checked;$('gemini-key').placeholder=g.configured?'Cheie deja configurată (opțional: înlocuiește)':'Cheie Gemini';$('gemini-forget').hidden=!g.configured&&!g.storage_warning;if(!initialized)$('gemini-info').textContent=g.storage_warning||(g.persisted?'Configurație încărcată automat din Windows.':'');initialized=true;renderRegistry(g);}
$('quota-refresh').onclick=()=>refreshProviders().catch(err);
let manualTask=null;
async function openManual(id,tid){let p=await api('/api/missions/'+id+'/prompt/'+tid);if(selected!==id)return;manualTask={id,tid};$('manual-prompt').value=p.prompt;$('manual-answer').value='';$('manual').hidden=false;$('manual').scrollIntoView({behavior:'smooth'});}
$('manual-close').onclick=()=>{$('manual').hidden=true;manualTask=null;};
$('copy-prompt').onclick=async()=>{try{await navigator.clipboard.writeText($('manual-prompt').value)}catch(e){$('manual-prompt').select();err(Error('Copiază cu Ctrl+C.'))}};
$('manual-submit').onclick=async()=>{if(!manualTask)return;let b=$('manual-submit');b.disabled=true;try{await api('/api/missions/'+manualTask.id+'/answer/'+manualTask.tid,{answer:$('manual-answer').value});$('manual').hidden=true;manualTask=null;await render(selected)}catch(e){err(e)}finally{b.disabled=false}};
$('gemini-config').onsubmit=async ev=>{ev.preventDefault();let b=ev.submitter;b.disabled=true;try{let g=await api('/api/gemini/config',{key:$('gemini-key').value.trim(),model:$('gemini-model').value.trim(),enabled:[...$('model-choices').querySelectorAll('input:checked')].map(x=>x.value),free:$('free-confirm').checked});$('gemini-key').value='';$('gemini-info').textContent=g.persisted?'Salvat securizat. Se va încărca automat la următoarea pornire.':g.storage_warning;await refreshProviders()}catch(e){err(e)}finally{b.disabled=false}};
$('gemini-forget').onclick=async()=>{if(!confirm(`Ștergi cheia Gemini din ${identity.project}? Misiunile active pot pierde accesul la API.`))return;try{await api('/api/gemini/forget',{});initialized=false;$('gemini-key').value='';$('gemini-model').value='';$('free-confirm').checked=false;await refreshProviders();$('gemini-info').textContent='Cheia a fost ștearsă din aplicație.'}catch(e){err(e)}};
$('gemini-test').onclick=async()=>{let b=$('gemini-test');b.disabled=true;$('gemini-info').textContent='Test API în curs…';try{let r=await api('/api/gemini/test',{model:$('gemini-model').value});$('gemini-info').textContent='Răspuns API: '+r.answer+' · '+r.probe.last_seconds+'s · '+(r.probe.last_ok?'test trecut':'format neașteptat');await refreshProviders()}catch(e){$('gemini-info').textContent=e.message;err(e)}finally{b.disabled=false}};
function compose(){if(offlineDemoActive())return;if(projectMode&&!projectExit())return;$('advisor').checked=false;hideAgent();$('ecosystem').hidden=true;$('external').hidden=true;$('intelligence').hidden=true;selected=null;$('manual').hidden=true;manualTask=null;$('compose').hidden=false;$('detail').hidden=true;refreshMissions().catch(err)}
async function refreshMissions(){if(typeof offlineDemoActive==='function'&&offlineDemoActive())return;if(typeof projectMode!=='undefined'&&projectMode)return;let ms=await api('/api/missions');if(typeof offlineDemoActive==='function'&&offlineDemoActive())return;if(typeof projectMode!=='undefined'&&projectMode)return;$('missions').replaceChildren();for(let m of ms){let b=el('button',shortTitle(m),'navitem'+(selected===m.id?' active':''));b.title=shortTitle(m);b.onclick=()=>openMission(m.id).catch(err);$('missions').append(b)}}
async function openMission(id){if(offlineDemoActive()||projectMode||!token)return;hideAgent();$('ecosystem').hidden=true;$('intelligence').hidden=true;if(selected!==id){$('manual').hidden=true;manualTask=null;}selected=id;$('compose').hidden=true;$('detail').hidden=false;await render(id);await refreshMissions()}
async function render(id){if(typeof offlineDemoActive==='function'&&offlineDemoActive())return;if(typeof projectMode!=='undefined'&&projectMode)return;let m=await api('/api/missions/'+id);if(typeof offlineDemoActive==='function'&&offlineDemoActive())return;if(selected!==id||typeof projectMode!=='undefined'&&projectMode)return;$('external').hidden=true;activeMission=m;$('datasets').hidden=!['approval','failed','interrupted'].includes(m.status);$('mission-config').hidden=!['approval','failed','interrupted','waiting'].includes(m.status);if(configMission!==id){configMission=id;$('mission-profile').value=m.profile||'balanced';$('mission-budget').value=m.budget||60;$('mission-model-refresh').checked=false;}$('mission-models').textContent='Modele autorizate la creare: '+(m.models||[]).join(', ');$('mode').textContent=m.mode==='demo'?'DEMO · DATE SINTETICE · FĂRĂ AI':'MISIUNE LIVE · '+identity.agent;$('title').textContent=shortTitle(m);if($('goal-full').textContent!==m.goal)$('goal-full').textContent=m.goal;$('status').textContent=labels[m.status]||m.status;let n=m.tasks.filter(t=>t.status==='done').length;$('bar').style.width=(m.tasks.length?n/m.tasks.length*100:0)+'%';$('count').textContent=n+' / '+m.tasks.length+' sarcini';$('approve').hidden=m.status!=='approval';$('retry').hidden=!['failed','interrupted'].includes(m.status)||!m.tasks.length;$('tasks').replaceChildren();if(m.revision){$('approve').hidden=true;$('retry').hidden=true;$('datasets').hidden=true;$('mission-config').hidden=true;$('count').textContent='1 sarcină logică · '+(m.revision.history?.[1]?.state||'HOLD');let card=entry($('tasks'),m.title,'Identitate logică: '+(m.revision.logical_id||'HOLD')+' · Misiune efectivă: '+m.id,m.revision.history?.[1]?.state||'HOLD');let d=el('details');d.append(el('summary','Versiuni și dovezi'),el('small','V1 · REVISE (istoric) / '+(m.revision.historical_id||'HOLD')),el('small','V2 · '+(m.revision.history?.[1]?.state||'HOLD')+' / '+m.id),el('small','Rute: '+(m.revision.routes||[]).join(' / ')),el('small','Buget rezidual: '+JSON.stringify(m.revision.remaining||{})));for(let t of m.tasks)d.append(el('small',t.title+' · '+t.kind+' · '+t.status));card.firstChild.append(d);if(m.revision.start_approval){let b=el('button','Aprobă pornirea versiunii 2');b.onclick=async()=>{if(!confirm('Autorizezi execuția versiunii 2 cu bugetul rezidual afișat și transmiterea către Gemini a datelor istorice verificate?'))return;await api('/api/missions/'+m.id+'/revision-start',{approval:m.revision.start_approval});await render(m.id)};$('tasks').append(b)}}else if(m.status==='interrupted'&&m.tasks.some(t=>t.review?.verdict==='revise')){let b=el('button','Pregătește revizuire B+');b.onclick=async()=>{try{let p=await api('/api/missions/'+m.id+'/revision-preview',{});if(!confirm('Aprobi planul exact (fără execuție)?\n'+JSON.stringify(p)))return;let next=await api('/api/missions/'+m.id+'/revision-prepare',{approval:p.proposal_sha256});await openMission(next.id)}catch(e){err(e)}};$('tasks').append(b)}for(let t of m.revision?[]:m.tasks){let r=entry($('tasks'),t.title,t.provider+(t.actual_model?' / '+t.actual_model:'')+' · '+(t.deps.length?'După: '+t.deps.join(', '):'Independentă')+(t.error?'\n'+t.error:''),t.status);if(t.provenance==='INPUT_ONLY')r.firstChild.append(el('small','INPUT_ONLY · date furnizate, autor neconfirmat'));if(t.status==='waiting'&&m.status==='waiting'){let b=el('button','Deschide sarcina');b.onclick=()=>openManual(id,t.id).catch(err);r.append(b)}if(t.provider==='python'&&t.status!=='done'&&['approval','failed','interrupted'].includes(m.status)){let b=el('button','Editează parametrii');b.onclick=()=>editParams(id,t);r.append(b)}if(['approval','failed','interrupted'].includes(m.status)){let d=el('details');d.append(el('summary','Vezi instrucțiunea'),el('small',t.prompt+(t.provider==='python'?'\n'+JSON.stringify(t.params,null,2):'')));r.firstChild.append(d)}}$('files').replaceChildren();if(m.aggregate_provenance==='DERIVED_CONFIRMED')$('files').append(el('small','DERIVED_CONFIRMED · ROOT_PROMPT_FRESHNESS_UNCONFIRMED \u00b7 Reconstruc\u021bie f\u0103r\u0103 certificarea obiectivului sau a validit\u0103\u021bii \u0219tiin\u021bifice.'));for(let f of m.artifacts){let name=m.artifact_names?.[f];if(!/^artifact-v1-[0-9a-f]{64}$/.test(f)||!['result.md','sources.json','wind.csv','parameters.json','report.md'].includes(name))continue;let a=el('a',name);a.href='#';a.onclick=ev=>{ev.preventDefault();downloadFile('/api/missions/'+id+'/files/'+encodeURIComponent(f),name).catch(err)};let r=el('div',undefined,'entry');r.append(a);$('files').append(r)}if(!m.artifacts.length)$('files').append(el('p','Rezultatele vor apărea aici.','muted'));$('events').replaceChildren();for(let ev of [...m.events].reverse())entry($('events'),ev.time+' · '+ev.text)}
$('new').onclick=compose;$('refresh').onclick=()=>refreshProviders().catch(err);$('example').onclick=()=>{$('goal').value='Evaluează energia eoliană aeriană între 100 m și 10 km. Calculează densitatea ISA și puterea brută pentru viteze ipotetice; separă datele reale de ipoteze și documentează limitele.';goalLength()};document.querySelectorAll('input[name=mode]').forEach(x=>x.onchange=()=>{$('advisor').checked=false;$('providerselect').hidden=x.value!=='live'});$('form').onsubmit=async ev=>{ev.preventDefault();let b=ev.submitter;b.disabled=true;try{let mode=document.querySelector('input[name=mode]:checked').value;if(mode==='live'&&!providers.ollama)throw Error('Pornește Ollama și descarcă modelul înainte de o misiune live.');let ps=[...$('checks').querySelectorAll('input:checked')].map(x=>x.value);let advisor=mode==='live'&&$('advisor').checked;if(advisor&&!ps.includes('gemini'))throw Error('Selectează Gemini pentru consilier.');$('advisor').checked=false;let m=await api('/api/missions',{goal:$('goal').value,mode,providers:ps,profile:document.querySelector('input[name=profile]:checked').value,advisor,advisor_confirmed:advisor,budget:Number($('budget').value)});await openMission(m.id)}catch(e){err(e)}finally{b.disabled=false}};for(let [id,action] of [['approve','start'],['retry','retry']])$(id).onclick=async()=>{let b=$(id);b.disabled=true;try{await api('/api/missions/'+selected+'/'+action,{});await render(selected)}catch(e){err(e)}finally{b.disabled=false}};if(!selectedOfflineRestricted())setInterval(async()=>{if(offlineDemoActive()||selectedOfflineRestricted())return;if(!token||polling||!selected)return;polling=true;try{await render(selected)}catch(e){err(e)}finally{polling=false}},1800);

$('dataset-add').onclick=async()=>{let b=$('dataset-add'),f=$('dataset-file').files[0],id=selected;if(!f||!id)return;if(f.size>8*1024*1024){err(Error('Maximum 8 MiB'));return;}b.disabled=true;try{let content=await new Promise((resolve,reject)=>{let r=new FileReader();r.onload=()=>resolve(r.result.split(',')[1]);r.onerror=()=>reject(Error('Fișierul nu poate fi citit'));r.readAsDataURL(f)});await api('/api/missions/'+id+'/dataset',{name:f.name,content});$('dataset-file').value='';await render(id)}catch(e){err(e)}finally{b.disabled=false}};

$('lab-test').onclick=async()=>{if(!providers||!providers.lab)return;let b=$('lab-test');b.disabled=true;$('lab-info').textContent='Test local în curs…';try{let r=await api('/api/lab/test',{});$('lab-info').textContent=r.success?'Test reușit: NumPy, SciPy, artefact JSON și verificare numerică.':'Test eșuat: '+JSON.stringify(r.stages).slice(0,2000);await refreshProviders()}catch(e){$('lab-info').textContent=e.message;err(e)}finally{b.disabled=false}};

const scoreNames={planning:'Planificare',reasoning:'Raționament',math:'Matematică / fizică',coding:'Programare',research:'Cercetare',review:'Audit / critică',extraction:'Extragere date',instruction:'Respectare instrucțiuni'};
let registryState=null;
function renderCatalog(){if(!registryState)return;let r=registryState,root=$('catalog-list'),f=$('catalog-filter').value.toLowerCase();root.replaceChildren();let keys=[...new Set([...Object.keys(r.catalog||{}),...providers.gemini_status.quotas.map(q=>q.model)])].sort();let quota=new Map(providers.gemini_status.quotas.map(q=>[q.model,q]));for(let m of keys){let x=r.catalog[m]||{},p=r.probes[m],prof=r.profiles[m];if(!(m+' '+(x.name||'')).toLowerCase().includes(f))continue;let q=quota.get(m);let desc=[x.input?'Context '+x.input.toLocaleString()+' tokenuri':'',x.output?'Ieșire '+x.output.toLocaleString():'',p?`Test: ${p.success}/${p.attempts} · ${p.mean_success_seconds}s medie`:'',p?.last_usage?.totalTokenCount?`Ultimul test: ${p.last_usage.totalTokenCount} tokenuri`:'',prof?`Evaluat · ${prof.samples} teste`: 'Neevaluat'].filter(Boolean).join(' · ');let state=x.present===false?'Nu mai apare în API':x.alias?'Alias · informativ':x.candidate===false?'Specializat · informativ':q&&q.limits.every(v=>v>0)?'Cote configurate':'Cote zero / necunoscute';entry(root,m,desc,state)}$('registry-info').textContent=(r.updated?'Catalog sincronizat: '+new Date(r.updated*1000).toLocaleString():'Catalogul API nu a fost încă sincronizat.')+' · '+keys.length+' modele în registru.'}
function loadProfile(){if(!registryState)return;let p=registryState.profiles[$('profile-model').value]||{},root=$('profile-scores');root.replaceChildren();for(let [k,n] of Object.entries(scoreNames)){let l=el('label',n),x=el('input');x.type='number';x.min='0';x.max='10';x.step='.1';x.placeholder='Netestat';x.value=p.scores?.[k]??'';x.dataset.dimension=k;l.append(x);root.append(l)}$('profile-notes').value=p.notes||'';$('profile-samples').value=p.samples||1}
function renderRegistry(g){registryState=g.registry||{catalog:{},profiles:{},probes:{}};renderCatalog();let root=$('profile-model'),prev=root.value;root.replaceChildren();for(let q of g.quotas){let x=el('option',q.model);x.value=q.model;root.append(x)}if(prev)root.value=prev;if(!root.value)root.value=g.model;loadProfile()}
$('catalog-filter').oninput=renderCatalog;$('profile-model').onchange=loadProfile;
$('discover-models').onclick=async()=>{let b=$('discover-models');b.disabled=true;try{$('registry-info').textContent='Citesc catalogul API…';await api('/api/gemini/discover',{});await refreshProviders();$('model-registry').open=true}catch(e){err(e);$('registry-info').textContent=e.message}finally{b.disabled=false}};
$('profile-form').onsubmit=async ev=>{ev.preventDefault();let scores={};for(let x of $('profile-scores').querySelectorAll('input'))if(x.value!=='')scores[x.dataset.dimension]=Number(x.value);try{await api('/api/gemini/profile',{model:$('profile-model').value,scores,notes:$('profile-notes').value,samples:Number($('profile-samples').value)});await refreshProviders();$('registry-info').textContent='Evaluare salvată. Routerul folosește scorurile.'}catch(e){err(e)}};

$('benchmark-run').onclick=async()=>{let b=$('benchmark-run');let prompt=$('benchmark-prompt').value;if(!prompt.trim()){err(Error('Introdu promptul de benchmark.'));return}let model=$('profile-model').value;b.disabled=true;$('benchmark-info').textContent='Test în curs: '+model;$('benchmark-result').hidden=true;$('benchmark-copy').hidden=true;try{let r=await api('/api/gemini/benchmark',{model,prompt});$('benchmark-info').textContent=r.model+' · '+r.seconds+' s · '+(r.usage.totalTokenCount??'necunoscut')+' tokenuri · salvat în data/model_benchmarks';$('benchmark-result').textContent=r.answer;$('benchmark-result').hidden=false;$('benchmark-copy').hidden=false}catch(e){err(e);$('benchmark-info').textContent=e.message}finally{b.disabled=false}};
$('benchmark-copy').onclick=()=>navigator.clipboard.writeText($('benchmark-result').textContent).catch(()=>err(Error('Selectează textul și copiază manual.')));

// Engineering Advanced: separate frozen suite, local records and explicit approvals.
let ilSuite=null,ilCurrent=null,ilBusy=false,ilStop=false,ilSort='overall';
const ilStates={scored:'Evaluat',needs_lab:'Evaluare Lab blocată · calificare necesară',invalid_format:'Format invalid',truncated:'Răspuns trunchiat',no_final_text:'Fără răspuns final',timeout:'Timeout',connection:'Conexiune indisponibilă',server_error:'Eroare server',rate_limited:'Limită API (429)',local_quota:'Cotă locală',access_denied:'Acces refuzat',model_unavailable:'Model indisponibil',policy_blocked:'Blocat de politică',provider_error:'Eroare furnizor'};
const ilState=r=>ilStates[r.outcome]||r.outcome||'Necunoscut';
const ilSkills=['coding','math','data','research','control','innovation','critical','planning','advanced_physics','debugging','mission_planning','uncertainty'];
const ilLabels=['COD','MAT','DATE','RES','CTRL','R&D','CRIT','AGENT','FIZ+','DEBUG','PLAN+','INCERT'];
function ilSelection(){return {provider:$('il-provider').value,model:$('il-model').value.trim(),test:$('il-test').value}}
function ilPrompt(){let t=ilSuite?.tests.find(x=>x.id===$('il-test').value);$('il-prompt').textContent=t?.prompt||'';ilQuota()}
function ilQuota(){let s=ilSelection();if(xpState[s.provider]){let p=xpState[s.provider],m=p.models[s.model];$('il-quota').textContent=m?`Local: ${m.usage.rpd} cereri/24h · ${m.enabled?'autorizat':'neautorizat'} · cote comune: ${JSON.stringify(p.shared)}`:'Configurează modelul în Furnizori AI.';return}let g=providers.gemini_status,q=g?.quotas?.find(x=>x.model===s.model);$('il-quota').textContent=s.provider==='gemini'?(q?`${q.rpd+(q.external||0)}/${q.limits[2]} RPD · ${q.rpm}/${q.limits[0]} RPM · ${q.tpm}/${q.limits[1]} TPM · ${g.enabled.includes(s.model)?'autorizat':'neautorizat'}`:'Configurează modelul și cotele înainte de rulare.'):'Fără cotă Google. Codex consumă cota abonamentului; importul manual nu face apeluri.'}
function ilModels(){let p=$('il-provider').value,root=$('il-models');root.replaceChildren();let ms=p==='gemini'?(providers.gemini_status?.enabled||[]):p==='ollama'?(providers.models||[]):p==='codex'?['default']:Object.entries(xpState[p]?.models||{}).filter(([k,v])=>v.enabled&&v.present&&v.candidate&&xpState[p].configured).map(([k])=>k);for(let m of ms){let op=el('option');op.value=m;root.append(op)}$('il-model').value=ms[0]||'';ilQuota();$('il-run').disabled=p==='manual'||ilBusy;$('il-batch').disabled=p==='manual'||ilBusy}
async function ilRefresh(){
  let s=await api('/api/intelligence/status'),root=$('il-matrix');root.replaceChildren();
  root.append(el('p',s.version+' · Doar suita curentă contribuie la scoruri. Alege o coloană pentru clasament.','muted'));
  let table=el('table'),head=el('tr');head.append(el('th','Model'));
  for(let [skill,label] of [...ilSkills.map((k,i)=>[k,ilLabels[i]]),['overall','Total']]){
    let th=el('th'),b=el('button',label+(ilSort===skill?' ↓':''),'quiet');b.type='button';
    b.title='Sortează descrescător după '+label;b.setAttribute('aria-pressed',String(ilSort===skill));
    b.onclick=()=>{ilSort=skill;ilRefresh().catch(err)};th.append(b);head.append(th);
  }
  head.append(el('th','Profil'));table.append(head);
  const score=p=>ilSort==='overall'?p.overall:p.scores[ilSort];
  let ranked=s.profiles.slice().sort((a,b)=>(score(b)??-1)-(score(a)??-1)||a.model_key.localeCompare(b.model_key));
  for(let p of ranked){
    let tr=el('tr'),name=el('td',p.model_key);
    name.append(el('small',' · '+p.version+' · '+p.runs+' încercări · '+(p.mean_seconds??'—')+' s medie'));
    let counts=Object.entries(p.outcomes||{}).map(([k,v])=>(ilStates[k]||k)+': '+v).join(' · ');
    if(counts)name.append(el('small',counts));
    tr.append(name);
    for(let skill of ilSkills){let v=p.scores[skill],td=el('td',v==null?'—':String(Math.round(v)));if(v!=null){td.dataset.level=v>=85?'high':v>=65?'mid':'low';td.title='Probe evaluate: '+(p.samples[skill]||0)}tr.append(td)}
    tr.append(el('td',p.overall??'—'));
    let td=el('td'),approved=s.approved.find(x=>x.model_key===p.model_key&&x.id===p.id&&x.suite===s.version);
    let b=el('button',approved?'Revocă':'Aprobă');b.disabled=!Object.keys(p.scores).length;
    b.onclick=async()=>{try{if(approved){await api('/api/intelligence/revoke',{key:p.model_key})}else if(confirm('Autorizezi utilizarea acestui profil pentru rutare?')){await api('/api/intelligence/approve',{id:p.id})}await ilRefresh()}catch(e){err(e)}};td.append(b);tr.append(td);table.append(tr);
  }
  root.append(table);if(!s.profiles.length)root.append(el('p','Niciun rezultat în suita curentă. Istoricul este păstrat.','muted'));
  let hist=$('il-history');hist.replaceChildren();
  for(let r of s.results.slice(0,200)){
    let ev=r.evaluation,status=ilState(r),historical=r.suite!==s.version;
    if(r.score!=null)status+=' · '+r.score+'/100';
    else if(r.outcome==='scored'&&ev)status+=' · '+ev.automatic+'/'+ev.automatic_max+' automat · necesită review';
    else if(r.outcome==='needs_lab'&&ev?.partial_automatic!=null)status+=' · '+ev.partial_automatic+' puncte numerice provizorii';
    if(historical)status='Istoric · '+r.suite+' · '+status;
    let row=entry(hist,r.model_key+' · '+r.test,(r.seconds??'—')+' s · '+(r.usage.totalTokenCount??'—')+' tokenuri · '+status+(r.error?' · '+r.error:''));
    let b=el('button','Detalii');b.onclick=()=>ilDetail(r.id).catch(err);row.append(b);
  }
  if(s.results.length>200)hist.append(el('p','Ultimele 200 rezultate afișate; exportul include toate.','muted'));
}
async function ilDetail(id){
  let r=await api('/api/intelligence/result/'+id);ilCurrent=r;$('il-detail').hidden=false;
  let historical=r.suite!==ilSuite?.version;
  $('il-result-title').textContent=r.model_key+' · '+r.test+(historical?' · Istoric':'');
  $('il-response').textContent=r.answer;
  $('il-evaluation').textContent=ilState(r)+' · '+r.suite+' · '+(r.error||JSON.stringify(r.evaluation))+' · Scor final: '+(r.score??'necompletat');
  $('il-recheck').hidden=true; // production Python Lab remains unqualified
  $('il-grade').hidden=historical||r.evaluation?.state!=='scored'||r.evaluation.automatic==null||r.evaluation.manual_max===0;
  $('il-rubric').textContent=r.rubric||'';$('il-points').max=r.evaluation?.manual_max??0;
  $('il-points').value=r.grade?.points??'';$('il-notes').value=r.grade?.notes||'';
  $('il-detail').scrollIntoView({behavior:'smooth'});
}
$('il-provider').onchange=ilModels;$('il-model').oninput=ilQuota;$('il-test').onchange=ilPrompt;$('il-copy').onclick=()=>navigator.clipboard.writeText($('il-prompt').textContent).catch(()=>err(Error('Copiază textul manual.')));
$('intel-nav').onclick=async()=>{if(offlineDemoActive())return;hideAgent();$('ecosystem').hidden=true;$('external').hidden=true;await xpRefresh(false).catch(err);if(offlineDemoActive()||projectMode||!token)return;selected=null;$('compose').hidden=true;$('detail').hidden=true;$('intelligence').hidden=false;try{ilSuite=await api('/api/intelligence/suite');let root=$('il-test');root.replaceChildren();for(let t of ilSuite.tests){let op=el('option',t.id+' · '+t.title);op.value=t.id;root.append(op)}if(!ilBusy)ilModels();ilPrompt();await ilRefresh()}catch(e){err(e)}};
async function ilRun(batch){
  if(ilBusy)return;let s=ilSelection();
  if(!s.model||s.provider==='manual')return err(Error('Alege un model automat autorizat.'));
  ilBusy=true;ilStop=false;$('il-run').disabled=$('il-batch').disabled=true;
  try{
    let plan=await api('/api/intelligence/plan',{provider:s.provider,model:s.model,tests:batch?ilSuite.tests.map(t=>t.id):[s.test]});
    let tests=batch?plan.pending:[s.test];
    if(!tests.length){$('il-info').textContent='Nicio probă eligibilă rămasă. '+plan.completed.length+' răspunsuri păstrate; '+plan.blocked.length+' probe blocate. Verifică istoricul sau rulează explicit un singur test.';return}
    let budget=plan.settings.max_output_tokens??'CLI implicit',timeout=plan.settings.timeout_seconds??'CLI implicit';
    let skipped=batch?' Omise: '+plan.completed.length+' răspunsuri deja obținute și '+plan.blocked.length+' probe blocate.':(plan.completed.length||plan.blocked.length?' Retestare explicită, păstrează și istoricul.':'');
    if(!confirm('Rulezi '+tests.length+' test(e) pe '+s.model+'? Buget răspuns: '+budget+' tokenuri; timeout: '+timeout+' s. Se consumă cota furnizorului, fără retry automat.'+skipped))return;
    $('il-stop').hidden=false;
    for(let [i,t] of tests.entries()){
      if(ilStop)break;
      if(i&&(s.provider==='gemini'||xpState[s.provider])){for(let j=0;j<13&&!ilStop;j++){ $('il-info').textContent='Pauză RPM · '+(13-j)+' s';await new Promise(r=>setTimeout(r,1000))}}
      if(ilStop)break;
      $('il-info').textContent=s.model+' · '+(i+1)+'/'+tests.length+' · '+t;
      let r=await api('/api/intelligence/run',{...s,test:t});await ilRefresh();
      if(!batch)await ilDetail(r.id);
      if(!['scored','needs_lab','invalid_format'].includes(r.outcome)){$('il-info').textContent='Oprit la '+t+': '+ilState(r)+(r.error?' · '+r.error:'')+' · încercarea a fost păstrată';return}
    }
    $('il-info').textContent=ilStop?'Oprit; rezultatele finalizate sunt păstrate.':'Execuție completă. Verifică evaluările nefinalizate.';
  }catch(e){$('il-info').textContent=e.message;err(e)}
  finally{ilBusy=false;$('il-stop').hidden=true;$('il-run').disabled=$('il-batch').disabled=$('il-provider').value==='manual'}
}
$('il-run').onclick=()=>ilRun(false);$('il-batch').onclick=()=>ilRun(true);$('il-stop').onclick=()=>{ilStop=true;$('il-info').textContent='Se oprește după solicitarea curentă.'};$('il-refresh').onclick=async()=>{try{providers=await api('/api/providers');ilQuota();await ilRefresh()}catch(e){err(e)}};
$('il-import').onclick=async()=>{try{let s=ilSelection(),r=await api('/api/intelligence/import',{...s,answer:$('il-answer').value});$('il-answer').value='';await ilRefresh();await ilDetail(r.id)}catch(e){err(e)}};$('il-close').onclick=()=>{$('il-detail').hidden=true;ilCurrent=null};$('il-grade').onsubmit=async ev=>{ev.preventDefault();try{await api('/api/intelligence/grade',{id:ilCurrent.id,points:Number($('il-points').value),notes:$('il-notes').value});await ilRefresh();await ilDetail(ilCurrent.id)}catch(e){err(e)}};$('il-recheck').onclick=async()=>{try{let r=await api('/api/intelligence/recheck',{id:ilCurrent.id});await ilRefresh();await ilDetail(r.id)}catch(e){err(e)}};

// External providers: discovery does not activate models or run benchmarks.
let xpState={};
const xpFields=['rpm','tpm','rpd','tpd','monthly','neurons'];
const xpLabels={rpm:'RPM',tpm:'TPM (rezervat)',rpd:'RPD (24h)',tpd:'TPD (24h)',monthly:'Cereri / 31 zile',neurons:'Neurons / 24h'};
function xpInput(label,type,value){let l=el('label',label,type==='checkbox'?'xp-check':'xp-field'),i=el('input');i.type=type;if(type==='number'){i.min=0;i.max=1000000000;i.step=1}if(type==='checkbox')i.checked=!!value;else i.value=value??'';l.append(i);return [l,i]}
function xpLimitInputs(parent,values,fields){let r=el('div',undefined,'xp-grid'),inputs={};for(let k of fields){let [l,i]=xpInput(xpLabels[k],'number',values[k]||0);r.append(l);inputs[k]=i}parent.append(r);return ()=>Object.fromEntries(Object.entries(inputs).map(([k,i])=>[k,Number(i.value)]))}
const xpSelection=new Map();
const fmt=v=>Number(v||0).toLocaleString('ro-RO');
function xpUsage(parent,used,limits,includeUnknown=false){let wrap=el('div',undefined,'xp-usage');for(let k of xpFields){let cap=limits[k]||0, val=used[k]||0;if(!cap&&!val&&!includeUnknown)continue;let cell=el('div',undefined,'xp-stat');cell.append(el('small',xpLabels[k]),el('strong',fmt(val)+(cap?' / '+fmt(cap):' / —')));if(cap){let bar=el('progress');bar.max=cap;bar.value=Math.min(val,cap);cell.append(bar)}wrap.append(cell)}if(!wrap.children.length)wrap.append(el('small','Fără consum local înregistrat; cote comune nespecificate.'));parent.append(wrap)}
async function xpRefresh(renderUI=true){xpState=await api('/api/external');if(renderUI){xpRender();xpModels();try{let st=await api('/api/storage');$('xp-storage').textContent='Date permanente · cheile nu se reintroduc la actualizare.';$('xp-paths').textContent='Misiuni și cote: '+st.workspace+'\nFurnizori: '+st.providers+'\nBenchmark și memorie: '+st.intelligence+(st.notice?'\n'+st.notice:'')}catch(e){$('xp-storage').textContent='Locația datelor indisponibilă.'}}}
function xpRender(){let root=$('xp-list'),opened=new Set([...root.querySelectorAll(':scope>details[open]')].map(d=>d.dataset.provider));root.replaceChildren();for(let [p,v] of Object.entries(xpState)){let d=el('details');d.dataset.provider=p;d.open=opened.has(p);let all=Object.values(v.models).filter(m=>m.present),n=all.filter(m=>m.enabled).length,free=all.filter(m=>['free','trial'].includes(m.eligibility)&&m.candidate).length;d.append(el('summary',`${v.name} · ${v.configured?'configurat':'neconectat'} · ${n} autorizate / ${free} eligibile cunoscute · ${all.length} descoperite`));let f=el('form');let [kl,key]=xpInput(v.configured?'Cheie API salvată (lasă gol pentru păstrare)':'Cheie API','password','');key.autocomplete='off';f.append(kl);let account=null;if(p==='cloudflare'){let a=xpInput('Account ID','text',v.account);account=a[1];f.append(a[0])}let [cl,confirmed]=xpInput('Confirm cont gratuit / trial, fără billing activ','checkbox',v.configured);f.append(cl,el('small','Consum comun · registru local, nu telemetrie de facturare'));xpUsage(f,v.usage,v.shared);let advanced=el('details',undefined,'xp-advanced');advanced.append(el('summary','Cote comune · setări avansate'),el('small','Valoarea 0 = nespecificată. Nu reprezintă o limită nelimitată.'));let read=xpLimitInputs(advanced,v.shared,xpFields);if(Object.keys(v.defaults||{}).length){let reset=el('button','Aplică valorile cunoscute','quiet');reset.type='button';reset.onclick=()=>{for(let [i,k] of xpFields.entries())if(k in v.defaults)advanced.querySelectorAll('input[type=number]')[i].value=v.defaults[k]};advanced.append(reset)}f.append(advanced);let buttons=el('div',undefined,'actions'),save=el('button',v.configured?'Salvează setările':'Conectează și detectează modelele','primary'),discover=el('button','Sincronizează catalogul'),forget=el('button','Șterge cheia','quiet');discover.type=forget.type='button';buttons.append(save,discover,forget);if(['groq','openrouter','cohere'].includes(p)){let bulk=el('button','Autorizează modelele eligibile');bulk.type='button';bulk.disabled=!v.configured||!free;bulk.onclick=async()=>{if(!confirm('Confirmi că grupul eligibil este gratuit pentru contul tău? Nu pornește teste.'))return;try{let r=await api('/api/external/'+p+'/bulk',{confirmed:true});await xpRefresh();$('xp-info').textContent=r.authorized+' modele nou autorizate.'+(r.skipped?.length?' Fără cote suficiente: '+r.skipped.length:'')}catch(e){err(e)}};buttons.append(bulk)}f.append(buttons);d.append(f);root.append(d);f.onsubmit=async ev=>{ev.preventDefault();save.disabled=true;try{await api('/api/external/'+p+'/config',{key:key.value.trim(),account:account?.value.trim()||'',confirmed:confirmed.checked,shared:read()});key.value='';if(!v.configured){try{await api('/api/external/'+p+'/discover',{})}catch(e){await xpRefresh();throw e}}await xpRefresh();$('xp-info').textContent=v.name+' · configurație salvată.'}catch(e){err(e);$('xp-info').textContent=e.message}finally{save.disabled=false}};discover.disabled=!v.configured;discover.onclick=async()=>{discover.disabled=true;try{$('xp-info').textContent='Sincronizare '+v.name+'…';await api('/api/external/'+p+'/discover',{});await xpRefresh();$('xp-info').textContent='Catalog actualizat; nu s-au consumat cereri de generare.'}catch(e){err(e);$('xp-info').textContent=e.message}finally{discover.disabled=false}};forget.onclick=async()=>{if(!confirm('Ștergi cheia locală? Rezultatele rămân.'))return;try{await api('/api/external/'+p+'/forget',{});await xpRefresh()}catch(e){err(e)}}}}
function xpModels(){let root=$('xp-models'),filter=$('xp-filter').value.toLowerCase(),visibility=document.querySelector('[name=xp-visibility]:checked').value,kind=document.querySelector('[name=xp-kind]:checked').value;let opened=new Set([...root.querySelectorAll('details[open]')].map(d=>d.dataset.xp));root.replaceChildren();let visible=0,total=0;for(let [p,v] of Object.entries(xpState)){let group=el('details');let all=Object.entries(v.models).filter(([id,m])=>m.present);total+=all.length;let models=all.filter(([id,m])=>(v.name+' '+id+' '+m.label).toLowerCase().includes(filter)&&(kind==='all'||(kind==='text'?m.candidate:!m.candidate))&&(visibility==='all'||(visibility==='active'?m.enabled:visibility==='unknown'?m.eligibility==='unknown':['free','trial'].includes(m.eligibility))));if(!models.length)continue;visible+=models.length;group.dataset.xp=p;group.open=!!filter||opened.has(p);group.append(el('summary',v.name+' · '+models.length+' modele'));let selected=xpSelection.get(p)||new Set();xpSelection.set(p,selected);let eligible=models.filter(([id,m])=>m.present&&m.candidate&&m.zero_price!==false&&!m.enabled);if(v.configured&&eligible.length){let tools=el('div',undefined,'xp-bulk'),selectAll=el('button','Selectează vizibile','quiet'),bulk=el('button','Autorizează selecția');selectAll.type=bulk.type='button';let selectedLabel=el('small');let update=()=>{let n=eligible.filter(([id])=>selected.has(id)).length;selectedLabel.textContent=n+' selectate';bulk.disabled=!n};selectAll.onclick=()=>{let every=eligible.every(([id])=>selected.has(id));for(let [id] of eligible)every?selected.delete(id):selected.add(id);xpModels()};let reserve=null;if(p==='cloudflare'){let a=xpInput('Rezervă Neurons/apel pentru selecție','number','');reserve=a[1];reserve.max=10000;tools.append(a[0])}bulk.onclick=async()=>{let ids=eligible.filter(([id])=>selected.has(id)).map(([id])=>id);if(!confirm('Confirmi eligibilitatea gratuită pentru '+ids.length+' modele selectate, conform cotelor contului? Nu sunt lansate teste.'))return;try{let r=await api('/api/external/'+p+'/bulk',{confirmed:true,models:ids,neuron_reserve:Number(reserve?.value||0)});selected.clear();await xpRefresh();$('xp-info').textContent=r.authorized+' modele nou autorizate.'+(r.skipped?.length?' Omise: cote sau rezervă insuficiente pentru '+r.skipped.length+' modele.':'')}catch(e){err(e);$('xp-info').textContent=e.message}};tools.append(selectAll,bulk,selectedLabel);group.append(tools);update();group.addEventListener('change',ev=>{if(ev.target.dataset.selectModel)update()})}for(let [id,m] of models.sort((a,b)=>a[0].localeCompare(b[0]))){let d=el('details',undefined,'xp-model');d.dataset.xp=p+':'+id;d.open=opened.has(d.dataset.xp);let state=m.zero_price===false?'cu plată / blocat':!m.candidate?'specializat':m.enabled?'autorizat':m.eligibility==='unknown'?'eligibilitate de confirmat':'neautorizat';let head=el('summary',id+' · '+state);d.append(head);if(v.configured&&eligible.some(([k])=>k===id)){let i=el('input');i.type='checkbox';i.checked=selected.has(id);i.dataset.selectModel=id;i.setAttribute('aria-label','Selectează '+id);i.onclick=ev=>ev.stopPropagation();i.onchange=()=>i.checked?selected.add(id):selected.delete(id);head.prepend(i)}d.append(el('small','Context: '+(m.context??'necunoscut')+' · '+(m.zero_price===true?'preț zero în catalog':m.eligibility==='free'?'eligibilitate configurată / cotă cunoscută':m.eligibility==='trial'?'trial de confirmat':'eligibilitate de confirmat')));xpUsage(d,m.usage,m.limits);if(m.present&&m.candidate&&m.zero_price!==false){let f=el('form');let read=xpLimitInputs(f,m.limits,xpFields.filter(k=>k!=='neurons'));let reserve=null;if(p==='cloudflare'){let a=xpInput('Rezervă conservatoare Neurons / apel','number',m.neuron_reserve);reserve=a[1];f.append(a[0])}let [l,enabled]=xpInput('Confirm model eligibil gratuit și autorizez apelurile','checkbox',m.enabled);f.append(l);let b=el('button','Salvează model'),probe=el('button','Test conectivitate');probe.type='button';probe.disabled=!m.enabled||!v.configured;let a=el('div',undefined,'actions');a.append(b,probe);f.append(a);f.onsubmit=async ev=>{ev.preventDefault();try{await api('/api/external/'+p+'/authorize',{model:id,enabled:enabled.checked,limits:read(),neuron_reserve:Number(reserve?.value||0)});await xpRefresh();$('xp-info').textContent='Model salvat: '+id}catch(e){err(e)}};probe.onclick=async()=>{if(!confirm('Trimiți o cerere de conectivitate către '+id+'?'))return;probe.disabled=true;try{let r=await api('/api/external/'+p+'/probe',{model:id});await xpRefresh();$('xp-info').textContent=id+' · '+r.seconds+' s · '+r.answer.slice(0,200)}catch(e){err(e);$('xp-info').textContent=e.message}finally{probe.disabled=false}};d.append(f)}group.append(d)}root.append(group)}$('xp-count').textContent=visible+' afișate / '+total+' descoperite';if(!root.children.length)root.append(el('p','Niciun model pentru aceste filtre. Verifică și „De confirmat”.','muted'))}
$('external-nav').onclick=async()=>{if(offlineDemoActive())return;hideAgent();$('ecosystem').hidden=true;selected=null;$('compose').hidden=true;$('detail').hidden=true;$('intelligence').hidden=true;$('external').hidden=false;try{await xpRefresh()}catch(e){err(e)}};$('xp-filter').oninput=xpModels;document.querySelectorAll('[name=xp-visibility],[name=xp-kind]').forEach(x=>x.onchange=xpModels);

let capState=null;
function capRender(){if(!capState)return;const d=capState,root=$('cap-table'),sel=$('cap-provider').value,dup=$('cap-dups').checked;root.replaceChildren();let visible=d.rows.filter(r=>(sel==='all'||r.provider===sel)&&(!dup||d.groups[r.group]));const labels={groq:'Groq',nvidia:'NVIDIA',gemini:'Gemini',openrouter:'OpenRouter',cohere:'Cohere',cloudflare:'Cloudflare',ollama:'Ollama',codex:'Codex'};let sum=$('cap-summary');sum.replaceChildren();for(let [n,v] of [['Endpointuri autorizate',d.rows.length],['Teste rămase',d.pending],['Planificabile în buget',d.planned],['Probe blocate',d.retry_exhausted??0],['Familii cu mai multe rute',Object.keys(d.groups).length]]){let b=el('div');b.append(el('small',n),el('strong',String(v)));sum.append(b)}let pp=el('p',Object.entries(d.provider_plan).map(([k,v])=>(labels[k]||k)+': '+v).join(' · '),'muted');root.append(pp);let table=el('table');let head=el('tr');for(let h of ['Model / furnizor','Apeluri/min*','Cap disponibil*','Teste planificate','Limitare'])head.append(el('th',h));table.append(head);for(let r of visible){let tr=el('tr'),name=el('td',r.model);name.append(el('small',(labels[r.provider]||r.provider)+(d.groups[r.group]?' · '+r.group:'')));let quotas=Object.entries(r.limits).filter(([k,v])=>v).map(([k,v])=>k.toUpperCase()+' '+v.toLocaleString('ro-RO'));let shared=Object.entries(r.shared).filter(([k,v])=>v).map(([k,v])=>k.toUpperCase()+' '+v.toLocaleString('ro-RO'));if(quotas.length)name.append(el('small',quotas.join(' · ')));if(shared.length)name.append(el('small','Comun: '+shared.join(' · ')));if(r.output_tokens_reserved)name.append(el('small','Răspuns: '+r.output_tokens_reserved+' tokenuri · timeout '+r.timeout_seconds+' s'));if(r.retry_exhausted)name.append(el('small',r.retry_exhausted+' probe blocate'));tr.append(name,el('td',r.max_calls_per_minute??'—'),el('td',r.max_calls_budget??(r.provider==='ollama'?'Local':'Necunoscut')),el('td',r.scope==='specialized'||r.scope==='separate'?'Separat':r.planned+' / '+r.pending),el('td',r.reason||((r.limiting||'')+(r.provider==='cloudflare'?' · '+r.neurons_reserved+' N/apel'+(r.neuron_rate_source==='manual only'?' (manual)':''):''))||'—'));table.append(tr)}root.append(table);if(dup&&d.group_summary.length){let dups=el('details');dups.open=true;dups.append(el('summary','Capacitate cumulată pe familii (estimare exclusivă)'));for(let g of d.group_summary)entry(dups,g.name,g.routes.join(' · '),String(g.combined_exclusive_budget_estimate??'Necunoscut')+' apeluri');root.append(dups)}root.append(el('p','*Cap estimat dacă modelul ar folosi singur bugetul comun. Planul alocă bugetul comun o singură dată. Rezervă maximă de răspuns în plan: '+d.max_output_tokens+' tokenuri (per endpoint mai sus). Nu include cotele externe neînregistrate.','muted'));if(!visible.length)root.append(el('p','Niciun endpoint pentru acest filtru.','muted'))}
$('cap-refresh').onclick=async()=>{let b=$('cap-refresh');b.disabled=true;try{capState=await api('/api/intelligence/capacity?reserve='+$('cap-reserve').value);let v=$('cap-provider').value;$('cap-provider').replaceChildren();for(let p of ['all',...new Set(capState.rows.map(x=>x.provider))]){let o=el('option',p==='all'?'Toți':p);o.value=p;$('cap-provider').append(o)}if([...$('cap-provider').options].some(o=>o.value===v))$('cap-provider').value=v;capRender()}catch(e){err(e)}finally{b.disabled=false}};
$('cap-provider').onchange=capRender;$('cap-dups').onchange=capRender;$('cap-reserve').onchange=()=>$('cap-refresh').click();

// v0.10 Engineering Tool Ecosystem — all cloud actions require an explicit click.
let ecoState=null;
async function ecoRefresh(){ecoState=await api('/api/ecosystem');let e=ecoState; $('eco-safety').value=e.nvidia_safety;let root=$('eco-models');root.replaceChildren();let selectedModel=$('eco-special').value;$('eco-special').replaceChildren();for(let x of e.nvidia_candidates){let r=entry(root,x.id,x.kind+' · '+(x.registered?'înregistrat':'endpoint documentat, neînregistrat'),x.authorized?'Autorizat':'Neautorizat');if(x.kind!=='text'&&x.registered){let b=el('button',x.authorized?'Dezactivează':'Autorizează');b.onclick=async()=>{if(!x.authorized&&!confirm('Confirmi că endpointul este gratuit pentru contul tău și permiți trimiterea datelor selectate?'))return;try{await api('/api/ecosystem/authorize',{model:x.id,enabled:!x.authorized,confirmed:true});await ecoRefresh()}catch(e){err(e)}};r.append(b);if(x.authorized){let op=el('option',x.id);op.value=x.id;$('eco-special').append(op)}}}if([...$('eco-special').options].some(o=>o.value===selectedModel))$('eco-special').value=selectedModel;else ecoDefaults();$('eco-call').disabled=$('eco-bench').disabled=!$('eco-special').value;$('eco-tools').replaceChildren();for(let t of e.tools)entry($('eco-tools'),t.name,t.description,t.mode==='bounded-template'?(t.installed?'Șablon · detectat, neprobat':'Simulator nedetectat'):t.ready?'Integrat':t.installed?'Detectat · adaptor necesar':'Indisponibil / neintegrat');engineeringCatalog($('eco-engineering-models'),e.engineering);$('eco-memory-status').textContent=e.memory.indexes.map(x=>x.space+' · '+x.chunks+' fragmente').join(' / ')||'Index gol';$('eco-history').replaceChildren();for(let b of e.benchmarks.slice().reverse())entry($('eco-history'),b.model,b.version+' · '+b.seconds+' s · '+b.calls_attempted+' încercări'+(b.error?' · '+b.error:''),b.score===null?'Nevalidat':b.score+'/100');$('eco-datasets').replaceChildren();let missions=await api('/api/missions');for(let d of e.datasets){let r=entry($('eco-datasets'),d.source+' · '+d.request.start+' — '+d.request.end,d.rows+' ore · '+JSON.stringify(d.missing));let b=el('button','Verifică hash');b.onclick=async()=>{try{$('eco-data-result').textContent=JSON.stringify(await api('/api/ecosystem/data/verify',{id:d.id}),null,2)}catch(e){err(e)}};r.append(b);let sel=el('select');for(let m of missions.filter(m=>['approval','failed','interrupted'].includes(m.status))){let o=el('option',shortTitle(m));o.value=m.id;sel.append(o)}if(sel.options.length){let a=el('button','Atașează CSV');a.onclick=async()=>{try{await api('/api/ecosystem/data/attach',{id:d.id,mission:sel.value});$('eco-data-result').textContent='CSV atașat misiunii.'}catch(e){err(e)}};r.append(sel,a)}}}
function ecoDefaults(){let m=$('eco-special').value||'';let a=m.includes('embed')?{texts:['Engineering pump data'],input_type:'passage'}:m.includes('rerank')?{query:'pump cavitation',passages:['low pressure causes cavitation','train timetable']}:m.includes('cosmos')?{prompt:'Describe the image and the uncertainty.'}:m.includes('kumo')?{payload:{}}:{};$('eco-args').value=JSON.stringify(a,null,2)}
$('eco-special').onchange=ecoDefaults;
$('eco-nav').onclick=async()=>{if(offlineDemoActive())return;hideAgent();selected=null;for(let id of ['compose','detail','intelligence','external'])$(id).hidden=true;$('ecosystem').hidden=false;try{await ecoRefresh()}catch(e){err(e)}};
$('eco-refresh').onclick=()=>ecoRefresh().catch(err);
async function ecoAction(btn,fn){let b=$(btn);b.disabled=true;try{await fn()}catch(e){err(e)}finally{b.disabled=false}}
$('eco-register').onclick=()=>ecoAction('eco-register',async()=>{await api('/api/ecosystem/register',{});await ecoRefresh()});
$('eco-save-safety').onclick=()=>ecoAction('eco-save-safety',async()=>{if(!confirm('Salvezi limita de siguranță locală? Nu reprezintă cota NVIDIA.'))return;await api('/api/ecosystem/safety',{calls:Number($('eco-safety').value)});await ecoRefresh()});
$('eco-call').onclick=()=>ecoAction('eco-call',async()=>{if(!confirm('Trimiți datele selectate către NVIDIA și consumi un apel?'))return;let args=JSON.parse($('eco-args').value),f=$('eco-image').files[0];if(f){if(f.size>1000000)throw Error('Imagine maximum 1 MB');args.image_base64=await new Promise((ok,fail)=>{let r=new FileReader();r.onload=()=>ok(r.result.split(',')[1]);r.onerror=fail;r.readAsDataURL(f)})}$('eco-result').textContent='Execuție în curs…';let r=await api('/api/ecosystem/call',{model:$('eco-special').value,args,confirmed:true});$('eco-result').textContent=JSON.stringify(r,null,2).slice(0,60000)});
$('eco-bench').onclick=()=>ecoAction('eco-bench',async()=>{if(!confirm('Rulezi benchmarkul sintetic? Consumă 1–2 apeluri NVIDIA.'))return;let r=await api('/api/ecosystem/benchmark',{model:$('eco-special').value,confirmed:true});$('eco-result').textContent=JSON.stringify(r,null,2);await ecoRefresh()});
$('eco-index').onclick=()=>ecoAction('eco-index',async()=>{await api('/api/ecosystem/memory/add',{source:$('eco-source').value,text:$('eco-memory').value});await ecoRefresh()});
$('eco-delete').onclick=()=>ecoAction('eco-delete',async()=>{if(!confirm('Ștergi fragmentele indexate din această sursă?'))return;await api('/api/ecosystem/memory/delete',{source:$('eco-source').value});await ecoRefresh()});
$('eco-search').onclick=()=>ecoAction('eco-search',async()=>{let rows=await api('/api/ecosystem/memory/search',{query:$('eco-query').value});$('eco-hits').replaceChildren();for(let r of rows)entry($('eco-hits'),r.source,r.text,r.score.toFixed(3));if(!rows.length)$('eco-hits').append(el('p','Niciun rezultat.','muted'))});
$('eco-fetch').onclick=()=>ecoAction('eco-fetch',async()=>{if(!confirm('Descarci datele de la NASA POWER?'))return;let r=await api('/api/ecosystem/data/fetch',{confirmed:true,args:{latitude:Number($('eco-lat').value),longitude:Number($('eco-lon').value),start:$('eco-start').value,end:$('eco-end').value,parameters:$('eco-params').value.split(',').map(x=>x.trim()).filter(Boolean)}});$('eco-data-result').textContent=JSON.stringify(r,null,2);await ecoRefresh()});
$('eco-route-refresh').onclick=()=>ecoAction('eco-route-refresh',async()=>{let rows=await api('/api/ecosystem/routes');$('eco-routes').replaceChildren();for(let r of rows)entry($('eco-routes'),r.model,r.provider+' · '+r.family,r.approved_score===null?'Neevaluat':r.approved_score+'/100')});


// Autonomous missions are independent of legacy DAGs. No request on opening a page invokes a model.
let agentSelected=null,agentBusy=false,agentCurrent=null,agentPolling=false;
// NZ463: fixed synthetic C presentation. The marker is not authority.
const budgetPresented=identity.budgetPreviewFixture==='1';
const budgetKind=budgetPresented?(identity.budgetPreviewKind==='initial'?'initial':
  !Object.prototype.hasOwnProperty.call(identity,'budgetPreviewKind')?'continuation':null):null;
let budgetMarkerInvalid=false;
function budgetMarkerCurrent(){
  const ds=document.documentElement?.dataset;
  const same=budgetPresented&&budgetKind!==null&&ds===identity&&ds.budgetPreviewFixture==='1'&&
    (budgetKind==='initial'?ds.budgetPreviewKind==='initial':
      !Object.prototype.hasOwnProperty.call(ds,'budgetPreviewKind'));
  if(!same)budgetMarkerInvalid=true;
  return same&&!budgetMarkerInvalid;
}
let budgetGeneration=0,budgetFlight=null,budgetStopBlocked=false;
let budgetShownCheckpoint=null,budgetMissionRender=0;
// The mission ID alone does not identify a checkpoint. Actual detail exposes
// updated time, counters, lifecycle events and evidence metadata. These are
// presentation invalidation hints only, never a new authority or digest sent
// to the backend. Do not retain objective, prompt or artifact text here.
function budgetCheckpoint(m){
  if(!m)return null;
  try{
    const scalar=v=>{
      if(v===undefined||v===null)return null;
      if(typeof v==='boolean'||Number.isFinite(v)||typeof v==='string'&&v.length<=200)return v;
      throw Error('HOLD')
    };
    // Existing autonomous detail exposes at most 500 lifecycle events;
    // original budget evaluator bounds routes at 40 and receipts at 256.
    // Missing optional metadata is distinct from oversized/malformed data.
    const list=(v,cap,fn)=>{
      if(v===undefined||v===null)return null;
      if(!Array.isArray(v)||v.length>cap)throw Error('HOLD');
      return v.map(fn)
    };
    const counts=v=>['steps','local','cloud','tool','seconds'].map(k=>scalar(v?.[k]));
    // No file paths, raw evidence text, goal or private artifact content.
    const record=v=>[scalar(v?.id),scalar(v?.role),scalar(v?.status),scalar(v?.verdict),
      scalar(v?.provenance),scalar(v?.sha256)];
    return JSON.stringify([scalar(m.id),scalar(m.updated),scalar(m.status),scalar(m.deadline),
      scalar(m.pause_requested),scalar(m.inflight?.phase),scalar(m.inflight?.action?.kind),
      scalar(m.invalid),scalar(m.security_granted),scalar(m.director),scalar(m.local_model),
      list(m.routes,40,scalar),scalar(m.cloud_confirmed),scalar(m.public_network),scalar(m.lab),
      scalar(m.require_review),list(m.engineering_models,40,scalar),counts(m.used),counts(m.limits),
      list(m.events,500,e=>[scalar(e?.seq),scalar(e?.created),scalar(e?.kind)]),
      list(m.evidence,256,record),list(m.reviews,256,record),list(m.diagnostics,256,record),
      list(m.uncertain,256,record),list(m.provenance_unconfirmed,256,record)]);
  }catch(_){return null}
}
function budgetInvalidateChanged(){
  const checkpoint=budgetCheckpoint(agentCurrent);
  if((budgetFlight&&budgetFlight.checkpoint!==checkpoint)||
      (budgetShownCheckpoint!==null&&budgetShownCheckpoint!==checkpoint))budgetClear();
}
const budgetCaps=Object.freeze({
  mission_steps:40,mission_local:40,mission_cloud:30,mission_tool:24,
  grant_actions:80,grant_calls:70,grant_tokens:2000000,
  project_steps:1280,project_local:1280,project_cloud:1280,project_tool:1280,
  project_actions:32000,project_calls:6400,project_tokens:64000000,deadline_seconds:86400
});
const budgetLabels={
  mission_steps:'Misiune · pași',mission_local:'Misiune · local',mission_cloud:'Misiune · cloud',mission_tool:'Misiune · instrumente',
  grant_actions:'Grant · acțiuni',grant_calls:'Grant · apeluri',grant_tokens:'Grant · tokeni',
  project_steps:'Proiect · pași',project_local:'Proiect · local',project_cloud:'Proiect · cloud',project_tool:'Proiect · instrumente',
  project_actions:'Proiect · acțiuni',project_calls:'Proiect · apeluri',project_tokens:'Proiect · tokeni',deadline_seconds:'Termen · secunde'
};
const budgetReasons=new Set('STOP INVALID LIMIT BINDING STALE PROJECT_UNKNOWN ACCOUNT_UNKNOWN FREE_UNKNOWN ROUTE_INELIGIBLE PRO_DISABLED INFLIGHT DEADLINE CHECKPOINT GRANT USAGE_UNKNOWN INVENTORY DUPLICATE IDENTITY_DRIFT UNCERTAIN RECEIPT CONTINUATION SOFT_LIMIT HARD_CAP QUOTA_UNKNOWN QUOTA_EXHAUSTED COOLDOWN CONTEXT_UNKNOWN CONTEXT_LIMIT DIRECTOR_REQUIRED ADVISORY'.split(' '));
const budgetProofReasons=new Set('STALE FIXTURE_IDENTITY ANCHOR SCHEMA CHECKPOINT JOURNAL GRANT STOP INFLIGHT UNCERTAIN USAGE_UNKNOWN INVENTORY RECEIPT ARTIFACT BINDING PROJECT_ACCOUNT_UNVERIFIED READBACK PREVIEW_SCOPE CONTINUATION NATIVE_IDENTITY_GAP HARD_CAP DEADLINE AUTHORITY'.split(' '));
function budgetEligible(){
  return budgetMarkerCurrent()&&!Object.prototype.hasOwnProperty.call(identity,'projectMissionHandoffFixture')&&!Object.prototype.hasOwnProperty.call(identity,'projectGoalPreflightFixture')&&!Object.prototype.hasOwnProperty.call(identity,'projectRegisterFixture')&&!Object.prototype.hasOwnProperty.call(identity,'projectContextFixture')&&!Object.prototype.hasOwnProperty.call(identity,'projectFileTreeFixture')&&!Object.prototype.hasOwnProperty.call(identity,'projectFileTextPreviewFixture')&&identity.projectCreateFixture!=='1'&&
    identity.projectAppendFixture!=='1'&&identity.projectDraftFixture!=='1'&&!offlineDemoActive()&&!projectMode&&!!token&&!pairingInvalid&&
    !budgetStopBlocked&&projectCreateStopReady&&!stopPending&&$('emergency-stop')&&!$('emergency-stop').disabled&&
    document.querySelector('body > main')&&!document.querySelector('body > main').hidden&&!document.querySelector('body > main').inert&&
    $('legacy-workspace')&&!$('legacy-workspace').hidden&&!$('legacy-workspace').inert&&
    $('autonomous')&&!$('autonomous').hidden&&$('agent-detail')&&!$('agent-detail').hidden&&
    typeof agentSelected==='string'&&/^[0-9a-f]{32}$/.test(agentSelected)&&agentCurrent?.id===agentSelected&&
    budgetCheckpoint(agentCurrent)!==null&&
    (budgetKind!=='initial'||agentCurrent.status==='running'&&
      ['steps','local','cloud','tool'].every(k=>agentCurrent.used?.[k]===0))&&
    !!$('budget-preview')&&!!$('budget-preview-title')&&!!$('budget-preview-check')&&!!$('budget-preview-status')&&!!$('budget-preview-values');
}
function budgetClear(){
  budgetGeneration++;budgetShownCheckpoint=null;
  const op=budgetFlight;budgetFlight=null;
  if(op){clearTimeout(op.timer);op.controller.abort()}
  const card=$('budget-preview'),button=$('budget-preview-check'),status=$('budget-preview-status');
  if(card)card.hidden=true;if(button)button.disabled=true;
  if(status){status.textContent='';status.className=''}
  $('budget-preview-values')?.replaceChildren();
}
function budgetControls(){
  if(!budgetEligible()){budgetClear();return}
  budgetInvalidateChanged();
  if(budgetKind==='initial')$('budget-preview-title').textContent='Estimare inițială · înaintea primei decizii NAZENT · fixture sintetic, fără cotă reală sau autorizare';
  $('budget-preview').hidden=false;$('budget-preview-check').disabled=!!budgetFlight;
}
function budgetCurrent(op){
  return budgetFlight===op&&op.generation===budgetGeneration&&op.session===token&&op.mid===agentSelected&&
    budgetEligible()&&op.kind===budgetKind&&op.checkpoint===budgetCheckpoint(agentCurrent)&&$('budget-preview')===op.card&&$('budget-preview-title')===op.title&&$('budget-preview-status')===op.status&&
    $('budget-preview-values')===op.values&&$('budget-preview-check')===op.button&&!op.controller.signal.aborted;
}
// A tiny bounded JSON grammar: strings are decoded before duplicate-key
// detection, including escaped aliases. Never assign to a prototype.
function budgetJSON(raw){
  let i=0;
  const ws=()=>{while(i<raw.length&&' \t\r\n'.includes(raw[i]))i++};
  function string(){
    const match=/^"(?:[^"\\\u0000-\u001f]|\\(?:["\\/bfnrt]|u[0-9a-fA-F]{4}))*"/.exec(raw.slice(i));
    if(!match)throw Error('HOLD');i+=match[0].length;return JSON.parse(match[0])
  }
  function value(depth){
    if(depth>6)throw Error('HOLD');ws();
    if(raw[i]==='"')return string();
    if(raw[i]==='{'){
      i++;ws();const obj=Object.create(null),keys=new Set();
      if(raw[i]==='}'){i++;return obj}
      while(true){
        ws();const k=string();if(keys.has(k))throw Error('HOLD');keys.add(k);
        ws();if(raw[i++]!==':')throw Error('HOLD');obj[k]=value(depth+1);
        ws();const next=raw[i++];if(next==='}')return obj;if(next!==',')throw Error('HOLD')
      }
    }
    const match=/^(?:null|true|false|0|[1-9][0-9]*)/.exec(raw.slice(i));
    if(!match)throw Error('HOLD');i+=match[0].length;return JSON.parse(match[0])
  }
  const obj=value(0);ws();if(i!==raw.length)throw Error('HOLD');return obj;
}
async function budgetRead(response,op){
  if(!response.body||typeof response.body.getReader!=='function')throw Error('HOLD');
  const reader=response.body.getReader(),decoder=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true});
  let raw='',size=0,done=false;
  try{
    while(!done){
      const part=await reader.read();if(!budgetCurrent(op))throw Error('HOLD');
      done=part.done===true;if(done)break;
      if(!(part.value instanceof Uint8Array)||part.value.length===0||size+part.value.byteLength>4096)throw Error('HOLD');
      size+=part.value.byteLength;raw+=decoder.decode(part.value,{stream:true});
    }
    return budgetJSON(raw+decoder.decode());
  }finally{
    if(!done){try{Promise.resolve(reader.cancel()).catch(()=>{})}catch(_){}}
    reader.releaseLock();
  }
}
function budgetExact(obj,keys){
  return !!obj&&typeof obj==='object'&&!Array.isArray(obj)&&Object.keys(obj).length===keys.length&&
    keys.every(k=>Object.prototype.hasOwnProperty.call(obj,k));
}
function budgetCount(v,max,min=0){return Number.isSafeInteger(v)&&v>=min&&v<=max}
// Both C budget adapters use adaptive_resource_budget.evaluate. Its
// _route_cost binds the request to MAX_TOKEN_RESERVATION=32768, checks
// full grant/project tokens and one Director step/action before advice. Reject an
// inconsistent positive presentation instead of displaying impossible advice.
function budgetAdvisoryHard(v,kind){
  const h=v.hard_remaining;
  const local=h.mission_local>=1&&h.project_local>=1;
  const cloud=h.mission_cloud>=1&&h.project_cloud>=1;
  const director=agentCurrent?.director;
  const route=kind==='initial'||director==='local'?local:
    typeof director==='string'&&director.includes(':')?cloud:false;
  return h.mission_steps>=1&&h.project_steps>=1&&h.grant_actions>=1&&h.project_actions>=1&&
    h.grant_calls>=1&&h.project_calls>=1&&h.grant_tokens>=32768&&h.project_tokens>=32768&&
    h.deadline_seconds>=v.estimated_seconds&&route;
}
function budgetValidate(http,j,kind){
  if(kind==='initial'){
    if(!budgetExact(j,['scope','operational_authority','status','reason','preview'])||
       j.scope!=='SYNTHETIC_FIXTURE'||j.operational_authority!==false)return false;
    if(http===503)return j.status==='HOLD'&&j.reason==='UNCONFIRMED'&&j.preview===null;
    const v=j.preview;
    return http===200&&j.status==='ADVISORY_CONTINUE'&&j.reason==='ADVISORY'&&
      budgetExact(v,['estimated_calls','estimated_tokens','estimated_seconds','soft_remaining','hard_remaining'])&&
      budgetCount(v.estimated_calls,1,1)&&budgetCount(v.estimated_tokens,32768,1)&&
      budgetCount(v.estimated_seconds,240,1)&&budgetCount(v.soft_remaining,2,2)&&
      budgetExact(v.hard_remaining,Object.keys(budgetCaps))&&
      Object.keys(budgetCaps).every(k=>budgetCount(v.hard_remaining[k],budgetCaps[k]))&&
      v.hard_remaining.mission_cloud===0&&budgetAdvisoryHard(v,kind);
  }
  if(kind!=='continuation')return false;
  if(!budgetExact(j,['scope','operational_authority','status','reason','preview'])||
      j.scope!=='SYNTHETIC_FIXTURE'||j.operational_authority!==false)return false;
  if(http===503)return j.status==='HOLD'&&j.preview===null&&budgetProofReasons.has(j.reason);
  if(http!==200||!budgetReasons.has(j.reason))return false;
  if(j.status==='HOLD')return j.preview===null&&j.reason!=='ADVISORY';
  if(j.status!=='ADVISORY_CONTINUE'&&j.status!=='PARTIAL_HOLD')return false;
  const advisory=j.status==='ADVISORY_CONTINUE',v=j.preview;
  if(advisory!==(j.reason==='ADVISORY'))return false;
  if(v===null)return !advisory; // verified partial, residual unavailable
  if(!budgetExact(v,['estimated_calls','estimated_tokens','estimated_seconds','soft_remaining','hard_remaining'])||
     !budgetCount(v.soft_remaining,1)||!budgetExact(v.hard_remaining,Object.keys(budgetCaps))||
     !Object.keys(budgetCaps).every(k=>budgetCount(v.hard_remaining[k],budgetCaps[k])))return false;
  return advisory?budgetCount(v.estimated_calls,1,1)&&budgetCount(v.estimated_tokens,32768,1)&&
    budgetCount(v.estimated_seconds,240,1)&&budgetAdvisoryHard(v,kind):v.estimated_calls===null&&v.estimated_tokens===null&&v.estimated_seconds===null;
}
function budgetRender(op,j){
  budgetShownCheckpoint=op.checkpoint;
  op.status.className=j.status==='ADVISORY_CONTINUE'?'budget-advisory':'';
  op.status.textContent=j.status==='ADVISORY_CONTINUE'?'ADVISORY_CONTINUE · estimare, fără autorizare':
    j.status==='PARTIAL_HOLD'?'PARTIAL_HOLD · rezultat parțial, nu este finalizat':'HOLD · verificare neconfirmată';
  if(j.reason!=='ADVISORY')op.status.textContent+=' · '+j.reason;
  const v=j.preview;
  if(v===null){op.values.append(el('p','Estimări și limite rămase: necunoscute (—).','muted'));return}
  function grid(pairs){
    const row=el('div',undefined,'budget-grid');
    for(const [name,n] of pairs){const item=el('div');item.append(el('small',name),el('strong',n===null?'— (necunoscut)':String(n)));row.append(item)}
    return row
  }
  op.values.append(grid([['Apeluri estimate',v.estimated_calls],['Tokeni estimați',v.estimated_tokens],
    ['Timeout per apel (s)',v.estimated_seconds],['Țintă soft rămasă',v.soft_remaining],
    ['Rezervă de autoritate',j.status==='ADVISORY_CONTINUE'?32768:null],
    ...['grant_calls','grant_tokens','project_calls','project_tokens'].map(k=>[budgetLabels[k],v.hard_remaining[k]])]));
  op.values.append(el('p','Timeout-ul este limita unui apel, nu este durata unei lucrări. Tokenii estimați nu sunt consum măsurat; rezerva de autoritate ar fi 32768 tokeni numai dacă apelul ar fi admis. Limitele sunt înaintea apelului. Ținta soft este ținta inițială a specialistului, nu o rezervă de execuție. Previzualizare V1; extensia V2 și estimarea din istoric există doar în fixture-uri separate, fără autorizare de execuție.','muted'));
  const details=el('details');details.append(el('summary','Toate cele 15 limite hard rămase'),
    grid(Object.keys(budgetCaps).map(k=>[budgetLabels[k],v.hard_remaining[k]])));op.values.append(details);
}
async function budgetClick(){
  if(!budgetEligible()){budgetClear();return}
  budgetInvalidateChanged();
  if(budgetFlight)return;
  const op={generation:budgetGeneration,session:token,mid:agentSelected,kind:budgetKind,
    checkpoint:budgetCheckpoint(agentCurrent),controller:new AbortController(),
    card:$('budget-preview'),title:$('budget-preview-title'),button:$('budget-preview-check'),status:$('budget-preview-status'),values:$('budget-preview-values')};
  budgetFlight=op;budgetShownCheckpoint=null;op.button.disabled=true;op.values.replaceChildren();op.status.className='';op.status.textContent='Se verifică bugetul consultativ…';
  const neutral=()=>{budgetShownCheckpoint=op.checkpoint;op.values.replaceChildren();op.status.textContent='HOLD · verificare indisponibilă; fără estimări confirmate';op.status.className=''};
  op.timer=setTimeout(()=>{
    if(budgetCurrent(op)){neutral();budgetFlight=null;op.controller.abort();budgetControls()}
    else if(budgetFlight===op)budgetClear();
  },10000);
  try{
    const r=await fetch('/api/autonomous/'+op.mid+'/budget-preview',{method:'GET',cache:'no-store',redirect:'error',
      headers:{'X-Studio-Token':op.session},signal:op.controller.signal});
    if(!budgetCurrent(op))return;
    const j=await budgetRead(r,op);if(!budgetCurrent(op))return;
    if(r.status===403&&budgetExact(j,['error'])&&j.error==='Token invalid'){lockSession();return}
    if(r.status===403&&budgetExact(j,['error'])&&['HOLD_DENIED','Offline demo'].includes(j.error)||
       r.status===404&&budgetExact(j,['error'])&&j.error==='NOT_FOUND'){neutral();return}
    if(op.kind==='initial'&&r.status===503&&budgetExact(j,['error'])&&j.error==='HOLD_DENIED'){neutral();return}
    if(!budgetValidate(r.status,j,op.kind)){neutral();return}
    if(op.kind==='initial'&&j.status==='HOLD'){neutral();return}
    if(j.reason==='STOP'){budgetStopBlocked=true;budgetClear();return}
    budgetRender(op,j);
  }catch(_){if(budgetCurrent(op))neutral()}
  finally{
    if(budgetFlight===op){
      if(!budgetCurrent(op))budgetClear();
      else{clearTimeout(op.timer);budgetFlight=null;budgetControls()}
    }
  }
}
if($('budget-preview-check'))$('budget-preview-check').onclick=budgetClick;


const agentStates={ready:'Pregătit',running:'În execuție',paused:'Pauză',interrupted:'Întrerupt',completed:'Raport + review AI',completed_unreviewed:'Raport fără review distinct',inconclusive:'Neconcludent',budget_exhausted:'Buget consumat'};
const agentEvents={created:'Misiune creată',started:'Execuție pornită',decision_started:'Directorul decide',decision_rejected:'Decizie respinsă',action_started:'Acțiune rezervată',action_finished:'Acțiune terminată',action_failed:'Acțiune eșuată',action_rejected:'Acțiune respinsă',uncertain:'Acțiune incertă · fără replay',interrupted:'Întrerupt',paused:'În pauză',pause_requested:'Pauză solicitată',completed:'Raport cu review AI',completed_unreviewed:'Raport fără review distinct',inconclusive:'Abținere',budget_exhausted:'Limită atinsă'};
function hideAgent(){budgetClear();agentSelected=null;agentCurrent=null;$('autonomous').hidden=true}
function agentMode(){
  const live=document.querySelector('[name=agent-mode]:checked').value==='live';
  $('agent-live').hidden=!live;
  $('agent-mode-note').textContent=live?'Directorul folosește modele reale numai după apăsarea Pornește. Nu introduce secrete în obiectiv.':'Demonstrație deterministă ISA și recuperare după eroare. Zero inferențe, zero cereri externe.';
  $('agent-goal').required=live;
}
document.querySelectorAll('[name=agent-mode]').forEach(x=>x.onchange=agentMode);
function agentNew(){budgetClear();agentSelected=null;agentCurrent=null;$('agent-form').reset();$('agent-form').hidden=false;$('agent-detail').hidden=true;agentMode();agentDirectorOptions();engineeringPermission()}
function agentDirectorOptions(){
  const explicit=document.querySelector('[name=agent-director]:checked').value==='explicit';
  $('agent-explicit-wrap').hidden=!explicit;
  let root=$('agent-explicit'),previous=root.value;root.replaceChildren();
  root.append(new Option('Alege explicit ruta',''));
  for(let input of $('agent-routes').querySelectorAll('input:checked'))root.append(new Option(input.value,input.value));
  if([...root.options].some(o=>o.value===previous))root.value=previous;
}
document.querySelectorAll('[name=agent-director]').forEach(x=>x.onchange=agentDirectorOptions);
$('agent-routes').addEventListener('change',agentDirectorOptions);
const engineeringLabels={cad_box:'FreeCAD · Corp paralelipipedic',mesh_rectangle:'Gmsh · Mesh triunghiular',axial_bar:'CalculiX · Bară elastică',bar_mesh_fem:'Gmsh → CalculiX · Două meshuri',rc_charge:'ngspice · Încărcare RC',first_order_decay:'OpenModelica · Sistem de ordinul I',volume_integral:'ParaView · Integrală volumică',diffusion_1d:'OpenFOAM · Difuzie 1D'};
function engineeringCatalog(root,data){
  root.replaceChildren();
  if(!data||!data.models){root.append(el('p','Catalog indisponibil.','muted'));return}
  for(const item of data.models){
    const row=el('details',undefined,'engineering-template');
    row.append(el('summary',(engineeringLabels[item.id]||item.id)+' · '+(item.available?'detectat, neprobat':'indisponibil')));
    row.append(el('p',item.id+' — '+item.description,'muted'));
    const params=el('dl',undefined,'engineering-params');
    for(const [key,p] of Object.entries(item.parameters)){params.append(el('dt',key),el('dd',p.default+' '+p.unit+' · '+p.min+'–'+p.max+(p.integer?' · întreg':'')))}
    row.append(params);root.append(row)
  }
}
function engineeringPermission(){
  $('agent-engineering-details').hidden=!$('agent-engineering').checked;
}
$('agent-engineering').addEventListener('change',engineeringPermission);
async function agentRoutes(){
  if(offlineDemoActive()||projectMode)return;
  let chosen=new Set([...$('agent-routes').querySelectorAll('input:checked')].map(x=>x.value));
  let o=await api('/api/autonomous/options');if(offlineDemoActive()||projectMode)return;$('agent-local-model').textContent='Manager local: '+o.local_model+' · Ollama trebuie pornit pentru modul live.';
  const ec=o.engineering,available=ec?.models?.filter(m=>m.available)||[];
  $('agent-engineering').disabled=!available.length;
  if(!available.length)$('agent-engineering').checked=false;
  $('agent-engineering-info').textContent=available.length+' / '+(ec?.models?.length||0)+' șabloane cu executabile detectate. Validarea reală se face la rulare.';
  engineeringCatalog($('agent-engineering-models'),ec);engineeringPermission();
  let root=$('agent-routes');root.replaceChildren();
  for(let r of o.routes){
    let label=el('label',undefined,'agent-route'),input=el('input');input.type='checkbox';input.value=r.provider+':'+r.model;input.checked=chosen.has(input.value);
    let text=el('span',r.model),meta=el('small',r.provider+' · '+(r.approved_score==null?'competență nevalidată':'scor aprobat '+r.approved_score.toFixed(1))+(r.remaining_rpd==null?'':' · RPD rămas '+r.remaining_rpd));
    text.append(meta);label.append(input,text);root.append(label);
  }
  if(!o.routes.length)root.append(el('p','Nicio rută cloud disponibilă în acest moment. Modul local rămâne disponibil.','muted'));
  agentDirectorOptions();
}
async function agentList(){
  if(offlineDemoActive()||projectMode)return;
  let rows=await api('/api/autonomous');if(offlineDemoActive()||projectMode)return;let root=$('agent-list');root.replaceChildren();
  for(let m of rows){
    let row=entry(root,m.title,(m.mode==='demo'?'Demo offline':'Live')+' · '+m.used.steps+'/'+m.limits.steps+' decizii · '+m.director,agentStates[m.status]||m.status);
    let b=el('button','Deschide','quiet');b.type='button';b.onclick=()=>agentOpen(m.id).catch(err);row.append(b);
  }
  if(!rows.length)root.append(el('p','Nicio misiune autonomă încă.','muted'));
}
async function agentOpen(id){if(offlineDemoActive()||projectMode||!token)return;budgetClear();agentCurrent=null;agentSelected=id;$('agent-form').hidden=true;$('agent-detail').hidden=false;await agentRender(id);await agentList()}
function agentFile(parent,mid,row){
  let parts=row.path.split('/');let a=el('a',parts.length>3?parts.slice(2).join('/'):parts.pop());a.href='#';a.onclick=ev=>{ev.preventDefault();downloadFile('/api/autonomous/'+mid+'/files/'+encodeURIComponent(row.path),row.path.split('/').pop()).catch(err)};a.title=row.sha256;
  let line=el('div',undefined,'agent-file');line.append(a,el('small',Math.ceil(row.bytes/1024)+' KB · SHA-256 '+row.sha256.slice(0,12)+'…'));parent.append(line);
}
function agentTable(parent,headers,rows){
  const wrap=el('div',undefined,'engineering-table-wrap'),table=el('table',undefined,'engineering-table'),head=el('thead'),hr=el('tr');
  for(const name of headers)hr.append(el('th',name));head.append(hr);table.append(head);
  const body=el('tbody');for(const values of rows){let row=el('tr');for(const v of values)row.append(el('td',String(v)));body.append(row)}
  table.append(body);wrap.append(table);parent.append(wrap)
}
function fmtEngineering(v){return typeof v==='number'&&Number.isFinite(v)?v.toLocaleString('ro-RO',{maximumSignificantDigits:7}):'—'}
function agentEvidenceContent(row,item){
  if(item.simulation&&Array.isArray(item.simulation.metrics)){
    let s=item.simulation;
    row.append(el('p','Verificare analitică a șablonului · '+s.model,'muted'));
    agentTable(row,['Mărime','Rezultat','Referință','Unitate','Check'],s.metrics.map(x=>[x.name,fmtEngineering(x.value),fmtEngineering(x.reference),x.unit,x.passed?'OK':'Eșuat']));
    row.append(el('p',s.limitations,'muted'));return
  }
  if(item.kind==='isa'){
    const pos=item.summary.indexOf('\n[');
    if(pos>=0){
      try{
        let data=JSON.parse(item.summary.slice(pos+1));
        if(Array.isArray(data)&&data.length){
          row.append(el('p',item.summary.slice(0,pos),'muted'));
          agentTable(row,['Altitudine (m)','Temperatură (K)','Presiune (Pa)','Densitate (kg/m³)','Vânt (m/s)','Putere (kW)'],data.map(x=>[x.altitude_m,x.temperature_k,x.pressure_pa,x.density_kg_m3,x.wind_ms,x.gross_power_kw].map(fmtEngineering)));return
        }
      }catch(_){}
    }
  }
  row.append(el('p',item.summary,'muted'))
}
async function agentRender(id){
  if(offlineDemoActive()||projectMode)return;
  const budgetView={session:token,generation:budgetGeneration,render:budgetPresented?++budgetMissionRender:0};
  let m;
  try{m=await api('/api/autonomous/'+id)}
  catch(e){if(token===budgetView.session&&budgetGeneration===budgetView.generation&&agentSelected===id&&(!budgetPresented||budgetView.render===budgetMissionRender))budgetClear();throw e}
  if(offlineDemoActive()||projectMode||agentSelected!==id||$('autonomous').hidden||
      budgetPresented&&(budgetView.render!==budgetMissionRender||budgetView.session!==token))return;
  agentCurrent=m;if(m.id!==id)budgetClear();else if(budgetPresented)budgetInvalidateChanged();$('agent-title').textContent=m.title;$('agent-status').textContent=agentStates[m.status]||m.status;
  $('agent-status').className='state '+(m.status==='running'?'running':m.status.startsWith('completed')?'done':m.status);
  $('agent-reason').textContent=(m.pause_requested?'Pauză solicitată. ':'')+(m.inflight?'În curs: '+(m.inflight.phase==='decision'?'decizia directorului':m.inflight.action.kind)+' · ': '')+(m.reason||'');
  $('agent-director-label').textContent='Director: '+(m.director==='local'?'local / '+m.local_model:m.director)+' · '+(m.mode==='demo'?'fără AI':m.require_review?'review distinct obligatoriu':'review distinct opțional');
  $('agent-objective').textContent=m.goal+'\n\nPermisiuni\n• Date publice: '+(m.public_network?'autorizate':'nu')+'\n• Laborator Docker: '+(m.lab?'autorizat':'nu')+'\n• Simulatoare: '+((m.engineering_models||[]).join(', ')||'neautorizate')+'\n• Cloud: '+(m.routes.join(', ')||'neautorizat')+'\n• Review distinct: '+(m.require_review?'obligatoriu':'opțional');
  let u=$('agent-usage');u.replaceChildren();
  for(let [k,label] of [['steps','Decizii'],['local','Apeluri locale'],['cloud','Apeluri cloud'],['tool','Instrumente']]){
    let col=el('div',undefined,'agent-meter'),p=el('progress');p.max=Math.max(1,m.limits[k]);p.value=m.used[k];
    col.append(el('small',label),el('strong',m.used[k]+' / '+m.limits[k]),p);u.append(col);
  }
  if(m.deadline)u.append(el('small','Fereastră până la '+new Date(m.deadline*1000).toLocaleTimeString()+' · '+m.uncertain.length+' operațiuni incerte','muted agent-deadline'));
  $('agent-start').hidden=!['ready','paused','interrupted'].includes(m.status);
  $('agent-start').textContent=m.status==='ready'?'Pornește':'Reia din checkpoint';
  $('agent-pause').hidden=m.status!=='running'||m.pause_requested;
  const evidence=$('agent-evidence');let openEvidence=new Set([...evidence.querySelectorAll('details[open]')].map(x=>x.dataset.id));evidence.replaceChildren();
  for(let item of m.evidence){
    let row=el('details',undefined,'agent-proof');row.dataset.id=item.id;row.open=openEvidence.has(item.id);let title=el('summary',(item.simulation?(engineeringLabels[item.simulation.model]||item.simulation.model):item.kind)+' · '+item.id.slice(0,8)+(item.route?' · '+item.route:''));
    row.append(title);agentEvidenceContent(row,item);for(let file of item.files)agentFile(row,id,file);evidence.append(row);
  }
  if(!m.evidence.length)evidence.append(el('p','Nu există încă dovezi salvate.','muted'));
  const diagnostics=$('agent-diagnostics');let openDiagnostics=new Set([...diagnostics.querySelectorAll('details[open]')].map(x=>x.dataset.id));diagnostics.replaceChildren();
  $('agent-diagnostic-section').hidden=!(m.diagnostics||[]).length;
  for(const item of (m.diagnostics||[])){const row=el('details',undefined,'agent-proof');row.dataset.id=item.id;row.open=openDiagnostics.has(item.id);row.append(el('summary',item.kind+' · '+item.id.slice(0,8)),el('p',item.reason,'muted'));for(const file of item.files)agentFile(row,id,file);diagnostics.append(row)}
  let reviews=$('agent-reviews');let openReviews=new Set([...reviews.querySelectorAll('details[open]')].map(x=>x.dataset.id));reviews.replaceChildren();
  for(let r of m.reviews){
    let d=el('details',undefined,'agent-proof');d.dataset.id=r.id;d.open=openReviews.has(r.id);d.append(el('summary',r.verdict+' · '+r.route),el('p',r.claim),el('p',r.findings,'muted'));
    for(let file of r.files)agentFile(d,id,file);reviews.append(d);
  }
  if(!m.reviews.length)reviews.append(el('p','Niciun review.','muted'));
  let report=$('agent-report');report.replaceChildren();
  if(m.report){agentFile(report,id,m.report);report.append(el('p',m.status==='completed'?'Raport cu review AI distinct; nu este validare științifică.':'Raport fără review distinct; necesită verificare.','muted'))}
  else report.append(el('p','Raportul apare numai după finalizare.','muted'));
  let events=$('agent-events');events.replaceChildren();
  for(let ev of m.events.slice().reverse()){
    const d=ev.detail||{},time=new Date(ev.created*1000).toLocaleTimeString(),main=el('div',undefined,'agent-event');
    main.append(el('small',time,'muted'),el('strong',agentEvents[ev.kind]||ev.kind));
    const checkpoint=ev.kind==='uncertain'?[d.step?'Pas '+d.step:null,d.started_event_seq?'Pornire #'+d.started_event_seq:null]:[];
    let msg=[...checkpoint,d.kind,d.route,d.reason,d.id?d.id.slice(0,8):null].filter(Boolean).join(' · ');
    if(msg)main.append(el('p',msg,'muted'));events.append(main);
  }
  budgetControls();
}
$('agent-nav').onclick=async()=>{if(offlineDemoActive())return;
  selected=null;manualTask=null;$('manual').hidden=true;
  for(let id of ['compose','detail','intelligence','external','ecosystem'])$(id).hidden=true;
  $('autonomous').hidden=false;agentNew();
  try{await agentList();await agentRoutes()}catch(e){err(e)}
};
$('agent-new').onclick=agentNew;
$('agent-routes-refresh').onclick=()=>agentRoutes().catch(err);
$('agent-refresh').onclick=async()=>{try{await agentList();if(agentSelected)await agentRender(agentSelected)}catch(e){err(e)}};
$('agent-form').onsubmit=async ev=>{
  ev.preventDefault();if(agentBusy)return;agentBusy=true;$('agent-create').disabled=true;
  try{
    let mode=document.querySelector('[name=agent-mode]:checked').value,live=mode==='live';
    let body={goal:$('agent-goal').value,mode,limits:{steps:Number($('agent-steps').value),local:live?Number($('agent-local').value):0,cloud:live?Number($('agent-cloud').value):0,tool:Number($('agent-tool').value),seconds:Number($('agent-minutes').value)*60},
      routes:live?[...$('agent-routes').querySelectorAll('input:checked')].map(x=>x.value):[],
      director:live?document.querySelector('[name=agent-director]:checked').value:'local',
      cloud_confirmed:live&&$('agent-cloud-confirm').checked,public_network:live&&$('agent-network').checked,lab:live&&$('agent-lab').checked,engineering:live&&$('agent-engineering').checked,require_review:live&&$('agent-review').checked};
    if(body.director==='explicit'){body.director=$('agent-explicit').value;if(!body.director)throw Error('Alege ruta directorului cloud.');}
    let m=await api('/api/autonomous',body);await agentOpen(m.id);
  }catch(e){err(e)}finally{agentBusy=false;$('agent-create').disabled=false}
};
$('agent-start').onclick=async()=>{
  let m=agentCurrent;if(!m||agentBusy)return;
  let note=m.mode==='demo'?'Demo offline, fără inferențe.':'Autorizezi execuția în limitele salvate? Rămân '+(m.limits.local-m.used.local)+' apeluri locale și '+(m.limits.cloud-m.used.cloud)+' tentative cloud.';
  if((m.engineering_models||[]).length)note+=' Permiți rularea șabloanelor locale detectate: '+m.engineering_models.join(', ')+'.';
  if(m.status==='interrupted')note+=' Operațiunile incerte nu se vor relua identic.';
  if(!confirm(note))return;
  agentBusy=true;$('agent-start').disabled=true;
  try{await api('/api/autonomous/'+m.id+'/start',{acknowledge:m.status==='interrupted'});await agentRender(m.id);await agentList()}catch(e){err(e)}
  finally{agentBusy=false;$('agent-start').disabled=false}
};
$('agent-pause').onclick=async()=>{
  let m=agentCurrent;if(!m||agentBusy)return;
  agentBusy=true;$('agent-pause').disabled=true;
  try{await api('/api/autonomous/'+m.id+'/pause',{});await agentRender(m.id)}catch(e){err(e)}
  finally{agentBusy=false;$('agent-pause').disabled=false}
};
if(!selectedOfflineRestricted())setInterval(async()=>{if(offlineDemoActive()||selectedOfflineRestricted())return;if(!token||agentPolling||!agentSelected||$('autonomous').hidden)return;agentPolling=true;try{await agentRender(agentSelected)}catch(e){err(e)}finally{agentPolling=false}},1800);
agentMode();

for(const link of document.querySelectorAll('a[href^="/api/intelligence/export/"]')){let path=link.getAttribute('href');link.onclick=ev=>{ev.preventDefault();downloadFile(path,'nazera-benchmark.'+(path.endsWith('/blind')?'blind.json':path.split('/').pop())).catch(err)}}

// STOP status observation
let observation, stopPending=false
function cancelObservation(){
  if(!observation)return
  clearTimeout(observation.next)
  clearTimeout(observation.deadline)
  observation.controller.abort()
  observation=null
}
function observeStop(accepted){
  if(typeof selectedOfflineRestricted==='function'&&selectedOfflineRestricted()){
    cancelObservation();
    $('security-state').textContent=accepted?'STOP solicitat; persistență și terminare neconfirmate':'Fixture selectat · START operațional indisponibil';
    if(accepted)$('emergency-stop').disabled=true;
    return
  }
  projectCreateStopReady=false;projectCreateInvalidate();if(typeof budgetClear==='function')budgetClear();
  cancelObservation()
  const run=observation={controller:new AbortController(),reads:0}
  const scoped=typeof projectHandoffPresented!=='undefined'&&(projectHandoffPresented||
    Object.prototype.hasOwnProperty.call(document.documentElement.dataset,'projectMissionHandoffFixture'));
  const session=scoped?token:null;
  const label=$('security-state'), button=$('emergency-stop')
  function uncertain(){
    label.textContent='STOP solicitat; persistență și terminare neconfirmate'
    button.disabled=true
  }
  function finishUnknown(){
    if(run!==observation)return
    if(accepted)uncertain()
    else label.textContent='Autoritate indisponibilă'
    cancelObservation()
  }
  async function read(){
    if(run!==observation)return
    try{
      let s;
      if(scoped){
        // No generic positive status can open a READY_ONLY fixture. Use
        // the bounded canonical non-content wire; reject duplicate keys,
        // aliases, extra fields and non-boolean clearance.
        const paired=()=>run===observation&&session===token&&!!token&&!pairingInvalid&&!run.controller.signal.aborted;
        if(!paired())throw Error('HOLD');
        const r=await fetch('/api/security/status',{signal:run.controller.signal,cache:'no-store',
          redirect:'error',headers:{'X-Studio-Token':session}});
        if(!paired())return;
        if(r.status===403){checkSessionResponse(r,null,session);throw Error('HOLD')}
        const length=r.headers?.get('Content-Length');
        if(r.status!==200||!r.ok||r.headers?.get('Content-Type')!=='application/json; charset=utf-8'||
          typeof length!=='string'||!/^[1-9][0-9]{0,2}$/.test(length)||Number(length)>256||!r.body)throw Error('HOLD');
        const reader=r.body.getReader(),dec=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true});
        let raw='',size=0,done=false;
        try{
          while(!done){
            const part=await reader.read();if(!paired())throw Error('HOLD');
            done=part.done===true;if(done)break;
            if(!(part.value instanceof Uint8Array)||!part.value.length||size+part.value.byteLength>256)throw Error('HOLD');
            size+=part.value.byteLength;raw+=dec.decode(part.value,{stream:true})
          }
          raw+=dec.decode();
          if(size!==Number(length))throw Error('HOLD');
          const v=JSON.parse(raw);
          const exact={stopped:true,available:false,pending:null,fixture:'READY_ONLY',
            fixture_stop_clear:v?.fixture_stop_clear===true,operational_authority:false};
          if(raw!==JSON.stringify(exact))throw Error('HOLD');
          s=exact
        }finally{
          if(!done){try{Promise.resolve(reader.cancel()).catch(()=>{})}catch(_){}}
          reader.releaseLock()
        }
        if(!paired())return;
      }else s=await api('/api/security/status',undefined,run.controller.signal)
      if(run!==observation)return
      if(s.state==='STOP_REQUESTED'){
        accepted=true
        if(s.persistence==='PERSISTENCE_RECORDED'){
          label.textContent='STOP solicitat; persistență înregistrată; terminare neconfirmată'
          button.disabled=true
          return cancelObservation()
        }
      }
      if(accepted){
        uncertain()
        if(++run.reads>=10)return finishUnknown()
        run.next=setTimeout(read,500)
        return
      }
      if(scoped){
        projectCreateStopReady=s.fixture_stop_clear===true&&projectHandoffMarker()&&!stopPending;
        label.textContent=projectCreateStopReady?'Fixture pregătire disponibilă · execuție blocată':'Autoritate indisponibilă · pregătire HOLD';
        button.disabled=false
      }else{
        label.textContent=!s.available?'Autoritate indisponibilă':s.stopped?'Execuții blocate; terminare neconfirmată':'Execuție autorizabilă'
        button.disabled=!!(s.available&&s.stopped)
        projectCreateStopReady=s.available===true&&s.stopped===false
      }
      projectCreateControls();if(typeof budgetControls==='function')budgetControls();
      cancelObservation()
    }catch{finishUnknown()}
  }
  if(accepted)uncertain()
  run.deadline=setTimeout(finishUnknown,5000)
  return read()
}
$('emergency-stop').onclick=async()=>{
  const button=$('emergency-stop')
  if(stopPending||button.disabled||!confirm('Soliciți blocarea execuțiilor? Persistența și terminarea necesită confirmare.'))return
  cancelObservation()
  stopPending=button.disabled=true
  if(typeof pumpInputRestricted==='function'&&pumpInputRestricted()){pumpInputInvalidate();$('security-state').textContent='STOP solicitat; persistență și terminare neconfirmate'}else if(typeof pumpResultRestricted==='function'&&pumpResultRestricted()){pumpResultInvalidate();$('security-state').textContent='STOP solicitat; persistență și terminare neconfirmate'}else if(typeof researchResultRestricted==='function'&&researchResultRestricted()){researchResultInvalidate();$('security-state').textContent='STOP solicitat; persistență și terminare neconfirmate'}else if(typeof softwareResultRestricted==='function'&&softwareResultRestricted()){softwareResultInvalidate();$('security-state').textContent='STOP solicitat; persistență și terminare neconfirmate'}else if(typeof selectedOfflineRestricted==='function'&&selectedOfflineRestricted())selectedOfflineInvalidate();
  if(typeof offlineIsaClear==='function')offlineIsaClear();
  projectCreateStopReady=false;projectCreateInvalidate();if(typeof budgetClear==='function')budgetClear();
  try{
    const r=await api('/api/security/emergency-stop',{})
    if(r.state!=='STOP_REQUESTED')throw Error('STOP neconfirmat')
    await observeStop(true)
  }catch(e){button.disabled=true;if(token)observeStop(true);err(e)}
  finally{stopPending=false}
}
// End STOP status observation

// Explicit operator approval of the text shown, not execution or a generic grant.
$('crossref-approve-form').onsubmit=async ev=>{
    ev.preventDefault();
    let mission=$('crossref-mission').value,query=$('crossref-query').value;
    if(!window.confirm('Misiune: '+mission+'\nDestinație: https://api.crossref.org/works (GET)\nInterogare exactă:\n'+query+'\nAprobi o singură divulgare?'))return;
    let b=ev.submitter;b.disabled=true;
    try{
        let r=await api('/api/security/crossref-approve',{mission,query});
        $('crossref-result').textContent='Aprobare '+r.id+' · misiune '+r.mission+' · expiră '+new Date(r.deadline*1000).toISOString()+' · nu a pornit cererea.';
        $('crossref-query').value='';
    }catch(e){err(e)}finally{b.disabled=false}
};

// NZ438 read-only project navigation. No project data survives exit or lock.
// All requests are exact GETs through the existing paired api() helper.
const projectRootStates=new Set(['VERIFIED','HOLD_MISSING','HOLD_DENIED','HOLD_CHANGED','HOLD_UNSUPPORTED']);
let projectGeneration=0,projectRun=null,projectInventory=new Map(),projectChats=new Map();
let projectSelected=null,projectConversation=null;
// NZ477: explicit, read-only context metadata for the exact rendered history.
const projectContextPresented=identity.projectContextFixture==='1';
let projectContextMarkerInvalid=false,projectContextFlight=null,projectContextShown=null;
const projectContextSkills=new Set(['context-selection','engineering-analysis','evidence-validation','incident-analysis',
  'mission-planning','python-review','regression-design','report-writing','security-review','technical-research']);
const projectContextIds=['panel','title','check','status','values'];
function projectContextNodes(){
  const nodes=projectContextIds.map(k=>$('project-context-'+k)),workspace=$('project-workspace');
  if(!workspace||!nodes.every(Boolean))return null;
  const n=Object.fromEntries(projectContextIds.map((k,i)=>[k,nodes[i]]));
  return n.panel.parentNode===workspace&&[n.title,n.check,n.status,n.values].every(x=>x.parentNode===n.panel)?n:null
}
function projectContextSelection(){
  const ds=document.documentElement?.dataset;
  if(!projectContextPresented||ds!==identity||ds.projectContextFixture!=='1')projectContextMarkerInvalid=true;
  const workspace=$('project-workspace'),h=projectHistory,row=projectChats.get(projectConversation);
  const main=document.querySelector('body > main');
  if(projectContextMarkerInvalid||Object.prototype.hasOwnProperty.call(identity,'budgetPreviewFixture')||
      Object.prototype.hasOwnProperty.call(identity,'budgetPreviewKind')||offlineDemoActive()||!projectMode||
      !token||pairingInvalid||!main||main.hidden||main.inert||!workspace||workspace.hidden||workspace.inert||
      !projectDraftStop()||projectMutationBusy()||projectMutationUncertain()||projectDraftBlocksOther()||
      projectAppendConflict||projectCreateLockWarning||!projectId(projectSelected)||
      projectInventory.get(projectSelected)?.root_status!=='VERIFIED'||
      !h||!row||!projectId(projectConversation)||row.project_id!==projectSelected||row.id!==projectConversation||
      h.project!==projectSelected||h.cid!==projectConversation||h.session!==token||h.generation!==projectGeneration||
      h.name!==row.name||h.revision!==row.revision||!Number.isSafeInteger(h.revision)||h.revision<0)return null;
  return h
}
function projectContextMatch(op){
  const n=projectContextNodes();
  return projectContextSelection()===op.history&&op.session===token&&op.generation===projectGeneration&&
    op.project===projectSelected&&op.cid===projectConversation&&op.revision===projectHistory?.revision&&
    n&&projectContextIds.every(k=>n[k]===op.nodes[k])
}
function projectContextCurrent(op){
  return projectContextFlight===op&&!op.controller.signal.aborted&&projectContextMatch(op)
}
function projectContextClear(){
  const flight=projectContextFlight,shown=projectContextShown;
  projectContextFlight=null;projectContextShown=null;
  if(flight){clearTimeout(flight.timer);flight.controller.abort()}
  // Clear the captured nodes as well, including detached prior cards.
  for(const n of [flight?.nodes,shown?.nodes,projectContextNodes()]){
    if(!n)continue;
    n.panel.hidden=true;n.panel.inert=true;n.check.disabled=true;n.status.textContent='';n.values.replaceChildren()
  }
  const panel=$('project-context-panel'),check=$('project-context-check'),status=$('project-context-status');
  if(panel){panel.hidden=true;panel.inert=true}
  if(check)check.disabled=true;if(status)status.textContent='';
  $('project-context-values')?.replaceChildren()
}
function projectContextControls(){
  const h=projectContextSelection(),n=projectContextNodes();
  if(!h||!n){projectContextClear();return}
  if(projectContextFlight&&!projectContextMatch(projectContextFlight)||
      projectContextShown&&!projectContextMatch(projectContextShown))projectContextClear();
  n.panel.hidden=false;n.panel.inert=false;n.check.disabled=!!projectContextFlight
}
async function projectContextRead(response,op){
  if(!response.body||typeof response.body.getReader!=='function')throw Error('HOLD');
  const reader=response.body.getReader(),decoder=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true});
  let raw='',size=0,done=false;
  try{
    while(!done){
      const part=await reader.read();if(!projectContextCurrent(op))throw Error('HOLD');
      done=part.done===true;if(done)break;
      if(!(part.value instanceof Uint8Array)||part.value.length===0||size+part.value.byteLength>4096)throw Error('HOLD');
      size+=part.value.byteLength;raw+=decoder.decode(part.value,{stream:true})
    }
    return budgetJSON(raw+decoder.decode())
  }finally{
    if(!done){try{Promise.resolve(reader.cancel()).catch(()=>{})}catch(_){}}
    reader.releaseLock()
  }
}
function projectContextValidate(http,j){
  if(!budgetExact(j,['scope','operational_authority','status','actual_token_count','preview'])||
      j.scope!=='SYNTHETIC_FIXTURE'||j.operational_authority!==false||j.actual_token_count!=='UNKNOWN')return false;
  if(http===503)return j.status==='HOLD'&&j.preview===null;
  const v=j.preview;
  if(http!==200||j.status!=='SYNTHETIC_DATA_ONLY'||
      !budgetExact(v,['memory_hit_count','skill_id','memory_token_upper_bound','skill_token_upper_bound','context_window',
        'occupied','generation_reserve','framing_reserve','combined_token_upper_bound','fits_context_window'])||
      !budgetCount(v.memory_hit_count,5)||!projectContextSkills.has(v.skill_id)||v.fits_context_window!==true)return false;
  if(!['memory_token_upper_bound','skill_token_upper_bound','context_window','generation_reserve','framing_reserve',
      'combined_token_upper_bound'].every(k=>budgetCount(v[k],8192,1))||!budgetCount(v.occupied,8192))return false;
  return v.combined_token_upper_bound===v.memory_token_upper_bound+v.skill_token_upper_bound+v.occupied+
    v.generation_reserve+v.framing_reserve&&v.combined_token_upper_bound<=v.context_window
}
async function projectContextClick(){
  const h=projectContextSelection(),n=projectContextNodes();
  if(!h||!n){projectContextClear();return}
  if(projectContextFlight||n.check.disabled)return;
  projectContextShown=null;n.values.replaceChildren();n.status.textContent='Se verifică sumarul…';
  const op={history:h,project:h.project,cid:h.cid,revision:h.revision,session:token,generation:projectGeneration,
    nodes:n,controller:new AbortController()};
  projectContextFlight=op;n.check.disabled=true;
  const neutral=()=>{n.values.replaceChildren();n.status.textContent='HOLD · context neconfirmat; fără valori disponibile';projectContextShown=op};
  op.timer=setTimeout(()=>{
    if(projectContextCurrent(op)){neutral();projectContextFlight=null;op.controller.abort();projectContextControls()}
    else if(projectContextFlight===op)projectContextClear()
  },10000);
  try{
    const r=await fetch('/api/projects/'+op.project+'/conversations/'+op.cid+'/context-preview',{method:'GET',cache:'no-store',
      redirect:'error',headers:{'X-Studio-Token':op.session},signal:op.controller.signal});
    if(!projectContextCurrent(op))return;
    const j=await projectContextRead(r,op);if(!projectContextCurrent(op))return;
    if(!projectContextValidate(r.status,j)||r.status!==200||!r.ok){neutral();return}
    const v=j.preview;
    n.status.textContent='Sumar sintetic · fără autorizare sau cost real';
    const rows=[['Rezultate din memoria proiectului',v.memory_hit_count],['Skill aprobat sintetic',v.skill_id],
      ['Limită conservatoare de context',v.combined_token_upper_bound+'/'+v.context_window],
      ['Memorie · limită furnizată',v.memory_token_upper_bound],['Skill · limită furnizată',v.skill_token_upper_bound],
      ['Context ocupat',v.occupied],['Rezervă generare',v.generation_reserve],['Rezervă încadrare',v.framing_reserve],
      ['Tokeni reali','Necunoscuți']];
    const grid=el('div',undefined,'budget-grid');
    for(const [label,value] of rows){const item=el('div');item.append(el('small',label),el('strong',String(value)));grid.append(item)}
    n.values.append(grid);projectContextShown=op
  }catch(_){if(projectContextCurrent(op))neutral()}
  finally{
    if(projectContextFlight===op){
      if(!projectContextCurrent(op))projectContextClear();
      else{clearTimeout(op.timer);projectContextFlight=null;projectContextControls()}
    }
  }
}
if($('project-context-check'))$('project-context-check').onclick=projectContextClick;
// NZ558: independently presented, explicit one-level file metadata only.
const projectFileRoot=document.documentElement;
const projectFilePresented=identity.projectFileTreeFixture==='1';
const projectFileConflicts=['offlineDemo','budgetPreviewFixture','budgetPreviewKind','projectMissionHandoffFixture',...selectedOfflineKeys,...pumpInputKeys,...pumpResultKeys,...researchResultKeys,...softwareResultKeys];
let projectFileInvalid=!projectFilePresented||projectFileConflicts.some(k=>Object.prototype.hasOwnProperty.call(identity,k))||typeof MutationObserver!=='function';
const projectFileIds=['panel','title','root','back','breadcrumb','status','rows'];
let projectFileFlight=null,projectFileShown=null,projectFileRecovery=null;
function projectFileNodes(){
  const nodes=projectFileIds.map(k=>$('project-file-tree-'+k));
  const sidebar=$('project-sidebar'),workspace=$('project-workspace'),aside=document.querySelector('body > aside'),main=document.querySelector('body > main'),stop=$('emergency-stop');
  if(!nodes.every(Boolean)||!sidebar||!workspace||!aside||!main||!stop)return null;
  const n=Object.fromEntries(projectFileIds.map((k,i)=>[k,nodes[i]]));
  return n.panel.parentNode===sidebar&&sidebar.parentNode===aside&&workspace.parentNode===main&&
    [n.title,n.root,n.back,n.breadcrumb,n.status,n.rows].every(x=>x.parentNode===n.panel)?{...n,sidebar,workspace,aside,main,stop}:null
}
const projectFileInitialNodes=projectFileNodes();
function projectFileSameNodes(n){
  return !!n&&!!projectFileInitialNodes&&Object.keys(projectFileInitialNodes).every(k=>n[k]===projectFileInitialNodes[k])
}
function projectFileMarker(){
  const ds=document.documentElement?.dataset;
  if(!projectFilePresented||document.documentElement!==projectFileRoot||ds!==identity||ds.projectFileTreeFixture!=='1'||
      projectFileConflicts.some(k=>Object.prototype.hasOwnProperty.call(ds,k))||selectedOfflineRestricted()||!projectFileSameNodes(projectFileNodes()))projectFileInvalid=true;
  return !projectFileInvalid
}
function projectFileSelection(){
  if(!projectFileMarker()||document.hidden||offlineDemoActive()||!projectMode||!token||pairingInvalid||
    !projectDraftStop()||projectMutationBusy()||projectMutationUncertain()||projectDraftBlocksOther()||
    projectAppendConflict||projectCreateLockWarning||projectDraftUnavailable)return null;
  const n=projectFileNodes(),h=projectHistory,row=projectChats.get(projectConversation);
  if(!n||[n.sidebar,n.aside,n.workspace,n.main].some(x=>x.hidden||x.inert)||
    !projectId(projectSelected)||projectInventory.get(projectSelected)?.root_status!=='VERIFIED'||
    !h||!row||!projectId(projectConversation)||row.project_id!==projectSelected||row.id!==projectConversation||
    h.project!==projectSelected||h.cid!==projectConversation||h.session!==token||h.generation!==projectGeneration||
    h.name!==row.name||h.revision!==row.revision||!Number.isSafeInteger(h.revision)||h.revision<0)return null;
  return h
}
function projectFileMatch(op){
  const n=projectFileNodes();
  return projectFileSelection()===op.history&&n&&!n.panel.hidden&&!n.panel.inert&&
    Object.keys(n).every(k=>n[k]===op.nodes[k])&&op.session===token&&op.generation===projectGeneration&&
    op.project===projectSelected&&op.cid===projectConversation&&op.revision===projectHistory?.revision
}
function projectFileCurrent(op){return projectFileFlight===op&&!op.controller.signal.aborted&&projectFileMatch(op)}
function projectFileClear(){
  projectTextClear();
  if(!projectFilePresented)return;
  const flight=projectFileFlight,shown=projectFileShown,recovery=projectFileRecovery;projectFileFlight=null;projectFileShown=null;projectFileRecovery=null;
  if(flight){clearTimeout(flight.timer);flight.controller.abort()}
  for(const n of [flight?.nodes,shown?.nodes,recovery?.nodes,projectFileInitialNodes,projectFileNodes()]){
    if(!n)continue;
    if(!n.panel.hidden)n.panel.hidden=true;if(!n.panel.inert)n.panel.inert=true;
    if(!n.root.disabled)n.root.disabled=true;if(!n.back.disabled)n.back.disabled=true;if(n.breadcrumb.textContent)n.breadcrumb.textContent='';if(n.status.textContent)n.status.textContent='';if(n.rows.firstChild)n.rows.replaceChildren()
  }
  const panel=$('project-file-tree-panel'),root=$('project-file-tree-root'),back=$('project-file-tree-back');
  if(panel){if(!panel.hidden)panel.hidden=true;if(!panel.inert)panel.inert=true}
  if(root&&!root.disabled)root.disabled=true;if(back&&!back.disabled)back.disabled=true;
  for(const id of ['breadcrumb','status']){const node=$('project-file-tree-'+id);if(node?.textContent)node.textContent=''}
  const rows=$('project-file-tree-rows');if(rows?.firstChild)rows.replaceChildren()
}
function projectFileControls(){
  if(!projectFilePresented)return;
  const h=projectFileSelection(),n=projectFileNodes();
  if(!h||!n){if(projectFileFlight||projectFileShown||projectFileRecovery||n&&!n.panel.hidden)projectFileClear();return}
  if(projectFileFlight&&!projectFileMatch(projectFileFlight)||projectFileShown&&!projectFileMatch(projectFileShown)||
      projectFileRecovery&&!projectFileMatch(projectFileRecovery))projectFileClear();
  if(n.panel.hidden)n.panel.hidden=false;if(n.panel.inert)n.panel.inert=false;
  const busy=!!projectFileFlight,back=busy||!(projectFileShown?.path.length||projectFileRecovery?.parentPath);
  if(n.root.disabled!==busy)n.root.disabled=busy;if(n.back.disabled!==back)n.back.disabled=back;
  projectTextControls()
}
const projectFileDOS=new Set(['CON','PRN','AUX','NUL','CONIN$','CONOUT$',...Array.from({length:10},(_,i)=>'COM'+i),...Array.from({length:10},(_,i)=>'LPT'+i)]);
function projectFileToken(name){
  return typeof name==='string'&&name.length<=100&&name.match(/^[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}$/)?.[0]===name&&
    !name.endsWith('.')&&!projectFileDOS.has(name.split('.')[0].toUpperCase())
}
function projectFilePath(path){
  return Array.isArray(path)&&path.length<=5&&path.every(projectFileToken)&&path.join('/').length<=512
}
function projectFileParse(raw){
  const j=JSON.parse(raw);
  if(!j||typeof j!=='object'||Array.isArray(j)||j.status!=='SYNTHETIC_FILE_METADATA_ONLY'||j.operational_authority!==false||
     !Array.isArray(j.entries)||j.entries.length>128)throw Error('HOLD');
  const rows=[],names=new Set();let last=null;
  for(const row of j.entries){
    if(!row||!projectFileToken(row.name)||!['DIRECTORY','FILE'].includes(row.kind)||typeof row.kind!=='string'||
       !Number.isSafeInteger(row.size)||row.size<0||row.kind==='DIRECTORY'&&row.size!==0||
       names.has(row.name.toLowerCase())||last!==null&&row.name<=last)throw Error('HOLD');
    names.add(row.name.toLowerCase());last=row.name;rows.push({name:row.name,kind:row.kind,size:row.size})
  }
  // Exact compact wire shape/order also rejects duplicate or escaped keys,
  // floats/exponents, -0, whitespace, extra fields and noncanonical strings.
  if(raw!==JSON.stringify({status:'SYNTHETIC_FILE_METADATA_ONLY',operational_authority:false,entries:rows}))throw Error('HOLD');
  return rows
}
async function projectFileWire(r,op){
  if(r.status!==200||!r.ok||r.redirected===true)throw Error('HOLD');
  const length=r.headers?.get('Content-Length');
  if(r.headers?.get('Content-Type')!=='application/json; charset=utf-8'||typeof length!=='string'||
      length.match(/^[1-9][0-9]{0,4}$/)?.[0]!==length||Number(length)>32768||
      r.headers?.get('Content-Disposition')||r.headers?.get('Content-Encoding')||
      !r.body||typeof r.body.getReader!=='function')throw Error('HOLD');
  const reader=r.body.getReader(),dec=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true});
  let raw='',size=0,done=false;
  try{
    while(!done){
      const p=await reader.read();if(!projectFileCurrent(op))throw Error('HOLD');
      done=p.done===true;if(done)break;
      if(!(p.value instanceof Uint8Array)||!p.value.length||size+p.value.byteLength>32768)throw Error('HOLD');
      size+=p.value.byteLength;raw+=dec.decode(p.value,{stream:true})
    }
    raw+=dec.decode();if(size!==Number(length))throw Error('HOLD');
    return projectFileParse(raw)
  }finally{if(!done){try{Promise.resolve(reader.cancel()).catch(()=>{})}catch(_){}}reader.releaseLock()}
}
// NZ561: independent presentation only. All displayed text is literal DATA.
// The page-scoped attempt set stores only selected metadata keys, not content.
const projectTextPresented=projectFilePresented&&identity.projectFileTextPreviewFixture==='1';
let projectTextInvalid=!projectTextPresented||typeof MutationObserver!=='function';
const projectTextIds=['panel','title','name','close','status','body'];
const projectTextAttempts=new Set(),projectTextMaxAttempts=128;
let projectTextFlight=null,projectTextShown=null;
function projectTextNodes(){
  const nodes=projectTextIds.map(k=>$('project-file-text-'+k)),file=projectFileNodes();
  if(!file||!nodes.every(Boolean))return null;
  const n=Object.fromEntries(projectTextIds.map((k,i)=>[k,nodes[i]]));
  return n.panel.parentNode===file.panel&&[n.title,n.name,n.close,n.status,n.body].every(x=>x.parentNode===n.panel)?n:null
}
const projectTextInitialNodes=projectTextNodes();
function projectTextMarker(){
  const n=projectTextNodes(),ds=document.documentElement?.dataset;
  if(!projectTextPresented||!projectFileMarker()||ds!==identity||ds.projectFileTextPreviewFixture!=='1'||
      !n||!projectTextInitialNodes||!projectTextIds.every(k=>n[k]===projectTextInitialNodes[k]))projectTextInvalid=true;
  return !projectTextInvalid
}
function projectTextEligible(row,path){
  return !!row&&row.kind==='FILE'&&projectFileToken(row.name)&&/\.(txt|md)$/.test(row.name)&&
    Number.isSafeInteger(row.size)&&row.size>0&&row.size<=65536&&projectFilePath([...path,row.name])
}
function projectTextKey(dir,row){return JSON.stringify([dir.project,dir.cid,dir.revision,...dir.path,row.name])}
function projectTextDirectoryCurrent(dir){
  return !!dir&&projectTextMarker()&&projectFileShown===dir&&!projectFileFlight&&projectFileMatch(dir)
}
function projectTextEntryCurrent(dir,entry){
  const n=dir.nodes,row=entry.row;
  return dir.textRows?.includes(entry)&&projectTextEligible(row,dir.path)&&
    entry.button.parentNode===entry.li&&entry.li.parentNode===n.rows&&
    ![entry.button,entry.li,entry.size,n.rows].some(x=>x.hidden||x.inert)&&
    entry.button.textContent===row.name&&entry.size.parentNode===entry.li&&entry.size.textContent==='Fișier · '+row.size+' B'
}
function projectTextRowCurrent(dir,entry){
  return projectTextDirectoryCurrent(dir)&&projectTextEntryCurrent(dir,entry)
}
function projectTextMatch(op){
  const n=projectTextNodes();
  return projectTextRowCurrent(op.dir,op.entry)&&n&&projectTextIds.every(k=>n[k]===op.nodes[k])&&
    !projectTextIds.some(k=>n[k].hidden||n[k].inert)&&
    op.key===projectTextKey(op.dir,op.entry.row)&&op.path.join('/')===[...op.dir.path,op.entry.row.name].join('/')
}
function projectTextCurrent(op){return projectTextFlight===op&&!op.controller.signal.aborted&&projectTextMatch(op)}
function projectTextClear(keepPanel=false){
  if(!projectTextPresented)return;
  const flight=projectTextFlight,shown=projectTextShown;projectTextFlight=null;projectTextShown=null;
  if(flight){clearTimeout(flight.timer);flight.controller.abort()}
  for(const n of [flight?.nodes,shown?.nodes,projectTextInitialNodes,projectTextNodes()]){
    if(!n)continue;
    if(n.name.textContent)n.name.textContent='';if(n.status.textContent)n.status.textContent='';if(n.body.textContent)n.body.textContent='';
    if(!keepPanel){if(!n.panel.hidden)n.panel.hidden=true;if(!n.panel.inert)n.panel.inert=true;if(!n.close.disabled)n.close.disabled=true}
  }
  for(const k of ['name','status','body']){const n=$('project-file-text-'+k);if(n?.textContent)n.textContent=''}
  const p=$('project-file-text-panel'),close=$('project-file-text-close');
  if(!keepPanel){if(p){if(!p.hidden)p.hidden=true;if(!p.inert)p.inert=true}if(close&&!close.disabled)close.disabled=true}
}
function projectTextControls(){
  if(!projectTextPresented)return;
  const op=projectTextFlight||projectTextShown;
  if(op&&!projectTextMatch(op))projectTextClear();
  const dir=projectFileShown,eligible=projectTextDirectoryCurrent(dir)&&!projectTextFlight&&projectTextAttempts.size<projectTextMaxAttempts;
  for(const entry of dir?.textRows||[]){
    const disabled=!eligible||!projectTextEntryCurrent(dir,entry)||projectTextAttempts.has(projectTextKey(dir,entry.row));
    if(entry.button.disabled!==disabled)entry.button.disabled=disabled
  }
}
function projectTextParse(raw,row){
  const j=JSON.parse(raw);
  if(!j||typeof j!=='object'||Array.isArray(j)||j.name!==row.name||
      typeof j.size!=='number'||!Number.isSafeInteger(j.size)||j.size!==row.size||
      typeof j.text!=='string'||!j.text.length||j.text.length>row.size||
      j.status!=='SYNTHETIC_FILE_TEXT_ONLY'||j.operational_authority!==false)throw Error('HOLD');
  for(const ch of j.text){
    const c=ch.codePointAt(0);
    if(c===0xfeff||c>=0xd800&&c<=0xdfff||c<32&&c!==9&&c!==10&&c!==13||c>=127&&c<=159)throw Error('HOLD')
  }
  if(new TextEncoder().encode(j.text).byteLength!==row.size||
      raw!==JSON.stringify({name:row.name,size:row.size,text:j.text,status:'SYNTHETIC_FILE_TEXT_ONLY',operational_authority:false}))throw Error('HOLD');
  return j.text
}
async function projectTextWire(r,op){
  if(r.status!==200||r.ok!==true||r.redirected!==false)throw Error('HOLD');
  const length=r.headers?.get('Content-Length');
  if(r.headers?.get('Content-Type')!=='application/json; charset=utf-8'||typeof length!=='string'||
      length.match(/^[1-9][0-9]{0,5}$/)?.[0]!==length||Number(length)>262144||
      r.headers?.get('Content-Disposition')!==null||r.headers?.get('Content-Encoding')!==null||
      !r.body||typeof r.body.getReader!=='function')throw Error('HOLD');
  const reader=r.body.getReader(),dec=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true});
  let raw='',size=0,done=false;
  try{
    while(!done){
      const p=await reader.read();if(!projectTextCurrent(op))throw Error('HOLD');
      if(!p||typeof p.done!=='boolean')throw Error('HOLD');
      done=p.done;if(done){if(p.value!==undefined)throw Error('HOLD');break}
      if(!(p.value instanceof Uint8Array)||!p.value.length||size+p.value.byteLength>Number(length))throw Error('HOLD');
      size+=p.value.byteLength;raw+=dec.decode(p.value,{stream:true})
    }
    raw+=dec.decode();if(size!==Number(length)||!projectTextCurrent(op))throw Error('HOLD');
    return projectTextParse(raw,op.entry.row)
  }finally{if(!done){try{Promise.resolve(reader.cancel()).catch(()=>{})}catch(_){}}reader.releaseLock()}
}
async function projectTextClick(dir,entry){
  const n=projectTextNodes();
  if(!n||!projectTextRowCurrent(dir,entry)||entry.button.disabled||projectTextFlight)return;
  const key=projectTextKey(dir,entry.row);
  if(projectTextAttempts.has(key)||projectTextAttempts.size>=projectTextMaxAttempts)return;
  projectTextClear(true);
  if(!projectTextRowCurrent(dir,entry)){projectTextClear();return}
  const path=Object.freeze([...dir.path,entry.row.name]);
  const op={dir,entry,nodes:n,key,path,controller:new AbortController()};
  projectTextAttempts.add(key); // before fetch; abort/denial/loss never permits retry
  projectTextFlight=op;projectTextShown=op;
  n.name.textContent=entry.row.name+' · '+entry.row.size+' B';n.body.textContent='';
  n.status.textContent='Se solicită previzualizarea…';n.panel.hidden=false;n.panel.inert=false;n.close.disabled=false;
  projectTextControls();
  if(!projectTextCurrent(op)){projectTextClear();return}
  const neutral=()=>{n.body.textContent='';n.status.textContent='HOLD · previzualizare indisponibilă sau neconfirmată.'};
  op.timer=setTimeout(()=>{
    if(projectTextCurrent(op)){neutral();projectTextFlight=null;op.controller.abort();projectTextControls()}
    else if(projectTextFlight===op)projectTextClear()
  },10000);
  try{
    if(!projectTextCurrent(op))return;
    const url='/api/projects/'+dir.project+'/conversations/'+dir.cid+'/file-text/'+dir.revision+'/'+path.join('/');
    const r=await fetch(url,{method:'GET',signal:op.controller.signal,cache:'no-store',redirect:'error',credentials:'omit',
      headers:{'X-Studio-Token':dir.session}});
    if(!projectTextCurrent(op))return;
    const value=await projectTextWire(r,op);if(!projectTextCurrent(op))return;
    n.body.textContent=value;n.status.textContent='Text literal · fixture sintetic · fără autoritate.'
  }catch(_){if(projectTextCurrent(op))neutral()}
  finally{
    if(projectTextFlight===op){
      if(!projectTextCurrent(op))projectTextClear();
      else{clearTimeout(op.timer);projectTextFlight=null;projectTextControls()}
    }
  }
}
if(projectTextInitialNodes){
  const n=projectTextInitialNodes;
  n.close.onclick=()=>{if(projectTextNodes()?.close===n.close&&!n.close.disabled){projectTextClear();projectTextControls()}}
}
if(projectTextPresented&&typeof MutationObserver==='function'){
  const attrs=['data-project-file-text-preview-fixture','data-project-file-tree-fixture',
    ...projectFileConflicts.map(k=>'data-'+k.replace(/[A-Z]/g,m=>'-'+m.toLowerCase()))];
  const contains=(ancestor,node)=>{for(let p=node;p;p=p.parentNode)if(p===ancestor)return true;return false};
  new MutationObserver(records=>{
    const fixed=projectTextInitialNodes?Object.values(projectTextInitialNodes):[];
    if(records.some(r=>r.target===projectFileRoot&&attrs.includes(r.attributeName)||
      Array.from(r.removedNodes||[]).some(n=>fixed.some(w=>contains(n,w)))))projectTextInvalid=true;
    const op=projectTextFlight||projectTextShown;
    if(op){
      const n=op.nodes,file=op.dir.nodes,entry=op.entry;
      // Own reveal removes hidden/inert; an insertion (even transient),
      // ancestor visibility change or detached selected row cancels.
      const drift=records.some(r=>
        Array.from(r.removedNodes||[]).some(x=>[entry.li,entry.button,entry.size].some(w=>contains(x,w)))||
        (['hidden','inert'].includes(r.attributeName)&&
         ([file.panel,file.sidebar,file.aside,file.workspace,file.main,file.rows,entry.li,entry.button,entry.size,n.title,n.name,n.close,n.status,n.body].includes(r.target)||
          r.target===n.panel&&(r.oldValue===null||n.panel.hidden||n.panel.inert)))||
        r.attributeName==='disabled'&&r.target===file.stop);
      if(!projectTextMarker()||drift||!projectTextMatch(op))projectTextClear()
    }
    projectTextControls()
  }).observe(document,{subtree:true,childList:true,attributes:true,attributeOldValue:true,attributeFilter:[...attrs,'hidden','inert','disabled']})
}

function projectFileRender(op,rows){
  const n=op.nodes;op.textRows=[];
  n.breadcrumb.textContent=op.path.length?'Rădăcină / '+op.path.join(' / '):'Rădăcină';
  for(const row of rows){
    const li=el('li');
    if(row.kind==='DIRECTORY'){
      const button=el('button',row.name,'quiet');button.type='button';
      button.setAttribute('aria-label','Deschide directorul '+row.name);
      const next=[...op.path,row.name];button.disabled=!projectFilePath(next);
      button.onclick=()=>{if(projectFileShown===op&&projectFileMatch(op)&&!button.disabled&&button.parentNode===li&&li.parentNode===n.rows&&!projectFileFlight)return projectFileLoad(next)};
      li.append(button,el('small','Director'))
    }else if(projectTextMarker()&&projectTextEligible(row,op.path)){
      const button=el('button',row.name,'quiet'),size=el('small','Fișier · '+row.size+' B');
      button.type='button';button.setAttribute('aria-label','Solicită previzualizare pentru '+row.name);button.setAttribute('title','Previzualizare la cerere · aprobare separată');
      const entry=Object.freeze({row:Object.freeze(row),li,button,size});
      op.textRows.push(entry);button.disabled=projectTextAttempts.size>=projectTextMaxAttempts||projectTextAttempts.has(projectTextKey(op,row));
      button.onclick=()=>projectTextClick(op,entry);li.append(button,size)
    }else li.append(el('span',row.name),el('small','Fișier · '+row.size+' B'));
    n.rows.append(li)
  }
  Object.freeze(op.textRows);
  n.status.textContent=rows.length?(projectTextMarker()?'Metadate sintetice · previzualizare la cerere, aprobare separată.':'Metadate sintetice · fără acces la conținut.'):'Director gol.';
  projectFileShown=op
}
async function projectFileLoad(path){
  const h=projectFileSelection(),n=projectFileNodes();
  if(!h||!n||n.panel.hidden||n.panel.inert){projectFileClear();return}
  if(projectFileFlight||!projectFilePath(path))return;
  // Recovery retains only a known parent path for a fresh manual read, never
  // previous rows, breadcrumb or literal content. It is not a displayed result.
  const from=projectFileShown||projectFileRecovery;
  const known=from&&projectFileMatch(from)&&(path.length===from.path.length+1&&from.path.every((part,i)=>path[i]===part)||
    path.length===from.path.length-1&&path.every((part,i)=>from.path[i]===part));
  const parentPath=known&&path.length?Object.freeze(path.slice(0,-1)):null;
  projectTextClear();
  projectFileShown=null;projectFileRecovery=null;n.rows.replaceChildren();n.breadcrumb.textContent='';n.status.textContent='Se încarcă metadatele…';
  const op={history:h,nodes:n,path:[...path],parentPath,project:h.project,cid:h.cid,revision:h.revision,session:token,
    generation:projectGeneration,controller:new AbortController()};
  projectFileFlight=op;n.root.disabled=true;n.back.disabled=true;
  const neutral=()=>{
    n.rows.replaceChildren();n.breadcrumb.textContent='';
    projectFileRecovery=op.parentPath?Object.freeze({history:op.history,nodes:op.nodes,path:Object.freeze([...op.path]),
      parentPath:op.parentPath,project:op.project,cid:op.cid,revision:op.revision,session:op.session,generation:op.generation}):null;
    n.status.textContent='HOLD · director indisponibil sau neconfirmat.'+(projectFileRecovery?' Poți reveni explicit la directorul părinte.':'')
  };
  op.timer=setTimeout(()=>{
    if(projectFileCurrent(op)){neutral();projectFileFlight=null;op.controller.abort();projectFileControls()}
    else if(projectFileFlight===op)projectFileClear()
  },10000);
  try{
    const url='/api/projects/'+op.project+'/conversations/'+op.cid+'/file-tree/'+op.revision+(op.path.length?'/'+op.path.join('/'):'');
    const r=await fetch(url,{method:'GET',signal:op.controller.signal,cache:'no-store',redirect:'error',credentials:'omit',
      headers:{'X-Studio-Token':op.session}});
    if(!projectFileCurrent(op))return;
    const rows=await projectFileWire(r,op);if(!projectFileCurrent(op))return;
    projectFileRender(op,rows)
  }catch(_){if(projectFileCurrent(op))neutral()}
  finally{
    if(projectFileFlight===op){
      if(!projectFileCurrent(op))projectFileClear();
      else{clearTimeout(op.timer);projectFileFlight=null;projectFileControls()}
    }
  }
}
if(projectFileInitialNodes){
  const n=projectFileInitialNodes;
  n.root.onclick=()=>{if(projectFileSameNodes(projectFileNodes())&&!n.root.disabled)return projectFileLoad([])};
  n.back.onclick=()=>{
    const shown=projectFileShown,recovery=projectFileRecovery;if(n.back.disabled)return;
    if(shown&&shown.path.length&&projectFileMatch(shown))return projectFileLoad(shown.path.slice(0,-1));
    if(recovery?.parentPath&&projectFileMatch(recovery))return projectFileLoad(recovery.parentPath)
  }
}
if(projectFilePresented&&typeof MutationObserver==='function'){
  const attrs=['data-project-file-tree-fixture',...projectFileConflicts.map(k=>'data-'+k.replace(/[A-Z]/g,m=>'-'+m.toLowerCase()))];
  new MutationObserver(records=>{
    const fixed=projectFileInitialNodes?Object.values(projectFileInitialNodes):[];
    if(records.some(r=>r.target===projectFileRoot&&attrs.includes(r.attributeName)||
      Array.from(r.removedNodes||[]).some(n=>fixed.some(w=>{for(let p=w;p;p=p.parentNode)if(p===n)return true;return false}))))projectFileInvalid=true;
    const op=projectFileFlight||projectFileShown||projectFileRecovery,n=projectFileInitialNodes;
    const visibilityDrift=op&&n&&records.some(r=>
      (['hidden','inert'].includes(r.attributeName)&&[n.panel,n.sidebar,n.aside,n.workspace,n.main].includes(r.target))||
      (r.attributeName==='disabled'&&r.target===n.stop));
    if(!projectFileMarker()||visibilityDrift||op&&!projectFileMatch(op))projectFileClear()
  }).observe(document,{subtree:true,childList:true,attributes:true,attributeFilter:[...attrs,'hidden','inert','disabled']})
}
if(projectFilePresented)document.addEventListener?.('visibilitychange',()=>{if(document.hidden)projectFileClear();else projectFileControls()});


// NZ488: fixed DATA_ONLY checklist, explicit loaded saved draft; not admission.
const projectGoalPresented=identity.projectGoalPreflightFixture==='1';
let projectGoalMarkerInvalid=false,projectGoalFlight=null,projectGoalShown=null,projectGoalLoaded=null;
const projectGoalTemplates={"software":{"version":"project_goal_preflight_v1","status":"DATA_ONLY","category":"SOFTWARE","operational_authority":false,"actual_budget":"UNKNOWN","semantic_assessment":"NOT_PERFORMED","prerequisite_status":"UNCONFIRMED_TYPES_ONLY","checklist":["Define exact inputs, expected outputs, failure cases and acceptance tests before implementation.","Prepare the smallest implementation and self-authored tests; isolated lab only after separate qualification and approval.","Compare independent test outcomes with expected results; document version, usage and limitations before finalizing."],"deliverable_types":["SOURCE_CHANGE","ACCEPTANCE_TESTS","TEST_LOG","USAGE_AND_LIMITS"],"evidence_types":["EXPECTED_ORACLES","ACTUAL_TEST_RESULTS","ARTIFACT_INTEGRITY","INDEPENDENT_REVIEW"],"missing_prerequisite_types":["AUTHORIZED_SOURCE_SCOPE","EXPLICIT_ACCEPTANCE_CRITERIA","QUALIFIED_ISOLATED_LAB","SEPARATE_EXECUTION_APPROVAL","CONFIRMED_BUDGET"],"capability_concepts":["lab","inspect","review","finish","stop"]},"engineering":{"version":"project_goal_preflight_v1","status":"DATA_ONLY","category":"ENGINEERING","operational_authority":false,"actual_budget":"UNKNOWN","semantic_assessment":"NOT_PERFORMED","prerequisite_status":"UNCONFIRMED_TYPES_ONLY","checklist":["Specify units, input ranges, assumptions, analytical reference and tolerance; separate assumptions from measured data.","Prepare a bounded calculation; choose ISA or an approved simulation template only when applicable and separately authorized.","Independently compare calculated values with the reference; prepare tables/graphs, report deviations and model limitations."],"deliverable_types":["PARAMETERS_WITH_UNITS","CALCULATION_OR_SIMULATION_RESULTS","TABLE_OR_GRAPH","ENGINEERING_REPORT"],"evidence_types":["ANALYTICAL_REFERENCE","INPUT_ASSUMPTIONS","NUMERIC_DELTAS_AND_TOLERANCES","ARTIFACT_INTEGRITY"],"missing_prerequisite_types":["UNIT_AND_RANGE_DEFINITION","REFERENCE_AND_TOLERANCE","QUALIFIED_TEMPLATE_IF_REQUIRED","SEPARATE_EXECUTION_APPROVAL","CONFIRMED_BUDGET"],"capability_concepts":["calculate","isa","simulate","inspect","review","finish","stop"]},"research":{"version":"project_goal_preflight_v1","status":"DATA_ONLY","category":"RESEARCH","operational_authority":false,"actual_budget":"UNKNOWN","semantic_assessment":"NOT_PERFORMED","prerequisite_status":"UNCONFIRMED_TYPES_ONLY","checklist":["Define the research question, inclusion criteria and source types; obtain separate consent for any public query.","Record bibliographic metadata, publisher/DOI identity and source provenance; distinguish metadata from accessed full text.","Compare agreement, contradictions and limitations; prepare citations and report only evidence-supported claims."],"deliverable_types":["RESEARCH_QUESTION_AND_CRITERIA","SOURCE_CATALOGUE","EVIDENCE_COMPARISON","CITATION_REPORT"],"evidence_types":["SOURCE_IDENTITY","METADATA_VERSUS_FULL_TEXT_STATUS","CONTRADICTIONS_AND_LIMITATIONS","CITATION_TRACE"],"missing_prerequisite_types":["INCLUSION_CRITERIA","APPROVED_PUBLIC_QUERY_IF_NEEDED","FULL_TEXT_ACCESS_IF_NEEDED","SEPARATE_EXECUTION_APPROVAL","CONFIRMED_BUDGET"],"capability_concepts":["research","inspect","review","finish","stop"]}};
const projectGoalIds=['panel','title','category','check','status','values'];
function projectGoalNodes(){
  const nodes=projectGoalIds.map(k=>$('project-goal-'+k)),workspace=$('project-workspace');
  if(!workspace||!nodes.every(Boolean))return null;
  const n=Object.fromEntries(projectGoalIds.map((k,i)=>[k,nodes[i]]));
  return n.panel.parentNode===workspace&&[n.title,n.category,n.check,n.status,n.values].every(x=>x.parentNode===n.panel)?n:null
}
function projectGoalMarker(){
  const ds=document.documentElement?.dataset;
  if(!projectGoalPresented||ds!==identity||ds.projectGoalPreflightFixture!=='1'||ds.projectDraftFixture!=='1'||
      Object.prototype.hasOwnProperty.call(ds,'budgetPreviewFixture')||
      Object.prototype.hasOwnProperty.call(ds,'budgetPreviewKind')||offlineDemoActive())projectGoalMarkerInvalid=true;
  return !projectGoalMarkerInvalid
}
function projectGoalSelection(){
  if(!projectGoalMarker()||document.hidden||!projectMode||!token||pairingInvalid||!projectDraftStop()||
      projectMutationBusy()||projectMutationUncertain()||projectDraftBlocksOther()||projectAppendConflict||
      projectDraftUnavailable||projectCreateLockWarning)return null;
  const main=document.querySelector('body > main'),workspace=$('project-workspace'),n=projectDraftNodes(),
    h=projectDraftSelection(),l=projectDraftLoaded,row=projectChats.get(projectConversation);
  if(!main||main.hidden||main.inert||!workspace||workspace.hidden||workspace.inert||!n||
      n.panel.parentNode!==workspace||n.text.parentNode!==n.panel||n.panel.hidden||n.panel.inert||
      !h||!row||row.id!==projectConversation||row.project_id!==projectSelected||!projectId(h.project)||!projectId(h.cid)||
      !l||l!==projectGoalLoaded||l.history!==h||l.field!==n.text||l.text!==n.text.value||
      !projectBytes(l.text,16384)||!l.text.trim()||[...l.text].length>5000)return null;
  return l
}
function projectGoalMatch(op){
  const n=projectGoalNodes();
  return projectGoalSelection()===op.loaded&&op.history===projectHistory&&op.session===token&&
    op.generation===projectGeneration&&op.project===projectSelected&&op.cid===projectConversation&&
    op.revision===projectHistory?.revision&&n&&n.category.value===op.category&&
    !n.panel.hidden&&!n.panel.inert&&projectGoalIds.every(k=>n[k]===op.nodes[k])
}
function projectGoalCurrent(op){
  return projectGoalFlight===op&&!op.controller.signal.aborted&&projectGoalMatch(op)
}
function projectGoalClear(reset=true){
  const flight=projectGoalFlight,shown=projectGoalShown;
  projectGoalFlight=null;projectGoalShown=null;
  if(flight){clearTimeout(flight.timer);flight.controller.abort()}
  for(const n of [flight?.nodes,shown?.nodes,projectGoalNodes()]){
    if(!n)continue;
    n.status.textContent='';n.values.replaceChildren();n.check.disabled=true;
    if(reset){n.category.value='';n.category.disabled=true;n.panel.hidden=true;n.panel.inert=true}
  }
  const panel=$('project-goal-panel'),category=$('project-goal-category'),check=$('project-goal-check');
  if(reset){if(panel){panel.hidden=true;panel.inert=true}if(category){category.value='';category.disabled=true}}
  if(check)check.disabled=true;
  projectText('project-goal-status','');projectEmpty('project-goal-values')
}
function projectGoalControls(){
  const l=projectGoalSelection(),n=projectGoalNodes();
  if(!l||!n){projectGoalClear();return}
  if(projectGoalFlight&&!projectGoalMatch(projectGoalFlight)||projectGoalShown&&!projectGoalMatch(projectGoalShown))projectGoalClear();
  n.panel.hidden=false;n.panel.inert=false;n.category.disabled=false;
  n.check.disabled=!!projectGoalFlight||!Object.prototype.hasOwnProperty.call(projectGoalTemplates,n.category.value)
}
async function projectGoalWire(r,op){
  if(r.status!==200||!r.ok)throw Error('HOLD');
  const media=r.headers?.get('Content-Type'),length=r.headers?.get('Content-Length');
  if(media!=='application/json; charset=utf-8'||typeof length!=='string'||!/^[1-9][0-9]{0,3}$/.test(length)||
      Number(length)>4096||!r.body||typeof r.body.getReader!=='function')throw Error('HOLD');
  const reader=r.body.getReader(),dec=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true});
  let raw='',size=0,done=false;
  try{
    while(!done){
      const p=await reader.read();if(!projectGoalCurrent(op))throw Error('HOLD');
      done=p.done===true;if(done)break;
      if(!(p.value instanceof Uint8Array)||!p.value.length||size+p.value.byteLength>4096)throw Error('HOLD');
      size+=p.value.byteLength;raw+=dec.decode(p.value,{stream:true})
    }
    raw+=dec.decode();
    // NZ487 emits exact compact ASCII in stable dataclass field order.
    // Equality with the complete typed canonical template rejects duplicate
    // keys, extra/missing fields, alternate types, and every nonfixed value.
    if(size!==Number(length)||raw!==JSON.stringify(projectGoalTemplates[op.category]))throw Error('HOLD');
    return projectGoalTemplates[op.category]
  }finally{
    if(!done){try{Promise.resolve(reader.cancel()).catch(()=>{})}catch(_){}}
    reader.releaseLock()
  }
}
async function projectGoalClick(){
  const l=projectGoalSelection(),n=projectGoalNodes();
  if(!l||!n){projectGoalClear();return}
  const category=n.category.value;
  if(projectGoalFlight||n.check.disabled||!Object.prototype.hasOwnProperty.call(projectGoalTemplates,category))return;
  projectGoalClear(false);n.status.textContent='Se verifică obiectivul…';
  const h=l.history,op={loaded:l,history:h,project:h.project,cid:h.cid,revision:h.revision,session:token,
    generation:projectGeneration,category,nodes:n,controller:new AbortController()};
  projectGoalFlight=op;n.check.disabled=true;
  const neutral=()=>{n.values.replaceChildren();n.status.textContent='HOLD · obiectiv neconfirmat; fără checklist disponibil.';projectGoalShown=op};
  op.timer=setTimeout(()=>{
    if(projectGoalCurrent(op)){neutral();projectGoalFlight=null;op.controller.abort();projectGoalControls()}
    else if(projectGoalFlight===op)projectGoalClear()
  },10000);
  try{
    const r=await fetch('/api/projects/'+op.project+'/conversations/'+op.cid+'/goal-preflight/'+op.category,
      {method:'GET',cache:'no-store',redirect:'error',headers:{'X-Studio-Token':op.session},signal:op.controller.signal});
    if(!projectGoalCurrent(op))return;
    const v=await projectGoalWire(r,op);if(!projectGoalCurrent(op))return;
    n.status.textContent='DATA_ONLY · checklist fix, fără autorizare · Buget real: UNKNOWN · Nu este plan Director.';
    for(const [label,items] of [['Checklist',v.checklist],['Tipuri de livrabile',v.deliverable_types],
      ['Tipuri de dovezi',v.evidence_types],['Tipuri de prerechizite neconfirmate',v.missing_prerequisite_types],
      ['Concepte de capabilități (nu execuție)',v.capability_concepts]]){
      const section=el('section'),list=el('ul');
      for(const item of items)list.append(el('li',item));
      section.append(el('h4',label),list);n.values.append(section)
    }
    projectGoalShown=op
  }catch(_){if(projectGoalCurrent(op))neutral()}
  finally{
    if(projectGoalFlight===op){
      if(!projectGoalCurrent(op))projectGoalClear();
      else{clearTimeout(op.timer);projectGoalFlight=null;projectGoalControls()}
    }
  }
}
if($('project-goal-category'))$('project-goal-category').onchange=()=>{projectHandoffClear();projectHandoffControls();projectGoalClear(false);projectGoalControls()};
if($('project-goal-check'))$('project-goal-check').onclick=projectGoalClick;
if(projectGoalPresented&&typeof MutationObserver==='function'){
  new MutationObserver(records=>{
    if(records.some(r=>r.target===document.documentElement&&r.attributeName&&r.attributeName.startsWith('data-')))projectGoalMarkerInvalid=true;
    const op=projectGoalFlight||projectGoalShown,panel=$('project-goal-panel');
    if(op&&!projectGoalMatch(op)||panel&&!panel.hidden&&!projectGoalSelection())projectGoalClear()
  }).observe(document.documentElement,{subtree:true,childList:true,attributes:true,
    attributeFilter:['data-project-goal-preflight-fixture','data-project-draft-fixture','data-budget-preview-fixture',
      'data-budget-preview-kind','data-offline-demo','hidden','inert']})
}
document.addEventListener?.('visibilitychange',()=>{if(document.hidden)projectGoalClear();else projectGoalControls()});

// NZ493: explicit preparation and manual historic receipt. The marker is
// presentation only; all authority and STOP checks remain on the host.
const projectHandoffPresented=identity.projectMissionHandoffFixture==='1';
let projectHandoffMarkerInvalid=false,projectHandoffFlight=null,projectHandoffShown=null,projectHandoffView=null;
let projectHandoffAttempted=false,projectHandoffUncertain=false;
const projectHandoffDemo='DEMO offline: calculează densitatea ISA la 0, 1000 și 2000 m; demonstrează recuperarea după o operație numerică invalidă. Nu sunt date măsurate.';
const projectHandoffIds=['panel','title','handle','confirm','prepare','mid','verify','status','values'];
function projectHandoffNodes(){
  const nodes=projectHandoffIds.map(k=>$('project-handoff-'+k)),workspace=$('project-workspace');
  if(!workspace||!nodes.every(Boolean))return null;
  const n=Object.fromEntries(projectHandoffIds.map((k,i)=>[k,nodes[i]]));
  return n.panel.parentNode===workspace&&n.panel.isConnected===true&&
    nodes.slice(1).every(x=>{for(let p=x;p;p=p.parentNode)if(p===n.panel)return true;return false})?n:null
}
function projectHandoffMarker(){
  const ds=document.documentElement?.dataset;
  if(!projectHandoffPresented||ds!==identity||ds.projectMissionHandoffFixture!=='1'||ds.projectDraftFixture!=='1'||
      Object.prototype.hasOwnProperty.call(ds,'budgetPreviewFixture')||
      Object.prototype.hasOwnProperty.call(ds,'budgetPreviewKind')||offlineDemoActive())projectHandoffMarkerInvalid=true;
  return !projectHandoffMarkerInvalid
}
function projectHandoffOtherBusy(){return !!(projectCreateFlight||projectAppendFlight||projectDraftFlight||projectRegisterFlow||projectRegisterFlight)}
function projectHandoffOtherHold(){return !!(projectCreateUncertain||projectAppendUncertain||projectDraftUncertain||projectRegisterUncertain||
    projectAppendConflict||projectDraftConflict||projectCreateLockWarning||projectDraftDirty())}
function projectHandoffContext(){
  if(!projectHandoffMarker()||document.hidden||!projectMode||!token||pairingInvalid||!projectDraftStop())return null;
  const n=projectHandoffNodes(),main=document.querySelector('body > main'),workspace=$('project-workspace'),h=projectDraftSelection();
  if(!n||!main||main.hidden||main.inert||!workspace||workspace.hidden||workspace.inert||!h||
      !projectId(h.project)||!projectId(h.cid))return null;
  return {nodes:n,history:h}
}
function projectHandoffLoad(h){
  const n=projectDraftNodes(),l=projectDraftLoaded;
  return n&&l&&l===projectGoalLoaded&&l.history===h&&l.field===n.text&&n.text.value===l.text&&
    l.text===projectHandoffDemo&&!n.panel.hidden&&!n.panel.inert&&!projectDraftUnavailable?l:null
}
function projectHandoffMatch(op){
  const c=projectHandoffContext(),n=c?.nodes;
  return !!n&&c.history===op.history&&token===op.session&&projectGeneration===op.generation&&
    projectSelected===op.project&&projectConversation===op.cid&&projectHistory?.revision===op.revision&&
    projectHandoffIds.every(k=>n[k]===op.nodes[k])&&!n.panel.hidden&&!n.panel.inert&&!projectHandoffOtherBusy()&&
    !projectHandoffOtherHold()&&(op.write?projectHandoffLoad(op.history)===op.loaded:n.mid.value===op.mid)
}
function projectHandoffCurrent(op){
  return projectHandoffFlight===op&&!op.controller.signal.aborted&&projectHandoffMatch(op)
}
function projectHandoffClear(){
  if(!projectHandoffPresented)return;
  const flight=projectHandoffFlight,shown=projectHandoffShown,view=projectHandoffView;
  projectHandoffFlight=null;projectHandoffShown=null;projectHandoffView=null;
  if(flight){if(flight.sent)projectHandoffUncertain=true;clearTimeout(flight.timer);flight.controller.abort();flight.fingerprint=''}
  for(const n of [flight?.nodes,shown?.nodes,view?.nodes,projectHandoffNodes()]){
    if(!n)continue;
    n.handle.value='';n.confirm.checked=false;n.mid.value='';n.status.textContent='';n.values.replaceChildren();
    n.handle.disabled=n.confirm.disabled=n.prepare.disabled=n.mid.disabled=n.verify.disabled=true;
    n.panel.hidden=true;n.panel.inert=true
  }
  // Also clear detached/incomplete current nodes when full DOM no longer matches.
  for(const key of ['handle','mid']){const n=$('project-handoff-'+key);if(n){n.value='';n.disabled=true}}
  const confirm=$('project-handoff-confirm');if(confirm){confirm.checked=false;confirm.disabled=true}
  const panel=$('project-handoff-panel');if(panel){panel.hidden=true;panel.inert=true}
  for(const key of ['prepare','verify']){const n=$('project-handoff-'+key);if(n)n.disabled=true}
  projectText('project-handoff-status','');projectEmpty('project-handoff-values')
}
function projectHandoffWarning(){
  const n=$('project-handoff-warning');if(!n)return;
  const message=projectHandoffUncertain?'UNCERTAIN · pregătirea nu este confirmată. Verifică manual misiunea inițială; nu retrimite, nici după reîncărcare.':
    projectHandoffAttempted?'O încercare de pregătire a fost efectuată. Nu repeta; numai verificare manuală.':
    projectHandoffPresented&&projectMode&&!projectDraftStop()?'HOLD · starea STOP nu este confirmată; pregătirea și verificarea rămân blocate.':'';
  n.textContent=message;n.hidden=!message||!projectMode
}
function projectHandoffControls(){
  if(!projectHandoffPresented)return;
  const c=projectHandoffContext();
  if(!c){projectHandoffClear();projectHandoffWarning();return}
  if(projectHandoffFlight&&!projectHandoffMatch(projectHandoffFlight)||projectHandoffShown&&!projectHandoffMatch(projectHandoffShown))projectHandoffClear();
  if(projectHandoffView&&(projectHandoffView.history!==c.history||projectHandoffIds.some(k=>projectHandoffView.nodes[k]!==c.nodes[k])))projectHandoffClear();
  projectHandoffView=c;
  const n=c.nodes,loaded=projectHandoffLoad(c.history),busy=!!projectHandoffFlight||projectHandoffOtherBusy(),hold=projectHandoffOtherHold();
  n.panel.hidden=false;n.panel.inert=false;
  const canPrepare=!!loaded&&!busy&&!hold&&!projectHandoffAttempted&&!projectHandoffUncertain;
  if(!canPrepare){n.handle.value='';n.confirm.checked=false}
  n.handle.disabled=!canPrepare;n.confirm.disabled=!canPrepare||!projectId(n.handle.value);
  n.prepare.disabled=!canPrepare||!projectId(n.handle.value)||n.confirm.checked!==true;
  n.mid.disabled=busy||hold;n.verify.disabled=n.mid.disabled||!projectId(n.mid.value);
  projectHandoffWarning()
}
async function projectHandoffHash(value){
  // Transient one-way equality check only to prevent even a malformed
  // receipt from echoing the entered handle as an ID. No persisted secret.
  const hash=await globalThis.crypto.subtle.digest('SHA-256',new TextEncoder().encode(value));
  return Array.from(new Uint8Array(hash),v=>v.toString(16).padStart(2,'0')).join('')
}
async function projectHandoffWire(r,op){
  if(r.status!==200||!r.ok)throw Error('HOLD');
  const media=r.headers?.get('Content-Type'),length=r.headers?.get('Content-Length');
  if(media!=='application/json; charset=utf-8'||typeof length!=='string'||!/^[1-9][0-9]{0,3}$/.test(length)||
    Number(length)>4096||!r.body||typeof r.body.getReader!=='function')throw Error('HOLD');
  const reader=r.body.getReader(),dec=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true});
  let raw='',size=0,done=false;
  try{
    while(!done){
      const p=await reader.read();if(!projectHandoffCurrent(op))throw Error('HOLD');
      done=p.done===true;if(done)break;
      if(!(p.value instanceof Uint8Array)||!p.value.length||size+p.value.byteLength>4096)throw Error('HOLD');
      size+=p.value.byteLength;raw+=dec.decode(p.value,{stream:true})
    }
    raw+=dec.decode();
    if(size!==Number(length))throw Error('HOLD');
    const v=JSON.parse(raw);
    if(!v||!projectId(v.mission_id)||!Number.isSafeInteger(v.saved_revision)||v.saved_revision<0||
       (op.write?v.saved_revision!==op.revision:v.mission_id!==op.mid||v.saved_revision>op.revision))throw Error('HOLD');
    const exact={status:'READY',execution:'HOLD_NOT_STARTED',operational_authority:false,
      mission_id:v.mission_id,project_id:op.project,conversation_id:op.cid,saved_revision:v.saved_revision,
      mode:'demo',used:{steps:0,local:0,cloud:0,tool:0}};
    if(raw!==JSON.stringify(exact))throw Error('HOLD');
    if(op.write&&await projectHandoffHash(v.mission_id)===op.fingerprint)throw Error('HOLD');
    return exact
  }finally{
    if(!done){try{Promise.resolve(reader.cancel()).catch(()=>{})}catch(_){}}
    reader.releaseLock()
  }
}
async function projectHandoffClick(write){
  const c=projectHandoffContext();if(!c){projectHandoffClear();projectHandoffWarning();return}
  const n=c.nodes,h=c.history,l=projectHandoffLoad(h);
  if(projectHandoffFlight||projectHandoffOtherBusy()||projectHandoffOtherHold())return;
  if(write&&(!l||projectHandoffAttempted||projectHandoffUncertain||n.prepare.disabled||!projectId(n.handle.value)||n.confirm.checked!==true))return;
  if(!write&&(n.verify.disabled||!projectId(n.mid.value)))return;
  let handle=write?n.handle.value:'',mid=write?'':n.mid.value;
  projectHandoffClear();
  n.panel.hidden=false;n.panel.inert=false;n.mid.value=mid;
  const op={write,history:h,project:h.project,cid:h.cid,revision:h.revision,session:token,
    generation:projectGeneration,loaded:l,mid,nodes:n,controller:new AbortController(),sent:false,fingerprint:''};
  projectHandoffFlight=op;n.status.textContent=write?'Se pregătește misiunea…':'Se verifică receipt-ul…';
  projectCreateControls();
  op.timer=setTimeout(()=>{
    if(projectHandoffFlight!==op)return;
    projectHandoffClear();projectCreateControls()
  },10000);
  try{
    if(write){
      op.fingerprint=await projectHandoffHash(handle);
      if(!projectHandoffCurrent(op))return;
    }
    const path='/api/projects/'+op.project+'/conversations/'+op.cid+'/mission-preparation'+(write?'':'/'+op.mid);
    const opts={method:write?'POST':'GET',cache:'no-store',redirect:'error',headers:{'X-Studio-Token':op.session},signal:op.controller.signal};
    if(write){
      opts.headers['Content-Type']='application/json';opts.body=JSON.stringify({consent_handle:handle});handle='';
      // Sticky denial before dispatch. Every nonpositive/lost/malformed
      // response after this point is uncertain, even a 4xx.
      projectHandoffAttempted=true;projectHandoffUncertain=true;op.sent=true
    }
    const pending=fetch(path,opts);
    if(write){delete opts.body;projectHandoffWarning()}
    const r=await pending;
    if(!projectHandoffCurrent(op))return;
    const v=await projectHandoffWire(r,op);if(!projectHandoffCurrent(op))return;
    if(write){op.sent=false;projectHandoffUncertain=false}
    n.status.textContent=(write?'Pregătire confirmată':'Receipt istoric · nu reprezintă o pregătire nouă')+' · READY / HOLD_NOT_STARTED · fără autoritate operațională.';
    n.values.append(el('div','ID misiune: '+v.mission_id),el('div','Revizie salvată: '+v.saved_revision),
      el('div','Utilizare: pași 0 · local 0 · cloud 0 · instrumente 0'));
    if(write){n.mid.value=v.mission_id;op.mid=v.mission_id}
    projectHandoffShown=op
  }catch(_){
    if(projectHandoffCurrent(op)){
      n.values.replaceChildren();n.status.textContent=write&&op.sent?'UNCERTAIN · nu retrimite.':'HOLD · receipt indisponibil.';
      projectHandoffShown=op
    }
  }finally{
    handle='';op.fingerprint='';
    if(projectHandoffFlight===op){
      if(!projectHandoffCurrent(op))projectHandoffClear();
      else{clearTimeout(op.timer);projectHandoffFlight=null}
      projectCreateControls()
    }
  }
}
if($('project-handoff-handle'))$('project-handoff-handle').oninput=()=>{const n=projectHandoffNodes();if(n)n.confirm.checked=false;projectHandoffControls()};
if($('project-handoff-confirm'))$('project-handoff-confirm').onchange=projectHandoffControls;
if($('project-handoff-prepare'))$('project-handoff-prepare').onclick=()=>projectHandoffClick(true);
if($('project-handoff-verify'))$('project-handoff-verify').onclick=()=>projectHandoffClick(false);
if($('project-handoff-mid'))$('project-handoff-mid').oninput=()=>{
  const n=projectHandoffNodes(),mid=n?.mid.value||'';
  if(projectHandoffFlight||projectHandoffShown){projectHandoffClear();if(n&&projectHandoffContext())n.mid.value=mid}
  projectHandoffControls()
};
if(projectHandoffPresented&&typeof MutationObserver==='function'){
  new MutationObserver(records=>{
    if(records.some(r=>r.target===document.documentElement&&r.attributeName&&r.attributeName.startsWith('data-')))projectHandoffMarkerInvalid=true;
    const op=projectHandoffFlight||projectHandoffShown,panel=$('project-handoff-panel');
    const current=projectHandoffContext(),view=projectHandoffView;
    if(op&&!projectHandoffMatch(op)||view&&(!current||projectHandoffIds.some(k=>view.nodes[k]!==current.nodes[k]))||panel&&!panel.hidden&&!current){projectHandoffClear();projectHandoffWarning()}
  }).observe(document.documentElement,{subtree:true,childList:true,attributes:true,
    attributeFilter:['data-project-mission-handoff-fixture','data-project-draft-fixture','data-budget-preview-fixture',
      'data-budget-preview-kind','data-offline-demo','hidden','inert']})
}
if(projectHandoffPresented)document.addEventListener?.('visibilitychange',()=>{if(document.hidden){projectHandoffClear();projectHandoffWarning()}else projectHandoffControls()});

// NZ484: explicit one-shot registration, separate from conversation creation.
const projectRegisterPresented=identity.projectRegisterFixture==='1';
let projectRegisterMarkerInvalid=false,projectRegisterReady=false,projectRegisterFlow=null;
let projectRegisterFlight=null,projectRegisterUncertain=null,projectRegisterReconciled=false;
let projectRegisterNote='',projectRegisterUnavailable=false;
const projectRegisterIds=['open','panel','name','slot','label','confirm','submit','cancel','status','reconcile'];
const projectRegisterSlotPath='/api/projects/registration-slot';
function projectRegisterNodes(){
  const nodes=projectRegisterIds.map(k=>$('project-register-'+k));
  if(!nodes.every(n=>n&&n.isConnected===true))return null;
  const n=Object.fromEntries(projectRegisterIds.map((k,i)=>[k,nodes[i]]));
  const inside=(node,parent)=>{for(let p=node.parentNode;p;p=p.parentNode)if(p===parent)return true;return false};
  const sidebar=$('project-sidebar'),workspace=$('project-workspace');
  return sidebar&&workspace&&inside(n.open,sidebar)&&n.panel.parentNode===workspace&&
    n.status.parentNode===workspace&&n.reconcile.parentNode===workspace&&
    ['name','slot','label','confirm','submit','cancel'].every(k=>inside(n[k],n.panel))?n:null
}
function projectRegisterMarker(){
  const ds=document.documentElement?.dataset;
  if(!projectRegisterPresented||ds!==identity||ds.projectRegisterFixture!=='1'||
      Object.prototype.hasOwnProperty.call(ds,'budgetPreviewFixture')||
      Object.prototype.hasOwnProperty.call(ds,'budgetPreviewKind')||offlineDemoActive())projectRegisterMarkerInvalid=true;
  return !projectRegisterMarkerInvalid
}
function projectRegisterContext(){
  if(!projectRegisterMarker())return null;
  const n=projectRegisterNodes(),main=document.querySelector('body > main'),aside=document.querySelector('body > aside'),
    sidebar=$('project-sidebar'),workspace=$('project-workspace');
  return n&&projectMode&&!!token&&!pairingInvalid&&main&&aside&&sidebar&&workspace&&
    [main,aside,sidebar,workspace].every(x=>x.isConnected===true&&!x.hidden&&!x.inert)&&
    projectRegisterReady&&projectDraftStop()?n:null
}
function projectRegisterOtherBusy(){return !!(projectCreateFlight||projectAppendFlight||projectDraftFlight||projectHandoffFlight)}
function projectRegisterOtherHold(){return !!(projectCreateUncertain||projectAppendUncertain||projectDraftUncertain||projectHandoffUncertain||
  projectAppendConflict||projectDraftBlocksOther()||projectCreateLockWarning)}
function projectRegisterMatches(op,n=projectRegisterContext()){
  return !!n&&op.session===token&&op.generation===projectGeneration&&op.project===projectSelected&&
    op.conversation===projectConversation&&op.inventory===projectInventory&&
    projectRegisterIds.every(k=>n[k]===op.nodes[k])&&!projectRegisterOtherBusy()&&!projectRegisterOtherHold()
}
function projectRegisterCurrent(op){
  return (projectRegisterFlow===op||projectRegisterFlight===op)&&projectRegisterMatches(op)&&
    !op.controller.signal.aborted&&(op.kind==='reconcile'||!op.nodes.panel.hidden&&!op.nodes.panel.inert)&&(op.kind==='reconcile'?projectRegisterUncertain===op.target:!projectRegisterUncertain)
}
function projectRegisterClearNodes(n){
  if(!n)return;
  n.name.value='';n.slot.checked=false;n.confirm.checked=false;n.label.textContent='';
  n.slot.disabled=n.confirm.disabled=n.submit.disabled=n.name.disabled=true;
  n.panel.hidden=true;n.panel.inert=true
}
function projectRegisterUnknown(op){
  if(!op?.sent)return;
  if(token&&token===op.session&&!pairingInvalid&&!offlineDemoActive()){
    if(!projectRegisterUncertain){projectRegisterUncertain={session:op.session,project:op.project,id:op.id||null};projectRegisterNote=''}
    projectRegisterReconciled=false
  }else projectCreateLockWarning=true
}
function projectRegisterInvalidate(){
  const ops=new Set([projectRegisterFlow,projectRegisterFlight]);
  projectRegisterFlow=null;projectRegisterFlight=null;projectRegisterNote='';
  for(const op of ops){
    if(!op)continue;
    projectRegisterUnknown(op);clearTimeout(op.timer);op.controller.abort();projectRegisterClearNodes(op.nodes);
    op.nodes.status.textContent='';op.nodes.reconcile.hidden=true;op.nodes.open.hidden=true
  }
  projectRegisterClearNodes(projectRegisterNodes())
}
function projectRegisterSessionClear(){
  if(projectRegisterUncertain||projectRegisterFlight?.sent||projectRegisterFlow?.sent)projectCreateLockWarning=true;
  projectRegisterInvalidate();projectRegisterUncertain=null;projectRegisterReconciled=false;projectRegisterReady=false
}
function projectRegisterControls(){
  const n=projectRegisterContext();
  if(projectRegisterFlow&&!projectRegisterMatches(projectRegisterFlow,n)||
      projectRegisterFlight&&!projectRegisterMatches(projectRegisterFlight,n))projectRegisterInvalidate();
  const actual=projectRegisterNodes();
  if(!actual)return;
  if(!n){
    projectRegisterClearNodes(actual);actual.open.hidden=true;actual.open.disabled=true;
    actual.reconcile.hidden=true;actual.reconcile.disabled=true;actual.status.hidden=true;actual.status.textContent='';return
  }
  const op=projectRegisterFlow,target=projectRegisterUncertain;
  n.open.hidden=false;n.open.disabled=!!op||!!projectRegisterFlight||!!target||projectRegisterUnavailable||
    projectRegisterOtherBusy()||projectRegisterOtherHold()||projectInventory.size>=32;
  n.open.setAttribute('aria-expanded',op?'true':'false');
  if(op){
    n.panel.hidden=false;n.panel.inert=false;
    const editing=op.phase==='ready'&&!projectRegisterFlight&&!target&&!!op.slot;
    n.name.disabled=!editing;n.slot.disabled=!editing;n.confirm.disabled=!editing;
    n.submit.disabled=!editing||!n.slot.checked||!n.confirm.checked||!projectName(n.name.value.trim().normalize('NFC'));
    n.cancel.disabled=false
  }else projectRegisterClearNodes(n);
  n.reconcile.hidden=!(target&&target.session===token&&target.project===projectSelected&&!projectRegisterOtherHold());
  n.reconcile.disabled=n.reconcile.hidden||!!projectRegisterFlight||projectRegisterOtherBusy();
  n.status.textContent=target?(projectRegisterReconciled?'HOLD · citire manuală efectuată; rezultat neconfirmat. Nu retrimite.':
    (projectRegisterNote||'HOLD · înregistrare neconfirmată. Verifică manual; nu retrimite.')):
    projectRegisterUnavailable?'HOLD · slotul fixture nu mai este disponibil.':
    projectRegisterNote;
  n.status.hidden=!n.status.textContent
}
function projectRegisterStart(n,kind){
  return {nodes:n,kind,session:token,generation:projectGeneration,project:projectSelected,
    conversation:projectConversation,inventory:projectInventory,controller:new AbortController(),
    sent:false,id:null,slot:null,phase:'loading'}
}
function projectRegisterArm(op){
  op.timer=setTimeout(()=>{
    if(projectRegisterFlight!==op)return;
    projectRegisterUnknown(op);projectRegisterInvalidate();projectRegisterNote='HOLD · răspuns indisponibil.';
    projectCreateControls()
  },10000)
}
async function projectRegisterWire(op,path,body){
  if(!projectRegisterCurrent(op))throw Error('HOLD');
  const p=op.id?'/api/projects/'+op.id:null;
  if(body!==undefined?path!=='/api/projects'||op.kind!=='create'||op.sent:
      ![projectRegisterSlotPath,'/api/projects',p,p&&p+'/conversations'].includes(path))throw Error('HOLD');
  const headers={'X-Studio-Token':op.session},opt={cache:'no-store',redirect:'error',signal:op.controller.signal,headers};
  if(body!==undefined){
    if(new TextEncoder().encode(body).length>1024)throw Error('HOLD');
    opt.method='POST';opt.body=body;headers['Content-Type']='application/json';op.sent=true
  }
  const r=await fetch(path,opt);
  if(!projectRegisterCurrent(op))throw Error('HOLD');
  const len=r.headers?.get('Content-Length');
  if(r.headers?.get('Content-Type')!=='application/json; charset=utf-8'||r.headers?.get('Content-Encoding')!==null||
      typeof len!=='string'||!/^[1-9][0-9]{0,3}$/.test(len)||Number(len)>4096||
      !r.body||typeof r.body.getReader!=='function')throw Error('HOLD');
  const reader=r.body.getReader(),dec=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true});
  let raw='',size=0,done=false;
  try{
    while(!done){
      const part=await reader.read();if(!projectRegisterCurrent(op))throw Error('HOLD');
      done=part.done===true;if(done)break;
      if(!(part.value instanceof Uint8Array)||!part.value.length||size+part.value.byteLength>4096)throw Error('HOLD');
      size+=part.value.byteLength;raw+=dec.decode(part.value,{stream:true})
    }
    if(size!==Number(len))throw Error('HOLD');
    const j=projectDraftJSON(raw+dec.decode());
    if(!projectRegisterCurrent(op))throw Error('HOLD');
    if(r.status===403&&projectObject(j,['error'])&&j.error==='Token invalid'){
      projectRegisterUnknown(op);lockSession();throw Error('HOLD')
    }
    return {r,j}
  }finally{
    if(!done){try{Promise.resolve(reader.cancel()).catch(()=>{})}catch{}}
    reader.releaseLock()
  }
}
async function projectRegisterOpen(){
  const n=projectRegisterContext();
  if(!n||n.open.disabled||projectMutationBusy()||projectMutationUncertain()||projectRegisterOtherHold())return;
  const op=projectRegisterStart(n,'open');projectRegisterFlow=projectRegisterFlight=op;
  projectRegisterNote='Se verifică slotul sintetic…';projectRegisterArm(op);projectCreateControls();
  try{
    const {r,j}=await projectRegisterWire(op,projectRegisterSlotPath);
    if(!projectRegisterCurrent(op))return;
    if(r.status!==200||!r.ok||!projectObject(j,['slots'])||!Array.isArray(j.slots)||j.slots.length>1)throw Error('HOLD');
    if(j.slots.length===0){projectRegisterUnavailable=true;op.phase='unavailable';return}
    const slot=j.slots[0];
    if(!projectObject(slot,['slot','label'])||!projectId(slot.slot)||slot.slot==='0'.repeat(32)||
        slot.label!=='Rădăcină demo disponibilă')throw Error('HOLD');
    op.slot=slot.slot;op.phase='ready';n.label.textContent=slot.label;n.slot.checked=false;n.confirm.checked=false;
    projectRegisterNote='Alege explicit rădăcina și confirmă.';n.name.focus?.()
  }catch{
    if(projectRegisterCurrent(op)){projectRegisterUnavailable=true;op.phase='unavailable';projectRegisterNote='HOLD · slot indisponibil.'}
  }finally{
    if(projectRegisterFlight===op){clearTimeout(op.timer);projectRegisterFlight=null;projectCreateControls()}
  }
}
function projectRegisterCancel(){
  const op=projectRegisterFlow;if(!op)return;
  projectRegisterInvalidate();projectCreateControls();op.nodes.open.focus?.()
}
async function projectRegisterSubmit(){
  const op=projectRegisterFlow;
  if(!op||!projectRegisterCurrent(op)||op.phase!=='ready'||projectRegisterFlight||
      op.nodes.submit.disabled||!op.nodes.slot.checked||!op.nodes.confirm.checked)return;
  const n=op.nodes,name=n.name.value.trim().normalize('NFC');
  if(!projectName(name)||!projectId(op.slot)||projectInventory.size>=32)return;
  const body=JSON.stringify({name,slot:op.slot});
  if(new TextEncoder().encode(body).length>1024)return;
  op.kind='create';op.phase='sending';projectRegisterFlight=op;
  n.name.value='';n.slot.checked=false;n.confirm.checked=false;
  projectRegisterNote='Se înregistrează proiectul…';projectRegisterArm(op);projectCreateControls();
  try{
    const {r,j}=await projectRegisterWire(op,'/api/projects',body);
    if(!projectRegisterCurrent(op))return;
    if(r.status===409&&projectObject(j,['error'])&&j.error==='CONFLICT'){
      projectRegisterUnknown(op);projectRegisterNote='HOLD · conflict de înregistrare. Verifică manual; nu retrimite.';return
    }
    if(r.status!==200||!r.ok||!projectObject(j,['project'])||!projectRow(j.project)||
        j.project.name!==name||j.project.root_status!=='VERIFIED'||op.inventory.has(j.project.id))throw Error('HOLD');
    op.id=j.project.id;
    const path='/api/projects/'+op.id,read=await projectRegisterWire(op,path);
    if(!projectRegisterCurrent(op)||read.r.status!==200||!read.r.ok||!projectObject(read.j,['project'])||
        !projectRow(read.j.project)||read.j.project.id!==op.id||read.j.project.name!==name||
        read.j.project.root_status!=='VERIFIED')throw Error('HOLD');
    const chats=await projectRegisterWire(op,path+'/conversations');
    if(!projectRegisterCurrent(op)||chats.r.status!==200||!chats.r.ok||
        !projectObject(chats.j,['conversations'])||!Array.isArray(chats.j.conversations)||chats.j.conversations.length!==0)throw Error('HOLD');
    // Commit UI state only after the two current scoped readbacks. No projectOpen
    // (it would issue more GETs); no implicit conversation or model action.
    op.sent=false;clearTimeout(op.timer);projectRegisterFlow=null;projectRegisterFlight=null;
    projectRegisterClearNodes(n);projectRegisterUnavailable=true;
    projectInvalidate();projectClearSelection();
    projectInventory.set(op.id,read.j.project);projectSelected=op.id;projectRegisterReady=true;
    projectText('project-heading',name);projectText('project-root-status','Rădăcină: VERIFIED (fixture)');
    projectRail();projectChatRail();projectStatus('Proiectul nu are conversații.');projectCreateControls()
  }catch{
    if(projectRegisterFlight===op)projectRegisterUnknown(op)
  }finally{
    if(projectRegisterFlight===op){
      projectRegisterUnknown(op);clearTimeout(op.timer);projectRegisterFlight=null;projectRegisterFlow=null;projectRegisterClearNodes(n);
      if(!projectRegisterNodes()||projectRegisterNodes()?.panel!==n.panel){n.status.textContent='';n.open.hidden=true;n.reconcile.hidden=true}
      projectCreateControls()
    }
  }
}
async function projectRegisterReconcile(){
  const n=projectRegisterContext(),target=projectRegisterUncertain;
  if(!n||!target||target.session!==token||target.project!==projectSelected||
      n.reconcile.disabled||projectRegisterOtherBusy()||projectRegisterFlight||projectRegisterOtherHold())return;
  const op=projectRegisterStart(n,'reconcile');op.target=target;op.id=target.id;projectRegisterFlight=op;
  projectRegisterArm(op);projectCreateControls();
  try{
    const read=await projectRegisterWire(op,'/api/projects');
    if(!projectRegisterCurrent(op)||read.r.status!==200||!read.r.ok||!projectObject(read.j,['projects']))throw Error('HOLD');
    const rows=projectRows(read.j.projects,32,projectRow);
    if(op.id&&rows.has(op.id)){
      const path='/api/projects/'+op.id,detail=await projectRegisterWire(op,path);
      if(!projectRegisterCurrent(op)||detail.r.status!==200||!detail.r.ok||!projectObject(detail.j,['project'])||
          !projectRow(detail.j.project)||detail.j.project.id!==op.id||detail.j.project.name!==rows.get(op.id).name||
          detail.j.project.root_status!=='VERIFIED')throw Error('HOLD');
      const chats=await projectRegisterWire(op,path+'/conversations');
      if(!projectRegisterCurrent(op)||chats.r.status!==200||!chats.r.ok||!projectObject(chats.j,['conversations'])||
          !Array.isArray(chats.j.conversations))throw Error('HOLD');
      projectRows(chats.j.conversations,16,row=>projectChatRow(row,op.id))
    }
    if(projectRegisterCurrent(op))projectRegisterReconciled=true
  }catch{}finally{
    if(projectRegisterFlight===op){clearTimeout(op.timer);projectRegisterFlight=null;projectCreateControls()}
  }
}
if($('project-register-open'))$('project-register-open').onclick=projectRegisterOpen;
if($('project-register-submit'))$('project-register-submit').onclick=projectRegisterSubmit;
if($('project-register-cancel'))$('project-register-cancel').onclick=projectRegisterCancel;
if($('project-register-reconcile'))$('project-register-reconcile').onclick=projectRegisterReconcile;
for(const k of ['name','slot','confirm']){
  const n=$('project-register-'+k);if(n){n.oninput=n.onchange=()=>projectCreateControls();
    n.onkeydown=e=>{if(e.key==='Enter')e.preventDefault();if(e.key==='Escape'){e.preventDefault();projectRegisterCancel()}}}
}
if($('project-register-panel'))$('project-register-panel').onkeydown=e=>{if(e.key==='Escape'){e.preventDefault();projectRegisterCancel()}};
if(projectRegisterPresented&&typeof MutationObserver==='function'){
  new MutationObserver(()=>{
    const op=projectRegisterFlow||projectRegisterFlight;
    const wasInvalid=projectRegisterMarkerInvalid,valid=projectRegisterMarker();
    if(!valid&&!wasInvalid||op&&(!projectRegisterMatches(op)||op.kind!=='reconcile'&&(op.nodes.panel.hidden||op.nodes.panel.inert))){
      projectRegisterInvalidate();projectCreateControls()
    }
  }).observe(document.documentElement,{subtree:true,childList:true,attributes:true,
    attributeFilter:['data-project-register-fixture','data-budget-preview-fixture','data-budget-preview-kind','data-offline-demo','hidden','inert']})
}

// NZ459: one explicitly presented fixture action, not an api() mutation grant.
const projectCreatePresented=identity.projectCreateFixture==='1';
let projectCreateFlight=null,projectCreateUncertain=null,projectCreateReconciled=false,projectCreateReconcileRun=null;
let projectCreateStopReady=false,projectCreateUnavailable=false,projectCreateNote='',projectCreateLockWarning=false;
function projectCreateContext(){
  return projectCreatePresented&&identity.projectCreateFixture==='1'&&!offlineDemoActive()&&projectMode&&!!token&&
    projectId(projectSelected)&&projectInventory.get(projectSelected)?.root_status==='VERIFIED'
}
function projectCreateControls(){
  projectDraftControls();projectAppendControls();projectContextControls();projectRegisterControls();projectGoalControls();projectHandoffControls();projectFileControls();
  if(projectMemoryManagementInitial.marker==='1'&&typeof projectMemoryManagementRefresh==='function')projectMemoryManagementRefresh();
  const form=$('project-create-form'),input=$('project-create-name'),submit=$('project-create-submit'),
    status=$('project-create-status'),reconcile=$('project-create-reconcile');
  if(!form||!input||!submit||!status||!reconcile)return;
  const context=projectCreateContext(),uncertain=projectMutationUncertain();
  const allowed=context&&projectCreateStopReady&&!stopPending&&$('emergency-stop')&&!$('emergency-stop').disabled&&
    !projectCreateUnavailable&&!uncertain&&!projectDraftBlocksOther()&&projectChats.size<16;
  form.hidden=!allowed;form.inert=!allowed;
  input.disabled=submit.disabled=!allowed||projectMutationBusy();
  const warning=projectDraftUncertain?'HOLD · draft neconfirmat; nu retrimite.':projectAppendUncertain?'HOLD · altă operație fixture neconfirmată; nu retrimite.':uncertain?(projectCreateReconciled?
      'HOLD · lista a fost citită manual; rezultatul cererii rămâne neconfirmat. Nu retrimite.':
      'HOLD · rezultat neconfirmat. Verifică manual lista proiectului inițial; nu retrimite.'):
    projectCreateUnavailable?'HOLD · crearea în fixture este indisponibilă.':
    projectCreateFlight?'Creare în curs; nu retrimite.':
    projectMutationBusy()?'Altă operație fixture în curs; nu retrimite.':projectCreateNote;
  status.hidden=!context||!warning;status.textContent=context?warning:'';
  reconcile.hidden=!(context&&projectCreateUncertain&&!projectMutationBusy()&&projectSelected===projectCreateUncertain.project&&
    token===projectCreateUncertain.session);
  reconcile.disabled=reconcile.hidden||!!projectCreateReconcileRun
}
function projectCreateMarkUncertain(op){
  if(op!==projectCreateFlight||!token||token!==op.session||offlineDemoActive()||pairingInvalid)return;
  if(!projectCreateUncertain){projectCreateUncertain={project:op.project,session:op.session};projectCreateReconciled=false}
  projectCreateNote='';
  projectCreateControls()
}
function projectCreateInvalidate(){
  projectDraftInvalidate();projectAppendInvalidate();projectRegisterInvalidate();
  projectCreateNote='';
  const input=$('project-create-name');if(input)input.value='';
  if(projectCreateFlight){
    if(token===projectCreateFlight.session)projectCreateMarkUncertain(projectCreateFlight);
    else projectCreateLockWarning=true;
    projectCreateFlight.controller.abort()
  }
  projectCreateControls()
}
function projectCreateSessionClear(){
  if(projectHandoffUncertain||projectHandoffFlight?.sent)projectCreateLockWarning=true;
  projectDraftSessionClear();projectAppendSessionClear();projectRegisterSessionClear();
  if(projectCreateFlight||projectCreateUncertain)projectCreateLockWarning=true;
  projectCreateInvalidate();
  projectCreateUncertain=null;projectCreateReconciled=false;projectCreateReconcileRun=null;projectCreateStopReady=false;
  projectCreateControls()
}
function projectCreateCurrent(op){
  return op===projectCreateFlight&&projectCreateContext()&&projectCreateStopReady&&!stopPending&&
    $('emergency-stop')&&!$('emergency-stop').disabled&&op.session===token&&op.project===projectSelected&&
    op.generation===projectGeneration&&!op.controller.signal.aborted
}
function projectCreateMaySubmit(){
  return projectCreateContext()&&projectCreateStopReady&&!stopPending&&$('emergency-stop')&&!$('emergency-stop').disabled&&
    !projectMutationBusy()&&!projectMutationUncertain()&&!projectDraftBlocksOther()&&!projectCreateUnavailable&&projectChats.size<16
}
async function projectCreateSubmit(event){
  event.preventDefault();
  if(!projectCreateMaySubmit())return;
  const input=$('project-create-name');if(!input)return;
  let name=input.value.trim().normalize('NFC');
  if(!projectName(name)){projectCreateNote='Nume invalid (1–80 caractere, maximum 320 bytes).';projectCreateControls();return}
  const body=JSON.stringify({name});
  if(new TextEncoder().encode(body).length>1024){projectCreateNote='Nume prea lung.';projectCreateControls();return}
  const op={project:projectSelected,session:token,generation:projectGeneration,controller:new AbortController()};
  projectCreateFlight=op;input.value='';projectCreateNote='';projectCreateControls();
  const deadline=setTimeout(()=>{if(projectCreateFlight===op){projectCreateMarkUncertain(op);op.controller.abort()}},10000);
  try{
    // One exact captured route. No generic api() mutation or request retry.
    const r=await fetch('/api/projects/'+op.project+'/conversations',{method:'POST',cache:'no-store',redirect:'error',
      signal:op.controller.signal,headers:{'Content-Type':'application/json','X-Studio-Token':op.session},body});
    if(!projectCreateCurrent(op)){projectCreateMarkUncertain(op);return}
    const raw=await r.text();
    if(!projectCreateCurrent(op)){projectCreateMarkUncertain(op);return}
    if(!projectBytes(raw,2048))throw Error('HOLD');
    const j=JSON.parse(raw);
    // The tiny accepted schemas have globally unique keys. Reject duplicate
    // decoded keys before interpreting even an otherwise valid summary.
    const lex=raw.match(/"(?:\\.|[^"\\])*"|[{}:\[\],]/g)||[],keys=new Set();
    for(let i=0;i<lex.length-1;i++)if(lex[i][0]==='"'&&lex[i+1]===':'){
      const key=JSON.parse(lex[i]);if(keys.has(key))throw Error('HOLD');keys.add(key)
    }
    if(r.status===201&&r.ok&&projectObject(j,['conversation'])&&projectChatRow(j.conversation,op.project)&&
        j.conversation.revision===0&&j.conversation.name===name&&!projectChats.has(j.conversation.id)&&projectChats.size<16){
      projectChats.set(j.conversation.id,j.conversation);projectChatRail();projectCreateNote='Conversație creată în fixture.';
      return
    }
    if(projectObject(j,['error'])){
      const known={400:'INVALID',404:'NOT_FOUND',409:'CONFLICT',413:'LIMIT'};
      const labels={INVALID:'Nume sau cerere nevalidă.',NOT_FOUND:'Proiect indisponibil. Reîncarcă manual.',CONFLICT:'Numele există deja în acest proiect.',LIMIT:'Limita fixture-ului a fost atinsă.'};
      if(known[r.status]===j.error&&typeof j.error==='string'){projectCreateNote=labels[j.error];return}
      if(r.status===403&&j.error==='HOLD_DENIED'){projectCreateUnavailable=true;return}
      if(r.status===403&&j.error==='Token invalid'){lockSession();return}
    }
    projectCreateMarkUncertain(op)
  }catch{projectCreateMarkUncertain(op)}
  finally{
    name='';clearTimeout(deadline);
    if(projectCreateFlight===op)projectCreateFlight=null;
    projectCreateControls()
  }
}
async function projectCreateReconcile(){
  const unknown=projectCreateUncertain;
  if(!projectCreateContext()||!unknown||projectMutationBusy()||projectCreateReconcileRun||unknown.session!==token||unknown.project!==projectSelected)return;
  const button=$('project-create-reconcile');if(!button||button.disabled)return;
  const run=projectBegin();projectCreateReconcileRun=run;button.disabled=true;projectCreateReconciled=false;projectClearHistory();
  try{
    const j=await projectGet(run,'/api/projects/'+unknown.project+'/conversations');
    if(!projectCurrent(run)||projectSelected!==unknown.project||projectCreateUncertain!==unknown)return;
    if(!projectObject(j,['conversations']))throw Error('HOLD');
    projectChats=projectRows(j.conversations,16,row=>projectChatRow(row,unknown.project));
    projectChatRail();projectCreateReconciled=true
  }catch{ /* no new effect claim; uncertainty remains */ }
  finally{if(projectCreateReconcileRun===run)projectCreateReconcileRun=null;projectCreateControls()}
}
$('project-create-form').onsubmit=projectCreateSubmit;
$('project-create-reconcile').onclick=projectCreateReconcile;

// NZ461 local note, separate presentation; both fixture mutations share HOLD.
const projectAppendPresented=identity.projectAppendFixture==='1';
let projectHistory=null,projectAppendFlight=null,projectAppendUncertain=null,projectAppendConflict=null;
let projectAppendReconciled=false,projectAppendReconcileRun=null,projectAppendUnavailable=false,projectAppendNote='';
function projectMutationBusy(){return !!(projectCreateFlight||projectAppendFlight||projectDraftFlight||projectRegisterFlow||projectRegisterFlight||projectHandoffFlight)}
function projectMutationUncertain(){return !!(projectCreateUncertain||projectAppendUncertain||projectDraftUncertain||projectRegisterUncertain||projectHandoffUncertain)}
function projectAppendContext(){
  return projectAppendPresented&&identity.projectAppendFixture==='1'&&!offlineDemoActive()&&projectMode&&!!token&&
    projectId(projectSelected)&&projectInventory.get(projectSelected)?.root_status==='VERIFIED'
}
function projectAppendSelection(){
  const h=projectHistory,row=projectChats.get(projectConversation);
  return projectAppendContext()&&h&&row&&projectId(projectConversation)&&h.project===projectSelected&&
    h.cid===projectConversation&&h.session===token&&h.generation===projectGeneration&&
    h.name===row.name&&h.revision===row.revision&&Number.isSafeInteger(h.revision)&&h.revision<Number.MAX_SAFE_INTEGER&&h.count<256
}
function projectAppendReady(){
  return projectAppendSelection()&&projectCreateStopReady&&!stopPending&&$('emergency-stop')&&!$('emergency-stop').disabled&&
    !projectMutationUncertain()&&!projectDraftBlocksOther()&&!projectAppendConflict&&!projectAppendUnavailable
}
function projectAppendControls(){
  const form=$('project-append-form'),input=$('project-append-text'),submit=$('project-append-submit'),
    status=$('project-append-status'),reconcile=$('project-append-reconcile');
  if(!form||!input||!submit||!status||!reconcile)return;
  const context=projectAppendContext(),allowed=!!projectAppendReady();
  form.hidden=!allowed;form.inert=!allowed;
  input.disabled=submit.disabled=!allowed||projectMutationBusy();
  const unknown=projectAppendUncertain,conflict=projectAppendConflict;
  const warning=unknown?(projectAppendReconciled?
      'HOLD · conversația a fost citită manual; rezultatul rămâne neconfirmat. Nu retrimite.':
      'HOLD · rezultat neconfirmat. Verifică manual conversația inițială; nu retrimite.'):
    (projectCreateUncertain||projectDraftUncertain)?'HOLD · altă operație fixture neconfirmată; nu retrimite.':
    conflict?'Revizie sau conversație schimbată. Citește din nou conversația înainte de o nouă notă.':
    projectAppendUnavailable?'HOLD · adăugarea notei este indisponibilă.':
    projectMutationBusy()?'Operație fixture în curs; nu retrimite.':projectAppendNote;
  status.hidden=!context||!warning;status.textContent=context?warning:'';
  const target=unknown||conflict;
  reconcile.hidden=!(context&&target&&!projectMutationBusy()&&target.session===token&&target.project===projectSelected&&target.cid===projectConversation);
  reconcile.disabled=reconcile.hidden||!!projectAppendReconcileRun
}
function projectAppendMarkUncertain(op){
  if(op!==projectAppendFlight||!token||token!==op.session||offlineDemoActive()||pairingInvalid)return;
  if(!projectAppendUncertain){
    projectAppendUncertain={project:op.project,cid:op.cid,session:op.session};projectAppendReconciled=false
  }
  projectAppendNote='';projectCreateControls()
}
function projectAppendInvalidate(){
  projectAppendNote='';
  const field=$('project-append-text');if(field)field.value='';
  if(projectAppendFlight){
    if(token===projectAppendFlight.session)projectAppendMarkUncertain(projectAppendFlight);
    else projectCreateLockWarning=true;
    projectAppendFlight.controller.abort()
  }
}
function projectAppendSessionClear(){
  if(projectAppendFlight||projectAppendUncertain)projectCreateLockWarning=true;
  projectAppendInvalidate();
  projectAppendUncertain=null;projectAppendConflict=null;projectAppendReconciled=false;projectAppendReconcileRun=null;
  projectHistory=null
}
function projectAppendCurrent(op){
  return op===projectAppendFlight&&projectAppendSelection()&&projectHistory===op.history&&projectCreateStopReady&&!stopPending&&
    $('emergency-stop')&&!$('emergency-stop').disabled&&op.session===token&&op.project===projectSelected&&
    op.cid===projectConversation&&op.generation===projectGeneration&&!op.controller.signal.aborted
}
function projectAppendParse(raw){
  if(!projectBytes(raw,2048))throw Error('HOLD');
  const j=JSON.parse(raw);
  const lex=raw.match(/"(?:\\.|[^"\\])*"|[{}:\[\],]/g)||[],keys=new Set();
  for(let i=0;i<lex.length-1;i++)if(lex[i][0]==='"'&&lex[i+1]===':'){
    const key=JSON.parse(lex[i]);if(keys.has(key))throw Error('HOLD');keys.add(key)
  }
  return j
}
async function projectAppendSubmit(event){
  event.preventDefault();
  if(!projectAppendReady()||projectMutationBusy())return;
  const input=$('project-append-text');if(!input)return;
  let note=input.value;
  if(!projectBytes(note,16384)||!note.trim()){projectAppendNote='Notă nevalidă: maximum 16 KiB UTF-8, text nevid.';projectCreateControls();return}
  const h=projectHistory,body=JSON.stringify({expected_revision:h.revision,text:note});
  if(new TextEncoder().encode(body).length>100000){projectAppendNote='Notă prea lungă.';projectCreateControls();return}
  const op={history:h,project:h.project,cid:h.cid,revision:h.revision,name:h.name,seq:h.count+1,
    session:token,generation:projectGeneration,controller:new AbortController()};
  projectAppendFlight=op;input.value='';projectAppendNote='';projectCreateControls();
  const deadline=setTimeout(()=>{if(projectAppendFlight===op){projectAppendMarkUncertain(op);op.controller.abort()}},10000);
  const path='/api/projects/'+op.project+'/conversations/'+op.cid;
  try{
    const r=await fetch(path+'/messages',{method:'POST',cache:'no-store',redirect:'error',signal:op.controller.signal,
      headers:{'Content-Type':'application/json','X-Studio-Token':op.session},body});
    if(!projectAppendCurrent(op)){projectAppendMarkUncertain(op);return}
    const raw=await r.text();
    if(!projectAppendCurrent(op)){projectAppendMarkUncertain(op);return}
    const j=projectAppendParse(raw);
    if(r.status===201&&r.ok&&projectObject(j,['conversation','message'])&&projectChatRow(j.conversation,op.project)&&
        j.conversation.id===op.cid&&j.conversation.name===op.name&&j.conversation.revision===op.revision+1&&
        projectObject(j.message,['seq'])&&j.message.seq===op.seq){
      // No optimistic render. Existing exact scoped read helper and abort
      // checks; one read only, entire history validated before publication.
      const current=await api(path,undefined,op.controller.signal);
      if(!projectAppendCurrent(op)){projectAppendMarkUncertain(op);return}
      projectValidateHistory(current,op.project,op.cid,projectChats.get(op.cid));
      if(current.conversation.revision!==op.revision+1||current.messages.length!==op.seq||
          current.messages[op.seq-1].text!==note)throw Error('HOLD');
      projectRenderHistory(current,op.cid);projectAppendNote='Notă locală adăugată și verificată.';
      return
    }
    if(projectObject(j,['error'])){
      const known={400:'INVALID',404:'NOT_FOUND',409:'CONFLICT',413:'LIMIT'};
      const labels={INVALID:'Notă sau cerere nevalidă.',NOT_FOUND:'Conversație indisponibilă. Citește manual.',LIMIT:'Limita fixture-ului a fost atinsă.'};
      if(known[r.status]===j.error&&typeof j.error==='string'){
        if(r.status===409||r.status===404)projectAppendConflict={project:op.project,cid:op.cid,session:op.session};
        else projectAppendNote=labels[j.error];
        return
      }
      if(r.status===403&&j.error==='HOLD_DENIED'){projectAppendUnavailable=true;return}
      if(r.status===403&&j.error==='Token invalid'){lockSession();return}
    }
    projectAppendMarkUncertain(op)
  }catch{projectAppendMarkUncertain(op)}
  finally{
    note='';clearTimeout(deadline);
    if(projectAppendFlight===op)projectAppendFlight=null;
    projectCreateControls()
  }
}
async function projectAppendReconcile(){
  const target=projectAppendUncertain||projectAppendConflict;
  if(!projectAppendContext()||!target||projectMutationBusy()||projectAppendReconcileRun||
      target.session!==token||target.project!==projectSelected||target.cid!==projectConversation)return;
  const button=$('project-append-reconcile');if(!button||button.disabled)return;
  // Exact selected GET through the existing read-only navigation function.
  // Never unlock uncertain mutation even on positive manual read.
  const pending=projectOpenChat(target.project,target.cid),run=projectRun;
  projectAppendReconcileRun=run;button.disabled=true;
  try{
    await pending;
    if(projectCurrent(run)&&projectHistory?.project===target.project&&projectHistory?.cid===target.cid&&
        projectAppendUncertain===target)projectAppendReconciled=true
  }finally{if(projectAppendReconcileRun===run)projectAppendReconcileRun=null;projectCreateControls()}
}
$('project-append-form').onsubmit=projectAppendSubmit;
$('project-append-reconcile').onclick=projectAppendReconcile;

// NZ471: explicit protected fixture draft. Marker is presentation, not authority.
const projectDraftPresented=identity.projectDraftFixture==='1';
let projectDraftLoaded=null,projectDraftFlight=null,projectDraftUncertain=null,projectDraftConflict=null;
let projectDraftReconciled=false,projectDraftUnavailable=false,projectDraftNote='';
const projectDraftIds=['panel','load','text','save','discard','cancel','reconcile','status'];
function projectDraftNodes(){
  const nodes=projectDraftIds.map(k=>$('project-draft-'+k));
  return nodes.every(Boolean)?Object.fromEntries(projectDraftIds.map((k,i)=>[k,nodes[i]])):null
}
function projectDraftContext(){
  return projectDraftPresented&&identity.projectDraftFixture==='1'&&identity.budgetPreviewFixture!=='1'&&
    !offlineDemoActive()&&projectMode&&!!token&&!pairingInvalid&&projectId(projectSelected)&&
    projectInventory.get(projectSelected)?.root_status==='VERIFIED'
}
function projectDraftSelection(){
  const h=projectHistory,row=projectChats.get(projectConversation),workspace=$('project-workspace');
  return projectDraftContext()&&workspace&&!workspace.hidden&&!workspace.inert&&
    h&&row&&projectId(projectConversation)&&h.project===projectSelected&&h.cid===projectConversation&&
    h.session===token&&h.generation===projectGeneration&&h.name===row.name&&h.revision===row.revision&&
    Number.isSafeInteger(h.revision)&&h.revision>=0?h:null
}
function projectDraftStop(){
  const stop=$('emergency-stop');
  if(projectCreateStopReady&&(projectHandoffPresented||Object.prototype.hasOwnProperty.call(identity,'projectMissionHandoffFixture'))&&
      !projectHandoffMarker()){
    projectCreateStopReady=false;
    const label=$('security-state');if(label&&!stopPending)label.textContent='Autoritate indisponibilă · pregătire HOLD'
  }
  return projectCreateStopReady&&!stopPending&&stop&&!stop.disabled
}
function projectDraftDirty(){
  const l=projectDraftLoaded,n=projectDraftNodes();
  return !!(l&&n&&l.history===projectHistory&&l.field===n.text&&n.text.value!==l.text)
}
function projectDraftBlocksOther(){return projectDraftDirty()||!!projectDraftConflict}
function projectDraftForget(){
  projectGoalLoaded=null;projectGoalClear();projectHandoffClear();
  // Clear the captured old node too, even if it has been physically detached.
  if(projectDraftLoaded)projectDraftLoaded.field.value='';
  if(projectDraftFlight?.nodes?.text)projectDraftFlight.nodes.text.value='';
  const field=$('project-draft-text');if(field)field.value='';
  projectDraftLoaded=null
}
function projectDraftMarkUncertain(op){
  if(op!==projectDraftFlight||!op.sent)return;
  if(token===op.session&&!!token&&!pairingInvalid&&!offlineDemoActive()){
    if(!projectDraftUncertain){projectDraftUncertain={project:op.project,cid:op.cid,session:op.session};projectDraftReconciled=false}
  }else projectCreateLockWarning=true;
  projectDraftForget();projectDraftNote=''
}
function projectDraftInvalidate(){
  const op=projectDraftFlight;
  if(op){projectDraftMarkUncertain(op);op.controller.abort();op.text=''}
  projectDraftForget();projectDraftNote=''
}
function projectDraftSessionClear(){
  if(projectDraftUncertain||projectDraftFlight?.sent)projectCreateLockWarning=true;
  projectDraftInvalidate();projectDraftUncertain=null;projectDraftConflict=null;
  projectDraftReconciled=false;projectDraftUnavailable=false
}
function projectDraftNavigation(){
  if(projectDraftFlight?.sent)return true; // Already dispatched; invalidation records HOLD, never blocks navigation.
  if(!projectDraftSelection()||!projectDraftStop()){projectDraftInvalidate();return true}
  if(!projectDraftDirty())return true;
  projectDraftNote='Modificări nesalvate. Salvează, golește explicit draftul sau anulează modificările locale înainte de a naviga.';
  projectCreateControls();return false
}
function projectDraftControls(){
  const n=projectDraftNodes(),h=projectDraftSelection(),stop=projectDraftStop();
  if(!n||!h||!stop){
    if(projectDraftLoaded||projectDraftFlight)projectDraftInvalidate();
    if(n){n.panel.hidden=true;n.panel.inert=true;n.status.textContent='';n.text.disabled=true}
    return
  }
  if(projectDraftFlight&&!projectDraftIds.every(k=>n[k]===projectDraftFlight.nodes[k]))projectDraftInvalidate();
  if(projectDraftLoaded&&(projectDraftLoaded.history!==h||projectDraftLoaded.field!==n.text))projectDraftForget();
  const target=projectDraftUncertain||projectDraftConflict,other=projectCreateUncertain||projectAppendUncertain;
  const busy=projectMutationBusy(),dirty=projectDraftDirty();
  const ready=!busy&&!projectMutationUncertain()&&!projectDraftConflict&&!projectDraftUnavailable&&!projectAppendConflict;
  const loaded=projectDraftLoaded?.history===h,flight=projectDraftFlight;
  const currentFlight=flight&&flight.history===h&&!flight.controller.signal.aborted?flight:null;
  n.panel.hidden=false;n.panel.inert=false;
  n.load.disabled=!ready||dirty;
  n.text.disabled=!ready||!loaded;
  n.save.disabled=!ready||!loaded||!dirty||h.revision>=Number.MAX_SAFE_INTEGER;
  n.discard.disabled=!ready||!loaded||h.revision>=Number.MAX_SAFE_INTEGER;
  n.cancel.disabled=!ready||!loaded||!dirty;
  n.reconcile.hidden=!(target&&target.project===h.project&&target.cid===h.cid&&target.session===token);
  n.reconcile.disabled=n.reconcile.hidden||busy||dirty;
  n.status.textContent=projectDraftUncertain?(projectDraftReconciled?
      'HOLD · citire manuală efectuată; salvarea rămâne neconfirmată. Nu retrimite.':
      'HOLD · salvare neconfirmată. Verifică manual conversația inițială; nu retrimite.'):
    other?'HOLD · altă operație fixture neconfirmată; nu retrimite.':
    projectDraftConflict?'Revizie schimbată. Citește manual draftul inițial; modificările locale nu au fost salvate.':
    projectDraftUnavailable?'HOLD · draftul protejat este indisponibil.':
    currentFlight?.kind==='load'?'Citire draft în curs…':
    currentFlight?.kind==='save'?'Salvare draft în curs; nu retrimite.':
    flight&&!flight.sent?'Citirea anterioară se închide; draftul actual nu a fost citit.':
    projectDraftNote||(dirty?'Modificări locale nesalvate.':loaded?'Draft citit; salvare explicită.':'Încarcă manual draftul.')
}
function projectDraftCurrent(op){
  const n=projectDraftNodes();
  return op===projectDraftFlight&&projectDraftSelection()===op.history&&projectDraftStop()&&
    op.session===token&&op.project===projectSelected&&op.cid===projectConversation&&
    op.generation===projectGeneration&&!op.controller.signal.aborted&&n&&projectDraftIds.every(k=>n[k]===op.nodes[k])
}
// Exact JSON grammar with object-local decoded-key uniqueness, bounded
// depth/array count and nonnegative safe canonical integers; no prototype.
function projectDraftJSON(raw){
  let i=0;
  const ws=()=>{while(i<raw.length&&' \t\r\n'.includes(raw[i]))i++};
  function string(){
    const m=/^"(?:[^"\\\u0000-\u001f]|\\(?:["\\/bfnrt]|u[0-9a-fA-F]{4}))*"/.exec(raw.slice(i));
    if(!m)throw Error('HOLD');i+=m[0].length;return JSON.parse(m[0])
  }
  function value(depth){
    if(depth>8)throw Error('HOLD');ws();
    if(raw[i]==='"')return string();
    if(raw[i]==='{'){
      i++;ws();const obj=Object.create(null),keys=new Set();
      if(raw[i]==='}'){i++;return obj}
      while(true){
        ws();const k=string();if(keys.has(k)||keys.size>=16)throw Error('HOLD');keys.add(k);
        ws();if(raw[i++]!==':')throw Error('HOLD');obj[k]=value(depth+1);
        ws();const next=raw[i++];if(next==='}')return obj;if(next!==',')throw Error('HOLD')
      }
    }
    if(raw[i]==='['){
      i++;ws();const arr=[];
      if(raw[i]===']'){i++;return arr}
      while(true){
        if(arr.length>=256)throw Error('HOLD');arr.push(value(depth+1));
        ws();const next=raw[i++];if(next===']')return arr;if(next!==',')throw Error('HOLD')
      }
    }
    const m=/^(?:0|[1-9][0-9]*)/.exec(raw.slice(i));
    if(!m)throw Error('HOLD');i+=m[0].length;const n=Number(m[0]);
    if(!Number.isSafeInteger(n))throw Error('HOLD');return n
  }
  const obj=value(0);ws();if(i!==raw.length)throw Error('HOLD');return obj
}
async function projectDraftWire(op,history=false,body=undefined){
  if(!projectDraftCurrent(op)||history&&body!==undefined)throw Error('HOLD');
  const path='/api/projects/'+op.project+'/conversations/'+op.cid+(history?'':'/draft');
  const cap=history?262144:100000,headers={'X-Studio-Token':op.session};
  const options={cache:'no-store',redirect:'error',signal:op.controller.signal,headers};
  if(body!==undefined){
    if(new TextEncoder().encode(body).length>100000)throw Error('HOLD');
    options.method='POST';options.body=body;headers['Content-Type']='application/json';op.sent=true
  }
  const r=await fetch(path,options);
  if(!projectDraftCurrent(op))throw Error('HOLD');
  const len=r.headers?.get('Content-Length');
  if(r.headers?.get('Content-Type')!=='application/json; charset=utf-8'||
      r.headers?.get('Content-Encoding')!==null||typeof len!=='string'||!/^[1-9][0-9]{0,5}$/.test(len)||
      Number(len)>cap||!r.body||typeof r.body.getReader!=='function')throw Error('HOLD');
  const reader=r.body.getReader(),dec=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true});
  let raw='',size=0,done=false;
  try{
    while(!done){
      const p=await reader.read();if(!projectDraftCurrent(op))throw Error('HOLD');
      done=p.done===true;if(done)break;
      if(!(p.value instanceof Uint8Array)||!p.value.length||size+p.value.byteLength>cap)throw Error('HOLD');
      size+=p.value.byteLength;raw+=dec.decode(p.value,{stream:true})
    }
    if(size!==Number(len))throw Error('HOLD');
    const j=projectDraftJSON(raw+dec.decode());
    if(!projectDraftCurrent(op))throw Error('HOLD');
    if(r.status===403&&projectObject(j,['error'])&&j.error==='Token invalid'){
      if(op.sent)projectDraftMarkUncertain(op);
      lockSession();throw Error('HOLD')
    }
    return {r,j}
  }finally{
    if(!done){try{Promise.resolve(reader.cancel()).catch(()=>{})}catch{}}
    reader.releaseLock()
  }
}
function projectDraftValidate(j,op,revision){
  if(!projectObject(j,['conversation','draft'])||!projectChatRow(j.conversation,op.project)||
      j.conversation.id!==op.cid||j.conversation.name!==op.history.name||
      j.conversation.revision<op.history.revision||
      revision!==undefined&&j.conversation.revision!==revision||!projectBytes(j.draft,16384))throw Error('HOLD')
}
function projectDraftSet(op,j){
  op.nodes.text.value=j.draft;
  // Browser textarea can normalize CR/CRLF. Do not silently turn a loaded
  // byte-distinct draft into a dirty edit or a different saved value.
  if(op.nodes.text.value!==j.draft){projectDraftForget();throw Error('HOLD')}
  projectDraftLoaded={history:projectHistory,field:op.nodes.text,text:j.draft};
  projectGoalLoaded=op.kind==='load'?projectDraftLoaded:null
}
function projectDraftStart(kind){
  const h=projectDraftSelection(),n=projectDraftNodes();
  if(!h||!n||!projectDraftStop()||projectMutationBusy())return null;
  const op=projectDraftFlight={kind,history:h,nodes:n,project:h.project,cid:h.cid,session:token,
    generation:projectGeneration,controller:new AbortController(),sent:false,text:''};
  op.timer=setTimeout(()=>{
    if(projectDraftFlight!==op)return;
    if(!op.sent&&(op.kind==='load'||op.kind==='reconcile')){
      // A read-only deadline cannot leave the selected editor indefinitely
      // busy if the transport ignores abort. Permit only a fresh explicit GET;
      // exact flight identity rejects the late result. Do not label a new scope.
      const current=projectDraftCurrent(op);
      if(current)projectDraftForget();
      projectDraftFlight=null;op.controller.abort();
      if(current)projectDraftNote='HOLD · citire draft expirată; încarcă manual.';
      projectCreateControls();return
    }
    projectDraftMarkUncertain(op);projectDraftForget();op.controller.abort();projectCreateControls()
  },10000);projectDraftNote='';projectCreateControls();return op
}
function projectDraftEnd(op){
  clearTimeout(op.timer);op.text='';
  if(projectDraftFlight===op)projectDraftFlight=null;
  projectCreateControls()
}
async function projectDraftRead(reconcile=false){
  const h=projectDraftSelection(),n=projectDraftNodes(),target=projectDraftUncertain||projectDraftConflict;
  if(!h||!n||projectDraftDirty()||projectMutationBusy()||
      (reconcile?(!target||target.project!==h.project||target.cid!==h.cid||target.session!==token||n.reconcile.disabled):
      (n.load.disabled||projectMutationUncertain()||projectDraftConflict||projectDraftUnavailable)))return;
  const op=projectDraftStart(reconcile?'reconcile':'load');if(!op)return;
  projectDraftForget();
  try{
    const {r,j}=await projectDraftWire(op);
    if(r.status!==200||!r.ok){
      if(r.status===403&&projectObject(j,['error'])&&j.error==='HOLD_DENIED')projectDraftUnavailable=true;
      throw Error('HOLD')
    }
    projectDraftValidate(j,op,reconcile?undefined:h.revision);
    if(reconcile){
      const current=await projectDraftWire(op,true);
      if(current.r.status!==200||!current.r.ok)throw Error('HOLD');
      projectValidateHistory(current.j,op.project,op.cid,projectChats.get(op.cid));
      if(current.j.conversation.revision!==j.conversation.revision||!projectDraftCurrent(op))throw Error('HOLD');
      projectRenderHistory(current.j,op.cid);
      projectDraftSet(op,j);
      if(projectDraftUncertain===target)projectDraftReconciled=true;
      if(projectDraftConflict===target)projectDraftConflict=null
    }else{
      if(!projectDraftCurrent(op))throw Error('HOLD');
      projectDraftSet(op,j)
    }
    projectDraftNote='Draft citit explicit.'
  }catch{
    if(projectDraftCurrent(op)){projectDraftForget();projectDraftNote='HOLD · citire draft indisponibilă; reîncarcă manual.'}
  }finally{projectDraftEnd(op)}
}
async function projectDraftSave(discard=false){
  const h=projectDraftSelection(),n=projectDraftNodes(),l=projectDraftLoaded;
  if(!h||!n||!l||l.history!==h||l.field!==n.text||projectMutationBusy()||projectMutationUncertain()||
      projectDraftConflict||projectDraftUnavailable||(discard?n.discard.disabled:n.save.disabled))return;
  if(discard&&!confirm('Golești explicit draftul local salvat?'))return;
  const text=discard?'':n.text.value;
  if(!projectBytes(text,16384)){projectDraftNote='Text nevalid: maximum 16 KiB UTF-8, fără NUL.';projectCreateControls();return}
  const op=projectDraftStart('save');if(!op)return;op.text=text;
  try{
    const body=JSON.stringify({expected_revision:h.revision,text:op.text});
    const {r,j}=await projectDraftWire(op,false,body);
    if(r.status===200&&r.ok&&projectObject(j,['conversation'])&&
        projectObject(j.conversation,['id','project_id','revision'])&&j.conversation.id===op.cid&&
        j.conversation.project_id===op.project&&j.conversation.revision===h.revision+1){
      const read=await projectDraftWire(op);
      if(read.r.status!==200||!read.r.ok)throw Error('HOLD');
      projectDraftValidate(read.j,op,h.revision+1);
      if(read.j.draft!==op.text)throw Error('HOLD');
      const current=await projectDraftWire(op,true);
      if(current.r.status!==200||!current.r.ok)throw Error('HOLD');
      projectValidateHistory(current.j,op.project,op.cid,projectChats.get(op.cid));
      if(current.j.conversation.revision!==h.revision+1||current.j.messages.length!==h.count||
          !projectDraftCurrent(op))throw Error('HOLD');
      projectRenderHistory(current.j,op.cid);projectDraftSet(op,read.j);
      projectDraftNote=discard?'Draft golit și verificat.':'Draft salvat și verificat.';op.sent=false;return
    }
    if(projectObject(j,['error'])){
      const known={400:'INVALID',404:'NOT_FOUND',409:'CONFLICT',413:'LIMIT'};
      if(known[r.status]===j.error){
        op.sent=false;projectDraftForget();
        if(r.status===409||r.status===404)projectDraftConflict={project:op.project,cid:op.cid,session:op.session};
        else projectDraftNote='Cerere refuzată; încarcă manual înainte de a edita.';
        return
      }
      if(r.status===403&&j.error==='HOLD_DENIED'){op.sent=false;projectDraftUnavailable=true;projectDraftForget();return}
    }
    projectDraftMarkUncertain(op)
  }catch{projectDraftMarkUncertain(op)}
  finally{projectDraftEnd(op)}
}
function projectDraftCancel(){
  const n=projectDraftNodes(),l=projectDraftLoaded;
  if(!n||!l||n.cancel.disabled||l.history!==projectDraftSelection()||l.field!==n.text)return;
  n.text.value=l.text;projectDraftNote='Modificări locale anulate; draftul salvat nu a fost modificat.';projectCreateControls()
}
if($('project-draft-load'))$('project-draft-load').onclick=()=>projectDraftRead();
if($('project-draft-save'))$('project-draft-save').onclick=()=>projectDraftSave();
if($('project-draft-discard'))$('project-draft-discard').onclick=()=>projectDraftSave(true);
if($('project-draft-cancel'))$('project-draft-cancel').onclick=projectDraftCancel;
if($('project-draft-reconcile'))$('project-draft-reconcile').onclick=()=>projectDraftRead(true);
if($('project-draft-text'))$('project-draft-text').oninput=()=>{projectGoalClear();projectHandoffClear();projectDraftNote='';projectCreateControls()};

function projectObject(v,keys){
  return v!==null&&typeof v==='object'&&!Array.isArray(v)&&
    Object.keys(v).length===keys.length&&keys.every(k=>Object.prototype.hasOwnProperty.call(v,k))
}
function projectId(id){return typeof id==='string'&&id.length===32&&/^[0-9a-f]{32}$/.test(id)}
function projectBytes(text,max){
  return typeof text==='string'&&!text.includes('\0')&&!/[\uD800-\uDFFF]/u.test(text)&&
    text.length<=max&&new TextEncoder().encode(text).length<=max
}
function projectName(name){
  return projectBytes(name,320)&&[...name].length>=1&&[...name].length<=80&&
    name===name.trim()&&name===name.normalize('NFC')&&!/[\p{Cc}\p{Cf}\p{Cs}]/u.test(name)
}
function projectRow(v){
  return projectObject(v,['id','name','root_status'])&&projectId(v.id)&&projectName(v.name)&&projectRootStates.has(v.root_status)
}
function projectChatRow(v,p){
  return projectObject(v,['id','project_id','name','revision'])&&projectId(v.id)&&v.project_id===p&&projectName(v.name)&&
    Number.isSafeInteger(v.revision)&&v.revision>=0
}
function projectRows(rows,limit,validate){
  if(!Array.isArray(rows)||rows.length>limit)throw Error('HOLD');
  const map=new Map();
  for(const row of rows){
    if(!validate(row)||map.has(row.id))throw Error('HOLD');
    map.set(row.id,row)
  }
  return map
}
function projectText(id,text){const node=$(id);if(node)node.textContent=text}
function projectEmpty(id){$(id)?.replaceChildren()}
function projectStatus(message){projectText('project-read-status',message)}
function projectClearHistory(){
  projectConversation=null;projectHistory=null;
  projectText('project-conversation-heading','Alege o conversație');
  projectText('project-conversation-revision','');
  projectEmpty('project-messages');projectCreateControls()
}
function projectClearSelection(){
  projectSelected=null;projectChats=new Map();
  projectText('project-heading','Proiecte');
  projectText('project-root-status','');
  projectEmpty('project-conversations');projectClearHistory();projectCreateControls()
}
function projectClearAll(){
  projectInventory=new Map();projectEmpty('project-list');projectClearSelection();projectStatus('')
}
function projectInvalidate(){
  projectContextClear();projectFileClear();projectRegisterReady=false;projectGeneration++;projectCreateInvalidate();
  if(projectRun)projectRun.controller.abort();
  projectRun=null
}
function projectBegin(){
  projectInvalidate();
  return projectRun={generation:projectGeneration,controller:new AbortController(),session:requireSession()}
}
function projectCurrent(run){
  return !offlineDemoActive()&&projectMode&&!!token&&run===projectRun&&run.generation===projectGeneration&&run.session===token&&!run.controller.signal.aborted
}
async function projectGet(run,path){
  if(!projectCurrent(run)||!projectReadPath(path))throw Error('HOLD');
  const result=await api(path,undefined,run.controller.signal);
  if(!projectCurrent(run))throw Error('HOLD');
  return result
}
function projectFailure(run,e){
  if(!projectCurrent(run))return;
  projectInvalidate();projectClearAll();
  const messages={
    HOLD_DENIED:'HOLD · accesul la fixture este indisponibil.',
    HOLD_MISSING:'HOLD · rădăcina proiectului lipsește.',
    HOLD_CHANGED:'HOLD · rădăcina proiectului s-a schimbat.',
    HOLD_UNSUPPORTED:'HOLD · rădăcină sau format neacceptat.',
    NOT_FOUND:'HOLD · proiectul sau conversația nu a fost găsită.',
    LIMIT:'HOLD · limita de răspuns a fost depășită.'
  };
  projectStatus((Object.prototype.hasOwnProperty.call(messages,e?.message)?messages[e.message]:'HOLD · date indisponibile sau răspuns nevalid.')+' Reîncarcă manual.')
}
// The guarded rail is regenerated for loading and verified responses. Preserve
// keyboard position only for a currently focused direct row, by exact identity
// (not label or index). Never retain focus across a clear, HOLD or scope exit.
const projectRailRows=new WeakMap();
function projectRailFocus(root){
  const active=document.activeElement,sidebar=$('project-sidebar');
  return projectMode&&token&&sidebar&&!sidebar.hidden&&!sidebar.inert&&!root.hidden&&!root.inert&&
    Array.prototype.includes.call(root.children,active)?projectRailRows.get(active):undefined
}
function projectRail(){
  const root=$('project-list'),focused=projectRailFocus(root);let replacement;
  root.replaceChildren();
  for(const row of projectInventory.values()){
    const b=el('button',undefined,'navitem');b.type='button';
    if(projectSelected===row.id)b.setAttribute('aria-current','true');
    b.append(el('span',row.name),el('small',row.root_status));
    b.onclick=()=>{if(projectMode&&projectInventory.get(row.id)===row)return projectOpen(row.id)};
    projectRailRows.set(b,row.id);if(focused===row.id)replacement=b;
    root.append(b)
  }
  if(replacement&&document.activeElement===document.body)replacement.focus()
}
function projectChatRail(){
  const root=$('project-conversations'),focused=projectRailFocus(root);let replacement;
  root.replaceChildren();
  for(const row of projectChats.values()){
    const b=el('button',row.name,'navitem');b.type='button';
    if(projectConversation===row.id)b.setAttribute('aria-current','true');
    b.onclick=()=>{if(projectMode&&projectChats.get(row.id)===row)return projectOpenChat(row.project_id,row.id)};
    projectRailRows.set(b,row.id);if(focused===row.id)replacement=b;
    root.append(b)
  }
  if(replacement&&document.activeElement===document.body)replacement.focus()
}
async function projectReload(){
  if(offlineDemoActive()||!projectMode||!token||!projectDraftNavigation())return;
  const run=projectBegin();projectClearAll();projectStatus('Se încarcă proiectele…');
  try{
    const j=await projectGet(run,'/api/projects');
    if(!projectCurrent(run))return;
    if(!projectObject(j,['projects']))throw Error('HOLD');
    projectInventory=projectRows(j.projects,32,projectRow);
    projectRegisterReady=true;projectRail();projectCreateControls();projectStatus(projectInventory.size?'Alege un proiect din stânga.':'Nu există proiecte disponibile în fixture.')
  }catch(e){projectFailure(run,e)}
}
async function projectOpen(id){
  if(offlineDemoActive()||!projectMode||!token||!projectDraftNavigation())return;
  const run=projectBegin();projectClearSelection();projectRail();projectStatus('Se încarcă proiectul…');
  try{
    if(!projectId(id)||!projectInventory.has(id))throw Error('NOT_FOUND');
    const j=await projectGet(run,'/api/projects/'+id);
    if(!projectCurrent(run))return;
    if(!projectObject(j,['project'])||!projectRow(j.project)||j.project.id!==id)throw Error('HOLD');
    if(j.project.root_status!=='VERIFIED')throw Error(j.project.root_status);
    // Name is immutable in this slice. Mismatch is ambiguous; no fallback.
    if(j.project.name!==projectInventory.get(id).name)throw Error('HOLD');
    const q=await projectGet(run,'/api/projects/'+id+'/conversations');
    if(!projectCurrent(run))return;
    if(!projectObject(q,['conversations']))throw Error('HOLD');
    projectChats=projectRows(q.conversations,16,row=>projectChatRow(row,id));
    projectSelected=id;projectInventory.set(id,j.project);
    $('project-heading').textContent=j.project.name;
    $('project-root-status').textContent='Rădăcină: '+j.project.root_status;
    projectRegisterReady=true;projectRail();projectChatRail();projectCreateControls();
    projectStatus(projectChats.size?'Alege o conversație din stânga.':'Proiectul nu are conversații.')
  }catch(e){projectFailure(run,e)}
}
function projectValidateHistory(j,p,id,old){
  if(!old||!projectObject(j,['conversation','messages'])||!projectChatRow(j.conversation,p)||j.conversation.id!==id||
      j.conversation.name!==old.name||j.conversation.revision<old.revision||
      !Array.isArray(j.messages)||j.messages.length>256||j.conversation.revision<j.messages.length)throw Error('HOLD');
  for(let i=0;i<j.messages.length;i++){
    const m=j.messages[i];
    if(!projectObject(m,['seq','text'])||m.seq!==i+1||!projectBytes(m.text,16384)||!m.text.trim())throw Error('HOLD')
  }
}
function projectRenderHistory(j,id){
  projectContextClear();projectFileClear();projectDraftForget();projectRegisterReady=true;
  // Only fully validated, current GETs reach this literal-text renderer.
  projectConversation=id;projectChats.set(id,j.conversation);
  projectHistory={project:j.conversation.project_id,cid:id,name:j.conversation.name,revision:j.conversation.revision,
    count:j.messages.length,session:token,generation:projectGeneration};
  $('project-conversation-heading').textContent=j.conversation.name;
  $('project-conversation-revision').textContent='Revizia '+j.conversation.revision;
  projectChatRail();projectEmpty('project-messages');
  for(const m of j.messages){
    const item=el('li',undefined,'project-message');
    item.append(el('small','Mesaj '+m.seq),el('p',m.text));
    $('project-messages').append(item)
  }
  projectStatus(j.messages.length?'Istoric doar în citire.':'Conversația este goală.');
  projectCreateControls()
}
async function projectOpenChat(p,id){
  if(offlineDemoActive()||!projectMode||!token||!projectDraftNavigation())return;
  const run=projectBegin();projectClearHistory();projectChatRail();projectStatus('Se încarcă istoricul…');
  try{
    if(!projectId(p)||!projectId(id)||p!==projectSelected||!projectChats.has(id))throw Error('NOT_FOUND');
    const old=projectChats.get(id);
    const j=await projectGet(run,'/api/projects/'+p+'/conversations/'+id);
    if(!projectCurrent(run))return;
    projectValidateHistory(j,p,id,old);
    projectRenderHistory(j,id);
    if(projectAppendConflict&&projectAppendConflict.project===p&&projectAppendConflict.cid===id&&projectAppendConflict.session===token){
      projectAppendConflict=null;projectCreateControls()
    }
  }catch(e){projectFailure(run,e)}
}
function projectShell(active,restoreLegacy){
  if(offlineDemoActive())return;
  for(const id of ['project-sidebar','project-workspace']){$(id).hidden=!active;$(id).inert=!active}
  for(const id of ['legacy-navigation','legacy-workspace']){$(id).hidden=active||!restoreLegacy;$(id).inert=active||!restoreLegacy}
  $('projects-nav').className='navitem'+(active?' active':'');
  $('legacy-nav').className='navitem'+(active?'':' active');
  if(active){$('projects-nav').setAttribute('aria-current','page');$('legacy-nav').removeAttribute('aria-current')}
  else{$('legacy-nav').setAttribute('aria-current','page');$('projects-nav').removeAttribute('aria-current')}
  document.body.classList.toggle('project-workspace',active)
}
function projectEnter(){
  // Re-selecting this workspace is not an inventory reload. The explicit
  // Reîncarcă control remains available when a fresh list is needed.
  if(projectMode||selectedOfflineRestricted()||offlineDemoActive()||!token||!projectDraftNavigation())return;
  // Do not cancel or restart an engine mission. Remove its UI selection so
  // legacy pollers cannot publish a global detail into the project view.
  selected=null;activeMission=null;configMission=null;manualTask=null;editingTask=null;
  hideAgent();$('agent-detail').hidden=true;$('manual').hidden=true;
  $('detail').hidden=true;
  // Clear the previously selected legacy history, not its form/settings or
  // backend mission. Opening Legacy again requires its ordinary fresh read.
  for(const id of ['missions','agent-list','mode','title','goal-full','status','count','mission-models','tasks','files','events',
      'agent-title','agent-status','agent-reason','agent-director-label','agent-objective','agent-usage','agent-evidence',
      'agent-diagnostics','agent-reviews','agent-report','agent-events'])$(id).replaceChildren();
  $('bar').style.width='0%';
  $('manual-prompt').value='';$('manual-answer').value='';
  $('error').hidden=true;$('error').textContent='';
  if($('params-dialog').open)$('params-dialog').close();
  projectMode=true;projectShell(true,false);return projectReload()
}
function projectExit(){
  if(!projectDraftNavigation())return false;
  projectInvalidate();projectClearAll();projectMode=false;projectShell(false,true);return true
}
function projectSessionClear(){
  if(typeof budgetClear==='function')budgetClear();
  projectCreateSessionClear();
  const wasProject=projectMode;
  projectInvalidate();projectMode=false;projectClearAll();
  if(wasProject&&!offlineDemoActive())projectShell(false,false)
}
$('projects-nav').onclick=projectEnter;
$('project-refresh').onclick=projectReload;
$('legacy-nav').onclick=()=>{if(token&&!offlineDemoActive())compose()};

// NZ466: browser-local synthetic reference only. No server artifact or generic export.
let offlineIsaView=null;
const offlineIsaCsv='# SYNTHETIC_ISA_REFERENCE; dry standard atmosphere; no measurements; T0=288.15 K; p0=101325 Pa; lapse=0.0065 K/m; g=9.80665 m/s^2; R=287.05287 J/(kg K)\r\n'+
  'altitude_m,density_kg_m3\r\n0,1.2250\r\n1000,1.1116\r\n2000,1.0065\r\n';
function offlineIsaCurrent(v){
  return !(typeof pumpInputRestricted==='function'&&pumpInputRestricted())&&!(typeof pumpResultRestricted==='function'&&pumpResultRestricted())&&!(typeof researchResultRestricted==='function'&&researchResultRestricted())&&!!v&&v===offlineIsaView&&identity.offlineDemo==='1'&&offlineDemoActive()&&!projectMode&&
    !Object.prototype.hasOwnProperty.call(identity,'projectRegisterFixture')&&identity.projectCreateFixture!=='1'&&identity.projectAppendFixture!=='1'&&identity.projectDraftFixture!=='1'&&identity.budgetPreviewFixture!=='1'&&
    !!token&&token===v.session&&!pairingInvalid&&document.querySelector('body > main')===v.main&&
    !v.main.hidden&&!v.main.inert&&v.main.isConnected===true&&v.button.parentNode===v.main&&
    v.result.parentNode===v.main&&v.save.parentNode===v.main&&$('emergency-stop')===v.stop
}
function offlineIsaReady(v){
  return offlineIsaCurrent(v)&&!!v.stop&&!v.stop.disabled&&!stopPending&&projectCreateStopReady===true
}
function offlineIsaRelease(v,expected=v.url){
  if(v.url===null||v.url!==expected)return;
  clearTimeout(v.revokeTimer);
  const url=v.url;v.url=null;
  try{URL.revokeObjectURL(url)}catch{}
}
function offlineIsaClear(){
  const v=offlineIsaView;if(!v)return;
  offlineIsaView=null;
  if(v.flight){v.flight.abort();v.flight=null}
  offlineIsaRelease(v);
  if(v.save.parentNode===v.main&&v.main.isConnected===true){v.save.hidden=true;v.save.disabled=true}
}
async function offlineIsaDownload(v,event){
  if(event?.isTrusted!==true||!offlineIsaReady(v)||!v.calculated||v.save.hidden||v.save.disabled||v.flight)return;
  if(typeof Blob!=='function'||typeof URL==='undefined'||typeof URL.createObjectURL!=='function'||typeof URL.revokeObjectURL!=='function'||
    typeof performance==='undefined'||typeof performance.now!=='function'){offlineIsaClear();return}
  const link=document.createElement('a');
  if(typeof link.download!=='string'){offlineIsaClear();return}
  offlineIsaRelease(v);
  const controller=v.flight=new AbortController();
  const expires=performance.now()+3000;
  const current=()=>offlineIsaReady(v)&&v.flight===controller&&!controller.signal.aborted&&performance.now()<expires;
  v.save.disabled=true;
  const deadline=setTimeout(()=>{if(v===offlineIsaView&&v.flight===controller)offlineIsaClear()},3000);
  let reader=null,initiated=false;
  try{
    const r=await fetch('/api/security/status',{signal:controller.signal,cache:'no-store',redirect:'error',
      headers:{'X-Studio-Token':v.session}});
    if(!current())return;
    if(r.status===403){checkSessionResponse(r,null,v.session);return}
    if(r.status!==200||!r.ok||!r.body)throw Error('HOLD');
    // Actual authority.status() positive shape: stopped, pending, available.
    // Bound the bytes before decoding; exact positive wire shape also rejects
    // duplicate keys, unknowns, nonzero pending work and STOP_REQUESTED.
    reader=r.body.getReader();
    let raw='',size=0;
    for(;;){
      const part=await reader.read();
      if(!current())return;
      if(part.done)break;
      if(!(part.value instanceof Uint8Array)||!part.value.length||(size+=part.value.length)>256)throw Error('HOLD');
      for(const byte of part.value){if(byte>127)throw Error('HOLD');raw+=String.fromCharCode(byte)}
    }
    if(!/^\{\s*"stopped"\s*:\s*false\s*,\s*"pending"\s*:\s*0\s*,\s*"available"\s*:\s*true\s*\}$/.test(raw)||!current())throw Error('HOLD');
    const blob=new Blob([offlineIsaCsv],{type:'text/csv;charset=utf-8'});
    if(blob.size!==offlineIsaCsv.length||blob.size>256||!current())throw Error('HOLD');
    v.url=URL.createObjectURL(blob);
    if(typeof v.url!=='string'||!v.url.startsWith('blob:')||!current())throw Error('HOLD');
    link.href=v.url;link.download='isa-synthetic-reference.csv';
    document.body.append(link);
    if(!current())throw Error('HOLD');
    link.click();initiated=true;
    const downloadedUrl=v.url;v.revokeTimer=setTimeout(()=>offlineIsaRelease(v,downloadedUrl),1000);
  }catch{}finally{
    clearTimeout(deadline);
    if(!initiated)controller.abort();
    if(reader){try{Promise.resolve(reader.cancel()).catch(()=>{})}catch{}try{reader.releaseLock()}catch{}}
    if(link.parentNode)link.remove();
    if(v===offlineIsaView&&v.flight===controller){
      v.flight=null;
      if(initiated&&offlineIsaReady(v))v.save.disabled=false;
      else offlineIsaClear();
    }else if(!initiated)offlineIsaRelease(v)
  }
}
function showOfflineDemo(){
  if(typeof pumpInputRestricted==='function'&&pumpInputRestricted())return;
  if(typeof pumpResultRestricted==='function'&&pumpResultRestricted()||typeof researchResultRestricted==='function'&&researchResultRestricted())return;
  if(typeof softwareResultRestricted==='function'&&softwareResultRestricted())return;
  offlineIsaClear();
  offlineView=true;projectSessionClear();
  selected=null;activeMission=null;configMission=null;manualTask=null;editingTask=null;
  agentSelected=null;agentCurrent=null;
  document.body?.classList?.toggle('project-workspace',false);
  for(const node of document.querySelectorAll('body > aside')){node.hidden=true;node.inert=true}
  const main=document.querySelector('body > main');
  const button=document.createElement('button'), result=document.createElement('pre'), save=document.createElement('button');
  save.type='button';save.textContent='Salvează referința ISA (CSV, sintetic)';save.hidden=true;save.disabled=true;
  const view=offlineIsaView={main,button,result,save,stop:$('emergency-stop'),session:token,calculated:false,flight:null,url:null};
  save.onclick=event=>offlineIsaDownload(view,event);
  const priorHold=projectCreateLockWarning?'HOLD · operație fixture anterioară neconfirmată. Verifică manual datele inițiale; nu retrimite.':'';
  const demoText=text=>[priorHold,text].filter(Boolean).join('\n');
  result.textContent=priorHold;
  button.textContent='Demo ISA · Restricted · Learning OFF · Free-only';
  const calculationCurrent=()=>view===offlineIsaView&&token===view.session&&!!token&&!pairingInvalid&&
    document.querySelector('body > main')===main&&!main.hidden&&!main.inert&&
    Array.from(main.children).includes(button)&&Array.from(main.children).includes(result);
  button.onclick=async()=>{
    if(!calculationCurrent())return;
    button.disabled=true;
    result.textContent=demoText('Verificare autoritate');
    try{
      const state=await api('/api/security/status');
      if(!calculationCurrent())return;
      if(state.available!==true||state.stopped!==false||stopPending||$('emergency-stop').disabled)
        throw Error('STOP');
      const densities=[];
      const rows=[0,1000,2000].map(h=>{
        const t=288.15-0.0065*h;
        const p=101325*(t/288.15)**(9.80665/(287.05287*0.0065));
        const density=(p/(287.05287*t)).toFixed(4);densities.push(density);
        return h+' m · '+density+' kg/m³';
      });
      result.textContent=demoText(['ISA sintetic · fără măsurători',...rows].join('\n'));
      if(offlineIsaReady(view)&&densities.join(',')==='1.2250,1.1116,1.0065'){
        view.calculated=true;save.hidden=false;save.disabled=false
      }
    }catch{if(calculationCurrent())result.textContent=demoText('Demo blocat')}
  };
  main.replaceChildren(main.querySelector('header'),button,result,save);
  main.inert=false;main.hidden=false;
}

// Pairing is the sole unauthenticated UI request; no storage or automatic retries.
$('pairing-form').onsubmit=async ev=>{
  ev.preventDefault();if(selectedOfflineRestricted()){
    $('pairing-code').value='';$('pairing-status').textContent='HOLD · fixture privat, asocierea este furnizată independent.';return
  }
  if(pairingBusy||token||pairingInvalid)return;
  const input=$('pairing-code'),button=$('pairing-submit');
  let code=input.value;input.value='';
  pairingBusy=true;button.disabled=true;
  try{
    if(!/^[A-Za-z0-9_-]{22}$/.test(code))throw Error('Invalid');
    const r=await fetch('/api/security/pair',{method:'POST',cache:'no-store',credentials:'omit',
      redirect:'error',headers:{'Content-Type':'application/json'},body:JSON.stringify({code})});
    const result=await r.json();
    if(!r.ok||!result||Object.keys(result).length!==1||typeof result.token!=='string'||!/^[A-Za-z0-9_-]{43}$/.test(result.token))throw Error('Rejected');
    if(pairingInvalid)throw Error('Closed');
    token=result.token;$('pairing-panel').hidden=true;
    if(offlineDemoActive()){
      showOfflineDemo();observeStop(false);return;
    }
    for(const node of document.querySelectorAll('body > aside, body > main')){node.inert=false;node.hidden=false}
    if(!projectHandoffPresented){refreshProviders().catch(err);refreshMissions().catch(err)}observeStop(false);
  }catch{
    $('pairing-status').textContent='Asociere nereușită sau răspuns pierdut. Cere manual un cod nou în consolă.';
  }finally{code='';pairingBusy=false;button.disabled=false}
};
window.addEventListener('pagehide',()=>{if(typeof pumpInputRestricted==='function'&&pumpInputRestricted())pumpInputInvalidate();else if(typeof pumpResultRestricted==='function'&&pumpResultRestricted())pumpResultInvalidate();else if(typeof researchResultRestricted==='function'&&researchResultRestricted())researchResultInvalidate();else if(typeof softwareResultRestricted==='function'&&softwareResultRestricted())softwareResultInvalidate();else if(typeof selectedOfflineRestricted==='function'&&selectedOfflineRestricted())selectedOfflineInvalidate();token=null;pairingInvalid=true;cancelObservation();if(typeof offlineIsaClear==='function')offlineIsaClear();if(typeof projectSessionClear==='function')projectSessionClear()});
window.addEventListener('pageshow',event=>{if(event.persisted)lockSession()});

// NZ503 private candidate surface. The actual isolated HTTP server still
// refuses shell/static routes. A trusted in-process presentation harness may
// mount the already-paired lexical session; this code never mints a token.
const selectedOfflineNames=Object.freeze({
  parameters:['parameters.json','application/json; charset=utf-8'],
  wind:['wind.csv','text/csv; charset=utf-8'],
  report:['report.md','text/markdown; charset=utf-8']
});
const selectedOfflineReceipt=Object.freeze({
  status:'completed_unreviewed',execution:'TERMINAL_NO_FURTHER_DISPATCH',mode:'demo',
  operational_authority:false,events:15,receipts:3,used:{steps:3,tool:2,local:0,cloud:0},
  artifacts:['parameters.json','wind.csv','report.md']
});
const selectedOfflineIds=['panel','rail','scope','handle','confirm','run','verify','status','values','parameters','wind','report'];
let selectedOfflineView=null,selectedOfflineFlight=null,selectedOfflineAttempted=false,
    selectedOfflineUncertain=false,selectedOfflineVerified=false,selectedOfflineClosed=false;
let selectedOfflineUrls=new Set();
function selectedOfflineMarker(){
  const ds=document.documentElement.dataset;
  return selectedOfflinePresented&&!pumpInputRestricted()&&!pumpResultRestricted()&&!researchResultRestricted()&&!softwareResultRestricted()&&!selectedOfflineClosed&&ds===identity&&
    selectedOfflineInitial[0]==='1'&&selectedOfflineInitial.slice(1).every(projectId)&&
    selectedOfflineKeys.every((k,i)=>ds[k]===selectedOfflineInitial[i])&&
    !['offlineDemo','budgetPreviewFixture','budgetPreviewKind','projectMissionHandoffFixture','projectCreateFixture',
      'projectAppendFixture','projectDraftFixture','projectContextFixture','projectGoalPreflightFixture','projectRegisterFixture','projectFileTreeFixture','projectFileTextPreviewFixture']
      .some(k=>Object.prototype.hasOwnProperty.call(ds,k))
}
function selectedOfflineNodes(){
  const pairs=selectedOfflineIds.map(k=>[k,$('selected-offline-'+k)]);
  return pairs.every(([,n])=>n&&n.isConnected)?Object.fromEntries(pairs):null
}
function selectedOfflineCurrent(){
  const v=selectedOfflineView,n=selectedOfflineNodes();
  return !!v&&!!n&&selectedOfflineMarker()&&!pairingInvalid&&!!token&&token===v.session&&
    !stopPending&&!v.stop.disabled&&!document.hidden&&v.main.isConnected&&v.header.isConnected&&
    v.header.parentNode===v.main&&n.panel.parentNode===v.main&&!v.main.hidden&&!v.main.inert&&
    !n.panel.hidden&&!n.panel.inert&&$('emergency-stop')===v.stop&&selectedOfflineIds.every(k=>n[k]===v.nodes[k])
}
function selectedOfflineRevoke(){
  for(const url of selectedOfflineUrls){try{URL.revokeObjectURL(url)}catch(_){}}
  selectedOfflineUrls.clear()
}
function selectedOfflineAbort(){
  const op=selectedOfflineFlight;selectedOfflineFlight=null;
  if(op){clearTimeout(op.timer);op.controller.abort();if(op.write)selectedOfflineUncertain=true}
  selectedOfflineVerified=false;selectedOfflineRevoke();
  for(const n of [selectedOfflineView?.nodes,selectedOfflineNodes()]){
    if(n){n.handle.value='';n.confirm.checked=false;n.values.replaceChildren()}
  }
}
function selectedOfflineControls(message){
  const n=selectedOfflineView?.nodes||selectedOfflineNodes();
  if(!n)return;
  const ready=selectedOfflineCurrent(),busy=!!selectedOfflineFlight,canRun=ready&&!busy&&!selectedOfflineAttempted&&!selectedOfflineUncertain;
  if(!canRun){n.handle.value='';n.confirm.checked=false}
  n.handle.disabled=!canRun;n.confirm.disabled=!canRun||!projectId(n.handle.value);
  n.run.disabled=!canRun||!projectId(n.handle.value)||n.confirm.checked!==true;
  n.verify.disabled=!ready||busy;
  for(const key of Object.keys(selectedOfflineNames))n[key].disabled=!ready||busy||!selectedOfflineVerified;
  if(message!==undefined)n.status.textContent=message;
  else if(!ready)n.status.textContent='HOLD · contextul nu mai este confirmat. Nu retrimite.';
  else if(selectedOfflineUncertain&&!busy)n.status.textContent='UNCERTAIN · verifică manual rezultatul. Nu retrimite.';
}
function selectedOfflineInvalidate(){
  selectedOfflineClosed=true;selectedOfflineAbort();if(selectedOfflineView)selectedOfflineView.nodes.scope.textContent='';selectedOfflineControls('HOLD · context invalidat. O încercare nu se repetă.');
  // Even if controls were detached, wipe their previous input and values;
  // STOP in the existing header stays available independently.
}
function selectedOfflineMount(){
  if(selectedOfflineView||!selectedOfflineMarker()||pairingInvalid||typeof token!=='string'||
    !/^[A-Za-z0-9_-]{43}$/.test(token)||typeof MutationObserver!=='function'||document.hidden)return false;
  const nodes=selectedOfflineNodes(),main=document.querySelector('main'),aside=document.querySelector('aside'),
    header=main?.querySelector('header'),stop=$('emergency-stop');
  if(!nodes||!main||!aside||!header||!stop||nodes.panel.parentNode!==main||nodes.rail.parentNode!==aside||
    stopPending||stop.disabled)return false;
  selectedOfflineView={nodes,main,aside,header,stop,session:token,scope:selectedOfflineInitial.slice(1)};
  // Preserve the actual shell/header and typography, isolate one panel and
  // a static rail; never navigate into another project, legacy, lab or settings.
  for(const child of main.children){const keep=child===header||child===nodes.panel;child.hidden=!keep;child.inert=!keep}
  for(const child of aside.children){const keep=child===nodes.rail||['brand','brand-origin'].includes(child.className);child.hidden=!keep;child.inert=!keep}
  main.hidden=aside.hidden=false;main.inert=aside.inert=false;
  const [p,c,mid]=selectedOfflineView.scope;nodes.scope.textContent='P '+p.slice(0,8)+' · C '+c.slice(0,8)+' · MID '+mid.slice(0,8);
  $('pairing-panel').hidden=true;$('security-state').textContent='Fixture selectat · START operațional indisponibil';
  selectedOfflineControls('Demo pregătit; autorizează o singură încercare sau verifică manual.');
  return selectedOfflineCurrent()
}
function selectedOfflineOpCurrent(op){
  return selectedOfflineFlight===op&&!op.controller.signal.aborted&&selectedOfflineCurrent()
}
async function selectedOfflineBytes(r,op,limit,mime,filename){
  const length=r.headers?.get('Content-Length');
  if(r.status!==200||!r.ok||r.redirected===true||
    r.headers?.get('Content-Type')!==mime||typeof length!=='string'||!/^[1-9][0-9]{0,4}$/.test(length)||
    Number(length)>limit||!r.body||typeof r.body.getReader!=='function'||
    (filename!==undefined?r.headers?.get('Content-Disposition')!=='attachment; filename="'+filename+'"':
      r.headers?.get('Content-Disposition')!==null))throw Error('HOLD');
  const want=Number(length),bytes=new Uint8Array(want),reader=r.body.getReader();let size=0,done=false;
  try{
    while(!done){
      const part=await reader.read();if(!selectedOfflineOpCurrent(op))throw Error('HOLD');
      done=part.done===true;if(done)break;
      if(!(part.value instanceof Uint8Array)||!part.value.byteLength||size+part.value.byteLength>want)throw Error('HOLD');
      bytes.set(part.value,size);size+=part.value.byteLength
    }
    if(size!==want||!selectedOfflineOpCurrent(op))throw Error('HOLD');
    const text=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(bytes);
    if(text.includes('\u0000'))throw Error('HOLD');
    return {bytes,text}
  }finally{
    if(!done){try{Promise.resolve(reader.cancel()).catch(()=>{})}catch(_){}}
    reader.releaseLock()
  }
}
function selectedOfflineShow(n,verified){
  n.values.replaceChildren(el('div','completed_unreviewed','state'),el('div','15 evenimente · 3 receipt-uri'),
    el('div','3 pași · 2 instrumente · 0 modele'),el('div','Execuție închisă; nerevizuită științific.','muted'));
  n.status.textContent=verified?'Verificare istorică pozitivă · descărcările fixe sunt disponibile.':
    'Receipt pozitiv; verifică manual înainte de descărcări.'
}
async function selectedOfflineRequest(kind){
  if(!selectedOfflineCurrent()||selectedOfflineFlight)return;
  const n=selectedOfflineView.nodes,write=kind==='run',verify=kind==='verify',
    artifact=Object.prototype.hasOwnProperty.call(selectedOfflineNames,kind)?selectedOfflineNames[kind]:null;
  if(!write&&!verify&&!artifact)return;
  if(write&&(selectedOfflineAttempted||selectedOfflineUncertain||n.run.disabled||!projectId(n.handle.value)||n.confirm.checked!==true))return;
  if(artifact&&(!selectedOfflineVerified||n[kind].disabled))return;
  if(verify&&n.verify.disabled)return;
  let body=write?JSON.stringify({consent_handle:n.handle.value}):undefined;
  if(write){selectedOfflineAttempted=true;selectedOfflineUncertain=true}
  n.handle.value='';n.confirm.checked=false;
  if(!artifact){selectedOfflineVerified=false;n.values.replaceChildren()}
  const op=selectedOfflineFlight={controller:new AbortController(),write};
  op.timer=setTimeout(()=>{
    if(selectedOfflineFlight!==op)return;
    selectedOfflineAbort();selectedOfflineControls(write?'UNCERTAIN · timeout. Verifică manual; nu retrimite.':'HOLD · verificare expirată.')
  },write?185000:10000);
  selectedOfflineControls(write?'Execuție solicitată · STOP rămâne accesibil.':'Verificare în curs…');
  const [p,c,mid]=selectedOfflineView.scope;
  const path='/api/projects/'+p+'/conversations/'+c+'/missions/'+mid+'/offline-demo'+(artifact?'/artifacts/'+artifact[0]:'');
  try{
    const options={signal:op.controller.signal,cache:'no-store',redirect:'error',headers:{'X-Studio-Token':selectedOfflineView.session}};
    if(write){options.method='POST';options.headers['Content-Type']='application/json';options.body=body}
    const pending=fetch(path,options);body='';if(write)delete options.body;
    const r=await pending;if(!selectedOfflineOpCurrent(op))throw Error('HOLD');
    const payload=await selectedOfflineBytes(r,op,artifact?65536:4096,artifact?artifact[1]:'application/json; charset=utf-8',artifact?.[0]);
    if(!selectedOfflineOpCurrent(op))throw Error('HOLD');
    if(artifact){
      const url=URL.createObjectURL(new Blob([payload.bytes],{type:artifact[1]}));selectedOfflineUrls.add(url);
      const a=el('a');a.href=url;a.download=artifact[0];
      try{
        if(typeof url!=='string'||!url.startsWith('blob:')||!selectedOfflineOpCurrent(op))throw Error('HOLD');
        document.body.append(a);a.click()
      }finally{
        a.remove();setTimeout(()=>{if(selectedOfflineUrls.delete(url))URL.revokeObjectURL(url)},1000)
      }
      n.status.textContent='Fișier verificat · '+artifact[0];
    }else{
      // Exact ordered canonical server shape rejects duplicate keys, aliases,
      // non-true typed counters, extra IDs/paths and any untrusted text.
      if(payload.text!==JSON.stringify(selectedOfflineReceipt))throw Error('HOLD');
      selectedOfflineAttempted=true;selectedOfflineUncertain=false;selectedOfflineVerified=verify;
      selectedOfflineShow(n,verify)
    }
  }catch(_){
    if(selectedOfflineOpCurrent(op)){
      selectedOfflineVerified=false;n.values.replaceChildren();
      n.status.textContent=write?'UNCERTAIN · verifică manual rezultatul; nu retrimite.':'HOLD · rezultat sau fișier indisponibil.'
    }
  }finally{
    body='';
    if(selectedOfflineFlight===op){
      if(!selectedOfflineOpCurrent(op)){selectedOfflineAbort();selectedOfflineControls()}
      else{clearTimeout(op.timer);selectedOfflineFlight=null;selectedOfflineControls()}
    }
  }
}
if(selectedOfflinePresented){
  $('pairing-form').hidden=true;$('pairing-status').textContent='HOLD · prezentare privată; sesiune asociată independent necesară.';
  const n=selectedOfflineNodes();
  if(n){
    n.handle.oninput=()=>{n.confirm.checked=false;selectedOfflineControls()};
    n.confirm.onchange=()=>selectedOfflineControls();
    n.run.onclick=()=>selectedOfflineRequest('run');
    n.verify.onclick=()=>selectedOfflineRequest('verify');
    for(const key of Object.keys(selectedOfflineNames))n[key].onclick=()=>selectedOfflineRequest(key)
  }
  if(typeof MutationObserver==='function'){
    new MutationObserver(records=>{
      if(!selectedOfflineView)return;
      if(records.some(r=>r.target===document.documentElement&&r.attributeName?.startsWith('data-'))||!selectedOfflineCurrent()){
        if(!document.hidden)selectedOfflineInvalidate()
      }
    }).observe(document.documentElement,{subtree:true,childList:true,attributes:true,attributeFilter:[
      'data-selected-offline-fixture','data-selected-offline-project','data-selected-offline-conversation','data-selected-offline-mid',
      'data-offline-demo','data-budget-preview-fixture','data-budget-preview-kind','data-project-mission-handoff-fixture',
      'data-project-create-fixture','data-project-append-fixture','data-project-draft-fixture','data-project-context-fixture',
      'data-project-goal-preflight-fixture','data-project-register-fixture','data-selected-software-fixture','data-selected-software-project','data-selected-software-conversation','data-selected-software-mid','hidden','inert']})
  }
  document.addEventListener('visibilitychange',()=>{
    if(document.hidden){selectedOfflineAbort();selectedOfflineControls('HOLD · vizualizare ascunsă. Nu retrimite.')}
    else if(selectedOfflineView)selectedOfflineControls('Verifică manual rezultatul dacă încercarea a fost efectuată.')
  })
}

// NZ523 private read-only result. The ordinary server never serves this shell.
// Only an already-paired lexical session supplied by the trusted harness may mount.
const softwareResultNames=Object.freeze({
  validator:Object.freeze(['validator.py','text/plain; charset=utf-8',5653,'4b2b5798be45b379679009491395737a2803233b0422a630f181155fed3400ae']),
  tests:Object.freeze(['test_validator.py','text/plain; charset=utf-8',6415,'487974f6a4dd333cbf9a9c44c5e925aabfe40e1bfb51c26be76ef69aa3ab2d12']),
  readme:Object.freeze(['README.md','text/markdown; charset=utf-8',2135,'24c4be5bce1f2eda974971a6aafb61aabb6b61be710a7bff15965b018c14cd8c']),
  verification:Object.freeze(['verification.json','application/json; charset=utf-8',1245,'4ce7517f2ecb8a301e09a57357b8408953c70a6dcd3c20043c810c614e8a01cc'])
});
const softwareResultReceipt=JSON.stringify({
  status:'ARTIFACTS_VERIFIED_CLI_HOLD',execution:'PAUSED_NO_FURTHER_DISPATCH',mode:'demo',
  operational_authority:false,events:7,receipts:1,used:{steps:1,tool:1,local:0,cloud:0},
  artifacts:['validator.py','test_validator.py','README.md','verification.json'],captured_files:6
});
const softwareResultIds=['panel','rail','scope','verify','status','values',...Object.keys(softwareResultNames)];
let softwareResultView=null,softwareResultFlight=null,softwareResultVerified=false,softwareResultClosed=false;
const softwareResultUrls=new Map();
function softwareResultMarker(){
  const ds=document.documentElement.dataset;
  return softwareResultInitialValid&&!pumpInputRestricted()&&!pumpResultRestricted()&&!researchResultRestricted()&&!softwareResultClosed&&document.documentElement===softwareResultRoot&&ds===identity&&
    softwareResultKeys.every((k,i)=>ds[k]===softwareResultInitial[i])&&
    !softwareResultConflictKeys.some(k=>Object.prototype.hasOwnProperty.call(ds,k))
}
function softwareResultNodes(){
  const pairs=softwareResultIds.map(k=>[k,$('selected-software-'+k)]);
  return pairs.every(([,n])=>n&&n.isConnected)?Object.fromEntries(pairs):null
}
function softwareResultWithin(node,parent){
  for(let n=node;n;n=n.parentNode)if(n===parent)return true;
  return false
}
function softwareResultCurrent(){
  const v=softwareResultView,n=softwareResultNodes();
  return !!v&&!!n&&softwareResultMarker()&&!pairingInvalid&&!projectMode&&typeof token==='string'&&token===v.session&&
    !stopPending&&!v.stop.disabled&&!document.hidden&&v.main.isConnected&&v.aside.isConnected&&v.header.isConnected&&v.stop.isConnected&&
    document.querySelector('main')===v.main&&document.querySelector('aside')===v.aside&&
    v.header.parentNode===v.main&&n.panel.parentNode===v.main&&n.rail.parentNode===v.aside&&
    !v.header.hidden&&!v.header.inert&&!v.stop.hidden&&!v.stop.inert&&!v.main.hidden&&!v.main.inert&&!v.aside.hidden&&!v.aside.inert&&!n.panel.hidden&&!n.panel.inert&&!n.rail.hidden&&!n.rail.inert&&
    $('emergency-stop')===v.stop&&softwareResultWithin(v.stop,v.header)&&softwareResultIds.every(k=>n[k]===v.nodes[k])&&
    softwareResultWithin(n.scope,n.rail)&&softwareResultIds.filter(k=>!['panel','rail','scope'].includes(k)).every(k=>softwareResultWithin(n[k],n.panel))&&
    Array.from(v.main.children).every(x=>x===v.header||x===n.panel||x.hidden&&x.inert)&&
    Array.from(v.aside.children).every(x=>x===n.rail||['brand','brand-origin'].includes(x.className)||x.hidden&&x.inert)
}
function softwareResultRevoke(){
  for(const [url,timer] of softwareResultUrls){clearTimeout(timer);try{URL.revokeObjectURL(url)}catch(_){}}
  softwareResultUrls.clear()
}
function softwareResultAbort(){
  const op=softwareResultFlight;softwareResultFlight=null;
  if(op){clearTimeout(op.timer);op.controller.abort()}
  softwareResultVerified=false;softwareResultRevoke();
  for(const n of [softwareResultView?.nodes,softwareResultNodes()])if(n){
    n.values.replaceChildren();n.verify.disabled=true;
    for(const k of Object.keys(softwareResultNames))n[k].disabled=true
  }
}
function softwareResultControls(message){
  const n=softwareResultView?.nodes||softwareResultNodes();if(!n)return;
  const ready=softwareResultCurrent(),busy=!!softwareResultFlight;
  n.verify.disabled=!ready||busy;
  for(const k of Object.keys(softwareResultNames))n[k].disabled=!ready||busy||!softwareResultVerified;
  if(message!==undefined)n.status.textContent=message;
  else if(!ready)n.status.textContent='HOLD · contextul nu mai este confirmat.'
}
function softwareResultInvalidate(){
  softwareResultClosed=true;softwareResultAbort();
  if(softwareResultView)softwareResultView.nodes.scope.textContent='';
  softwareResultControls('HOLD · context invalidat. Nicio reluare automată.')
}
function softwareResultMount(){
  if(softwareResultView||!softwareResultMarker()||pairingInvalid||typeof token!=='string'||
    !/^[A-Za-z0-9_-]{43}$/.test(token)||typeof MutationObserver!=='function'||document.hidden||
    typeof crypto==='undefined'||typeof crypto.subtle?.digest!=='function')return false;
  const nodes=softwareResultNodes(),main=document.querySelector('main'),aside=document.querySelector('aside'),
    header=main?.querySelector('header'),stop=$('emergency-stop');
  if(!nodes||!main||!aside||!header||!stop||nodes.panel.parentNode!==main||nodes.rail.parentNode!==aside||
    stopPending||stop.disabled||projectMode)return false;
  softwareResultView={nodes,main,aside,header,stop,session:token,scope:softwareResultInitial.slice(1)};
  for(const child of main.children){const keep=child===header||child===nodes.panel;child.hidden=!keep;child.inert=!keep}
  for(const child of aside.children){const keep=child===nodes.rail||['brand','brand-origin'].includes(child.className);child.hidden=!keep;child.inert=!keep}
  main.hidden=aside.hidden=false;main.inert=aside.inert=false;
  $('pairing-panel').hidden=true;$('security-state').textContent='Fixture SOFTWARE · execuție blocată';
  softwareResultControls('Verifică manual rezultatul; nu se pornește nicio execuție.');
  if(!softwareResultCurrent()){softwareResultInvalidate();return false}
  return true
}
function softwareResultOpCurrent(op){
  return softwareResultFlight===op&&!op.controller.signal.aborted&&softwareResultCurrent()
}
async function softwareResultBytes(r,op,artifact){
  const length=r.headers?.get('Content-Length'),mime=artifact?artifact[1]:'application/json; charset=utf-8';
  if(r.status!==200||r.ok!==true||r.redirected!==false||r.headers?.get('Content-Type')!==mime||
    typeof length!=='string'||!/^[1-9][0-9]{0,4}$/.test(length)||Number(length)>(artifact?16384:4096)||
    artifact&&Number(length)!==artifact[2]||!r.body||typeof r.body.getReader!=='function'||
    (artifact?r.headers?.get('Content-Disposition')!=='attachment; filename="'+artifact[0]+'"':
      r.headers?.get('Content-Disposition')!==null))throw Error('HOLD');
  const want=Number(length),bytes=new Uint8Array(want),reader=r.body.getReader();let size=0,done=false;
  try{
    while(!done){
      const part=await reader.read();if(!softwareResultOpCurrent(op))throw Error('HOLD');
      if(!part||typeof part.done!=='boolean')throw Error('HOLD');
      done=part.done;if(done)break;
      if(!(part.value instanceof Uint8Array)||!part.value.byteLength||size+part.value.byteLength>want)throw Error('HOLD');
      bytes.set(part.value,size);size+=part.value.byteLength
    }
    if(size!==want||!softwareResultOpCurrent(op))throw Error('HOLD');
    const text=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(bytes);
    if(text.includes('\u0000')||text.charCodeAt(0)===0xfeff)throw Error('HOLD');
    return {bytes,text}
  }finally{
    if(!done){try{Promise.resolve(reader.cancel()).catch(()=>{})}catch(_){}}
    reader.releaseLock()
  }
}
function softwareResultShow(n){
  n.values.replaceChildren(el('div','Sursă și oracole verificate · CLI neexecutat','state'),
    el('div','1 pas · 1 instrument · 0 modele'),el('div','7 evenimente · 1 dovadă'),
    el('div','4 accesibile · 6 capturate'),el('div','Execuție închisă · fixture sintetic.','muted'));
  n.status.textContent='Verificare istorică pozitivă · descărcări disponibile.'
}
async function softwareResultRequest(kind,event){
  if(event?.isTrusted!==true||!softwareResultCurrent()||softwareResultFlight)return;
  const n=softwareResultView.nodes,verify=kind==='verify',
    artifact=Object.prototype.hasOwnProperty.call(softwareResultNames,kind)?softwareResultNames[kind]:null;
  if(!verify&&!artifact||verify&&n.verify.disabled||artifact&&(!softwareResultVerified||n[kind].disabled))return;
  if(verify){softwareResultVerified=false;n.values.replaceChildren();softwareResultRevoke()}
  const op=softwareResultFlight={controller:new AbortController()};
  op.timer=setTimeout(()=>{
    if(softwareResultFlight!==op)return;
    softwareResultAbort();softwareResultControls('HOLD · verificare expirată. Fără reluare automată.')
  },10000);
  softwareResultControls('Verificare în curs…');
  const [p,c,mid]=softwareResultView.scope;
  const path='/api/projects/'+p+'/conversations/'+c+'/missions/'+mid+'/software-result'+(artifact?'/artifacts/'+artifact[0]:'');
  try{
    const r=await fetch(path,{method:'GET',signal:op.controller.signal,cache:'no-store',redirect:'error',credentials:'omit',
      headers:{'X-Studio-Token':softwareResultView.session}});
    if(!softwareResultOpCurrent(op))throw Error('HOLD');
    const payload=await softwareResultBytes(r,op,artifact);
    if(!softwareResultOpCurrent(op))throw Error('HOLD');
    if(artifact){
      const digest=await crypto.subtle.digest('SHA-256',payload.bytes);
      if(!softwareResultOpCurrent(op)||Object.prototype.toString.call(digest)!=='[object ArrayBuffer]'||digest.byteLength!==32)throw Error('HOLD');
      const hex=Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,'0')).join('');
      if(hex!==artifact[3]||!softwareResultOpCurrent(op))throw Error('HOLD');
      const a=el('a'),url=URL.createObjectURL(new Blob([payload.bytes],{type:artifact[1]}));
      let clicked=false;
      try{
        if(typeof url!=='string'||!url.startsWith('blob:')||!softwareResultOpCurrent(op))throw Error('HOLD');
        softwareResultUrls.set(url,setTimeout(()=>{if(softwareResultUrls.delete(url))URL.revokeObjectURL(url)},1000));
        a.href=url;a.download=artifact[0];document.body.append(a);
        if(!softwareResultOpCurrent(op))throw Error('HOLD');
        a.click();clicked=true
      }finally{
        a.remove();
        if(!clicked||!softwareResultOpCurrent(op)){
          clearTimeout(softwareResultUrls.get(url));softwareResultUrls.delete(url);
          try{URL.revokeObjectURL(url)}catch(_){}
        }
      }
      n.status.textContent='Fișier verificat · '+artifact[0]
    }else{
      if(payload.text!==softwareResultReceipt)throw Error('HOLD');
      softwareResultVerified=true;softwareResultShow(n)
    }
  }catch(_){
    if(softwareResultOpCurrent(op)){softwareResultAbort();softwareResultControls('HOLD · rezultat sau fișier indisponibil.')}
  }finally{
    if(softwareResultFlight===op){
      if(!softwareResultOpCurrent(op)){softwareResultAbort();softwareResultControls()}
      else{clearTimeout(op.timer);softwareResultFlight=null;softwareResultControls()}
    }
  }
}
if(softwareResultPresented){
  $('pairing-form').hidden=true;$('pairing-status').textContent='HOLD · prezentare privată; sesiune asociată independent necesară.';
  const n=softwareResultNodes();
  if(n){
    n.verify.onclick=event=>softwareResultRequest('verify',event);
    for(const k of Object.keys(softwareResultNames))n[k].onclick=event=>softwareResultRequest(k,event)
  }
  document.addEventListener('visibilitychange',()=>{
    if(document.hidden){softwareResultAbort();softwareResultControls('HOLD · vizualizare ascunsă.')}
    else if(softwareResultView)softwareResultControls('Verifică din nou manual rezultatul.')
  })
}


// NZ529 private read-only result. The ordinary server never serves this shell.
// Only an already-paired lexical session supplied by the trusted harness may mount.
const researchResultNames=Object.freeze({
  sources:Object.freeze(['sources.json','application/json',705,'c303fa790ef762624e55e15f52a9e410f5dd00eb60a3e6928fa33ccf51a4a31b']),
  report:Object.freeze(['report.md','text/markdown; charset=utf-8',1282,'569587315f5a18e4807707b65964c11b82b48e057fe4fed5c66d60f9fee261aa']),
  verification:Object.freeze(['verification.json','application/json',1515,'28663df32e2114abc89b787b67f4e1e4a01b15111d8d70cff2f0b878d5331ad8']),
  fixture:Object.freeze(['fixture-response.json','application/json',599,'3eade0e0637a899de7aed0cffbcff14488c7570b6c3f4e2264de30383076bf8b'])
});
const researchResultReceipt=JSON.stringify({
  status:'BIBLIOGRAPHIC_ARTIFACTS_VERIFIED',execution:'PAUSED_NO_FURTHER_DISPATCH',mode:'demo',
  operational_authority:false,evidence_status:'UNVERIFIED_METADATA',scientific_validation:'UNCONFIRMED',
  events:7,receipts:1,used:{steps:1,tool:1,local:0,cloud:0},
  artifacts:['sources.json','report.md','verification.json','fixture-response.json'],captured_files:6
});
const researchResultIds=['panel','rail','scope','verify','status','values',...Object.keys(researchResultNames)];
let researchResultView=null,researchResultFlight=null,researchResultVerified=false,researchResultClosed=false,researchResultExpiry=null;
const researchResultUrls=new Map();
function researchResultMarker(){
  const ds=document.documentElement.dataset;
  return researchResultInitialValid&&!pumpInputRestricted()&&!pumpResultRestricted()&&!researchResultClosed&&document.documentElement===researchResultRoot&&ds===identity&&
    researchResultKeys.every((k,i)=>ds[k]===researchResultInitial[i])&&
    !researchResultConflictKeys.some(k=>Object.prototype.hasOwnProperty.call(ds,k))
}
function researchResultNodes(){
  const pairs=researchResultIds.map(k=>[k,$('selected-research-'+k)]);
  return pairs.every(([,n])=>n&&n.isConnected)?Object.fromEntries(pairs):null
}
function researchResultWithin(node,parent){
  for(let n=node;n;n=n.parentNode)if(n===parent)return true;
  return false
}
function researchResultCurrent(){
  const v=researchResultView,n=researchResultNodes();
  return !!v&&!!n&&researchResultMarker()&&!pairingInvalid&&!projectMode&&typeof token==='string'&&token===v.session&&
    !stopPending&&!v.stop.disabled&&!document.hidden&&v.main.isConnected&&v.aside.isConnected&&v.header.isConnected&&v.stop.isConnected&&
    document.querySelector('main')===v.main&&document.querySelector('aside')===v.aside&&
    v.header.parentNode===v.main&&n.panel.parentNode===v.main&&n.rail.parentNode===v.aside&&
    !v.header.hidden&&!v.header.inert&&!v.stop.hidden&&!v.stop.inert&&!v.main.hidden&&!v.main.inert&&!v.aside.hidden&&!v.aside.inert&&!n.panel.hidden&&!n.panel.inert&&!n.rail.hidden&&!n.rail.inert&&
    $('emergency-stop')===v.stop&&researchResultWithin(v.stop,v.header)&&researchResultIds.every(k=>n[k]===v.nodes[k])&&
    researchResultWithin(n.scope,n.rail)&&researchResultIds.filter(k=>!['panel','rail','scope'].includes(k)).every(k=>researchResultWithin(n[k],n.panel))&&
    Array.from(v.main.children).every(x=>x===v.header||x===n.panel||x.hidden&&x.inert)&&
    Array.from(v.aside.children).every(x=>x===n.rail||['brand','brand-origin'].includes(x.className)||x.hidden&&x.inert)
}
function researchResultRevoke(){
  for(const [url,timer] of researchResultUrls){clearTimeout(timer);try{URL.revokeObjectURL(url)}catch(_){}}
  researchResultUrls.clear()
}
function researchResultAbort(){
  const op=researchResultFlight;researchResultFlight=null;
  if(op){clearTimeout(op.timer);op.controller.abort()}
  researchResultVerified=false;clearTimeout(researchResultExpiry);researchResultExpiry=null;researchResultRevoke();
  for(const n of [researchResultView?.nodes,researchResultNodes()])if(n){
    n.values.replaceChildren();n.verify.disabled=true;
    for(const k of Object.keys(researchResultNames))n[k].disabled=true
  }
}
function researchResultControls(message){
  const n=researchResultView?.nodes||researchResultNodes();if(!n)return;
  const ready=researchResultCurrent(),busy=!!researchResultFlight;
  n.verify.disabled=!ready||busy;
  for(const k of Object.keys(researchResultNames))n[k].disabled=!ready||busy||!researchResultVerified;
  if(message!==undefined)n.status.textContent=message;
  else if(!ready)n.status.textContent='HOLD · contextul nu mai este confirmat.'
}
function researchResultInvalidate(){
  researchResultClosed=true;researchResultAbort();
  if(researchResultView)researchResultView.nodes.scope.textContent='';
  researchResultControls('HOLD · context invalidat. Nicio reluare automată.')
}
function researchResultQuarantine(){
  if(pumpResultView)pumpResultInvalidate();
  cancelObservation();offlineIsaClear();projectSessionClear();budgetClear();
  if(softwareResultView)softwareResultInvalidate();
  if(selectedOfflineView)selectedOfflineInvalidate();
  const main=document.querySelector('main'),aside=document.querySelector('aside');
  for(const node of main?.children||[]){if(node.tagName?.toLowerCase()==='header'||node===main.querySelector('header'))continue;node.hidden=true;node.inert=true}
  for(const node of aside?.children||[]){node.hidden=true;node.inert=true}
  $('pairing-form').hidden=true;$('pairing-status').textContent='HOLD · context privat invalidat.';
  $('security-state').textContent='HOLD · context privat invalidat; execuție blocată.'
}
function researchResultMount(){
  if(researchResultView||!researchResultMarker()||pairingInvalid||typeof token!=='string'||
    !/^[A-Za-z0-9_-]{43}$/.test(token)||typeof MutationObserver!=='function'||document.hidden||
    typeof crypto==='undefined'||typeof crypto.subtle?.digest!=='function')return false;
  const nodes=researchResultNodes(),main=document.querySelector('main'),aside=document.querySelector('aside'),
    header=main?.querySelector('header'),stop=$('emergency-stop');
  if(!nodes||!main||!aside||!header||!stop||nodes.panel.parentNode!==main||nodes.rail.parentNode!==aside||
    stopPending||stop.disabled||projectMode)return false;
  researchResultView={nodes,main,aside,header,stop,session:token,scope:researchResultInitial.slice(1)};
  for(const child of main.children){const keep=child===header||child===nodes.panel;child.hidden=!keep;child.inert=!keep}
  for(const child of aside.children){const keep=child===nodes.rail||['brand','brand-origin'].includes(child.className);child.hidden=!keep;child.inert=!keep}
  main.hidden=aside.hidden=false;main.inert=aside.inert=false;
  $('pairing-panel').hidden=true;$('security-state').textContent='Fixture RESEARCH · execuție blocată';
  researchResultControls('HOLD · verifică manual rezultatul; execuția rămâne blocată.');
  if(!researchResultCurrent()){researchResultInvalidate();return false}
  return true
}
function researchResultOpCurrent(op){
  return researchResultFlight===op&&!op.controller.signal.aborted&&researchResultCurrent()
}
async function researchResultBytes(r,op,artifact){
  const length=r.headers?.get('Content-Length'),mime=artifact?artifact[1]:'application/json; charset=utf-8';
  if(r.status!==200||r.ok!==true||r.redirected!==false||r.headers?.get('Content-Type')!==mime||
    r.headers?.get('Content-Encoding')!==null||r.headers?.get('Content-Range')!==null||
    typeof length!=='string'||!/^[1-9][0-9]{0,4}$/.test(length)||Number(length)>(artifact?16384:4096)||
    artifact&&Number(length)!==artifact[2]||!r.body||typeof r.body.getReader!=='function'||
    (artifact?r.headers?.get('Content-Disposition')!=='attachment; filename="'+artifact[0]+'"':
      r.headers?.get('Content-Disposition')!==null))throw Error('HOLD');
  const want=Number(length),bytes=new Uint8Array(want),reader=r.body.getReader();let size=0,done=false;
  try{
    while(!done){
      const part=await reader.read();if(!researchResultOpCurrent(op))throw Error('HOLD');
      if(!part||typeof part.done!=='boolean')throw Error('HOLD');
      done=part.done;if(done){if(part.value!==undefined)throw Error('HOLD');break;}
      if(!(part.value instanceof Uint8Array)||!part.value.byteLength||size+part.value.byteLength>want)throw Error('HOLD');
      bytes.set(part.value,size);size+=part.value.byteLength
    }
    if(size!==want||!researchResultOpCurrent(op))throw Error('HOLD');
    const text=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(bytes);
    if(text.includes('\u0000')||text.charCodeAt(0)===0xfeff)throw Error('HOLD');
    return {bytes,text}
  }finally{
    if(!done){try{Promise.resolve(reader.cancel()).catch(()=>{})}catch(_){}}
    reader.releaseLock()
  }
}
function researchResultShow(n){
  n.values.replaceChildren(el('div','Integritatea fișierelor · verificată','state'),
    el('div','Identități editor · furnizate din revizuire anterioară'),
    el('div','UNVERIFIED_METADATA · Fără căutare live'),
    el('div','Validare științifică · NECONFIRMATĂ (UNCONFIRMED)'),
    el('div','2 referințe furnizate · rețetă sintetică fixă','muted'),
    el('div','1 pas · 1 instrument · 0 modele'),el('div','7 evenimente · 1 dovadă'),
    el('div','4 accesibile · 6 capturate'),el('div','Pauză · fără dispatch ulterior','muted'));
  n.status.textContent='Verificare istorică pozitivă · descărcări disponibile.'
}
async function researchResultRequest(kind,event){
  if(event?.isTrusted!==true||!researchResultCurrent()||researchResultFlight)return;
  const n=researchResultView.nodes,verify=kind==='verify',
    artifact=Object.prototype.hasOwnProperty.call(researchResultNames,kind)?researchResultNames[kind]:null;
  if(!verify&&!artifact||verify&&n.verify.disabled||artifact&&(!researchResultVerified||n[kind].disabled))return;
  if(verify){researchResultVerified=false;clearTimeout(researchResultExpiry);researchResultExpiry=null;n.values.replaceChildren();researchResultRevoke()}
  const op=researchResultFlight={controller:new AbortController()};
  op.timer=setTimeout(()=>{
    if(researchResultFlight!==op)return;
    researchResultAbort();researchResultControls('HOLD · verificare expirată. Fără reluare automată.')
  },10000);
  researchResultControls('Verificare în curs…');
  const [p,c,mid]=researchResultView.scope;
  const path='/api/projects/'+p+'/conversations/'+c+'/missions/'+mid+'/research-result'+(artifact?'/artifacts/'+artifact[0]:'');
  try{
    const r=await fetch(path,{method:'GET',signal:op.controller.signal,cache:'no-store',redirect:'error',credentials:'omit',
      headers:{'X-Studio-Token':researchResultView.session}});
    if(!researchResultOpCurrent(op))throw Error('HOLD');
    const payload=await researchResultBytes(r,op,artifact);
    if(!researchResultOpCurrent(op))throw Error('HOLD');
    if(artifact){
      const digest=await crypto.subtle.digest('SHA-256',payload.bytes);
      if(!researchResultOpCurrent(op)||Object.prototype.toString.call(digest)!=='[object ArrayBuffer]'||digest.byteLength!==32)throw Error('HOLD');
      const hex=Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,'0')).join('');
      if(hex!==artifact[3]||!researchResultOpCurrent(op))throw Error('HOLD');
      const a=el('a'),url=URL.createObjectURL(new Blob([payload.bytes],{type:artifact[1]}));
      let clicked=false;
      try{
        if(typeof url!=='string'||!url.startsWith('blob:')||!researchResultOpCurrent(op))throw Error('HOLD');
        researchResultUrls.set(url,setTimeout(()=>{if(researchResultUrls.delete(url))URL.revokeObjectURL(url)},1000));
        a.href=url;a.download=artifact[0];document.body.append(a);
        if(!researchResultOpCurrent(op))throw Error('HOLD');
        a.click();clicked=true
      }finally{
        a.remove();
        if(!clicked||!researchResultOpCurrent(op)){
          clearTimeout(researchResultUrls.get(url));researchResultUrls.delete(url);
          try{URL.revokeObjectURL(url)}catch(_){}
        }
      }
      n.status.textContent='Fișier verificat · '+artifact[0]
    }else{
      if(payload.text!==researchResultReceipt)throw Error('HOLD');
      researchResultVerified=true;researchResultShow(n)
      // Local display freshness only; not a claim about the server permit.
      researchResultExpiry=setTimeout(()=>{
        researchResultAbort();researchResultControls('HOLD · verificarea locală a expirat. Verifică manual.')
      },30000)
    }
  }catch(_){
    if(researchResultOpCurrent(op)){researchResultAbort();researchResultControls('HOLD · rezultat sau fișier indisponibil.')}
  }finally{
    if(researchResultFlight===op){
      if(!researchResultOpCurrent(op)){researchResultAbort();researchResultControls()}
      else{clearTimeout(op.timer);researchResultFlight=null;researchResultControls()}
    }
  }
}
if(researchResultPresented){
  $('pairing-form').hidden=true;$('pairing-status').textContent='HOLD · prezentare privată; sesiune asociată independent necesară.';
  const n=researchResultNodes();
  if(n){
    n.verify.onclick=event=>researchResultRequest('verify',event);
    for(const k of Object.keys(researchResultNames))n[k].onclick=event=>researchResultRequest(k,event)
  }
  document.addEventListener('visibilitychange',()=>{
    if(document.hidden){researchResultAbort();researchResultControls('HOLD · vizualizare ascunsă.')}
    else if(researchResultView)researchResultControls('Verifică din nou manual rezultatul.')
  })
}

const pumpResultNames=Object.freeze({
  curve:Object.freeze(['curve.csv','text/csv; charset=utf-8']),
  svg:Object.freeze(['curve.svg','image/svg+xml']),
  report:Object.freeze(['report.md','text/markdown; charset=utf-8']),
  verification:Object.freeze(['verification.json','application/json'])
});
// Exact ordered non-content NZ539 projection; accept dynamic manifest only.
// JSON number lexemes follow the Python wire representation (including .0 and e-07).
function pumpResultParse(raw){
  const n='(?:0|[1-9][0-9]*)(?:\\.[0-9]+)?(?:e[+-][0-9]{2,3})?';
  const prefix='{"status":"PUMP_ARTIFACTS_VERIFIED","execution":"PAUSED_NO_FURTHER_DISPATCH","mode":"demo","operational_authority":false,"evidence_status":"MODEL_ASSUMPTIONS_NOT_MEASURED","measured":false,"events":7,"receipts":1,"used":{"steps":1,"tool":1,"local":0,"cloud":0},"last":';
  if(!raw.startsWith(prefix)||!raw.endsWith(',"captured_files":6}'))throw Error('HOLD');
  const rest=raw.slice(prefix.length),last=rest.match(new RegExp('^\\{"head_m":('+n+'),"hydraulic_w":('+n+'),"shaft_w":('+n+')\\},"artifacts":'));
  if(!last||last.slice(1).some(x=>!Number.isFinite(Number(x))||Number(x)<0))throw Error('HOLD');
  const arr=rest.slice(last[0].length,-',"captured_files":6}'.length),rows=JSON.parse(arr);
  const names=Object.values(pumpResultNames);
  if(!Array.isArray(rows)||rows.length!==names.length||JSON.stringify(rows)!==arr)throw Error('HOLD');
  let sum=0;const manifest={};
  for(let i=0;i<names.length;i++){
    const row=rows[i],key=Object.keys(pumpResultNames)[i];
    if(!row||Object.keys(row).join(',')!=='name,bytes,sha256'||row.name!==names[i][0]||
      !Number.isSafeInteger(row.bytes)||row.bytes<1||row.bytes>16384||
      typeof row.sha256!=='string'||!/^[0-9a-f]{64}$/.test(row.sha256))throw Error('HOLD');
    sum+=row.bytes;manifest[key]=Object.freeze([...names[i],row.bytes,row.sha256])
  }
  if(sum>65536)throw Error('HOLD');
  return Object.freeze({last:Object.freeze(last.slice(1).map(Number)),manifest:Object.freeze(manifest)})
}
let pumpResultManifest=null;
// Inert preference only: exact document_report_templates.PRESETS IDs.
const pumpDocumentStyles=Object.freeze(['classic','minimal_print','technical','sidebar','executive','audit','modern_editorial','compact_engineering']);
const pumpDocumentFormats=Object.freeze(['PDF','DOCX','XLSX','PPTX']);
const pumpDocumentChoices=Object.freeze([...pumpDocumentStyles.map(x=>'style-'+x),...pumpDocumentFormats.map(x=>'format-'+x)]);
const pumpResultIds=['panel','rail','scope','verify','status','values',...Object.keys(pumpResultNames),'document-style-panel','document-style-status',...pumpDocumentChoices];
let pumpDocumentStyle=null,pumpDocumentFormat=null;
function pumpDocumentReset(){
  pumpDocumentStyle=null;pumpDocumentFormat=null;
  for(const n of [pumpResultView?.nodes,pumpResultNodes()])if(n){
    n['document-style-panel'].hidden=true;n['document-style-panel'].inert=true;
    for(const k of pumpDocumentChoices){n[k].disabled=true;n[k].setAttribute('aria-pressed','false')}
    n['document-style-status'].textContent='Nicio selecție. Export indisponibil.'
  }
}
// Excel and PowerPoint only expose their fixed default look. "classic" is
// an inert preference label there, never a request for a PDF/Word preset.
function pumpDocumentDefaultOnly(format){return format==='XLSX'||format==='PPTX'}
function pumpDocumentAllowed(style,format){
  return pumpDocumentStyles.includes(style)&&(format===null||format==='PDF'||format==='DOCX'||pumpDocumentDefaultOnly(format)&&style==='classic')
}
function pumpDocumentControls(n,ready,busy){
  const visible=ready&&pumpResultVerified;
  if(!visible){pumpDocumentReset();return}
  n['document-style-panel'].hidden=false;n['document-style-panel'].inert=false;
  if(pumpDocumentStyle!==null&&!pumpDocumentAllowed(pumpDocumentStyle,pumpDocumentFormat))pumpDocumentStyle=null;
  for(const k of pumpDocumentChoices){
    n[k].disabled=busy||k.startsWith('style-')&&!pumpDocumentAllowed(k.slice(6),pumpDocumentFormat);
    n[k].setAttribute('aria-pressed',String(k==='style-'+pumpDocumentStyle||k==='format-'+pumpDocumentFormat))
  }
  if(pumpDocumentStyle===null&&pumpDocumentFormat===null)n['document-style-status'].textContent='Nicio selecție. Export indisponibil.';
  else n['document-style-status'].textContent='Stil: '+(pumpDocumentStyle===null?'neselectat':pumpDocumentDefaultOnly(pumpDocumentFormat)?'Clasic (implicit)':pumpDocumentStyle)+' · Format: '+(pumpDocumentFormat||'neselectat')+' · Export indisponibil.'
}
function pumpDocumentChoose(k,event){
  if(event?.isTrusted!==true||!pumpDocumentChoices.includes(k))return;
  if(!pumpResultCurrent()){pumpResultInvalidate();return}
  const n=pumpResultView.nodes,panel=n['document-style-panel'];
  if(!pumpResultVerified||pumpResultFlight||panel.hidden||panel.inert||n[k].disabled)return;
  if(k.startsWith('style-')){
    const style=k.slice(6);if(!pumpDocumentAllowed(style,pumpDocumentFormat))return;
    pumpDocumentStyle=style
  }else pumpDocumentFormat=k.slice(7);
  // Incompatible preferences are cleared, not replaced by a default.
  pumpDocumentControls(n,true,false)
}
let pumpResultView=null,pumpResultFlight=null,pumpResultVerified=false,pumpResultClosed=false,pumpResultExpiry=null;
const pumpResultUrls=new Map();
function pumpResultMarker(){
  const ds=document.documentElement.dataset;
  return pumpResultInitialValid&&!pumpInputRestricted()&&!researchResultRestricted()&&!softwareResultRestricted()&&!pumpResultClosed&&document.documentElement===pumpResultRoot&&ds===identity&&
    pumpResultKeys.every((k,i)=>ds[k]===pumpResultInitial[i])&&
    !pumpResultConflictKeys.some(k=>Object.prototype.hasOwnProperty.call(ds,k))
}
function pumpResultNodes(){
  const pairs=pumpResultIds.map(k=>[k,$('selected-pump-'+k)]);
  return pairs.every(([,n])=>n&&n.isConnected)?Object.fromEntries(pairs):null
}
function pumpResultWithin(node,parent){
  for(let n=node;n;n=n.parentNode)if(n===parent)return true;
  return false
}
function pumpResultCurrent(){
  const v=pumpResultView,n=pumpResultNodes();
  return !!v&&!!n&&pumpResultMarker()&&!pairingInvalid&&!projectMode&&typeof token==='string'&&token===v.session&&
    !stopPending&&!v.stop.disabled&&!document.hidden&&v.main.isConnected&&v.aside.isConnected&&v.header.isConnected&&v.stop.isConnected&&
    document.querySelector('main')===v.main&&document.querySelector('aside')===v.aside&&
    v.header.parentNode===v.main&&n.panel.parentNode===v.main&&n.rail.parentNode===v.aside&&
    !v.header.hidden&&!v.header.inert&&!v.stop.hidden&&!v.stop.inert&&!v.main.hidden&&!v.main.inert&&!v.aside.hidden&&!v.aside.inert&&!n.panel.hidden&&!n.panel.inert&&!n.rail.hidden&&!n.rail.inert&&
    $('emergency-stop')===v.stop&&pumpResultWithin(v.stop,v.header)&&pumpResultIds.every(k=>n[k]===v.nodes[k])&&
    pumpResultWithin(n.scope,n.rail)&&pumpResultIds.filter(k=>!['panel','rail','scope'].includes(k)).every(k=>pumpResultWithin(n[k],n.panel))&&
    ['document-style-status',...pumpDocumentChoices].every(k=>pumpResultWithin(n[k],n['document-style-panel']))&&
    Array.from(v.main.children).every(x=>x===v.header||x===n.panel||x.hidden&&x.inert)&&
    Array.from(v.aside.children).every(x=>x===n.rail||['brand','brand-origin'].includes(x.className)||x.hidden&&x.inert)
}
function pumpResultRevoke(){
  for(const [url,timer] of pumpResultUrls){clearTimeout(timer);try{URL.revokeObjectURL(url)}catch(_){}}
  pumpResultUrls.clear()
}
function pumpResultAbort(){
  const op=pumpResultFlight;pumpResultFlight=null;
  if(op){clearTimeout(op.timer);op.controller.abort()}
  pumpResultVerified=false;pumpResultManifest=null;clearTimeout(pumpResultExpiry);pumpResultExpiry=null;pumpResultRevoke();pumpDocumentReset();
  for(const n of [pumpResultView?.nodes,pumpResultNodes()])if(n){
    n.values.replaceChildren();n.verify.disabled=true;
    for(const k of Object.keys(pumpResultNames))n[k].disabled=true
  }
}
function pumpResultControls(message){
  const n=pumpResultView?.nodes||pumpResultNodes();if(!n)return;
  const ready=pumpResultCurrent(),busy=!!pumpResultFlight;
  n.verify.disabled=!ready||busy;
  for(const k of Object.keys(pumpResultNames))n[k].disabled=!ready||busy||!pumpResultVerified;
  pumpDocumentControls(n,ready,busy);
  if(message!==undefined)n.status.textContent=message;
  else if(!ready)n.status.textContent='HOLD · contextul nu mai este confirmat.'
}
function pumpResultInvalidate(){
  pumpResultClosed=true;pumpResultAbort();
  if(pumpResultView)pumpResultView.nodes.scope.textContent='';
  pumpResultControls('HOLD · context invalidat. Nicio reluare automată.')
}
function pumpResultQuarantine(){
  if(pumpInputView)pumpInputInvalidate();
  if(pumpResultView)pumpResultInvalidate();
  cancelObservation();offlineIsaClear();projectSessionClear();budgetClear();
  if(researchResultView)researchResultInvalidate();
  if(softwareResultView)softwareResultInvalidate();
  if(selectedOfflineView)selectedOfflineInvalidate();
  const main=document.querySelector('main'),aside=document.querySelector('aside');
  for(const node of main?.children||[]){if(node.tagName?.toLowerCase()==='header'||node===main.querySelector('header'))continue;node.hidden=true;node.inert=true}
  for(const node of aside?.children||[]){node.hidden=true;node.inert=true}
  $('pairing-form').hidden=true;$('pairing-status').textContent='HOLD · context privat invalidat.';
  $('security-state').textContent='HOLD · context privat invalidat; execuție blocată.'
}
function pumpResultMount(){
  if(pumpResultView||!pumpResultMarker()||pairingInvalid||typeof token!=='string'||
    !/^[A-Za-z0-9_-]{43}$/.test(token)||typeof MutationObserver!=='function'||document.hidden||
    typeof crypto==='undefined'||typeof crypto.subtle?.digest!=='function')return false;
  const nodes=pumpResultNodes(),main=document.querySelector('main'),aside=document.querySelector('aside'),
    header=main?.querySelector('header'),stop=$('emergency-stop');
  if(!nodes||!main||!aside||!header||!stop||nodes.panel.parentNode!==main||nodes.rail.parentNode!==aside||
    stopPending||stop.disabled||projectMode)return false;
  pumpResultView=Object.freeze({nodes:Object.freeze(nodes),main,aside,header,stop,session:token,scope:Object.freeze(pumpResultInitial.slice(1))});
  for(const child of main.children){const keep=child===header||child===nodes.panel;child.hidden=!keep;child.inert=!keep}
  for(const child of aside.children){const keep=child===nodes.rail||['brand','brand-origin'].includes(child.className);child.hidden=!keep;child.inert=!keep}
  main.hidden=aside.hidden=false;main.inert=aside.inert=false;
  $('pairing-panel').hidden=true;$('security-state').textContent='Fixture PUMP · execuție blocată';
  pumpResultControls('HOLD · verifică manual rezultatul; execuția rămâne blocată.');
  if(!pumpResultCurrent()){pumpResultInvalidate();return false}
  return true
}
function pumpResultOpCurrent(op){
  return pumpResultFlight===op&&!op.controller.signal.aborted&&pumpResultCurrent()&&op.manifest===pumpResultManifest
}
async function pumpResultBytes(r,op,artifact){
  const length=r.headers?.get('Content-Length'),mime=artifact?artifact[1]:'application/json; charset=utf-8';
  if(r.status!==200||r.ok!==true||r.redirected!==false||r.headers?.get('Content-Type')!==mime||
    r.headers?.get('Content-Encoding')!==null||r.headers?.get('Content-Range')!==null||
    typeof length!=='string'||!/^[1-9][0-9]{0,4}$/.test(length)||Number(length)>(artifact?16384:4096)||
    artifact&&Number(length)!==artifact[2]||!r.body||typeof r.body.getReader!=='function'||
    (artifact?r.headers?.get('Content-Disposition')!=='attachment; filename="'+artifact[0]+'"':
      r.headers?.get('Content-Disposition')!==null))throw Error('HOLD');
  const want=Number(length),bytes=new Uint8Array(want),reader=r.body.getReader();let size=0,done=false;
  try{
    while(!done){
      const part=await reader.read();if(!pumpResultOpCurrent(op))throw Error('HOLD');
      if(!part||typeof part.done!=='boolean')throw Error('HOLD');
      done=part.done;if(done){if(part.value!==undefined)throw Error('HOLD');break;}
      if(!(part.value instanceof Uint8Array)||!part.value.byteLength||size+part.value.byteLength>want)throw Error('HOLD');
      bytes.set(part.value,size);size+=part.value.byteLength
    }
    if(size!==want||!pumpResultOpCurrent(op))throw Error('HOLD');
    const text=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(bytes);
    if(text.includes('\u0000')||text.charCodeAt(0)===0xfeff)throw Error('HOLD');
    return {bytes,text}
  }finally{
    if(!done){try{Promise.resolve(reader.cancel()).catch(()=>{})}catch(_){}}
    reader.releaseLock()
  }
}
function pumpResultShow(n,last){
  n.values.replaceChildren(el('div','Integritatea fișierelor · verificată','state'),
    el('div','H · '+last[0]+' m'),el('div','Ph · '+last[1]+' W'),el('div','Pshaft · '+last[2]+' W'),
    el('div','Ipoteze de model · nu sunt măsurători'),el('div','Fără selecție de pompă reală sau autoritate operațională'),
    el('div','1 pas · 1 instrument · 0 modele'),el('div','7 evenimente · 1 dovadă'),
    el('div','4 accesibile · 6 capturate'),el('div','Pauză · fără dispatch ulterior','muted'));
  n.status.textContent='Verificare istorică pozitivă · descărcări disponibile.'
}
async function pumpResultRequest(kind,event){
  if(event?.isTrusted!==true)return;
  if(!pumpResultCurrent()){pumpResultInvalidate();return}
  if(pumpResultFlight)return;
  const n=pumpResultView.nodes,verify=kind==='verify',
    artifact=Object.prototype.hasOwnProperty.call(pumpResultNames,kind)?pumpResultManifest?.[kind]:null;
  if(!verify&&!artifact||verify&&n.verify.disabled||artifact&&(!pumpResultVerified||n[kind].disabled))return;
  if(verify){pumpResultVerified=false;pumpResultManifest=null;clearTimeout(pumpResultExpiry);pumpResultExpiry=null;n.values.replaceChildren();pumpResultRevoke();pumpDocumentReset()}
  const op=pumpResultFlight={controller:new AbortController(),manifest:pumpResultManifest};
  op.timer=setTimeout(()=>{
    if(pumpResultFlight!==op)return;
    pumpResultAbort();pumpResultControls('HOLD · verificare expirată. Fără reluare automată.')
  },10000);
  pumpResultControls('Verificare în curs…');
  const [p,c,mid]=pumpResultView.scope;
  const path='/api/projects/'+p+'/conversations/'+c+'/missions/'+mid+'/pump-result'+(artifact?'/artifacts/'+artifact[0]:'');
  try{
    const r=await fetch(path,{method:'GET',signal:op.controller.signal,cache:'no-store',redirect:'error',credentials:'omit',
      headers:{'X-Studio-Token':pumpResultView.session}});
    if(!pumpResultOpCurrent(op))throw Error('HOLD');
    const payload=await pumpResultBytes(r,op,artifact);
    if(!pumpResultOpCurrent(op))throw Error('HOLD');
    if(artifact){
      const digest=await crypto.subtle.digest('SHA-256',payload.bytes);
      if(!pumpResultOpCurrent(op)||Object.prototype.toString.call(digest)!=='[object ArrayBuffer]'||digest.byteLength!==32)throw Error('HOLD');
      const hex=Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,'0')).join('');
      if(hex!==artifact[3]||!pumpResultOpCurrent(op))throw Error('HOLD');
      const a=el('a'),url=URL.createObjectURL(new Blob([payload.bytes],{type:artifact[1]}));
      let clicked=false;
      try{
        if(typeof url!=='string'||!url.startsWith('blob:')||!pumpResultOpCurrent(op))throw Error('HOLD');
        pumpResultUrls.set(url,setTimeout(()=>{if(pumpResultUrls.delete(url))URL.revokeObjectURL(url)},1000));
        a.href=url;a.download=artifact[0];document.body.append(a);
        if(!pumpResultOpCurrent(op))throw Error('HOLD');
        a.click();clicked=true
      }finally{
        a.remove();
        if(!clicked||!pumpResultOpCurrent(op)){
          clearTimeout(pumpResultUrls.get(url));pumpResultUrls.delete(url);
          try{URL.revokeObjectURL(url)}catch(_){}
        }
      }
      n.status.textContent='Fișier verificat · '+artifact[0]
    }else{
      const proof=pumpResultParse(payload.text);
      if(!pumpResultOpCurrent(op))throw Error('HOLD');
      pumpResultManifest=proof.manifest;op.manifest=proof.manifest;
      pumpResultVerified=true;pumpResultShow(n,proof.last)
      // Local display freshness only; not a claim about the server permit.
      pumpResultExpiry=setTimeout(()=>{
        pumpResultAbort();pumpResultControls('HOLD · verificarea locală a expirat. Verifică manual.')
      },30000)
    }
  }catch(_){
    if(pumpResultOpCurrent(op)){pumpResultAbort();pumpResultControls('HOLD · rezultat sau fișier indisponibil.')}
  }finally{
    if(pumpResultFlight===op){
      if(!pumpResultOpCurrent(op)){pumpResultAbort();pumpResultControls()}
      else{clearTimeout(op.timer);pumpResultFlight=null;pumpResultControls()}
    }
  }
}
if(pumpResultPresented){
  $('pairing-form').hidden=true;$('pairing-status').textContent='HOLD · prezentare privată; sesiune asociată independent necesară.';
  const n=pumpResultNodes();
  if(n){
    n.verify.onclick=event=>pumpResultRequest('verify',event);
    for(const k of Object.keys(pumpResultNames))n[k].onclick=event=>pumpResultRequest(k,event);
    for(const k of pumpDocumentChoices)n[k].onclick=event=>pumpDocumentChoose(k,event)
  }
  document.addEventListener('visibilitychange',()=>{
    if(document.hidden){pumpResultAbort();pumpResultControls('HOLD · vizualizare ascunsă.')}
    else if(pumpResultView)pumpResultControls('Verifică din nou manual rezultatul.')
  })
}

// NZ544 input-only. Authoritative scaled integers and one-use consent remain
// with the separately bound host. This page never creates a permit.
const pumpInputLimits=Object.freeze({
  density_g_m3:[900000,1100000,3],diameter_um:[1000,5000000,6],
  efficiency_ppm:[10000,1000000,6],friction_ppm:[0,1000000,6],
  hstatic_mm:[0,1000000,3],length_mm:[0,10000000,3],points:[2,21,0],
  qmax_l_h:[0,1000000,3],sum_k_milli:[0,1000000,3]
});
const pumpInputFields=Object.keys(pumpInputLimits);
const pumpInputExample=Object.freeze({density_g_m3:998000,diameter_um:25000,efficiency_ppm:650000,
  friction_ppm:25000,hstatic_mm:8000,length_mm:30000,points:5,qmax_l_h:2000,sum_k_milli:5000});
const pumpInputIds=['panel','rail','scope','status','revision','read','example','cancel','confirm','save',...pumpInputFields];
let pumpInputView=null,pumpInputClosed=false,pumpInputFlight=null,pumpInputProof=null,
    pumpInputAttempted=false,pumpInputSubmitted=null,pumpInputConfirmed=null,pumpInputExpiry=null;
function pumpInputMarker(){
  const ds=document.documentElement.dataset;
  return pumpInputInitialValid&&!pumpInputClosed&&!pumpResultRestricted()&&!researchResultRestricted()&&!softwareResultRestricted()&&
    document.documentElement===pumpInputRoot&&ds===identity&&pumpInputOwn(ds).length===pumpInputKeys.length&&pumpInputKeys.every((k,i)=>ds[k]===pumpInputInitial[i])&&
    !pumpInputConflicts.some(k=>Object.prototype.hasOwnProperty.call(ds,k))
}
function pumpInputNodes(){
  const pairs=pumpInputIds.map(k=>[k,$('selected-pump-input-'+k)]);
  return pairs.every(([,n])=>n&&n.isConnected)?Object.fromEntries(pairs):null
}
function pumpInputVisible(node,ancestor){
  for(let n=node;n;n=n.parentNode){
    if(n.hidden||n.inert)return false;
    if(n===ancestor)return true
  }
  return false
}
function pumpInputCurrent(){
  const v=pumpInputView,n=pumpInputNodes();
  return !!v&&!!n&&pumpInputMarker()&&!pairingInvalid&&!projectMode&&typeof token==='string'&&token===v.session&&
    !stopPending&&!v.stop.disabled&&!document.hidden&&v.main.isConnected&&v.aside.isConnected&&v.header.isConnected&&v.stop.isConnected&&
    document.querySelector('main')===v.main&&document.querySelector('aside')===v.aside&&
    v.header.parentNode===v.main&&n.panel.parentNode===v.main&&n.rail.parentNode===v.aside&&
    !v.header.hidden&&!v.header.inert&&!v.stop.hidden&&!v.stop.inert&&!v.main.hidden&&!v.main.inert&&!v.aside.hidden&&!v.aside.inert&&
    !n.panel.hidden&&!n.panel.inert&&!n.rail.hidden&&!n.rail.inert&&$('emergency-stop')===v.stop&&pumpResultWithin(v.stop,v.header)&&
    pumpInputIds.every(k=>n[k]===v.nodes[k])&&pumpInputVisible(n.scope,n.rail)&&
    pumpInputIds.filter(k=>!['panel','rail','scope'].includes(k)).every(k=>pumpInputVisible(n[k],n.panel))&&
    Array.from(v.main.children).every(x=>x===v.header||x===n.panel||x.hidden&&x.inert)&&
    Array.from(v.aside.children).every(x=>x===n.rail||['brand','brand-origin'].includes(x.className)||x.hidden&&x.inert)
}
// No floating conversion or rounding: concatenate bounded ASCII digits.
function pumpInputInteger(text,k){
  const [lo,hi,d]=pumpInputLimits[k];
  if(typeof text!=='string'||text.length>24||/[^0-9.]/.test(text)||!(/^(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$/).test(text))throw Error('INVALID');
  const [whole,fraction='']=text.split('.');
  if(fraction.length>d||whole.length>10)throw Error('INVALID');
  const digits=whole+fraction.padEnd(d,'0');
  const v=Number(digits);
  if(!Number.isSafeInteger(v)||v<lo||v>hi)throw Error('INVALID');
  return v
}
function pumpInputDecimal(v,k){
  const [lo,hi,d]=pumpInputLimits[k];
  if(!Number.isSafeInteger(v)||v<lo||v>hi)throw Error('INVALID');
  if(!d)return String(v);
  const x=String(v).padStart(d+1,'0'),fraction=x.slice(-d).replace(/0+$/,'');
  return x.slice(0,-d)+(fraction?'.'+fraction:'')
}
function pumpInputParams(obj){
  if(!obj||Array.isArray(obj)||Object.keys(obj).join(',')!==pumpInputFields.join(','))throw Error('INVALID');
  for(const k of pumpInputFields)pumpInputDecimal(obj[k],k);
  return Object.freeze({...obj})
}
function pumpInputValues(){
  const n=pumpInputView.nodes;
  return Object.freeze(Object.fromEntries(pumpInputFields.map(k=>[k,pumpInputInteger(n[k].value,k)])))
}
function pumpInputStamp(){return JSON.stringify(pumpInputFields.map(k=>pumpInputView.nodes[k].value))}
function pumpInputSet(params){
  const n=pumpInputView.nodes;
  for(const k of pumpInputFields)n[k].value=params===null?'':pumpInputDecimal(params[k],k);
  n.confirm.checked=false;pumpInputConfirmed=null
}
function pumpInputEditReady(){
  return pumpInputCurrent()&&pumpInputView.phase==='OLD'&&!pumpInputFlight&&!pumpInputAttempted&&!!pumpInputProof&&Date.now()<pumpInputProof.until
}
function pumpInputClear(){
  clearTimeout(pumpInputExpiry);pumpInputExpiry=null;pumpInputProof=null;pumpInputConfirmed=null;
  for(const n of [pumpInputView?.nodes,pumpInputNodes()])if(n){
    for(const k of pumpInputFields)n[k].value='';
    n.confirm.checked=false;n.revision.textContent=''
  }
}
function pumpInputAbort(){
  const op=pumpInputFlight;pumpInputFlight=null;
  if(op){clearTimeout(op.timer);op.controller.abort()}
}
function pumpInputControls(message){
  const n=pumpInputView?.nodes||pumpInputNodes();if(!n)return;
  const live=pumpInputCurrent(),edit=pumpInputEditReady();
  n.read.disabled=!live||!!pumpInputFlight;
  for(const k of pumpInputFields)n[k].disabled=!edit;
  n.example.disabled=n.cancel.disabled=n.confirm.disabled=!edit;
  let valid=false,dirty=false,canonical=null;
  if(edit)try{
    canonical=JSON.stringify(pumpInputValues());valid=true;
    dirty=canonical!==JSON.stringify(pumpInputProof.parameters)
  }catch(_){}
  n.save.disabled=!(edit&&valid&&dirty&&n.confirm.checked&&pumpInputConfirmed===canonical);
  if(message!==undefined)n.status.textContent=message;
  else if(edit)n.status.textContent=!valid?'Date incomplete sau invalide.':dirty?'Modificări locale nesalvate.':'Parametri citiți · fără modificări.';
}
function pumpInputInvalidate(){
  if(pumpInputClosed)return;
  pumpInputClosed=true;pumpInputAbort();pumpInputClear();pumpInputSubmitted=null;
  if(pumpInputView)pumpInputView.nodes.scope.textContent='';
  pumpInputControls('HOLD · context invalidat. Nicio reluare automată.')
}
function pumpInputMount(){
  if(pumpInputView||!pumpInputMarker()||pairingInvalid||typeof token!=='string'||!/^[A-Za-z0-9_-]{43}$/.test(token)||
    typeof MutationObserver!=='function'||document.hidden||typeof crypto==='undefined'||typeof crypto.subtle?.digest!=='function')return false;
  const nodes=pumpInputNodes(),main=document.querySelector('main'),aside=document.querySelector('aside'),header=main?.querySelector('header'),stop=$('emergency-stop');
  if(!nodes||!main||!aside||!header||!stop||nodes.panel.parentNode!==main||nodes.rail.parentNode!==aside||stopPending||stop.disabled||projectMode)return false;
  pumpInputView=Object.freeze({nodes:Object.freeze(nodes),main,aside,header,stop,session:token,scope:Object.freeze(pumpInputInitial.slice(1,3)),phase:pumpInputInitial[3]});
  for(const child of main.children){const keep=child===header||child===nodes.panel;child.hidden=!keep;child.inert=!keep}
  for(const child of aside.children){const keep=child===nodes.rail||['brand','brand-origin'].includes(child.className);child.hidden=!keep;child.inert=!keep}
  main.hidden=aside.hidden=false;main.inert=aside.inert=false;
  $('pairing-panel').hidden=true;$('security-state').textContent='Fixture input PUMP · execuție blocată';
  pumpInputClear();pumpInputControls('HOLD · citește manual parametrii.');
  if(!pumpInputCurrent()){pumpInputInvalidate();return false}
  return true
}
function pumpInputOpCurrent(op){
  return pumpInputFlight===op&&!op.controller.signal.aborted&&pumpInputCurrent()&&
    (op.kind!=='save'||op.stamp===pumpInputStamp()&&(op.dispatched||Date.now()<op.until))
}
async function pumpInputHash(text,op){
  const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(text));
  if(!pumpInputOpCurrent(op)||Object.prototype.toString.call(digest)!=='[object ArrayBuffer]'||digest.byteLength!==32)throw Error('HOLD');
  return Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,'0')).join('')
}
async function pumpInputBytes(r,op){
  const length=r.headers?.get('Content-Length');
  if(r.status!==200||r.ok!==true||r.redirected!==false||r.headers?.get('Content-Type')!=='application/json; charset=utf-8'||
    r.headers?.get('Content-Encoding')!==null||r.headers?.get('Content-Range')!==null||r.headers?.get('Content-Disposition')!==null||
    typeof length!=='string'||!/^[1-9][0-9]{0,3}$/.test(length)||Number(length)>2048||!r.body||typeof r.body.getReader!=='function')throw Error('HOLD');
  const want=Number(length),bytes=new Uint8Array(want),reader=r.body.getReader();let size=0,done=false;
  try{
    while(!done){
      const part=await reader.read();if(!pumpInputOpCurrent(op)||!part||typeof part.done!=='boolean')throw Error('HOLD');
      done=part.done;if(done){if(part.value!==undefined)throw Error('HOLD');break}
      if(!(part.value instanceof Uint8Array)||!part.value.byteLength||size+part.value.byteLength>want)throw Error('HOLD');
      bytes.set(part.value,size);size+=part.value.byteLength
    }
    if(size!==want||!pumpInputOpCurrent(op)||bytes.some(b=>b<32||b>126))throw Error('HOLD');
    return new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(bytes)
  }finally{if(!done)try{Promise.resolve(reader.cancel()).catch(()=>{})}catch(_){}reader.releaseLock()}
}
function pumpInputObject(raw,keys){
  const obj=JSON.parse(raw);
  if(!obj||Array.isArray(obj)||Object.keys(obj).join(',')!==keys||JSON.stringify(obj)!==raw||
    !Number.isSafeInteger(obj.revision)||obj.revision<0||typeof obj.draft_sha256!=='string'||!/^[0-9a-f]{64}$/.test(obj.draft_sha256)||
    obj.operational_authority!==false)throw Error('HOLD');
  return obj
}
function pumpInputUnknown(message){
  pumpInputAbort();pumpInputClear();pumpInputControls(message)
}
async function pumpInputRequest(kind,event){
  if(event?.isTrusted!==true)return;
  if(!pumpInputCurrent()){pumpInputInvalidate();return}
  if(pumpInputFlight)return;
  const n=pumpInputView.nodes,save=kind==='save';
  if(save&&n.save.disabled||!save&&(kind!=='read'||n.read.disabled))return;
  let parameters=null,revision=null,canonical=null,stamp=null,until=null;
  if(save){
    try{
      if(!pumpInputEditReady()||!n.confirm.checked)throw Error('HOLD');
      parameters=pumpInputValues();canonical=JSON.stringify(parameters);stamp=pumpInputStamp();
      if(canonical!==pumpInputConfirmed||canonical===JSON.stringify(pumpInputProof.parameters)||
        pumpInputProof.revision>=Number.MAX_SAFE_INTEGER)throw Error('HOLD');
      revision=pumpInputProof.revision;until=pumpInputProof.until;pumpInputAttempted=true;
      clearTimeout(pumpInputExpiry);pumpInputExpiry=null;n.confirm.checked=false;pumpInputConfirmed=null
    }catch(_){pumpInputControls('HOLD · date sau confirmare invalide.');return}
  }else pumpInputClear();
  const op=pumpInputFlight={kind,stamp,until,dispatched:false,controller:new AbortController()};
  op.timer=setTimeout(()=>{
    if(pumpInputFlight!==op)return;
    if(!pumpInputCurrent()){pumpInputInvalidate();return}
    pumpInputUnknown(save?'UNCERTAIN · citește manual aceeași selecție. Nu retrimite.':'HOLD · citire expirată.')
  },5000);
  pumpInputControls(save?'Salvare în curs · o singură încercare…':'Citire în curs…');
  const [p,c]=pumpInputView.scope,path='/api/projects/'+p+'/conversations/'+c+'/pump-input';
  const options={signal:op.controller.signal,cache:'no-store',redirect:'error',credentials:'omit',
    headers:{'X-Studio-Token':pumpInputView.session}};
  try{
    if(save){
      const hash=await pumpInputHash('PUMP_SYSTEM_DEMAND_V1\n'+canonical,op);
      if(!pumpInputOpCurrent(op))throw Error('HOLD');
      pumpInputSubmitted=Object.freeze({revision:revision+1,hash,parameters});
      options.method='POST';options.headers['Content-Type']='application/json';
      options.body=JSON.stringify({expected_revision:revision,parameters})
    }
    if(!pumpInputOpCurrent(op))throw Error('HOLD');
    op.dispatched=true;const r=await fetch(path,options);
    if(!pumpInputOpCurrent(op))throw Error('HOLD');
    const raw=await pumpInputBytes(r,op);
    if(!pumpInputOpCurrent(op))throw Error('HOLD');
    if(save){
      const result=pumpInputObject(raw,'status,revision,draft_sha256,operational_authority');
      if(result.status!=='INPUT_SAVED'||result.revision!==pumpInputSubmitted.revision||result.draft_sha256!==pumpInputSubmitted.hash)throw Error('HOLD');
      pumpInputClear();
      n.status.textContent='Răspuns de salvare verificat · citește manual pentru confirmarea datelor persistate. Nu retrimite.'
    }else{
      const result=pumpInputObject(raw,'revision,draft_sha256,parameters,operational_authority');
      const params=result.parameters===null?null:pumpInputParams(result.parameters);
      if(params===null&&result.revision!==0||params!==null&&result.revision===0)throw Error('HOLD');
      const hash=await pumpInputHash(params===null?'':'PUMP_SYSTEM_DEMAND_V1\n'+JSON.stringify(params),op);
      if(hash!==result.draft_sha256||!pumpInputOpCurrent(op))throw Error('HOLD');
      if(pumpInputAttempted){
        const sent=pumpInputSubmitted;
        if(!sent||sent.revision!==result.revision||sent.hash!==hash||
            JSON.stringify(params)!==JSON.stringify(sent.parameters))throw Error('HOLD');
        pumpInputSet(params);n.revision.textContent='Revizia '+result.revision;
        n.status.textContent='Salvare confirmată prin citire independentă · blocat pentru alte salvări.'
      }else if(pumpInputView.phase==='NEW'){
        if(params===null||result.revision<1)throw Error('HOLD');
        pumpInputSet(params);n.revision.textContent='Revizia '+result.revision;
        n.status.textContent='Parametri persistați · salvarea rămâne blocată.'
      }else{
        pumpInputProof=Object.freeze({revision:result.revision,parameters:params,hash,until:Date.now()+30000});
        pumpInputSet(params);n.revision.textContent='Revizia '+result.revision;
        pumpInputExpiry=setTimeout(()=>{if(!pumpInputFlight){pumpInputClear();pumpInputControls('HOLD · citire expirată; citește manual.')}},30000)
      }
    }
  }catch(_){
    if(pumpInputFlight===op){
      if(!pumpInputCurrent()){pumpInputInvalidate();return}
      pumpInputUnknown(pumpInputAttempted?'UNCERTAIN · verifică manual aceeași selecție. Nu retrimite.':'HOLD · date indisponibile sau invalide.')
    }
  }finally{
    if(pumpInputFlight===op){
      clearTimeout(op.timer);pumpInputFlight=null;
      if(!pumpInputCurrent())pumpInputInvalidate();else pumpInputControls()
    }
  }
}
if(pumpInputPresented){
  $('pairing-form').hidden=true;$('pairing-status').textContent='HOLD · prezentare privată; sesiune asociată independent necesară.';
  const n=pumpInputNodes();
  if(n){
    n.read.onclick=e=>pumpInputRequest('read',e);n.save.onclick=e=>pumpInputRequest('save',e);
    const edit=()=>{if(!pumpInputCurrent()){pumpInputInvalidate();return}n.confirm.checked=false;pumpInputConfirmed=null;pumpInputControls()};
    for(const k of pumpInputFields)n[k].oninput=edit;
    n.example.onclick=e=>{if(e?.isTrusted===true&&pumpInputEditReady()){pumpInputSet(pumpInputExample);pumpInputControls()}};
    n.cancel.onclick=e=>{if(e?.isTrusted===true&&pumpInputEditReady()){pumpInputSet(pumpInputProof.parameters);pumpInputControls()}};
    n.confirm.onchange=e=>{
      pumpInputConfirmed=null;
      if(e?.isTrusted===true&&pumpInputEditReady()&&n.confirm.checked)try{pumpInputConfirmed=JSON.stringify(pumpInputValues())}catch(_){}
      else n.confirm.checked=false;
      pumpInputControls()
    }
  }
  document.addEventListener('visibilitychange',()=>{if(document.hidden)pumpInputInvalidate()})
}
