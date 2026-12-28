"""Private Gate A only: independently authorized preparation -> actual claim.
No dispatch, loop, thread, resume, public START, result or download capability.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, replace
import threading
import time
import weakref
import project_mission_handoff as hand
import project_mission_handoff_schema as mh
import project_mission_execution_schema as schema
import security_state as host
from security_control import LAUNCH_GATE

_LOCK=threading.Lock()
_SPENT=weakref.WeakSet()
_ATTR='_project_mission_execution_fixture'

@dataclass(frozen=True,slots=True)
class Approval:
    binding: hand._DemoBinding
    claim: mh.Claim
    association: mh.Association
    permit: hand.ReadPermit
    consent_id: str
    session: hand.Session
    expires_ns: int
    limits: tuple=(4,0,0,3,180)

@dataclass(frozen=True,slots=True)
class Spent:
    approval: Approval
    disposition: str='SPENT'

class Owner(ABC):
    def __init__(self):
        self._binding=None
        self._active=None
        self._entered=False
    @abstractmethod
    def approved_execution(self): ...
    @abstractmethod
    def observe_execution(self): ...
    @abstractmethod
    def consume_execution(self,approval): ...

@dataclass(frozen=True,slots=True)
class Binding:
    owner: Owner
    approval: Approval

@dataclass(frozen=True,slots=True)
class _Admission:
    binding: Binding
    receipt: Spent
    before: host.SnapshotPair
    anchor: bytes

@dataclass(frozen=True,slots=True)
class Receipt:
    status: str
    execution: str
    operational_authority: bool=False
    mission_id: str|None=None

HOLD=Receipt('HOLD','HOLD_NOT_STARTED')
UNCERTAIN=Receipt('HOLD','UNCERTAIN')

def _deny():hand._deny()

def _current(b,*,bound=True):
    if type(b) is not Binding or not isinstance(b.owner,Owner) or type(b.approval) is not Approval:_deny()
    a=b.approval; p=a.permit; h=a.binding
    if (type(h) is not hand._DemoBinding or type(p) is not hand.ReadPermit
            or type(a.claim) is not mh.Claim or type(a.association) is not mh.Association
            or p.claim!=a.claim or a.association.mission_id!=a.claim.mission_id
            or not mh.hexvalue(a.consent_id,32) or a.consent_id in (a.claim.approval_id,a.claim.mission_id)
            or type(a.limits) is not tuple or a.limits!=(4,0,0,3,180)
            or any(type(x) is not int for x in a.limits)
            or type(a.expires_ns) is not int or not time.monotonic_ns()<a.expires_ns<=time.monotonic_ns()+300_000_000_000):_deny()
    server=h.goal.approval.server
    if (bound and (b.owner._binding is not b or getattr(server,_ATTR,None) is not b)):_deny()
    if b.owner.approved_execution() is not a:_deny()
    observed=b.owner.observe_execution()
    if (type(observed) is not Approval or observed is a or observed!=a
            or observed.binding is not h or observed.permit is not p):_deny()
    store=hand._common(h)
    # Exact approved preparation claim and independent read permit; no new
    # selection inferred from a supplied path/MID or generic ready status.
    if (a.claim.mission_id!=h.approval.mission_id or a.claim.approval_id!=h.approval.approval_id
            or a.claim!=hand._claim(h,h.approval,store)
            or hand._read_permit(h,p,a.claim.mission_id) is not store):_deny()
    hand._session(h.owner,a.session)
    pin=store._lease.integrity
    if (pin.metadata_policy!=host.PROJECT_MISSION_DEMO_EXECUTION_V1 or
            pin.metadata_stop_observed() or a.consent_id==pin._handoff_source):_deny()
    return store

def bind(owner,approval):
    if not isinstance(owner,Owner) or type(approval) is not Approval or type(approval.binding) is not hand._DemoBinding:_deny()
    b=Binding(owner,approval)
    server=approval.binding.goal.approval.server
    with _LOCK:
        if owner._binding is not None or hasattr(server,_ATTR):_deny()
        _current(b,bound=False)
        owner._binding=b
        setattr(server,_ATTR,b)
    return b

def _file(b,store):
    a=b.approval
    with hand._directory(store,a.permit,a.claim.mission_id,create=False) as (folder,fd,_,st):
        hand._file(folder,fd,st,a.claim,a.association)
        if (folder/'steps').exists() or (folder/'steps').is_symlink():_deny()

def _selected(b,store,db,*,claimed):
    a=b.approval; pin=store._lease.integrity
    state=schema.state(db,pin)
    if state[1]!=(a.claim.row(),) or state[4]!=(a.association.row(),) or bool(state[6])!=claimed:_deny()
    hand._selected(store,a.binding.goal.approval.selection,a.claim.root_identity,a.claim.root_binding_sha256,current=True)
    _file(b,store)
    return state

def _digest(a):
    # No raw token or draft text; original claim binds generation/root/pin.
    return mh.digest(mh.canonical([a.consent_id,a.claim.row(),a.association.row(),
             a.expires_ns,a.limits,a.permit.parent_identity,a.permit.workspace_exclusion.object_identity]))

def _writer_admission(db,admission):
    if type(admission) is not _Admission:_deny()
    b=admission.binding; a=b.approval; store=_current(b)
    if (b.owner._active is not admission or b.owner._entered or
            type(admission.receipt) is not Spent or admission.receipt.approval is not a
            or admission.receipt.disposition!='SPENT' or store._conn is not db
            or db._fixture is not store._lease.integrity or db._before!=admission.before
            or db._anchor_before!=admission.anchor):_deny()
    b.owner._entered=True
    _selected(b,store,db,claimed=False)
    return a.claim,a.association,a.consent_id,_digest(a)

def _release_fence(db,admission):
    b=admission.binding;store=_current(b)
    if b.owner._active is not admission or not b.owner._entered or store._conn is not db:_deny()
    _file(b,store)

def _finish_admission(db,admission):
    _release_fence(db,admission)
    b=admission.binding;store=_current(b)
    state=_selected(b,store,db,claimed=True)
    if state[6][0][1]!=b.approval.consent_id or state[6][0][4]!=_digest(b.approval):_deny()

def claim_selected(binding,approval):
    attempted=False
    try:
        if type(binding) is not Binding or binding.approval is not approval:return HOLD
        b=binding; a=approval;store=_current(b);pin=store._lease.integrity
        with store._transaction():
            db=store._conn
            _selected(b,store,db,claimed=False)
            before=db._before;raw=host._anchor_bytes(store._lease.db)
            if host._decode_anchor(raw)!=before:_deny()
        if _current(b) is not store or host._anchor_bytes(store._lease.db)!=raw:_deny()
        with LAUNCH_GATE:
            with _LOCK:
                if pin in _SPENT:return UNCERTAIN
                if _current(b) is not store:_deny()
                _SPENT.add(pin);attempted=True
                spent=b.owner.consume_execution(a)
                if type(spent) is not Spent or spent.approval is not a or spent.disposition!='SPENT':_deny()
                admission=_Admission(b,spent,before,raw)
                b.owner._active=admission
            try:
                with hand._writer(store,'selected_claim') as db:
                    ex=host.selected_claim(db,admission)
                    db.commit()
                with store._transaction():
                    state=_selected(b,store,store._conn,claimed=True)
                    if state[6]!=(ex.row(),):_deny()
                    pair=store._conn._before
                    observed=host._anchor_bytes(store._lease.db)
                    if host._decode_anchor(observed)!=pair or pair==before:_deny()
                if _current(b) is not store or host._anchor_bytes(store._lease.db)!=observed:_deny()
                _file(b,store)
                if _current(b) is not store or host._anchor_bytes(store._lease.db)!=observed:_deny()
                return Receipt('CLAIMED','HOLD_NO_DISPATCH',mission_id=a.claim.mission_id)
            finally:b.owner._active=None
    except Exception:
        return UNCERTAIN if attempted else HOLD
