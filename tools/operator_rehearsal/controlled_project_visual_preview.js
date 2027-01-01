/* Detached, static synthetic snapshot preview. No network or storage APIs.
 * The controller's fixture observer is a visual exercise, not a live owner.
 */
(function () {
  'use strict';
  const d=visualFixtureData, $=id=>document.getElementById(id);
  if (d.fixture!=='VISUAL_PREVIEW_ONLY' || !Array.isArray(d.projects) || d.projects.length!==2) return;
  let p=d.projects.find(v=>v.id===d.source.project), c=p?.conversations.find(v=>v.id===d.source.conversation);
  if (!p || !c) return;
  let generation=1, session='visual-snapshot', stopped=false;
  const make=(tag,label,cls)=>{const n=document.createElement(tag);n.textContent=label;if(cls)n.className=cls;return n;};
  const source=()=>p.id===d.source.project&&c.id===d.source.conversation?d.source:null;
  const observe=()=>({fixture:'TRUSTED_NOTE_PIN_FIXTURE',project:p.id,conversation:c.id,
    generation,session,enabled:!stopped,stop:stopped,visible:!document.hidden,source:source()});
  const mounted=memoryPinFixtureUI.mountMemoryPinFixture($('preview-pin'),{
    observe,
    // Snapshot has no independent owner or live pin consent. Always refuse,
    // never report STORED/UNCHANGED or serialize to disk/client storage.
    confirmPin:()=>({status:'HOLD',operational_authority:false})
  });
  // Same controller, but the standalone file cannot present a real save action.
  const confirmation=$('preview-pin').children[4];
  confirmation.textContent='Confirmă selecția (fără salvare)';
  const button=(name,selected,cb)=>{
    const b=make('button',name,'navitem');b.type='button';
    if(selected)b.setAttribute('aria-current','true');b.disabled=stopped;
    const epoch=generation;b.onclick=()=>{if(!stopped&&epoch===generation)cb();};return b;
  };
  function closeFile(){
    $('project-file-text-panel').hidden=true;
    $('project-file-text-name').textContent='';$('project-file-text-body').textContent='';
  }
  function change(project,conversation,renew=false){
    if(stopped)return;
    generation++;
    if(renew)session='visual-snapshot-'+generation;
    p=project;c=conversation;
    closeFile();render();
  }
  function diagnostic(){
    if(typeof diagnosticPreview!=='undefined')diagnosticPreview.refresh({project:p.id,conversation:c.id,revision:c.revision,generation,session,stop:stopped,visible:!document.hidden});
  }
  function render(){
    mounted.refresh();diagnostic();
    $('project-heading').textContent=p.name;
    $('project-root-status').textContent='Rădăcină demonstrativă · fără acces la disc';
    $('project-conversation-heading').textContent=c.name;
    $('project-conversation-revision').textContent='Revizie '+c.revision;
    $('project-refresh').disabled=stopped;
    $('project-list').replaceChildren(...d.projects.map(project=>button('▰ '+project.name,project.id===p.id,()=>{
      const next=project.conversations.find(chat=>chat.name==='Jurnal demo');
      if(next)change(project,next);
    })));
    $('project-conversations').replaceChildren(...p.conversations.map(chat=>button(chat.name,chat.id===c.id,()=>change(p,chat))));
    $('project-read-status').textContent=stopped?'STOP local în această pagină · selecții și fișiere blocate. Nu este STOP persistent.':'Istoric snapshot · mesajele vechi nu au rol sau ID confirmat.';
    $('project-messages').replaceChildren(...(stopped?[]:c.messages.map(m=>{
      const li=make('li','','project-message');li.append(make('small','Mesaj #'+m.seq),make('p',m.text));return li;
    })));
    $('project-file-tree-breadcrumb').textContent=stopped?'':p.name+' /';
    $('project-file-tree-rows').replaceChildren(...(stopped?[]:p.files.map(f=>{
      const li=make('li','');li.append(button(f.name,false,()=>{
        if(stopped||f.name!==p.file_text.name)return;
        $('project-file-text-name').textContent=p.name+' / '+f.name;
        $('project-file-text-body').textContent=p.file_text.text;
        $('project-file-text-panel').hidden=false;
      }),make('small',f.kind+' · '+f.size+' bytes'));return li;
    })));
    $('preview-pin-card').hidden=stopped||!source();
  }
  $('project-refresh').onclick=()=>change(p,c,true);
  $('project-file-text-close').onclick=closeFile;
  function latch(){
    if(stopped)return;
    stopped=true;generation++;session='closed';closeFile();render();
    $('emergency-stop').disabled=true;
    $('security-state').textContent='STOP preview · HOLD_CURRENT_START';
  }
  $('emergency-stop').onclick=latch;
  document.addEventListener('visibilitychange',()=>{
    generation++;mounted.refresh();diagnostic();
  });
  window.addEventListener('pagehide',latch);
  render();
})();
