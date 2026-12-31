'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {selectMemoryPin: pin, reviewConversation: review} = require('../static/memory_pin_selection.js');
const current = Object.freeze({project:'a'.repeat(32),conversation:'b'.repeat(32),message:'c'.repeat(32),revision:1,role:'user',text:'Țară, școală și cafea ☕️ 👩‍💻 a\u0306'});
const on = Object.freeze({stop:false,enabled:true});
const selected = (start=0,end=current.text.length) => ({...current,start,end});
const denied = result => assert.deepEqual(result,{status:'HOLD',operational_authority:false});
test('full Romanian message literal',()=>{
  const result=pin(selected(),current,on);
  assert.deepEqual(result,{status:'PIN_CONFIRMATION_REQUIRED',project:current.project,conversation:current.conversation,message:current.message,revision:1,start:0,end:current.text.length,fragment:current.text,operational_authority:false});
});
test('exact fragment without normalization',()=>{
  assert.equal(pin(selected(6,12),current,on).fragment,'școală');
  assert.equal(pin(selected(current.text.length-2),current,on).fragment,'a\u0306');
});
test('partial graphemes including surrogate, ZWJ, variation and combining',()=>{
  for(const s of ['☕️','👩‍💻','a\u0306']) {
    const i=current.text.indexOf(s);
    for(let n=1;n<s.length;n++) denied(pin(selected(i,i+n),current,on));
    assert.equal(pin(selected(i,i+s.length),current,on).fragment,s);
  }
});
test('stale or changed snapshot',()=>{
  for(const change of [{revision:2},{text:current.text+'!'},{message:'d'.repeat(32)},{conversation:'d'.repeat(32)},{project:'d'.repeat(32)},{role:'assistant'}]) denied(pin(selected(),{...current,...change},on));
});
test('assistant both sides denied',()=>denied(pin({...selected(),role:'assistant'},{...current,role:'assistant'},on)));
test('invalid offsets and whitespace',()=>{
  for(const [a,b] of [[0,0],[-1,2],[0,999],[2,1],[0.5,2],[NaN,2],[5,6]]) denied(pin(selected(a,b),current,on));
});
test('STOP/OFF/unknown control',()=>{
  for(const c of [{stop:true,enabled:true},{stop:false,enabled:false},{stop:null,enabled:true},undefined,{}, {stop:false,enabled:1}]) {denied(pin(selected(),current,c));denied(review({project:current.project,conversation:current.conversation},c));}
});
test('bounded and well-formed text',()=>{
  for(const text of ['x'.repeat(4097),'x'.repeat(65537),'\ud800']) {const c={...current,text};denied(pin({...c,start:0,end:text.length},c,on));}
});
test('strict shape and accessor refusal',()=>{
  denied(pin({...selected(),extra:true},current,on));
  denied(pin({...selected(),get text(){throw Error('must not read');}},current,on));
  denied(pin(null,current,on));
});
test('conversation review never returns transcript',()=>{
  const scope={project:current.project,conversation:current.conversation};
  assert.deepEqual(review(scope,on),{status:'SELECTIVE_REVIEW_ONLY',...scope,operational_authority:false});
  denied(review({...scope,text:current.text},on));
});
