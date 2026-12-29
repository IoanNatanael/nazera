"""NZ402 Phase 2 — pure offline advisory projection, never authorization.

Only a trusted synthetic host snapshot can supply identity, complete inventory,
actual-shaped authority rows, ordered route preview, account/rule generation,
capacity observations and exact approved next-work metadata. No runtime import,
I/O, credentials, discovery, reservation, lock, fallback or persistent counters.

Source alignment: autonomous_engine LIMITS/begin_decision/begin_action;
execution_authority.request/autonomous_grant; security_control._check/reserve
(32768 tokens per model call; non-revoked charges; deadline not summed time);
autonomous_tools.choose_route/invocation_settings; quotas.estimate_input and
gemini_api input-only reservation; external_providers shared/model windows,
estimated input+output, neuron formula, NVIDIA safety and OpenRouter free-only.
The fixture adds independent account/project observations, not live support
for those scopes. Windows/real entitlement/account partition/atomic cross-store
enforcement remain HOLD. No PRO, Decision2 or Learning.

Integer time is a conservative host projection (deadline down, now up).
The 30-second freshness bound is a fixture cap, not a provider reset estimate.
Hard residuals are BEFORE the proposed call, and no allocation is deducted.
Director/review consume their actual separate calls and tokens. A delegate or
review needs the prior successful director for the decision step; a future
director/review needs another separately evaluated, actually admitted call.
A preview of one call never promises that later calls will fit.
"""
from dataclasses import dataclass, fields, asdict
import hashlib
import json
import re
from types import UnionType
from typing import get_origin, get_args

MAX_METADATA=32*1024
MAX_ROUTES=40
MAX_RECEIPTS=256
MAX_TOKEN_RESERVATION=32768
MAX_AGE=30
POLICY_SHA256="a164bafd949c42a2ae158f144c63dab18b6084456ddd611f1606cd949e7f7225"
PROVIDERS=("gemini","groq","nvidia","openrouter","cohere","cloudflare")
METRICS=("rpm","tpm","rpd","tpd","monthly","neurons","safety_rpd")
ROLES=("director","delegate","review")
STATES=("reserved","started","cancel_requested","succeeded","failed","cancelled","uncertain","revoked")
TOOL_ROLES=("calculate","isa","inspect","finish","stop","research","data","lab","simulate")
REASONS=frozenset(("STOP","INVALID","LIMIT","BINDING","STALE","PROJECT_UNKNOWN",
    "ACCOUNT_UNKNOWN","FREE_UNKNOWN","ROUTE_INELIGIBLE","PRO_DISABLED","INFLIGHT",
    "DEADLINE","CHECKPOINT","GRANT","USAGE_UNKNOWN","INVENTORY","DUPLICATE",
    "IDENTITY_DRIFT","UNCERTAIN","RECEIPT","CONTINUATION","SOFT_LIMIT","HARD_CAP",
    "QUOTA_UNKNOWN","QUOTA_EXHAUSTED","COOLDOWN","CONTEXT_UNKNOWN","CONTEXT_LIMIT",
    "DIRECTOR_REQUIRED","ADVISORY"))


@dataclass(frozen=True,slots=True)
class Counters:
    steps:int
    local:int
    cloud:int
    tool:int


@dataclass(frozen=True,slots=True)
class MissionLimits:
    steps:int
    local:int
    cloud:int
    tool:int
    seconds:int


@dataclass(frozen=True,slots=True)
class MissionUsage:
    mission_id:str
    project_id:str
    used:Counters


@dataclass(frozen=True,slots=True)
class Grant:
    mission_id:str
    grant_sha256:str
    policy_sha256:str
    revoked:bool|None
    actions:int
    calls:int
    tokens:int
    seconds:int
    deadline:int
    capabilities:tuple[str,...]
    routes:tuple[str,...]
    cloud_data:tuple[str,...]


@dataclass(frozen=True,slots=True)
class ProjectLimit:
    steps:int
    local:int
    cloud:int
    tool:int
    actions:int
    calls:int
    tokens:int
    seconds:int
    deadline:int


@dataclass(frozen=True,slots=True)
class Execution:
    mission_id:str
    execution_id:str
    action_id:str
    step:int
    role:str
    route:str
    fingerprint:str
    binding_sha256:str
    payload_sha256:str
    state:str
    reserved_calls:int
    reserved_tokens:int
    reserved_seconds:int
    observed_calls:int|None
    observed_tokens:int|None
    metrics_complete:bool|None
    work_id:str|None
    ordinal:int|None
    receipt_sha256:str|None
    receipt_verified:bool|None
    partial:bool|None


@dataclass(frozen=True,slots=True)
class Window:
    metric:str
    applicability:str  # LIMITED, NOT_APPLICABLE, UNKNOWN
    limit:int|None
    used:int|None
    start:int|None
    reset:int|None


@dataclass(frozen=True,slots=True)
class Quotas:
    as_of:int
    complete:bool|None
    windows:tuple[Window,...]


@dataclass(frozen=True,slots=True)
class Account:
    provider:str
    account_id:str
    config_sha256:str
    entitlement:str  # FREE, UNKNOWN, PAID, PRO
    entitlement_verified:bool|None
    binding_verified:bool|None
    as_of:int
    expires:int
    shared:Quotas
    account:Quotas


@dataclass(frozen=True,slots=True)
class Route:
    route_id:str
    family_id:str
    account_id:str|None
    config_sha256:str
    eligible:bool|None
    tier:str
    zero_price:bool|None
    no_fallback:bool|None
    as_of:int
    expires:int
    cooldown_until:int|None
    context_window:int|None
    input_limit:int|None
    max_output:int
    model:Quotas|None
    neurons_manual:int|None
    neurons_input_rate:int|None
    neurons_output_rate:int|None


@dataclass(frozen=True,slots=True)
class RequestProof:
    route_id:str
    execution_id:str  # prospective correlation only; actual lease is host-generated
    fingerprint:str
    binding_sha256:str
    payload_sha256:str
    context_proof_sha256:str|None
    context_verified:bool|None
    context_tokens:int|None  # independent conservative bound, not our estimate


@dataclass(frozen=True,slots=True)
class Proposal:
    schema:int
    mission_id:str
    grant_sha256:str
    checkpoint_sha256:str
    inventory_sha256:str
    snapshot_as_of:int
    work_id:str
    action_id:str
    step:int
    ordinal:int
    role:str
    requested_route:str
    payload_sha256:str
    continuation:bool
    resume_ack:bool
    input_bytes:int
    input_chars:int
    overhead_tokens:int|None  # independently observed template/reasoning allowance
    proofs:tuple[RequestProof,...]


@dataclass(frozen=True,slots=True)
class Snapshot:
    schema:int
    scope:str
    project_id:str
    project_binding_sha256:str|None
    project_complete:bool|None
    inventory_sha256:str|None
    inventory_complete:bool|None
    mission_id:str
    checkpoint_sha256:str
    grant:Grant
    work_id:str
    as_of:int
    now:int
    deadline:int
    status:str
    stop:bool|None
    inflight_clear:bool|None
    learning_off:bool
    pro_enabled:bool
    decision2:bool
    limits:MissionLimits
    used:Counters
    director_route:str
    approved_routes:tuple[str,...]
    excluded_families:tuple[str,...]
    project_limit:ProjectLimit
    missions:tuple[MissionUsage,...]
    executions:tuple[Execution,...]
    accounts:tuple[Account,...]
    routes:tuple[Route,...]  # existing preview order, local last
    soft_target:int
    approved_next:Proposal  # independent host validation; proposal cannot expand it


@dataclass(frozen=True,slots=True)
class HardRemaining:
    steps:int
    local:int
    cloud:int
    tool:int
    grant_actions:int
    grant_calls:int
    grant_tokens:int
    project_steps:int
    project_local:int
    project_cloud:int
    project_tool:int
    project_actions:int
    project_calls:int
    project_tokens:int
    deadline_seconds:int
    windows:tuple[tuple[str,str,int],...]=()


@dataclass(frozen=True,slots=True)
class Decision:
    status:str
    reason:str
    route:str|None
    estimated_calls:int|None
    estimated_tokens:int|None
    estimated_seconds:int|None
    soft_remaining:int|None
    hard_remaining:HardRemaining|None
    evidence_refs:tuple[str,...]


class _Hold(ValueError):
    def __init__(self,reason):
        self.reason=reason if type(reason) is str and reason in REASONS else "INVALID"
        super().__init__(self.reason)


def need(ok,reason="INVALID"):
    if not ok:raise _Hold(reason)


def integer(x,lo,hi):
    return type(x) is int and lo<=x<=hi


def ident(x):
    return type(x) is str and len(x)==32 and x!="0"*32 and re.fullmatch("[a-f0-9]{32}",x) is not None


def pin(x):
    return type(x) is str and len(x)==64 and x!="0"*64 and re.fullmatch("[a-f0-9]{64}",x) is not None


def route_name(x):
    if type(x) is not str or len(x)>200:return False
    if x=="local":return True
    p,sep,model=x.partition(":")
    if not sep or p not in PROVIDERS:return False
    if p=="openrouter":
        if not model.endswith(":free"):return False
        model=model[:-5]
    return (re.fullmatch(r"[A-Za-z0-9@][A-Za-z0-9._/@-]{0,185}",model) is not None
            and ".." not in model and "//" not in model)


def _shape(obj,cls,depth=0):
    # Closed exact types before equality, iteration or serialization of inputs.
    need(depth<=14)
    origin=get_origin(cls)
    if origin is UnionType:
        cases=get_args(cls)
        if obj is None and type(None) in cases:return
        for c in cases:
            if type(obj) is c:
                _shape(obj,c,depth+1);return
        raise _Hold("INVALID")
    if origin is tuple:
        need(type(obj) is tuple and len(obj)<=MAX_RECEIPTS,"LIMIT")
        of=get_args(cls)
        if len(of)==2 and of[1] is Ellipsis:
            for x in obj:_shape(x,of[0],depth+1)
        else:
            need(len(obj)==len(of))
            for x,t in zip(obj,of):_shape(x,t,depth+1)
        return
    need(type(obj) is cls)
    if cls is int:need(integer(obj,0,2**63-1))
    elif cls is str:
        need(0<len(obj)<=200 and re.fullmatch(r"[A-Za-z0-9._:@/-]+",obj) is not None)
    elif cls is bool or cls is type(None):return
    else:
        for f in fields(cls):_shape(getattr(obj,f.name),f.type,depth+1)


def _canonical(obj):
    return json.dumps(asdict(obj),ensure_ascii=True,sort_keys=True,separators=(",",":"),
                      allow_nan=False).encode("ascii")


def _hash(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=True,sort_keys=True,
                      separators=(",",":"),allow_nan=False).encode("ascii")).hexdigest()


def _grant_pin(g):
    data=asdict(g);data.pop("grant_sha256")
    return _hash(data)


def _inventory_pin(missions,executions):
    return _hash({"missions":[asdict(x) for x in missions],
                  "executions":[asdict(x) for x in executions]})


def _request_binding(fingerprint,calls,tokens,seconds):
    return _hash({"fingerprint":fingerprint,"calls":calls,"tokens":tokens,"seconds":seconds})


def _fresh(as_of,now,expires=None):
    need(0<=now-as_of<=MAX_AGE and (expires is None or now<expires),"STALE")


def _unique(values):
    return len(values)==len(set(values))


def _counters(c,cap=40):
    need(all(integer(getattr(c,k),0,cap) for k in ("steps","local","cloud","tool")),"LIMIT")


def _proposal(p):
    need(p.schema==1 and all(ident(v) for v in (p.mission_id,p.work_id,p.action_id))
        and all(pin(v) for v in (p.checkpoint_sha256,p.grant_sha256,p.payload_sha256,p.inventory_sha256))
        and integer(p.step,1,40) and integer(p.ordinal,1,MAX_RECEIPTS) and p.role in ROLES
        and (p.requested_route=="auto" or route_name(p.requested_route))
        and integer(p.input_chars,1,16000) and p.input_chars<=p.input_bytes<=4*p.input_chars
        and p.overhead_tokens is not None and integer(p.overhead_tokens,0,MAX_TOKEN_RESERVATION)
        and 1<=len(p.proofs)<=MAX_ROUTES,"CONTEXT_UNKNOWN" if p.overhead_tokens is None else "INVALID")
    names=[];ids=[]
    for proof in p.proofs:
        need(route_name(proof.route_id) and ident(proof.execution_id)
            and all(pin(x) for x in (proof.fingerprint,proof.binding_sha256,proof.payload_sha256))
            and proof.payload_sha256==p.payload_sha256
            and (proof.context_proof_sha256 is None or pin(proof.context_proof_sha256))
            and (proof.context_tokens is None or integer(proof.context_tokens,1,2**31-1)),"BINDING")
        names.append(proof.route_id);ids.append(proof.execution_id)
    need(_unique(names) and _unique(ids),"BINDING")
    if p.requested_route!="auto":need(names==[p.requested_route],"BINDING")


def _snapshot(s,p):
    need(s.schema==1 and s.scope=="ISOLATED_SYNTHETIC" and ident(s.project_id)
        and ident(s.mission_id) and ident(s.work_id) and pin(s.checkpoint_sha256),"BINDING")
    need(s.learning_off is True and s.decision2 is False and s.pro_enabled is False,"PRO_DISABLED")
    need(s.project_complete is True and pin(s.project_binding_sha256),"PROJECT_UNKNOWN")
    need(s.inventory_complete is True and pin(s.inventory_sha256),"INVENTORY")
    _fresh(s.as_of,s.now)
    need(s.now<s.deadline,"DEADLINE")
    need(s.inflight_clear is True,"INFLIGHT")
    need(s.status in ("running","paused","interrupted"),"CHECKPOINT")
    need((s.status=="running" and not p.resume_ack) or
        (s.status in ("paused","interrupted") and p.resume_ack),"CHECKPOINT")
    need(p.mission_id==s.mission_id and p.checkpoint_sha256==s.checkpoint_sha256
        and p.inventory_sha256==s.inventory_sha256 and p.snapshot_as_of==s.as_of
        and p.work_id==s.work_id and p.grant_sha256==s.grant.grant_sha256
        and p==s.approved_next,"BINDING")
    need(s.soft_target==2,"LIMIT")
    l=s.limits
    need(integer(l.steps,4,40) and integer(l.local,0,40) and integer(l.cloud,0,30)
        and integer(l.tool,1,24) and integer(l.seconds,60,7200),"LIMIT")
    _counters(s.used)
    need(all(getattr(s.used,k)<=getattr(l,k) for k in ("steps","local","cloud","tool")),"HARD_CAP")
    g=s.grant
    need(g.mission_id==s.mission_id and g.grant_sha256==_grant_pin(g) and g.policy_sha256==POLICY_SHA256
        and g.revoked is False and g.deadline==s.deadline and integer(g.actions,1,l.steps*2)
        and integer(g.calls,0,l.local+l.cloud)
        and integer(g.tokens,0,min(2000000,g.calls*MAX_TOKEN_RESERVATION))
        and integer(g.seconds,1,l.seconds) and p.role in g.capabilities
        and _unique(g.capabilities) and all(x in (*ROLES,*TOOL_ROLES) for x in g.capabilities)
        and _unique(g.routes) and all(route_name(x) or x in ("crossref","nasa_power") for x in g.routes)
        and _unique(g.cloud_data) and all(x in ("PUBLIC","LOCAL") for x in g.cloud_data),"GRANT")
    need(1<=len(s.routes)<=MAX_ROUTES and len(s.approved_routes)<=MAX_ROUTES
        and _unique(s.approved_routes) and all(route_name(x) for x in s.approved_routes)
        and all(x in s.approved_routes or x in ("crossref","nasa_power") for x in g.routes)
        and route_name(s.director_route) and s.director_route in s.approved_routes
        and s.director_route in g.routes and _unique(s.excluded_families)
        and all(ident(x) for x in s.excluded_families),"BINDING")
    names=[r.route_id for r in s.routes]
    need(_unique(names) and ("local" not in names or names[-1]=="local")
        and all(route_name(x) and x in s.approved_routes for x in names),"BINDING")
    need(all(proof.route_id in names for proof in p.proofs),"BINDING")
    need(tuple(x.route_id for x in p.proofs)==tuple(x for x in names
        if x in {q.route_id for q in p.proofs}),"BINDING")
    if p.role=="director":
        need(p.requested_route in ("auto",s.director_route)
            and tuple(q.route_id for q in p.proofs)==(s.director_route,),"BINDING")
    else:
        need(p.step==s.used.steps,"CHECKPOINT")
        if p.requested_route=="auto":
            # Host must supply binding/context candidate for every previewed
            # route except excluded families; otherwise first-fit is unproved.
            need(tuple(x.route_id for x in p.proofs)==tuple(r.route_id for r in s.routes
                if r.family_id not in s.excluded_families and r.route_id in g.routes),"BINDING")
    need(1<=len(s.missions)<=32 and len(s.executions)<=MAX_RECEIPTS and len(s.accounts)<=len(PROVIDERS),"LIMIT")


def _inventory(s):
    need(s.inventory_sha256==_inventory_pin(s.missions,s.executions),"INVENTORY")
    missions={}
    for m in s.missions:
        need(ident(m.mission_id) and m.project_id==s.project_id and m.mission_id not in missions,"INVENTORY")
        _counters(m.used)
        missions[m.mission_id]=m.used
    need(missions.get(s.mission_id)==s.used,"INVENTORY")
    rows={};action_ids=set();fingerprints=set();work_ordinals=set();receipts=set()
    for e in s.executions:
        need(e.mission_id in missions and ident(e.execution_id) and ident(e.action_id)
            and integer(e.step,1,40) and e.role in (*ROLES,*TOOL_ROLES)
            and (route_name(e.route) if e.role in ROLES else e.route in ("local","crossref","nasa_power","none"))
            and all(pin(x) for x in (e.fingerprint,e.binding_sha256,e.payload_sha256))
            and e.state in STATES and e.execution_id not in rows
            and (e.mission_id,e.action_id) not in action_ids,"INVENTORY")
        model=e.role in ROLES
        need(e.reserved_calls==int(model) and
             e.reserved_tokens==(MAX_TOKEN_RESERVATION if model else 0)
             and integer(e.reserved_seconds,1,480)
             and e.binding_sha256==_request_binding(e.fingerprint,e.reserved_calls,e.reserved_tokens,e.reserved_seconds),"INVENTORY")
        need((e.work_id is None and e.ordinal is None) or
            (ident(e.work_id) and integer(e.ordinal,1,4)),"INVENTORY")
        need(e.role!="delegate" or e.work_id is not None,"INVENTORY")
        need(e.receipt_sha256 is None or pin(e.receipt_sha256),"RECEIPT")
        if e.receipt_sha256 is not None:
            need(e.receipt_sha256 not in receipts,"INVENTORY");receipts.add(e.receipt_sha256)
        if e.role=="delegate":
            key=(e.mission_id,e.work_id,e.ordinal)
            need(key not in work_ordinals,"INVENTORY");work_ordinals.add(key)
        # Exact identity dedup, never sum host and provider counters.
        rows[e.execution_id]=e;action_ids.add((e.mission_id,e.action_id))
        if e.state!="revoked" and model:
            key=(e.mission_id,e.fingerprint)
            need(key not in fingerprints,"INVENTORY");fingerprints.add(key)
        if e.observed_calls is not None:need(integer(e.observed_calls,0,e.reserved_calls),"USAGE_UNKNOWN")
        if e.observed_tokens is not None:need(integer(e.observed_tokens,0,e.reserved_tokens),"USAGE_UNKNOWN")
    per={}
    for mid,used in missions.items():
        es=[e for e in rows.values() if e.mission_id==mid]
        charged=[e for e in es if e.state!="revoked"]
        local=sum(e.reserved_calls for e in es if e.route=="local")
        cloud=sum(e.reserved_calls for e in es if e.route!="local")
        steps=sum(e.role=="director" for e in es)
        tools=sum(e.role in TOOL_ROLES and e.role not in ("finish","stop") for e in es)
        need(local<=used.local and cloud<=used.cloud and steps<=used.steps and tools<=used.tool,"INVENTORY")
        need(all(e.step<=used.steps for e in es),"INVENTORY")
        # Each validated model execution covers one counter, including a
        # revoked no-start. Only counters without a row need extra coverage.
        missing_calls=(used.local-local)+(used.cloud-cloud)
        per[mid]=(len(charged),sum(e.reserved_calls for e in charged),
                  sum(e.reserved_tokens for e in charged),missing_calls)
    return missions,tuple(rows.values()),per


def _evidence(s,rows):
    work=sorted((e for e in rows if e.mission_id==s.mission_id and e.role=="delegate"
                 and e.work_id==s.work_id),key=lambda e:e.ordinal)
    qualified=[]
    for e in work:
        if e.state!="succeeded" or e.receipt_verified is not True or e.partial is not True or not pin(e.receipt_sha256):
            break
        if e.ordinal!=len(qualified)+1:break
        qualified.append(e.receipt_sha256)
    return work,tuple(qualified)


def _residual(s,missions,per):
    g=s.grant;u=s.used;l=s.limits;p=s.project_limit
    need(all(integer(getattr(p,k),0,1280) for k in ("steps","local","cloud","tool"))
        and integer(p.actions,1,32000) and integer(p.calls,0,6400)
        and integer(p.tokens,0,64000000) and integer(p.seconds,1,86400)
        and p.deadline>0,"LIMIT")
    ga,gc,gt,_=per[s.mission_id]
    # Mission counters may be consumed prior to SecurityControl reserve.
    # Count the larger view per mission, never add two views of one invocation.
    pa=sum(max(per[mid][0],u.local+u.cloud+u.tool) for mid,u in missions.items())
    pc=sum(max(per[mid][1],u.local+u.cloud) for mid,u in missions.items())
    pt=sum(tokens+missing_calls*MAX_TOKEN_RESERVATION
           for _,_,tokens,missing_calls in per.values())
    sums=[sum(getattr(u,k) for u in missions.values()) for k in ("steps","local","cloud","tool")]
    need(p.deadline>s.now,"DEADLINE")
    values=(l.steps-u.steps,l.local-u.local,l.cloud-u.cloud,l.tool-u.tool,
        g.actions-ga,g.calls-gc,g.tokens-gt,
        p.steps-sums[0],p.local-sums[1],p.cloud-sums[2],p.tool-sums[3],
        p.actions-pa,p.calls-pc,p.tokens-pt,min(s.deadline,g.deadline,p.deadline)-s.now)
    need(all(v>=0 for v in values),"HARD_CAP")
    return HardRemaining(*values)


def _window_set(q,now):
    need(q is not None and q.complete is True,"QUOTA_UNKNOWN")
    _fresh(q.as_of,now)
    need(tuple(w.metric for w in q.windows)==METRICS,"QUOTA_UNKNOWN")
    out={}
    for w in q.windows:
        need(w.applicability in ("LIMITED","NOT_APPLICABLE","UNKNOWN"),"QUOTA_UNKNOWN")
        if w.applicability=="UNKNOWN":raise _Hold("QUOTA_UNKNOWN")
        if w.applicability=="NOT_APPLICABLE":
            need(all(v is None for v in (w.limit,w.used,w.start,w.reset)),"QUOTA_UNKNOWN");continue
        need(integer(w.limit,0,10**9) and integer(w.used,0,10**9)
            and w.start is not None and w.reset is not None
            and w.start<=q.as_of<=now<w.reset,"QUOTA_UNKNOWN")
        out[w.metric]=max(0,w.limit-w.used)
    return out


def _inc(metric,tokens,neurons):
    if metric in ("tpm","tpd"):return tokens
    if metric=="neurons":
        need(neurons is not None,"QUOTA_UNKNOWN")
        return neurons
    return 1


def _route_cost(s,p,r,proof,accounts,hard,rows,public=None):
    need(ident(r.family_id) and pin(r.config_sha256) and route_name(r.route_id),"BINDING")
    need(r.eligible is True and r.tier=="FREE" and r.zero_price is True and r.no_fallback is True,"FREE_UNKNOWN")
    _fresh(r.as_of,s.now,r.expires)
    need(r.cooldown_until is not None,"QUOTA_UNKNOWN")
    need(r.cooldown_until<=s.now,"COOLDOWN")
    need(r.route_id in s.grant.routes,"GRANT")
    if p.role!="director":need(r.family_id not in s.excluded_families,"ROUTE_INELIGIBLE")
    local=r.route_id=="local"
    if not local:need(s.grant.cloud_data==("PUBLIC",) if public is not None else "LOCAL" in s.grant.cloud_data,"GRANT")
    need(r.context_window is not None and r.input_limit is not None and
        integer(r.context_window,1,2**31-1) and integer(r.input_limit,1,r.context_window)
        and proof.context_verified is True and pin(proof.context_proof_sha256)
        and proof.context_tokens is not None,"CONTEXT_UNKNOWN")
    estimated_input=max(1,(p.input_bytes*2+4)//5+64)
    need((local and r.max_output==3000 and r.context_window==8192 and r.input_limit==4800)
        or (not local and integer(r.max_output,1,4096)
            and (r.route_id.startswith("gemini:") or r.max_output==4096)),"CONTEXT_LIMIT")
    estimate=estimated_input+r.max_output+p.overhead_tokens
    need(estimated_input<=r.input_limit and proof.context_tokens>=estimated_input+p.overhead_tokens
        and proof.context_tokens<=r.input_limit and
        proof.context_tokens+r.max_output<=r.context_window and estimate<=MAX_TOKEN_RESERVATION,
        "CONTEXT_LIMIT")
    # Retain authority.request's original deadline subtraction/cap, never
    # shorten to a smaller grant/project ceiling and call it accepted.
    if public is not None:
        need(not local and estimated_input+p.overhead_tokens<=public.input_upper and proof.context_tokens<=public.input_upper
             and public.total_upper>=public.input_upper+r.max_output and public.total_upper<=MAX_TOKEN_RESERVATION,"CONTEXT_LIMIT")
    seconds=min(s.deadline-s.now-1,240 if local else 180)
    need(seconds>=1 and seconds<=s.grant.seconds and seconds<=s.project_limit.seconds
         and seconds<=hard.deadline_seconds,"DEADLINE")
    need(proof.binding_sha256==_request_binding(proof.fingerprint,1,MAX_TOKEN_RESERVATION,seconds),"BINDING")
    bucket=hard.local if local else hard.cloud
    pb=hard.project_local if local else hard.project_cloud
    step=int(p.role=="director")
    need(bucket>=1 and pb>=1 and hard.steps>=step and hard.project_steps>=step
         and hard.grant_actions>=1 and hard.grant_calls>=1 and hard.grant_tokens>=MAX_TOKEN_RESERVATION
         and hard.project_actions>=1 and hard.project_calls>=1 and hard.project_tokens>=MAX_TOKEN_RESERVATION,
         "HARD_CAP")
    windows=[]
    if local:
        need(r.account_id is None and r.model is None and
             r.neurons_manual is None and r.neurons_input_rate is None and r.neurons_output_rate is None,"BINDING")
    else:
        provider=r.route_id.split(":",1)[0]
        acc=accounts.get(provider)
        need(acc is not None and ident(r.account_id) and r.account_id==acc.account_id
             and r.config_sha256==acc.config_sha256 and acc.binding_verified is True,"ACCOUNT_UNKNOWN")
        need(acc.entitlement=="FREE" and acc.entitlement_verified is True
             and r.zero_price is True,"FREE_UNKNOWN")
        _fresh(acc.as_of,s.now,acc.expires)
        shared=_window_set(acc.shared,s.now);account=_window_set(acc.account,s.now)
        model=_window_set(r.model,s.now)
        # Existing provider ledger is a shared/model conservative ceiling.
        # Independently complete account observations are separate limits,
        # not balances that may be pooled or added.
        need(bool(shared or model) and bool(shared or account or model),"QUOTA_UNKNOWN")
        if provider=="gemini":
            need(all(k in model for k in ("rpm","tpm","rpd")),"QUOTA_UNKNOWN")
            if r.route_id in ("gemini:gemini-4-hydrogen","gemini:gemini-3.8-flash"):
                need(sum(e.mission_id==s.mission_id and e.route==r.route_id and
                         e.reserved_calls for e in rows)<8,"HARD_CAP")
        if provider=="nvidia":
            need("rpm" in shared and "safety_rpd" in shared,"QUOTA_UNKNOWN")
            rpm=acc.shared.windows[0]
            need(rpm.used<30,"QUOTA_EXHAUSTED")
        need(any(k in (*shared,*model,*account) for k in ("rpd","monthly","neurons","safety_rpd")),"QUOTA_UNKNOWN")
        # Actual Gemini reserve uses estimated input; external reserve uses
        # input+max output. Advisory comparison is stricter (never lowers
        # either actual reservation or the full authority token charge).
        actual_provider=estimated_input if provider=="gemini" else estimated_input+r.max_output
        tokens=max(actual_provider,estimate,proof.context_tokens+r.max_output)
        neurons=None
        if provider=="cloudflare":
            need(integer(r.neurons_manual,1,10000) and integer(r.neurons_input_rate,1,10**9)
                and integer(r.neurons_output_rate,1,10**9) and "neurons" in shared,"QUOTA_UNKNOWN")
            n=6*(max(estimated_input,proof.context_tokens)*r.neurons_input_rate+r.max_output*r.neurons_output_rate)
            neurons=max(r.neurons_manual,(n+4999999)//5000000)
            need(acc.shared.windows[5].limit>=r.neurons_manual,"QUOTA_UNKNOWN")
        elif r.neurons_manual is not None:
            need(integer(r.neurons_manual,0,10000) and r.neurons_input_rate is None
                 and r.neurons_output_rate is None,"QUOTA_UNKNOWN")
            neurons=r.neurons_manual
        else:
            need(r.neurons_input_rate is None and r.neurons_output_rate is None,"QUOTA_UNKNOWN")
        for scope,limits in (("SHARED",shared),("MODEL",model),("ACCOUNT",account)):
            for metric,left in limits.items():
                windows.append((scope,metric,left))
                need(left>=_inc(metric,tokens,neurons),"QUOTA_EXHAUSTED")
    return estimate,seconds,tuple(windows)


@dataclass(frozen=True,slots=True)
class SelectedPublicAdvisory:
    scope:str
    project_id:str
    mission_id:str
    checkpoint_sha256:str
    grant_sha256:str
    inventory_sha256:str
    payload_sha256:str
    goal_sha256:str
    export_sha256:str
    source_sha256:str
    account_id:str
    config_sha256:str
    input_upper:int
    total_upper:int
    expires:int

def _selected_public(s,p,a):
    _shape(a,SelectedPublicAdvisory)
    need(a.scope=='SELECTED_SYNTHETIC_GEMINI_PUBLIC_V1'
         and (a.project_id,a.mission_id,a.checkpoint_sha256,a.grant_sha256,a.inventory_sha256,a.payload_sha256)==
             (s.project_id,s.mission_id,s.checkpoint_sha256,s.grant.grant_sha256,s.inventory_sha256,p.payload_sha256)
         and all(pin(v) for v in (a.goal_sha256,a.export_sha256,a.source_sha256,a.config_sha256))
         and ident(a.account_id) and s.now<a.expires and s.status=='running'
         and s.used==Counters(0,0,0,0) and not s.executions and len(s.missions)==1
         and p.role=='director' and p.step==p.ordinal==1 and not p.continuation and not p.resume_ack
         and s.director_route==p.requested_route=='gemini:gemini-4-hydrogen'
         and s.approved_routes==(s.director_route,) and s.grant.routes==(s.director_route,)
         and s.grant.cloud_data==('PUBLIC',) and s.grant.calls==1 and s.grant.tokens==32768
         and s.limits==MissionLimits(4,0,1,1,600) and len(s.routes)==len(s.accounts)==1
         and s.accounts[0].account_id==s.routes[0].account_id==a.account_id
         and s.accounts[0].config_sha256==s.routes[0].config_sha256==a.config_sha256
         and integer(a.input_upper,1,16000) and integer(a.total_upper,a.input_upper+s.routes[0].max_output,32768),"BINDING")

def evaluate(snapshot,proposal):
    """Original generic LOCAL-admission advisory, unchanged."""
    return _evaluate(snapshot,proposal,None)

def evaluate_selected_public(snapshot,proposal,approval):
    """Exact synthetic PUBLIC-only selected advisory; never an execution grant."""
    if type(approval) is not SelectedPublicAdvisory:return Decision("HOLD","BINDING",None,None,None,None,None,None,())
    return _evaluate(snapshot,proposal,approval)

def _evaluate(snapshot,proposal,public):
    refs=();hard=None;soft=None
    def hold(reason):
        return Decision("PARTIAL_HOLD" if refs else "HOLD",reason,None,None,None,None,soft,hard,refs)
    if type(snapshot) is not Snapshot:return hold("INVALID")
    if snapshot.stop is not False:return hold("STOP")
    try:
        _shape(snapshot,Snapshot);_shape(proposal,Proposal)
        need(len(_canonical(snapshot))+len(_canonical(proposal))<=MAX_METADATA,"LIMIT")
        s=snapshot;p=proposal
        _proposal(p);_proposal(s.approved_next);_snapshot(s,p)
        if public is not None:_selected_public(s,p,public)
        missions,rows,per=_inventory(s)
        work,refs=_evidence(s,rows)
        soft=max(0,s.soft_target-len(refs))
        hard=_residual(s,missions,per)
        for e in rows:
            if e.mission_id!=s.mission_id:continue
            for q in p.proofs:
                match=(e.action_id==p.action_id or e.execution_id==q.execution_id
                       or e.fingerprint==q.fingerprint
                       or (e.role=="delegate" and p.role=="delegate" and e.work_id==p.work_id and e.ordinal==p.ordinal)
                       or (e.role=="director" and p.role=="director" and e.step==p.step))
                if match:
                    exact=(e.action_id==p.action_id and e.execution_id==q.execution_id
                        and e.fingerprint==q.fingerprint and e.binding_sha256==q.binding_sha256
                        and e.payload_sha256==p.payload_sha256 and e.route==q.route_id
                        and e.step==p.step and e.role==p.role and e.work_id==p.work_id and e.ordinal==p.ordinal)
                    if e.state=="uncertain":return hold("UNCERTAIN")
                    return hold("DUPLICATE" if exact else "IDENTITY_DRIFT")
        need(not any(e.state=="uncertain" for e in rows),"UNCERTAIN")
        need(not any(e.state in ("reserved","started","cancel_requested") for e in rows),"INFLIGHT")
        for e in rows:
            if e.reserved_calls and e.state!="revoked":
                # Observed zero/missing is not proof of no cost; never refund.
                need(e.metrics_complete is True and e.observed_calls==1 and
                     e.observed_tokens is not None and e.observed_tokens>0,"USAGE_UNKNOWN")
        need(len(work)==len(refs),"RECEIPT")
        need(s.status=="running" or bool(refs),"RECEIPT")
        need(not any(e.mission_id==s.mission_id and e.work_id==s.work_id
                     and e.state in ("failed","cancelled","revoked") for e in rows),"RECEIPT")
        if p.role in ("delegate","director"):
            need(p.ordinal==len(refs)+1,"CONTINUATION")
            need(p.ordinal<=s.soft_target+2,"SOFT_LIMIT")
            need(p.continuation==(p.ordinal>s.soft_target),"CONTINUATION")
        else:
            need(bool(refs) and p.ordinal==len(refs),"RECEIPT")
            need(p.continuation is False,"CONTINUATION")
        if p.role=="director":
            need(p.step==s.used.steps+1,"CHECKPOINT")
        else:
            directors=[e for e in rows if e.mission_id==s.mission_id and e.role=="director"
                       and e.step==p.step and e.state=="succeeded" and e.route==s.director_route]
            need(len(directors)==1 and not any(e.mission_id==s.mission_id
                 and e.step==p.step and e.role!="director" for e in rows),"DIRECTOR_REQUIRED")
        accounts={}
        for a in s.accounts:
            need(a.provider in PROVIDERS and a.provider not in accounts
                 and ident(a.account_id) and pin(a.config_sha256),"ACCOUNT_UNKNOWN")
            accounts[a.provider]=a
        need(_unique([a.account_id for a in accounts.values()]),"ACCOUNT_UNKNOWN")
        # One approved account per provider; no switching after failure.
        requested=p.requested_route
        selected={}
        for q in p.proofs:selected[q.route_id]=q
        failures=[]
        for r in s.routes:
            if r.route_id not in selected:continue
            if requested!="auto" and r.route_id!=requested:continue
            if p.role=="director" and r.route_id!=s.director_route:continue
            try:
                estimate,seconds,windows=_route_cost(s,p,r,selected[r.route_id],accounts,hard,rows,public)
            except _Hold as exc:
                failures.append(exc.reason)
                # Explicit route never substituted. Auto may filter only
                # this fresh preview, not retry an attempted execution.
                if requested!="auto" or p.role=="director":break
                continue
            result_hard=HardRemaining(*[getattr(hard,f.name) for f in fields(HardRemaining)[:-1]],windows)
            return Decision("ADVISORY_CONTINUE","ADVISORY",r.route_id,1,estimate,seconds,soft,result_hard,refs)
        return hold(failures[0] if failures else "ROUTE_INELIGIBLE")
    except _Hold as exc:
        return hold(exc.reason)
