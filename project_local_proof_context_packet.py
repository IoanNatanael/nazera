"""Versioned proof-reuse advisory sidecar for the actual selected LOCAL context.

The original NZ657 packet is not altered. An independently approved exact
alias-only proof query on the dedicated disposable NZ662 fixture supplies
either a bounded REUSE_FACT or REVERIFY_SPECIFIC projection. The projection
never implies billing status, eligibility, operational authority, a model
call, live integration or permission to skip external policy checks.
Separate fixture owners serialize stores/STOP; no cross-store atomicity.
The explicitly approved HYBRID V2 sidecar binds the new NZ715 prompt bytes
without upgrading the frozen V1 proof/context policy or granting authority.
"""
from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
import hashlib
import json
import sqlite3

import memory_proof_store_fixture as proofs
import project_local_memory_context_packet as context
import project_goal_preflight as goal
import project_local_bundle_prompt as base
import project_memory_scope as pm
import project_skill_bundle as sb
import skill_registry as reg

VERSION='project_local_proof_context_packet_v1'
VERSION_HYBRID='project_local_proof_context_packet_v2_hybrid'
MAX_BYTES=context.MAX_BYTES
MAX_PROOF_RESERVE=1536
LABEL='UNTRUSTED FIXTURE PROOF-REUSE ADVISORY; NOT BILLING EVIDENCE OR AUTHORITY'
RECHECK_REASONS=frozenset(('MISSING_OR_INVALID_EVIDENCE','INSUFFICIENT_INDEPENDENT_EVIDENCE',
                         'EXPIRED_OR_FUTURE_PROOF','CONFLICT_OR_INVALIDATION','UNVERIFIED_PROOF'))


@dataclass(frozen=True,slots=True)
class ProofContextApproval:
    version:str
    approval_id:str
    context_issuer:context.MemoryContextAuthority=field(repr=False)
    context_approval:context.MemoryContextApproval=field(repr=False)
    proof_issuer:proofs.FixtureAuthority=field(repr=False)
    proof_approval:proofs.Approval=field(repr=False)
    connection:sqlite3.Connection=field(repr=False)
    account_alias:str
    project_alias:str
    proposition_alias:str
    query_sha256:str
    now:int
    enabled:bool
    stop:bool
    proof_reserve:int
    expected_packet_sha256:str


@dataclass(frozen=True,slots=True)
class HybridProofContextApproval(ProofContextApproval):
    """Independent consent for exact hybrid context and proof bytes only."""


class ProofContextAuthority(ABC):
    @abstractmethod
    def approved_context(self)->ProofContextApproval: ...

    @abstractmethod
    def observe_context(self)->ProofContextApproval: ...

    @abstractmethod
    def claim_turn(self,approval:ProofContextApproval)->bool: ...


@dataclass(frozen=True,slots=True)
class ProofAdvisory:
    label:str
    account_alias:str
    project_alias:str
    proposition_alias:str
    state:str
    reason:str
    independent_count:int
    evidence:tuple
    operational_authority:bool=False
    billing_inference:bool=False


@dataclass(frozen=True,slots=True)
class ProofContextPacket:
    version:str
    context:context.MemoryContextPacket=field(repr=False)
    proof_advisory:ProofAdvisory
    packet_sha256:str
    proof_added_bytes:int
    proof_reserve:int
    total_context_bytes:int
    status:str='SYNTHETIC_LOCAL_DATA_ONLY'
    route:str='local'
    data_class:str='LOCAL'
    operational_authority:bool=False
    billing_inference:bool=False
    cloud_export:bool=False
    actual_token_count:str='UNKNOWN'
    admission:str='NOT_AUTHORIZED'


@dataclass(frozen=True,slots=True)
class HybridProofContextPacket(ProofContextPacket):
    """Distinct non-operational packet; frozen V1 consumers refuse it."""


@dataclass(frozen=True,slots=True)
class Hold:
    status:str='HOLD'
    operational_authority:bool=False
    billing_inference:bool=False


HOLD=Hold()


def _need(x):
    if not x:raise ValueError('HOLD')


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _wire(original,advisory,*,hybrid=False):
    # Canonical combined accounting form only; the original APPROVED packet
    # remains immutable and retains its own original SHA, not relabelled.
    return json.dumps({'version':VERSION_HYBRID if hybrid else VERSION,'context':json.loads(original),
                     'proof_advisory':asdict(advisory)},ensure_ascii=True,sort_keys=True,
                      separators=(',',':'),allow_nan=False).encode('ascii')


def _shape(a,selection,query,mode,*,hybrid=False):
    approval_type,version,ctx_type = ((HybridProofContextApproval,VERSION_HYBRID,context.HybridMemoryContextApproval)
                                      if hybrid else (ProofContextApproval,VERSION,context.MemoryContextApproval))
    _need(type(a) is approval_type and type(a.version) is str and a.version==version
          and sb._id(a.approval_id) and isinstance(a.context_issuer,context.MemoryContextAuthority)
          and type(a.context_approval) is ctx_type
          and isinstance(a.proof_issuer,proofs.FixtureAuthority) and type(a.proof_approval) is proofs.Approval
          and type(a.connection) is sqlite3.Connection and a.proof_approval.connection is a.connection
          and all(proofs._alias(x) for x in (a.account_alias,a.project_alias,a.proposition_alias))
          and type(query) is str and 0<len(query)<=context.lexical.MAX_BYTES
          and reg.hexid(a.query_sha256,64) and _sha(query.encode('utf-8','strict'))==a.query_sha256
          and proofs._time(a.now) and a.enabled is True and a.stop is False
          and type(a.proof_reserve) is int and 1<=a.proof_reserve<=MAX_PROOF_RESERVE
          and reg.hexid(a.expected_packet_sha256,64))
    ctx=a.context_approval
    context._shape(ctx,selection,query,mode,hybrid=hybrid)
    if hybrid:
        b=ctx.base_approval
        _need(a.approval_id not in (b.approval_id,ctx.lexical_approval.approval_id,ctx.semantic_approval.approval_id,
                                     b.bundle_approval.approval_id,b.permit.approval_id))
    sel=goal._selection(selection)
    scope=(a.account_alias,a.project_alias,a.proposition_alias)
    _need(a.project_alias==sel.project_id and a.connection is not ctx.connection
          and ctx.base_approval.query_sha256==a.query_sha256 and ctx.lexical_approval.now==a.now
          and a.approval_id not in (ctx.approval_id,ctx.turn_id,a.proof_approval.approval_id))
    args=(a.connection,scope,'REUSE',None,a.now,a.enabled,a.stop)
    proofs._shape(a.proof_approval,*args)
    bounds=ctx.base_approval.bounds
    _need(bounds.occupied+bounds.objective+bounds.memory+bounds.skills+bounds.framing
          +bounds.generation+ctx.factual_reserve+a.proof_reserve<=bounds.window)
    return args


def _current(issuer,a,selection,query,mode,*,hybrid=False):
    args=_shape(a,selection,query,mode,hybrid=hybrid)
    ctx=a.context_approval
    owner=ctx.base_approval.goal_binding.owner
    _need(isinstance(issuer,ProofContextAuthority)
          and len({id(x) for x in (issuer,a.context_issuer,a.proof_issuer,ctx.base_issuer,
                                  ctx.lexical_issuer,ctx.semantic_issuer,owner,
                                  ctx.base_approval.bundle_authority)})==8
          and issuer.approved_context() is a)
    observed=issuer.observe_context()
    _need(type(observed) is type(a) and observed is not a and observed==a
          and all(getattr(observed,k) is getattr(a,k) for k in (
                   'context_issuer','context_approval','proof_issuer','proof_approval','connection'))
          and issuer.approved_context() is a)
    store,profile,boundary=context._current(a.context_issuer,ctx,selection,query,mode,hybrid=hybrid)
    proofs._current(a.proof_issuer,a.proof_approval,*args)
    _need(issuer.approved_context() is a and not pm.authority._STOP.is_set())
    return store,profile,boundary


def _same(fresh,store,profile,boundary):
    _need(fresh[0] is store and fresh[1]==profile and fresh[2] is boundary)


def _proof_snapshot(a):
    proofs._schema(a.connection,False)
    scope=(a.account_alias,a.project_alias,a.proposition_alias)
    count=proofs._count(a.connection)
    records=proofs._selected(a.connection,scope)
    return count,records,proofs._decide(records,scope,a.now)


def _projection(a,p):
    _need(type(p) is proofs.ReuseProjection and p.operational_authority is False
          and p.billing_inference is False and type(p.independent_count) is int
          and type(p.evidence) is tuple)
    if p.state=='REUSE_FACT':
        _need(p.reason=='EXACT_VERIFIED_PROOFS' and 2<=p.independent_count<=proofs.MAX_EVENTS
              and len(p.evidence)==2)
        _need(all(type(e) is proofs.EvidenceMetadata and proofs._alias(e.evidence_id)
                  and proofs._alias(e.source) and proofs._time(e.checked) and proofs._time(e.expiry)
                  and e.checked<=a.now<e.expiry and e.provenance==proofs.VERIFIED for e in p.evidence)
              and len({e.evidence_id for e in p.evidence})==2 and len({e.source for e in p.evidence})==2)
    else:
        _need(p.state=='REVERIFY_SPECIFIC' and p.reason in RECHECK_REASONS
              and p.independent_count==0 and p.evidence==())
    return ProofAdvisory(LABEL,a.account_alias,a.project_alias,a.proposition_alias,
                         p.state,p.reason,p.independent_count,p.evidence)


def _context_fence(a,selection,query,store,profile,boundary,original,first=None,*,hybrid=False):
    ctx=a.context_approval
    b=ctx.base_approval
    data=json.loads(original.prompt)
    _need(pm._boundary_bound(boundary)
          and set(pm._project_check(store,b.permit))==set(ctx.lexical_approval.registered_projects)
          and goal._read(store,selection)==data['objective'])
    factual=context._factual_snapshot(ctx,query)
    scope='project:'+selection.project_id
    merged=(context._merge_hybrid(factual[2],factual[3],scope,query) if hybrid
            else context._merge(factual[2],factual[3],scope))
    _need(merged==data['factual_memory']
          and (first is None or factual==first))
    _need(pm._file_pin(pm._memory_path(profile,b.permit.identity),b.permit.identity)==b.permit.memory_file_sha256
          and pm._hash(pm.host._anchor_bytes(store._lease.db))==b.permit.project_anchor_sha256
          and not pm.authority._STOP.is_set() and not store._lease.integrity.metadata_stop_observed()
          and not pm.stop_signal.requested(profile/'workspace'))
    return factual


def compose(issuer,approval,selection,query,query_vector,k,raw_catalog,cards,budget,*,mode='P'):
    """Frozen V1 exact context and proof decision."""
    return _compose(issuer,approval,selection,query,query_vector,k,raw_catalog,cards,budget,mode=mode,hybrid=False)


def compose_hybrid(issuer,approval,selection,query,query_vector,k,raw_catalog,cards,budget,*,mode='P'):
    """Explicit HYBRID V2 exact context and proof decision, or HOLD."""
    return _compose(issuer,approval,selection,query,query_vector,k,raw_catalog,cards,budget,mode=mode,hybrid=True)


def _compose(issuer,approval,selection,query,query_vector,k,raw_catalog,cards,budget,*,mode,hybrid):
    try:
        a=approval
        _shape(a,selection,query,mode,hybrid=hybrid)
        b=a.context_approval.base_approval
        base._input_pins(b,selection,query,query_vector,k,raw_catalog,cards,budget,mode,v2=True)
        store,profile,boundary=_current(issuer,a,selection,query,mode,hybrid=hybrid)
        _need(issuer.claim_turn(a) is True)
        _same(_current(issuer,a,selection,query,mode,hybrid=hybrid),store,profile,boundary)
        compose_context=context.compose_hybrid if hybrid else context.compose
        version=VERSION_HYBRID if hybrid else VERSION
        ctx_version=context.VERSION_HYBRID if hybrid else context.VERSION
        packet_type=HybridProofContextPacket if hybrid else ProofContextPacket
        packet=compose_context(a.context_issuer,a.context_approval,selection,query,query_vector,k,
                               raw_catalog,cards,budget,mode=mode)
        _need(type(packet) is context.MemoryContextPacket and packet.version==ctx_version
              and packet.status=='SYNTHETIC_LOCAL_DATA_ONLY' and packet.route=='local'
              and packet.data_class=='LOCAL' and packet.cloud_export is False
              and packet.operational_authority is False and packet.admission=='NOT_AUTHORIZED'
              and packet.bounds==b.bounds
              and packet.prompt_sha256==a.context_approval.expected_prompt_sha256==_sha(packet.prompt.encode('ascii')))
        _same(_current(issuer,a,selection,query,mode,hybrid=hybrid),store,profile,boundary)
        decision=proofs.reuse(a.proof_issuer,a.proof_approval,a.connection,
                             account=a.account_alias,project=a.project_alias,
                             proposition=a.proposition_alias,now=a.now,enabled=True,stop=False)
        advisory=_projection(a,decision)
        proof_before=_proof_snapshot(a)
        _need(proof_before[2]==decision)
        factual_before=_context_fence(a,selection,query,store,profile,boundary,packet,hybrid=hybrid)
        raw=_wire(packet.prompt,advisory,hybrid=hybrid)
        extra=len(raw)-len(packet.prompt.encode('ascii'))
        digest=_sha(raw)
        _need(0<extra<=a.proof_reserve and len(raw)<=MAX_BYTES and digest==a.expected_packet_sha256)
        pm._guard_record({'version':version,'proof_advisory':asdict(advisory)},boundary)
        _same(_current(issuer,a,selection,query,mode,hybrid=hybrid),store,profile,boundary)
        # Revalidate mutable inputs and real stores after last authority
        # callback, not just cached decision/digest or observer assertions.
        base._input_pins(b,selection,query,query_vector,k,raw_catalog,cards,budget,mode,v2=True)
        _context_fence(a,selection,query,store,profile,boundary,packet,factual_before,hybrid=hybrid)
        _need(_proof_snapshot(a)==proof_before and not pm.authority._STOP.is_set()
              and _wire(packet.prompt,advisory,hybrid=hybrid)==raw)
        return packet_type(version,packet,advisory,digest,extra,a.proof_reserve,len(raw))
    except Exception:
        return HOLD
