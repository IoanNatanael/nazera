"""Private exact input slot bridge; no consent mint or alternate writer."""
from dataclasses import dataclass,field,asdict
import hashlib
import json
import threading
import weakref
import secrets

import project_pump_input as api
import project_mission_handoff as hand
import security_state as host
from http_routes import Route,parse

ATTR='_project_pump_input_http_fixture'
READ_ATTR='_project_pump_input_http_read_permit'
HOLD={'error':'HOLD_DENIED'}
INVALID={'error':'INVALID'}
MISSING={'error':'NOT_FOUND'}
UNCERTAIN={'error':'HOLD_DENIED','outcome':'UNCERTAIN'}
CONFLICT={'error':'CONFLICT'}
_LOCK=threading.RLock()
_BOUND=weakref.WeakKeyDictionary()
_BLOCKED=weakref.WeakSet()

@dataclass(frozen=True,slots=True,weakref_slot=True)
class Binding:
    slot:api.Binding=field(repr=False)
    reader:api.InputReadOwner=field(repr=False)
    old:api.ReadPermit=field(repr=False)
    writer:api.WriteOwner=field(repr=False)
    approval:api.SaveApproval=field(repr=False)
    new_reader:api.InputReadOwner=field(repr=False)
    new:api.ReadPermit=field(repr=False)

@dataclass(slots=True)
class _Phase:
    ref:object
    lock:object=field(default_factory=threading.Lock)
    phase:str='OLD'
    saved:api.InputSaved|None=None
    request:api.InputRequest|None=None

def registered(server,slot):
    """Identity-only fence also used by the underlying input slot."""
    try:
        from project_pump_input_ready import observe_retired
        if observe_retired(server,slot) is not None:return False
        with _LOCK:
            state=_BOUND.get(server);b=getattr(server,ATTR,None)
            ok=(server not in _BLOCKED and state is not None and type(b) is Binding and state.ref() is b
                and b.slot is slot and slot.approval.server is server
                and getattr(server,api.ATTR,None) is slot and getattr(server,api.READ_ATTR,None) is slot
                and getattr(server,'_project_read_only_fixture',None) is slot.approval.read
                and getattr(server,'_project_draft_fixture',None) is slot.approval.draft
                and not any(hasattr(server,k) for k in api._CONFLICTS)
                and not any(getattr(slot.approval.read.pin,k,None) is not None for k in api._PIN_CONFLICTS)
                and getattr(server,READ_ATTR,None) is b.old)
            if not ok:_BLOCKED.add(server)
            return ok
    except Exception:return False

def observe_marker(server):
    try:
        from project_pump_input_ready import observe_retired
        if observe_retired(server) is not None:return
        b=getattr(server,ATTR,None)
        if type(b) is Binding:registered(server,b.slot)
        else:
            with _LOCK:_BLOCKED.add(server)
    except Exception:pass

def _observed(b):
    a=b.approval;s=b.slot.approval
    if (type(a) is not api.SaveApproval or a.binding is not b.slot or a.read_permit is not b.old
            or a.new_read_permit is not b.new or b.old is b.new
            or type(b.old) is not api.ReadPermit or type(b.new) is not api.ReadPermit
            or type(a.expected_revision) is not int or not api.mh.hexvalue(a.consent_id,32)
            or len({a.consent_id,b.old.read_id,b.new.read_id})!=3
            or not isinstance(b.writer,api.WriteOwner)
            or isinstance(b.writer,(hand.Owner,api.goal.GoalFixtureOwner,host.PumpBootstrapOwner,host.PumpEnableOwner))
            or b.writer is s.read.pin._pump_owner or len({id(x) for x in (b.writer,b.reader,b.new_reader,b.slot.owner)})!=4
            or not api._expiry(a.expires_ns) or a.expires_ns>s.expires_ns
            or (a.expected_revision,a.old_sha256)!=(b.old.expected_revision,b.old.old_sha256)
            or (b.new.expected_revision,b.new.old_sha256)!=(a.expected_revision+1,a.goal_sha256)
            or not all(api.mh.hexvalue(x,64) for x in (a.goal_sha256,a.body_sha256,a.anchor_sha256))
            or type(a.pair) is not host.SnapshotPair or b.writer.approved_save() is not a):api._deny()
    seen=b.writer.observe_save()
    if (type(seen) is not api.SaveApproval or seen is a or seen!=a or seen.binding is not b.slot
            or seen.read_permit is not b.old or seen.new_read_permit is not b.new
            or b.writer.approved_save() is not a):api._deny()
    api._permit(b.slot,b.reader,b.old);api._permit(b.slot,b.new_reader,b.new)
    return api._current(b.slot)

def _bind_fixture(slot,reader,old,writer,approval,new_reader,new):
    """Only trusted host injection with previously issued independent permits."""
    api._shape(slot,registered=True)
    s=slot.approval.server
    if hand.pump_input_http_isolated(s):api._deny()
    with _LOCK:
        if s in _BOUND or s in _BLOCKED or hasattr(s,ATTR) or hasattr(s,READ_ATTR):api._deny()
        b=Binding(slot,reader,old,writer,approval,new_reader,new)
        state=_Phase(weakref.ref(b))
        _BOUND[s]=state
        setattr(s,ATTR,b);setattr(s,READ_ATTR,old)
    hand.pump_input_http_isolated(s)
    try:
        st=_observed(b)
        if slot.approval.read.pin in api._ATTEMPTED or _anchor(st)!=(approval.pair,approval.anchor_sha256):api._deny()
        return b
    except Exception:
        with _LOCK:_BLOCKED.add(s)
        api._deny()

def _anchor(st):
    raw=host._anchor_bytes(st._lease.db)
    return host._decode_anchor(raw),hashlib.sha256(raw).hexdigest()

def is_route(route,write=False):
    try:
        p=route.parts
        return (type(route) is Route and route.private and route==parse('POST' if write else 'GET',route.path)
                and len(p)==6 and p[:2]==('api','projects') and p[3]=='conversations' and p[5]=='pump-input')
    except Exception:return False

def capture(route,server,token,write):
    if not is_route(route,write):return 400,INVALID,None
    b=getattr(server,ATTR,None)
    if type(b) is not Binding or not registered(server,b.slot):
        return (403,HOLD,None) if hand.pump_input_isolated(server) else (404,MISSING,None)
    a=b.slot.approval
    if (route.parts[2],route.parts[4])!=(a.project_id,a.conversation_id):return 404,MISSING,None
    if type(token) is not str or not secrets.compare_digest(token,a.session.token):return 403,HOLD,None
    try:api._shape(b.slot,registered=True)
    except Exception:return 403,HOLD,None
    with _LOCK:state=_BOUND.get(server)
    if state is None or state.ref() is not b or not state.lock.acquire(False):return 503,HOLD,None
    return 200,None,(b,state)

def _current(b,current):
    s=b.slot.approval.server
    return current() and registered(s,b.slot) and api._shape(b.slot,registered=True) is b.slot.approval

def _projection(v):
    if type(v) is not api.InputRead or v.operational_authority is not False or type(v.revision) is not int:api._deny()
    if v.parameters is None:
        if v.revision!=0 or v.draft_sha256!=api.mh.digest(""):api._deny()
    elif type(v.parameters) is not api.pump.Parameters or api.mh.digest(api.pump.canonical_goal(v.parameters))!=v.draft_sha256:
        api._deny()
    return {'revision':v.revision,'draft_sha256':v.draft_sha256,
            'parameters':None if v.parameters is None else asdict(v.parameters),'operational_authority':False}

def _read(b,state,current,new=False):
    if not _current(b,current):api._deny()
    st=_observed(b)
    expected=(state.saved.pair,state.saved.anchor_sha256) if new else (b.approval.pair,b.approval.anchor_sha256)
    if _anchor(st)!=expected:api._deny()
    a=b.slot.approval
    owner,permit=(b.new_reader,b.new) if new else (b.reader,b.old)
    v=api.read_slot(b.slot,owner,permit,a.project_id,a.conversation_id)
    if (type(v) is not api.InputRead or (v.revision,v.draft_sha256)!=(permit.expected_revision,permit.old_sha256)
            or new and v.parameters!=state.request.parameters):api._deny()
    if _observed(b) is not st or not _current(b,current) or _anchor(st)!=expected:api._deny()
    return _projection(v)

def _wire(obj):
    raw=json.dumps(obj,ensure_ascii=True,allow_nan=False,separators=(',',':')).encode('ascii')
    if len(raw)>2048:api._deny()
    return raw

def execute(captured,raw,current,write):
    b,state=captured;a=b.approval
    try:
        if not _current(b,current) or state.phase not in ('OLD','NEW'):return 503,HOLD,None
        if not write:
            try:_observed(b)
            except Exception:return 403,HOLD,None
            return 200,_wire(_read(b,state,current,state.phase=='NEW')),None
        if state.phase!='OLD' or b.slot.approval.read.pin in api._ATTEMPTED:return 403,HOLD,None
        req=api.parse_body(raw)
        if req.expected_revision!=a.expected_revision:return 409,CONFLICT,None
        if (req.goal_sha256,req.body_sha256)!=(a.goal_sha256,a.body_sha256):return 403,HOLD,None
        try:_observed(b)
        except Exception:return 403,HOLD,None
        if not _current(b,current):return 403,HOLD,None
        # Quarantine before the sole actual call; never redispatch this slot,
        # even if a consumed response is lost or the writer returns HOLD.
        state.phase='PENDING';state.request=req
        result=api.save_input(b.slot,b.writer,a,b.reader,b.slot.approval.project_id,
                              b.slot.approval.conversation_id,raw,new_read_owner=b.new_reader)
        if type(result) is api.InputSaved:
            state.saved=result
            if (result.revision,result.draft_sha256,result.status,result.operational_authority)!=(b.new.expected_revision,b.new.old_sha256,'INPUT_SAVED',False) or type(result.pair) is not host.SnapshotPair or not api.mh.hexvalue(result.anchor_sha256,64):api._deny()
            return 200,_wire({'status':result.status,'revision':result.revision,
                              'draft_sha256':result.draft_sha256,'operational_authority':False}),result
        state.phase='HOLD'
        if result==api.CONFLICT:return 409,CONFLICT,None
        if result==api.UNCERTAIN:return 503,UNCERTAIN,None
        return 503,HOLD,None
    except Exception:
        if state.phase=='PENDING':
            state.phase='HOLD';b.slot.approval.read.pin.poison();return 503,UNCERTAIN,None
        return 503,HOLD,None

def release(captured,data,proof,current,write,export):
    b,state=captured
    try:
        if write and (state.phase!='PENDING' or proof is not state.saved):api._deny()
        if not _current(b,current):api._deny()
        # Extra known secrets beyond the session checked by Handler.respond.
        if export(data,extra=(b.slot.approval.session.token,b.old.read_id,b.new.read_id,b.approval.consent_id)) is not True:api._deny()
        final=_read(b,state,current,write or state.phase=='NEW')
        expected=(_wire({'status':proof.status,'revision':proof.revision,
                         'draft_sha256':proof.draft_sha256,'operational_authority':False})
                  if write else _wire(final))
        if expected!=data or not _current(b,current):api._deny()
        if write:state.phase='NEW'
        return True
    except Exception:return False

def finish(captured):
    b,state=captured
    try:
        if state.phase=='PENDING':
            state.phase='HOLD'
            # A positive local commit without a successful release is not a
            # positive HTTP result; preserve spent and poison, no adoption.
            b.slot.approval.read.pin.poison()
    finally:state.lock.release()


def presentation(server,session,current):
    """Metadata-only private marker; phase is not admission or consent."""
    try:
        if not hand.pump_input_http_isolated(server) or current() is not True:return None
        b=getattr(server,ATTR,None)
        if type(b) is not Binding or not registered(server,b.slot):return None
        a=b.slot.approval
        if type(session) is not str or not secrets.compare_digest(session,a.session.token):return None
        with _LOCK:state=_BOUND.get(server)
        if state is None or state.ref() is not b or not state.lock.acquire(False):return None
        try:
            phase=state.phase
            if phase not in ('OLD','NEW') or not _current(b,current):return None
            spent=a.read.pin in api._ATTEMPTED
            if phase=='OLD':
                if spent or state.saved is not None or state.request is not None:return None
                expected=(b.approval.pair,b.approval.anchor_sha256)
            else:
                r=state.saved;q=state.request
                if (not spent or type(r) is not api.InputSaved or type(q) is not api.InputRequest
                        or (r.revision,r.draft_sha256,r.status,r.operational_authority)!=(b.new.expected_revision,b.new.old_sha256,'INPUT_SAVED',False)
                        or q.goal_sha256!=b.approval.goal_sha256 or q.body_sha256!=b.approval.body_sha256
                        or type(r.pair) is not host.SnapshotPair or not api.mh.hexvalue(r.anchor_sha256,64)):return None
                expected=(r.pair,r.anchor_sha256)
            st=_observed(b)
            if _anchor(st)!=expected:return None
            if (_observed(b) is not st or not _current(b,current) or _anchor(st)!=expected
                    or state.phase!=phase or (a.read.pin in api._ATTEMPTED)!=spent):return None
            return a.project_id,a.conversation_id,phase
        finally:state.lock.release()
    except Exception:return None
