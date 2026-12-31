/* NZ619: detached selection only; no persistence or operational authority. */
'use strict';
const MAX_TEXT = 65536, MAX_FRAGMENT = 4096;
const ID = /^[0-9a-f]{32}$/;
const keys = ['project','conversation','message','revision','role','text'];
function shape(value, expected) {
  if (!value || Object.getPrototypeOf(value) !== Object.prototype) return false;
  const actual = Reflect.ownKeys(value);
  return actual.length === expected.length && expected.every(k => {
    const d = Object.getOwnPropertyDescriptor(value,k);
    return d && Object.hasOwn(d,'value');
  });
}
function snapshot(value, selected) {
  return shape(value, selected ? [...keys,'start','end'] : keys) &&
    ['project','conversation','message'].every(k => typeof value[k] === 'string' && ID.test(value[k])) &&
    Number.isSafeInteger(value.revision) && value.revision >= 0 &&
    value.role === 'user' && typeof value.text === 'string' &&
    value.text.length <= MAX_TEXT && value.text.isWellFormed();
}
const hold = () => ({status:'HOLD', operational_authority:false});
function enabled(control) {
  return shape(control,['stop','enabled']) && control.stop === false && control.enabled === true;
}
function selectMemoryPin(selected, current, control) {
  if (!enabled(control) || !snapshot(selected,true) || !snapshot(current,false) ||
      !keys.every(k => selected[k] === current[k])) return hold();
  const {start,end,text,project,conversation,message,revision} = selected;
  if (!Number.isSafeInteger(start) || !Number.isSafeInteger(end) ||
      start < 0 || end > text.length || end <= start || end-start > MAX_FRAGMENT) return hold();
  // UTF-16 offsets, but only complete grapheme clusters may be selected.
  if (typeof Intl.Segmenter !== 'function') return hold();
  const boundaries = new Set([0,text.length]);
  for (const part of new Intl.Segmenter('ro',{granularity:'grapheme'}).segment(text)) boundaries.add(part.index);
  if (!boundaries.has(start) || !boundaries.has(end)) return hold();
  const fragment = text.slice(start,end);
  if (!fragment.trim()) return hold();
  return {status:'PIN_CONFIRMATION_REQUIRED',project,conversation,message,revision,start,end,fragment,operational_authority:false};
}
function reviewConversation(scope, control) {
  if (!enabled(control) || !shape(scope,['project','conversation']) ||
      !['project','conversation'].every(k => typeof scope[k] === 'string' && ID.test(scope[k]))) return hold();
  return {status:'SELECTIVE_REVIEW_ONLY',project:scope.project,conversation:scope.conversation,operational_authority:false};
}
if (typeof module !== 'undefined' && module.exports) module.exports = {selectMemoryPin,reviewConversation};
