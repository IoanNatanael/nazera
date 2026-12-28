"""NZ464 detached P-only synthetic context. Never a prompt or authority.

The cooperating providers independently pin immutable approval and fixture
ownership. No real authentication, tokenizer, runtime hook or cross-store
atomicity is established. No path, model, grant, cache or fallback here.
"""
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, fields
import hashlib
import json
import math
import re

import project_memory_scope as pm
import skill_registry as reg

VERSION="project_context_packet_v1"
RAW_CATALOG_SHA256="5bb4e35ed1c67c801f44d8a01c50f28c12f948f1fe5a5cb8039894fb83d49984"
CATALOG_SHA256="d56f106a6e734fc66ff757c5a36bf66b0ae78b41f65965bb7157a4c0b686cab6"
MAX_PACKET=16384
MAX_HITS=5


@dataclass(frozen=True,slots=True)
class ContextApproval:
    version:str
    approval_id:str
    mode:str
    continuation_enabled:bool
    memory_permit_sha256:str
    query_sha256:str
    vector_sha256:str
    k:int
    raw_catalog_sha256:str
    catalog_sha256:str
    skill_id:str
    skill_manifest_sha256:str
    skill_content_sha256:str
    host_sha256:str
    request_sha256:str
    review_sha256:str
    budget_sha256:str
    memory_token_upper_bound:int
    context_window:int


class ContextFixtureAuthority(ABC):
    """Trusted, separately issued synthetic context approval; not a grant."""
    @abstractmethod
    def approved_context(self)->ContextApproval: ...
    @abstractmethod
    def memory_owner(self)->pm.ProjectMemoryFixtureOwner: ...


@dataclass(frozen=True,slots=True)
class MemoryData:
    id:str
    source:str
    content_sha256:str
    text:str


@dataclass(frozen=True,slots=True)
class MemorySection:
    kind:str
    scope:str
    hits:tuple[MemoryData,...]


@dataclass(frozen=True,slots=True)
class SkillSection:
    kind:str
    skill_id:str
    manifest_sha256:str
    content_sha256:str
    text:str


@dataclass(frozen=True,slots=True)
class ContextPacket:
    version:str
    status:str
    operational_authority:bool
    operational_status:str
    actual_token_count:str
    memory_token_upper_bound:int
    skill_token_upper_bound:int
    context_window:int
    occupied:int
    generation_reserve:int
    framing_reserve:int
    memory:MemorySection
    skill:SkillSection


@dataclass(frozen=True,slots=True)
class ContextHold:
    status:str="HOLD"
    operational_authority:bool=False
    actual_token_count:str="UNKNOWN"


class _Denied(Exception):
    pass


def _need(condition):
    if not condition:raise _Denied()


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _digest(obj):
    return _sha(reg.canonical(obj))


def _current(provider,owner,approval):
    _need(isinstance(provider,ContextFixtureAuthority) and type(approval) is ContextApproval
          and pm.authority.RESTRICTED_SESSION is True
          and pm.authority.restricted_policy.OFFLINE_DEMO is False
          and not pm.authority._STOP.is_set())
    current=provider.approved_context()
    _approval_shape(current)
    _need(current==approval
          and provider.memory_owner() is owner and not pm.authority._STOP.is_set())


def _approval_shape(a):
    _need(type(a) is ContextApproval and type(a.version) is str and a.version==VERSION
          and reg.hexid(a.approval_id,32) and type(a.mode) is str and a.mode=="P_FIXTURE_ONLY"
          and a.continuation_enabled is False and reg.uint(a.k,1,MAX_HITS)
          and reg.member(a.skill_id,reg.TOPICS)
          and reg.uint(a.memory_token_upper_bound,1,reg.MAX_WINDOW)
          and reg.uint(a.context_window,1,reg.MAX_WINDOW))
    for f in fields(a):
        if f.name.endswith("_sha256"):_need(reg.hexid(getattr(a,f.name),64))
    _need(a.raw_catalog_sha256==RAW_CATALOG_SHA256 and a.catalog_sha256==CATALOG_SHA256)


def _inputs(approval,permit,query,vector,k,raw,review,host,request,budget):
    """Validate all exact inputs without selecting or reading project content."""
    _approval_shape(approval)
    _need(type(permit) is pm.ProjectMemoryPermit and pm._hex(permit.project_id,32)
          and pm._hex(permit.conversation_id,32) and type(k) is int and k==approval.k)
    pm._validate_permit(permit,query,vector,k)
    _need(_digest(asdict(permit))==approval.memory_permit_sha256
          and _sha(query.encode("utf-8"))==approval.query_sha256
          and _digest(vector)==approval.vector_sha256
          and type(raw) is bytes and 1<=len(raw)<=reg.MAX_CATALOG
          and _sha(raw)==RAW_CATALOG_SHA256)
    reg._host(host)
    available=reg._budget(budget)
    _need(host["scope_id"]==permit.conversation_id and host["route"]=="local"
          and host["data_class"]=="LOCAL"
          and budget["window"]==approval.context_window)
    _need(reg.exact(request,reg.REQUEST_KEYS)
          and all(reg.literal(request[key],host[key]) for key in reg.TUPLE)
          and type(request["skill_id"]) is str and 1<=len(request["skill_id"])<=64
          and (request["skill_id"]=="AUTO" or re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*",request["skill_id"]) is not None))
    digest,cards=reg._catalog(raw)
    _need(digest==approval.catalog_sha256)
    manifest,card_pin,skill_text=cards[approval.skill_id]
    _need(card_pin==approval.skill_manifest_sha256
          and manifest["content_sha256"]==approval.skill_content_sha256)
    reg._review(review,approval.skill_id,digest,card_pin,host,budget)
    _need(len({approval.approval_id,host["witness_id"],budget["witness_id"],
               review["review_ref"],review["license_ref"]})==5)
    pins=(("host_sha256",host),("request_sha256",request),
          ("review_sha256",review),("budget_sha256",budget))
    _need(all(_digest(value)==getattr(approval,name) for name,value in pins))
    upper=review["token_upper_bound"]
    _need(upper<=manifest["context_cap"] and approval.memory_token_upper_bound+upper<=available)
    return manifest,skill_text,available


def _skill_result(result,approval,manifest,text,review,host,available):
    """Exact selected shape/flags/pins/content; no arbitrary successful text."""
    effective={k:sorted(set(manifest[reg.REQUESTED[k]]) & set(host["grant"][k])
                        & set(host["policy"][k])) for k in reg.DIMENSIONS}
    _need(all(host[key] in effective[dim] for key,dim in reg.TUPLE.items())
          and manifest["scope"]==host["scope"] and host["topic"] in manifest["topics"])
    expected={"status":"SELECTED_SYNTHETIC_DATA_ONLY","reason":"all_synthetic_checks",
        "actual_token_count":"UNKNOWN","runtime_eligibility":"NOT_VERIFIED",
        "operational_status":"HOLD","authority":"NOT_ESTABLISHED","admission":"NOT_AUTHORIZED",
        "scripts":"NOT_AUTHORIZED","learning":"OFF","decision2":"OFF",
        "catalog_sha256":approval.catalog_sha256,
        "selection":{"skill_id":approval.skill_id,"manifest_sha256":approval.skill_manifest_sha256,
            "content_sha256":approval.skill_content_sha256,"content_bytes":manifest["content_bytes"],
            "review_ref_seen":review["review_ref"],"supplied_token_upper_bound":review["token_upper_bound"],
            "synthetic_available_slots":available,"illustrative_restrictions":effective,
            "task_tuple":{key:host[key] for key in reg.TUPLE},
            "content":{"type":"DATA_INSTRUCTION_CANDIDATE","text":text}}}
    # Canonical equality distinguishes bool and int, missing/extra fields.
    _need(type(result) is dict and reg.canonical(result)==reg.canonical(expected))
    return SkillSection("SKILL_DATA_CANDIDATE",approval.skill_id,
                        approval.skill_manifest_sha256,approval.skill_content_sha256,text)


def _memory_result(hits,permit,k):
    _need(type(hits) is tuple and len(hits)==min(k,len(permit.inventory))<=MAX_HITS)
    approved={e.id:e for e in permit.inventory}
    seen=set();rows=[];order=[];total=0
    for hit in hits:
        _need(type(hit) is pm.MemoryHit and pm._hex(hit.id,64) and pm._hex(hit.source,32)
              and type(hit.space) is str and hit.space==pm.SPACE and type(hit.score) is float
              and math.isfinite(hit.score) and -1.000000001<=hit.score<=1.000000001
              and hit.id not in seen and hit.id in approved)
        entry=approved[hit.id]
        raw=pm._text(hit.text,pm.MAX_TEXT)
        _need(entry.project_id==permit.project_id and hit.source==entry.source_id
              and len(raw)==entry.content_bytes and _sha(raw)==entry.content_sha256)
        seen.add(hit.id);total+=len(raw);order.append((-hit.score,hit.id))
        rows.append(MemoryData(hit.id,hit.source,entry.content_sha256,hit.text))
    _need(order==sorted(order) and total<=pm.MAX_CONTEXT)
    return MemorySection("MEMORY_DATA_UNTRUSTED","PROJECT_SCOPED_NOT_CONVERSATION_ONLY",tuple(rows))


def _final(provider,owner,approval,permit,store,profile,boundary):
    # Same existing scoped protected read, including ownership, current root,
    # ledger+metadata pair and positive read exit. No second semantic search.
    pm._check_owner(owner,permit,store)
    pm._project_check(store,permit)
    pm._check_owner(owner,permit,store)
    _need(owner.export_boundary() is boundary and pm._boundary_bound(boundary))
    pm._check_owner(owner,permit,store)
    _current(provider,owner,approval)
    path=pm._memory_path(profile,permit.identity)
    _need(pm._file_pin(path,permit.identity)==permit.memory_file_sha256)
    _need(pm._hash(pm.host._anchor_bytes(store._lease.db))==permit.project_anchor_sha256)
    _need(not pm.authority._STOP.is_set()
          and not store._lease.integrity.metadata_stop_observed()
          and not pm.stop_signal.requested(profile/"workspace"))


def compose(provider,owner,approval,permit,query,query_vector,k,raw_catalog,review,host,request,budget):
    """One exact search and one exact selected skill on success, otherwise HOLD.

    Explicit approved single skill only; missing/denied/NO_MATCH is not a
    memory-only fallback. All data stays detached and synthetic.
    """
    try:
        _approval_shape(approval)
        _current(provider,owner,approval)
        _need(type(permit) is pm.ProjectMemoryPermit)
        # Actual fixture owner and shared STOP; no ambient lookup.
        store,profile,_=pm._check_owner(owner,permit)
        boundary=owner.export_boundary()
        _need(pm._boundary_bound(boundary))
        manifest,text,available=_inputs(approval,permit,query,query_vector,k,
                                        raw_catalog,review,host,request,budget)
        # Exact detached copies for the single original selector.
        r,h,q,b=(json.loads(reg.canonical(value)) for value in (review,host,request,budget))
        _need(all(_digest(value)==getattr(approval,name) for name,value in
                  (("review_sha256",r),("host_sha256",h),("request_sha256",q),("budget_sha256",b))))
        selected=reg.select(raw_catalog,r,h,q,b)
        _need(all(_digest(value)==getattr(approval,name) for name,value in
                  (("review_sha256",r),("host_sha256",h),("request_sha256",q),("budget_sha256",b))))
        skill=_skill_result(selected,approval,manifest,text,r,h,available)
        _current(provider,owner,approval)
        _need(all(_digest(value)==getattr(approval,name) for name,value in
                  (("review_sha256",review),("host_sha256",host),
                   ("request_sha256",request),("budget_sha256",budget))))
        pm._check_owner(owner,permit,store)
        _need(_sha(query.encode("utf-8"))==approval.query_sha256 and
              _digest(query_vector)==approval.vector_sha256 and
              _digest(asdict(permit))==approval.memory_permit_sha256)
        # Original exact search, including protected conversation ownership
        # and root check in the same read transaction, once only.
        hits=pm.project_memory_search(owner,permit,query,query_vector,k)
        memory=_memory_result(hits,permit,k)
        packet=ContextPacket(VERSION,"SYNTHETIC_DATA_ONLY",False,"HOLD","UNKNOWN",
            approval.memory_token_upper_bound,r["token_upper_bound"],b["window"],
            b["occupied"],b["generation_reserve"],b["framing_reserve"],memory,skill)
        payload=asdict(packet)
        _need(len(reg.canonical(payload))<=MAX_PACKET and
              len(json.dumps(payload,ensure_ascii=False,allow_nan=False).encode("utf-8"))<=MAX_PACKET)
        _final(provider,owner,approval,permit,store,profile,boundary)
        pm._guard_record(payload,boundary)
        # Revalidate exact external approval and mutable arguments after the
        # export boundary, then final owner/root/byte/anchor/STOP readback.
        _current(provider,owner,approval)
        _inputs(approval,permit,query,query_vector,k,raw_catalog,review,host,request,budget)
        _current(provider,owner,approval)
        _final(provider,owner,approval,permit,store,profile,boundary)
        return packet
    except Exception:
        return ContextHold()
