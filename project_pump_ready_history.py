"""Private terminal read authority for the retired same-pin PUMP journey."""
from abc import ABC, abstractmethod
from contextlib import contextmanager
from dataclasses import dataclass, field
import hashlib
import threading
import weakref

import project_pump_ready_run as lane
import project_pump_input as api
import project_pump_input_ready as ready
import project_mission_execution as execution
import project_mission_handoff as hand
import project_mission_handoff_schema as mh
import security_state as host
import execution_authority as authority
import pump_delivery_fixture as recipe

@dataclass(frozen=True,slots=True)
class TerminalPublication:
    context:object=field(repr=False)
    envelope:lane.ReadyRunPermit=field(repr=False)
    pair:host.SnapshotPair=field(repr=False)
    raw:bytes=field(repr=False)
    claim_digest:str=field(repr=False)
    witness:object=field(repr=False)
    receipt:execution.Receipt=field(repr=False)
    identity:object=field(repr=False)

_TERMINALS=weakref.WeakKeyDictionary()
_ACTIVE=weakref.WeakKeyDictionary()
_APPROVED=weakref.WeakKeyDictionary()

def _structural(t,*,registered=False):
    ctx=t.context;pin=ctx.pin;x=t.envelope.proof;b=t.envelope.binding
    with api._LOCK:
        if ((registered and _TERMINALS.get(pin) is not t) or lane._PREFLIGHT.get(pin) is not ctx or ctx.permit is not t.envelope
                or ctx.phase!='PAUSED_NO_FURTHER_DISPATCH' or ctx.writer is not None or ctx.ticket is not None
                or ctx.pair!=t.pair or ctx.raw!=t.raw or ctx.claim_digest!=t.claim_digest or ctx.witness is not t.witness
                or pin.identity is not t.identity or ctx.store._lease.integrity is not pin
                or ready._RETIRED.get(pin) is not x.context or x.context.active or x.context.ready_proof is not x
                or not ready._registered_locked(x.context) or pin._failed or pin.mode!=2
                or pin in execution._RUNS or pin in execution._PUMP_PENDING
                or pin not in execution._SPENT or pin not in execution._RUN_SPENT
                or b.owner._active is not None or not b.owner._entered
                or authority._STOP.is_set()):api._deny()
    with lane.callback_guard(pin):
        if pin.metadata_stop_observed() or host._anchor_bytes(ctx.store._lease.db)!=t.raw:api._deny()
    with api._LOCK:
        if ((registered and _TERMINALS.get(pin) is not t) or not ready._registered_locked(x.context)
                or pin._failed or pin.mode!=2 or ctx.phase!='PAUSED_NO_FURTHER_DISPATCH'
                or ctx.writer is not None or ctx.ticket is not None
                or pin in execution._RUNS or pin in execution._PUMP_PENDING
                or authority._STOP.is_set()):api._deny()

def freeze(ctx,receipt):
    """Called only by the original closure entry, after its core finally."""
    from project_mission_pump_schema import PumpResultWitness
    if (type(ctx) is not lane._Preflight or type(receipt) is not execution.Receipt
            or receipt!=execution.Receipt('PUMP_ARTIFACTS_VERIFIED','PAUSED_NO_FURTHER_DISPATCH',mission_id=ctx.permit.proof.claim.mission_id)
            or type(ctx.witness) is not PumpResultWitness or len(ctx.witness.entries)!=6
            or len({e[0] for e in ctx.witness.entries})!=6 or ctx.run is None or ctx.run.phase!='closed'
            or ctx.run.expected!=ctx.pair or ctx.run.anchor!=ctx.raw):api._deny()
    t=TerminalPublication(ctx,ctx.permit,ctx.pair,ctx.raw,ctx.claim_digest,ctx.witness,receipt,ctx.pin.identity)
    _structural(t)
    with lane.callback_guard(ctx.pin):
        if ready._observed(t.envelope.proof.context.owner,t.envelope.proof.permit) is not ctx.store:api._deny()
    _structural(t)
    with api._LOCK:
        if ctx.pin in _TERMINALS or lane._READS.get(ctx.pin) or ctx.pin in _ACTIVE:api._deny()
        _TERMINALS[ctx.pin]=t

class HistoryOwner(ABC):
    @abstractmethod
    def approved_history(self):...
    @abstractmethod
    def observe_history(self):...

@dataclass(frozen=True,slots=True)
class HistoryPermit:
    terminal:TerminalPublication=field(repr=False)
    original:execution.PumpArtifactReadPermit=field(repr=False)

@dataclass(eq=False)
class _Operation:
    owner:HistoryOwner
    permit:HistoryPermit
    thread:int
    ticket:object=None

@dataclass(eq=False)
class _HistoryTicket:
    op:_Operation
    store_entered:bool=False
    host_entered:bool=False
    db:object=None
    host_closed:bool=False
    store_closed:bool=False

def _shape(owner,p,project,conversation,mid):
    if (type(p) is not HistoryPermit or type(p.terminal) is not TerminalPublication
            or type(p.original) is not execution.PumpArtifactReadPermit
            or not isinstance(owner,HistoryOwner)):api._deny()
    t=p.terminal;x=t.envelope.proof;q=p.original;ctx=t.context;pin=ctx.pin
    if (project,conversation,mid)!=(x.claim.project_id,x.claim.conversation_id,x.claim.mission_id):api._deny()
    from project_pump_ready_history_http import registered_locked
    with api._LOCK:
        if (_TERMINALS.get(pin) is not t or not ready._registered_locked(x.context)
                or not registered_locked(x.context,owner,p)):api._deny()
    lane._shape(ctx.owner,t.envelope,project,conversation,mid)
    execution._pump_read_shape_fields(x.binding,q,project,conversation,mid)
    h=x.permit;old=(ctx.owner,t.envelope.reader,t.envelope.binding.owner,h.bridge.slot.owner,h.bridge.reader,
         h.bridge.new_reader,h.bridge.writer,x.context.owner,h.approval.goal.owner,pin._pump_owner,x.enable_proof[1])
    if (any(owner is o for o in old) or isinstance(owner,(lane.ReadyRunReadOwner,execution.Owner,execution.RunOwner,
            execution.PumpArtifactReadOwner,execution.SoftwareArtifactReadOwner,execution.ResearchArtifactReadOwner,
            hand.Owner,api.InputSlotOwner,api.InputReadOwner,api.InputSaveOwner,hand.goal.GoalFixtureOwner,
            host.PumpBootstrapOwner,host.PumpEnableOwner))
            or _TERMINALS.get(pin) is not t or q.pin is not pin or q.original is not t.envelope.read.original
            or q.association is not x.association or q.execution_binding is not t.envelope.binding
            or q.witness is not t.witness or q.terminal_pair!=t.pair
            or q.anchor_sha256!=hashlib.sha256(t.raw).hexdigest() or q.execution_claim_sha256!=t.claim_digest
            or q.source_identities!=t.envelope.run.source_identities
            or not api._expiry(q.expires_ns) or q.expires_ns>min(t.envelope.expires_ns,t.envelope.read.expires_ns,
                t.envelope.run.expires_ns,t.envelope.binding.approval.expires_ns,q.original.expires_ns)
            or q.read_id in (t.envelope.transition_id,t.envelope.read.read_id,t.envelope.run.consent_id,
                t.envelope.binding.approval.consent_id,h.transition_id,h.bridge.approval.consent_id,h.bridge.old.read_id,
                h.bridge.new.read_id,pin._handoff_source,pin._pump_approval.approval_id)
            or q.read_id=='0'*32):api._deny()
    return ctx

def current(op):
    p=op.permit;t=p.terminal;q=p.original;ctx=t.context;pin=ctx.pin;x=t.envelope.proof
    if (_ACTIVE.get(pin) is not op or op.thread!=threading.get_ident() or ctx.observing):api._deny()
    _shape(op.owner,p,x.claim.project_id,x.claim.conversation_id,x.claim.mission_id)
    _structural(t,registered=True)
    with lane.callback_guard(pin):
        if op.owner.approved_history() is not p:api._deny()
        seen=op.owner.observe_history()
        if (type(seen) is not HistoryPermit or seen is p or seen!=p
                or seen.terminal is not t or seen.original is not q):api._deny()
        enable,issuer=x.enable_proof
        seen_enable=issuer.observe_enable()
        if (issuer.approved_enable() is not enable or type(seen_enable) is not host.EnableApproval
                or seen_enable is enable or seen_enable!=enable or seen_enable.identity is not enable.identity):api._deny()
        st=ready._observed(x.context.owner,x.permit)
        if st is not ctx.store or hand._read_fields(x.binding,q.original,x.claim.mission_id,st) is not st:api._deny()
        if (hand._claim(x.binding,x.permit.approval,st)!=x.claim
                or recipe.reviewed_files(recipe.PINS)!=q.source_identities
                or recipe.source_identities()!=q.source_identities
                or op.owner.approved_history() is not p or not ready._paired(x.permit.bridge.slot)):api._deny()
    _structural(t,registered=True)
    if _ACTIVE.get(pin) is not op:api._deny()
    return st,t.raw

def reserve(pin,kind,ticket,path,store,reference,require_reference):
    # Called under the existing short registry lock, no callbacks or IO.
    if type(ticket) is not _HistoryTicket:api._deny()
    op=ticket.op;ctx=op.permit.terminal.context
    if (_ACTIVE.get(pin) is not op or op.ticket is not ticket or ctx.pin is not pin or ctx.observing
            or op.thread!=threading.get_ident() or ctx.phase!='PAUSED_NO_FURTHER_DISPATCH'
            or not ready._registered_locked(ctx.permit.proof.context)):api._deny()
    if kind=='store':
        if ticket.store_entered or store is not ctx.store:api._deny()
        ticket.store_entered=True
    else:
        if (not ticket.store_entered or ticket.host_entered or ticket.store_closed
                or str(path)!=pin.identity.database or reference is not None or require_reference):api._deny()
        ticket.host_entered=True

def checked_reader(t,db):
    op=t.op;ctx=op.permit.terminal.context
    with api._LOCK:
        if (_ACTIVE.get(ctx.pin) is not op or op.ticket is not t or ctx.observing
                or op.thread!=threading.get_ident() or not t.host_entered or t.db is not None
                or type(db) is not host.HostConnection or db._fixture is not ctx.pin or db._component!='read'
                or db._before!=op.permit.terminal.pair):api._deny()
        t.db=db
    current(op)

def checked_scope(db,*,runtime=False):
    op=_ACTIVE.get(db._fixture)
    if op is None:api._deny()
    t=op.ticket;ctx=op.permit.terminal.context
    if (type(t) is not _HistoryTicket or t.db is not db or t.host_closed or ctx.observing
            or ctx.store._conn is not db or db._component!='read' or not db._checked
            or db._before!=op.permit.terminal.pair or op.thread!=threading.get_ident()):api._deny()
    if runtime:
        scope=execution._HISTORICAL_PUMP.get(ctx.pin)
        if type(scope) is not execution._HistoricalPump or scope.history is not op:api._deny()
    current(op)

@contextmanager
def reader(op):
    st,raw=current(op);ctx=op.permit.terminal.context
    if op.ticket is not None or lane._READS.get(ctx.pin):api._deny()
    t=_HistoryTicket(op);op.ticket=t
    try:
        with st._transaction(_pump_ready_reader=t):yield
        if not t.host_closed or not t.store_closed:api._deny()
        current(op)
    except BaseException:
        # Even an outer wrapper losing an already closed host/Store return
        # must not turn uncertainty into a newly admitted read.
        with api._LOCK:
            if t.store_entered and not lane._READS.get(ctx.pin):
                lane._READS.setdefault(ctx.pin,set()).add(lane._Reservation(ctx.pin,'unknown-history',t))
        raise
    finally:op.ticket=None

def _verified(owner,p,project,conversation,mid,name):
    op=None
    try:
        if name is not None and (type(name) is not str or name not in execution.PUMP_ARTIFACT_NAMES):return None
        ctx=_shape(owner,p,project,conversation,mid)
        with api._LOCK:
            if (ctx.pin in _ACTIVE or lane._READS.get(ctx.pin) or ctx.observing
                    or (ctx.pin in _APPROVED and (_APPROVED[ctx.pin][0] is not owner or _APPROVED[ctx.pin][1] is not p))
                    or not ready._registered_locked(ctx.permit.proof.context)):api._deny()
            op=_Operation(owner,p,threading.get_ident())
            _ACTIVE[ctx.pin]=op
        current(op)
        with api._LOCK:
            if ctx.pin not in _APPROVED:_APPROVED[ctx.pin]=(owner,p)
        return execution._pump_verified(owner,p.original.binding,p.original,project,conversation,mid,name,_history=op)
    except Exception:return None
    finally:
        if op is not None:
            with api._LOCK:
                if _ACTIVE.get(ctx.pin) is op:del _ACTIVE[ctx.pin]

def terminal(owner,permit,project,conversation,mid):
    r=_verified(owner,permit,project,conversation,mid,None)
    return r[0] if r is not None else None

def download(owner,permit,project,conversation,mid,name):
    if type(name) is not str or name not in execution.PUMP_ARTIFACT_NAMES:return None
    r=_verified(owner,permit,project,conversation,mid,name)
    return r[1] if r is not None else None
