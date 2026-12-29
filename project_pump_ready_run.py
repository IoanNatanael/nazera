"""Private one-shot same-pin READY proof, preflight and PUMP closure."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import hashlib
import threading
import weakref
from contextlib import contextmanager

import project_pump_input as api
import project_pump_input_ready as ready
import project_mission_handoff as hand
import project_mission_handoff_schema as mh
import project_mission_pump_schema as pump
import project_mission_execution as execution
import security_state as host
import execution_authority as authority
import pump_delivery_fixture as recipe
import project_goal_preflight as goal

HOLD=execution.Receipt('HOLD','HOLD_NO_EXECUTION_CLAIM_NO_DISPATCH')
_DENIED=execution.HOLD

@dataclass(frozen=True,slots=True)
class ReadyPublicationProof:
    context:object=field(repr=False)
    permit:ready.InputReadyPermit=field(repr=False)
    binding:hand._PumpBinding=field(repr=False)
    receipt:hand.Receipt=field(repr=False)
    claim:mh.Claim=field(repr=False)
    association:mh.Association=field(repr=False)
    pair:host.SnapshotPair=field(repr=False)
    raw:bytes=field(repr=False)
    project_digest:str=field(repr=False)
    enable_proof:tuple=field(repr=False)

class ReadyRunReadOwner(ABC):
    @abstractmethod
    def approved_ready_read(self):...
    @abstractmethod
    def observe_ready_read(self):...

@dataclass(frozen=True,slots=True)
class ReadyRunReadPermit:
    proof:ReadyPublicationProof=field(repr=False)
    original:hand.ReadPermit=field(repr=False)
    read_id:str
    expires_ns:int

class ReadyRunOwner(execution.PumpRunOwner):
    @abstractmethod
    def approved_ready_run(self):...
    @abstractmethod
    def observe_ready_run(self):...

@dataclass(frozen=True,slots=True)
class ReadyRunPermit:
    proof:ReadyPublicationProof=field(repr=False)
    binding:execution.PumpPublicationClaimBinding=field(repr=False)
    run:execution.PumpRunApproval=field(repr=False)
    reader:ReadyRunReadOwner=field(repr=False)
    read:ReadyRunReadPermit=field(repr=False)
    transition_id:str
    expires_ns:int
    scope_sha256:str

@dataclass(eq=False)
class _Preflight:
    permit:ReadyRunPermit
    owner:ReadyRunOwner
    pin:host.FixturePin
    store:object
    thread:int
    ticket:object=None
    observing:bool=False
    phase:str='PREFLIGHT'
    checked:bool=False
    published:bool=False
    pair:object=None
    raw:bytes|None=None
    writer:object=None
    run:object=None
    witness:object=None
    claim_digest:str|None=None
    admission:object=None
    core_entered:bool=False

@dataclass(eq=False)
class _ReadTicket:
    ctx:_Preflight
    store_entered:bool=False
    host_entered:bool=False
    db:object=None
    host_closed:bool=False
    store_closed:bool=False
    purpose:str='selected'
    pair:object=None
    raw:bytes|None=None

@dataclass(eq=False)
class _Reservation:
    pin:host.FixturePin
    kind:str
    ticket:_ReadTicket|None=None

# Shared registry lock. Track both the host reader and the containing Store
# lease through their positive exits. Never hold it across callbacks or IO.
_READS=weakref.WeakKeyDictionary()
_PREFLIGHT=weakref.WeakKeyDictionary()

def _is_pump(pin):
    return type(pin) is host.FixturePin and pin.mode==2 and pin.metadata_policy==host.PROJECT_MISSION_PUMP_DEMAND_V1

def _reserve(pin,kind,ticket,path=None,store=None,reference=None,require_reference=False):
    if not _is_pump(pin):
        if ticket is not None:api._deny()
        return None
    with api._LOCK:
        ctx=_PREFLIGHT.get(pin)
        if ctx is None:
            if ticket is not None:api._deny()
        elif ctx.phase=='PAUSED_NO_FURTHER_DISPATCH':
            from project_pump_ready_history import reserve
            reserve(pin,kind,ticket,path,store,reference,require_reference)
        else:
            if (type(ticket) is not _ReadTicket or ctx.ticket is not ticket or ticket.ctx is not ctx
                    or ctx.phase not in ('PREFLIGHT','RUN_PREPARING','RUN_SPENT','CLAIMED','RUNNING') or ctx.observing or ctx.thread!=threading.get_ident()
                    or ctx.pin is not pin):api._deny()
            if kind=='store':
                if ticket.purpose!='selected' or ticket.store_entered or store is not ctx.store:api._deny()
                ticket.store_entered=True
            else:
                if ticket.host_entered or ticket.store_closed or str(path)!=pin.identity.database:api._deny()
                if ticket.purpose=='selected':
                    if not ticket.store_entered or reference is not None or require_reference:api._deny()
                elif (ticket.purpose not in ('commit','phase') or ctx.writer is None
                      or ticket.pair!=ctx.writer.after or ticket.raw!=ctx.writer.after_raw
                      or reference!=ticket.pair or require_reference is not True):api._deny()
                ticket.host_entered=True
        r=_Reservation(pin,kind,ticket)
        _READS.setdefault(pin,set()).add(r)
        return r

def store_read_enter(store,ticket):
    return _reserve(store._lease.integrity,'store',ticket,store=store)

def host_read_enter(pin,path,ticket,reference,require_reference):
    return _reserve(pin,'host',ticket,path=path,reference=reference,require_reference=require_reference)

def _release(r,positive):
    with api._LOCK:
        if type(r) is not _Reservation or r not in _READS.get(r.pin,()):api._deny()
        # A nonpositive exit is deliberately retained; no optimistic release.
        if not positive:return
        t=r.ticket
        if t is not None:
            if r.kind=='host':
                if t.db is None or t.host_closed:api._deny()
                t.host_closed=True
            else:
                if not t.host_closed or t.store_closed:api._deny()
                t.store_closed=True
        _READS[r.pin].remove(r)
        if not _READS[r.pin]:del _READS[r.pin]

def host_read_exit(r,positive):_release(r,positive)
def store_read_exit(r,positive):_release(r,positive)

def checked_reader(t,db):
    from project_pump_ready_history import _HistoryTicket,checked_reader as history_checked
    if type(t) is _HistoryTicket:return history_checked(t,db)
    ctx=t.ctx
    with api._LOCK:
        if (type(t) is not _ReadTicket or _PREFLIGHT.get(ctx.pin) is not ctx or ctx.ticket is not t
                or ctx.phase not in ('PREFLIGHT','RUN_PREPARING','RUN_SPENT','CLAIMED','RUNNING') or ctx.observing or ctx.thread!=threading.get_ident()
                or not t.host_entered or t.db is not None
                or type(db) is not host.HostConnection or db._fixture is not ctx.pin
                or db._component!='read' or db._before!=(t.pair or ctx.permit.proof.pair)):api._deny()
        t.db=db
    if host._anchor_bytes(ctx.store._lease.db)!=(t.raw or ctx.permit.proof.raw):api._deny()

def _hash(raw):return hashlib.sha256(raw).hexdigest()

def scope_digest(p):
    x=p.proof;h=x.permit;s=h.bridge.approval
    return mh.digest('NAZERA/pump-ready-run/1\n'+mh.canonical([
        x.claim.row(),x.association.row(),x.project_digest,x.pair.ledger_sha256,x.pair.metadata_sha256,_hash(x.raw),
        h.transition_id,h.approval.approval_id,s.consent_id,s.body_sha256,s.old_sha256,s.expected_revision,
        h.saved.revision,h.saved.draft_sha256,h.saved.pair.ledger_sha256,h.saved.pair.metadata_sha256,h.saved.anchor_sha256,
        x.enable_proof[0].approval_id,x.enable_proof[0].expires_ns,p.transition_id,p.expires_ns,p.read.read_id,p.read.expires_ns,p.read.original.expires_ns,
        p.binding.approval.consent_id,execution.pump_run_digest(p.run),mh.digest(h.approval.session.token)]))

def _shape(owner,p,project,conversation,mid):
    if (type(p) is not ReadyRunPermit or type(p.proof) is not ReadyPublicationProof
            or type(p.binding) is not execution.PumpPublicationClaimBinding
            or type(p.run) is not execution.PumpRunApproval or type(p.read) is not ReadyRunReadPermit
            or not isinstance(owner,ReadyRunOwner)):api._deny()
    x=p.proof;ctx=x.context;c=x.claim
    if (type(c) is not mh.Claim or type(ctx) is not ready._Context
            or (project,conversation,mid)!=(c.project_id,c.conversation_id,c.mission_id)
            or any(type(i) is not str for i in (project,conversation,mid))):api._deny()
    pin=ctx.pin;h=x.permit;b=p.binding;a=b.approval;r=p.read
    if (type(a) is not execution.PumpPublicationClaimApproval or type(r.original) is not hand.ReadPermit
            or type(h) is not ready.InputReadyPermit or not isinstance(b.owner,execution.PumpClaimOwner)
            or not isinstance(p.reader,ReadyRunReadOwner)
            or x is not ctx.ready_proof or h is not ctx.permit or x.binding is not ctx.binding
            or x.pair!=ctx.pair or x.raw!=ctx.raw or x.receipt!=hand.Receipt('READY',mission_id=mid,project_id=project,conversation_id=conversation,saved_revision=h.saved.revision)
            or a.binding is not x.binding or a.claim is not c or a.association is not x.association
            or p.run.binding is not b or r.proof is not x or a.permit is not r.original
            or r.original.goal is not h.approval.goal or r.original.claim is not c
            or r.original.parent_identity!=h.approval.parent_identity
            or r.original.workspace_exclusion is not h.approval.workspace_exclusion
            or a.session!=h.approval.session or r.original.session!=a.session
            or a.ready_pair!=x.pair or a.anchor_sha256!=_hash(x.raw) or a.policy_sha256!=pump.IDENTITY
            or a.input_pins!=pump.INPUT_PINS or p.run.pins!=recipe.PINS or a.recipe!=recipe.RECIPE or p.run.recipe!=recipe.RECIPE
            or a.limits!=(4,0,0,1,180) or any(type(n) is not int for n in a.limits)
            or a.run_sha256!=execution.pump_run_digest(p.run)
            or h.saved.draft_sha256!=c.draft_sha256 or h.saved.revision!=c.saved_revision
            or mh.digest(pump.canonical_goal(h.request.parameters))!=c.draft_sha256
            or p.scope_sha256!=scope_digest(p)):api._deny()
    if (type(x.enable_proof) is not tuple or len(x.enable_proof)!=2
            or x.enable_proof is not getattr(pin,'_pump_enable_proof',None)
            or getattr(pin,'_pump_enable',None) is not None or not pin._enable_spent
            or type(x.enable_proof[0]) is not host.EnableApproval or not isinstance(x.enable_proof[1],host.PumpEnableOwner)):api._deny()
    enable,enable_owner=x.enable_proof
    old=(h.bridge.slot.owner,h.bridge.reader,h.bridge.new_reader,h.bridge.writer,ctx.owner,h.approval.goal.owner,pin._pump_owner,enable_owner)
    fresh=(owner,b.owner,p.reader)
    if len({id(v) for v in fresh})!=3 or any(v is k for v in fresh for k in old):api._deny()
    if any(isinstance(v,(hand.Owner,api.InputSlotOwner,api.InputReadOwner,api.InputSaveOwner,goal.GoalFixtureOwner,host.PumpBootstrapOwner,host.PumpEnableOwner,
                         execution.PumpArtifactReadOwner,execution.ResearchArtifactReadOwner,execution.SoftwareArtifactReadOwner)) for v in fresh):api._deny()
    if isinstance(owner,(execution.Owner,ReadyRunReadOwner)) or isinstance(b.owner,(execution.RunOwner,ReadyRunReadOwner)) or isinstance(p.reader,(execution.Owner,execution.RunOwner)):api._deny()
    ids=(p.transition_id,r.read_id,a.consent_id,p.run.consent_id,c.approval_id,c.mission_id,h.transition_id,h.bridge.approval.consent_id,
         h.bridge.old.read_id,h.bridge.new.read_id,pin._handoff_source,pin._pump_approval.approval_id)
    if pin._handoff_source!=enable.approval_id or enable.identity is not pin.identity or enable.ledger_sha256!=x.pair.ledger_sha256:api._deny()
    if len(set(ids))!=len(ids) or any(not mh.hexvalue(i,32) or i=='0'*32 for i in ids):api._deny()
    expiry=(p.expires_ns,r.expires_ns,a.expires_ns,p.run.expires_ns,r.original.expires_ns)
    ceiling=min(h.expires_ns,h.approval.expires_ns,h.bridge.slot.approval.expires_ns,h.bridge.approval.expires_ns,
                h.bridge.old.expires_ns,h.bridge.new.expires_ns,pin._pump_approval.expires_ns,enable.expires_ns)
    if any(not api._expiry(t) or t>ceiling for t in expiry):api._deny()
    return ctx,pin

def _structural(ctx):
    x=ctx.permit.proof;old=x.context;pin=ctx.pin;b=ctx.permit.binding
    with api._LOCK:
        if (_PREFLIGHT.get(pin) is not ctx or ctx.phase not in ('PREFLIGHT','RUN_PREPARING','RUN_SPENT','CLAIMED','RUNNING') or ctx.thread!=threading.get_ident()
                or ready._RETIRED.get(pin) is not old or old.active or old.stage!='done' or old.ticket is not None
                or old.ready_proof is not x or old.permit.phase.phase!='READY_ONLY'
                or not old.owner._spent or not ready._registered_locked(old)
                or pin._failed or pin.mode!=2 or getattr(pin,'_pump_active',None) is not None
                or (not ctx.published and (b.owner._binding is not None or b.owner._active is not None or b.owner._entered
                or pin in execution._SPENT or pin in execution._RUN_SPENT
                or pin in execution._RUNS or pin in execution._PUMP_PENDING))
                or (ctx.published and not markers_locked(old))
                or (ctx.published and ctx.phase=='RUN_PREPARING' and
                    (pin in execution._RUN_SPENT or pin in execution._SPENT or pin in execution._PUMP_PENDING
                     or b.owner._active is not None or b.owner._entered))
                or (ctx.phase in ('RUN_SPENT','CLAIMED','RUNNING') and
                    (pin not in execution._RUN_SPENT or execution._PUMP_PENDING.get(pin)!=(ctx.owner,ctx.permit.run)))
                or (ctx.phase in ('CLAIMED','RUNNING') and (pin not in execution._SPENT or not b.owner._entered))
                or (ctx.phase=='RUNNING' and (ctx.run is None or execution._RUNS.get(pin) is not ctx.run))
                or (ctx.phase!='RUNNING' and pin in execution._RUNS)
                or (ctx.phase=='RUN_SPENT' and pin in execution._SPENT and b.owner._active is not ctx.admission)
                or authority._STOP.is_set()):api._deny()

def _observed(ctx):
    _structural(ctx)
    if ctx.observing:api._deny()
    ctx.observing=True
    try:
        p=ctx.permit;x=p.proof;b=p.binding;a=b.approval;r=p.read
        _shape(ctx.owner,p,x.claim.project_id,x.claim.conversation_id,x.claim.mission_id)
        if (ctx.owner.approved_ready_run() is not p or ctx.owner.approved_run() is not p.run
                or b.owner.approved_execution() is not a or p.reader.approved_ready_read() is not r):api._deny()
        seen=ctx.owner.observe_ready_run();run=ctx.owner.observe_run();claim=b.owner.observe_execution();read=p.reader.observe_ready_read()
        if (type(seen) is not ReadyRunPermit or seen is p or seen!=p
                or any(getattr(seen,k) is not getattr(p,k) for k in ('proof','binding','run','reader','read'))
                or type(run) is not execution.PumpRunApproval or run is p.run or run!=p.run or run.binding is not b
                or type(claim) is not execution.PumpPublicationClaimApproval or claim is a or claim!=a
                or claim.binding is not x.binding or claim.permit is not r.original
                or type(read) is not ReadyRunReadPermit or read is r or read!=r or read.proof is not x or read.original is not r.original):api._deny()
        enable,issuer=x.enable_proof
        seen_enable=issuer.observe_enable()
        if (issuer.approved_enable() is not enable or type(seen_enable) is not host.EnableApproval
                or seen_enable is enable or seen_enable!=enable or seen_enable.identity is not enable.identity):api._deny()
        if (ready._observed(x.context.owner,x.permit) is not ctx.store
                or hand._claim(x.binding,x.permit.approval,ctx.store)!=x.claim
                or host._anchor_bytes(ctx.store._lease.db)!=expected_raw(ctx)):api._deny()
        if (type(p.run.source_identities) is not tuple or
                any(type(row) is not tuple or len(row)!=5 or any(type(i) is not int for i in row) for row in p.run.source_identities)
                or recipe.reviewed_files(p.run.pins)!=p.run.source_identities):api._deny()
        if (ctx.owner.approved_ready_run() is not p or ctx.owner.approved_run() is not p.run
                or b.owner.approved_execution() is not a or p.reader.approved_ready_read() is not r
                or not ready._paired(x.permit.bridge.slot)):api._deny()
    finally:ctx.observing=False
    _structural(ctx)

def _entry(owner,permit,p,c,mid,*,closure=False):
    """Reserve once; either terminal preflight HOLD or the same-call closure.
    The old preparation context is never reactivated or adopted.
    """
    ctx=None;locked=False;phase=None
    try:
        old,pin=_shape(owner,permit,p,c,mid)
        phase=old.permit.phase
        if not phase.lock.acquire(False):return _DENIED
        locked=True
        with api._LOCK:
            if (pin in _PREFLIGHT or ready._RETIRED.get(pin) is not old
                    or old.active or old.stage!='done' or old.ticket is not None
                    or not ready._registered_locked(old) or old.permit.phase.phase!='READY_ONLY'
                    or _READS.get(pin) or ready._READERS.get(pin) or ready._METADATA.get(pin)
                    or api._UNBOUND_WRITES.get(pin) or pin in api._ACTIVE or authority._STOP.is_set()):return _DENIED
            ctx=_Preflight(permit,owner,pin,old.store,threading.get_ident())
            _PREFLIGHT[pin]=ctx
        _observed(ctx)
        x=permit.proof;st=ctx.store
        # Use the real original selected reader. No database or file read
        # leaves this purpose scope. Generic host reads are denied.
        t=_ReadTicket(ctx);ctx.ticket=t
        with st._transaction(_pump_ready_reader=t):
            db=st._conn
            if t.db is not db:api._deny()
            execution._selected(permit.binding,st,db,claimed=False)
            meta,project,state=host._metadata_parts(db)
            if (meta!=x.pair.metadata_sha256 or project!=x.project_digest or state[1]!=(x.claim.row(),)
                    or state[4]!=(x.association.row(),) or len(state[2])!=1 or len(state[3])!=1 or state[6]
                    or host.ledger_v1(db)!=x.pair.ledger_sha256):api._deny()
        if not t.host_closed or not t.store_closed:api._deny()
        with callback_guard(pin),hand._directory(st,permit.read.original,mid,create=False) as (folder,fd,_,info):
            hand._file(folder,fd,info,x.claim,x.association,pin=pin)
            execution._inventory(folder,(),{'mission.md'})
        _observed(ctx)
        with api._LOCK:
            if _READS.get(pin) or ctx.ticket is not t or authority._STOP.is_set() or not ready._registered_locked(old):api._deny()
            ctx.checked=True
            ctx.phase='RUN_PREPARING' if closure else 'RUN_HOLD'
            ctx.pair=x.pair;ctx.raw=x.raw;ctx.ticket=None if closure else t
        if not closure:return HOLD
        publish(ctx)
        result=execution.run_pump(owner,permit.run,_ready_run=ctx)
        if result.status!='PUMP_ARTIFACTS_VERIFIED':
            ctx.phase='RUN_UNCERTAIN' if pin in execution._RUN_SPENT else 'RUN_HOLD'
            return result
        if ctx.phase!='PAUSED_NO_FURTHER_DISPATCH':api._deny()
        from project_pump_ready_history import freeze
        freeze(ctx,result)
        return result
    except Exception:
        if ctx is not None:
            with api._LOCK:ctx.phase='RUN_UNCERTAIN' if ctx.pin in execution._RUN_SPENT else 'RUN_HOLD'
            if ctx.pin in execution._RUN_SPENT:
                ctx.pin.poison()
                return execution.UNCERTAIN
        return _DENIED
    finally:
        if locked:phase.lock.release()

def verify_ready_preflight(owner,permit,p,c,mid):
    return _entry(owner,permit,p,c,mid)

def run_confirmed_ready(owner,permit,p,c,mid):
    return _entry(owner,permit,p,c,mid,closure=True)

def markers_locked(old):
    ctx=_PREFLIGHT.get(old.pin)
    if ctx is None or not ctx.published:return False
    b=ctx.permit.binding
    return (getattr(old.permit.bridge.slot.approval.server,execution._ATTR,None) is b
            and getattr(old.pin,'_pump_execution_binding',None) is b
            and b.owner._binding is b
            and getattr(old.pin,'_pump_run_claim_digest',None)==ctx.claim_digest
            and getattr(old.pin,'_pump_result_witness',None) is ctx.witness)

def publish(ctx):
    _observed(ctx)
    b=ctx.permit.binding;server=b.approval.binding.goal.approval.server
    with api._LOCK:
        if ctx.phase!='RUN_PREPARING' or ctx.published or _READS.get(ctx.pin) or not ready._registered_locked(ctx.permit.proof.context):api._deny()
        ctx.published=True
        b.owner._binding=b
        ctx.pin._pump_execution_binding=b
        setattr(server,execution._ATTR,b)

def expected_raw(ctx):
    return ctx.writer.after_raw if ctx.writer is not None and ctx.writer.after_raw is not None else (ctx.raw or ctx.permit.proof.raw)

def validate_context(ctx,b):
    if type(ctx) is not _Preflight or ctx.permit.binding is not b or ctx.observing or not ctx.published:api._deny()
    _observed(ctx)
    return ctx.store

def enter_core(ctx,owner,approval):
    if type(ctx) is not _Preflight or ctx.owner is not owner or ctx.permit.run is not approval:api._deny()
    validate_context(ctx,approval.binding)
    with api._LOCK:
        if ctx.phase!='RUN_PREPARING' or ctx.core_entered:api._deny()
        ctx.core_entered=True

@contextmanager
def callback_guard(pin):
    # Validation callbacks never inherit an entry, writer, or reader ticket.
    ctx=_PREFLIGHT.get(pin)
    if ctx is None or ctx.observing:
        yield
        return
    ctx.observing=True
    try:yield
    finally:ctx.observing=False

def for_run(run):
    ctx=_PREFLIGHT.get(run.pin)
    if ctx is None:return None
    if ctx.run is not run or execution._RUNS.get(run.pin) is not run:api._deny()
    return ctx

def for_db(db):
    t=getattr(db,'_ready_run_writer',None)
    if t is None:return None
    if type(t) is not _RunWriterTicket or t.db is not db or t.ctx.writer is not t:api._deny()
    return t.ctx

def claim_digest(a):
    ctx=_PREFLIGHT.get(a.binding.goal.approval.read.pin)
    return ctx.permit.scope_sha256 if ctx is not None and ctx.published and ctx.permit.binding.approval is a else None

@contextmanager
def selected_reader(ctx):
    if ctx is None:
        api._deny()
    validate_context(ctx,ctx.permit.binding)
    if ctx.ticket is not None or _READS.get(ctx.pin):api._deny()
    t=_ReadTicket(ctx,pair=ctx.pair,raw=ctx.raw)
    ctx.ticket=t
    try:
        with ctx.store._transaction(_pump_ready_reader=t):yield
        if not t.host_closed or not t.store_closed or host._anchor_bytes(ctx.store._lease.db)!=t.raw:api._deny()
        validate_context(ctx,ctx.permit.binding)
    finally:ctx.ticket=None

@dataclass(eq=False)
class _RunWriterTicket:
    ctx:_Preflight
    component:str
    subject:object
    before:host.SnapshotPair
    raw:bytes
    db:object=None
    opened:bool=False
    begins:int=0
    probe_rolled_back:bool=False
    after:object=None
    after_raw:bytes|None=None
    committed:bool=False
    closed:bool=False
    children:int=0

def writer_ticket(ctx,component,subject):
    validate_context(ctx,ctx.permit.binding)
    if ctx.writer is not None or ctx.ticket is not None or _READS.get(ctx.pin):api._deny()
    if component=='pump_claim':
        if ctx.phase!='RUN_SPENT' or ctx.admission is not subject:api._deny()
    elif ctx.phase!='RUNNING' or ctx.run is not subject or dict(zip(pump.PHASES,('claimed','decision','action','tool'))).get(component)!=subject.phase:api._deny()
    t=_RunWriterTicket(ctx,component,subject,ctx.pair,ctx.raw)
    ctx.writer=t
    return t

def writer_connect(pin,path,component,t):
    if (type(t) is not _RunWriterTicket or t.ctx.pin is not pin or t.ctx.writer is not t
            or t.opened or t.component!=component or str(path)!=pin.identity.database):api._deny()
    validate_context(t.ctx,t.ctx.permit.binding)
    t.opened=True

def bind_writer(t,db):
    if type(t) is not _RunWriterTicket or not t.opened or t.db is not None or t.ctx.writer is not t:api._deny()
    t.db=db;db._ready_run_writer=t

def writer_begin(db):
    ctx=for_db(db)
    if ctx is None:api._deny()
    t=ctx.writer
    validate_context(ctx,ctx.permit.binding)
    if t.begins>=2 or t.begins==1 and not t.probe_rolled_back or t.committed:api._deny()
    t.begins+=1

def writer_checked(db):
    ctx=for_db(db)
    if ctx is not None and (db._before!=ctx.writer.before or db._anchor_before!=ctx.writer.raw):api._deny()

def writer_rollback(db):
    ctx=for_db(db)
    if ctx is not None and ctx.writer.begins==1:ctx.writer.probe_rolled_back=True

def writer_allowed(db):
    try:
        ctx=for_db(db)
        t=ctx.writer
        return (not ctx.observing and not ctx.pin._failed and not authority._STOP.is_set()
                and ctx.thread==threading.get_ident() and t.begins==2 and t.probe_rolled_back and not t.committed
                and t.after_raw is None and not t.closed and t.component==db._component
                and writer_markers(ctx)
                and (db._selected_admission is t.subject if t.component=='pump_claim' else db._selected_run is t.subject))
    except Exception:return False

def writer_markers(ctx):
    with api._LOCK:return ready._registered_locked(ctx.permit.proof.context)

def checked_scope(db,*,runtime=False):
    ctx=_PREFLIGHT.get(db._fixture)
    if ctx is None:return
    if ctx.phase=='PAUSED_NO_FURTHER_DISPATCH':
        from project_pump_ready_history import checked_scope as history_scope
        return history_scope(db,runtime=runtime)
    if ctx.observing or ctx.thread!=threading.get_ident() or not writer_markers(ctx):api._deny()
    if db._component=='read':
        t=ctx.ticket
        if type(t) is not _ReadTicket or t.db is not db or t.purpose!='selected' or t.host_closed:api._deny()
        if runtime and (ctx.run is None or ctx.phase!='RUNNING' or t.pair!=ctx.run.expected):api._deny()
    else:
        t=ctx.writer
        if type(t) is not _RunWriterTicket or t.db is not db or t.begins!=2 or t.committed or t.closed:api._deny()
        if runtime and not writer_allowed(db):api._deny()

def writer_fence(db,stage,after):
    ctx=for_db(db)
    if ctx is None:return
    t=ctx.writer
    if t.begins!=2 or ctx.store._conn is not db or ctx.observing or t.closed:api._deny()
    raw=host._anchor_bytes(ctx.store._lease.db)
    if stage=='before':
        if raw!=t.raw or db._before!=t.before or db._anchor_before!=t.raw or t.after is not None:api._deny()
        t.after=after
    elif stage=='anchored':
        if after!=t.after or host._decode_anchor(raw)!=after:api._deny()
        t.after_raw=raw
    elif stage=='committed':
        if t.after!=after or t.after_raw!=raw or t.children!=1:api._deny()
        t.committed=True
    else:api._deny()
    validate_context(ctx,ctx.permit.binding)

@contextmanager
def child_reader(db,purpose):
    ctx=for_db(db);t=ctx.writer
    if (ctx.ticket is not None or t.after_raw is None or t.children!=(0 if purpose=='commit' else 1)
            or purpose=='phase' and not t.committed):api._deny()
    q=_ReadTicket(ctx,purpose=purpose,pair=t.after,raw=t.after_raw)
    ctx.ticket=q
    try:
        with host.read_transaction(db.host_path,fixture=ctx.pin,reference=t.after,require_reference=True,_pump_ready_reader=q) as reader:yield reader
        if not q.host_closed or host._anchor_bytes(ctx.store._lease.db)!=q.raw:api._deny()
        t.children+=1
    finally:ctx.ticket=None

def writer_closed(db):
    ctx=for_db(db)
    if ctx is not None:ctx.writer.closed=True

def writer_finish(t,positive):
    if t is None:return
    ctx=t.ctx
    if not positive or not t.closed or not t.committed or t.children!=(1 if t.component=='pump_claim' else 2):api._deny()
    validate_context(ctx,ctx.permit.binding)
    ctx.pair=t.after;ctx.raw=t.after_raw
    ctx.writer=None
    if t.component=='pump_claim':ctx.phase='CLAIMED'
