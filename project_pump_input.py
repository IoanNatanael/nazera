"""Private input-only PUMP validation and selected read; CAS withheld.

The existing writer compares only revision. The metadata host authorizer
allows a same-revision draft UPDATE; no checked in-transaction digest fence
is exposed. Do not convert a read proof or an approval into a write here.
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
    # Typed future approval only. No issuance, consume port, or write authority.
    binding:Binding=field(repr=False)
    consent_id:str=field(repr=False)
    read_permit:ReadPermit=field(repr=False)
    expected_revision:int
    old_sha256:str
    goal_sha256:str
    body_sha256:str
    expires_ns:int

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
    # Observe orphan/mixed state even when another metadata check will fail.
    if registered:
        with _LOCK:
            ref=_BOUND.get(s)
            if ref is None or ref() is not b or getattr(s,ATTR,None) is not b or getattr(s,READ_ATTR,None) is not b:
                _BLOCKED.add(s);_deny()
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
    with _LOCK:
        if hand.pump_input_isolated(s) or s in _BOUND or approval.read.pin in _PINS:_deny()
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
    try:
        _selected(b,p,c);_shape(b,registered=True);_permit(b,owner,permit)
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

def save_input(b,owner,approval,read_owner,p,c,raw):
    """No CAS attempted. Until the same-transaction old-digest fence exists,
    even an exact current independently observed approval is not consumed."""
    try:
        request=parse_body(raw);a=_selected(b,p,c);_shape(b,registered=True)
        if (not isinstance(owner,InputSaveOwner) or isinstance(owner,(hand.Owner,goal.GoalFixtureOwner,host.PumpBootstrapOwner,host.PumpEnableOwner))
                or owner is b.owner or owner is read_owner
                or owner is a.read.pin._pump_owner or type(approval) is not SaveApproval or approval.binding is not b
                or type(approval.expected_revision) is not int
                or not mh.hexvalue(approval.consent_id,32) or not _expiry(approval.expires_ns)
                or approval.expires_ns>a.expires_ns
                or type(approval.read_permit) is not ReadPermit or approval.read_permit.binding is not b
                or (approval.expected_revision,approval.old_sha256)!=(approval.read_permit.expected_revision,approval.read_permit.old_sha256)
                or (approval.expected_revision,approval.goal_sha256,approval.body_sha256)!=(request.expected_revision,request.goal_sha256,request.body_sha256)
                or owner.approved_save() is not approval):
            return HOLD
        seen=owner.observe_save()
        if type(seen) is not SaveApproval or seen is approval or seen!=approval or seen.binding is not b or seen.read_permit is not approval.read_permit:return HOLD
        proof=read_slot(b,read_owner,approval.read_permit,p,c)
        if type(proof) is not InputRead or (proof.revision,proof.draft_sha256)!=(approval.expected_revision,approval.old_sha256):return HOLD
        return HOLD_CAS
    except Exception:return HOLD
