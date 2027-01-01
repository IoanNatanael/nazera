/* Explicit standalone diagnostic artifact display; no live result route. */
const diagnosticPreview=(()=>{
  'use strict';
  const d=visualFixtureData.diagnostic,$=id=>document.getElementById(id);
  const card=$('diagnostic-card'),button=$('diagnostic-verify'),status=$('diagnostic-status'),report=$('diagnostic-report'),provenance=$('diagnostic-provenance');
  let context=null,epoch=0;
  const sha='c1c988e96cf2a40747990327dda440febd894614704646769b08101e90801e9b';
  const source='f21edd18d7f0c78d618f7157e5efb96c3657dd59e530c20d150112955ab1373e';
  const valid=s=>!!s&&s.project===d.project&&s.conversation===d.conversation&&s.revision===d.revision&&
      s.stop===false&&s.visible===true&&d.status==='NECONFIRMAT'&&d.domain==='SYNTHETIC_DIAGNOSTIC_ONLY'&&d.operational_authority===false;
  function refresh(s){
    epoch++;context=s;
    if(!card)return;
    card.hidden=!valid(s);button.disabled=!valid(s);report.hidden=true;report.textContent='';provenance.textContent='';
    status.textContent=valid(s)?'Raport selectat · verifică integritatea.':'';
  }
  if(card)button.onclick=async()=>{
    if(!valid(context))return;
    const generation=epoch;button.disabled=true;
    try{
      const a=d.artifact,m=d.metrics,raw=new TextEncoder().encode(a.text);
      if(a.name!=='diagnostic_results.md'||a.sha256!==sha||d.source_sha256!==source||a.size!==raw.length||raw.length>8192)throw Error('HOLD');
      const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',raw)),n=>n.toString(16).padStart(2,'0')).join('');
      if(epoch!==generation||!valid(context))return;
      if(hash!==sha||m.known!==200||m.correct_a!==149||m.correct_b!==159||m.accuracy_a!==74.5||m.accuracy_b!==79.5||
        m.ci_low_pp!==-1.5||m.ci_high_pp!==10.5||m.congestion_a!==95||m.congestion_b!==60||m.coverage_a!==87.5||m.coverage_b!==80.5||
        m.holdout_sha256!=='bc4d7a20c18a7f09104a183243497aec6e213b9bc81c49a5469367e4a871a8da')throw Error('HOLD');
      status.textContent='Integritate raport verificată · 74.5% → 79.5% (+5 pp); IC95% −1.5…+10.5 pp, NECONFIRMAT. Recall congestie 95% → 60%; acoperire 87.5% → 80.5%. Doar date sintetice, hardware NOT_RUN.';
      provenance.textContent='SHA256 sursă: '+source+' · SHA256 raport: '+hash+' · SHA256 holdout: '+m.holdout_sha256;
      report.textContent=a.text;report.hidden=false;
    }catch{if(epoch===generation&&valid(context))status.textContent='HOLD · raport neconfirmat.';}
    finally{if(epoch===generation&&valid(context))button.disabled=false;}
  };
  return Object.freeze({refresh});
})();
