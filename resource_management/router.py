"""M-042 / router/1.0: deterministic information-only routing over RM-I1/I2.

All inputs are explicit synthetic projections. No authority, effects, clock,
provider, persistence, execution or adaptive policy. Host authenticity is I4.
"""
from dataclasses import dataclass, fields
from datetime import datetime, timedelta
from enum import Enum
import json
from . import contracts as rm, capacity as cap, telemetry as tel, competency as comp
from .catalog import Catalog

VERSION = 'router/1.0'
NORMALIZATION_REVISION = 'M034-N01/1.0'
TIE_BREAK_REVISION = 'M034-tie/1.0'
REASON_CODE_REVISION = VERSION
K = rm.KnowledgeState
Error = rm.ContractError


class SelectionProfile(str, Enum):
    ECONOMY = 'Economy'
    BALANCED = 'Balanced'
    MAX = 'Max'


class EligibilityStatus(str, Enum):
    ELIGIBLE = 'ELIGIBLE'
    INELIGIBLE = 'INELIGIBLE'
    UNDETERMINED = 'UNDETERMINED'


class FilterStatus(str, Enum):
    PASS = 'PASS'
    FAIL = 'FAIL'
    UNKNOWN = 'UNKNOWN'
    NOT_APPLICABLE = 'NOT_APPLICABLE'


class DecisionStatus(str, Enum):
    SELECTED = 'SELECTED'
    NO_CANDIDATE = 'NO_CANDIDATE'
    BLOCKED = 'BLOCKED'


class SelectionClass(str, Enum):
    EXACT_DETERMINISTIC = 'EXACT_DETERMINISTIC'
    GENERAL_REASONING = 'GENERAL_REASONING'
    SPECIALIZED_TOOL = 'SPECIALIZED_TOOL'


class ReasonCode(str, Enum):
    IDENTITY_MISMATCH = 'IDENTITY_MISMATCH'
    INVALID_INPUT = 'INVALID_INPUT'
    INVALID_POLICY = 'INVALID_POLICY'
    ADMIN_DISABLED = 'ADMIN_DISABLED'
    ADMIN_UNKNOWN = 'ADMIN_UNKNOWN'
    UNQUALIFIED = 'UNQUALIFIED'
    RESTRICTED = 'RESTRICTED'
    CONSTRAINT_DENIED = 'CONSTRAINT_DENIED'
    PERMISSION_UNKNOWN = 'PERMISSION_UNKNOWN'
    DATA_DESTINATION_DENIED = 'DATA_DESTINATION_DENIED'
    CAPABILITY_MISMATCH = 'CAPABILITY_MISMATCH'
    CONTEXT_INSUFFICIENT = 'CONTEXT_INSUFFICIENT'
    DEMAND_MISMATCH = 'DEMAND_MISMATCH'
    SNAPSHOT_STALE = 'SNAPSHOT_STALE'
    AVAILABILITY_UNKNOWN = 'AVAILABILITY_UNKNOWN'
    RESOURCE_UNAVAILABLE = 'RESOURCE_UNAVAILABLE'
    QUOTA_EXHAUSTED = 'QUOTA_EXHAUSTED'
    CAPACITY_UNKNOWN = 'CAPACITY_UNKNOWN'
    HARDWARE_CONTRADICTION = 'HARDWARE_CONTRADICTION'
    HARDWARE_RELATION_UNKNOWN = 'HARDWARE_RELATION_UNKNOWN'
    COST_UNKNOWN = 'COST_UNKNOWN'
    NOT_FREE = 'NOT_FREE'
    DEADLINE_INFEASIBLE = 'DEADLINE_INFEASIBLE'
    LATENCY_UNKNOWN = 'LATENCY_UNKNOWN'
    COMPETENCY_UNKNOWN = 'COMPETENCY_UNKNOWN'
    COMPETENCY_INSUFFICIENT = 'COMPETENCY_INSUFFICIENT'
    FAMILY_EXCLUDED = 'FAMILY_EXCLUDED'
    FAMILY_UNKNOWN = 'FAMILY_UNKNOWN'
    RESOURCE_EXCLUDED = 'RESOURCE_EXCLUDED'
    HIGHEST_RANK = 'HIGHEST_RANK'
    COMPETENCY_TIE_BREAK = 'COMPETENCY_TIE_BREAK'
    CANONICAL_TIE_BREAK = 'CANONICAL_TIE_BREAK'
    DETERMINISTIC_PRIORITY = 'DETERMINISTIC_PRIORITY'
    NO_CANDIDATE = 'NO_CANDIDATE'
    BLOCKED = 'BLOCKED'
    OPTIONAL_UNKNOWN = 'OPTIONAL_UNKNOWN'
    OPTIONAL_NOT_APPLICABLE = 'OPTIONAL_NOT_APPLICABLE'
    SATISFIED = 'SATISFIED'


P, F, U, NA = FilterStatus.PASS, FilterStatus.FAIL, FilterStatus.UNKNOWN, FilterStatus.NOT_APPLICABLE


def _enum_weights(profile):
    rm.require(profile, SelectionProfile, 'selection profile')
    return {SelectionProfile.ECONOMY:(3500,1000,1500,3000,1000),
            SelectionProfile.BALANCED:(5000,1500,1500,1000,1000),
            SelectionProfile.MAX:(7500,1000,1000,0,500)}[profile]


def _ids(values, label):
    return rm._identifiers(values, label)


def _ordered(values, cls, label, key):
    rm.tuple_of(values, cls, label)
    if len(set(values)) != len(values):
        raise Error('duplicate '+label)
    return tuple(sorted(values, key=key))


def _digest_list(values):
    rm.tuple_of(values, str, 'approved digests')
    for value in values:
        rm.hex_digest(value, 'approved digest')
    return tuple(sorted(set(values)))


def _timestamp(value):
    return rm.utc_timestamp(value)


def _dt(value):
    return datetime.fromisoformat(value.replace('Z','+00:00'))


def _age_end(obs, max_age):
    # Saturate at explicit expiration rather than overflowing the UTC domain.
    if obs.valid_until is None:
        return None
    if _dt(obs.valid_until) - _dt(obs.observed_at) <= timedelta(milliseconds=min(max_age, 315537897599999)):
        return obs.valid_until
    return _timestamp((_dt(obs.observed_at)+timedelta(milliseconds=max_age)).isoformat())


@dataclass(frozen=True, slots=True)
class ResourceRef:
    key: rm.ResourceKey
    version: rm.ResourceVersion
    settings_digest: str
    mapping: rm.RouteMapping
    settings_revision: str
    adapter_ref: str

    def __post_init__(self):
        rm.require(self.key,rm.ResourceKey,'resource key')
        rm.require(self.version,rm.ResourceVersion,'resource version')
        rm.hex_digest(self.settings_digest,'settings digest')
        rm.require(self.mapping,rm.RouteMapping,'route mapping')
        rm.identifier(self.settings_revision,'settings revision')
        rm.identifier(self.adapter_ref,'adapter reference')

    @classmethod
    def of(cls, descriptor):
        rm.require(descriptor,rm.ResourceDescriptor,'descriptor')
        if (type(descriptor.resource_version) is not rm.ResourceVersion or
                type(descriptor.settings_digest) is not str or
                descriptor.config_digest != descriptor.resource_version.config_digest or
                type(descriptor.settings_revision) is not str or
                type(descriptor.route_mapping) is not rm.RouteMapping):
            return K.UNKNOWN
        return cls(descriptor.key,descriptor.resource_version,descriptor.settings_digest,descriptor.route_mapping,descriptor.settings_revision,descriptor.adapter_ref)


@dataclass(frozen=True, slots=True)
class QualityRequirement:
    dimension: str
    minimum_score: int
    min_samples: int

    def __post_init__(self):
        rm.identifier(self.dimension,'dimension')
        rm.integer(self.minimum_score,'quality floor',0,10000)
        rm.integer(self.min_samples,'sample minimum',1)


@dataclass(frozen=True, slots=True)
class TaskRequirements:
    task_id: str
    mission_id: str
    role: str
    domain: str
    required_capabilities: tuple[str,...]
    input_modalities: tuple[str,...]
    output_modalities: tuple[str,...]
    output_contract: tuple[str,...]
    quality_requirements: tuple[QualityRequirement,...]
    data_class: str | K
    risk_class: str | K
    deadline: str | K
    selection_profile: SelectionProfile
    excluded_resources: tuple[rm.ResourceKey,...] = ()
    excluded_families: tuple[str,...] = ()
    require_distinct_family: bool = False
    exact_deterministic: bool = False
    requests: int = 1
    minimum_input_tokens: int = 0
    minimum_output_tokens: int = 0

    def __post_init__(self):
        for name in ('task_id','mission_id','role','domain'):
            rm.identifier(getattr(self,name),name)
        for name in ('required_capabilities','input_modalities','output_modalities','output_contract','excluded_families'):
            object.__setattr__(self,name,_ids(getattr(self,name),name))
        if not (self.required_capabilities and self.input_modalities and self.output_modalities and self.output_contract):
            raise Error('explicit task capabilities, modalities and output contract required')
        qs=_ordered(self.quality_requirements,QualityRequirement,'quality requirements',lambda q:q.dimension)
        if len({q.dimension for q in qs})!=len(qs): raise Error('duplicate quality dimension')
        object.__setattr__(self,'quality_requirements',qs)
        for name in ('data_class','risk_class'):
            value=getattr(self,name)
            if value is not K.UNKNOWN: rm.identifier(value,name)
        if self.deadline is not K.UNKNOWN and self.deadline is not K.NOT_APPLICABLE:
            object.__setattr__(self,'deadline',_timestamp(self.deadline))
        rm.require(self.selection_profile,SelectionProfile,'profile')
        object.__setattr__(self,'excluded_resources',_ordered(self.excluded_resources,rm.ResourceKey,'excluded resources',rm.ResourceKey.sort_key))
        rm.require(self.require_distinct_family,bool,'distinct family')
        rm.require(self.exact_deterministic,bool,'exact deterministic')
        rm.integer(self.requests,'task requests',1)
        rm.integer(self.minimum_input_tokens,'minimum input tokens')
        rm.integer(self.minimum_output_tokens,'minimum output tokens')

    @property
    def request_digest(self):
        return fingerprint(self)


@dataclass(frozen=True, slots=True)
class RoutingConstraints:
    mission_ref: str
    policy_revision: str
    restricted: bool | K
    free_only: bool | K
    allowed_resource_refs: tuple[ResourceRef,...] | K
    allowed_destinations: tuple[str,...] | K
    allowed_capabilities: tuple[str,...] | K
    data_class: str | K
    risk_class: str | K
    observed_at: str
    valid_until: str | None
    source_ref: str
    approved_profile_digests: tuple[str,...]

    def __post_init__(self):
        for v in (self.mission_ref,self.policy_revision,self.source_ref): rm.identifier(v,'constraint reference')
        for v in (self.restricted,self.free_only):
            if v is not K.UNKNOWN: rm.require(v,bool,'policy state')
        if self.allowed_resource_refs is not K.UNKNOWN:
            object.__setattr__(self,'allowed_resource_refs',_ordered(self.allowed_resource_refs,ResourceRef,'allowed resources',lambda r:rm.canonical(_record(r))))
        for name in ('allowed_destinations','allowed_capabilities'):
            value=getattr(self,name)
            if value is not K.UNKNOWN: object.__setattr__(self,name,_ids(value,name))
        for value in (self.data_class,self.risk_class):
            if value is not K.UNKNOWN: rm.identifier(value,'classification')
        a,b=rm._temporal(self.observed_at,self.valid_until)
        object.__setattr__(self,'observed_at',a); object.__setattr__(self,'valid_until',b)
        object.__setattr__(self,'approved_profile_digests',_digest_list(self.approved_profile_digests))


@dataclass(frozen=True, slots=True)
class TelemetryPolicy:
    revision: str
    max_age_ms: int
    min_samples: int
    availability_max_age_ms: int
    method: str = 'nearest-rank/1.0'

    def __post_init__(self):
        rm.identifier(self.revision,'telemetry policy revision')
        rm.integer(self.max_age_ms,'latency window',1)
        rm.integer(self.min_samples,'latency minimum',1,4096)
        rm.integer(self.availability_max_age_ms,'availability window',1)
        if self.method!='nearest-rank/1.0': raise Error('unsupported latency statistic')


@dataclass(frozen=True, slots=True)
class RankingPolicy:
    policy_id: str
    policy_revision: str
    profile: SelectionProfile
    weights_basis_points: tuple[int,...]
    competency_dimension_weights: tuple[tuple[str,int],...]
    required_suite: comp.EvaluationSuite | K
    competency_min_samples: int
    latency_reference_ms: int
    headroom_reference_operations: int
    telemetry_policy: TelemetryPolicy
    normalization_revision: str = NORMALIZATION_REVISION
    latency_statistic: str = 'P95'
    unknown_optional_policy: str = 'zero-contribution/1.0'
    not_applicable_policy: str = 'zero-optional/1.0'
    tie_break_revision: str = TIE_BREAK_REVISION
    reason_code_revision: str = REASON_CODE_REVISION

    def __post_init__(self):
        rm.identifier(self.policy_id,'policy id'); rm.identifier(self.policy_revision,'policy revision')
        rm.require(self.profile,SelectionProfile,'profile')
        rm.tuple_of(self.weights_basis_points,int,'ranking weights')
        if self.weights_basis_points!=_enum_weights(self.profile): raise Error('unapproved profile weights')
        weights=comp._dimensions(self.competency_dimension_weights,True)
        object.__setattr__(self,'competency_dimension_weights',weights)
        if self.required_suite is not K.UNKNOWN: rm.require(self.required_suite,comp.EvaluationSuite,'evaluation suite')
        rm.integer(self.competency_min_samples,'competency minimum',1)
        rm.integer(self.latency_reference_ms,'latency reference',1)
        rm.integer(self.headroom_reference_operations,'headroom reference',1)
        rm.require(self.telemetry_policy,TelemetryPolicy,'telemetry policy')
        if (self.normalization_revision,self.latency_statistic,self.unknown_optional_policy,self.not_applicable_policy,self.tie_break_revision,self.reason_code_revision)!=(NORMALIZATION_REVISION,'P95','zero-contribution/1.0','zero-optional/1.0',TIE_BREAK_REVISION,REASON_CODE_REVISION):
            raise Error('unsupported ranking semantics')

    @property
    def policy_digest(self): return fingerprint(self)


def validate_policy(policy):
    rm.require(policy,RankingPolicy,'ranking policy')
    return RankingPolicy(**{f.name:getattr(policy,f.name) for f in fields(policy)})


@dataclass(frozen=True, slots=True)
class QualificationEvidence:
    resource_ref: ResourceRef
    qualification_ref: str
    qualified_capabilities: tuple[str,...]
    output_contract: tuple[str,...]
    deterministic_capabilities: tuple[str,...]
    observed_at: str
    valid_until: str | None
    source_ref: str

    def __post_init__(self):
        rm.require(self.resource_ref,ResourceRef,'qualification identity')
        for v in (self.qualification_ref,self.source_ref): rm.identifier(v,'qualification reference')
        for n in ('qualified_capabilities','output_contract','deterministic_capabilities'):
            object.__setattr__(self,n,_ids(getattr(self,n),n))
        if not set(self.deterministic_capabilities)<=set(self.qualified_capabilities): raise Error('unqualified deterministic capability')
        a,b=rm._temporal(self.observed_at,self.valid_until)
        object.__setattr__(self,'observed_at',a); object.__setattr__(self,'valid_until',b)


@dataclass(frozen=True, slots=True)
class DemandBinding:
    request_digest: str
    resource_key: rm.ResourceKey
    resource_version: rm.ResourceVersion
    settings_digest: str
    demand_digest: str
    estimation_method_ref: str
    source_snapshot_ref: str
    snapshot_digest: str
    capacity_request_digest: str
    projections_digest: str
    capacity_estimate_digest: str
    observed_at: str
    valid_until: str | None

    def __post_init__(self):
        for name in ('request_digest','settings_digest','demand_digest','snapshot_digest','capacity_request_digest','projections_digest','capacity_estimate_digest'):
            rm.hex_digest(getattr(self,name),name)
        rm.require(self.resource_key,rm.ResourceKey,'demand resource')
        rm.require(self.resource_version,rm.ResourceVersion,'demand version')
        for v in (self.estimation_method_ref,self.source_snapshot_ref): rm.identifier(v,'demand source')
        a,b=rm._temporal(self.observed_at,self.valid_until)
        object.__setattr__(self,'observed_at',a); object.__setattr__(self,'valid_until',b)

    @classmethod
    def from_inputs(cls,task,snapshot,capacity_request,projections,estimate,*,method,observed_at,valid_until):
        rm.require(task,TaskRequirements,'task')
        rm.require(snapshot,rm.ResourceSnapshot,'snapshot')
        rm.require(capacity_request,cap.CapacityRequest,'capacity request')
        rm.require(estimate,cap.CapacityEstimate,'capacity estimate')
        d=capacity_request.demand
        return cls(task.request_digest,d.resource,d.version,d.settings_digest,cap.fingerprint(d),method,
                   snapshot.snapshot_id,rm.digest(snapshot),cap.fingerprint(capacity_request),
                   _projections_digest(projections),cap.fingerprint(estimate),observed_at,valid_until)


def _projections_digest(projections):
    rm.tuple_of(projections,cap.QuotaProjection,'projections')
    # Canonical set of entire projections; conflicts remain present for R2 rejection.
    return rm.digest(sorted({cap.fingerprint(p) for p in projections}))


class HardwareRelation(str, Enum):
    """Explicit semantics of a snapshot observation relative to one R2 counter.

    SAME_* asserts the same quantity and accounting basis at the same instant;
    DISTINCT_* identifies a separate ceiling, not the physical observation.
    No source authenticity is implied (I4).
    """
    SAME_LIMIT = 'SAME_LIMIT'
    SAME_CONSUMED = 'SAME_CONSUMED'
    SAME_REMAINING = 'SAME_REMAINING'
    DISTINCT_TOTAL = 'DISTINCT_TOTAL'
    DISTINCT_USED = 'DISTINCT_USED'
    DISTINCT_AVAILABLE = 'DISTINCT_AVAILABLE'


_HARDWARE_FIELDS = {cap.Metric.RAM:'ram', cap.Metric.VRAM:'vram', cap.Metric.CONCURRENCY:'concurrency'}
_HARDWARE_SEMANTICS = {
    HardwareRelation.SAME_LIMIT:'total', HardwareRelation.DISTINCT_TOTAL:'total',
    HardwareRelation.SAME_CONSUMED:'used', HardwareRelation.DISTINCT_USED:'used',
    HardwareRelation.SAME_REMAINING:'available', HardwareRelation.DISTINCT_AVAILABLE:'available',
}
_HARDWARE_COMPARABLE = {HardwareRelation.SAME_LIMIT:'limit', HardwareRelation.SAME_CONSUMED:'consumed',
                        HardwareRelation.SAME_REMAINING:'remaining'}


@dataclass(frozen=True, slots=True)
class HardwareBinding:
    counter: cap.CounterKey
    metric: cap.Metric
    relation: HardwareRelation

    def __post_init__(self):
        rm.require(self.counter,cap.CounterKey,'hardware counter')
        rm.require(self.metric,cap.Metric,'hardware metric')
        rm.require(self.relation,HardwareRelation,'hardware relation')
        if self.metric not in _HARDWARE_FIELDS or self.counter.unit is not cap.metric_unit(self.metric):
            raise Error('hardware counter metric mismatch')


@dataclass(frozen=True, slots=True)
class CandidateInput:
    descriptor: rm.ResourceDescriptor
    snapshot: rm.ResourceSnapshot
    qualification: QualificationEvidence | K
    profile: comp.CompetencyProfile | K
    capacity_request: cap.CapacityRequest | K
    projections: tuple[cap.QuotaProjection,...]
    capacity_estimate: cap.CapacityEstimate | K
    demand_binding: DemandBinding | K
    pricing: cap.Pricing | K
    required_metrics: tuple[cap.Metric,...]
    cost: cap.CostProjection | K
    latency_estimate: tel.LatencyEstimate | K
    telemetry_policy_digest: str
    cooldown: rm.Observation | K
    hardware_bindings: tuple[HardwareBinding,...] = ()

    def __post_init__(self):
        rm.require(self.descriptor,rm.ResourceDescriptor,'descriptor')
        rm.require(self.snapshot,rm.ResourceSnapshot,'snapshot')
        for name,cls in (('qualification',QualificationEvidence),('profile',comp.CompetencyProfile),
                         ('capacity_request',cap.CapacityRequest),('capacity_estimate',cap.CapacityEstimate),
                         ('demand_binding',DemandBinding),('pricing',cap.Pricing),('cost',cap.CostProjection),
                         ('latency_estimate',tel.LatencyEstimate),('cooldown',rm.Observation)):
            value=getattr(self,name)
            if value is not K.UNKNOWN and not (name in ('profile','latency_estimate') and value is K.NOT_APPLICABLE):
                rm.require(value,cls,name)
        rm.tuple_of(self.projections,cap.QuotaProjection,'quota projections')
        object.__setattr__(self,'projections',tuple(sorted(set(self.projections),key=cap.fingerprint)))
        object.__setattr__(self,'required_metrics',_ordered(self.required_metrics,cap.Metric,'billing metrics',lambda m:m.value))
        rm.hex_digest(self.telemetry_policy_digest,'telemetry policy digest')
        object.__setattr__(self,'hardware_bindings',_ordered(self.hardware_bindings,HardwareBinding,'hardware bindings',lambda b:b.counter.sort_key()))
        if len({b.counter for b in self.hardware_bindings})!=len(self.hardware_bindings):
            raise Error('duplicate hardware counter binding')


@dataclass(frozen=True, slots=True)
class RoutingRequest:
    task_requirements: TaskRequirements
    routing_constraints: RoutingConstraints
    catalog: Catalog
    catalog_revision: str
    catalog_reference: str
    candidates: tuple[CandidateInput,...]
    ranking_policy: RankingPolicy
    as_of: str
    contract_version: str = VERSION

    def __post_init__(self):
        for value,cls in ((self.task_requirements,TaskRequirements),(self.routing_constraints,RoutingConstraints),
                          (self.catalog,Catalog),(self.ranking_policy,RankingPolicy)):
            rm.require(value,cls,'routing request component')
        rm.identifier(self.catalog_revision,'catalog revision'); rm.hex_digest(self.catalog_reference,'catalog digest')
        rm.tuple_of(self.candidates,CandidateInput,'candidates')
        object.__setattr__(self,'candidates',tuple(sorted(set(self.candidates),key=lambda c:(c.descriptor.key.sort_key(),fingerprint(c)))))
        object.__setattr__(self,'as_of',_timestamp(self.as_of))
        if self.contract_version!=VERSION: raise Error('router contract version')


@dataclass(frozen=True, slots=True)
class FilterResult:
    filter_id: str
    status: FilterStatus
    reason: ReasonCode
    functional_mismatch: bool = False


@dataclass(frozen=True, slots=True)
class ScoreComponent:
    indicator: str
    state: K
    normalized: int
    reason: ReasonCode


@dataclass(frozen=True, slots=True)
class CandidateAssessment:
    resource_key: rm.ResourceKey
    resource_ref: ResourceRef | K
    eligibility_status: EligibilityStatus
    filter_results: tuple[FilterResult,...]
    reason_codes: tuple[ReasonCode,...]
    score_components: tuple[ScoreComponent,...]
    weighted_score: int | None
    selection_class: SelectionClass | None
    evidence_refs: tuple[tuple[str,str],...]
    valid_until: str | None
    p50_ms: int | None
    p95_ms: int | None
    deadline_estimate_ms: int | None
    optional_quality_unknown: tuple[str,...]


def _record(value):
    """Strictly enumerated canonical value contracts; never arbitrary serializers."""
    if type(value) in (SelectionProfile,EligibilityStatus,FilterStatus,DecisionStatus,SelectionClass,ReasonCode,HardwareRelation): return value.value
    if type(value) is Catalog: return {'resources':_record(value.resources),'fingerprint':value.fingerprint()}
    if type(value) is comp.CompetencyProfile: return json.loads(rm.canonical(value.record()))
    if type(value) is comp.EvaluationSuite: return {'suite_id':value.suite_id,'version':value.version}
    if type(value) in (cap.ResourceDemand,cap.QuotaProjection,cap.CapacityRequest,cap.CapacityEstimate,cap.Pricing,cap.CostProjection,cap.Metric,cap.CounterKey):
        return cap.contract_record(value)
    if type(value) is tel.LatencyEstimate: return tel.contract_record(value)
    if type(value) in (ResourceRef,QualityRequirement,TaskRequirements,RoutingConstraints,TelemetryPolicy,RankingPolicy,
                       QualificationEvidence,DemandBinding,HardwareBinding,CandidateInput,RoutingRequest,FilterResult,ScoreComponent,CandidateAssessment,RoutePlan):
        return {f.name:_record(getattr(value,f.name)) for f in fields(value)}
    if type(value) is tuple: return [_record(v) for v in value]
    return json.loads(rm.canonical(value))


def contract_record(value): return _record(value)


def fingerprint(value): return rm.digest({'contract_version':VERSION,'type':type(value).__name__,'value':_record(value)})


def _fresh(a,b,now): return rm._freshness(a,b,now) is rm.Freshness.FRESH


def _flag_status(observations,now,max_age):
    states=[]
    for o in observations:
        if tel.freshness(o,now,max_age_ms=max_age) is not rm.Freshness.FRESH or o.knowledge_state is not K.KNOWN:
            states.append(U)
        else: states.append(P if o.value is True else F)
    return F if F in states else U if U in states else P


def _identity_matches(d,s,req):
    return (d.key==s.resource and d.resource_version==s.resource_version and
            s.catalog_revision==req.catalog_revision and s.policy_revision==req.routing_constraints.policy_revision)


def _hardware_coherence(c,req):
    """Check only semantic coherence; R2 remains the sole capacity estimator.

    Required hardware dimensions cannot be silently omitted. Compare raw
    observations only when same quantity/basis/epoch is explicitly declared;
    a distinct ceiling is not equated to physical telemetry. Never reinterpret
    USED as AVAILABLE, or R2's post-reservation headroom as raw remaining.
    """
    cr=c.capacity_request; now=req.as_of
    applicable={r.counter:r.metric for r in cr.requirements if r.applicable and r.metric in _HARDWARE_FIELDS}
    bindings={b.counter:b for b in c.hardware_bindings}
    if any(applicable.get(b.counter) is not b.metric for b in bindings.values()):
        return F,ReasonCode.HARDWARE_CONTRADICTION
    if set(applicable)!=set(bindings) or any(type(cr.demand.quantity(m)) is int and cr.demand.quantity(m)>0 and m not in applicable.values() for m in _HARDWARE_FIELDS):
        return U,ReasonCode.HARDWARE_RELATION_UNKNOWN
    semantic_by_metric={}; unknown=False
    projections={p.counter:p for p in c.projections}
    for key,b in bindings.items():
        meaning=_HARDWARE_SEMANTICS[b.relation]
        if b.metric in semantic_by_metric and semantic_by_metric[b.metric]!=meaning:
            return F,ReasonCode.HARDWARE_CONTRADICTION
        semantic_by_metric[b.metric]=meaning
        o=getattr(c.snapshot,_HARDWARE_FIELDS[b.metric]); q=cr.demand.quantity(b.metric)
        if o.knowledge_state is not K.KNOWN or not o.current_at(now):
            unknown=True; continue
        # Physical total/available is an upper bound on this exact task's
        # hardware demand, not on the independent policy ceiling itself.
        if meaning in ('total','available') and type(q) is int and o.value<q:
            return F,ReasonCode.HARDWARE_CONTRADICTION
        field=_HARDWARE_COMPARABLE.get(b.relation)
        if field is None: continue
        pr=projections.get(key)
        if pr is None:
            unknown=True; continue
        peer=getattr(pr,field)
        if (peer.knowledge_state is not K.KNOWN or not peer.current_at(now)
                or o.observed_at!=peer.observed_at or o.observed_at<key.window_start):
            unknown=True; continue
        if o.value!=peer.value:
            return F,ReasonCode.HARDWARE_CONTRADICTION
    return (U,ReasonCode.HARDWARE_RELATION_UNKNOWN) if unknown else (P,ReasonCode.SATISFIED)


def _capacity_binding(c,req):
    t=req.task_requirements; s=c.snapshot; d=c.descriptor; now=req.as_of; p=req.routing_constraints.policy_revision
    cr,ce,b=c.capacity_request,c.capacity_estimate,c.demand_binding
    if any(v is K.UNKNOWN for v in (cr,ce,b)): return U,ReasonCode.CAPACITY_UNKNOWN
    demand=cr.demand
    if (cr.descriptor!=d or cr.catalog_revision!=req.catalog_revision or cr.policy_revision!=p or
            demand.requests!=t.requests or any((q is K.UNKNOWN or (minimum>0 and (type(q) is not int or q<minimum)))
                    for q,minimum in ((demand.input_tokens,t.minimum_input_tokens),(demand.output_tokens,t.minimum_output_tokens)))):
        return F,ReasonCode.DEMAND_MISMATCH
    expected=DemandBinding.from_inputs(t,s,cr,c.projections,ce,method=b.estimation_method_ref,observed_at=b.observed_at,valid_until=b.valid_until)
    if expected!=b: return F,ReasonCode.DEMAND_MISMATCH
    if not _fresh(b.observed_at,b.valid_until,now) or b.observed_at<s.observed_at: return U,ReasonCode.SNAPSHOT_STALE
    # Every supplied projection is bound to this exact request. No extra quota
    # projections are silently ignored; R2 validates counter/scope semantics.
    if any(pr.counter not in {r.counter for r in cr.requirements} for pr in c.projections):
        return F,ReasonCode.DEMAND_MISMATCH
    # A supplied snapshot quota cannot be silently ignored or replaced by an
    # incompatible direct-ledger reading. Reconciliation belongs to the source.
    for q in s.quotas:
        matching=[pr for pr in c.projections if pr.counter.scope==q.scope and pr.counter.unit is q.limit.unit]
        if len(matching)!=1 or (matching[0].limit,matching[0].consumed,matching[0].remaining)!=(q.limit,q.consumed,q.remaining):
            return F,ReasonCode.DEMAND_MISMATCH
    for pr in c.projections:
        ctx=pr.snapshot_context
        if ctx is not None:
            if (ctx.snapshot_id!=s.snapshot_id or ctx.snapshot_digest!=rm.digest(s) or
                ctx.identity()!=(d.key,d.resource_version,d.settings_digest) or
                ctx.catalog_revision!=s.catalog_revision or ctx.policy_revision!=s.policy_revision or
                ctx.observed_at!=s.observed_at or ctx.valid_until!=s.valid_until):
                return F,ReasonCode.DEMAND_MISMATCH
            q=[x for x in s.quotas if x.scope==pr.counter.scope and x.limit.unit is pr.counter.unit]
            if len(q)!=1 or (q[0].limit,q[0].consumed,q[0].remaining)!=(pr.limit,pr.consumed,pr.remaining):
                return F,ReasonCode.DEMAND_MISMATCH
    actual=cap.estimate_capacity((cr,),c.projections,as_of=now,catalog_revision=req.catalog_revision,policy_revision=p)
    if actual!=ce or cap.fingerprint(actual)!=cap.fingerprint(ce): return F,ReasonCode.DEMAND_MISMATCH
    if ce.status is cap.CapacityStatus.INSUFFICIENT: return F,ReasonCode.QUOTA_EXHAUSTED
    if (ce.status is not cap.CapacityStatus.SUFFICIENT or type(ce.repetitions) is not int or ce.repetitions<1 or
            ce.valid_until is None or ce.valid_until<=now): return U,ReasonCode.CAPACITY_UNKNOWN
    return _hardware_coherence(c,req)


def _cost_status(c,req):
    if any(v is K.UNKNOWN for v in (c.capacity_request,c.pricing,c.cost)): return U,ReasonCode.COST_UNKNOWN
    if c.pricing.resource!=c.descriptor.key or c.pricing.version!=c.descriptor.resource_version or c.pricing.settings_digest!=c.descriptor.settings_digest:
        return F,ReasonCode.IDENTITY_MISMATCH
    actual=cap.estimate_cost(c.capacity_request.demand,c.pricing,required_metrics=c.required_metrics,
                             catalog_revision=req.catalog_revision,policy_revision=req.routing_constraints.policy_revision,as_of=req.as_of)
    if actual!=c.cost or cap.fingerprint(actual)!=cap.fingerprint(c.cost): return F,ReasonCode.DEMAND_MISMATCH
    # Known current positive pricing/cost evidence in the same snapshot cannot
    # be hidden by supplying a different zero-cost projection.
    source_costs=[]
    if type(c.snapshot.tariff) is rm.Tariff: source_costs.append(c.snapshot.tariff.price.amount)
    if type(c.snapshot.cost_estimate) is rm.CostEstimate: source_costs.append(c.snapshot.cost_estimate.amount)
    if any(o.current_at(req.as_of) and o.knowledge_state in (K.KNOWN,K.ESTIMATED) and o.value>0 for o in source_costs):
        return F,ReasonCode.NOT_FREE
    if actual.free_only is cap.FreeStatus.NOT_FREE: return F,ReasonCode.NOT_FREE
    if (actual.free_only is not cap.FreeStatus.CONFIRMED_FREE or actual.valid_until is None or actual.valid_until<=req.as_of or
            not actual.amounts or any(a.amount_micros!=0 for a in actual.amounts)): return U,ReasonCode.COST_UNKNOWN
    return P,ReasonCode.SATISFIED


def _competency(c,req):
    d=c.descriptor; t=req.task_requirements; policy=req.ranking_policy; p=c.profile
    weights=policy.competency_dimension_weights; mandatory={q.dimension:q for q in t.quality_requirements}
    valid=(type(p) is comp.CompetencyProfile and comp.compatibility(p,d,policy.required_suite) is comp.Compatibility.COMPATIBLE
           and p.approval_status is comp.ApprovalStatus.APPROVED and p.fingerprint() in req.routing_constraints.approved_profile_digests
           and c.snapshot.approved_profile_ref==p.profile_id)
    scores=dict(p.scores) if valid else {}; counts=dict(p.sample_counts) if valid else {}
    if d.key.kind is rm.ResourceKind.TOOL:
        if mandatory: return U,ReasonCode.COMPETENCY_UNKNOWN,0,K.UNKNOWN,tuple(sorted(mandatory))
        return NA,ReasonCode.OPTIONAL_NOT_APPLICABLE,0,K.NOT_APPLICABLE,()
    usable={k:v for k,v in scores.items() if counts[k]>=policy.competency_min_samples}
    unknown=[]; floor_fail=False; floor_unknown=False
    for name,q in mandatory.items():
        if name not in usable or counts[name]<q.min_samples: floor_unknown=True
        elif usable[name]<q.minimum_score: floor_fail=True
    for name,_ in weights:
        if name not in usable: unknown.append(name)
    # No renormalization. A tool has no LLM competency; no fake score.
    qscore=sum(usable.get(name,0)*weight for name,weight in weights)//10000
    state=K.UNKNOWN if unknown else K.KNOWN
    if floor_fail: return F,ReasonCode.COMPETENCY_INSUFFICIENT,qscore,state,tuple(unknown)
    if floor_unknown: return U,ReasonCode.COMPETENCY_UNKNOWN,qscore,state,tuple(unknown)
    return P,ReasonCode.OPTIONAL_UNKNOWN if unknown else ReasonCode.SATISFIED,qscore,state,tuple(unknown)


def _latency(c,req):
    p=req.ranking_policy.telemetry_policy; now=req.as_of; supplied=c.latency_estimate
    if c.telemetry_policy_digest!=fingerprint(p): return None,None,False
    if supplied is K.UNKNOWN or supplied is K.NOT_APPLICABLE: return None,None,True
    # The supplied estimate must reproduce at its own explicit evaluation time.
    # A legitimate older optional estimate may expire: it contributes UNKNOWN,
    # not a false hard rejection merely because as_of has advanced.
    then=_timestamp(supplied.as_of)
    if then>now: return None,None,False
    original=tel.latency(c.snapshot.latency_observations,as_of=then,max_age_ms=p.max_age_ms,min_samples=p.min_samples)
    if original!=supplied or tel.fingerprint(original)!=tel.fingerprint(supplied): return None,None,False
    actual=original if then==now else tel.latency(c.snapshot.latency_observations,as_of=now,max_age_ms=p.max_age_ms,min_samples=p.min_samples)
    if actual.state is not K.ESTIMATED: return None,None,True
    used=[o for o in c.snapshot.latency_observations if o.knowledge_state is K.KNOWN and tel.freshness(o,now,max_age_ms=p.max_age_ms) is rm.Freshness.FRESH]
    return actual,min(_age_end(o,p.max_age_ms) for o in used),True


def _evidence(c):
    return tuple(sorted((('candidate',fingerprint(c)),('descriptor',rm.digest(c.descriptor)),('snapshot',rm.digest(c.snapshot)),
                         ('demand_binding',fingerprint(c.demand_binding) if type(c.demand_binding) is DemandBinding else rm.digest(c.demand_binding)),
                         ('capacity',cap.fingerprint(c.capacity_estimate) if type(c.capacity_estimate) is cap.CapacityEstimate else rm.digest(c.capacity_estimate)),
                         ('cost',cap.fingerprint(c.cost) if type(c.cost) is cap.CostProjection else rm.digest(c.cost)),
                         ('latency',tel.fingerprint(c.latency_estimate) if type(c.latency_estimate) is tel.LatencyEstimate else rm.digest(c.latency_estimate)),
                         ('profile',c.profile.fingerprint() if type(c.profile) is comp.CompetencyProfile else rm.digest(c.profile)),
                         ('telemetry_policy',c.telemetry_policy_digest))))


def _assess(c,req):
    """Only evaluation path. Never accepts caller-supplied filter/score outputs."""
    d,s,t,k,policy,now=c.descriptor,c.snapshot,req.task_requirements,req.routing_constraints,req.ranking_policy,req.as_of
    ref=ResourceRef.of(d); filters=[]; ends=[]; p=policy.telemetry_policy
    def add(n,status,reason=ReasonCode.SATISFIED,functional=False):
        filters.append(FilterResult(f'F{n:02}',status,reason if status is not P or (n==13 and reason is ReasonCode.OPTIONAL_UNKNOWN) else ReasonCode.SATISFIED,functional and status is F))
    def end(x):
        if type(x) is str and x>now: ends.append(x)
    def obs_end(o,ttl=None):
        if o.current_at(now): end(o.valid_until if ttl is None else _age_end(o,ttl))
    # F01 exact identity and catalog, no aliasing or foreign provenance.
    match=_identity_matches(d,s,req) and req.catalog.get(d.key)==d
    if type(c.qualification) is QualificationEvidence and (c.qualification.resource_ref!=ref or c.qualification.qualification_ref!=d.qualification_ref): match=False
    if type(c.profile) is comp.CompetencyProfile and c.profile.model!=d.key: match=False
    add(1,U if ref is K.UNKNOWN else P if match else F,ReasonCode.IDENTITY_MISMATCH)
    # F02 state, F03 qualified capability/output evidence.
    add(2,P if d.administrative_state is rm.AdministrativeState.ENABLED else F if d.administrative_state is rm.AdministrativeState.DISABLED else U,
        ReasonCode.ADMIN_DISABLED if d.administrative_state is rm.AdministrativeState.DISABLED else ReasonCode.ADMIN_UNKNOWN)
    qs=_flag_status((d.qualified,s.qualification),now,p.availability_max_age_ms)
    if type(c.qualification) is not QualificationEvidence or not _fresh(c.qualification.observed_at,c.qualification.valid_until,now):
        if qs is not F: qs=U
    else:
        q=c.qualification; end(q.valid_until)
        if not set(q.qualified_capabilities)<=set(d.capabilities) or not set(t.required_capabilities)<=set(q.qualified_capabilities) or not set(t.output_contract)<=set(q.output_contract): qs=F
    add(3,qs,ReasonCode.UNQUALIFIED)
    add(4,U if k.allowed_resource_refs is K.UNKNOWN or ref is K.UNKNOWN else P if ref in k.allowed_resource_refs and k.restricted is True else F,ReasonCode.RESTRICTED)
    permission=_flag_status((d.permitted,s.permission),now,p.availability_max_age_ms)
    if k.allowed_capabilities is K.UNKNOWN: permission=U if permission is not F else F
    elif not set(t.required_capabilities)<=set(k.allowed_capabilities): permission=F
    add(5,permission,ReasonCode.PERMISSION_UNKNOWN if permission is U else ReasonCode.CONSTRAINT_DENIED)
    data_ok=(k.data_class==t.data_class and k.risk_class==t.risk_class and type(ref) is ResourceRef and k.allowed_destinations is not K.UNKNOWN and ref.mapping.destination in k.allowed_destinations)
    add(6,P if data_ok else U if k.allowed_destinations is K.UNKNOWN or ref is K.UNKNOWN else F,ReasonCode.DATA_DESTINATION_DENIED)
    add(7,P if set(t.required_capabilities)<=set(d.capabilities) else F,ReasonCode.CAPABILITY_MISMATCH,True)
    # F08 modalities and actual demand context. R2 owns token arithmetic.
    modal=set(t.input_modalities)<=set(d.input_modalities) and set(t.output_modalities)<=set(d.output_modalities)
    context=U
    if not modal: context=F
    elif type(c.capacity_request) is cap.CapacityRequest:
        st=cap.estimate_demand(d,c.capacity_request.demand,as_of=now)
        if st is cap.CapacityStatus.SUFFICIENT: context=P
        elif st is cap.CapacityStatus.INSUFFICIENT: context=F
        elif st is cap.CapacityStatus.NOT_APPLICABLE and d.key.kind not in rm.LLM_KINDS: context=NA
    add(8,context,ReasonCode.CONTEXT_INSUFFICIENT,True)
    # F09 availability: snapshot + member flags + explicit cooldown state.
    cd=c.cooldown if type(c.cooldown) is rm.Observation else None
    av=tel.availability(d,s,as_of=now,catalog_revision=req.catalog_revision,policy_revision=k.policy_revision,
                        max_age_ms=p.availability_max_age_ms,cooldown=cd)
    av_status=_flag_status((d.detected,s.availability),now,p.availability_max_age_ms)
    av_reason=ReasonCode.RESOURCE_UNAVAILABLE if av_status is F else ReasonCode.AVAILABILITY_UNKNOWN
    if av.snapshot_freshness is not rm.Freshness.FRESH: av_status=U; av_reason=ReasonCode.SNAPSHOT_STALE
    elif av.cooldown.state is tel.CooldownState.ACTIVE: av_status=F; av_reason=ReasonCode.RESOURCE_UNAVAILABLE
    elif av.cooldown.state is tel.CooldownState.UNKNOWN or (av.cooldown.state is tel.CooldownState.NOT_APPLICABLE and d.key.kind in (rm.ResourceKind.MODEL_CLOUD,rm.ResourceKind.SPECIALIST)):
        if av_status is not F: av_status=U
    add(9,av_status,av_reason)
    # F10 and F11: recompute pure accepted projections; no caller result trusted.
    cs,cr=_capacity_binding(c,req); add(10,cs,cr)
    fs,fr=_cost_status(c,req); add(11,fs,fr)
    latency,lend,coherent=_latency(c,req); end(lend)
    deadline_est=None
    if not coherent: add(12,F,ReasonCode.DEMAND_MISMATCH)
    elif t.deadline is K.NOT_APPLICABLE: add(12,NA,ReasonCode.SATISFIED)
    elif t.deadline is K.UNKNOWN or latency is None or type(c.capacity_request) is not cap.CapacityRequest or type(c.capacity_request.demand.duration_ms) is not int:
        add(12,U,ReasonCode.LATENCY_UNKNOWN)
    else:
        deadline_est=max(latency.p95_ms*t.requests,c.capacity_request.demand.duration_ms)
        # Integer millisecond bound; percentiles are estimates, never guarantees.
        delta=_dt(t.deadline)-_dt(now); remaining_us=(delta.days*86400+delta.seconds)*1000000+delta.microseconds
        add(12,P if remaining_us>0 and deadline_est*1000<=remaining_us else F,ReasonCode.DEADLINE_INFEASIBLE)
        # Plan cannot be reused when the remaining time can no longer fit estimate.
        if remaining_us>0 and deadline_est*1000<=remaining_us:
            end(_timestamp((_dt(t.deadline)-timedelta(milliseconds=deadline_est)).isoformat()))
            if remaining_us==deadline_est*1000: filters[-1]=FilterResult('F12',F,ReasonCode.DEADLINE_INFEASIBLE)
    qs,qr,qscore,qstate,qunknown=_competency(c,req); add(13,qs,qr,True)
    if d.key in t.excluded_resources: add(14,F,ReasonCode.RESOURCE_EXCLUDED)
    elif type(d.model_family) is rm.ModelFamily and d.model_family.family_id in t.excluded_families: add(14,F,ReasonCode.FAMILY_EXCLUDED)
    elif (t.require_distinct_family or t.excluded_families) and d.key.kind in rm.MODEL_KINDS and type(d.model_family) is not rm.ModelFamily: add(14,U,ReasonCode.FAMILY_UNKNOWN)
    else: add(14,P)
    # Temporal bounds include every current input used for positive selection.
    if s.freshness_at(now) is rm.Freshness.FRESH: end(s.valid_until); end(_age_end(s,p.availability_max_age_ms))
    for o in (d.detected,d.qualified,d.permitted,s.availability,s.qualification,s.permission): obs_end(o,p.availability_max_age_ms)
    for o in (d.context_limit,d.output_limit): obs_end(o)
    for b in c.hardware_bindings: obs_end(getattr(s,_HARDWARE_FIELDS[b.metric]))
    if cd is not None: obs_end(cd,p.availability_max_age_ms)
    for obj in (c.demand_binding,c.capacity_estimate,c.cost):
        if obj is not K.UNKNOWN: end(obj.valid_until)
    end(k.valid_until)
    if type(c.pricing) is cap.Pricing:
        for line in c.pricing.lines: obs_end(line.tariff.price.amount)
    if type(s.tariff) is rm.Tariff: obs_end(s.tariff.price.amount)
    if type(s.cost_estimate) is rm.CostEstimate: obs_end(s.cost_estimate.amount)
    if type(t.deadline) is str: end(t.deadline)
    eligible=all(f.status in (P,NA) for f in filters)
    # Only these NA cases were established by the actual type/requirement checks.
    if eligible and not ends:
        eligible=False; filters[8]=FilterResult('F09',U,ReasonCode.SNAPSHOT_STALE)
    status=EligibilityStatus.ELIGIBLE if eligible else EligibilityStatus.INELIGIBLE if any(f.status is F for f in filters) else EligibilityStatus.UNDETERMINED
    reasons=tuple(f.reason for f in filters if f.status in (F,U) or f.reason is ReasonCode.OPTIONAL_UNKNOWN)
    comps=(); weighted=None; selection=None
    if eligible:
        l=0 if latency is None else max(0,10000*(policy.latency_reference_ms-latency.p95_ms)//policy.latency_reference_ms)
        h=min(10000,10000*c.capacity_estimate.repetitions//policy.headroom_reference_operations)
        lstate=K.ESTIMATED if latency is not None else K.NOT_APPLICABLE if c.latency_estimate is K.NOT_APPLICABLE and d.key.kind is rm.ResourceKind.TOOL else K.UNKNOWN
        def component(name,state,value):
            return ScoreComponent(name,state,value,ReasonCode.OPTIONAL_UNKNOWN if state is K.UNKNOWN else ReasonCode.OPTIONAL_NOT_APPLICABLE if state is K.NOT_APPLICABLE else ReasonCode.SATISFIED)
        comps=(component('Q',qstate,qscore),component('A',K.KNOWN,10000),component('L',lstate,l),component('C',K.KNOWN,10000),component('H',K.ESTIMATED,h))
        weighted=sum(w*x.normalized for w,x in zip(policy.weights_basis_points,comps))
        exact=(d.key.kind is rm.ResourceKind.TOOL and t.exact_deterministic and type(c.qualification) is QualificationEvidence and set(t.required_capabilities)<=set(c.qualification.deterministic_capabilities))
        selection=SelectionClass.EXACT_DETERMINISTIC if exact else SelectionClass.GENERAL_REASONING if d.key.kind in rm.LLM_KINDS else SelectionClass.SPECIALIZED_TOOL
    return CandidateAssessment(d.key,ref,status,tuple(filters),reasons,comps,weighted,selection,_evidence(c),min(ends) if ends else None,
                               latency.p50_ms if latency else None,latency.p95_ms if latency else None,deadline_est,qunknown)


def _safe_assess(c,req):
    try: return _assess(c,req)
    except (Error,OverflowError,TypeError,AttributeError,ValueError):
        # Malformed nested I2 output/provenance: never convert to eligibility.
        return CandidateAssessment(c.descriptor.key,ResourceRef.of(c.descriptor),EligibilityStatus.INELIGIBLE,
            (FilterResult('F01',F,ReasonCode.INVALID_INPUT),), (ReasonCode.INVALID_INPUT,),(),None,None,
            (('descriptor',rm.digest(c.descriptor)),('snapshot',rm.digest(c.snapshot))),None,None,None,None,())


def _global_failure(req):
    t,k,p,now=req.task_requirements,req.routing_constraints,req.ranking_policy,req.as_of
    if (k.mission_ref!=t.mission_id or not _fresh(k.observed_at,k.valid_until,now) or k.restricted is not True or k.free_only is not True or
        any(v is K.UNKNOWN for v in (k.allowed_resource_refs,k.allowed_destinations,k.allowed_capabilities,k.data_class,k.risk_class,t.data_class,t.risk_class,t.deadline)) or
        k.data_class!=t.data_class or k.risk_class!=t.risk_class): return ReasonCode.CONSTRAINT_DENIED
    if type(t.deadline) is str and t.deadline<=now: return ReasonCode.DEADLINE_INFEASIBLE
    if t.require_distinct_family and not t.excluded_families: return ReasonCode.FAMILY_UNKNOWN
    if t.selection_profile is not p.profile or not {q.dimension for q in t.quality_requirements}<=set(dict(p.competency_dimension_weights)):
        return ReasonCode.INVALID_POLICY
    if req.catalog_reference!=req.catalog.fingerprint(): return ReasonCode.IDENTITY_MISMATCH
    seen={}; snapshots={}; readings={}; counter_refs={}; scope_refs={}
    for c in req.candidates:
        if c.descriptor.key in seen and seen[c.descriptor.key]!=c: return ReasonCode.IDENTITY_MISMATCH
        if req.catalog.get(c.descriptor.key)!=c.descriptor: return ReasonCode.IDENTITY_MISMATCH
        seen[c.descriptor.key]=c
        if c.snapshot.snapshot_id in snapshots and snapshots[c.snapshot.snapshot_id]!=c.snapshot: return ReasonCode.IDENTITY_MISMATCH
        snapshots[c.snapshot.snapshot_id]=c.snapshot
        # Alternatives do not reserve or aggregate consumption. Nevertheless,
        # contradictory views of one common counter cannot support a decision.
        for pr in c.projections:
            counter=pr.counter
            content=(pr.limit,pr.consumed,pr.remaining,pr.outstanding,pr.basis,pr.policy_revision)
            key=(counter.layer,counter.counter_ref,counter.unit)
            if key in counter_refs and counter_refs[key]!=counter: return ReasonCode.IDENTITY_MISMATCH
            counter_refs[key]=counter
            if counter.scope is not None:
                scope_key=(counter.scope,counter.unit)
                if scope_key in scope_refs and scope_refs[scope_key]!=counter: return ReasonCode.IDENTITY_MISMATCH
                scope_refs[scope_key]=counter
            if counter in readings and readings[counter]!=content: return ReasonCode.INVALID_INPUT
            readings[counter]=content
    if set(seen)!={d.key for d in req.catalog.resources}: return ReasonCode.INVALID_INPUT
    return None


@dataclass(frozen=True, slots=True, init=False)
class RoutePlan:
    """Derived only from complete RoutingRequest; no constructor for ranked data.

    Frozen value, not a credential. A Python caller with arbitrary memory/code
    access is outside this value-contract boundary; I4 must revalidate inputs.
    """
    contract_version: str
    plan_id: str
    request_digest: str
    constraints_digest: str
    catalog_reference: str
    policy_revision: str
    policy_digest: str
    snapshot_refs: tuple[tuple[str,str],...]
    input_digest: str
    decision_status: DecisionStatus
    selected_resource: ResourceRef | None
    ranked_candidates: tuple[CandidateAssessment,...]
    candidate_assessments: tuple[CandidateAssessment,...]
    decision_reason: ReasonCode
    evaluated_at: str
    valid_until: str | None
    decision_digest: str
    informational_only: bool

    def __init__(self, request):
        req=rm.require(request,RoutingRequest,'complete routing request required')
        failure=_global_failure(req)
        # No ranking interface accepts precomputed CandidateAssessment objects.
        assessments=tuple(_safe_assess(c,req) for c in dict.fromkeys(req.candidates)) if failure is None else ()
        eligible=tuple(a for a in assessments if a.eligibility_status is EligibilityStatus.ELIGIBLE
                       and len(a.filter_results)==14 and all(f.status in (P,NA) for f in a.filter_results)
                       and type(a.resource_ref) is ResourceRef and a.weighted_score is not None and a.valid_until is not None and a.valid_until>req.as_of)
        def rank_key(a):
            return (0 if a.selection_class is SelectionClass.EXACT_DETERMINISTIC else 1,-a.weighted_score,-a.score_components[0].normalized,a.resource_key.sort_key())
        ranked=tuple(sorted(eligible,key=rank_key))
        if failure is not None: status=DecisionStatus.BLOCKED; reason=failure
        elif ranked:
            status=DecisionStatus.SELECTED; reason=ReasonCode.HIGHEST_RANK
            if len(ranked)>1:
                a,b=ranked[:2]
                if a.selection_class is SelectionClass.EXACT_DETERMINISTIC and b.selection_class is not SelectionClass.EXACT_DETERMINISTIC: reason=ReasonCode.DETERMINISTIC_PRIORITY
                elif a.weighted_score==b.weighted_score: reason=ReasonCode.COMPETENCY_TIE_BREAK if a.score_components[0].normalized!=b.score_components[0].normalized else ReasonCode.CANONICAL_TIE_BREAK
        elif not assessments or all(any(f.functional_mismatch for f in a.filter_results) for a in assessments):
            status=DecisionStatus.NO_CANDIDATE; reason=ReasonCode.NO_CANDIDATE
        else: status=DecisionStatus.BLOCKED; reason=ReasonCode.BLOCKED
        selected=ranked[0].resource_ref if ranked else None
        expires=min(a.valid_until for a in assessments if a.valid_until is not None) if ranked else None
        # All positive plans include the earliest applicable temporal evidence.
        data=dict(contract_version=VERSION,request_digest=req.task_requirements.request_digest,
                  constraints_digest=fingerprint(req.routing_constraints),catalog_reference=req.catalog_reference,
                  policy_revision=req.ranking_policy.policy_revision,policy_digest=req.ranking_policy.policy_digest,
                  snapshot_refs=tuple(sorted({(c.snapshot.snapshot_id,rm.digest(c.snapshot)) for c in req.candidates})),
                  input_digest=fingerprint(req),decision_status=status,selected_resource=selected,ranked_candidates=ranked,
                  candidate_assessments=assessments,decision_reason=reason,evaluated_at=req.as_of,valid_until=expires,informational_only=True)
        decision=rm.digest({'contract_version':VERSION,'type':'RoutePlan','value':{key:_record(v) for key,v in data.items()}})
        for key,value in data.items(): object.__setattr__(self,key,value)
        object.__setattr__(self,'decision_digest',decision); object.__setattr__(self,'plan_id','plan-'+decision)

    def current_at(self,as_of):
        return self.decision_status is DecisionStatus.SELECTED and _fresh(self.evaluated_at,self.valid_until,_timestamp(as_of))


def plan(request): return RoutePlan(request)


def rank_candidates(request):
    """Full validation/eligibility every time. Not a raw assessment sorter."""
    return plan(request).ranked_candidates


def evaluate_candidate(request,resource_key):
    rm.require(resource_key,rm.ResourceKey,'candidate key')
    return next((a for a in plan(request).candidate_assessments if a.resource_key==resource_key),None)
