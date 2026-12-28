"""Authenticated socketless private selected offline demo; no consent mint/START."""
from dataclasses import dataclass,field
import json
import secrets
import threading
import weakref
import project_mission_execution as execution
import project_mission_handoff as hand
import project_mission_handoff_schema as mh
import project_goal_preflight as goal
import security_state as host
from project_read_only_http import _FixtureReadBinding
from project_mission_handoff_http import _handle,MAX_BODY_BYTES,HOLD,UNCERTAIN,INVALID,MISSING
from http_routes import Route,parse

ATTR='_project_mission_execution_http_fixture'
READ_ATTR='_project_mission_execution_http_read_permit'
_LOCK=threading.RLock()
_BOUND=weakref.WeakKeyDictionary()
_ATTEMPTED=weakref.WeakSet()
MAX_RESPONSE_BYTES=4096
MIME={'parameters.json':'application/json; charset=utf-8','wind.csv':'text/csv; charset=utf-8',
      'report.md':'text/markdown; charset=utf-8'}

@dataclass(frozen=True,slots=True,weakref_slot=True)
class Binding:
    server: object
    owner: execution.RunOwner
    approval: execution.RunApproval=field(repr=False)
    claim_binding: execution.Binding
    handoff: hand._DemoBinding
    selected: goal.GoalSelection
    claim: mh.Claim
    pin: host.FixturePin

def isolated(server):
    if server is None:return False
    if hasattr(server,ATTR) or hasattr(server,READ_ATTR):
        with hand._SERVERS_LOCK:
            try:hand._EXECUTION_SERVERS.add(server)
            except TypeError:pass
        return True
    return hand.execution_isolated(server)

def _bind_fixture(server,owner,approval,permit):
    # Trusted in-process injection only. No HTTP issuance. Same independently
    # approved read pointer must already exist for invocation and result proof.
    if (type(approval) is not execution.RunApproval or approval.recipe!=execution.CLOSURE_RECIPE
            or type(approval.binding) is not execution.Binding):hand._deny()
    cb=approval.binding;a=cb.approval;h=a.binding
    if h.goal.approval.server is not server or permit is not a.permit:hand._deny()
    store=execution._run_approval(owner,approval)
    if hand._read_permit(h,permit,a.claim.mission_id) is not store:hand._deny()
    b=Binding(server,owner,approval,cb,h,h.goal.approval.selection,a.claim,store._lease.integrity)
    with _LOCK:
        if server in _BOUND or hasattr(server,ATTR) or hasattr(server,READ_ATTR):hand._deny()
        setattr(server,ATTR,b);setattr(server,READ_ATTR,permit)
        _BOUND[server]=weakref.ref(b)
    isolated(server)
    return b

def is_route(route,write):
    if type(route) is not Route or type(write) is not bool or not route.private:return False
    try:
        p=route.parts
        return (route==parse('POST' if write else 'GET',route.path)
                and len(p) in ((8,) if write else (8,10))
                and p[:2]==('api','projects') and p[3]=='conversations'
                and p[5]=='missions' and p[7]=='offline-demo'
                and (len(p)==8 or p[8]=='artifacts' and p[9] in MIME))
    except (ValueError,TypeError):return False

@dataclass(frozen=True,slots=True)
class Capture:
    binding: Binding
    permit: hand.ReadPermit
    write: bool
    artifact: str|None
    token: str=field(repr=False)

def capture(route,server,write,token,raw=None):
    if not is_route(route,write):return 400,INVALID,None
    handle=None
    if write:
        try:handle=_handle(raw)
        except (ValueError,TypeError,UnicodeError,RecursionError):return 400,INVALID,None
    b=getattr(server,ATTR,None)
    if type(b) is not Binding or b.server is not server:return 403,HOLD,None
    with _LOCK:
        ref=_BOUND.get(server)
        if ref is None or ref() is not b:return 403,HOLD,None
    # Compare route scope first, against immutable injected pointers; no
    # owner observation, root resolution, protected reader or content.
    if (route.parts[2],route.parts[4],route.parts[6])!=(b.claim.project_id,b.claim.conversation_id,b.claim.mission_id):
        return 404,MISSING,None
    if write and not secrets.compare_digest(handle,b.approval.consent_id):return 403,HOLD,None
    permit=getattr(server,READ_ATTR,None)
    if (type(permit) is not hand.ReadPermit or type(permit.claim) is not mh.Claim
            or permit.goal is not b.handoff.goal or permit.claim!=b.claim
            or type(permit.session) is not hand.Session or permit.session.token!=token):
        return 403,HOLD,None
    c=Capture(b,permit,write,route.parts[9] if len(route.parts)==10 else None,token)
    return (200,b'',c) if pinned(c) else (403,HOLD,None)

def pinned(c):
    try:
        b=c.binding;s=b.server;ga=b.handoff.goal.approval
        with _LOCK:
            ref=_BOUND.get(s)
            if ref is None or ref() is not b:return False
        return (type(c) is Capture and type(b) is Binding and getattr(s,ATTR,None) is b
                and getattr(s,READ_ATTR,None) is c.permit
                and getattr(s,execution._ATTR,None) is b.claim_binding
                and getattr(s,hand._ATTR,None) is b.handoff
                and type(b.approval) is execution.RunApproval and b.approval.binding is b.claim_binding
                and b.approval.recipe==execution.CLOSURE_RECIPE
                and b.claim_binding.approval.binding is b.handoff
                and b.claim_binding.approval.claim is b.claim
                and type(ga) is goal.GoalApproval and ga.server is s and ga.selection is b.selected
                and type(ga.read) is _FixtureReadBinding and ga.read.pin is b.pin
                and b.pin.metadata_policy==host.PROJECT_MISSION_DEMO_EXECUTION_V1
                and getattr(s,'_project_read_only_fixture',None) is ga.read
                and getattr(s,'_project_draft_fixture',None) is ga.draft
                and not hasattr(s,'_adaptive_budget_preview_fixture')
                and c.permit.claim==b.claim and c.permit.goal is b.handoff.goal
                and c.permit.session.token==c.token)
    except Exception:return False

def _check(c,current,*,admit=False):
    if not pinned(c) or current() is not True:hand._deny()
    b=c.binding
    store=hand._read_permit(b.handoff,c.permit,b.claim.mission_id)
    if admit:
        if c.permit is not b.claim_binding.approval.permit or execution._run_approval(b.owner,b.approval) is not store:hand._deny()
    if not pinned(c) or current() is not True:hand._deny()

def _args(c):
    b=c.binding;q=b.claim
    return b.handoff,c.permit,q.project_id,q.conversation_id,q.mission_id

def encoded(proof):
    if (type(proof) is not execution.TerminalProof or type(proof.anchor) is not bytes or not proof.anchor
            or type(proof.status) is not str or proof.status!='completed_unreviewed'
            or type(proof.used) is not tuple or proof.used!=(3,2,0,0)
            or any(type(x) is not int for x in proof.used)
            or type(proof.events) is not int or proof.events!=15
            or type(proof.receipts) is not int or proof.receipts!=3
            or type(proof.artifacts) is not tuple or proof.artifacts!=execution.ARTIFACT_NAMES):
        hand._deny()
    data={'status':proof.status,'execution':'TERMINAL_NO_FURTHER_DISPATCH',
          'mode':'demo','operational_authority':False,'events':proof.events,
          'receipts':proof.receipts,'used':dict(zip(('steps','tool','local','cloud'),proof.used)),
          'artifacts':list(proof.artifacts)}
    raw=json.dumps(data,ensure_ascii=True,allow_nan=False,separators=(',',':')).encode('ascii')
    if len(raw)>MAX_RESPONSE_BYTES:hand._deny()
    return raw

def _proof(c,current):
    _check(c,current)
    proof=execution.terminal_selected(*_args(c))
    data=encoded(proof)
    if not pinned(c) or current() is not True:hand._deny()
    return proof,data

def execute(c,current):
    """One invocation; any failure after admission is uncertainty, not replay."""
    effect=False;b=c.binding
    try:
        if c.write:
            with _LOCK:
                if b.pin in _ATTEMPTED:return 503,UNCERTAIN,True,None
        _check(c,current,admit=c.write)
        if c.write:
            with _LOCK:
                if b.pin in _ATTEMPTED:return 503,UNCERTAIN,True,None
                if not pinned(c) or current() is not True:return 503,HOLD,False,None
                _ATTEMPTED.add(b.pin);effect=True
            if not pinned(c) or current() is not True:hand._deny()
            result=execution.run_selected(b.owner,b.approval)
            if (type(result) is not execution.Receipt or result.status!='COMPLETED_UNREVIEWED_VERIFIED'
                    or result.execution!='TERMINAL_NO_FURTHER_DISPATCH' or result.operational_authority is not False
                    or result.mission_id!=b.claim.mission_id):hand._deny()
        proof,data=_proof(c,current)
        if c.artifact is not None:
            data=execution.download_selected(*_args(c),c.artifact)
            if type(data) is not bytes or not 0<len(data)<=65536:hand._deny()
        if not pinned(c) or current() is not True:hand._deny()
        return 200,data,effect,proof
    except Exception:
        if c.write:
            with _LOCK:effect=effect or b.pin in _ATTEMPTED
        return 503,UNCERTAIN if effect else HOLD,effect,None

def release(c,data,proof,current):
    """Positive-only export fence, independent read; never rerun the mission."""
    try:
        now,raw=_proof(c,current)
        if now!=proof:return False
        if c.artifact is not None:
            raw=execution.download_selected(*_args(c),c.artifact)
        return type(raw) is bytes and raw==data and pinned(c) and current() is True
    except Exception:return False

def presentation(server,session,current):
    """Private non-content fixture marker only, never issue/read/run/consume.
    Exact initial one-shot approval and independent permit, current paired host.
    """
    import time
    import execution_authority as authority
    try:
        b=getattr(server,ATTR,None);p=getattr(server,READ_ATTR,None)
        if (type(b) is not Binding or type(p) is not hand.ReadPermit or type(session) is not str
                or not session or current() is not True):return None
        c=Capture(b,p,False,None,session)
        def live():
            with _LOCK:
                if b.pin in _ATTEMPTED:return False
            with execution._LOCK:
                if b.pin in execution._RUN_SPENT or b.pin in execution._SPENT:return False
            return (current() is True and pinned(c) and not authority._STOP.is_set()
                    and not b.pin.metadata_stop_observed())
        if not live():return None
        a=b.approval;cb=b.claim_binding;ea=cb.approval;h=b.handoff;ha=h.approval
        ga=h.goal.approval;s=ga.selection
        store=hand._common(h)  # metadata/pin/current only, not selected content or root lookup
        def observed():
            ro=b.owner.observe_run();eo=cb.owner.observe_execution()
            return (type(a) is execution.RunApproval and a.recipe==execution.CLOSURE_RECIPE
                and type(a.expires_ns) is int and time.monotonic_ns()<a.expires_ns<=time.monotonic_ns()+300_000_000_000
                and mh.hexvalue(a.consent_id,32) and b.owner.approved_run() is a
                and type(ro) is execution.RunApproval and ro is not a and ro==a and ro.binding is cb
                and type(ea) is execution.Approval and cb.owner._binding is cb and cb.owner.approved_execution() is ea
                and type(eo) is execution.Approval and eo is not ea and eo==ea and eo.binding is h and eo.permit is p
                and type(ea.expires_ns) is int and time.monotonic_ns()<ea.expires_ns<=time.monotonic_ns()+300_000_000_000
                and type(ha) is hand.Approval and h.owner.approved_handoff() is ha
                and hand._same(ha,h.owner.observe_handoff(),hand.Approval)
                and p is ea.permit and h.owner.approved_read() is p and hand._same(p,h.owner.observe_read(),hand.ReadPermit)
                and type(p.expires_ns) is int and p.expires_ns>time.monotonic_ns()
                and type(p.session) is hand.Session and p.session.token==session
                and type(ea.session) is hand.Session and ea.session.token==session
                and p.workspace_exclusion is ha.workspace_exclusion and p.parent_identity==ha.parent_identity
                and any(x is p.workspace_exclusion for x in ga.exclusions)
                and (b.claim.project_id,b.claim.conversation_id,b.claim.saved_revision,b.claim.draft_sha256,b.claim.owner_generation)==
                    (s.project_id,s.conversation_id,s.revision,s.draft_sha256,ga.generation)
                and hand._claim(h,ha,store)==b.claim)
        if not observed():return None
        mh.claim_fields(b.claim,b.pin)
        hand._session(h.owner,p.session);hand._session(h.owner,ea.session)
        if not live() or hand._common(h) is not store or not observed() or not live():return None
        ids=(b.claim.project_id,b.claim.conversation_id,b.claim.mission_id)
        return ids if all(mh.hexvalue(x,32) for x in ids) else None
    except Exception:return None
