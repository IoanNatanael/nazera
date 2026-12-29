"""Private authenticated SOFTWARE historical GET bridge; never runs or issues consent."""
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

ATTR='_project_mission_software_http_fixture'
READ_ATTR='_project_mission_software_http_read_permit'
_LOCK=threading.RLock()
_BOUND=weakref.WeakKeyDictionary()
_SEEN=weakref.WeakSet()
MIME=MappingProxyType({'validator.py':'text/plain; charset=utf-8','test_validator.py':'text/plain; charset=utf-8',
      'README.md':'text/markdown; charset=utf-8','verification.json':'application/json; charset=utf-8'})
# Independently pinned NZ521 actual portable bytes, not computed from a request.
PINS=MappingProxyType({'validator.py':(5653,'4b2b5798be45b379679009491395737a2803233b0422a630f181155fed3400ae'),
      'test_validator.py':(6415,'487974f6a4dd333cbf9a9c44c5e925aabfe40e1bfb51c26be76ef69aa3ab2d12'),
      'README.md':(2135,'24c4be5bce1f2eda974971a6aafb61aabb6b61be710a7bff15965b018c14cd8c'),
      'verification.json':(1245,'4ce7517f2ecb8a301e09a57357b8408953c70a6dcd3c20043c810c614e8a01cc')})

@dataclass(frozen=True,slots=True,weakref_slot=True)
class Binding:
    server: object
    owner: execution.SoftwareArtifactReadOwner=field(repr=False)
    permit: execution.SoftwareArtifactReadPermit=field(repr=False)
    handoff: hand._SoftwareBinding
    selected: goal.GoalSelection
    claim: mh.Claim
    pin: host.FixturePin


def isolated(server):
    """Classify for denial even if an attribute is an orphan or removed."""
    if server is None:return False
    read=getattr(server,'_project_read_only_fixture',None)
    pin=getattr(read,'pin',None)
    with _LOCK:
        try:seen=server in _SEEN
        except TypeError:seen=False
        yes=(seen or hasattr(server,ATTR) or hasattr(server,READ_ATTR)
             or type(pin) is host.FixturePin and pin.metadata_policy==host.PROJECT_MISSION_SOFTWARE_DELIVERY_V1)
        if yes:
            try:_SEEN.add(server)
            except TypeError:pass
    if yes:
        with hand._SERVERS_LOCK:
            try:hand._EXECUTION_SERVERS.add(server)
            except TypeError:pass
    return yes


def _bind_fixture(server,owner,permit):
    # Explicit trusted injection, not a route or approval mint.
    if (type(permit) is not execution.SoftwareArtifactReadPermit or type(permit.original) is not hand.ReadPermit
            or type(permit.original.claim) is not mh.Claim):hand._deny()
    h=permit.binding;c=permit.original.claim
    if type(h) is not hand._SoftwareBinding or h.goal.approval.server is not server:hand._deny()
    isolated(server)
    if any(hasattr(server,k) for k in ('_adaptive_budget_preview_fixture',
                '_project_mission_execution_http_fixture','_project_mission_execution_http_read_permit')):hand._deny()
    store,_=execution._software_read_approval(owner,h,permit,c.mission_id)
    b=Binding(server,owner,permit,h,h.goal.approval.selection,c,store._lease.integrity)
    with _LOCK:
        if server in _BOUND or hasattr(server,ATTR) or hasattr(server,READ_ATTR):hand._deny()
        setattr(server,ATTR,b);setattr(server,READ_ATTR,permit)
        _BOUND[server]=weakref.ref(b)
    if not isolated(server):hand._deny()
    return b


def is_route(route):
    if type(route) is not Route or not route.private:return False
    try:
        p=route.parts
        return (route==parse('GET',route.path) and len(p) in (8,10)
                and p[:2]==('api','projects') and p[3]=='conversations'
                and p[5]=='missions' and p[7]=='software-result'
                and (len(p)==8 or p[8]=='artifacts' and p[9] in MIME))
    except (ValueError,TypeError):return False


@dataclass(frozen=True,slots=True)
class Capture:
    binding: Binding
    permit: execution.SoftwareArtifactReadPermit=field(repr=False)
    artifact: str|None
    token: str=field(repr=False)


def capture(route,server,token):
    if not is_route(route):return 400,INVALID,None
    b=getattr(server,ATTR,None)
    if type(b) is not Binding or b.server is not server:return 403,HOLD,None
    with _LOCK:
        ref=_BOUND.get(server)
        if ref is None or ref() is not b:return 403,HOLD,None
    # Foreign requested scope before ANY owner, root, database or content.
    if (route.parts[2],route.parts[4],route.parts[6])!=(b.claim.project_id,b.claim.conversation_id,b.claim.mission_id):
        return 404,MISSING,None
    p=getattr(server,READ_ATTR,None)
    if (type(p) is not execution.SoftwareArtifactReadPermit or p is not b.permit
            or type(p.original) is not hand.ReadPermit or type(p.original.session) is not hand.Session
            or type(token) is not str or not token.isascii() or not token
            or not secrets.compare_digest(p.original.session.token,token)):return 403,HOLD,None
    c=Capture(b,p,route.parts[9] if len(route.parts)==10 else None,token)
    return (200,b'',c) if pinned(c) else (403,HOLD,None)


def pinned(c):
    try:
        if type(c) is not Capture or type(c.binding) is not Binding:return False
        b=c.binding;s=b.server;p=c.permit;ga=b.handoff.goal.approval
        with _LOCK:
            ref=_BOUND.get(s)
            if ref is None or ref() is not b:return False
        return (getattr(s,ATTR,None) is b and getattr(s,READ_ATTR,None) is p
                and p is b.permit and type(p) is execution.SoftwareArtifactReadPermit
                and type(p.original) is hand.ReadPermit and p.original.claim is b.claim
                and p.binding is b.handoff and type(b.handoff) is hand._SoftwareBinding
                and getattr(s,hand._ATTR,None) is b.handoff
                and type(ga) is goal.GoalApproval and ga.server is s and ga.selection is b.selected
                and type(ga.read) is _FixtureReadBinding and ga.read.pin is b.pin and p.pin is b.pin
                and b.pin.mode==2 and b.pin.metadata_policy==host.PROJECT_MISSION_SOFTWARE_DELIVERY_V1
                and getattr(s,'_project_read_only_fixture',None) is ga.read
                and getattr(s,'_project_draft_fixture',None) is ga.draft
                and not any(hasattr(s,k) for k in ('_adaptive_budget_preview_fixture',
                            '_project_mission_execution_http_fixture','_project_mission_execution_http_read_permit'))
                and p.original.goal is b.handoff.goal and type(p.original.session) is hand.Session
                and p.original.session.token==c.token and not p.original.session.closing
                and (c.artifact is None or type(c.artifact) is str and c.artifact in MIME))
    except Exception:return False


def _check(c,current):
    if not pinned(c) or current() is not True:hand._deny()
    b=c.binding
    store,_=execution._software_read_approval(b.owner,b.handoff,c.permit,b.claim.mission_id)
    if store._lease.integrity is not b.pin or not pinned(c) or current() is not True:hand._deny()


def _args(c):
    b=c.binding;q=b.claim
    return b.owner,b.handoff,c.permit,q.project_id,q.conversation_id,q.mission_id


def encoded(proof):
    if (type(proof) is not execution.SoftwareTerminalProof
            or type(proof.status) is not str or proof.status!='ARTIFACTS_VERIFIED_CLI_HOLD'
            or type(proof.execution) is not str or proof.execution!='PAUSED_NO_FURTHER_DISPATCH'
            or proof.operational_authority is not False
            or type(proof.used) is not tuple or proof.used!=(1,1,0,0) or any(type(x) is not int for x in proof.used)
            or any(type(v) is not int for v in (proof.events,proof.receipts,proof.artifacts,proof.captured_files))
            or (proof.events,proof.receipts,proof.artifacts,proof.captured_files)!=(7,1,4,6)):
        hand._deny()
    data={'status':proof.status,'execution':proof.execution,'mode':'demo','operational_authority':False,
        'events':proof.events,'receipts':proof.receipts,'used':dict(zip(('steps','tool','local','cloud'),proof.used)),
        'artifacts':list(execution.SOFTWARE_ARTIFACT_NAMES),'captured_files':proof.captured_files}
    raw=json.dumps(data,ensure_ascii=True,allow_nan=False,separators=(',',':')).encode('ascii')
    if len(raw)>4096:hand._deny()
    return raw


def _exact(name,raw):
    return (type(name) is str and name in PINS and type(raw) is bytes
            and (len(raw),hashlib.sha256(raw).hexdigest())==PINS[name])


def export_scope(c,name,raw,current):
    """Used only by the dedicated fixed export guard, not generic downloads."""
    try:
        if type(c) is not Capture or c.artifact!=name or not _exact(name,raw):return None
        _check(c,current)
        return (c.token,c.permit.read_id,c.permit.original.claim.approval_id)
    except Exception:return None


def _proof(c,current):
    _check(c,current)
    proof=execution.software_terminal(*_args(c))
    data=encoded(proof)
    if not pinned(c) or current() is not True:hand._deny()
    return proof,data


def execute(c,current):
    try:
        proof,data=_proof(c,current)
        if c.artifact is not None:
            data=execution.software_download(*_args(c),c.artifact)
            if not _exact(c.artifact,data):hand._deny()
        if not pinned(c) or current() is not True:hand._deny()
        return 200,data,proof
    except Exception:return 503,HOLD,None


def release(c,data,proof,current):
    """Fresh positive-only independent read after export. Never executes."""
    try:
        import export_guard
        if c.artifact is not None:
            if export_guard.software_fixture_downloadable(c,c.artifact,data,current=current) is not True:return False
        elif not export_guard.permitted(data,extra=(c.token,c.permit.read_id,c.permit.original.claim.approval_id)):
            return False
        now,raw=_proof(c,current)
        if now!=proof:return False
        if c.artifact is not None:
            raw=execution.software_download(*_args(c),c.artifact)
            if not _exact(c.artifact,raw):return False
        return type(raw) is bytes and raw==data and pinned(c) and current() is True
    except Exception:return False


def presentation(server,session,current):
    """Private non-content marker. No historical read, source or artifact load."""
    import time
    import execution_authority as authority
    try:
        b=getattr(server,ATTR,None);p=getattr(server,READ_ATTR,None)
        if (type(b) is not Binding or type(p) is not execution.SoftwareArtifactReadPermit
                or type(session) is not str or not session or current() is not True):return None
        c=Capture(b,p,None,session)
        def live():
            with execution._LOCK:
                if (b.pin in execution._RUNS or b.pin in execution._SOFTWARE_PENDING
                        or b.pin not in execution._RUN_SPENT or b.pin not in execution._SPENT):return False
            return (current() is True and pinned(c) and not authority._STOP.is_set()
                    and not b.pin.metadata_stop_observed() and not b.pin._failed
                    and getattr(b.pin,'_software_run_claim_digest',None)==p.execution_claim_sha256)
        if not live():return None
        h=b.handoff;ga=h.goal.approval;q=b.claim
        ids=(q.project_id,q.conversation_id,q.mission_id)
        execution._software_read_shape(h,p,*ids)
        if (not isinstance(b.owner,execution.SoftwareArtifactReadOwner)
                or isinstance(b.owner,(execution.Owner,execution.RunOwner,hand.Owner,host.SoftwareBootstrapOwner))
                or b.owner is h.owner or b.owner is h.goal.owner):return None
        st=hand._common(h)  # current owner/pin/session metadata, no selected DB/root/content read
        def observed():
            seen=b.owner.observe_artifacts()
            return (b.owner.approved_artifacts() is p and type(seen) is execution.SoftwareArtifactReadPermit
                and seen is not p and seen==p and seen.binding is h and seen.original is p.original and seen.pin is b.pin
                and b.owner.approved_artifacts() is p and type(p.original.expires_ns) is int and p.original.expires_ns>time.monotonic_ns()
                and p.expires_ns>time.monotonic_ns()
                and h.owner.approved_read() is p.original
                and hand._same(p.original,h.owner.observe_read(),hand.ReadPermit)
                and p.original.session.token==session and p.original.claim==hand._claim(h,h.approval,st)
                and any(x is p.original.workspace_exclusion for x in ga.exclusions)
                and getattr(b.pin,'_software_mid',None)==q.mission_id)
        def anchor():
            raw=host._anchor_bytes(st._lease.db)  # bounded anchor metadata only, not SQLite or artifact
            return (type(raw) is bytes and hashlib.sha256(raw).hexdigest()==p.anchor_sha256
                    and host._decode_anchor(raw)==p.terminal_pair)
        if st._lease.integrity is not b.pin or not observed() or not anchor():return None
        mh.claim_fields(q,b.pin);hand._session(h.owner,p.original.session)
        if not live() or hand._common(h) is not st or not observed() or not anchor() or not live():return None
        return ids if all(mh.hexvalue(x,32) for x in ids) else None
    except Exception:return None
