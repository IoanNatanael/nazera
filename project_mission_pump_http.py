"""Private authenticated PUMP historical GET bridge; never runs or issues consent."""
from dataclasses import dataclass,field
import hashlib
import json
import secrets
import threading
import weakref
from types import MappingProxyType
import project_mission_execution as execution
import project_mission_handoff as hand
import project_mission_handoff_schema as mh
import project_goal_preflight as goal
import security_state as host
from project_read_only_http import _FixtureReadBinding
from project_mission_handoff_http import HOLD,INVALID,MISSING
from http_routes import Route,parse

ATTR='_project_mission_pump_http_fixture'
READ_ATTR='_project_mission_pump_http_read_permit'
_LOCK=threading.RLock()
_BOUND=weakref.WeakKeyDictionary()
MIME=MappingProxyType({'curve.csv':'text/csv; charset=utf-8','curve.svg':'image/svg+xml',
      'report.md':'text/markdown; charset=utf-8','verification.json':'application/json'})
# Only the original read/draft/handoff pointers are permitted beside this bridge.
_CONFLICTS=('_adaptive_budget_preview_fixture','_project_mission_research_http_fixture','_project_mission_research_http_read_permit',
    '_project_mission_execution_http_fixture','_project_mission_execution_http_read_permit',
    '_project_mission_software_http_fixture','_project_mission_software_http_read_permit',
    '_project_mission_handoff_read_permit','_project_create_conversation_fixture',
    '_project_append_note_fixture','_project_register_fixture','_project_context_preview_fixture',
    '_project_goal_preflight_fixture')

def _mixed(server):
    return hand.pump_input_isolated(server) or hand.research_isolated(server) or any(hasattr(server,k) for k in _CONFLICTS)

@dataclass(frozen=True,slots=True,weakref_slot=True)
class Binding:
    server: object
    owner: execution.PumpArtifactReadOwner=field(repr=False)
    permit: execution.PumpArtifactReadPermit=field(repr=False)
    handoff: hand._PumpBinding
    claim_binding: execution.PumpPublicationClaimBinding=field(repr=False)
    selected: goal.GoalSelection
    claim: mh.Claim
    pin: host.FixturePin


def isolated(server):
    return hand.pump_isolated(server)


def _bind_fixture(server,owner,permit):
    # Explicit trusted injection, not a route or approval mint.
    if (type(permit) is not execution.PumpArtifactReadPermit or type(permit.original) is not hand.ReadPermit
            or type(permit.original.claim) is not mh.Claim):hand._deny()
    h=permit.binding;c=permit.original.claim
    if type(h) is not hand._PumpBinding or h.goal.approval.server is not server:hand._deny()
    isolated(server)
    if _mixed(server):hand._deny()
    with _LOCK:
        if server in _BOUND or hasattr(server,ATTR) or hasattr(server,READ_ATTR):hand._deny()
    cb=getattr(server,execution._ATTR,None)
    if (type(cb) is not execution.PumpPublicationClaimBinding
            or type(cb.approval) is not execution.PumpPublicationClaimApproval
            or cb is not permit.execution_binding or cb.approval.binding is not h or cb.approval.claim!=c or cb.approval.association!=permit.association
            or execution._digest(cb.approval)!=permit.execution_claim_sha256):hand._deny()
    store,_=execution._pump_read_approval(owner,h,permit,c.mission_id)
    if _mixed(server) or not isolated(server):hand._deny()
    b=Binding(server,owner,permit,h,cb,h.goal.approval.selection,c,store._lease.integrity)
    with _LOCK:
        if server in _BOUND or hasattr(server,ATTR) or hasattr(server,READ_ATTR):hand._deny()
        setattr(server,ATTR,b);setattr(server,READ_ATTR,permit)
        _BOUND[server]=weakref.ref(b)
    if not isolated(server):hand._deny()
    return b


def registered(server,owner,permit):
    # This identity-only check is used by C whenever either HTTP marker is
    # present. No owner callback, source, root, database or content access.
    try:
        b=getattr(server,ATTR,None)
        with _LOCK:
            ref=_BOUND.get(server)
            return (type(b) is Binding and b.server is server and ref is not None and ref() is b
                    and b.owner is owner and b.permit is permit and getattr(server,READ_ATTR,None) is permit
                    and not _mixed(server))
    except Exception:return False


def is_route(route):
    if type(route) is not Route or not route.private:return False
    try:
        p=route.parts
        return (route==parse('GET',route.path) and len(p) in (8,10)
                and p[:2]==('api','projects') and p[3]=='conversations'
                and p[5]=='missions' and p[7]=='pump-result'
                and (len(p)==8 or p[8]=='artifacts' and p[9] in MIME))
    except (ValueError,TypeError):return False


@dataclass(frozen=True,slots=True)
class Capture:
    binding: Binding
    permit: execution.PumpArtifactReadPermit=field(repr=False)
    artifact: str|None
    token: str=field(repr=False)


def capture(route,server,token):
    if not is_route(route):return 400,INVALID,None
    b=getattr(server,ATTR,None)
    if type(b) is not Binding or b.server is not server or _mixed(server):return 403,HOLD,None
    with _LOCK:
        ref=_BOUND.get(server)
        if ref is None or ref() is not b:return 403,HOLD,None
    # Foreign requested scope before ANY owner, root, database or content.
    if (route.parts[2],route.parts[4],route.parts[6])!=(b.claim.project_id,b.claim.conversation_id,b.claim.mission_id):
        return 404,MISSING,None
    p=getattr(server,READ_ATTR,None)
    if (type(p) is not execution.PumpArtifactReadPermit or p is not b.permit
            or type(p.original) is not hand.ReadPermit or type(p.original.session) is not hand.Session
            or type(token) is not str or not token.isascii() or not token
            or not secrets.compare_digest(p.original.session.token,token)):return 403,HOLD,None
    c=Capture(b,p,route.parts[9] if len(route.parts)==10 else None,token)
    return (200,b'',c) if pinned(c) else (403,HOLD,None)


def pinned(c):
    try:
        if type(c) is not Capture or type(c.binding) is not Binding:return False
        b=c.binding;s=b.server;p=c.permit;ga=b.handoff.goal.approval
        if hand.pump_input_isolated(s):return False
        with _LOCK:
            ref=_BOUND.get(s)
            if ref is None or ref() is not b:return False
        return (getattr(s,ATTR,None) is b and getattr(s,READ_ATTR,None) is p
                and p is b.permit and type(p) is execution.PumpArtifactReadPermit
                and type(p.original) is hand.ReadPermit and p.original.claim is b.claim
                and p.binding is b.handoff and type(b.handoff) is hand._PumpBinding
                and getattr(s,hand._ATTR,None) is b.handoff
                and getattr(s,execution._ATTR,None) is b.claim_binding
                and type(b.claim_binding) is execution.PumpPublicationClaimBinding
                and type(b.claim_binding.approval) is execution.PumpPublicationClaimApproval
                and b.claim_binding is p.execution_binding
                and b.claim_binding.approval.binding is b.handoff
                and b.claim_binding.approval.claim==b.claim
                and b.claim_binding.approval.association==p.association
                and execution._digest(b.claim_binding.approval)==p.execution_claim_sha256
                and type(ga) is goal.GoalApproval and ga.server is s and ga.selection is b.selected
                and type(ga.read) is _FixtureReadBinding and ga.read.pin is b.pin and p.pin is b.pin
                and p.witness is getattr(b.pin,"_pump_result_witness",None)
                and b.pin.mode==2 and b.pin.metadata_policy==host.PROJECT_MISSION_PUMP_DEMAND_V1
                and getattr(s,'_project_read_only_fixture',None) is ga.read
                and getattr(s,'_project_draft_fixture',None) is ga.draft
                and not _mixed(s)
                and p.original.goal is b.handoff.goal and type(p.original.session) is hand.Session
                and p.original.session.token==c.token and not p.original.session.closing
                and (c.artifact is None or type(c.artifact) is str and c.artifact in MIME))
    except Exception:return False


def _check(c,current):
    if not pinned(c) or current() is not True:hand._deny()
    b=c.binding
    store,_=execution._pump_read_approval(b.owner,b.handoff,c.permit,b.claim.mission_id)
    if store._lease.integrity is not b.pin or not pinned(c) or current() is not True:hand._deny()


def _args(c):
    b=c.binding;q=b.claim
    return b.owner,b.handoff,c.permit,q.project_id,q.conversation_id,q.mission_id


def _manifest(c):
    """No static A/B whitelist: four exact public names from six witnessed entries.
    Used only after a positive actual historical verification or to compare bytes.
    """
    from project_mission_pump_schema import PumpResultWitness
    w=c.permit.witness
    if type(w) is not PumpResultWitness or w is not getattr(c.binding.pin,'_pump_result_witness',None):hand._deny()
    prefix='steps/'+c.permit.action_id+'/'
    names=set(MIME)|{'action.json','result.txt'}
    rows={}
    if type(w.entries) is not tuple or len(w.entries)!=6:hand._deny()
    for entry in w.entries:
        if type(entry) is not tuple or len(entry)!=6:hand._deny()
        path,n,digest,role,dev,ino=entry
        if type(path) is not str or not path.startswith(prefix):hand._deny()
        name=path[len(prefix):]
        if (name not in names or name in rows or type(n) is not int or not 0<n<=16384
                or not mh.hexvalue(digest,64) or type(role) is not str or role!=('action' if name=='action.json' else 'evidence')
                or any(type(v) is not int or v<=0 for v in (dev,ino))):hand._deny()
        rows[name]={'name':name,'bytes':n,'sha256':digest}
    if set(rows)!=names or sum(v['bytes'] for v in rows.values())>65536:hand._deny()
    return tuple(rows[n] for n in MIME)


def encoded(proof,c):
    import math
    if (type(proof) is not execution.PumpTerminalProof
            or type(proof.status) is not str or proof.status!='PUMP_ARTIFACTS_VERIFIED'
            or type(proof.execution) is not str or proof.execution!='PAUSED_NO_FURTHER_DISPATCH'
            or type(proof.evidence_status) is not str or proof.evidence_status!='MODEL_ASSUMPTIONS_NOT_MEASURED'
            or proof.measured is not False or proof.operational_authority is not False
            or type(proof.used) is not tuple or proof.used!=(1,1,0,0) or any(type(x) is not int for x in proof.used)
            or any(type(v) is not int for v in (proof.events,proof.receipts,proof.artifacts,proof.captured_files))
            or (proof.events,proof.receipts,proof.artifacts,proof.captured_files)!=(7,1,4,6)
            or any(type(v) not in (int,float) or not math.isfinite(v) or v<0
                   for v in (proof.head_m,proof.hydraulic_w,proof.shaft_w))):
        hand._deny()
    data={'status':proof.status,'execution':proof.execution,'mode':'demo','operational_authority':False,
        'evidence_status':proof.evidence_status,'measured':False,
        'events':proof.events,'receipts':proof.receipts,'used':dict(zip(('steps','tool','local','cloud'),proof.used)),
        'last':{'head_m':proof.head_m,'hydraulic_w':proof.hydraulic_w,'shaft_w':proof.shaft_w},
        'artifacts':list(_manifest(c)),'captured_files':proof.captured_files}
    raw=json.dumps(data,ensure_ascii=True,allow_nan=False,separators=(',',':')).encode('ascii')
    if len(raw)>4096:hand._deny()
    return raw


def _exact(c,name,raw):
    if type(name) is not str or name not in MIME or type(raw) is not bytes:return False
    entry=next(v for v in _manifest(c) if v['name']==name)
    if (len(raw),hashlib.sha256(raw).hexdigest())!=(entry['bytes'],entry['sha256']):return False
    try:raw.decode('utf-8','strict')
    except UnicodeError:return False
    return True


def _secrets(c):
    return (c.token,c.permit.read_id,c.permit.original.claim.approval_id,c.permit.execution_binding.approval.consent_id)


def downloadable(c,name,raw,current):
    """Private attachment gate only, never registered as generic SVG export.
    Actual execute/release perform full closed witness structural verification.
    """
    import export_guard
    try:
        if type(c) is not Capture or c.artifact!=name or not _exact(c,name,raw):return False
        _check(c,current)
        extra=_secrets(c)
        if export_guard.checked_bytes(raw)!=raw or not export_guard.permitted(raw,extra=extra):return False
        if not export_guard.permitted(name.encode('ascii'),extra=extra):return False
        if name!='curve.svg' and not export_guard.downloadable(name,raw,extra=extra):return False
        return pinned(c) and current() is True
    except Exception:return False


def _proof(c,current):
    _check(c,current)
    proof=execution.pump_terminal(*_args(c))
    data=encoded(proof,c)
    if not pinned(c) or current() is not True:hand._deny()
    return proof,data


def execute(c,current):
    try:
        proof,data=_proof(c,current)
        if c.artifact is not None:
            data=execution.pump_download(*_args(c),c.artifact)
            if not _exact(c,c.artifact,data):hand._deny()
        if not pinned(c) or current() is not True:hand._deny()
        return 200,data,proof
    except Exception:return 503,HOLD,None


def release(c,data,proof,current):
    """Fresh positive-only independent read after export. Never executes."""
    try:
        import export_guard
        if c.artifact is not None:
            if downloadable(c,c.artifact,data,current) is not True:return False
        elif export_guard.checked_bytes(data)!=data or not export_guard.permitted(data,extra=_secrets(c)):
            return False
        now,raw=_proof(c,current)
        if now!=proof:return False
        if c.artifact is not None:
            raw=execution.pump_download(*_args(c),c.artifact)
            if not _exact(c,c.artifact,raw):return False
        _check(c,current)
        return type(raw) is bytes and raw==data and pinned(c) and current() is True
    except Exception:return False




def presentation(server,session,current):
    """Private non-content marker. No historical read, source or artifact load."""
    import time
    import execution_authority as authority
    try:
        b=getattr(server,ATTR,None);p=getattr(server,READ_ATTR,None)
        if (type(b) is not Binding or type(p) is not execution.PumpArtifactReadPermit
                or type(session) is not str or not session or current() is not True):return None
        c=Capture(b,p,None,session)
        def live():
            with execution._LOCK:
                if (b.pin in execution._RUNS or b.pin in execution._PUMP_PENDING
                        or b.pin not in execution._RUN_SPENT or b.pin not in execution._SPENT):return False
            return (current() is True and pinned(c) and not authority._STOP.is_set()
                    and not b.pin.metadata_stop_observed() and not b.pin._failed
                    and getattr(b.pin,'_pump_run_claim_digest',None)==p.execution_claim_sha256)
        if not live():return None
        h=b.handoff;ga=h.goal.approval;q=b.claim
        ids=(q.project_id,q.conversation_id,q.mission_id)
        execution._pump_read_shape(h,p,*ids)
        if (not isinstance(b.owner,execution.PumpArtifactReadOwner)
                or isinstance(b.owner,(execution.Owner,execution.RunOwner,hand.Owner,host.PumpBootstrapOwner,host.PumpEnableOwner,host.ResearchBootstrapOwner,host.ResearchEnableOwner,host.SoftwareBootstrapOwner,host.SoftwareEnableOwner,goal.GoalFixtureOwner))
                or b.owner is h.owner or b.owner is h.goal.owner or b.owner is p.execution_binding.owner):return None
        # PUMP hand._common reads pinned source inputs. Presentation
        # deliberately uses only its existing metadata/lease proof, without
        # calling that content-bearing helper or any historical reader.
        def metadata():
            if (type(h) is not hand._PumpBinding or not isinstance(h.owner,hand.Owner)
                    or h.owner._binding is not h or h.approval is None
                    or h.approval.mission_id!=q.mission_id
                    or h.approval.goal is not h.goal
                    or ga.selection.category!='ENGINEERING'
                    or ga.selection.draft_sha256!=mh.digest(hand.ready.fixture_goal(b.pin.metadata_policy,parameters=h.approval.parameters))):
                hand._deny()
            return goal._current(h.goal,ga.selection,'P')
        st=metadata()
        def observed():
            seen=b.owner.observe_artifacts()
            return (b.owner.approved_artifacts() is p and type(seen) is execution.PumpArtifactReadPermit
                and seen is not p and seen==p and seen.binding is h and seen.original is p.original and seen.pin is b.pin
                and seen.witness is p.witness and seen.execution_binding is p.execution_binding
                and b.owner.approved_artifacts() is p and type(p.original.expires_ns) is int and p.original.expires_ns>time.monotonic_ns()
                and p.expires_ns>time.monotonic_ns()
                and h.owner.approved_read() is p.original
                and hand._same(p.original,h.owner.observe_read(),hand.ReadPermit)
                and p.original.session.token==session and p.original.claim==hand._claim(h,h.approval,st)
                and any(x is p.original.workspace_exclusion for x in ga.exclusions)
                and getattr(b.pin,'_pump_mid',None)==q.mission_id)
        def anchor():
            raw=host._anchor_bytes(st._lease.db)  # bounded anchor metadata only, not SQLite or artifact
            return (type(raw) is bytes and hashlib.sha256(raw).hexdigest()==p.anchor_sha256
                    and host._decode_anchor(raw)==p.terminal_pair)
        if st._lease.integrity is not b.pin or not observed() or not anchor():return None
        mh.claim_fields(q,b.pin);hand._session(h.owner,p.original.session)
        if not live() or metadata() is not st or not observed() or not anchor():return None
        hand._session(h.owner,p.original.session)
        if not live():return None
        return ids if all(mh.hexvalue(x,32) for x in ids) else None
    except Exception:return None
