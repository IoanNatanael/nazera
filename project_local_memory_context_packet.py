"""Versioned selected LOCAL Director advisory packet; never a model call.

Compose the actual protected V2 local bundle and two independently approved
factual paths: existing lexical/pending V2 preview and NZ655 semantic query.
Their fixture stores are separately owned and cooperative/exclusive; no
cross-store atomicity, real model inference, runtime eligibility, or authority.
Original bundle, factual reader, schema and production routes are unchanged.
The default combined V1 stays lexical-first; the explicit HYBRID V2 approval
reserves one already relevant semantic-only seat and prioritizes relevant pins
in the rest. Its policy is part of the exact approved prompt bytes, not a
model-selected option. Existing proof/request/turn consumers require V1; a
separately approved versioned downstream contract would be needed.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import hashlib
import json
import sqlite3

import factual_preview_v2_fixture as lexical
import factual_semantic_query_fixture as semantic
from factual_record_codec import FactualRecord, encode
import project_goal_preflight as goal
import project_local_bundle_prompt as base
import project_memory_scope as pm
import project_skill_bundle as sb
import skill_registry as reg

VERSION = 'project_local_memory_context_packet_v1'
VERSION_HYBRID = 'project_local_memory_context_packet_v2_hybrid'
HYBRID_POLICY = 'strongest_nonlexical_reserve_one_relevant_pin_priority_v1'
MAX_BYTES = base.MAX_BYTES
MAX_FACTUAL_RESERVE = 3072


@dataclass(frozen=True, slots=True)
class MemoryContextApproval:
    version: str
    approval_id: str
    turn_id: str
    base_issuer: base.PreviewAuthorityV2 = field(repr=False)
    base_approval: base.PreviewApprovalV2 = field(repr=False)
    lexical_issuer: lexical.PreviewV2FixtureAuthority = field(repr=False)
    lexical_approval: lexical.PreviewV2Approval = field(repr=False)
    semantic_issuer: semantic.SemanticFixtureAuthority = field(repr=False)
    semantic_approval: semantic.SemanticApproval = field(repr=False)
    connection: sqlite3.Connection = field(repr=False)
    factual_reserve: int
    expected_prompt_sha256: str


@dataclass(frozen=True, slots=True)
class HybridMemoryContextApproval(MemoryContextApproval):
    """Explicit alternative selection policy; never an implicit V1 upgrade."""


class MemoryContextAuthority(ABC):
    """Independent cooperating fixture owner; one combined approval per turn."""

    @abstractmethod
    def approved_context(self) -> MemoryContextApproval: ...

    @abstractmethod
    def observe_context(self) -> MemoryContextApproval: ...

    @abstractmethod
    def claim_turn(self, approval: MemoryContextApproval) -> bool: ...


@dataclass(frozen=True, slots=True)
class MemoryContextHold:
    status: str = 'HOLD'
    operational_authority: bool = False
    actual_token_count: str = 'UNKNOWN'


HOLD = MemoryContextHold()


@dataclass(frozen=True, slots=True)
class MemoryContextPacket:
    version: str
    prompt: str
    prompt_sha256: str
    base_prompt_sha256: str
    factual_reserve: int
    factual_added_bytes: int
    bounds: base.Bounds
    status: str = 'SYNTHETIC_LOCAL_DATA_ONLY'
    route: str = 'local'
    data_class: str = 'LOCAL'
    cloud_export: bool = False
    operational_authority: bool = False
    operational_status: str = 'HOLD'
    actual_token_count: str = 'UNKNOWN'
    runtime_eligibility: str = 'NOT_VERIFIED'
    admission: str = 'NOT_AUTHORIZED'


def _need(condition):
    if not condition:
        raise ValueError('HOLD')


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _json(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True,
                      separators=(',', ':'), allow_nan=False)


def _shape(a, selection, query, mode, *, hybrid=False):
    expected_type,version = (HybridMemoryContextApproval,VERSION_HYBRID) if hybrid else (MemoryContextApproval,VERSION)
    _need(type(a) is expected_type and type(a.version) is str and a.version == version
          and sb._id(a.approval_id) and sb._id(a.turn_id)
          and reg.hexid(a.expected_prompt_sha256, 64)
          and type(a.connection) is sqlite3.Connection
          and type(a.factual_reserve) is int and 1 <= a.factual_reserve <= MAX_FACTUAL_RESERVE
          and type(a.base_approval) is base.PreviewApprovalV2
          and isinstance(a.base_issuer, base.PreviewAuthorityV2)
          and type(a.lexical_approval) is lexical.PreviewV2Approval
          and isinstance(a.lexical_issuer, lexical.PreviewV2FixtureAuthority)
          and type(a.semantic_approval) is semantic.SemanticApproval
          and isinstance(a.semantic_issuer, semantic.SemanticFixtureAuthority)
          and type(query) is str and 0 < len(query) <= lexical.MAX_BYTES)
    raw = query.encode('utf-8','strict')
    _need(len(raw) <= lexical.MAX_BYTES)
    b, l, s = a.base_approval, a.lexical_approval, a.semantic_approval
    base._pointer_shape(b, selection, mode, v2=True)
    sel = goal._selection(selection)
    scope = 'project:'+sel.project_id
    digest = _sha(raw)
    _need(b.query_sha256 == digest == l.query_sha256 == s.query_sha256
          and l.scope == scope == s.scope and l.turn_id == a.turn_id == s.turn_id
          and l.connection is a.connection and s.connection is a.connection
          and l.registered_projects == s.registered_projects
          and type(l.now) is int and l.now == s.now
          and len({a.approval_id,a.turn_id,b.approval_id,l.approval_id,s.approval_id,
                   b.bundle_approval.approval_id,b.permit.approval_id}) == 7)
    args = (a.connection, scope, a.turn_id, digest, l.now, True, False)
    lexical._shape(l,*args)
    semantic._shape(s,*args)
    bounds = b.bounds
    _need(all(type(getattr(bounds,k)) is int for k in ('window','occupied','objective','memory','skills','framing','generation'))
          and bounds.occupied+bounds.objective+bounds.memory+bounds.skills+bounds.framing
          +bounds.generation+a.factual_reserve <= bounds.window)
    return args


def _current(issuer,a,selection,query,mode,*,hybrid=False):
    args = _shape(a,selection,query,mode,hybrid=hybrid)
    b = a.base_approval
    owner = b.goal_binding.owner
    _need(isinstance(issuer,MemoryContextAuthority)
          and len({id(x) for x in (issuer,a.base_issuer,a.lexical_issuer,a.semantic_issuer,
                                  owner,b.bundle_authority)}) == 6
          and issuer.approved_context() is a)
    o = issuer.observe_context()
    _need(type(o) is type(a) and o is not a and o == a
          and all(getattr(o,k) is getattr(a,k) for k in (
              'base_issuer','base_approval','lexical_issuer','lexical_approval',
              'semantic_issuer','semantic_approval','connection'))
          and issuer.approved_context() is a)
    _need(a.base_issuer.approved_preview_v2() is b)
    current = a.base_issuer.observe_preview_v2()
    _need(type(current) is base.PreviewApprovalV2 and current is not b and current == b
          and all(getattr(current,k) is getattr(b,k) for k in (
              'goal_binding','permit','bundle_authority','bundle_approval','bounds','projection'))
          and a.base_issuer.approved_preview_v2() is b)
    _need(b.bundle_authority.approved_bundle() is b.bundle_approval)
    observed = b.bundle_authority.observe_bundle()
    _need(observed is not b.bundle_approval and sb._approval(observed) == sb._approval(b.bundle_approval)
          and b.bundle_authority.approved_bundle() is b.bundle_approval)
    lexical._current(a.lexical_issuer,a.lexical_approval,*args)
    semantic._current(a.semantic_issuer,a.semantic_approval,*args)
    base._ordinary(b)
    store = goal._current(b.goal_binding,selection,mode)
    actual, profile, _ = pm._check_owner(owner,b.permit,store)
    _need(actual is store and issuer.approved_context() is a)
    boundary = owner.export_boundary()
    _need(pm._boundary_bound(boundary) and issuer.approved_context() is a
          and a.base_issuer.approved_preview_v2() is b
          and b.bundle_authority.approved_bundle() is b.bundle_approval
          and owner.approved_goal() is b.goal_binding.approval
          and owner.approved_permit() is b.permit
          and a.lexical_issuer.approved_preview() is a.lexical_approval
          and a.semantic_issuer.approved_search() is a.semantic_approval)
    return store,profile,boundary


def _same_current(current,store,profile,boundary):
    _need(current[0] is store and current[1] == profile and current[2] is boundary)


def _factual_snapshot(a,query):
    # Reuse actual established selected readers, never unscoped SQL.
    l = lexical._read(a.connection,a.lexical_approval,query)
    s = semantic._read(a.connection,a.semantic_approval)
    _need(l[0] == s[0])
    raw = lexical._section(l[1].records,lexical._rank_pending(l[2].records,lexical._tokens(query)))
    hits = semantic._rank(s[1],a.semantic_approval)
    _need(_sha(raw) == a.lexical_approval.section_sha256)
    return l,s,raw,hits


def _project(record,match):
    # The source record scope is checked before projection, never put in the
    # local prompt. Exact source reference/revision/digest survive projection.
    return {'source_ref':record.source_message_id,'revision':record.revision,
            'record_sha256':_sha(encode(record)),'value':record.value,'kind':record.kind,
            'importance':record.importance,'provenance':record.provenance,
            'timestamp':record.timestamp,'expiry':record.expiry,'match':match}


def _merge_candidates(raw,hits,scope):
    data = json.loads(raw)
    _need(set(data) == {'accepted','pending'}
          and data['accepted']['kind'] == lexical.ACCEPTED_LABEL
          and data['pending']['kind'] == lexical.PENDING_LABEL)
    accepted = tuple(FactualRecord(**r) for r in data['accepted']['records'])
    pending = tuple(FactualRecord(**r) for r in data['pending']['records'])
    _need(len(accepted) <= lexical.MAX_ACCEPTED and len(pending) <= lexical.MAX_PENDING
          and all(r.scope == scope and r.provenance == 'USER_REPORTED' for r in accepted)
          and all(r.scope == scope and r.provenance == 'INFERRED_CANDIDATE' for r in pending)
          and type(hits) is tuple and len(hits) <= semantic.MAX_HITS)
    ordered = {r.source_message_id:(r,'lexical') for r in accepted}
    for hit in hits:
        _need(type(hit) is semantic.SemanticHit and hit.record.scope == scope
              and hit.record.provenance == 'USER_REPORTED' and type(hit.cosine) is float
              and semantic.MIN_COSINE <= hit.cosine <= 1.0)
        r = hit.record
        if r.source_message_id in ordered:
            _need(ordered[r.source_message_id][0] == r)
            ordered[r.source_message_id] = (r,'lexical_and_semantic')
        else:
            ordered[r.source_message_id] = (r,'semantic')
    return tuple(ordered.values()),pending


def _merge(raw,hits,scope):
    ordered,pending = _merge_candidates(raw,hits,scope)
    rows = ordered[:lexical.MAX_ACCEPTED]
    return {'accepted':{'kind':lexical.ACCEPTED_LABEL,'records':[_project(r,m) for r,m in rows]},
            'pending':{'kind':lexical.PENDING_LABEL,'records':[_project(r,'lexical') for r in pending]}}


def _merge_hybrid(raw,hits,scope,query):
    """Rank only the already independently approved bounded result union.

    One seat is reserved for the strongest semantic-only hit, preferring a
    genuine no-shared-word analogy. This prevents a saturated lexical lane
    from starving analogies; the remaining seats prioritize explicit pins.
    No cross-score comparison, extra search, threshold change or fallback.
    """
    candidates,pending = _merge_candidates(raw,hits,scope)
    q = lexical._tokens(query)
    _need(bool(q))
    lex_rank = {r.source_message_id:i for i,(r,match) in enumerate(candidates)
                if match != 'semantic'}
    sem_rank = {hit.record.source_message_id:i for i,hit in enumerate(hits)}
    _need(len(sem_rank)==len(hits))
    sem_only = [item for item in candidates if item[1]=='semantic']
    analogies = [item for item in sem_only if not q & lexical._tokens(item[0].value)]
    reserved = min(analogies or sem_only,key=lambda item:sem_rank[item[0].source_message_id],default=None)
    def priority(item):
        r,match = item
        ident = r.source_message_id
        # A pin is already user-reported and relevant; no star-only retrieval.
        starred = r.kind=='pin' and r.importance==10
        lane = {'lexical_and_semantic':0,'lexical':1,'semantic':2}[match]
        rank = lex_rank[ident] if ident in lex_rank else sem_rank[ident]
        return (-int(starred),lane,-r.importance,rank,-r.timestamp,ident)
    remaining = sorted((item for item in candidates if item != reserved),key=priority)
    rows = remaining[:lexical.MAX_ACCEPTED-int(reserved is not None)]
    if reserved is not None:
        rows.append(reserved)
    rows.sort(key=priority)
    return {'selection_policy':HYBRID_POLICY,
            'accepted':{'kind':lexical.ACCEPTED_LABEL,'records':[_project(r,m) for r,m in rows]},
            'pending':{'kind':lexical.PENDING_LABEL,'records':[_project(r,'lexical') for r in pending]}}


def compose(issuer,approval,selection,query,query_vector,k,raw_catalog,cards,budget,*,mode='P'):
    """Frozen V1 lexical-first packet. No new selection policy or authority."""
    return _compose(issuer,approval,selection,query,query_vector,k,raw_catalog,cards,budget,mode=mode,hybrid=False)


def compose_hybrid(issuer,approval,selection,query,query_vector,k,raw_catalog,cards,budget,*,mode='P'):
    """Opt-in V2 selected LOCAL advisory; existing operational consumers deny it."""
    return _compose(issuer,approval,selection,query,query_vector,k,raw_catalog,cards,budget,mode=mode,hybrid=True)


def _compose(issuer,approval,selection,query,query_vector,k,raw_catalog,cards,budget,*,mode,hybrid):
    """All-or-none composed local advisory; no inference, fallback or runtime."""
    try:
        a = approval
        version = VERSION_HYBRID if hybrid else VERSION
        args = _shape(a,selection,query,mode,hybrid=hybrid)
        b = a.base_approval
        base._input_pins(b,selection,query,query_vector,k,raw_catalog,cards,budget,mode,v2=True)
        store,profile,boundary = _current(issuer,a,selection,query,mode,hybrid=hybrid)
        _need(set(pm._project_check(store,b.permit)) == set(a.lexical_approval.registered_projects))
        _need(issuer.claim_turn(a) is True)
        _same_current(_current(issuer,a,selection,query,mode,hybrid=hybrid),store,profile,boundary)
        original = base.preview_v2(a.base_issuer,b,selection,query,query_vector,k,
                                   raw_catalog,cards,budget,mode=mode)
        _need(type(original) is base.PreviewV2 and original.version == base.VERSION_V2
              and original.operational_authority is False and original.cloud_export is False
              and original.route == 'local' and original.data_class == 'LOCAL'
              and original.status == 'SYNTHETIC_LOCAL_DATA_ONLY'
              and original.operational_status == 'HOLD' and original.actual_token_count == 'UNKNOWN'
              and original.runtime_eligibility == 'NOT_VERIFIED' and original.admission == 'NOT_AUTHORIZED'
              and original.projection == b.projection and original.bounds == b.bounds and original.prompt_sha256 == b.expected_prompt_sha256
              and _sha(original.prompt.encode('ascii')) == b.expected_prompt_sha256)
        _same_current(_current(issuer,a,selection,query,mode,hybrid=hybrid),store,profile,boundary)
        # Both sub-authorities consume the exact same selected turn separately.
        scope = args[1]
        kw = dict(scope=scope,turn_id=a.turn_id,query=query,now=a.lexical_approval.now,
                  enabled=True,stop=False)
        lv = lexical.preview_v2(a.lexical_issuer,a.lexical_approval,a.connection,**kw)
        _need(type(lv) is lexical.FactualV2Preview and lv.version == lexical.VERSION
              and lv.status == 'DATA_UNTRUSTED' and lv.operational_authority is False
              and lv.section_sha256 == _sha(lv.section))
        sv = semantic.semantic_query(a.semantic_issuer,a.semantic_approval,a.connection,**kw)
        _need(type(sv) is semantic.SemanticResult and sv.version == semantic.VERSION
              and sv.status == 'DATA_UNTRUSTED' and sv.operational_authority is False)
        first = _factual_snapshot(a,query)
        _need(first[2] == lv.section and first[3] == sv.hits)
        payload = json.loads(original.prompt)
        _need(type(payload) is dict and set(payload) == {'frame','category','objective','memory','skills'})
        payload['factual_memory'] = (_merge_hybrid(lv.section,sv.hits,scope,query) if hybrid
                                     else _merge(lv.section,sv.hits,scope))
        prompt = _json(payload)
        data = prompt.encode('ascii')
        extra = len(data)-len(original.prompt.encode('ascii'))
        digest = _sha(data)
        _need(0 < extra <= a.factual_reserve and len(data) <= MAX_BYTES
              and digest == a.expected_prompt_sha256
              and all(value not in prompt for value in (str(profile),selection.project_id,
                  selection.conversation_id,a.approval_id,a.turn_id)))
        result = MemoryContextPacket(version,prompt,digest,original.prompt_sha256,
                                     a.factual_reserve,extra,b.bounds)
        # Exact preexisting synthetic export boundary, never a live registry.
        pm._guard_record({'version':version,'prompt':prompt},boundary)
        _same_current(_current(issuer,a,selection,query,mode,hybrid=hybrid),store,profile,boundary)
        base._input_pins(b,selection,query,query_vector,k,raw_catalog,cards,budget,mode,v2=True)
        _need(set(pm._project_check(store,b.permit)) == set(a.lexical_approval.registered_projects))
        _need(goal._read(store,selection) == payload['objective'])
        _same_current(_current(issuer,a,selection,query,mode,hybrid=hybrid),store,profile,boundary)
        # All cooperating approval callbacks are now finished. Revalidate
        # mutable inputs, selected draft/root and both pinned stores.
        base._input_pins(b,selection,query,query_vector,k,raw_catalog,cards,budget,mode,v2=True)
        _need(set(pm._project_check(store,b.permit)) == set(a.lexical_approval.registered_projects))
        _need(goal._read(store,selection) == payload['objective'])
        _need(_factual_snapshot(a,query) == first)
        path = pm._memory_path(profile,b.permit.identity)
        _need(pm._file_pin(path,b.permit.identity) == b.permit.memory_file_sha256
              and pm._hash(pm.host._anchor_bytes(store._lease.db)) == b.permit.project_anchor_sha256
              and not pm.authority._STOP.is_set()
              and not store._lease.integrity.metadata_stop_observed()
              and not pm.stop_signal.requested(profile/'workspace'))
        base._ordinary(b)
        return result
    except Exception:
        return HOLD
