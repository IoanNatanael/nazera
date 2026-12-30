"""Private, one-shot synthetic LOCAL history. No admission or effect port."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path
import sys
import threading
import time
from types import ModuleType

import project_mission_execution as execution
import project_mission_handoff as hand
import project_mission_local_turn_schema as schema
import project_mission_handoff_schema as mh
import security_state as host
import safe_artifacts as safe
import execution_authority as authority
import restricted_policy

PURPOSE='SELECTED_LOCAL_ARITHMETIC_PREVIEW_V1'
_ATTR='_project_selected_local_history_fixture'
_LOCK=threading.Lock()
_SLOTS={}
_IDS=set()
_ACTION=(192,'114ed75dab37e83e738a6c1896ad0aaea26ed17ac784bce4693a7aa6f801c2d0')
_RESULT=(154,'de46ac735ef58b7416d6722ea450091179ce6f6a48e8fd9f653003a39a38e430')

def need(value):
    if not value:execution._deny()

def _sha(raw):return hashlib.sha256(raw).hexdigest()

def _expiry(ns):
    now=time.monotonic_ns()
    return type(ns) is int and now<ns<=now+120_000_000_000

@dataclass(frozen=True,slots=True)
class EnrollmentApproval:
    run_owner: object=field(repr=False)
    run: execution.LocalRunApproval=field(repr=False)
    guard: object=field(repr=False)
    guard_module: object=field(repr=False)
    enrollment_id: str=field(repr=False)
    expires_ns: int
    pid: int

class EnrollmentOwner(ABC):
    @abstractmethod
    def approved_enrollment(self):...
    @abstractmethod
    def observe_enrollment(self):...

@dataclass(frozen=True,slots=True)
class LocalTerminalPublication:
    enrollment: EnrollmentApproval=field(repr=False)
    pair: host.SnapshotPair=field(repr=False)
    raw: bytes=field(repr=False)
    state: tuple=field(repr=False)
    action: str=field(repr=False)
    eid: str=field(repr=False)
    record: str=field(repr=False)
    steps: tuple=field(repr=False)
    folder: tuple=field(repr=False)
    entries: tuple=field(repr=False)
    snapshots: tuple=field(repr=False)
    claim_digest: str=field(repr=False)
    run_digest: str=field(repr=False)
    mission_identity: tuple=field(repr=False)

@dataclass(frozen=True,slots=True)
class LocalHistoryPermit:
    terminal: LocalTerminalPublication=field(repr=False)
    original: hand.ReadPermit=field(repr=False)
    purpose: str
    read_id: str=field(repr=False)
    expires_ns: int
    pid: int

class LocalHistoryOwner(ABC):
    @abstractmethod
    def approved_history(self):...
    @abstractmethod
    def observe_history(self):...

@dataclass(frozen=True,slots=True)
class SourceFacts:
    """Private typed data for the exact current selected scope, not a grant."""
    project_id: str=field(repr=False)
    conversation_id: str=field(repr=False)
    mission_id: str=field(repr=False)
    revision: int
    source_id: str=field(repr=False)
    execution_id: str=field(repr=False)
    action_id: str=field(repr=False)
    record_sha256: str=field(repr=False)
    read_id: str=field(repr=False)
    anchor_sha256: str=field(repr=False)
    action_sha256: str
    result_sha256: str
    expression: str='2+2'
    numerator: int=4
    denominator: int=1
    operational_authority: bool=False

@dataclass(eq=False)
class _Slot:
    owner: EnrollmentOwner
    approval: EnrollmentApproval
    store: object
    lease: object
    pin: host.FixturePin
    identity: host.FixtureIdentity
    server: object
    markers: tuple
    functions: tuple
    phase: str='ENROLLED'
    terminal: LocalTerminalPublication|None=None
    spent: bool=False
    bad: bool=False

@dataclass(frozen=True,slots=True)
class _LessonEvidence:
    action: bytes=field(repr=False)
    result: bytes=field(repr=False)

@dataclass(eq=False)
class _HistoricalLocal:
    slot: _Slot
    owner: LocalHistoryOwner
    permit: LocalHistoryPermit
    thread: int
    db: object=None
    observing: bool=False
    lesson: object=None
    projection: _LessonEvidence|None=None
    @property
    def mid(self):return self.permit.original.claim.mission_id

_ACTIVE={}

def _distinct(owner,slot):
    a=slot.approval.run.binding.approval
    need(all(owner is not x for x in (slot.owner,slot.approval.run_owner,a.binding.owner,
        a.binding.goal.owner,a.binding.goal.approval.owner,a.binding.goal.approval.verifier,
        slot.pin._observe,getattr(slot.pin._observe,'__self__',None),slot.store._verifier,
        a.binding.approval,a.permit)))

def _markers(server):
    return tuple(sorted((k,v) for k,v in vars(server).items()
                        if k.startswith(('_project_','_adaptive_')) and k!=_ATTR))

def _same_markers(slot):
    actual=_markers(slot.server)
    return (len(actual)==len(slot.markers) and all(k==q and v is w for (k,v),(q,w) in zip(actual,slot.markers))
            and getattr(slot.server,_ATTR,None) is slot.approval)

def _guard(slot):
    from project_selected_archive_export import SyntheticSecrets
    a=slot.approval;g=a.guard_module
    need(type(a.guard) is SyntheticSecrets and type(a.guard.values) is tuple
         and 0<len(a.guard.values)<=32 and all(type(v) is str and 0<len(v)<=512 for v in a.guard.values)
         and 'SYNTHETIC_KNOWN_SECRET' in a.guard.values
         and sys.modules.get('export_guard') is g
         and getattr(sys.modules.get('app'),'export_guard',None) is g
         and getattr(sys.modules.get('autonomous_engine'),'export_guard',None) is g
         and getattr(g.known_secrets,'__self__',None) is a.guard
         and getattr(g.known_secrets,'__func__',None) is SyntheticSecrets.known_secrets
         and tuple(getattr(g,k,None) for k in ('checked_bytes','checked_text','checked_record','permitted','patterns','contains_secret'))==slot.functions)
    for fn in slot.functions:
        need(getattr(fn,'__globals__',None) is g.__dict__ and
             getattr(getattr(fn,'__code__',None),'co_filename',None)==g.__file__)
    return g

def _envelope(slot,*,terminal=None):
    """Callback-free currentness; no authority delegated by an owner callback."""
    a=slot.approval; b=a.run.binding; c=b.approval; g=c.binding.goal.approval; pin=slot.pin
    app=sys.modules.get('app')
    need(_SLOTS.get(pin) is slot and not slot.bad and _same_markers(slot)
         and type(a.pid) is int and a.pid==os.getpid() and _expiry(a.expires_ns)
         and app is not None and not app._closing and app.OFFLINE_DEMO is False
         and app._session_token==c.permit.session.token==c.session.token
         and restricted_policy.RESTRICTED_SESSION is True and restricted_policy.OFFLINE_DEMO is False
         and authority.RESTRICTED_SESSION is True and authority._STOP is g.stop_latch
         and not g.stop_latch.is_set() and not pin.metadata_stop_observed()
         and pin.metadata_policy==schema.POLICY_NAME and pin.mode==2 and not pin._failed
         and slot.store is g.read.store and slot.store._lease is slot.lease is g.lease
         and slot.lease.integrity is pin is g.read.pin and pin.identity is slot.identity
         and slot.store._verifier is g.verifier and slot.store._exclusions is g.exclusions
         and b.owner._binding is b and c.binding.owner._binding is c.binding
         and c.binding.goal.owner._binding is c.binding.goal
         and type(c.expires_ns) is int and time.monotonic_ns()<min(c.expires_ns,c.permit.expires_ns,c.binding.approval.expires_ns)
         and slot.identity==g.pin_identity)
    _guard(slot)
    if terminal is not None:
        need(pin in execution._SPENT and pin in execution._RUN_SPENT
             and pin not in execution._RUNS and pin not in execution._LOCAL_PENDING
             and host._anchor_bytes(slot.lease.db)==terminal.raw
             and host._decode_anchor(terminal.raw)==terminal.pair)
        # Callback-free final physical identity checks on the already owned
        # original profile/workspace/DB and original lock descriptors.
        from profile_guard import _HANDLES
        ident=slot.identity
        for path,expected,directory in ((ident.profile,ident.profile_identity,True),
                (ident.workspace,ident.workspace_identity,True),(ident.database,ident.database_identity,False)):
            need(hand._fid(hand._private(Path(path).lstat(),directory))==expected)
        for path,fd,dev,ino,uid in ident.lock_identities:
            need(_HANDLES.get(path)==fd and hand._fid(os.fstat(fd))==(dev,ino,uid)
                 and hand._fid(hand._private((Path(path)/'.nazera-process.lock').lstat(),False))==(dev,ino,uid))
    return slot.store

def _observe_enrollment(slot):
    a=slot.approval
    need(slot.owner.approved_enrollment() is a)
    seen=slot.owner.observe_enrollment()
    need(type(seen) is EnrollmentApproval and seen is not a and seen==a
         and seen.run is a.run and seen.run_owner is a.run_owner and seen.guard is a.guard
         and seen.guard_module is a.guard_module)

def _typed_origin(a):
    need(type(a) is execution.LocalRunApproval and type(a.binding) is execution.LocalTurnBinding
         and type(a.binding.approval) is execution.LocalTurnApproval
         and type(a.binding.approval.binding) is hand._LocalBinding
         and type(a.binding.approval.binding.goal) is hand.goal.GoalBinding
         and type(a.binding.approval.binding.goal.approval) is hand.goal.GoalApproval)
    return a.binding.approval.binding.goal.approval

def enroll(owner,approval):
    """Before original run only; independent host approval, never caller data."""
    slot=None
    try:
        a=approval
        need(isinstance(owner,EnrollmentOwner) and type(a) is EnrollmentApproval
              and type(a.run) is execution.LocalRunApproval and type(a.run.binding) is execution.LocalTurnBinding
              and isinstance(a.run_owner,execution.RunOwner) and _expiry(a.expires_ns)
              and type(a.pid) is int and a.pid==os.getpid()
              and mh.hexvalue(a.enrollment_id,32) and a.enrollment_id!='0'*32)
        g=_typed_origin(a.run);b=a.run.binding;c=b.approval;pin=g.read.pin;store=g.read.store
        from project_selected_archive_export import SyntheticSecrets
        need(type(a.guard_module) is ModuleType and a.guard_module is sys.modules.get('export_guard')
             and type(a.guard) is SyntheticSecrets)
        need(a.enrollment_id not in (a.run.consent_id,c.consent_id,c.claim.approval_id,c.claim.mission_id,pin._handoff_source)
             and a.expires_ns<=min(a.run.expires_ns,c.expires_ns,c.permit.expires_ns,c.binding.approval.expires_ns)
             and pin not in execution._SPENT and pin not in execution._RUN_SPENT and pin not in execution._LOCAL_PENDING
             and pin not in execution._RUNS)
        markers=_markers(g.server)
        allowed={'_project_read_only_fixture','_project_draft_fixture','_project_goal_preflight_fixture',
                 hand._ATTR,execution._ATTR}
        need({k for k,_ in markers} in (allowed,allowed-{'_project_goal_preflight_fixture'})
             and getattr(g.server,'_project_goal_preflight_fixture',c.binding.goal) is c.binding.goal)
        functions=tuple(getattr(a.guard_module,k,None) for k in ('checked_bytes','checked_text','checked_record','permitted','patterns','contains_secret'))
        slot=_Slot(owner,a,store,g.lease,pin,pin.identity,g.server,markers,functions)
        need(owner is not a.run_owner and owner is not b.owner and owner is not c.binding.owner and owner is not c.binding.goal.owner)
        with _LOCK:
            need(len(_SLOTS)<32 and pin not in _SLOTS and a.enrollment_id not in _IDS and not hasattr(g.server,_ATTR))
            _SLOTS[pin]=slot;_IDS.add(a.enrollment_id);setattr(g.server,_ATTR,a)
            slot.phase='ENROLLING'
        _envelope(slot);_observe_enrollment(slot)
        need(execution._local_approval(a.run_owner,a.run) is store)
        _envelope(slot)
        with _LOCK:slot.phase='ENROLLED'
        return True
    except Exception:
        if slot is not None and _SLOTS.get(slot.pin) is slot:slot.bad=True
        return False

def _begin(owner,approval):
    # Reserve the exact optional origin BEFORE the original owner/route
    # callbacks. A callback reentering run_local_turn cannot consume this pin.
    g=_typed_origin(approval);pin=g.read.pin;server=g.server
    slot=_SLOTS.get(pin)
    if slot is None:
        need(not hasattr(server,_ATTR));return None
    with _LOCK:
        need(slot.phase=='ENROLLED' and not slot.bad and slot.approval.run is approval and slot.approval.run_owner is owner)
        slot.phase='ORIGINAL_RUNNING'
    try:
        _envelope(slot);_observe_enrollment(slot);_envelope(slot)
        return slot
    except Exception:
        slot.bad=True;raise

def _mission_identity(root):
    st=hand._private((root/'mission.md').lstat(),False)
    return (*hand._fid(st),st.st_size,st.st_ctime_ns,st.st_mtime_ns)

def _entry_tuple(r):
    return (r['path'],r['size'],r['sha256'],r['role'],r['dev'],r['ino'])

def _entry_dict(row):
    return dict(zip(('path','size','sha256','role','dev','ino'),row,strict=True))

def _oracle(entries,snapshots):
    need(len(entries)==2 and len(snapshots)==2)
    for row,(name,oracle) in zip(entries,(('action.json',_ACTION),('result.txt',_RESULT)),strict=True):
        path,size,sha,role,*_=row
        need(path.rsplit('/',1)[1]==name and (size,sha)==oracle and role==('action' if name=='action.json' else 'evidence')
             and type(snapshots[path]) is bytes and (len(snapshots[path]),_sha(snapshots[path]))==oracle)

def _capture(slot,run,db,root,checked,control):
    """Internal origin hook: called only inside the actual final checked reader."""
    _envelope(slot)
    need(slot.phase=='ORIGINAL_RUNNING' and type(run) is execution.LocalRun and execution._RUNS.get(slot.pin) is run
         and run.approval is slot.approval.run and run.owner is slot.approval.run_owner
         and run.phase=='closed' and slot.store._conn is db and db._before==run.expected
         and db.execute('PRAGMA query_only').fetchone()==(1,))
    a=run.approval.binding.approval
    s=schema.state(db,slot.pin)
    need(schema.phase(s)=='closed' and s[1]==(a.claim.row(),) and s[4]==(a.association.row(),)
         and s[6][0][4]==execution._digest(a))
    item=json.loads(s[2][0][1])['evidence'][0]
    receipt=control.result_receipt(run.mid,item['execution_id'],item['id'],'evidence')
    aid,folder,rows,original=run.report_pin
    entries=tuple(map(_entry_tuple,receipt['files']))
    need(aid==item['id'] and folder==(receipt['folder_dev'],receipt['folder_ino'])
         and tuple(map(_entry_tuple,rows))==entries and checked==original)
    _oracle(entries,checked)
    t=LocalTerminalPublication(slot.approval,run.expected,run.anchor,s,aid,item['execution_id'],
        receipt['record_sha256'],run.steps_identity,folder,entries,tuple(sorted(checked.items())),
        execution._digest(a),execution.local_run_digest(run.approval),_mission_identity(root))
    _physical(slot,t,root)
    return t

def _physical(slot,t,root):
    a=slot.approval.run.binding.approval
    need(root==Path(slot.identity.workspace)/'autonomous'/a.claim.mission_id
         and hand._fid(hand._private(root.parent.lstat(),True))==a.permit.parent_identity
         and _mission_identity(root)==t.mission_identity
         and hand._label(hand._private(root.lstat(),True))==a.association.directory_identity)
    execution._inventory(root,(),{'mission.md','steps'})
    execution._inventory(root,('steps',),{t.action})
    need(safe.result_folder_identity(root,'steps')==t.steps)
    execution._check_pinned(root,(t.action,t.folder,tuple(map(_entry_dict,t.entries)),dict(t.snapshots)))
    # Check the literal selected mission file too, including its original inode.
    need(safe.read_snapshot(root,'mission.md',16384,digest=a.claim.draft_sha256,
         size=t.mission_identity[3],identity=t.mission_identity[:2]) is not None)
    need(_mission_identity(root)==t.mission_identity
         and hand._fid(hand._private(root.parent.lstat(),True))==a.permit.parent_identity
         and hand._label(hand._private(root.lstat(),True))==a.association.directory_identity)

def _publish(slot,t):
    """Original finally path, after _reader exit AND pending/run cleanup."""
    try:
        need(type(t) is LocalTerminalPublication and t.enrollment is slot.approval and slot.phase=='ORIGINAL_RUNNING'
             and slot.store._conn is None and not slot.store._busy.locked())
        _envelope(slot,terminal=t)
        root=Path(slot.identity.workspace)/'autonomous'/slot.approval.run.binding.approval.claim.mission_id
        _physical(slot,t,root)
        _envelope(slot,terminal=t)
        with _LOCK:
            need(slot.terminal is None and not slot.bad and slot.phase=='ORIGINAL_RUNNING')
            slot.terminal=t;slot.phase='PUBLISHED'
        return True
    except Exception:
        slot.bad=True;return False

def _failed(slot):
    if slot is not None:slot.bad=True;slot.phase='HOLD'

def publication(approval):
    """Private exact original enrollment lookup; no adopting a receipt."""
    if type(approval) is not EnrollmentApproval:return None
    try:
        with _LOCK:slot=next((x for x in _SLOTS.values() if x.approval is approval),None)
        if slot is None or slot.approval is not approval or slot.phase!='PUBLISHED':return None
        _envelope(slot,terminal=slot.terminal)
        return slot.terminal
    except Exception:
        slot.bad=True;return None

def _current(op):
    slot=op.slot;p=op.permit;t=p.terminal;a=slot.approval.run.binding.approval
    need(_ACTIVE.get(slot.pin) is op and op.thread==threading.get_ident() and not op.observing
         and slot.terminal is t and slot.phase=='PUBLISHED' and p.original is a.permit
         and _expiry(p.expires_ns) and p.expires_ns<=a.permit.expires_ns and p.pid==os.getpid())
    _envelope(slot,terminal=t)
    op.observing=True
    try:
        need(op.owner.approved_history() is p)
        seen=op.owner.observe_history()
        need(type(seen) is LocalHistoryPermit and seen is not p and seen==p
             and seen.terminal is t and seen.original is p.original)
        need(hand._read_permit(a.binding,p.original,op.mid) is slot.store)
        slot.lease.check()
    finally:op.observing=False
    _envelope(slot,terminal=t)
    return slot.store

def _root(op,mid=None):
    """Exact typed active checked read only, never a run or generic root."""
    need(type(op) is _HistoricalLocal and (mid is None or mid==op.mid))
    need(_ACTIVE.get(op.slot.pin) is op and op.thread==threading.get_ident() and not op.observing
         and type(op.db) is host.HostConnection and op.slot.store._conn is op.db)
    st=_current(op);t=op.permit.terminal;a=op.slot.approval.run.binding.approval
    need(type(op.db) is host.HostConnection and st._conn is op.db and op.db.host_path==st._lease.db and op.db._fixture is op.slot.pin
         and op.db._before==t.pair and op.db.in_transaction and op.db.execute('PRAGMA query_only').fetchone()==(1,))
    op.observing=True
    try:
        with hand._directory(st,op.permit.original,op.mid,create=False) as (root,fd,_,info):
            hand._file(root,fd,info,a.claim,a.association,pin=op.slot.pin)
            _physical(op.slot,t,root)
    finally:op.observing=False
    _envelope(op.slot,terminal=t)
    return root

def _verified(op):
    from security_control import SecurityControl
    import autonomous_engine as ae
    slot=op.slot;t=op.permit.terminal;a=slot.approval.run.binding.approval
    st=_current(op)
    with st._transaction(write=False):
        db=st._conn
        need(op.db is None and type(db) is host.HostConnection and db._fixture is slot.pin and db._before==t.pair
             and db.execute('PRAGMA query_only').fetchone()==(1,))
        op.db=db
        try:
            s=schema.state(db,slot.pin)
            need(s==t.state and schema.phase(s)=='closed' and s[1]==(a.claim.row(),)
                 and s[4]==(a.association.row(),) and s[6][0][4]==t.claim_digest)
            op.observing=True
            try:hand._selected(st,a.binding.goal.approval.selection,a.claim.root_identity,a.claim.root_binding_sha256,current=True)
            finally:op.observing=False
            root=_root(op)
            m=ae.load(db,op.mid);item=m['evidence'][0];control=SecurityControl.in_transaction(db)
            receipt=control.result_receipt(op.mid,t.eid,t.action,'evidence')
            need(receipt['record_sha256']==t.record and tuple(map(_entry_tuple,receipt['files']))==t.entries
                 and receipt['terminal_state']=='succeeded' and (receipt['folder_dev'],receipt['folder_ino'])==t.folder)
            checked=ae.tools.verified_record(m,item,'evidence',root,control=control,_run=op)
            need(checked==dict(t.snapshots));_oracle(t.entries,checked)
            _physical(slot,t,root)
        finally:op.db=None
    need(st._conn is None and not st._busy.locked())
    _current(op);_physical(slot,t,root);_envelope(slot,terminal=t)
    return checked,root

def read_history(owner,permit,project,conversation,mid,revision):
    """One exact private H attempt; None is HOLD, never partial raw bytes."""
    return _read_history(owner,permit,project,conversation,mid,revision)

def _lesson_hooks(lesson,slot,owner,permit):
    # The explicitly loaded detached tool is the only extension. No import
    # of that tool or Core by this root module, and no caller callable.
    mod=sys.modules.get('tools.operator_rehearsal.preview_selected_lesson')
    need(type(mod) is ModuleType
         and Path(mod.__file__).resolve()==Path(__file__).resolve().parent/'tools/operator_rehearsal/preview_selected_lesson.py'
         and type(lesson) is mod._Attempt and lesson.slot is slot
         and lesson.approval.history is permit and lesson.approval.history_owner is owner
         and mod._ACTIVE.get(slot.pin) is lesson and mod._SPENT.get(slot.pin) is lesson
         and lesson.thread==threading.get_ident() and _expiry(lesson.approval.expires_ns)
         and lesson.hooks is mod._HOOKS
         and lesson.hooks==(mod._observe,mod._project,mod._finish))
    for fn in lesson.hooks:
        need(getattr(fn,'__globals__',None) is mod.__dict__
             and getattr(getattr(fn,'__code__',None),'co_filename',None)==mod.__file__)
    return lesson.hooks

def _lesson_call(op,index,*data):
    hooks=_lesson_hooks(op.lesson,op.slot,op.owner,op.permit)
    need(_ACTIVE.get(op.slot.pin) is op and op.thread==threading.get_ident()
         and not op.observing and op.db is None)
    _envelope(op.slot,terminal=op.permit.terminal)
    op.observing=True
    try:result=hooks[index](op.lesson,*data)
    finally:op.observing=False
    _envelope(op.slot,terminal=op.permit.terminal)
    return result

def _read_history(owner,permit,project,conversation,mid,revision,*,lesson=None):
    op=None;slot=None
    try:
        p=permit
        need(type(p) is LocalHistoryPermit and type(p.terminal) is LocalTerminalPublication
             and type(p.original) is hand.ReadPermit and type(p.original.claim) is mh.Claim)
        c=p.original.claim
        need(all(mh.hexvalue(x,32) for x in (project,conversation,mid))
             and type(revision) is int and (project,conversation,mid,revision)==
             (c.project_id,c.conversation_id,c.mission_id,c.saved_revision)
             and type(p.purpose) is str and p.purpose==PURPOSE and _expiry(p.expires_ns)
             and type(p.pid) is int and p.pid==os.getpid() and mh.hexvalue(p.read_id,32) and p.read_id!='0'*32)
        t=p.terminal
        with _LOCK:slot=next((x for x in _SLOTS.values() if x.terminal is t),None)
        need(slot is not None and slot.terminal is t and slot.phase=='PUBLISHED'
             and p.original is slot.approval.run.binding.approval.permit
             and p.expires_ns<=min(p.original.expires_ns,slot.approval.expires_ns)
             and p.read_id not in (c.approval_id,c.mission_id,slot.approval.run.consent_id,
                 slot.approval.run.binding.approval.consent_id,slot.pin._handoff_source))
        need(isinstance(owner,LocalHistoryOwner) and not isinstance(owner,(EnrollmentOwner,execution.Owner,execution.RunOwner,hand.Owner,hand.goal.GoalFixtureOwner)))
        _distinct(owner,slot)
        if lesson is not None:_lesson_hooks(lesson,slot,owner,p)
        op=_HistoricalLocal(slot,owner,p,threading.get_ident(),lesson=lesson)
        with _LOCK:
            need(not slot.bad and not slot.spent and slot.pin not in _ACTIVE and p.read_id not in _IDS)
            slot.spent=True;_IDS.add(p.read_id);_ACTIVE[slot.pin]=op
        if lesson is not None:_lesson_call(op,0)
        _current(op)
        first,root=_verified(op)
        guard=_guard(slot)
        for raw in first.values():need(guard.checked_bytes(raw)==raw)
        # Exact byte scans above; also original structured scan on parsed data.
        guard.checked_record([json.loads(raw) for raw in first.values()])
        candidate=None
        if lesson is not None:
            _lesson_call(op,0)
            _current(op)
            # Exact bounded bytes from this operation, never from caller or
            # terminal cache. Register only for this one synchronous call.
            evidence=_LessonEvidence(first[t.entries[0][0]],first[t.entries[1][0]])
            op.projection=evidence
            try:candidate=_lesson_call(op,1,evidence)
            finally:op.projection=None
            need(type(candidate) is bytes and len(candidate)==792
                 and _sha(candidate)=='2f8be1641890fd4d457a61fe09d1b27007548a477a36b6aafda30030e2eb61b6')
            guard=_guard(slot)
            need(guard.checked_bytes(candidate)==candidate)
            guard.checked_record(json.loads(candidate))
            _lesson_call(op,0)
        _current(op)
        second,root2=_verified(op)
        need(second==first and root2==root)
        if lesson is not None:
            _current(op)
            _lesson_call(op,0)
            _lesson_call(op,2)
            _lesson_hooks(lesson,slot,owner,p)
        _physical(slot,t,root);_envelope(slot,terminal=t)
        need(_ACTIVE.get(slot.pin) is op and _expiry(p.expires_ns))
        if lesson is not None:
            _lesson_hooks(lesson,slot,owner,p)
            return candidate
        return SourceFacts(project,conversation,mid,revision,slot.pin._handoff_source,t.eid,t.action,t.record,p.read_id,
                           _sha(t.raw),_ACTION[1],_RESULT[1])
    except Exception:
        if op is not None and _ACTIVE.get(op.slot.pin) is op:op.slot.bad=True
        return None
    finally:
        if op is not None:
            with _LOCK:
                if _ACTIVE.get(op.slot.pin) is op:_ACTIVE.pop(op.slot.pin)
