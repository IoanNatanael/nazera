"""Explicit synthetic READY_ONLY handoff. No HTTP, execution or ambient path."""
from abc import ABC, abstractmethod
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
import hashlib
import os
from pathlib import Path
import stat
import threading
import time
import weakref

import autonomous_ready as ready
import project_mission_handoff_schema as mh
import project_goal_preflight as goal
import security_state as host
import safe_artifacts as safe
from project_scope import RootProof, ScopeError, _anchor

# Classification only, never a capability. Once seen, not reclassified if a
# server loses attributes. Weak references retain no server beyond its life.
_SERVERS=weakref.WeakSet()
_SERVERS_LOCK=threading.Lock()
_EXECUTION_SERVERS=weakref.WeakSet()
_RESEARCH_SERVERS=weakref.WeakSet()
_PUMP_SERVERS=weakref.WeakSet()
_PUMP_INPUT_SERVERS=weakref.WeakSet()
_PUMP_INPUT_HTTP_SERVERS=weakref.WeakSet()
_ATTR='_project_mission_handoff_fixture'

def pump_input_http_isolated(server):
    if server is None:return False
    with _SERVERS_LOCK:
        try:seen=server in _PUMP_INPUT_HTTP_SERVERS
        except TypeError:seen=False
        yes=seen or hasattr(server,'_project_pump_input_http_fixture') or hasattr(server,'_project_pump_input_http_read_permit')
        if yes:
            try:_PUMP_INPUT_HTTP_SERVERS.add(server)
            except TypeError:pass
    if yes:
        # Metadata-only observation on every classified request, including
        # unrelated routes and deletion/orphan before the dedicated bridge.
        from project_pump_input_http import observe_marker
        observe_marker(server)
    return yes

def pump_input_isolated(server):
    """Denial classification only; no input permission or writer."""
    if server is None:return False
    http=pump_input_http_isolated(server)
    with _SERVERS_LOCK:
        try:seen=server in _PUMP_INPUT_SERVERS
        except TypeError:seen=False
        yes=seen or http or hasattr(server,'_project_pump_input_fixture') or hasattr(server,'_project_pump_input_read_permit')
        if yes:
            try:_PUMP_INPUT_SERVERS.add(server);_PUMP_SERVERS.add(server);_EXECUTION_SERVERS.add(server)
            except TypeError:pass
        return yes

def pump_isolated(server):
    if server is None:return False
    if pump_input_isolated(server):return True
    pin=getattr(getattr(server,'_project_read_only_fixture',None),'pin',None)
    with _SERVERS_LOCK:
        try:seen=server in _PUMP_SERVERS
        except TypeError:seen=False
        yes=(seen or hasattr(server,'_project_mission_pump_http_fixture')
             or hasattr(server,'_project_mission_pump_http_read_permit')
             or type(getattr(server,_ATTR,None)) is _PumpBinding
             or type(pin) is host.FixturePin and pin.metadata_policy==host.PROJECT_MISSION_PUMP_DEMAND_V1)
        if yes:
            try:_PUMP_SERVERS.add(server);_EXECUTION_SERVERS.add(server)
            except TypeError:pass
        return yes

def research_isolated(server):
    """Sticky denial classification, never a route or capability."""
    if server is None:return False
    pin=getattr(getattr(server,'_project_read_only_fixture',None),'pin',None)
    with _SERVERS_LOCK:
        try:seen=server in _RESEARCH_SERVERS
        except TypeError:seen=False
        yes=(seen or hasattr(server,'_project_mission_research_http_fixture')
             or hasattr(server,'_project_mission_research_http_read_permit')
             or type(getattr(server,_ATTR,None)) is _ResearchBinding
             or type(pin) is host.FixturePin and pin.metadata_policy==host.PROJECT_MISSION_RESEARCH_DELIVERY_V1)
        if yes:
            try:
                _RESEARCH_SERVERS.add(server);_EXECUTION_SERVERS.add(server)
            except TypeError:pass
        return yes

def execution_isolated(server):
    if server is None:return False
    if pump_isolated(server) or research_isolated(server):return True
    read=getattr(server,'_project_read_only_fixture',None)
    pin=getattr(read,'pin',None)
    with _SERVERS_LOCK:
        try:seen=server in _EXECUTION_SERVERS
        except TypeError:seen=False
        yes=(seen or hasattr(server,'_project_mission_execution_fixture')
             or (type(pin) is host.FixturePin and pin.metadata_policy in host._EXECUTION_POLICIES))
        if yes:
            try:_EXECUTION_SERVERS.add(server)
            except TypeError:pass
        return yes

def isolated_server(server):
    if server is None:return False
    if execution_isolated(server):return True
    read=getattr(server,'_project_read_only_fixture',None)
    pin=getattr(read,'pin',None)
    with _SERVERS_LOCK:
        try:seen=server in _SERVERS
        except TypeError:seen=False
        yes=(seen or hasattr(server,_ATTR) or
             (type(pin) is host.FixturePin and pin.metadata_policy==host.PROJECT_MISSION_HANDOFF_V1))
        if yes:
            try:_SERVERS.add(server)
            except TypeError:pass  # ordinary test doubles are not real servers
        return yes

def _deny():
    raise ScopeError('HOLD_DENIED')

@dataclass(frozen=True,slots=True)
class Session:
    token: str=field(repr=False)
    closing: bool=False

@dataclass(frozen=True,slots=True)
class Approval:
    goal: goal.GoalBinding
    approval_id: str
    mission_id: str
    expires_ns: int
    root_identity: str
    root_binding_sha256: str
    workspace_exclusion: RootProof
    parent_identity: tuple
    session: Session
    limits: tuple=(4,0,0,3,180)

@dataclass(frozen=True,slots=True)
class PumpApproval(Approval):
    parameters: object=None
    policy_sha256: str=''
    tool_sha256: str=''

@dataclass(frozen=True,slots=True)
class Spent:
    approval: Approval
    disposition: str='SPENT'

@dataclass(frozen=True,slots=True)
class ReadPermit:
    goal: goal.GoalBinding
    claim: mh.Claim
    parent_identity: tuple
    workspace_exclusion: RootProof
    session: Session
    expires_ns: int

class Owner(ABC):
    """Independent cooperating fixture owner, no native/OS consent claim."""
    def __init__(self):
        self._lock=threading.Lock()
        self._binding=None
        self._spent=False

    @abstractmethod
    def approved_handoff(self): ...
    @abstractmethod
    def observe_handoff(self): ...
    @abstractmethod
    def consume_handoff(self,approval): ...
    @abstractmethod
    def approved_read(self): ...
    @abstractmethod
    def observe_read(self): ...
    @abstractmethod
    def observe_session(self): ...

@dataclass(frozen=True,slots=True)
class Binding:
    owner: Owner
    goal: goal.GoalBinding
    approval: Approval | None

@dataclass(frozen=True,slots=True)
class _DemoBinding(Binding):
    """Private new-policy preparation only, no old HTTP marker/route."""

@dataclass(frozen=True,slots=True)
class _LocalBinding(Binding):
    """Private claim-only local turn, never an old demo binding."""

@dataclass(frozen=True,slots=True)
class _GeminiBinding(Binding):
    """Fresh private synthetic PUBLIC Gemini preparation, claim only."""

@dataclass(frozen=True,slots=True)
class _SoftwareBinding(Binding):
    pass

@dataclass(frozen=True,slots=True)
class _ResearchBinding(Binding):
    pass

@dataclass(frozen=True,slots=True)
class _PumpBinding(Binding):
    pass

@dataclass(frozen=True,slots=True)
class Receipt:
    status: str
    execution: str='HOLD_NOT_STARTED'
    operational_authority: bool=False
    mission_id: str | None=None
    project_id: str | None=None
    conversation_id: str | None=None
    saved_revision: int | None=None
    mode: str='demo'
    used: 'Used'=field(default_factory=lambda:Used())

@dataclass(frozen=True,slots=True)
class Used:
    steps: int=0
    local: int=0
    cloud: int=0
    tool: int=0

@dataclass(frozen=True,slots=True)
class Hold:
    status: str='HOLD'
    execution: str='HOLD_NOT_STARTED'
    operational_authority: bool=False

HOLD=Hold()

def bind(owner,goal_binding,approval=None):
    """One explicit binding per owner; None is a read-only binding."""
    if not isinstance(owner,Owner) or type(goal_binding) is not goal.GoalBinding:_deny()
    return _bind(owner,goal_binding,approval,Binding)

def _bind_demo(owner,goal_binding,approval):
    if not isinstance(owner,Owner) or type(goal_binding) is not goal.GoalBinding:_deny()
    return _bind(owner,goal_binding,approval,_DemoBinding)

def _bind_local(owner,goal_binding,approval):
    if not isinstance(owner,Owner) or type(goal_binding) is not goal.GoalBinding:_deny()
    return _bind(owner,goal_binding,approval,_LocalBinding)

def _bind_gemini(owner,goal_binding,approval):
    if not isinstance(owner,Owner) or type(goal_binding) is not goal.GoalBinding:_deny()
    return _bind(owner,goal_binding,approval,_GeminiBinding)

def _bind_software(owner,goal_binding,approval):
    if approval is None:_deny()
    return _bind(owner,goal_binding,approval,_SoftwareBinding)

def _bind_research(owner,goal_binding,approval):
    if approval is None:_deny()
    return _bind(owner,goal_binding,approval,_ResearchBinding)

def _bind_pump(owner,goal_binding,approval):
    if type(approval) is not PumpApproval or not isinstance(owner,Owner) or type(goal_binding) is not goal.GoalBinding:_deny()
    return _bind(owner,goal_binding,approval,_PumpBinding)

def _bind(owner,goal_binding,approval,cls,*,_input_ready=None):
    b=cls(owner,goal_binding,approval)
    with owner._lock:
        if owner._binding is not None:_deny()
        server=goal_binding.approval.server
        # Sticky classification is recorded even if subsequent approval fails.
        with _SERVERS_LOCK:
            _SERVERS.add(server)
            if cls is _ResearchBinding:_RESEARCH_SERVERS.add(server)
            if cls is _PumpBinding:_PUMP_SERVERS.add(server)
            if cls in (_DemoBinding,_LocalBinding,_GeminiBinding,_SoftwareBinding,_ResearchBinding,_PumpBinding):_EXECUTION_SERVERS.add(server)
        if hasattr(server,_ATTR):_deny()
        if _input_ready is not None:
            from project_pump_input_ready import bind_candidate
            if cls is not _PumpBinding:_deny()
            bind_candidate(_input_ready,b)
        _common(b,bound=False)
        if approval is not None:_approval(b,approval,bound=False)
        if cls is _LocalBinding:
            pin=goal_binding.approval.read.pin
            if approval is None or getattr(pin,'_local_mid',None) is not None:_deny()
            pin._local_mid=approval.mission_id
        elif cls is _GeminiBinding:
            pin=goal_binding.approval.read.pin
            if approval is None or getattr(pin,'_gemini_mid',None) is not None:_deny()
            pin._gemini_mid=approval.mission_id
        elif cls is _SoftwareBinding:
            pin=goal_binding.approval.read.pin
            if approval is None or getattr(pin,'_software_mid',None) is not None:_deny()
            pin._software_mid=approval.mission_id
        elif cls is _ResearchBinding:
            pin=goal_binding.approval.read.pin
            if approval is None or getattr(pin,'_research_mid',None) is not None:_deny()
            pin._research_mid=approval.mission_id
        elif cls is _PumpBinding:
            pin=goal_binding.approval.read.pin
            if getattr(pin,'_pump_binding',None) is not None:_deny()
            if _input_ready is not None:
                from project_pump_input_ready import publish_binding
                publish_binding(_input_ready,b)
                return b
            pin._pump_mid=approval.mission_id;pin._pump_binding=b
        owner._binding=b
        setattr(server,_ATTR,b)
    return b

def _session(owner,approved):
    s=owner.observe_session()
    if (type(s) is not Session or type(approved) is not Session or s is approved
            or s!=approved or type(s.closing) is not bool or s.closing
            or type(s.token) is not str or not s.token or not s.token.isascii() or len(s.token)>128):_deny()

def _common(b,*,bound=True):
    if type(b) not in (Binding,_DemoBinding,_LocalBinding,_GeminiBinding,_SoftwareBinding,_ResearchBinding,_PumpBinding) or not isinstance(b.owner,Owner) or type(b.goal) is not goal.GoalBinding:_deny()
    a=b.goal.approval
    if pump_input_isolated(a.server):
        from project_pump_input_ready import admit_common
        if type(b) is not _PumpBinding or not admit_common(b,bound):_deny()
    return _common_fields(b,bound=bound)

def _common_fields(b,*,bound=True):
    a=b.goal.approval
    if bound and (b.owner._binding is not b or getattr(a.server,_ATTR,None) is not b):_deny()
    policy={Binding:host.PROJECT_MISSION_HANDOFF_V1,_DemoBinding:host.PROJECT_MISSION_DEMO_EXECUTION_V1,
            _LocalBinding:host.PROJECT_MISSION_LOCAL_TURN_V1,_GeminiBinding:host.PROJECT_MISSION_GEMINI_TURN_V1,_SoftwareBinding:host.PROJECT_MISSION_SOFTWARE_DELIVERY_V1,_ResearchBinding:host.PROJECT_MISSION_RESEARCH_DELIVERY_V1,_PumpBinding:host.PROJECT_MISSION_PUMP_DEMAND_V1}[type(b)]
    if (type(b) is _SoftwareBinding and bound and
            (b.approval is None or getattr(a.read.pin,'_software_mid',None)!=b.approval.mission_id)):_deny()
    if (type(b) is _ResearchBinding and bound and
            (b.approval is None or getattr(a.read.pin,'_research_mid',None)!=b.approval.mission_id)):_deny()
    if (a.read.pin.metadata_policy!=policy or
            a.selection.category!=('RESEARCH' if type(b) is _ResearchBinding else 'SOFTWARE' if type(b) is _SoftwareBinding else 'ENGINEERING') or a.selection.draft_sha256!=mh.digest(ready.fixture_goal(policy,parameters=b.approval.parameters if type(b) is _PumpBinding else None))
            or os.name!='posix'):_deny()
    if type(b) is _PumpBinding:
        from project_mission_pump_schema import canonical_goal, TOOL_SHA, IDENTITY
        pa=b.approval
        if (type(pa) is not PumpApproval or pa.policy_sha256!=IDENTITY or pa.tool_sha256!=TOOL_SHA
                or mh.digest(canonical_goal(pa.parameters))!=a.selection.draft_sha256
                or b.owner is b.goal.owner or b.owner is a.read.pin._pump_owner
                or bound and (getattr(a.read.pin,'_pump_binding',None) is not b or getattr(a.read.pin,'_pump_mid',None)!=pa.mission_id)
                or any(hasattr(a.server,k) for k in ('_project_mission_software_http_fixture','_project_mission_research_http_fixture','_project_mission_research_http_read_permit','_project_mission_software_http_read_permit'))):_deny()
        if hasattr(a.server,'_project_mission_execution_fixture'):
            from project_mission_execution import PumpPublicationClaimBinding
            eb=a.server._project_mission_execution_fixture
            if type(eb) is not PumpPublicationClaimBinding or eb is not getattr(a.read.pin,'_pump_execution_binding',None) or eb.approval.binding is not b:_deny()
    store=goal._current(b.goal,a.selection,'P')
    if type(b) is _ResearchBinding:
        from project_mission_research_schema import check_inputs
        check_inputs()
    return store

def _same(a,b,cls):
    if type(a) is not cls or type(b) is not cls or a is b:return False
    return (a.goal is b.goal and a.workspace_exclusion is b.workspace_exclusion
            and a==b)

def _approval(b,a,*,bound=True):
    if type(b) is _PumpBinding and (type(a) is not PumpApproval or b.approval is not a):_deny()
    store=_common(b,bound=bound)
    if (type(a) is not (PumpApproval if type(b) is _PumpBinding else Approval) or b.approval is not a or a.goal is not b.goal
            or b.owner.approved_handoff() is not a or not _same(a,b.owner.observe_handoff(),type(a))
            or not mh.hexvalue(a.approval_id,32) or not mh.hexvalue(a.mission_id,32)
            or a.approval_id==a.mission_id or type(a.expires_ns) is not int
            or not time.monotonic_ns()<a.expires_ns<=time.monotonic_ns()+300_000_000_000
            or type(a.limits) is not tuple or any(type(x) is not int for x in a.limits)
            or a.limits!=ready.fixture_limits(store._lease.integrity.metadata_policy) or not mh.identity(a.root_identity)
            or not mh.hexvalue(a.root_binding_sha256,64)):_deny()
    _session(b.owner,a.session)
    _workspace(store,a)
    return store

def _read_permit(b,p,mid):
    if pump_input_isolated(b.goal.approval.server):_deny()
    store=_common(b)
    if (type(p) is not ReadPermit or p.goal is not b.goal or b.owner.approved_read() is not p
            or not _same(p,b.owner.observe_read(),ReadPermit)):_deny()
    return _read_fields(b,p,mid,store)

def _read_fields(b,p,mid,store):
    if (type(p) is not ReadPermit or p.goal is not b.goal
            or type(p.expires_ns) is not int or not time.monotonic_ns()<p.expires_ns
            or type(p.claim) is not mh.Claim or mid!=p.claim.mission_id):_deny()
    s=b.goal.approval.selection
    if (p.claim.project_id,p.claim.conversation_id,p.claim.saved_revision,p.claim.draft_sha256,p.claim.owner_generation)!=(
            s.project_id,s.conversation_id,s.revision,s.draft_sha256,b.goal.approval.generation):_deny()
    mh.claim_fields(p.claim,store._lease.integrity)
    _session(b.owner,p.session)
    _workspace(store,p)
    return store

def _fid(st):
    return st.st_dev,st.st_ino,st.st_uid

def _label(st):
    return ':'.join(str(v) for v in _fid(st))

def _private(st,directory):
    if (not (stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode))
            or st.st_uid!=os.geteuid() or st.st_mode&0o077 or st.st_ino<=0
            or not directory and st.st_nlink!=1):_deny()
    return st

def _workspace(store,permit):
    pin=store._lease.integrity
    ident=pin.identity
    workspace=Path(ident.workspace)
    # Exact POSIX synthetic path selected by existing independently pinned
    # fixture. Workspace exclusion must be an actual member of Store's list.
    if (not workspace.is_absolute() or workspace.resolve(strict=True)!=workspace
            or _fid(_private(workspace.lstat(),True))!=ident.workspace_identity
            or Path(ident.database)!=workspace/'studio.sqlite'
            or type(permit.workspace_exclusion) is not RootProof
            or not any(x is permit.workspace_exclusion for x in store._exclusions)):_deny()
    proof=permit.workspace_exclusion
    if (proof.canonical_path!=str(workspace) or proof.canonical_key!=str(workspace)
            or proof.object_identity!=_label(workspace.lstat())):_deny()
    actual=store._recheck(_anchor(proof))
    if (actual.canonical_path,actual.canonical_key,actual.object_identity)!=(proof.canonical_path,proof.canonical_key,proof.object_identity):_deny()
    base=workspace/'autonomous'
    if (type(permit.parent_identity) is not tuple or len(permit.parent_identity)!=3
            or any(type(x) is not int for x in permit.parent_identity)
            or _fid(_private(base.lstat(),True))!=permit.parent_identity):_deny()
    pin.check(store._lease.db)
    return base

def _selected(store,selection,root_identity,root_hash,*,current):
    summary=store._owned(selection.project_id,selection.conversation_id)
    if (summary.revision!=selection.revision if current else summary.revision<selection.revision):_deny()
    root=store._scope(selection.project_id)
    if root[4]!=root_identity or mh.root_digest(root)!=root_hash:_deny()
    pin=store._lease.integrity
    if current or pin.metadata_policy==host.PROJECT_MISSION_PUMP_DEMAND_V1:
        text=goal._validate_selected(summary,store._view(summary),selection)
        if text!=_expected_goal(pin):_deny()

def _expected_goal(pin):
    if pin is not None and pin.metadata_policy==host.PROJECT_MISSION_PUMP_DEMAND_V1:
        b=getattr(pin,'_pump_binding',None)
        if type(b) is not _PumpBinding or type(b.approval) is not PumpApproval:_deny()
        return ready.fixture_goal(pin.metadata_policy,parameters=b.approval.parameters)
    return ready.fixture_goal(pin.metadata_policy if pin is not None else None)

def _claim(b,a,store):
    s=b.goal.approval.selection
    pin=store._lease.integrity
    consent=mh.digest(mh.canonical([a.approval_id,a.mission_id,s.project_id,s.conversation_id,
             s.revision,s.draft_sha256,s.category,b.goal.approval.generation,mh.pin_digest(pin),
             a.root_identity,a.root_binding_sha256,a.expires_ns,a.limits,
             a.parent_identity,a.workspace_exclusion.object_identity]))
    if type(b) is _PumpBinding:
        consent=mh.digest(mh.canonical([consent,a.policy_sha256,a.tool_sha256,_expected_goal(pin),mh.digest(a.session.token)]))
        from project_pump_input_ready import context_for,claim_digest
        ctx=context_for(b)
        if ctx is not None:consent=claim_digest(ctx,consent)
    return mh.Claim(a.approval_id,a.mission_id,s.project_id,s.conversation_id,s.revision,
                    s.draft_sha256,b.goal.approval.generation,mh.pin_digest(pin),consent,
                    a.root_identity,a.root_binding_sha256)

@contextmanager
def _writer(store,component,*,_input_ready=None,_ready_run=None):
    if not store._busy.acquire(False):_deny()
    ticket=None;run_ticket=None;positive=False
    try:
        pin=store._lease.integrity
        if _input_ready is not None:
            from project_pump_input_ready import issue_ticket,finish_ticket
            ticket=issue_ticket(_input_ready,component)
        if _ready_run is not None:
            from project_pump_ready_run import writer_ticket,writer_finish
            if ticket is not None: _deny()
            run_ticket=writer_ticket(_ready_run,component,_ready_run.admission)
        with closing(host.connect(store._lease.db,must_exist=True,timeout=.1,fixture=pin,component=component,
                                  **({'_input_ready_ticket':ticket} if ticket is not None else {}),
                                  **({'_ready_run_ticket':run_ticket} if run_ticket is not None else {}))) as db:
            db.execute('PRAGMA foreign_keys=ON')
            db.execute('BEGIN IMMEDIATE')
            store._conn=db
            try:
                store._schema()
                yield db
                positive=True
            finally:
                if db.in_transaction:db.rollback()
                store._conn=None
    finally:
        try:
            if ticket is not None:finish_ticket(_input_ready,ticket,positive)
            if run_ticket is not None:writer_finish(run_ticket,positive)
        finally:store._busy.release()

def _preflight(b,a,store,claim,*,claimed):
    from project_pump_input_ready import context_for,check_pair
    ctx=context_for(b)
    with store._transaction():
        if ctx is not None:check_pair(ctx,store._conn)
        state=mh.state(store._conn,store._lease.integrity)
        if (state[1]!=(claim.row(),) if claimed else bool(state[1])) or any(state[2:]):_deny()
        _selected(store,b.goal.approval.selection,claim.root_identity,claim.root_binding_sha256,current=True)
    if _approval(b,a) is not store:_deny()
    if ctx is not None:check_pair(ctx)

@contextmanager
def _directory(store,permit,mid,*,create):
    base=_workspace(store,permit)
    with safe._directory(base) as (_,parent):
        if parent is None or _fid(_private(os.fstat(parent),True))!=permit.parent_identity:_deny()
        if create:
            os.mkdir(mid,mode=0o700,dir_fd=parent)  # no replace, even empty existing
            os.fsync(parent)
        with safe._directory(base,(mid,)) as (folder,fd):
            if fd is None:_deny()
            st=_private(os.fstat(fd),True)
            if _fid(os.stat(mid,dir_fd=parent,follow_symlinks=False))!=_fid(st):_deny()
            yield folder,fd,parent,st
            if (_fid(os.fstat(fd))!=_fid(st) or _fid(folder.lstat())!=_fid(st)
                    or _fid(os.stat(mid,dir_fd=parent,follow_symlinks=False))!=_fid(st)
                    or _fid(base.lstat())!=permit.parent_identity):_deny()

def _file(folder,fd,st,claim,association=None,*,pin=None):
    before=_private(os.stat('mission.md',dir_fd=fd,follow_symlinks=False),False)
    if _fid(folder.lstat())!=_fid(st):_deny()
    expected=_expected_goal(pin).encode('utf-8')
    size=len(expected)
    raw=safe.read_snapshot(folder,'mission.md',16384,digest=claim.draft_sha256,size=size,
                           identity=(before.st_dev,before.st_ino))
    after=_private(os.stat('mission.md',dir_fd=fd,follow_symlinks=False),False)
    if (raw!=expected or _fid(before)!=_fid(after)
            or before.st_ctime_ns!=after.st_ctime_ns or before.st_size!=after.st_size
            or _fid(folder.lstat())!=_fid(st)):_deny()
    if association is not None and (association.directory_identity,association.file_identity,
            association.mission_file_bytes,association.mission_file_sha256)!=(
                _label(st),_label(after),size,claim.draft_sha256):_deny()
    return _label(after),size

def _scoped(db,store,b,claim,*,current):
    from project_pump_input_ready import context_for,check_pair
    ctx=context_for(b)
    if ctx is not None:check_pair(ctx,db)
    state=mh.state(db,store._lease.integrity)
    if state[1]!=(claim.row(),) or len(state[4])!=1:_deny()
    _selected(store,b.goal.approval.selection,claim.root_identity,claim.root_binding_sha256,current=current)
    return mh.Association(*state[4][0])

def _receipt(c,pin=None):
    return Receipt('READY',mission_id=c.mission_id,project_id=c.project_id,
                   conversation_id=c.conversation_id,saved_revision=c.saved_revision,
                   mode='live' if pin is not None and pin.metadata_policy in (host.PROJECT_MISSION_LOCAL_TURN_V1,host.PROJECT_MISSION_GEMINI_TURN_V1) else 'demo')

def _pump_writer_check(db,pin,claim,*,stage="before",after=None):
    b=getattr(pin,'_pump_active',None)
    if type(b) is not _PumpBinding or b is not getattr(pin,'_pump_binding',None) or not b.owner._spent:_deny()
    store=_approval(b,b.approval)
    if store._lease.integrity is not pin or store._conn is not db or _claim(b,b.approval,store)!=claim:_deny()
    from project_pump_input_ready import context_for,writer_check,retired
    if retired(pin):
        ctx=context_for(b)
        if ctx is None:_deny()
        writer_check(db,ctx,stage,after)

def prepare_ready(binding,approval,*,_input_ready=None):
    """Claim -> one exclusive actual file -> atomic trio. Never start or replay."""
    b,a=binding,approval
    active_pin=None
    attempted_pin=None
    try:
        if pump_input_isolated(b.goal.approval.server):
            from project_pump_input_ready import enter_core
            enter_core(_input_ready,b,a)
        elif _input_ready is not None:_deny()
        store=_approval(b,a)
        c=_claim(b,a,store)
        _preflight(b,a,store,c,claimed=False)
        # One-use independent consent, locally spent before invoking port.
        with b.owner._lock:
            if b.owner._spent:_deny()
            b.owner._spent=True
            if _approval(b,a) is not store:_deny()
            if type(b) is _PumpBinding:attempted_pin=store._lease.integrity
            spent=b.owner.consume_handoff(a)
            if type(spent) is not Spent or spent.approval is not a or spent.disposition!='SPENT':_deny()
        if type(b) is _PumpBinding:
            if _approval(b,a) is not store:_deny()
            active_pin=attempted_pin;active_pin._pump_active=b
        with _writer(store,'handoff_claim',_input_ready=_input_ready) as db:
            if _approval(b,a) is not store or any(mh.state(db,store._lease.integrity)[1:]):_deny()
            _selected(store,b.goal.approval.selection,c.root_identity,c.root_binding_sha256,current=True)
            host.handoff_claim(db,c)
            if _approval(b,a) is not store:_deny()
            db.commit()
        _preflight(b,a,store,c,claimed=True)
        with _directory(store,a,c.mission_id,create=True) as (folder,fd,parent,st):
            if _approval(b,a) is not store:_deny()
            if safe.write_text(folder,'mission.md',_expected_goal(store._lease.integrity),exclusive=True)!=c.draft_sha256:_deny()
            os.fsync(fd);os.fsync(parent)
            file_id,size=_file(folder,fd,st,c,pin=store._lease.integrity)
            now=time.time();m=ready.fixture_checkpoint(c.mission_id,now,policy=store._lease.integrity.metadata_policy,parameters=a.parameters if type(b) is _PumpBinding else None)
            checkpoint=ready.dump(m);created=time.time()
            event=(1,c.mission_id,created,'created',ready.created_payload(m))
            association=mh.Association(c.mission_id,mh.digest(checkpoint),1,mh.digest(mh.canonical(event)),
                        c.draft_sha256,size,_label(st),file_id)
            with _writer(store,'handoff_publish',_input_ready=_input_ready) as db:
                if _approval(b,a) is not store:_deny()
                _selected(store,b.goal.approval.selection,c.root_identity,c.root_binding_sha256,current=True)
                _file(folder,fd,st,c,association,pin=store._lease.integrity)
                host.handoff_publish(db,c,checkpoint,created,association)
                if _approval(b,a) is not store:_deny()
                _file(folder,fd,st,c,association,pin=store._lease.integrity)
                db.commit()
            with store._transaction():
                if _scoped(store._conn,store,b,c,current=True)!=association:_deny()
                _file(folder,fd,st,c,association,pin=store._lease.integrity)
            _file(folder,fd,st,c,association,pin=store._lease.integrity)
            if _approval(b,a) is not store:_deny()
        # Positive reader exit and directory exit before release. Recheck
        # selected exact draft and owner once more, no mutation/read retry.
        with _directory(store,a,c.mission_id,create=False) as (folder,fd,parent,st):
            with store._transaction():
                if _scoped(store._conn,store,b,c,current=True)!=association:_deny()
                _file(folder,fd,st,c,association,pin=store._lease.integrity)
            _file(folder,fd,st,c,association,pin=store._lease.integrity)
        if _approval(b,a) is not store:_deny()
        return _receipt(c,store._lease.integrity)
    except Exception:
        if attempted_pin is not None:attempted_pin.poison()
        return HOLD
    finally:
        if active_pin is not None:active_pin._pump_active=None

def read_ready(binding,permit,mid):
    """Separate current exact historic read permit, never renew mutation."""
    b,p=binding,permit
    try:
        store=_read_permit(b,p,mid)
        c=p.claim
        with store._transaction():
            association=_scoped(store._conn,store,b,c,current=False)
            with _directory(store,p,mid,create=False) as (folder,fd,parent,st):
                _file(folder,fd,st,c,association,pin=store._lease.integrity)
        if _read_permit(b,p,mid) is not store:_deny()
        with _directory(store,p,mid,create=False) as (folder,fd,parent,st):
            _file(folder,fd,st,c,association,pin=store._lease.integrity)
        if _read_permit(b,p,mid) is not store:_deny()
        return _receipt(c,store._lease.integrity)
    except Exception:
        return HOLD

def verify_current_ready(binding,approval,permit,mid):
    """Read-only release verifier for the exact initial preparation receipt.

    Unlike historical read_ready, requires the original independently approved
    mutation selection still current, plus a separate already issued read
    permit. It never consumes approval, creates, repairs or writes.
    """
    b,a,p=binding,approval,permit
    try:
        store=_approval(b,a)
        if _read_permit(b,p,mid) is not store:_deny()
        c=_claim(b,a,store)
        if p.claim!=c or c.mission_id!=mid:_deny()
        with _directory(store,p,mid,create=False) as (folder,fd,parent,st):
            with store._transaction():
                association=_scoped(store._conn,store,b,c,current=True)
                _file(folder,fd,st,c,association,pin=store._lease.integrity)
            _file(folder,fd,st,c,association,pin=store._lease.integrity)
            if _approval(b,a) is not store or _read_permit(b,p,mid) is not store:_deny()
        if _approval(b,a) is not store or _read_permit(b,p,mid) is not store:_deny()
        return _receipt(c,store._lease.integrity)
    except Exception:
        return HOLD


def project_allowed(server,token):
    """Existing P routes only; classification alone never grants access."""
    try:
        if execution_isolated(server):return False
        b=getattr(server,_ATTR,None)
        _common(b)
        s=b.owner.observe_session()
        if type(s) is not Session or s.closing or s.token!=token:return False
        return True
    except Exception:return False
