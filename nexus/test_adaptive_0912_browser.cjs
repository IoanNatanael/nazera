const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const test = require('node:test');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname,'browser_bridge','content.js'),'utf8');
test('Coordinator history scan retries a late mount and requires two stable samples without sending',async()=>{
  let t = 0;
  const calls = [];
  const e = environment();
  const functions = source.slice(source.indexOf("    const lateCandidates ="), source.indexOf("    let polling = false;"));
  const ctx = {historicalEvidence:e.historicalEvidence, screenBusy:()=>false, performance:{now:()=>t},
    location:{href:"https://chatgpt.com/c/fixture"},statusLbl:{},
    apiJson:async(path,options)=>{calls.push([path,JSON.parse(options.body)]);return {ok:true};}};
  vm.runInNewContext(functions+';globalThis.checks=()=>Object.fromEntries(reportChecks)',ctx);
  const items = [{id:'A-1',prompt:'Review task'}];
  const scan = ()=>ctx.shouldScan(t,false,ctx.location.href);
  e.s.messages=[e.manual,e.newer];
  assert.equal(scan(),true);
  assert.equal(await ctx.checkReportHistory(items,t),false);
  assert.equal(ctx.checks()['A-1'],'NOT_VISIBLE');
  t=35000; assert.equal(scan(),false);
  t=61000; assert.equal(ctx.shouldScan(t,true,ctx.location.href),false);
  assert.equal(scan(),true); assert.equal(await ctx.checkReportHistory(items,t),false);
  e.s.messages=[e.user,e.answer,e.manual,e.newer];
  e.user.querySelector=()=>n('','Review');
  t=121100; assert.equal(scan(),true);assert.equal(await ctx.checkReportHistory(items,t),false);
  assert.equal(ctx.checks()['A-1'],'STABILIZING');
  t+=4000;assert.equal(scan(),true);assert.equal(await ctx.checkReportHistory(items,t),false);
  t+=5000;assert.equal(scan(),true);assert.equal(await ctx.checkReportHistory(items,t),true);
  t+=61000;assert.equal(scan(),true);assert.equal(await ctx.checkReportHistory(items,t),false);
  assert.equal(calls.length,1);assert.equal(calls[0][0],'/api/coordinator/ingest');
  assert.equal(calls[0][1].text,'Final answer');assert.equal(calls[0][1].historical,true);
});
test('Coordinator diagnostics distinguish partial text, mismatches, missing and ambiguous replies',()=>{
  const e=environment();
  const check={report:true};
  const reason=()=>{assert.equal(e.historicalEvidence('Review task','A-1',check),null);return check.reason;};
  e.s.messages=[n('user','Changed [NEXUS delivery: A-1]'),e.answer];
  assert.equal(reason(),'PROMPT_MISMATCH');
  e.s.messages=[e.user,e.manual,e.newer];assert.equal(reason(),'NO_REPLY');
  e.s.messages=[e.user,e.answer,e.newer];assert.equal(reason(),'MULTIPLE_REPLIES');
  e.s.messages=[e.user,e.answer,e.user,e.newer];assert.equal(reason(),'DUPLICATE');
  e.s.messages=[e.user,e.answer];e.s.copy=[];assert.equal(reason(),'NO_COPY');
  e.s.stops=[n()];assert.equal(reason(),'BUSY');
});
const hooks = source.replace('  setTimeout(createBar, 1500);','  globalThis.testHooks = { decideCompletion, manualCoordinatorFallback, completionEvidence, historicalTurn, historicalEvidence, turnControls, completionDiagnostic, latestAssistant, screenDiagnostics, visibleAnswerPreview, exactStopButton, applyOperatorStop };');
function n(role='', text='', id='') {
  const node={innerText:text,textContent:text,links:[],getAttribute:k=>({'data-message-author-role':role,'data-message-id':id})[k]||'',getClientRects:()=>[{}],querySelector:()=>null,querySelectorAll:()=>node.links,closest:()=>null,matches:()=>false};
  return node;
}
function environment(extra={}) {
  const user=n('user','Review task\n\n[NEXUS delivery: A-1]','U1'), answer=n('assistant','Final answer','A1'), manual=n('user','Another question','U2'), newer=n('assistant','Unrelated answer','A2');
  const s={messages:[user,answer,manual,newer], stops:[], dialogs:[], copy:[n()], feedback:[]};
  const turn={parentElement:null,querySelectorAll:sel=>sel.includes('data-message-author-role')?[answer]:sel.includes('copy-turn')||sel.includes('aria-label="Copy"')?s.copy:sel.includes('good-response')||sel.includes('feedback')?s.feedback:[]};
  answer.closest=sel=>sel.includes('article')?turn:null;
  const composer=n();
  const document={querySelectorAll:sel=>sel.includes('stop-button')?s.stops:sel.includes('aria-modal')?s.dialogs:sel==='[data-message-author-role="user"]'?s.messages.filter(n=>n.getAttribute('data-message-author-role')==='user'):sel.includes('data-message-author-role')?s.messages:[],querySelector:sel=>sel==='#prompt-textarea'?composer:null};
  const ctx={document,location:{pathname:"/c/synthetic-test"},...extra}; vm.runInNewContext(hooks,ctx); return {s,user,answer,manual,newer,document,...ctx.testHooks};
}
test('decision priority: active guard overrides positive signals',()=>{
  const e=environment(); assert.equal(e.decideCompletion({active:true,hasCopy:true,feedback:true,ready:true}).state,'WAIT_ACTIVE');
  assert.equal(e.decideCompletion({active:false,hasCopy:false,feedback:false,ready:true}).complete,false);
});
test('operator fallback accepts only current idle response with ready composer',()=>{
  const e=environment(); e.s.messages=[e.user,e.answer];
  assert.equal(e.manualCoordinatorFallback({active:false,ready:true},e.answer,'Final answer'),true);
  assert.equal(e.manualCoordinatorFallback({active:true,ready:true},e.answer,'Final answer'),false);
  assert.equal(e.manualCoordinatorFallback({active:false,ready:false},e.answer,'Final answer'),false);
  e.s.messages.push(e.manual,e.newer);
  assert.equal(e.manualCoordinatorFallback({active:false,ready:true},e.answer,'Final answer'),false);
});
test('Copy and feedback use distinct stabilization thresholds',()=>{
  const e=environment(); assert.equal(e.decideCompletion({active:false,hasCopy:true}).stableMs,3000);
  assert.equal(e.decideCompletion({active:false,feedback:true,ready:true}).stableMs,8000);
});
test('one visible combined Feedback control plus ready composer is supported',()=>{
  const e=environment(); e.s.copy=[]; e.s.feedback=[n()];
  const ev=e.completionEvidence(e.answer);
  assert.equal(ev.feedbackCount,1); assert.equal(ev.complete,true); assert.equal(ev.stableMs,8000);
});
test('final response Copy evidence is accepted only with no active generation guard',()=>{
  const e=environment();
  const done=e.completionEvidence(e.answer); assert.equal(done.complete,true); assert.equal(done.stableMs,3000);
  e.s.stops=[n()]; const streaming=e.completionEvidence(e.answer);
  assert.equal(streaming.complete,false); assert.equal(streaming.state,'WAIT_ACTIVE');
});
test('code block Copy is excluded while response Copy in a sibling toolbar is detected',()=>{
  const e=environment();
  const codeCopy=n(); codeCopy.closest=sel=>sel.includes('code-block')?{}:null;
  const responseCopy=n(); responseCopy.closest=()=>null;
  const wrapper={parentElement:null,querySelectorAll:sel=>sel.includes('data-message-author-role')?[e.answer]:sel.includes('copy-turn')||sel.includes('aria-label="Copy"')?[codeCopy,responseCopy]:[]};
  const body={parentElement:wrapper,querySelectorAll:()=>[]};
  e.answer.closest=()=>body;
  const found=e.turnControls(e.answer,'button[data-testid="copy-turn-action-button"]');
  assert.equal(found.length,1); assert.equal(found[0],responseCopy);
});
test('completed turn accepts its hover-hidden Copy, but not a disabled or unrelated Copy',()=>{
  const e=environment({getComputedStyle:node=>({display:node.cssDisplay||'block',visibility:'hidden'})});
  e.s.messages=[e.user,e.answer];
  const action=n(); action.getClientRects=()=>[];
  e.s.copy=[action];
  assert.equal(e.completionEvidence(e.answer).hasCopy,true);
  action.disabled=true;
  assert.equal(e.completionEvidence(e.answer).hasCopy,false);
  action.disabled=false; action.cssDisplay='none';
  assert.equal(e.completionEvidence(e.answer).hasCopy,false);
  action.cssDisplay='block';
  e.answer.closest=()=>({parentElement:null,querySelectorAll:sel=>sel.includes('data-message-author-role')?[e.answer,e.newer]:[action]});
  assert.equal(e.completionEvidence(e.answer).hasCopy,false);
});
test('latest response recovers a Copy toolbar outside its wrapper by document order',()=>{
  const e=environment(); e.s.messages=[e.user,e.answer];
  const main={};
  const copy=n(); copy.closest=sel=>sel==='main'?main:null;
  const codeCopy=n(); codeCopy.closest=sel=>sel.includes('pre, code')?{}:sel==='main'?main:null;
  const oldQuery=e.document.querySelectorAll;
  e.document.querySelectorAll=sel=>sel.includes('copy-turn-action')?[codeCopy,copy]:oldQuery(sel);
  e.answer.compareDocumentPosition=()=>4;
  e.answer.closest=sel=>sel==='main'?main:{parentElement:null,querySelectorAll:q=>q.includes('data-message-author-role')?[e.user,e.answer]:[]};
  assert.equal(e.completionEvidence(e.answer).copyCount,1);
  e.s.messages=[e.user,e.answer,e.manual,e.newer];
  assert.equal(e.completionEvidence(e.answer).copyCount,0);
});
test('insufficient evidence diagnostic names the missing signals',()=>{
  const e=environment(); e.s.copy=[]; e.s.feedback=[];
  const ev=e.completionEvidence(e.answer);
  assert.match(e.completionDiagnostic(ev),/Copy=0, Feedback=0, composer=ready/);
});
test('manual operator turn becomes latest and coordinator capture waits for its reply',()=>{
  const e=environment(); e.s.messages.push(n('user','Operator wrote this manually','U3'));
  assert.equal(e.latestAssistant(),null);
});
test('latest visible assistant is retained when ChatGPT leaves a hidden user node last',()=>{
  const e=environment(); const hiddenUser=n('user','Hidden composer state','U-hidden');
  hiddenUser.getClientRects=()=>[];
  e.s.messages=[e.user,e.answer,hiddenUser];
  assert.equal(e.latestAssistant(),e.answer);
});
test('assistant turn fallback works when ChatGPT omits message author attributes',()=>{
  const e=environment(); const answer=n('','Visible assistant answer','A-fallback');
  const turn=n(); turn.querySelectorAll=selector=>selector.includes('.agent-turn')?[answer]:[];
  e.document.querySelectorAll=selector=>selector.includes('data-message-author-role')?[]:
    selector.includes('conversation-turn')?[turn]:[];
  assert.equal(e.latestAssistant(),answer);
});
test('assistant action toolbar identifies the current reply after a user turn lacking author markup',()=>{
  const e=environment(); const user=n('user','Prompt','U-last'), control=n();
  const turn=n(); turn.querySelectorAll=selector=>selector.includes('copy-turn-action')?[control]:[];
  user.compareDocumentPosition=()=>4;
  e.document.querySelectorAll=selector=>selector.includes('data-message-author-role')?[user]:
    selector.includes('conversation-turn')?[turn]:[];
  assert.equal(e.latestAssistant(),turn);
});
test('assistant fallback does not borrow a previous reply when the latest turn is not marked assistant',()=>{
  const e=environment(); const latestTurn=n(), user=n('user','New prompt','U-new');
  latestTurn.querySelectorAll=()=>[];
  user.compareDocumentPosition=()=>2;
  e.document.querySelectorAll=selector=>selector.includes('data-message-author-role')?[user]:
    selector.includes('conversation-turn')?[latestTurn]:[];
  assert.equal(e.latestAssistant(),null);
});
test('recover exactly the historical answer, not the latest unrelated answer',()=>{
  const e=environment(); const turn=e.historicalEvidence('Review task','A-1'); assert.equal(turn.reply,e.answer); assert.equal(turn.msgId,'A1');
});
test('same ID with different prompt does not recover',()=>{
  const e=environment(); assert.equal(e.historicalTurn('Other task','A-1'),null);
});
test('duplicate matching user turns are ambiguous',()=>{
  const e=environment(); e.s.messages.push(e.user,e.answer); assert.equal(e.historicalTurn('Review task','A-1'),null);
});
test('no reply before next user is not associated with newer assistant',()=>{
  const e=environment(); e.s.messages.splice(1,1); assert.equal(e.historicalTurn('Review task','A-1'),null);
});
test('multiple assistant nodes in a turn are ambiguous',()=>{
  const e=environment(); e.s.messages.splice(2,0,n('assistant','Second part','A3')); assert.equal(e.historicalTurn('Review task','A-1'),null);
});
test('visible stop and modal block recovery even if Copy is present',()=>{
  const e=environment(); e.s.stops=[n()]; assert.equal(e.historicalEvidence('Review task','A-1'),null);
  e.s.stops=[]; e.s.dialogs=[n()]; assert.equal(e.historicalEvidence('Review task','A-1'),null);
});
test('missing Copy or artifact link never auto-promotes historical result',()=>{
  const e=environment(); e.s.copy=[]; assert.equal(e.historicalEvidence('Review task','A-1'),null);
  e.s.copy=[n()]; const link=n(); link.tagName='A'; link.getAttribute=k=>k==='href'?'sandbox:/mnt/data/report.zip':null; e.answer.links=[link];
  const partial=e.historicalEvidence('Review task','A-1');
  assert.equal(partial.reply,e.answer); assert.equal(partial.msgId,'A1'); assert.equal(partial.filesPending,true);
  const check={report:true}; assert.equal(e.historicalEvidence('Review task','A-1',check),null); assert.equal(check.reason,'FILES');
});

test('diagnostic metadata omits Copy and composer during busy generation',()=>{
  const e=environment(); e.s.stops=[n()]; const d=e.screenDiagnostics();
  assert.equal(d.generating,true); assert.equal(d.active,true); assert.equal('hasCopy' in d,false); assert.equal('ready' in d,false);
});
test('diagnostics report only signal booleans when idle',()=>{
  const e=environment(); e.s.messages=[e.user,e.answer]; const d=e.screenDiagnostics();
  assert.equal(d.generating,false); assert.equal(d.hasCopy,true); assert.equal(d.ready,true); assert.equal('text' in d,false);
});


test('partial preview requires current exact visible reply and active generation',()=>{
  const e=environment(); e.s.messages=[e.user,e.answer];
  const body=n('', 'Visible partial answer'); e.answer.querySelectorAll=sel=>sel==='.markdown'?[body]:[];
  assert.equal(e.visibleAnswerPreview('Review task','A-1'),null);
  e.s.stops=[n()]; assert.equal(e.visibleAnswerPreview('Review task','A-1').text,'Visible partial answer');
  assert.equal(e.visibleAnswerPreview('Other task','A-1'),null);
  e.s.messages.push(e.manual,e.newer); assert.equal(e.visibleAnswerPreview('Review task','A-1'),null);
});
test('partial preview excludes hidden and reasoning regions and blocks modal',()=>{
  const e=environment(); e.s.messages=[e.user,e.answer]; e.s.stops=[n()];
  const hidden=n('', 'Hidden reasoning');hidden.closest=()=>({});
  e.answer.querySelectorAll=sel=>sel==='.markdown'?[hidden]:[];
  assert.equal(e.visibleAnswerPreview('Review task','A-1'),null);
  e.s.dialogs=[n()]; assert.equal(e.visibleAnswerPreview('Review task','A-1'),null);
});


test('operator stop requires unique active control and exact latest visible delivery',()=>{
  const e=environment(); e.s.messages=[e.user,e.answer]; const stop=n(); e.s.stops=[stop];
  assert.equal(e.exactStopButton('Review task','A-1'),stop);
  assert.equal(e.exactStopButton('Different task','A-1'),null);
  assert.equal(e.exactStopButton('Review task','A-2'),null);
  e.s.messages.push(e.manual); assert.equal(e.exactStopButton('Review task','A-1'),null);
  e.s.messages=[e.user,e.answer,e.user,e.answer]; assert.equal(e.exactStopButton('Review task','A-1'),null);
});
test('operator stop refuses modal, hidden, disabled, or multiple controls',()=>{
  const e=environment();e.s.messages=[e.user,e.answer];const stop=n();e.s.stops=[stop];
  e.s.dialogs=[n()]; assert.equal(e.exactStopButton('Review task','A-1'),null);
  e.s.dialogs=[];stop.hidden=true; assert.equal(e.exactStopButton('Review task','A-1'),null);
  stop.hidden=false;stop.disabled=true;assert.equal(e.exactStopButton('Review task','A-1'),null);
  stop.disabled=false;e.s.stops=[stop,n()];assert.equal(e.exactStopButton('Review task','A-1'),null);
});


test('one operator-authorized simulated stop reports observation, never completion',async()=>{
  const calls=[]; let clicked=0;
  const e=environment({location:{href:'https://chatgpt.com/c/fixture'},setTimeout:fn=>{fn();},fetch:async(url,options)=>{calls.push([url,JSON.parse(options.body)]);return {json:async()=>({ok:true})};}});
  e.s.messages=[e.user,e.answer];const stop=n();stop.click=()=>{clicked++;e.s.stops=[];};e.s.stops=[stop];
  const offer={mid:'M-1',aid:'A-1',request_id:'fixture',expires:Date.now()/1000+30};
  await assert.rejects(e.applyOperatorStop(offer,'Review task','M-1','A-1',{}),/OPERATOR_STOP: STOP_SIGNAL_GONE/);
  assert.equal(clicked,1);assert.equal(calls.length,2);assert.match(calls[0][0],/stop_claim$/);assert.match(calls[1][0],/stop_ack$/);
  assert.equal(calls[1][1].outcome,'STOP_SIGNAL_GONE');
});
test('lost stop authorization response cannot click',async()=>{
  let clicked=0;const e=environment({location:{href:'https://chatgpt.com/c/fixture'},fetch:async()=>{throw Error('offline');}});
  e.s.messages=[e.user,e.answer];const stop=n();stop.click=()=>clicked++;e.s.stops=[stop];
  await assert.rejects(e.applyOperatorStop({mid:'M-1',aid:'A-1',request_id:'fixture',expires:Date.now()/1000+30},'Review task','M-1','A-1',{}),/OPERATOR_STOP/);
  assert.equal(clicked,0);
});
test('Coordinator recovery observes stable original turn without Send or unrelated answer', async()=>{
  let t=1000;
  const calls=[];
  const e=environment({performance:{now:()=>t}});
  const functions=source.slice(source.indexOf("    const lateCandidates ="), source.indexOf("    let polling = false;"));
  const ctx={historicalEvidence:e.historicalEvidence, screenBusy:()=>false, performance:{now:()=>t},
    location:{href:"https://chatgpt.com/c/fixture"},statusLbl:{},
    apiJson:async(path,options)=>{calls.push([path,JSON.parse(options.body)]);return {ok:true};}};
  vm.runInNewContext(functions, ctx);
  const items=[{id:'A-1',attempt_id:'A-1',prompt:'Review task'}];
  assert.equal(await ctx.reconcileLateResults(items,true),false);
  t+=7900;assert.equal(await ctx.reconcileLateResults(items,true),false);
  t+=200;assert.equal(await ctx.reconcileLateResults(items,true),true);
  assert.equal(calls.length,1);assert.equal(calls[0][0],'/api/coordinator/ingest');
  assert.equal(calls[0][1].text,'Final answer');assert.equal(calls[0][1].report_id,'A-1');
  assert.equal(calls[0][1].historical,true);assert.equal(calls[0][1].msg_id,'A1');
  e.s.messages.push(e.user,e.answer);
  t+=9000;assert.equal(await ctx.reconcileLateResults(items,true),false);
  assert.equal(calls.length,1);
});
