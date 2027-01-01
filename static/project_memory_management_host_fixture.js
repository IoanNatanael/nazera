/* NZ673: optional explicit host for existing project UI, no live index load.
 * Classic script after ui.js and memory_management_fixture_ui.js.
 * The cooperating fixture host supplies exact independent projection and
 * confirmation callback; the marker alone grants nothing. No HTTP or token
 * transfer. No inference from projectHistory or its {seq,text} DOM.
 */
'use strict';
let projectMemoryManagementInstalled=null,projectMemoryManagementAttempted=false;
function projectMemoryManagementRefresh(){
  try{projectMemoryManagementInstalled?.refresh();}catch{projectMemoryManagementInstalled?.close();}
}
function installProjectMemoryManagementFixture(host){
  const id=/^[a-f0-9]{32}$/;
  const keys=['marker','session','observeProjection','confirmChange'];
  const crossKeys=['observeProjection','confirmCorrection'];
  const conflicts=['offlineDemo','budgetPreviewFixture','budgetPreviewKind','projectMissionHandoffFixture',
    'projectCreateFixture','projectAppendFixture','projectDraftFixture','projectContextFixture','projectGoalPreflightFixture',
    'projectRegisterFixture','projectFileTreeFixture','projectFileTextPreviewFixture',
    ...selectedOfflineKeys,...pumpInputKeys,...pumpResultKeys,...researchResultKeys,...softwareResultKeys];
  const shape=(v,k)=>!!v&&Object.getPrototypeOf(v)===Object.prototype&&Reflect.ownKeys(v).length===k.length&&
    k.every(x=>{const d=Object.getOwnPropertyDescriptor(v,x);return d&&Object.hasOwn(d,'value');});
  const marker=()=>document.documentElement===projectMemoryManagementInitial.root&&document.documentElement.dataset===identity&&
    projectMemoryManagementInitial.marker==='1'&&identity.projectMemoryManagementFixture==='1'&&
    typeof projectMemoryManagementInitial.session==='string'&&id.test(projectMemoryManagementInitial.session)&&
    identity.projectMemoryManagementSession===projectMemoryManagementInitial.session&&
    !conflicts.some(k=>Object.hasOwn(identity,k)||projectMemoryManagementInitial.keys.includes(k));
  const cross=shape(host,[...keys,'crossCorrection'])?host.crossCorrection:null;
  const crossAllowed=!!cross&&shape(cross,crossKeys)&&typeof cross.observeProjection==='function'&&
    typeof cross.confirmCorrection==='function'&&typeof memoryCrossSourceCorrectionFixtureUI!=='undefined';
  if(projectMemoryManagementAttempted||!marker()||!(shape(host,keys)||crossAllowed)||host.marker!=='1'||
      host.session!==projectMemoryManagementInitial.session||typeof host.observeProjection!=='function'||
      typeof host.confirmChange!=='function'||typeof memoryManagementFixtureUI==='undefined')return false;
  projectMemoryManagementAttempted=true;
  const configure=Object.freeze({session:host.session,observe:host.observeProjection,confirm:host.confirmChange,
    cross:crossAllowed?Object.freeze({observe:cross.observeProjection,confirm:cross.confirmCorrection}):null});
  const workspace=$('project-workspace'),main=document.querySelector('body > main'),stop=$('emergency-stop');
  const appSession=token;
  if(!workspace||!main||!stop||workspace.parentNode!==main||!appSession||pairingInvalid)return false;
  const panel=document.createElement('section');panel.className='project-draft-panel';
  panel.setAttribute('aria-label','Memorie proiect · fixture explicit');panel.hidden=true;panel.inert=true;
  workspace.append(panel);
  const scopeKeys=['project','conversation','generation','session'];
  const selectionKeys=['fixture',...scopeKeys,'enabled','stop','visible','record'];
  const recordKeys=['source','revision','value','status','provenance','canCorrect','canForget'];
  let closed=false,actionInFlight=false;
  function permanent(){
    return !marker()||token!==appSession||pairingInvalid||$('project-workspace')!==workspace||
      document.querySelector('body > main')!==main||workspace.parentNode!==main||
      panel.parentNode!==workspace||$('emergency-stop')!==stop;
  }
  function context(){
    if(closed||permanent()||document.hidden||offlineDemoActive()||!projectMode||
      main.hidden||main.inert||workspace.hidden||workspace.inert||
      !projectDraftStop()||projectMutationBusy()||projectMutationUncertain()||projectDraftBlocksOther()||
      projectAppendConflict||projectCreateLockWarning||!projectId(projectSelected)||
      projectInventory.get(projectSelected)?.root_status!=='VERIFIED')return null;
    const h=projectHistory,row=projectChats.get(projectConversation);
    if(!h||!row||!projectId(projectConversation)||row.project_id!==projectSelected||row.id!==projectConversation||
        h.project!==projectSelected||h.cid!==projectConversation||h.session!==token||h.generation!==projectGeneration||
        h.name!==row.name||h.revision!==row.revision||!Number.isSafeInteger(h.revision)||h.revision<0)return null;
    return Object.freeze({project:projectSelected,conversation:projectConversation,generation:projectGeneration,session:configure.session});
  }
  function matches(a,b){return !!a&&!!b&&scopeKeys.every(k=>a[k]===b[k]);}
  function observe(){
    const before=context();if(!before)return null;
    let result;
    try{result=configure.observe(before);}catch{return null;}
    const after=context();
    if(!matches(before,after)||!shape(result,['status','operational_authority','selection'])||
        result.status!=='DATA_READY'||result.operational_authority!==false||!shape(result.selection,selectionKeys)||
        !shape(result.selection.record,recordKeys)||!matches(before,result.selection))return null;
    // Component independently validates exact source projection and controls.
    return result.selection;
  }
  function equalRequest(p,scope){
    return matches(p,scope)&&p.status==='MEMORY_CHANGE_CONFIRMATION_REQUIRED'&&p.operational_authority===false;
  }
  async function confirmChange(payload){
    if(configure.cross&&actionInFlight)return {status:'HOLD',operational_authority:false};
    const c=context(),projected=observe();
    if(!c||!projected||!equalRequest(payload,c)||!matches(c,context())||
      projected.record?.source!==payload.source||projected.record?.revision!==payload.revision||
      projected.record?.value!==payload.original)return {status:'HOLD',operational_authority:false};
    let result;
    if(configure.cross)actionInFlight=true;
    try{result=await configure.confirm(payload);}catch{return {status:'UNCERTAIN',operational_authority:false};}
    finally{if(configure.cross)actionInFlight=false;}
    if(!matches(c,context()))return {status:'UNCERTAIN',operational_authority:false};
    return result;
  }
  const mounted=memoryManagementFixtureUI.mount(panel,{observe,confirmChange});
  let crossMounted=null;
  if(configure.cross){
    const subsection=document.createElement('section');subsection.className='project-draft-panel';panel.append(subsection);
    const crossScope=()=>subsection.parentNode===panel&&!subsection.hidden&&!subsection.inert?context():null;
    function crossProjection(){
      const before=crossScope();if(!before)return null;
      let result;try{result=configure.cross.observe(before);}catch{return null;}
      return matches(before,crossScope())?result:null;
    }
    async function crossConfirm(payload){
      if(actionInFlight)return {status:'HOLD',operational_authority:false};
      const before=crossScope(),selected=memoryCrossSourceCorrectionFixtureUI.read(before,crossProjection);
      if(!before||!selected||!matches(before,crossScope())||!memoryCrossSourceCorrectionFixtureUI.matchesRequest(payload,selected))return {status:'HOLD',operational_authority:false};
      actionInFlight=true;
      try{const result=await configure.cross.confirm(payload);return matches(before,crossScope())?result:{status:'UNCERTAIN',operational_authority:false};}
      catch{return {status:'UNCERTAIN',operational_authority:false};}
      finally{actionInFlight=false;}
    }
    crossMounted=memoryCrossSourceCorrectionFixtureUI.mount(subsection,{observeScope:crossScope,observeProjection:crossProjection,confirmCorrection:crossConfirm});
  }
  function refresh(){
    if(closed)return;
    if(permanent()){
      closed=true;crossMounted?.dispose();mounted.dispose();panel.hidden=true;panel.inert=true;return;
    }
    const show=!!context();
    if(panel.hidden===show)panel.hidden=!show;
    if(panel.inert===show)panel.inert=!show;
    mounted.refresh();crossMounted?.refresh();
  }
  function close(){if(!closed){closed=true;crossMounted?.dispose();mounted.dispose();panel.hidden=true;panel.inert=true;}}
  projectMemoryManagementInstalled=Object.freeze({refresh,close});
  document.addEventListener?.('visibilitychange',refresh);
  window.addEventListener('pagehide',close);
  if(typeof MutationObserver==='function'){
    const attr=['data-project-memory-management-fixture','data-project-memory-management-session',...conflicts.map(k=>'data-'+k.replace(/[A-Z]/g,m=>'-'+m.toLowerCase()))];
    const watcher=new MutationObserver(records=>{
      if(records.some(r=>r.target===document.documentElement&&attr.includes(r.attributeName)))close();
      else if(permanent()||records.some(r=>[main,workspace,stop,panel].includes(r.target)))refresh();
    });
    watcher.observe(document.documentElement,{subtree:true,attributes:true,childList:true,attributeFilter:[...attr,'hidden','inert','disabled']});
  }
  refresh();return true;
}
