"""Optional socketless cross-message correction presentation; no live route.

The cooperating owner serializes selected conversation, current source, DB and
controls. Neither the UI nor this adapter creates a correction permit. Only
selected literals are projected, with exact canonical record digests.
"""
from dataclasses import dataclass, field, replace
from factual_source_correction_fixture import (
    CorrectionOwner, CorrectionPermit, CorrectionSelection, CorrectionState,
    correct_source, _active, _find, _selected, _selection, _sha,
)
from factual_pending_fixture import _need, _same_schema, _hex, _time
from factual_capture_candidate import capture
from factual_record_codec import decode


@dataclass(frozen=True, slots=True)
class SelectionView:
    owner: CorrectionOwner = field(repr=False)
    state: CorrectionState = field(repr=False)
    conversation: str
    selection: CorrectionSelection
    start: int
    end: int
    visible: bool


def _status(status):
    return {'status': status, 'operational_authority': False}


def _current(owner, observe):
    v = observe()
    _need(isinstance(owner, CorrectionOwner) and type(v) is SelectionView
          and v.owner is owner and type(v.state) is CorrectionState and v.visible is True
          and _hex(v.conversation, 32))
    s = v.state
    _need(s.enabled is True and s.stop is False and type(s.scope) is str
          and s.scope.startswith('project:') and _hex(s.scope[8:],32)
          and type(s.registered_projects) is tuple and len(s.registered_projects)<=256
          and all(_hex(p,32) for p in s.registered_projects) and len(set(s.registered_projects))==len(s.registered_projects)
          and s.scope[8:] in s.registered_projects
          and _hex(s.session,32) and _time(s.generation) and _time(s.now)
          and s == owner.observe_correction())
    _selection(v.selection)
    _need(v.selection.scope == s.scope and type(v.start) is int and type(v.end) is int)
    return v


def _records(v):
    s,sel=v.state,v.selection
    _same_schema(s.connection,False)
    old=_find(s.connection,s.scope,sel.old_source_id,False)
    pending=sel.new_state=='pending'
    new=_find(s.connection,s.scope,sel.new_source_id,pending)
    _need(_selected(old,sel.old_revision,sel.old_sha256) and _active(old,s.now)
          and _selected(new,sel.new_revision,sel.new_sha256) and _active(new,s.now)
          and new.timestamp>=old.timestamp
          and _find(s.connection,s.scope,sel.old_source_id,True) is None
          and _find(s.connection,s.scope,sel.new_source_id,not pending) is None)
    c=capture(s.current,source_message_id=new.source_message_id,revision=new.revision,
        scope=s.scope,start=v.start,end=v.end,value=new.value,kind=new.kind,
        importance=new.importance,mode='operator_pin' if new.kind=='pin' else 'automatic',
        enabled=s.enabled,stop=s.stop,timestamp=new.timestamp,expiry=new.expiry)
    _need(c.status=='CANDIDATE_ONLY' and replace(decode(c.canonical),provenance=new.provenance)==new)
    return old,new


def _payload(v,old,new):
    s,sel=v.state,v.selection
    return {'project':s.scope[8:],'conversation':v.conversation,'generation':s.generation,
            'session':s.session,'new_state':sel.new_state,
            'old':{'source':old.source_message_id,'revision':old.revision,'sha256':sel.old_sha256,'value':old.value},
            'new':{'source':new.source_message_id,'revision':new.revision,'sha256':sel.new_sha256,'value':new.value}}


def selected_correction(owner,observe):
    try:
        v=_current(owner,observe);old,new=_records(v)
        _need(_current(owner,observe)==v and _records(v)==(old,new))
        return {**_status('DATA_READY'),'selection':{**_payload(v,old,new),
            'fixture':'CROSS_SOURCE_CORRECTION_FIXTURE','enabled':True,'stop':False,'visible':True}}
    except Exception:return _status('HOLD')


def _exact(a,b):
    if type(a) is not type(b):return False
    if type(a) is dict:
        return all(type(k) is str for k in a) and a.keys()==b.keys() and all(_exact(a[k],b[k]) for k in a)
    return a==b


class _Guarded(CorrectionOwner):
    def __init__(self,owner,observe,v,permit):self.owner,self.observe,self.v,self.permit=owner,observe,v,permit
    def observe_correction(self):
        _need(_current(self.owner,self.observe)==self.v)
        return self.v.state
    def approved_correction(self):
        _need(self.owner.approved_correction() is self.permit and _current(self.owner,self.observe)==self.v)
        return self.permit


def confirm_correction(owner,observe,payload,permit):
    attempted=False
    try:
        v=_current(owner,observe);old,new=_records(v);s=v.state
        expected={**_status('CROSS_SOURCE_CONFIRMATION_REQUIRED'),**_payload(v,old,new)}
        _need(_exact(payload,expected) and type(permit) is CorrectionPermit
              and owner.approved_correction() is permit and permit.state==s
              and permit.selection==v.selection and permit.start==v.start and permit.end==v.end
              and permit.source_sha256==_sha(s.current.text.encode('utf-8')) and permit.confirmed is True)
        _need(_current(owner,observe)==v and _records(v)==(old,new))
        guard=_Guarded(owner,observe,v,permit);attempted=True
        result=correct_source(guard,permit)
        if result.operational_authority is not False:return _status('UNCERTAIN')
        if result.status not in ('CORRECTED_AND_RETIRED','CORRECTED_ACCEPTED'):
            if result.status in ('UNCERTAIN','ROLLED_BACK','ROLLED_BACK_STOP'):return _status(result.status)
            return _status('HOLD')
        _need(owner.approved_correction() is permit and _current(owner,observe)==v)
        expected_old=replace(old,value='',status='deleted',revision=old.revision+1,timestamp=s.now,expiry=None)
        expected_new=replace(new,provenance='USER_REPORTED')
        _same_schema(s.connection,False)
        _need(_find(s.connection,s.scope,old.source_message_id,False)==expected_old
              and _find(s.connection,s.scope,new.source_message_id,False)==expected_new
              and _find(s.connection,s.scope,old.source_message_id,True) is None
              and _find(s.connection,s.scope,new.source_message_id,True) is None)
        return _status(result.status)
    except Exception:return _status('UNCERTAIN' if attempted else 'HOLD')
