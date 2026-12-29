"""Private authenticated RESEARCH historical GET bridge; never runs or issues consent."""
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

ATTR='_project_mission_research_http_fixture'
READ_ATTR='_project_mission_research_http_read_permit'
_LOCK=threading.RLock()
_BOUND=weakref.WeakKeyDictionary()
MIME=MappingProxyType({'sources.json':'application/json','report.md':'text/markdown; charset=utf-8',
      'verification.json':'application/json','fixture-response.json':'application/json'})
# Independent pins from actual sealed and returned portable bibliography.
PINS=MappingProxyType({
    'sources.json':(705,'c303fa790ef762624e55e15f52a9e410f5dd00eb60a3e6928fa33ccf51a4a31b'),
    'report.md':(1282,'569587315f5a18e4807707b65964c11b82b48e057fe4fed5c66d60f9fee261aa'),
    'verification.json':(1515,'28663df32e2114abc89b787b67f4e1e4a01b15111d8d70cff2f0b878d5331ad8'),
    'fixture-response.json':(599,'3eade0e0637a899de7aed0cffbcff14488c7570b6c3f4e2264de30383076bf8b')})
# Only the original read/draft/handoff pointers are permitted beside this bridge.
_CONFLICTS=('_project_mission_pump_http_fixture','_project_mission_pump_http_read_permit','_adaptive_budget_preview_fixture',
    '_project_mission_execution_http_fixture','_project_mission_execution_http_read_permit',
    '_project_mission_software_http_fixture','_project_mission_software_http_read_permit',
    '_project_mission_handoff_read_permit','_project_create_conversation_fixture',
    '_project_append_note_fixture','_project_register_fixture','_project_context_preview_fixture',
    '_project_goal_preflight_fixture')

def _mixed(server):
    return hand.pump_isolated(server) or any(hasattr(server,k) for k in _CONFLICTS)

@dataclass(frozen=True,slots=True,weakref_slot=True)
class Binding:
    server: object
    owner: execution.ResearchArtifactReadOwner=field(repr=False)
    permit: execution.ResearchArtifactReadPermit=field(repr=False)
    handoff: hand._ResearchBinding
    claim_binding: execution.ResearchPublicationClaimBinding=field(repr=False)
    selected: goal.GoalSelection
    claim: mh.Claim
    pin: host.FixturePin


def isolated(server):
    return hand.research_isolated(server)


def _bind_fixture(server,owner,permit):
    # Explicit trusted injection, not a route or approval mint.
    if (type(permit) is not execution.ResearchArtifactReadPermit or type(permit.original) is not hand.ReadPermit
            or type(permit.original.claim) is not mh.Claim):hand._deny()
    h=permit.binding;c=permit.original.claim
    if type(h) is not hand._ResearchBinding or h.goal.approval.server is not server:hand._deny()
    isolated(server)
    if _mixed(server):hand._deny()
    cb=getattr(server,execution._ATTR,None)
    if (type(cb) is not execution.ResearchPublicationClaimBinding
            or type(cb.approval) is not execution.ResearchPublicationClaimApproval
            or cb.approval.binding is not h or cb.approval.claim!=c or cb.approval.association!=permit.association
            or execution._digest(cb.approval)!=permit.execution_claim_sha256):hand._deny()
    store,_=execution._research_read_approval(owner,h,permit,c.mission_id)
    if _mixed(server) or not isolated(server):hand._deny()
    b=Binding(server,owner,permit,h,cb,h.goal.approval.selection,c,store._lease.integrity)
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
                and p[5]=='missions' and p[7]=='research-result'
                and (len(p)==8 or p[8]=='artifacts' and p[9] in MIME))
    except (ValueError,TypeError):return False


@dataclass(frozen=True,slots=True)
class Capture:
    binding: Binding
    permit: execution.ResearchArtifactReadPermit=field(repr=False)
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
    if (type(p) is not execution.ResearchArtifactReadPermit or p is not b.permit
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
                and p is b.permit and type(p) is execution.ResearchArtifactReadPermit
                and type(p.original) is hand.ReadPermit and p.original.claim is b.claim
                and p.binding is b.handoff and type(b.handoff) is hand._ResearchBinding
                and getattr(s,hand._ATTR,None) is b.handoff
                and getattr(s,execution._ATTR,None) is b.claim_binding
                and type(b.claim_binding) is execution.ResearchPublicationClaimBinding
                and type(b.claim_binding.approval) is execution.ResearchPublicationClaimApproval
                and b.claim_binding.approval.binding is b.handoff
                and b.claim_binding.approval.claim==b.claim
                and b.claim_binding.approval.association==p.association
                and execution._digest(b.claim_binding.approval)==p.execution_claim_sha256
                and type(ga) is goal.GoalApproval and ga.server is s and ga.selection is b.selected
                and type(ga.read) is _FixtureReadBinding and ga.read.pin is b.pin and p.pin is b.pin
                and b.pin.mode==2 and b.pin.metadata_policy==host.PROJECT_MISSION_RESEARCH_DELIVERY_V1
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
    store,_=execution._research_read_approval(b.owner,b.handoff,c.permit,b.claim.mission_id)
    if store._lease.integrity is not b.pin or not pinned(c) or current() is not True:hand._deny()


def _args(c):
    b=c.binding;q=b.claim
    return b.owner,b.handoff,c.permit,q.project_id,q.conversation_id,q.mission_id


def encoded(proof):
    if (type(proof) is not execution.ResearchTerminalProof
            or type(proof.status) is not str or proof.status!='BIBLIOGRAPHIC_ARTIFACTS_VERIFIED'
            or type(proof.execution) is not str or proof.execution!='PAUSED_NO_FURTHER_DISPATCH'
            or type(proof.evidence_status) is not str or proof.evidence_status!='UNVERIFIED_METADATA'
            or type(proof.scientific_validation) is not str or proof.scientific_validation!='UNCONFIRMED'
            or proof.operational_authority is not False
            or type(proof.used) is not tuple or proof.used!=(1,1,0,0) or any(type(x) is not int for x in proof.used)
            or any(type(v) is not int for v in (proof.events,proof.receipts,proof.artifacts,proof.captured_files))
            or (proof.events,proof.receipts,proof.artifacts,proof.captured_files)!=(7,1,4,6)):
        hand._deny()
    data={'status':proof.status,'execution':proof.execution,'mode':'demo','operational_authority':False,
        'evidence_status':proof.evidence_status,'scientific_validation':proof.scientific_validation,
        'events':proof.events,'receipts':proof.receipts,'used':dict(zip(('steps','tool','local','cloud'),proof.used)),
        'artifacts':list(execution.RESEARCH_ARTIFACT_NAMES),'captured_files':proof.captured_files}
    raw=json.dumps(data,ensure_ascii=True,allow_nan=False,separators=(',',':')).encode('ascii')
    if len(raw)>4096:hand._deny()
    return raw


def _exact(name,raw):
    if (type(name) is not str or name not in PINS or type(raw) is not bytes
            or (len(raw),hashlib.sha256(raw).hexdigest())!=PINS[name]):return False
    try:raw.decode('utf-8','strict')
    except UnicodeError:return False
    return True


def export_scope(c,name,raw,current):
    """Fixed names and immutable bytes only; no new export policy."""
    try:
        if type(c) is not Capture or c.artifact!=name or not _exact(name,raw):return None
        _check(c,current)
        return (c.token,c.permit.read_id,c.permit.original.claim.approval_id)
    except Exception:return None


def downloadable(c,name,raw,current):
    import export_guard
    extra=export_scope(c,name,raw,current)
    return extra is not None and export_guard.downloadable(name,raw,extra=extra) is True


def _proof(c,current):
    _check(c,current)
    proof=execution.research_terminal(*_args(c))
    data=encoded(proof)
    if not pinned(c) or current() is not True:hand._deny()
    return proof,data


def execute(c,current):
    try:
        proof,data=_proof(c,current)
        if c.artifact is not None:
            data=execution.research_download(*_args(c),c.artifact)
            if not _exact(c.artifact,data):hand._deny()
        if not pinned(c) or current() is not True:hand._deny()
        return 200,data,proof
    except Exception:return 503,HOLD,None


def release(c,data,proof,current):
    """Fresh positive-only independent read after export. Never executes."""
    try:
        import export_guard
        if c.artifact is not None:
            if downloadable(c,c.artifact,data,current) is not True:return False
        elif not export_guard.permitted(data,extra=(c.token,c.permit.read_id,c.permit.original.claim.approval_id)):
            return False
        now,raw=_proof(c,current)
        if now!=proof:return False
        if c.artifact is not None:
            raw=execution.research_download(*_args(c),c.artifact)
            if not _exact(c.artifact,raw):return False
        _check(c,current)
        return type(raw) is bytes and raw==data and pinned(c) and current() is True
    except Exception:return False



def presentation(server,session,current):
    """Private non-content marker. No historical read, source or artifact load."""
    import time
    import execution_authority as authority
    try:
        b=getattr(server,ATTR,None);p=getattr(server,READ_ATTR,None)
        if (type(b) is not Binding or type(p) is not execution.ResearchArtifactReadPermit
                or type(session) is not str or not session or current() is not True):return None
        c=Capture(b,p,None,session)
        def live():
            with execution._LOCK:
                if (b.pin in execution._RUNS or b.pin in execution._RESEARCH_PENDING
                        or b.pin not in execution._RUN_SPENT or b.pin not in execution._SPENT):return False
            return (current() is True and pinned(c) and not authority._STOP.is_set()
                    and not b.pin.metadata_stop_observed() and not b.pin._failed
                    and getattr(b.pin,'_research_run_claim_digest',None)==p.execution_claim_sha256)
        if not live():return None
        h=b.handoff;ga=h.goal.approval;q=b.claim
        ids=(q.project_id,q.conversation_id,q.mission_id)
        execution._research_read_shape(h,p,*ids)
        if (not isinstance(b.owner,execution.ResearchArtifactReadOwner)
                or isinstance(b.owner,(execution.Owner,execution.RunOwner,hand.Owner,host.ResearchBootstrapOwner,host.ResearchEnableOwner,host.SoftwareBootstrapOwner,host.SoftwareEnableOwner,goal.GoalFixtureOwner))
                or b.owner is h.owner or b.owner is h.goal.owner):return None
        # RESEARCH hand._common also reads pinned source inputs. Presentation
        # deliberately uses only its existing metadata/lease proof, without
        # calling that content-bearing helper or any historical reader.
        def metadata():
            if (type(h) is not hand._ResearchBinding or not isinstance(h.owner,hand.Owner)
                    or h.owner._binding is not h or h.approval is None
                    or h.approval.mission_id!=q.mission_id
                    or h.approval.goal is not h.goal
                    or ga.selection.category!='RESEARCH'
                    or ga.selection.draft_sha256!=mh.digest(hand.ready.fixture_goal(b.pin.metadata_policy))):
                hand._deny()
            return goal._current(h.goal,ga.selection,'P')
        st=metadata()
        def observed():
            seen=b.owner.observe_artifacts()
            return (b.owner.approved_artifacts() is p and type(seen) is execution.ResearchArtifactReadPermit
                and seen is not p and seen==p and seen.binding is h and seen.original is p.original and seen.pin is b.pin
                and b.owner.approved_artifacts() is p and type(p.original.expires_ns) is int and p.original.expires_ns>time.monotonic_ns()
                and p.expires_ns>time.monotonic_ns()
                and h.owner.approved_read() is p.original
                and hand._same(p.original,h.owner.observe_read(),hand.ReadPermit)
                and p.original.session.token==session and p.original.claim==hand._claim(h,h.approval,st)
                and any(x is p.original.workspace_exclusion for x in ga.exclusions)
                and getattr(b.pin,'_research_mid',None)==q.mission_id)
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
