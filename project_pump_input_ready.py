"""Private, one-shot, same-pin input retirement and READY preparation."""
from abc import abstractmethod
from dataclasses import dataclass, field
import hashlib
import threading
import time
import weakref
import sys

import project_pump_input as api
import project_pump_input_http as http
import project_mission_handoff as hand
import project_mission_handoff_schema as mh
import project_mission_pump_schema as pump
import project_goal_preflight as goal
import security_state as host
import execution_authority as authority

# All registry accesses use api._LOCK; no ports or SQL under that lock.
_RETIRED=weakref.WeakKeyDictionary()
_READERS=weakref.WeakKeyDictionary()
_METADATA=weakref.WeakKeyDictionary()

def retired(pin):
    if type(pin) is not host.FixturePin:return False
    with api._LOCK:return pin in _RETIRED

def read_enter(pin):
    with api._LOCK:
        if pin in _RETIRED:api._deny()
        token=object();_READERS.setdefault(pin,set()).add(token);return token

def read_exit(pin,token):
    with api._LOCK:
        s=_READERS.get(pin)
        if s is not None:
            s.discard(token)
            if not s:_READERS.pop(pin,None)

def metadata_begin(db):
    pin=db._fixture
    if pin is None or pin.metadata_policy!=host.PROJECT_MISSION_PUMP_DEMAND_V1 or pin.mode!=2 or db._component!='metadata':return
    with api._LOCK:
        if pin in _RETIRED or getattr(db,'_pump_metadata_ticket',None) is not None:api._deny()
        token=object();_METADATA.setdefault(pin,set()).add(token);db._pump_metadata_ticket=token

def metadata_end(db):
    token=getattr(db,'_pump_metadata_ticket',None)
    if token is None:return
    with api._LOCK:
        s=_METADATA.get(db._fixture)
        if s is not None:
            s.discard(token)
            if not s:_METADATA.pop(db._fixture,None)
        db._pump_metadata_ticket=None

def metadata_allowed(db):
    with api._LOCK:
        return db._fixture not in _RETIRED and getattr(db,'_pump_metadata_ticket',None) in _METADATA.get(db._fixture,())

class InputReadyOwner(hand.Owner):
    @abstractmethod
    def approved_transition(self):...
    @abstractmethod
    def observe_transition(self):...

@dataclass(frozen=True,slots=True)
class InputReadyPermit:
    bridge:http.Binding=field(repr=False)
    phase:http._Phase=field(repr=False)
    request:api.InputRequest=field(repr=False)
    saved:api.InputSaved=field(repr=False)
    approval:hand.PumpApproval=field(repr=False)
    transition_id:str
    expires_ns:int

@dataclass(eq=False)
class _Context:
    owner:InputReadyOwner
    permit:InputReadyPermit
    store:object
    thread:int
    pair:host.SnapshotPair
    raw:bytes
    binding:object=None
    published:bool=False
    entered:bool=False
    active:bool=True
    observing:bool=False
    stage:str='handoff_claim'
    ticket:object=None
    invalid:bool=False
    attempted:bool=False
    ready_proof:object=None

    @property
    def pin(self):return self.store._lease.integrity

@dataclass(eq=False)
class _Ticket:
    ctx:_Context
    component:str
    db:object=None
    opened:bool=False
    begins:int=0
    after:object=None
    after_raw:bytes|None=None
    committed:bool=False

def _paired(slot):
    app=sys.modules.get('app')
    a=slot.approval
    return (app is not None and not app._closing and not app.OFFLINE_DEMO
            and app._valid_token(a.session.token) and not authority._STOP.is_set())

def _shape(owner,p,project,conversation):
    if type(p) is not InputReadyPermit or not isinstance(owner,InputReadyOwner) or type(p.bridge) is not http.Binding:api._deny()
    b=p.bridge;slot=b.slot;a=slot.approval;pin=a.read.pin
    if (type(p.phase) is not http._Phase or type(p.request) is not api.InputRequest or type(p.saved) is not api.InputSaved
            or type(p.approval) is not hand.PumpApproval or type(p.approval.goal) is not goal.GoalBinding
            or (project,conversation)!=(a.project_id,a.conversation_id)
            or type(project) is not str or type(conversation) is not str):api._deny()
    g=p.approval.goal.approval;sel=g.selection
    if (type(g) is not goal.GoalApproval or type(sel) is not goal.GoalSelection
            or (sel.project_id,sel.conversation_id,sel.revision,sel.draft_sha256,sel.category)!=(project,conversation,p.saved.revision,p.saved.draft_sha256,'ENGINEERING')
            or any(getattr(g,k) is not getattr(a,k) for k in ('server','read','draft','lease','pin_identity'))
            or g.generation!=a.generation or g.mode!='P' or g.stop_latch is not authority._STOP
            or p.approval.session!=a.session or p.approval.parameters!=p.request.parameters
            or p.approval.policy_sha256!=pump.IDENTITY or p.approval.tool_sha256!=pump.TOOL_SHA
            or p.approval.limits!=(4,0,0,1,180)
            or p.saved.revision!=b.new.expected_revision or p.request.expected_revision+1!=p.saved.revision
            or p.saved.draft_sha256!=p.request.goal_sha256 or p.saved.draft_sha256!=b.new.old_sha256
            or p.saved.status!='INPUT_SAVED' or p.saved.operational_authority is not False
            or type(p.saved.pair) is not host.SnapshotPair or not mh.hexvalue(p.saved.anchor_sha256,64)
            or (p.request.goal_sha256,p.request.body_sha256)!=(b.approval.goal_sha256,b.approval.body_sha256)
            or p.saved.pair.ledger_sha256!=b.approval.pair.ledger_sha256
            or mh.digest(pump.canonical_goal(p.request.parameters))!=p.saved.draft_sha256
            or any(not mh.hexvalue(i,32) or i=='0'*32 for i in (p.transition_id,p.approval.approval_id,p.approval.mission_id))
            or len({p.transition_id,p.approval.approval_id,p.approval.mission_id,b.approval.consent_id,b.old.read_id,b.new.read_id,pin._handoff_source})!=7
            or not api._expiry(p.expires_ns) or not api._expiry(p.approval.expires_ns)
            or p.approval.expires_ns>p.expires_ns
            or p.expires_ns>min(a.expires_ns,b.old.expires_ns,b.new.expires_ns,b.approval.expires_ns,pin._pump_approval.expires_ns)
            or any(owner is x for x in (slot.owner,b.reader,b.new_reader,b.writer,pin._pump_owner,p.approval.goal.owner))
            or isinstance(owner,(api.InputSlotOwner,api.InputSaveOwner,api.InputReadOwner,goal.GoalFixtureOwner,host.PumpBootstrapOwner,host.PumpEnableOwner))
            or any(p.approval.goal.owner is x for x in (slot.owner,b.reader,b.new_reader,b.writer,pin._pump_owner))):api._deny()
    from project_mission_execution import Owner as ClaimOwner,RunOwner,PumpArtifactReadOwner,ResearchArtifactReadOwner,SoftwareArtifactReadOwner
    if isinstance(owner,(ClaimOwner,RunOwner,PumpArtifactReadOwner,ResearchArtifactReadOwner,SoftwareArtifactReadOwner)) or isinstance(p.approval.goal.owner,(hand.Owner,api.InputSlotOwner,api.InputSaveOwner,api.InputReadOwner,ClaimOwner,RunOwner,PumpArtifactReadOwner,ResearchArtifactReadOwner,SoftwareArtifactReadOwner,host.PumpBootstrapOwner,host.PumpEnableOwner)):api._deny()
    return a,pin

def _observed(owner,p):
    a,pin=_shape(owner,p,p.bridge.slot.approval.project_id,p.bridge.slot.approval.conversation_id)
    if owner.approved_transition() is not p or owner.approved_handoff() is not p.approval:api._deny()
    seen=owner.observe_transition()
    if (type(seen) is not InputReadyPermit or seen is p or seen!=p
            or any(getattr(seen,k) is not getattr(p,k) for k in ('bridge','phase','request','saved','approval'))):api._deny()
    if not hand._same(p.approval,owner.observe_handoff(),hand.PumpApproval):api._deny()
    hand._session(owner,a.session)
    slot=p.bridge.slot;seen=slot.owner.observe_slot()
    if (slot.owner.approved_slot() is not a or type(seen) is not api.SlotApproval or seen is a or seen!=a
            or any(getattr(seen,k) is not getattr(a,k) for k in ('owner','server','read','draft','lease','pin_identity'))):api._deny()
    hand._session(slot.owner,a.session)
    api._permit(slot,p.bridge.new_reader,p.bridge.new)
    if (not _paired(slot) or pin._failed or pin.mode!=2 or pin.metadata_stop_observed()
            or owner.approved_transition() is not p or owner.approved_handoff() is not p.approval):api._deny()
    return goal._current(p.approval.goal,p.approval.goal.approval.selection,'P')

def _registered_locked(ctx):
    p=ctx.permit;b=p.bridge;s=b.slot;a=s.approval;server=a.server;pin=ctx.pin
    expected=ctx.binding if ctx.published else None
    from project_pump_ready_run import _PREFLIGHT,markers_locked
    new=_PREFLIGHT.get(pin)
    published=new is not None and new.published
    server_exceptions=(hand._ATTR,'_project_mission_execution_fixture') if published else (hand._ATTR,)
    # Do not import a new module (file I/O) under the registry lock.
    result_attrs=('_project_mission_pump_http_fixture','_project_mission_pump_http_read_permit')
    result_bridge=sys.modules.get('project_pump_ready_history_http')
    result_good=(not any(hasattr(server,k) for k in result_attrs) if result_bridge is None
                 else result_bridge.markers_locked(ctx))
    if result_good:server_exceptions+=result_attrs
    pin_exceptions=('_pump_binding','_pump_mid','_pump_active','_pump_execution_binding','_pump_result_witness') if published else ('_pump_binding','_pump_mid','_pump_active')
    good=(result_good and (not published or markers_locked(ctx)) and (not hand.research_isolated(server) and api._BOUND.get(server) is not None and api._BOUND[server]() is s
          and getattr(server,api.ATTR,None) is s and getattr(server,api.READ_ATTR,None) is s
          and getattr(server,http.ATTR,None) is b and getattr(server,http.READ_ATTR,None) is b.old
          and getattr(server,'_project_read_only_fixture',None) is a.read
          and getattr(server,'_project_draft_fixture',None) is a.draft
          and pin in api._PINS and pin in api._ATTEMPTED and pin not in api._ACTIVE
          and server not in api._BLOCKED and server not in http._BLOCKED
          and http._BOUND.get(server) is p.phase and p.phase.ref() is b
          and p.phase.request is p.request and p.phase.saved is p.saved
          and (pin not in _RETIRED or p.phase.phase in ('RETIRED_PREPARING','READY_ONLY','RETIRED_HOLD','RETIRED_UNCERTAIN'))
          and (getattr(server,hand._ATTR,None) is expected if ctx.published else not hasattr(server,hand._ATTR))
          and getattr(pin,'_pump_binding',None) is expected
          and getattr(pin,'_pump_mid',None)==(p.approval.mission_id if ctx.published else None)
          and not any(hasattr(server,k) for k in api._CONFLICTS if k not in server_exceptions)
          and not any(getattr(pin,k,None) is not None for k in api._PIN_CONFLICTS if k not in pin_exceptions)
          and (getattr(pin,'_pump_active',None) is None or getattr(pin,'_pump_active',None) is expected)))
    if not good:ctx.invalid=True;api._BLOCKED.add(server)
    return good and not ctx.invalid

def observe_retired(server,slot=None):
    """None means not retired; bool thereafter is classification, not admission."""
    with api._LOCK:
        for ctx in tuple(_RETIRED.values()):
            if ctx.permit.bridge.slot.approval.server is server:
                return _registered_locked(ctx) and (slot is None or slot is ctx.permit.bridge.slot)
    return None

def _live(ctx):
    if type(ctx) is not _Context or not ctx.active or ctx.thread!=threading.get_ident() or ctx.observing:api._deny()
    with api._LOCK:
        if _RETIRED.get(ctx.pin) is not ctx or ctx.permit.phase.phase!='RETIRED_PREPARING' or not _registered_locked(ctx):api._deny()
    ctx.observing=True
    try:
        if _observed(ctx.owner,ctx.permit) is not ctx.store:api._deny()
    finally:ctx.observing=False
    with api._LOCK:
        if not _registered_locked(ctx):api._deny()

def context_for(b):
    try:
        pin=b.goal.approval.read.pin
        with api._LOCK:ctx=_RETIRED.get(pin)
        if ctx is None or ctx.binding is not b:return None
        return ctx
    except Exception:return None

def admit_common(b,bound):
    ctx=context_for(b)
    if ctx is None or bound!=ctx.published:return False
    _live(ctx);return True

def bind_candidate(ctx,b):
    if type(ctx) is not _Context or ctx.binding is not None or b.owner is not ctx.owner or b.approval is not ctx.permit.approval:api._deny()
    _live(ctx);ctx.binding=b

def publish_binding(ctx,b):
    _live(ctx)
    with api._LOCK:
        if ctx.binding is not b or ctx.published or not _registered_locked(ctx):api._deny()
        pin=ctx.pin;server=b.goal.approval.server
        pin._pump_mid=b.approval.mission_id;pin._pump_binding=b;b.owner._binding=b
        setattr(server,hand._ATTR,b);ctx.published=True
        if not _registered_locked(ctx):api._deny()

def enter_core(ctx,b,a):
    if ctx is None or ctx.binding is not b or a is not ctx.permit.approval or ctx.entered:api._deny()
    # Mark before any callbacks.
    ctx.entered=True;_live(ctx)

def claim_digest(ctx,old):
    p=ctx.permit;s=p.bridge.approval;r=p.bridge.new;a=p.approval
    return mh.digest('NAZERA/pump-input-ready/1\n'+mh.canonical([old,p.transition_id,a.approval_id,a.mission_id,
        s.consent_id,s.body_sha256,s.old_sha256,s.expected_revision,s.pair.ledger_sha256,s.pair.metadata_sha256,s.anchor_sha256,
        r.read_id,r.expires_ns,p.saved.revision,p.saved.draft_sha256,p.saved.pair.ledger_sha256,p.saved.pair.metadata_sha256,
        p.saved.anchor_sha256,p.expires_ns]))

def issue_ticket(ctx,component):
    _live(ctx)
    if not ctx.entered or ctx.ticket is not None or ctx.stage!=component or not ctx.owner._spent or ctx.pin._pump_active is not ctx.binding:api._deny()
    ctx.ticket=_Ticket(ctx,component);return ctx.ticket

def connect_ticket(pin,path,component,t):
    if not retired(pin):
        if t is not None:api._deny()
        return
    if type(t) is not _Ticket or t.ctx.pin is not pin or t.ctx.ticket is not t or t.component!=component or t.opened or str(path)!=pin.identity.database:api._deny()
    _live(t.ctx);t.opened=True

def bind_db(t,db):
    if type(t) is not _Ticket or not t.opened or t.db is not None or t.ctx.ticket is not t:api._deny()
    t.db=db;db._input_ready_ticket=t

def begin_ticket(db):
    pin=db._fixture
    if pin is None or not retired(pin):return
    t=getattr(db,'_input_ready_ticket',None)
    if type(t) is not _Ticket or t.db is not db or t.ctx.ticket is not t or t.begins>=2 or t.committed:api._deny()
    _live(t.ctx);t.begins+=1

def check_begin(db):
    t=getattr(db,'_input_ready_ticket',None)
    if t is not None and (db._before!=t.ctx.pair or db._anchor_before!=t.ctx.raw):api._deny()

def writer_check(db,ctx,stage='before',after=None):
    _live(ctx);t=ctx.ticket
    if (type(t) is not _Ticket or t.db is not db or getattr(db,'_input_ready_ticket',None) is not t
            or t.begins!=2 or ctx.store._conn is not db or db._before!=ctx.pair or db._anchor_before!=ctx.raw):api._deny()
    raw=host._anchor_bytes(ctx.store._lease.db)
    if stage=='before':
        if raw!=ctx.raw:api._deny()
        if after is not None:
            if type(after) is not host.SnapshotPair or after.ledger_sha256!=ctx.pair.ledger_sha256:api._deny()
            t.after=after
    elif stage=='anchored':
        if t.after!=after or host._decode_anchor(raw)!=after:api._deny()
        t.after_raw=raw
    elif stage=='committed':
        if t.after!=after or raw!=t.after_raw or host._decode_anchor(raw)!=after:api._deny()
        t.committed=True
    else:api._deny()

def finish_ticket(ctx,t,positive):
    if ctx.ticket is not t:api._deny()
    try:
        if positive:
            _live(ctx)
            if not t.committed or host._anchor_bytes(ctx.store._lease.db)!=t.after_raw:api._deny()
            ctx.pair=t.after;ctx.raw=t.after_raw
            ctx.stage='handoff_publish' if t.component=='handoff_claim' else 'done'
    finally:ctx.ticket=None;t.db=None

def check_pair(ctx,db=None):
    _live(ctx)
    if host._anchor_bytes(ctx.store._lease.db)!=ctx.raw or (db is not None and db._before!=ctx.pair):api._deny()

def prepare_confirmed_input(owner,permit,p,c):
    ctx=None;locked=False
    try:
        a,pin=_shape(owner,permit,p,c);b=permit.bridge;state=permit.phase
        with http._LOCK:registered=http._BOUND.get(a.server) is state and a.server not in http._BLOCKED
        if not registered or not state.lock.acquire(False):return hand.HOLD
        locked=True
        if (state.phase!='NEW' or state.saved is not permit.saved or state.request is not permit.request
                or not http.registered(a.server,b.slot) or pin not in api._ATTEMPTED or retired(pin)
                or owner._spent or owner._binding is not None):return hand.HOLD
        st=_observed(owner,permit)
        view=http._read(b,state,lambda:_paired(b.slot),True)
        if view!=http._projection(api.InputRead(permit.saved.revision,permit.request.parameters,permit.saved.draft_sha256)):api._deny()
        raw=host._anchor_bytes(st._lease.db)
        if hashlib.sha256(raw).hexdigest()!=permit.saved.anchor_sha256 or host._decode_anchor(raw)!=permit.saved.pair:api._deny()
        with st._transaction():
            db=st._conn
            summary=st._owned(p,c)
            if summary.revision!=permit.saved.revision:api._deny()
            root=st._scope(p)
            if (root[4],mh.root_digest(root))!=(permit.approval.root_identity,permit.approval.root_binding_sha256):api._deny()
            if goal._validate_selected(summary,st._view(summary),permit.approval.goal.approval.selection)!=permit.request.goal:api._deny()
            if any(pump.state(db,pin)[1:]) or db._before!=permit.saved.pair:api._deny()
        hand._workspace(st,permit.approval)
        if _observed(owner,permit) is not st or not http.registered(a.server,b.slot) or host._anchor_bytes(st._lease.db)!=raw:api._deny()
        with api._LOCK:
            if (pin in _RETIRED or pin in api._ACTIVE or _READERS.get(pin) or _METADATA.get(pin)
                    or api._UNBOUND_WRITES.get(pin) or state.phase!='NEW' or authority._STOP.is_set()):return hand.HOLD
            ctx=_Context(owner,permit,st,threading.get_ident(),permit.saved.pair,raw)
            if not _registered_locked(ctx):return hand.HOLD
            _RETIRED[pin]=ctx;state.phase='RETIRED_PREPARING'
        check_pair(ctx)
        binding=hand._bind(owner,permit.approval.goal,permit.approval,hand._PumpBinding,_input_ready=ctx)
        receipt=hand.prepare_ready(binding,permit.approval,_input_ready=ctx)
        if (receipt!=hand.Receipt('READY',mission_id=permit.approval.mission_id,project_id=p,conversation_id=c,saved_revision=permit.saved.revision)
                or ctx.stage!='done'):api._deny()
        check_pair(ctx)
        claim=hand._claim(binding,permit.approval,st)
        with hand._directory(st,permit.approval,claim.mission_id,create=False) as (folder,fd,parent,info):
            with st._transaction():
                association=hand._scoped(st._conn,st,binding,claim,current=True)
                meta,project,selected_state=host._metadata_parts(st._conn)
                if meta!=ctx.pair.metadata_sha256 or selected_state[1]!=(claim.row(),) or selected_state[4]!=(association.row(),):api._deny()
                hand._file(folder,fd,info,claim,association,pin=pin)
            hand._file(folder,fd,info,claim,association,pin=pin)
        check_pair(ctx)
        from project_pump_ready_run import ReadyPublicationProof
        proof=ReadyPublicationProof(ctx,permit,binding,receipt,claim,association,ctx.pair,ctx.raw,project,getattr(pin,'_pump_enable_proof',None))
        with api._LOCK:
            if not _registered_locked(ctx) or authority._STOP.is_set() or not api._expiry(permit.expires_ns) or ctx.ready_proof is not None:api._deny()
            ctx.ready_proof=proof
            state.phase='READY_ONLY'
        return receipt
    except Exception:
        if ctx is not None and ctx.pin in _RETIRED:
            if ctx.owner._spent or ctx.pin._failed:
                ctx.pin.poison();ctx.permit.phase.phase='RETIRED_UNCERTAIN'
            else:ctx.permit.phase.phase='RETIRED_HOLD'
        return hand.HOLD
    finally:
        if ctx is not None:ctx.active=False
        if locked:permit.phase.lock.release()
