"""Private input-only PUMP read and exact independently approved CAS.

Only the original protected Store writer is used, with same-transaction
old digest proof and a typed precommit fence. No general write capability.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import hashlib
import json
import threading
import time
import weakref

import execution_authority as authority
import restricted_policy
import project_mission_handoff as hand
import project_mission_handoff_schema as mh
import project_goal_preflight as goal
import project_mission_pump_schema as pump
import security_state as host
from project_scope import ScopeError, ConversationSummary, ConversationView, MAX_REVISION
from project_native_transaction_owner import ProtectedFixtureStore
from project_read_only_http import _FixtureReadBinding
from project_fixture_draft_http import _FixtureDraftBinding, _store

ATTR="_project_pump_input_fixture"
READ_ATTR="_project_pump_input_read_permit"
MAX_BODY_BYTES=2048
HOLD="HOLD_DENIED"
HOLD_CAS="HOLD_ATOMIC_DRAFT_CAS_UNAVAILABLE"
_LOCK=threading.RLock()
_BOUND=weakref.WeakKeyDictionary()
_PINS=weakref.WeakSet()
_UNBOUND_WRITES=weakref.WeakKeyDictionary()
_BLOCKED=weakref.WeakSet()
_CONFLICTS=("_adaptive_budget_preview_fixture","_project_goal_preflight_fixture",
    "_project_context_preview_fixture","_project_mission_handoff_fixture",
    "_project_mission_handoff_read_permit","_project_mission_execution_fixture",
    "_project_mission_execution_http_fixture","_project_mission_execution_http_read_permit",
    "_project_mission_software_http_fixture","_project_mission_software_http_read_permit",
    "_project_mission_research_http_fixture","_project_mission_research_http_read_permit",
    "_project_mission_pump_http_fixture","_project_mission_pump_http_read_permit",
    "_project_create_conversation_fixture","_project_append_note_fixture","_project_register_fixture")
_PIN_CONFLICTS=("_pump_binding","_pump_mid","_pump_active","_pump_execution_binding","_pump_result_witness")

def _deny():
    raise ScopeError(HOLD)

def _sha(raw):
    return hashlib.sha256(raw).hexdigest()

def _unique(items):
    result={}
    for key,value in items:
        if key in result:raise ValueError("duplicate")
        result[key]=value
    return result

def _integer(raw):
    if not raw.isascii() or not raw.isdecimal() or len(raw)>19:
        raise ValueError("integer")
    return int(raw)

def _invalid(_):
    raise ValueError("number")

@dataclass(frozen=True,slots=True)
class InputRequest:
    expected_revision:int
    parameters:pump.Parameters
    goal:str=field(repr=False)
    goal_sha256:str
    body_sha256:str

def parse_body(raw):
    """Pure strict canonical ASCII; reuse the authoritative pump schema."""
    try:
        if type(raw) is not bytes or not 0<len(raw)<=MAX_BODY_BYTES or not raw.isascii():
            _deny()
        obj=json.loads(raw.decode("ascii"),object_pairs_hook=_unique,
            parse_int=_integer,parse_float=_invalid,parse_constant=_invalid)
        if (type(obj) is not dict or set(obj)!={"expected_revision","parameters"}
                or type(obj["expected_revision"]) is not int
                or not 0<=obj["expected_revision"]<MAX_REVISION
                or type(obj["parameters"]) is not dict
                or mh.canonical(obj).encode("ascii")!=raw):
            _deny()
        goal=pump.PREFIX+mh.canonical(obj["parameters"])
        parameters=pump.parse_goal(goal)
        if pump.canonical_goal(parameters)!=goal:_deny()
        return InputRequest(obj["expected_revision"],parameters,goal,mh.digest(goal),_sha(raw))
    except Exception:
        raise ScopeError("INVALID") from None

class InputSlotOwner(ABC):
    @abstractmethod
    def approved_slot(self):pass
    @abstractmethod
    def observe_slot(self):pass
    @abstractmethod
    def observe_session(self):pass

class InputSaveOwner(ABC):
    @abstractmethod
    def approved_save(self):pass
    @abstractmethod
    def observe_save(self):pass

class WriteOwner(InputSaveOwner):
    """Separately observed one-use save consent; old readers cannot consume."""
    @abstractmethod
    def consume_save(self,approval):pass

class InputReadOwner(ABC):
    @abstractmethod
    def approved_read(self):pass
    @abstractmethod
    def observe_read(self):pass

@dataclass(frozen=True,slots=True)
class SlotApproval:
    owner:InputSlotOwner=field(repr=False)
    server:object=field(repr=False)
    read:_FixtureReadBinding=field(repr=False)
    draft:_FixtureDraftBinding=field(repr=False)
    lease:object=field(repr=False)
    pin_identity:host.FixtureIdentity=field(repr=False)
    project_id:str
    conversation_id:str
    category:str
    mode:str
    generation:str
    session:hand.Session=field(repr=False)
    expires_ns:int

@dataclass(frozen=True,slots=True,weakref_slot=True)
class Binding:
    approval:SlotApproval=field(repr=False)
    owner:InputSlotOwner=field(repr=False)

@dataclass(frozen=True,slots=True)
class ReadPermit:
    binding:Binding=field(repr=False)
    read_id:str=field(repr=False)
    expected_revision:int
    old_sha256:str
    expires_ns:int

@dataclass(frozen=True,slots=True)
class SaveApproval:
    # Old positional approvals remain inert without the new exact evidence.
    binding:Binding=field(repr=False)
    consent_id:str=field(repr=False)
    read_permit:ReadPermit=field(repr=False)
    expected_revision:int
    old_sha256:str
    goal_sha256:str
    body_sha256:str
    expires_ns:int
    anchor_sha256:str|None=None
    pair:host.SnapshotPair|None=None
    new_read_permit:ReadPermit|None=field(default=None,repr=False)

@dataclass(frozen=True,slots=True)
class SaveSpent:
    approval:SaveApproval=field(repr=False)
    disposition:str

@dataclass(frozen=True,slots=True)
class InputRead:
    revision:int
    parameters:pump.Parameters|None
    draft_sha256:str
    operational_authority:bool=False

def _expiry(v):
    now=time.monotonic_ns()
    return type(v) is int and now<v<=now+300_000_000_000

def _mixed(server,pin):
    mixed=(hand.research_isolated(server) or any(hasattr(server,k) for k in _CONFLICTS)
           or any(getattr(pin,k,None) is not None for k in _PIN_CONFLICTS))
    with _LOCK:
        if mixed:_BLOCKED.add(server)
        return mixed or server in _BLOCKED

def _shape(b,*,registered):
    if type(b) is not Binding or type(b.approval) is not SlotApproval:_deny()
    a=b.approval;s=a.server
    from project_pump_input_ready import retired,observe_retired
    if retired(getattr(a.read,"pin",None)):
        observe_retired(s,b);_deny()
    # Observe orphan/mixed state even when another metadata check will fail.
    if registered:
        with _LOCK:
            ref=_BOUND.get(s)
            if ref is None or ref() is not b or getattr(s,ATTR,None) is not b or getattr(s,READ_ATTR,None) is not b:
                _BLOCKED.add(s);_deny()
    if registered and hand.pump_input_http_isolated(s):
        from project_pump_input_http import registered as http_registered
        if not http_registered(s,b):_deny()
    if _mixed(s,getattr(a.read,"pin",None)):_deny()
    if (type(a.read) is not _FixtureReadBinding or type(a.draft) is not _FixtureDraftBinding
            or type(a.read.store) is not ProtectedFixtureStore or a.draft.read is not a.read
            or a.lease is not a.read.store._lease or a.draft.lease is not a.lease
            or type(a.read.pin) is not host.FixturePin or a.lease.integrity is not a.read.pin
            or a.read.pin.metadata_policy!=host.PROJECT_MISSION_PUMP_DEMAND_V1
            or a.read.pin.mode!=2 or a.read.pin._failed or a.pin_identity is not a.read.pin.identity
            or a.read.pin._pump_stage!="enabled" or a.read.pin._stop_latch is not authority._STOP
            or authority._STOP.is_set() or restricted_policy.RESTRICTED_SESSION is not True
            or authority.RESTRICTED_SESSION is not True or restricted_policy.OFFLINE_DEMO is not False
            or a.mode!="P" or a.category!="ENGINEERING"
            or not all(mh.hexvalue(x,32) and x!="0"*32 for x in (a.project_id,a.conversation_id,a.generation))
            or type(a.session) is not hand.Session or type(a.session.closing) is not bool or a.session.closing
            or type(a.session.token) is not str or not a.session.token.isascii() or not 0<len(a.session.token)<=128
            or not _expiry(a.expires_ns) or not isinstance(b.owner,InputSlotOwner) or a.owner is not b.owner
            or isinstance(b.owner,(hand.Owner,goal.GoalFixtureOwner,host.PumpBootstrapOwner,host.PumpEnableOwner))
            or b.owner is a.read.pin._pump_owner
            or getattr(s,"_project_read_only_fixture",None) is not a.read
            or getattr(s,"_project_draft_fixture",None) is not a.draft
            or _mixed(s,a.read.pin)):
        _deny()
    return a

def _current(b,*,registered=True):
    a=_shape(b,registered=registered)
    seen=b.owner.observe_slot()
    if (b.owner.approved_slot() is not a or type(seen) is not SlotApproval or seen is a or seen!=a
            or any(getattr(seen,k) is not getattr(a,k) for k in ("owner","server","read","draft","lease","pin_identity"))):
        _deny()
    hand._session(b.owner,a.session)
    st=_store(a.draft,a.read)
    if st._lease is not a.lease or _shape(b,registered=registered) is not a:_deny()
    return st

def _bind_fixture(owner,approval):
    """Explicit trusted in-process injection; no public route or permission mint."""
    if type(approval) is not SlotApproval or not isinstance(owner,InputSlotOwner):_deny()
    s=approval.server
    if hand.pump_input_isolated(s):_deny()
    with _LOCK:
        if (s in _BOUND or s in _BLOCKED or approval.read.pin in _PINS
                or any(hasattr(s,k) for k in (ATTR,READ_ATTR,'_project_pump_input_http_fixture','_project_pump_input_http_read_permit'))
                or _UNBOUND_WRITES.get(approval.read.pin)):_deny()
        # A failed bind is sticky as well. Never reconstruct a lost input slot.
        b=Binding(approval,owner)
        setattr(s,ATTR,b);setattr(s,READ_ATTR,b)
        _BOUND[s]=weakref.ref(b);_PINS.add(approval.read.pin)
    hand.pump_input_isolated(s)
    try:_current(b)
    except Exception:
        with _LOCK:_BLOCKED.add(s)
        _deny()
    return b

def _selected(b,p,c):
    # Foreign requested pair is rejected before *any* owner, root or DB call.
    if type(b) is not Binding or type(b.approval) is not SlotApproval:_deny()
    a=b.approval
    if type(p) is not str or type(c) is not str or (p,c)!=(a.project_id,a.conversation_id):_deny()
    return a

def _permit(b,o,r):
    a=b.approval
    if (not isinstance(o,InputReadOwner) or isinstance(o,(hand.Owner,goal.GoalFixtureOwner,host.PumpBootstrapOwner,host.PumpEnableOwner))
            or o is b.owner or o is a.read.pin._pump_owner
            or type(r) is not ReadPermit or r.binding is not b or not mh.hexvalue(r.read_id,32)
            or not _expiry(r.expires_ns) or r.expires_ns>a.expires_ns
            or type(r.expected_revision) is not int or not 0<=r.expected_revision<=MAX_REVISION
            or not mh.hexvalue(r.old_sha256,64) or o.approved_read() is not r):_deny()
    seen=o.observe_read()
    if type(seen) is not ReadPermit or seen is r or seen!=r or seen.binding is not b or o.approved_read() is not r:_deny()

def read_slot(b,owner,permit,p,c):
    """Separate exact read only. Never return unconfirmed or arbitrary draft text."""
    token=None;pin=None
    try:
        a=_selected(b,p,c);pin=a.read.pin
        from project_pump_input_ready import read_enter,read_exit,retired,observe_retired
        # The exact selected pair was checked above. A retired direct read
        # must observe actual marker drift before its unconditional denial.
        if retired(pin):
            observe_retired(a.server,b)
            _deny()
        token=read_enter(pin)
        _shape(b,registered=True);_permit(b,owner,permit)
        st=_current(b);a=b.approval
        with st._transaction():
            db=st._conn
            summary=st._owned(p,c)
            # Ownership and revision before root/draft; no global fallback.
            if (type(summary) is not ConversationSummary or summary.project_id!=p or summary.id!=c
                    or summary.revision!=permit.expected_revision):_deny()
            if any(pump.state(db,a.read.pin)[1:]):_deny()
            st._scope(p)
            view=st._view(summary)
            if (type(view) is not ConversationView or view.id!=c or view.project_id!=p
                    or view.name!=summary.name or view.revision!=summary.revision
                    or mh.digest(view.draft)!=permit.old_sha256):_deny()
            params=None if view.draft=="" and view.revision==0 else pump.parse_goal(view.draft)
            proof=InputRead(view.revision,params,permit.old_sha256)
            pair=db._before
            if type(pair) is not host.SnapshotPair:_deny()
        # Checked reader exit then exact same anchor/owner/session/permit.
        _permit(b,owner,permit)
        if _current(b) is not st or host._decode_anchor(host._anchor_bytes(st._lease.db))!=pair:_deny()
        _permit(b,owner,permit)
        if _current(b) is not st or host._decode_anchor(host._anchor_bytes(st._lease.db))!=pair:_deny()
        return proof
    except Exception:return None
    finally:
        if token is not None:read_exit(pin,token)

@dataclass(frozen=True,slots=True)
class InputSaved:
    revision:int
    draft_sha256:str
    status:str="INPUT_SAVED"
    operational_authority:bool=False
    # Private release evidence; not part of the public projection or equality.
    pair:host.SnapshotPair|None=field(default=None,repr=False,compare=False)
    anchor_sha256:str|None=field(default=None,repr=False,compare=False)

UNCERTAIN="UNCERTAIN"
CONFLICT="CONFLICT"
_ATTEMPTED=weakref.WeakSet()
_ACTIVE=weakref.WeakKeyDictionary()

@dataclass(slots=True)
class _Write:
    binding:Binding
    owner:WriteOwner
    approval:SaveApproval
    reader:InputReadOwner
    new_reader:InputReadOwner
    request:InputRequest
    store:ProtectedFixtureStore
    thread:int
    consumed:bool=False
    entered:bool=False
    db:object=None
    before:tuple|None=None
    old:ConversationView|None=None
    writing:bool=False
    after:host.SnapshotPair|None=None

def _save_observed(w):
    b=w.binding;a=b.approval;s=w.approval;r=w.request;o=w.owner;n=s.new_read_permit
    if (not isinstance(o,WriteOwner) or isinstance(o,(hand.Owner,goal.GoalFixtureOwner,host.PumpBootstrapOwner,host.PumpEnableOwner))
            or o is b.owner or o is w.reader or o is w.new_reader or o is a.read.pin._pump_owner
            or w.reader is w.new_reader or type(s) is not SaveApproval or s.binding is not b
            or type(s.expected_revision) is not int or not mh.hexvalue(s.consent_id,32) or not _expiry(s.expires_ns)
            or s.expires_ns>a.expires_ns or type(s.read_permit) is not ReadPermit or s.read_permit.binding is not b
            or (s.expected_revision,s.old_sha256)!=(s.read_permit.expected_revision,s.read_permit.old_sha256)
            or (s.expected_revision,s.goal_sha256,s.body_sha256)!=(r.expected_revision,r.goal_sha256,r.body_sha256)
            or not mh.hexvalue(s.anchor_sha256,64) or type(s.pair) is not host.SnapshotPair
            or not all(mh.hexvalue(x,64) for x in (s.pair.ledger_sha256,s.pair.metadata_sha256))
            or type(n) is not ReadPermit or n.binding is not b or n is s.read_permit
            or n.read_id in (s.read_permit.read_id,s.consent_id) or s.read_permit.read_id==s.consent_id
            or n.expected_revision!=s.expected_revision+1 or n.old_sha256!=s.goal_sha256
            or o.approved_save() is not s):_deny()
    seen=o.observe_save()
    if (type(seen) is not SaveApproval or seen is s or seen!=s or seen.binding is not b
            or seen.read_permit is not s.read_permit or seen.new_read_permit is not n
            or o.approved_save() is not s):_deny()
    _permit(b,w.reader,s.read_permit);_permit(b,w.new_reader,n)
    if _current(b) is not w.store:_deny()

def _anchor_current(w):
    raw=host._anchor_bytes(w.store._lease.db)
    return type(raw) is bytes and _sha(raw)==w.approval.anchor_sha256 and host._decode_anchor(raw)==w.approval.pair

def _live(store,w):
    if (type(w) is not _Write or type(store) is not ProtectedFixtureStore or w.store is not store
            or w.thread!=threading.get_ident() or not w.consumed):_deny()
    pin=store._lease.integrity
    with _LOCK:
        if pin not in _PINS or pin not in _ATTEMPTED or _ACTIVE.get(pin) is not w:_deny()
    if _shape(w.binding,registered=True).read.pin is not pin:_deny()
    # Typed independent metadata-only observations; no module lock held, no
    # nested protected transaction. Caller-owned ports must not open SQL here.
    _save_observed(w)
    if not _anchor_current(w):raise ScopeError("CONFLICT")

def _writer_entry(store,w,p,c,rev,text):
    _live(store,w)
    a=w.binding.approval;r=w.request
    if (w.entered or w.db is not None or (p,c,rev,text)!=(a.project_id,a.conversation_id,r.expected_revision,r.goal)
            or mh.digest(text)!=r.goal_sha256):_deny()

def _transaction_gate(store,w,write,init):
    pin=store._lease.integrity
    with _LOCK:
        registered=pin in _PINS
        if not registered:
            if w is not None:_deny()
            # Denial-only bookkeeping: no input pin may be registered while
            # any existing protected Store writer on that pin is in flight.
            token=object();_UNBOUND_WRITES.setdefault(pin,set()).add(token)
            return token
    if not write or init or w is None:_deny()
    _live(store,w)
    if w.entered or w.db is not None:_deny()
    return None

def _release_unbound(store,token):
    if token is None:return
    pin=store._lease.integrity
    with _LOCK:
        tokens=_UNBOUND_WRITES.get(pin)
        if tokens is not None:
            tokens.discard(token)
            if not tokens:_UNBOUND_WRITES.pop(pin,None)

def _inside(store,w,db):
    _live(store,w)
    if (type(db) is not host.HostConnection or db is not store._conn or db is not w.db
            or db._fixture is not store._lease.integrity or db._component!="metadata"
            or not db.in_transaction or not db._checked or db._before!=w.approval.pair
            or _sha(db._anchor_before)!=w.approval.anchor_sha256):_deny()

def _enter_transaction(store,w,db):
    if w.entered or w.db is not None:_deny()
    w.entered=True;w.db=db
    _inside(store,w,db)

def _rows(db,p,c):
    # Read-only exact scoped parity, bounded by the existing checked metadata
    # catalogue and caps; never export peer/history content.
    projects=tuple(db.execute("SELECT * FROM projects ORDER BY id"))
    peers=tuple(db.execute("SELECT * FROM conversations WHERE NOT (project_id=? AND id=?) ORDER BY project_id,id",(p,c)))
    messages=tuple(db.execute("SELECT * FROM conversation_messages ORDER BY project_id,conversation_id,seq"))
    selected=tuple(db.execute("SELECT * FROM conversations WHERE project_id=? AND id=?",(p,c)))
    if len(selected)!=1:_deny()
    state=pump.state(db,db._fixture)
    if any(state[1:]):_deny()
    return projects,peers,messages,selected[0],state

def _old_draft(store,w,old):
    db=store._conn;_inside(store,w,db)
    a=w.binding.approval;s=w.approval
    if (w.old is not None or w.writing or type(old) is not ConversationView
            or (old.project_id,old.id,old.revision)!=(a.project_id,a.conversation_id,s.expected_revision)
            or mh.digest(old.draft)!=s.old_sha256):raise ScopeError("CONFLICT")
    if not (old.draft=="" and old.revision==0):
        if pump.canonical_goal(pump.parse_goal(old.draft))!=old.draft:raise ScopeError("CONFLICT")
    rows=_rows(db,a.project_id,a.conversation_id)
    if (rows[3][0],rows[3][1],rows[3][2],rows[3][4],rows[3][5])!=(old.id,old.project_id,old.name,old.revision,old.draft):raise ScopeError("CONFLICT")
    if host.ledger_v1(db)!=s.pair.ledger_sha256:_deny()
    w.old=old;w.before=rows

def _before_dml(store,w):
    db=store._conn;_inside(store,w,db)
    a=w.binding.approval
    if w.old is None or w.before is None or w.writing or _rows(db,a.project_id,a.conversation_id)!=w.before:_deny()
    w.writing=True

def _before_commit(store,w,db):
    _inside(store,w,db)
    a=w.binding.approval;s=w.approval
    if not w.writing or w.before is None or w.old is None or w.after is not None:_deny()
    now=_rows(db,a.project_id,a.conversation_id);old=w.before
    expected=(*old[3][:4],s.expected_revision+1,w.request.goal)
    if (now[:3]!=old[:3] or now[4]!=old[4] or now[3]!=expected
            or mh.digest(now[3][5])!=s.goal_sha256 or host.ledger_v1(db)!=s.pair.ledger_sha256):_deny()
    w.after=host.SnapshotPair(s.pair.ledger_sha256,host.metadata_digest(db))
    # No owner callback after final row/digest check. The typed observations
    # above are in the same writer; final metadata-only STOP/anchor/expiry
    # fence, then existing HostConnection.commit with its own checks.
    if (_shape(w.binding,registered=True) is not a or not _anchor_current(w)
            or not all(_expiry(x) for x in (s.expires_ns,s.read_permit.expires_ns,s.new_read_permit.expires_ns))
            or authority._STOP.is_set() or a.read.pin.metadata_stop_observed()):_deny()

def _leave_transaction(store,w):
    # Finally must never raise or retain a live connection pointer.
    if type(w) is _Write and w.store is store:w.db=None

def save_input(b,owner,approval,read_owner,p,c,raw,*,new_read_owner=None):
    """Single exact protected CAS; independent new permit, never stale read proof."""
    w=None;pin=None;attempt=False
    try:
        request=parse_body(raw);a=_selected(b,p,c);_shape(b,registered=True)
        if not isinstance(owner,WriteOwner):return HOLD
        pin=a.read.pin
        with _LOCK:
            if pin in _ATTEMPTED:return HOLD
        store=_current(b)
        w=_Write(b,owner,approval,read_owner,new_read_owner,request,store,threading.get_ident())
        _save_observed(w)
        if not _anchor_current(w):return CONFLICT
        proof=read_slot(b,read_owner,approval.read_permit,p,c)
        if type(proof) is not InputRead or (proof.revision,proof.draft_sha256)!=(approval.expected_revision,approval.old_sha256):return CONFLICT
        _save_observed(w)
        if not _anchor_current(w):return CONFLICT
        with _LOCK:
            if pin in _ATTEMPTED or pin in _ACTIVE:return HOLD
            _ATTEMPTED.add(pin);_ACTIVE[pin]=w;attempt=True
        spent=owner.consume_save(approval)
        if type(spent) is not SaveSpent or spent.approval is not approval or spent.disposition!="SPENT":
            pin.poison();return UNCERTAIN
        w.consumed=True
        _live(store,w)
        result=store.save_draft(p,c,request.expected_revision,request.goal,_pump_input=w)
        if (type(result) is not ConversationView or (result.project_id,result.id,result.revision,result.draft)!=(p,c,request.expected_revision+1,request.goal)
                or not w.writing or type(w.after) is not host.SnapshotPair or w.db is not None):_deny()
        _save_observed(w)
        new=read_slot(b,new_read_owner,approval.new_read_permit,p,c)
        if (type(new) is not InputRead or (new.revision,new.parameters,new.draft_sha256)!=(request.expected_revision+1,request.parameters,request.goal_sha256)
                or host._decode_anchor(host._anchor_bytes(store._lease.db))!=w.after):_deny()
        _save_observed(w)
        anchor=host._anchor_bytes(store._lease.db)
        if host._decode_anchor(anchor)!=w.after or authority._STOP.is_set():_deny()
        return InputSaved(new.revision,new.draft_sha256,pair=w.after,anchor_sha256=_sha(anchor))
    except Exception as exc:
        if attempt:
            if not w.consumed or w.writing or pin._failed:
                pin.poison();return UNCERTAIN
            # Definite pre-DML rejection; consumed approval stays spent.
            return CONFLICT if isinstance(exc,ScopeError) and exc.code=="CONFLICT" else HOLD
        return HOLD
    finally:
        if attempt:
            with _LOCK:
                if _ACTIVE.get(pin) is w:del _ACTIVE[pin]
            w.db=None
