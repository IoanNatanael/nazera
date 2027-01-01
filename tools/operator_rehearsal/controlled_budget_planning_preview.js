/* Standalone snapshot, no live budget authority or provider request. */
(function(){
'use strict';
const d=budgetFixtureData,$=id=>document.getElementById(id);
const exact=(v,k)=>!!v&&Object.getPrototypeOf(v)===Object.prototype&&Reflect.ownKeys(v).length===k.length&&k.every(x=>{const a=Object.getOwnPropertyDescriptor(v,x);return a&&Object.hasOwn(a,'value');});
const id=v=>typeof v==='string'&&/^[a-f0-9]{32}$/.test(v);
let generation=0,stopped=false,selection=null;
const initialScopes=Object.freeze({3:[d.scenarios?.[0]?.project,d.scenarios?.[0]?.mission],4:[d.scenarios?.[1]?.project,d.scenarios?.[1]?.mission],history:[d.history?.project]});
const make=(tag,text)=>{const e=document.createElement(tag);e.textContent=text;return e;};
function validate(){
  try{
    if(!exact(d,['version','scope','production_admission','operational_authority','provider_usage','scenarios','denial','history'])||
      d.version!=='budget_planning_visual_fixture_v1'||d.scope!=='ISOLATED_SYNTHETIC'||d.production_admission!==false||
      d.operational_authority!==false||d.provider_usage!=='NOT_RUN'||!Array.isArray(d.scenarios)||d.scenarios.length!==2)return false;
    for(const [index,s] of d.scenarios.entries()){
      const a=index+3;
      if(!exact(s,['project','mission','additional','global_cap','global_token_cap','stages','plan','v1','extra','stop','cap_change'])||
      !id(s.project)||!id(s.mission)||s.additional!==a||s.global_cap!==4+2*a||s.global_token_cap!==s.global_cap*32768||
      s.plan!=='PLAN_ARMED_FIXTURE'||s.v1!=='SOFT_LIMIT'||s.extra!=='HOLD'||s.stop!=='HOLD'||s.cap_change!==false||
      !Array.isArray(s.stages)||s.stages.length!==a+1||!s.stages.every((x,i)=>exact(x,['director','specialist','total_calls','reserved_tokens','observed_tokens'])&&
      x.director===i+2&&x.specialist===i+2&&x.total_calls===2*(i+2)&&x.reserved_tokens===x.total_calls*32768&&x.observed_tokens===x.total_calls*100))return false;
    }
    const z=d.denial,h=d.history,amount=(x,a,b,c)=>exact(x,['calls','tokens','seconds'])&&x.calls===a&&x.tokens===b&&x.seconds===c;
    return exact(z,['requested_additional','global_cap','would_need','retained_calls','status'])&&z.requested_additional===4&&
      z.global_cap===10&&z.would_need===12&&z.retained_calls===4&&z.status==='HOLD'&&
      exact(h,['project','jobs','excluded','observed','reserved','proposal','hard','status','tight_status','cap_change'])&&id(h.project)&&h.jobs===5&&
      h.excluded===3&&h.status==='ADVISORY_ONLY'&&h.tight_status==='HOLD_HARD_CAP'&&h.cap_change===false&&
      amount(h.observed,4,640,80)&&amount(h.reserved,4,131072,720)&&amount(h.proposal,4,640,80)&&amount(h.hard,8,262144,600);
  }catch{return false;}
}
function clear(message){$('rows').replaceChildren();$('status').textContent=message;}
function choose(kind){
  if(stopped||document.hidden)return;generation++;
  selection={kind,generation,scope:initialScopes[kind],used:false};clear('Selectat · verifică explicit sumarul.');
  $('heading').textContent=kind==='history'?'Estimare istorică · separat':'Extensie specialist +'+kind;
  $('inspect').disabled=false;
}
function table(headers,rows){
  const t=make('table','');t.className='budget-table';const head=make('tr','');
  head.append(...headers.map(x=>make('th',x)));t.append(head);
  for(const values of rows){const row=make('tr','');row.append(...values.map(x=>make('td',String(x))));t.append(row);}
  return t;
}
$('scenario3').onclick=()=>choose(3);$('scenario4').onclick=()=>choose(4);$('history').onclick=()=>choose('history');
$('inspect').onclick=()=>{
  if(stopped||document.hidden||!selection||selection.generation!==generation||selection.used)return;
  selection.used=true;$('inspect').disabled=true;clear('HOLD · date neconfirmate.');if(!validate())return;
  const selected=selection.kind==='history'?d.history:d.scenarios[selection.kind===3?0:1];
  if(selected.project!==selection.scope[0]||(selection.kind!=='history'&&selected.mission!==selection.scope[1]))return;
  if(selection.kind==='history'){
    const h=d.history;$('status').textContent='ADVISORY_ONLY · 5 lucrări similare, 3 excluse; plafon neschimbat.';
    $('rows').append(table(['Metrică sintetică','Apeluri','Tokeni','Secunde'],[
      ['Observat P90',h.observed.calls,h.observed.tokens,h.observed.seconds],['Rezervat P90',h.reserved.calls,h.reserved.tokens,h.reserved.seconds],
      ['Estimare propusă',h.proposal.calls,h.proposal.tokens,h.proposal.seconds],['Plafon existent',h.hard.calls,h.hard.tokens,h.hard.seconds]]),
      make('p','Rezervat = suma timeout-urilor, nu deadline. Plafon 3: HOLD_HARD_CAP. Fără modificare cote.'));
  }else{
    const s=d.scenarios[selection.kind===3?0:1];$('status').textContent='Fixture calificat · specialist 2 → '+(2+s.additional)+'; total '+s.global_cap+'/'+s.global_cap+' apeluri. Nu este cotă reală.';
    $('rows').append(table(['Director','Specialist','Total global','Tokeni rezervați','Tokeni observați sintetic'],
      s.stages.map(x=>[x.director,x.specialist,x.total_calls,x.reserved_tokens,x.observed_tokens])),
      make('p','Plafon global FIX '+s.global_cap+' apeluri / '+s.global_token_cap+' tokeni; neschimbat.'),
      make('p','V1 a refuzat al 5-lea apel (SOFT_LIMIT). V2 fixture a aprobat extensia; următorul apel HOLD.'),
      make('p','+4 cu plafon 10 ar cere 12: HOLD; rămân 4 rezervări. STOP: HOLD; nicio rezervare nouă.'));
  }
};
function stop(){stopped=true;generation++;selection=null;clear('STOP preview · HOLD_CURRENT_START');
  for(const k of ['scenario3','scenario4','history','inspect','stop'])$(k).disabled=true;}
$('stop').onclick=stop;
document.addEventListener('visibilitychange',()=>{if(stopped)return;generation++;selection=null;clear('HOLD · selecția a fost invalidată.');$('inspect').disabled=true;});
window.addEventListener('pagehide',stop);
})();
