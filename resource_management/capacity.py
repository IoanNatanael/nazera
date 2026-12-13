"""RM-I2 deterministic read-only projections of existing authority/ledger data.

No reservation, refund, polling, execution, persistence, route selection or approval.
Caller supplies authoritative projections and complete applicable constraints.
"""
from dataclasses import dataclass, fields
from enum import Enum
import re
import json
from .contracts import (ResourceKey, ResourceVersion, ResourceDescriptor, ResourceSnapshot,
                        QuotaScope, ScopeKind, Observation, QuotaObservation, Tariff, CostEstimate, ResourceKind,
                        KnowledgeState, Unit, Freshness, ContractError, MAX_INT, ReasonCode, SourceKind,
                        require, integer, identifier, tuple_of, utc_timestamp, canonical, hex_digest, digest, VERSION)

K = KnowledgeState

class CapacityStatus(str, Enum):
    SUFFICIENT = 'SUFFICIENT'
    INSUFFICIENT = 'INSUFFICIENT'
    UNKNOWN = 'UNKNOWN'
    NOT_APPLICABLE = 'NOT_APPLICABLE'

class Layer(str, Enum):
    GRANT = 'GRANT'
    LOCAL = 'LOCAL'
    PROVIDER = 'PROVIDER'
    SHARED = 'SHARED'

class AccountingBasis(str, Enum):
    INCLUDES_RESERVED_UNCERTAIN = 'INCLUDES_RESERVED_UNCERTAIN'
    EXCLUDES_RESERVED_UNCERTAIN = 'EXCLUDES_RESERVED_UNCERTAIN'
    UNKNOWN = 'UNKNOWN'

class LimitSemantics(str, Enum):
    GEMINI_CONFIGURED = 'GEMINI_CONFIGURED'
    EXTERNAL_CONFIGURED = 'EXTERNAL_CONFIGURED'
    EXPLICIT = 'EXPLICIT'


# Preserve the administrative meaning in an existing R1 metadata field.
_GEMINI_DISABLED_METHOD = 'gemini-configured-disabled-zero/1.0'
_GEMINI_REQUIRED_UNITS = (Unit.RPM, Unit.TPM, Unit.RPD)


def normalize_limit(value: int | None, unit: Unit, *, semantics: LimitSemantics,
                    source_ref: str, observed_at: str, valid_until: str | None,
                    source_kind: SourceKind) -> Observation:
    """Normalize B2's distinct zero conventions without reading any ledger.

    Gemini configured zero disables; external configured zero skips that local
    limiter in B2 and cannot establish either zero capacity or unlimited supply.
    Explicit reported zero (e.g. live remaining) means zero, never missing.
    """
    require(unit, Unit, 'unit'); require(semantics, LimitSemantics, 'limit semantics')
    require(source_kind, SourceKind, 'source kind')
    if unit not in dict(_COUNTER_METRIC):
        raise ContractError('counter unit')
    if semantics is not LimitSemantics.EXPLICIT and source_kind is not SourceKind.CONFIGURATION:
        raise ContractError('configured limit requires configuration source')
    if value is not None: integer(value, 'limit value')
    unknown = value is None or (value == 0 and semantics is LimitSemantics.EXTERNAL_CONFIGURED)
    disabled = value == 0 and semantics is LimitSemantics.GEMINI_CONFIGURED and unit in _GEMINI_REQUIRED_UNITS
    return Observation(None if unknown else value, unit, K.UNKNOWN if unknown else K.KNOWN,
                       source_kind, source_ref, observed_at, valid_until,
                       _GEMINI_DISABLED_METHOD if disabled else None,
                       ReasonCode.UNKNOWN_VALUE if unknown else ReasonCode.UNAVAILABLE if disabled else ReasonCode.NONE)


class Metric(str, Enum):
    REQUESTS = 'requests'
    ACTIONS = 'actions'
    CALLS = 'calls'
    INPUT_TOKENS = 'input_tokens'
    OUTPUT_TOKENS = 'output_tokens'
    TOTAL_TOKENS = 'total_tokens'
    NEURONS = 'neurons'
    DURATION = 'duration'
    ENERGY = 'energy'
    RAM = 'ram'
    VRAM = 'vram'
    CONCURRENCY = 'concurrency'

_METRIC_UNITS = tuple({Metric.REQUESTS: Unit.REQUESTS, Metric.ACTIONS: Unit.COUNT, Metric.CALLS: Unit.COUNT, Metric.INPUT_TOKENS: Unit.TOKENS,
                Metric.OUTPUT_TOKENS: Unit.TOKENS, Metric.TOTAL_TOKENS: Unit.TOKENS,
                Metric.NEURONS: Unit.NEURONS, Metric.DURATION: Unit.MILLISECONDS,
                Metric.ENERGY: Unit.MILLIWATT_HOURS, Metric.RAM: Unit.BYTES,
                Metric.VRAM: Unit.BYTES, Metric.CONCURRENCY: Unit.COUNT}.items())
_COUNTER_METRIC = tuple({Unit.REQUESTS: Metric.REQUESTS, Unit.RPM: Metric.REQUESTS,
                  Unit.RPD: Metric.REQUESTS, Unit.MONTHLY_CALLS: Metric.REQUESTS,
                  Unit.TOKENS: Metric.TOTAL_TOKENS, Unit.TPM: Metric.TOTAL_TOKENS,
                  Unit.TPD: Metric.TOTAL_TOKENS, Unit.NEURONS: Metric.NEURONS,
                  Unit.MILLISECONDS: Metric.DURATION, Unit.MILLIWATT_HOURS: Metric.ENERGY,
                  Unit.COUNT: None, Unit.BYTES: None}.items())


def metric_unit(metric: Metric) -> Unit:
    require(metric,Metric,'metric')
    return dict(_METRIC_UNITS)[metric]


def _sum(a,b):
    return integer(a+b, 'quantity overflow')


def _quantity(x):
    if x is K.UNKNOWN or x is K.NOT_APPLICABLE: return x
    return integer(x, 'demand quantity')


@dataclass(frozen=True, slots=True)
class ResourceDemand:
    resource: ResourceKey
    version: ResourceVersion
    settings_digest: str
    requests: int
    actions: int | KnowledgeState
    calls: int | KnowledgeState
    input_tokens: int | KnowledgeState
    output_tokens: int | KnowledgeState
    neurons: int | KnowledgeState
    duration_ms: int | KnowledgeState
    energy_mwh: int | KnowledgeState
    ram_bytes: int | KnowledgeState
    vram_bytes: int | KnowledgeState
    concurrency: int | KnowledgeState

    def __post_init__(self):
        require(self.resource, ResourceKey, 'resource'); require(self.version, ResourceVersion, 'version')
        hex_digest(self.settings_digest, 'settings digest')
        integer(self.requests, 'requests', 1)
        for x in (self.actions,self.calls,self.input_tokens,self.output_tokens,self.neurons,self.duration_ms,self.energy_mwh,
                  self.ram_bytes,self.vram_bytes,self.concurrency): _quantity(x)
        if type(self.input_tokens) is int and type(self.output_tokens) is int:
            _sum(self.input_tokens,self.output_tokens)

    def quantity(self, metric):
        require(metric, Metric, 'metric')
        if metric is Metric.TOTAL_TOKENS:
            a,b=self.input_tokens,self.output_tokens
            if type(a) is int and type(b) is int: return _sum(a,b)
            if a is K.NOT_APPLICABLE and b is K.NOT_APPLICABLE: return K.NOT_APPLICABLE
            return K.UNKNOWN
        return {Metric.REQUESTS:self.requests,Metric.ACTIONS:self.actions,Metric.CALLS:self.calls,Metric.INPUT_TOKENS:self.input_tokens,
                Metric.OUTPUT_TOKENS:self.output_tokens,Metric.NEURONS:self.neurons,
                Metric.DURATION:self.duration_ms,Metric.ENERGY:self.energy_mwh,
                Metric.RAM:self.ram_bytes,Metric.VRAM:self.vram_bytes,Metric.CONCURRENCY:self.concurrency}[metric]


def estimate_demand(descriptor: ResourceDescriptor, demand: ResourceDemand, *, as_of: str) -> CapacityStatus:
    """Validate exact descriptor binding and LLM input+output/context constraints."""
    require(descriptor, ResourceDescriptor, 'descriptor'); require(demand, ResourceDemand, 'demand')
    now=utc_timestamp(as_of)
    if (descriptor.key != demand.resource or descriptor.resource_version != demand.version
            or descriptor.settings_digest != demand.settings_digest):
        return CapacityStatus.UNKNOWN
    checks=((descriptor.context_limit,demand.quantity(Metric.TOTAL_TOKENS)),
            (descriptor.output_limit,demand.output_tokens))
    states=[]
    for obs,q in checks:
        if obs.knowledge_state is K.NOT_APPLICABLE and q is K.NOT_APPLICABLE and obs.current_at(now):
            continue
        if type(q) is not int or obs.knowledge_state is not K.KNOWN or not obs.current_at(now):
            states.append(CapacityStatus.UNKNOWN)
        elif q > obs.value: states.append(CapacityStatus.INSUFFICIENT)
        else: states.append(CapacityStatus.SUFFICIENT)
    return _status(states)


@dataclass(frozen=True, slots=True)
class CounterKey:
    layer: Layer
    counter_ref: str
    unit: Unit
    window_start: str
    window_end: str
    scope: QuotaScope | None = None

    def __post_init__(self):
        require(self.layer, Layer, 'layer'); identifier(self.counter_ref, 'counter reference')
        require(self.unit, Unit, 'unit')
        if self.unit not in dict(_COUNTER_METRIC): raise ContractError('unsupported counter unit')
        a,b=utc_timestamp(self.window_start),utc_timestamp(self.window_end)
        if a>=b: raise ContractError('invalid window')
        object.__setattr__(self,'window_start',a); object.__setattr__(self,'window_end',b)
        if self.layer in (Layer.PROVIDER,Layer.SHARED):
            require(self.scope,QuotaScope,'provider scope')
            if (self.layer is Layer.SHARED) != (self.scope.kind is ScopeKind.SHARED):
                raise ContractError('scope layer mismatch')
        elif self.scope is not None: raise ContractError('grant/local counter uses explicit counter ref')

    def sort_key(self):
        return (self.layer.value,self.counter_ref,self.unit.value,self.window_start,self.window_end,
                canonical(self.scope))


@dataclass(frozen=True, slots=True)
class Requirement:
    counter: CounterKey
    metric: Metric
    applicable: bool

    def __post_init__(self):
        require(self.counter,CounterKey,'counter'); require(self.metric,Metric,'metric')
        require(self.applicable,bool,'applicable')
        unit=self.counter.unit
        if unit is Unit.BYTES:
            if self.metric not in (Metric.RAM,Metric.VRAM): raise ContractError('byte counter metric')
        elif unit is Unit.COUNT:
            if self.metric not in (Metric.ACTIONS,Metric.CALLS,Metric.CONCURRENCY):
                raise ContractError('count counter metric')
            if self.metric in (Metric.ACTIONS,Metric.CALLS) and self.counter.layer not in (Layer.GRANT,Layer.LOCAL):
                raise ContractError('authority counter layer mismatch')
        elif dict(_COUNTER_METRIC)[unit] is not self.metric:
            raise ContractError('counter metric mismatch')


@dataclass(frozen=True, slots=True)
class SnapshotContext:
    """Immutable provenance of a snapshot-derived quota projection, not a grant."""
    snapshot_id: str
    snapshot_digest: str
    resource: ResourceKey
    resource_version: ResourceVersion
    settings_digest: str
    catalog_revision: str
    policy_revision: str
    observed_at: str
    valid_until: str

    def __post_init__(self):
        identifier(self.snapshot_id,'snapshot id'); hex_digest(self.snapshot_digest,'snapshot digest')
        require(self.resource,ResourceKey,'snapshot resource')
        require(self.resource_version,ResourceVersion,'snapshot resource version')
        hex_digest(self.settings_digest,'settings digest')
        identifier(self.catalog_revision,'catalog revision'); identifier(self.policy_revision,'policy revision')
        at,expiry=utc_timestamp(self.observed_at),utc_timestamp(self.valid_until)
        if at>=expiry: raise ContractError('invalid snapshot interval')
        object.__setattr__(self,'observed_at',at); object.__setattr__(self,'valid_until',expiry)

    def identity(self):
        return (self.resource,self.resource_version,self.settings_digest)


@dataclass(frozen=True, slots=True)
class QuotaProjection:
    counter: CounterKey
    limit: Observation
    consumed: Observation
    remaining: Observation
    outstanding: Observation
    basis: AccountingBasis
    policy_revision: str
    snapshot_context: SnapshotContext | None = None

    def __post_init__(self):
        require(self.counter,CounterKey,'counter'); require(self.basis,AccountingBasis,'accounting basis')
        identifier(self.policy_revision,'policy revision')
        for x in (self.limit,self.consumed,self.remaining,self.outstanding):
            require(x,Observation,'quota observation')
            if x.unit is not self.counter.unit: raise ContractError('quota unit mismatch')

        if self.snapshot_context is not None:
            ctx=require(self.snapshot_context,SnapshotContext,'snapshot context')
            if (ctx.policy_revision!=self.policy_revision or self.counter.scope is None
                    or self.counter.scope.provider_id!=ctx.resource.provider_id
                    or (self.counter.scope.model is not None and self.counter.scope.model!=ctx.resource)
                    or any(o.observed_at>ctx.observed_at for o in (self.limit,self.consumed,self.remaining))):
                raise ContractError('snapshot context mismatch')
        if self.limit.method_revision==_GEMINI_DISABLED_METHOD:
            if (self.counter.scope is None or self.counter.scope.provider_id!='gemini'
                    or self.counter.unit not in _GEMINI_REQUIRED_UNITS
                    or self.limit.source_kind is not SourceKind.CONFIGURATION
                    or self.limit.knowledge_state is not K.KNOWN or self.limit.value!=0
                    or self.limit.reason_code is not ReasonCode.UNAVAILABLE):
                raise ContractError('invalid Gemini disabled-zero projection')

    @classmethod
    def from_quota(cls,counter,quota,*,outstanding,basis,policy_revision,snapshot_context=None):
        require(counter,CounterKey,'counter'); require(quota,QuotaObservation,'quota')
        if counter.scope != quota.scope: raise ContractError('scope mismatch')
        return cls(counter,quota.limit,quota.consumed,quota.remaining,outstanding,basis,policy_revision,snapshot_context)


def projection_from_snapshot(descriptor: ResourceDescriptor, snapshot: ResourceSnapshot,
                             counter: CounterKey, *, outstanding: Observation,
                             basis: AccountingBasis, as_of: str, catalog_revision: str,
                             policy_revision: str) -> QuotaProjection | None:
    """Pure extraction from accepted R1 snapshot; stale/foreign data yields no projection."""
    require(descriptor,ResourceDescriptor,'descriptor'); require(snapshot,ResourceSnapshot,'snapshot')
    require(counter,CounterKey,'counter'); require(outstanding,Observation,'outstanding')
    require(basis,AccountingBasis,'accounting basis')
    now=utc_timestamp(as_of); identifier(catalog_revision,'catalog revision'); identifier(policy_revision,'policy revision')
    if (descriptor.key!=snapshot.resource or type(descriptor.resource_version) is not ResourceVersion
            or descriptor.resource_version!=snapshot.resource_version or snapshot.catalog_revision!=catalog_revision
            or snapshot.policy_revision!=policy_revision or snapshot.freshness_at(now) is not Freshness.FRESH
            or counter.scope not in descriptor.quota_scopes): return None
    for q in snapshot.quotas:
        if q.scope==counter.scope and q.limit.unit is counter.unit:
            context=SnapshotContext(snapshot.snapshot_id,digest(snapshot),snapshot.resource,snapshot.resource_version,
                                    descriptor.settings_digest,snapshot.catalog_revision,snapshot.policy_revision,
                                    snapshot.observed_at,snapshot.valid_until)
            return QuotaProjection.from_quota(counter,q,outstanding=outstanding,basis=basis,
                                               policy_revision=policy_revision,snapshot_context=context)
    return None


@dataclass(frozen=True, slots=True)
class CapacityRequest:
    descriptor: ResourceDescriptor
    demand: ResourceDemand
    requirements: tuple[Requirement,...]
    catalog_revision: str
    policy_revision: str
    scope_inventory_complete: bool

    def __post_init__(self):
        require(self.descriptor,ResourceDescriptor,'descriptor'); require(self.demand,ResourceDemand,'demand')
        tuple_of(self.requirements,Requirement,'requirements')
        identifier(self.catalog_revision,'catalog revision'); identifier(self.policy_revision,'policy revision')
        require(self.scope_inventory_complete,bool,'scope inventory complete')
        if (self.descriptor.key!=self.demand.resource or self.descriptor.resource_version!=self.demand.version
                or self.descriptor.settings_digest!=self.demand.settings_digest):
            raise ContractError('request identity mismatch')
        keys=[x.counter for x in self.requirements]
        if len(set(keys))!=len(keys): raise ContractError('duplicate counter requirement')
        # Every declared scope is represented. Scope discovery/completeness beyond
        # this descriptor and host requirement set is the host's responsibility.
        scopes={x.counter.scope for x in self.requirements if x.counter.scope is not None}
        if scopes!=set(self.descriptor.quota_scopes): raise ContractError('missing or foreign quota scope')
        layers={x.counter.layer for x in self.requirements}
        if not {Layer.GRANT,Layer.LOCAL}<=layers: raise ContractError('missing grant/local constraint')
        if not any(x.applicable for x in self.requirements if x.counter.layer is Layer.GRANT):
            raise ContractError('grant must constrain request')
        object.__setattr__(self,'requirements',tuple(sorted(self.requirements,key=lambda x:x.counter.sort_key())))


@dataclass(frozen=True, slots=True)
class CounterAssessment:
    counter: CounterKey
    demand: int | KnowledgeState
    available: int | KnowledgeState
    status: CapacityStatus
    repetitions: int | None
    reason: str
    snapshot_context: SnapshotContext | None = None


@dataclass(frozen=True, slots=True)
class CapacityEstimate:
    status: CapacityStatus
    counters: tuple[CounterAssessment,...]
    repetitions: int | None
    context_status: CapacityStatus
    as_of: str
    valid_until: str | None
    catalog_revision: str
    policy_revision: str


def _status(states):
    if CapacityStatus.INSUFFICIENT in states: return CapacityStatus.INSUFFICIENT
    if CapacityStatus.UNKNOWN in states: return CapacityStatus.UNKNOWN
    if CapacityStatus.SUFFICIENT in states: return CapacityStatus.SUFFICIENT
    return CapacityStatus.NOT_APPLICABLE


def _usable(o,now): return o.knowledge_state is K.KNOWN and o.current_at(now)


def _available(p,now,applicable,policy_revision,catalog_revision,request_identities):
    if p is None: return K.UNKNOWN,'MISSING_COUNTER'
    if p.policy_revision!=policy_revision: return K.UNKNOWN,'POLICY_MISMATCH'
    if not p.counter.window_start<=now<p.counter.window_end: return K.UNKNOWN,'WINDOW_INACTIVE'
    ctx=p.snapshot_context
    if ctx is not None:
        if ctx.catalog_revision!=catalog_revision or request_identities!={ctx.identity()}:
            return K.UNKNOWN,'SNAPSHOT_CONTEXT_MISMATCH'
        if not ctx.observed_at<=now<ctx.valid_until:
            return K.UNKNOWN,'SNAPSHOT_INACTIVE'
    values=(p.limit,p.consumed,p.remaining)
    # The two known quantities claim the same counter/basis. An incoherent
    # projection cannot become coherent just by aging out one observation.
    # Reject, rather than deducting the included amount a second time.
    if (p.basis is AccountingBasis.INCLUDES_RESERVED_UNCERTAIN
            and p.consumed.knowledge_state is K.KNOWN and p.outstanding.knowledge_state is K.KNOWN
            and p.outstanding.value>p.consumed.value):
        return K.UNKNOWN,'ACCOUNTING_BASIS_CONTRADICTION'
    # A configured disabled Gemini model is not a mathematically zero demand.
    if p.limit.method_revision==_GEMINI_DISABLED_METHOD:
        if _usable(p.limit,now) and p.limit.observed_at>=p.counter.window_start:
            return 0,'GEMINI_DISABLED_ZERO'
        return K.UNKNOWN,'UNCONFIRMED_GEMINI_CONFIGURATION'
    if not applicable:
        if all(x.knowledge_state is K.NOT_APPLICABLE and x.current_at(now) for x in values+(p.outstanding,)):
            return K.NOT_APPLICABLE,'EXPLICIT_NOT_APPLICABLE'
        return K.UNKNOWN,'APPLICABILITY_CONFLICT'
    # Known zero upper bounds prove zero capacity even if consumption is unknown.
    if any(_usable(x,now) and x.observed_at>=p.counter.window_start and x.value==0 for x in (p.limit,p.remaining)):
        return 0,'ZERO_UPPER_BOUND'
    if p.basis is AccountingBasis.UNKNOWN or not all(_usable(x,now) for x in values):
        return K.UNKNOWN,'UNCONFIRMED_COUNTER'
    # Counters must refer to the current window; stale observations cannot be used.
    if any(x.observed_at < p.counter.window_start for x in values): return K.UNKNOWN,'COUNTER_WINDOW_MISMATCH'
    n=min(max(0,p.limit.value-p.consumed.value),p.remaining.value)
    if p.basis is AccountingBasis.EXCLUDES_RESERVED_UNCERTAIN:
        if not _usable(p.outstanding,now) or p.outstanding.observed_at<p.counter.window_start:
            return K.UNKNOWN,'UNCONFIRMED_OUTSTANDING'
        n=max(0,n-p.outstanding.value)
    return n,'CONSERVATIVE_INTERSECTION'


def estimate_capacity(requests: tuple[CapacityRequest,...], projections: tuple[QuotaProjection,...], *,
                      as_of: str, catalog_revision: str, policy_revision: str) -> CapacityEstimate:
    """Evaluate one batch against every supplied constraint; aggregate shared demand once per counter.

    A sufficient result is not a lease; real authority and quota reservation are mandatory.
    No numeric value is manufactured for missing or stale limits.
    """
    tuple_of(requests,CapacityRequest,'requests'); tuple_of(projections,QuotaProjection,'projections')
    if not requests: raise ContractError('empty capacity request')
    now=utc_timestamp(as_of); readings={}; bindings={}; totals={}; contexts=[]; identities={}
    identifier(catalog_revision,'catalog revision'); identifier(policy_revision,'policy revision')
    for p in projections:
        if p.counter in readings and readings[p.counter]!=p: raise ContractError('conflicting counter projections')
        readings[p.counter]=p
    if any(r.catalog_revision!=catalog_revision or r.policy_revision!=policy_revision for r in requests):
        return CapacityEstimate(CapacityStatus.UNKNOWN,(),None,CapacityStatus.UNKNOWN,now,None,catalog_revision,policy_revision)
    for r in requests:
        contexts.append(estimate_demand(r.descriptor,r.demand,as_of=now))
        if (not r.scope_inventory_complete
                or (r.descriptor.key.kind in (ResourceKind.MODEL_CLOUD,ResourceKind.SPECIALIST)
                    and not any(x.counter.scope is not None and x.applicable for x in r.requirements))):
            contexts.append(CapacityStatus.UNKNOWN)
        for req in r.requirements:
            c=req.counter
            identities.setdefault(c,set()).add((r.demand.resource,r.demand.version,r.demand.settings_digest))
            # Same ledger reference and unit cannot identify contradictory active counters.
            ref=(c.layer,c.counter_ref,c.unit)
            if ref in bindings and bindings[ref][0]!=c: raise ContractError('conflicting counter identity/window')
            if ref in bindings and bindings[ref][1:]!=(req.metric,req.applicable): raise ContractError('conflicting counter semantics')
            bindings[ref]=(c,req.metric,req.applicable)
            q=r.demand.quantity(req.metric)
            if not req.applicable:
                q=K.NOT_APPLICABLE
            prior=totals.get(c)
            if prior is None: totals[c]=q
            elif type(prior) is int and type(q) is int: totals[c]=_sum(prior,q)
            elif prior is K.NOT_APPLICABLE and q is K.NOT_APPLICABLE: totals[c]=K.NOT_APPLICABLE
            else: totals[c]=K.UNKNOWN
    # Prevent same scope/unit being aliased to multiple independent counters in the batch.
    scope_keys={}
    for c in totals:
        if c.scope is not None:
            k=(c.scope,c.unit)
            if k in scope_keys and scope_keys[k]!=c: raise ContractError('quota scope alias conflict')
            scope_keys[k]=c
    results=[]
    for c,q in sorted(totals.items(),key=lambda x:x[0].sort_key()):
        applicable=bindings[(c.layer,c.counter_ref,c.unit)][2]
        p=readings.get(c)
        n,reason=_available(p,now,applicable,policy_revision,catalog_revision,identities[c])
        repeats=None
        if reason=='GEMINI_DISABLED_ZERO': s=CapacityStatus.INSUFFICIENT; repeats=0
        elif n is K.NOT_APPLICABLE and q is K.NOT_APPLICABLE: s=CapacityStatus.NOT_APPLICABLE
        elif type(n) is not int or type(q) is not int: s=CapacityStatus.UNKNOWN
        elif n<q: s=CapacityStatus.INSUFFICIENT; repeats=n//q
        else: s=CapacityStatus.SUFFICIENT; repeats=n//q if q else None
        results.append(CounterAssessment(c,q,n,s,repeats,reason,p.snapshot_context if p is not None else None))
    context=_status(contexts); status=_status([context]+[x.status for x in results])
    bounded=[x.repetitions for x in results if x.repetitions is not None]
    # A finite upper bound is not exact capacity when another constraint is unknown.
    repeats=min(bounded) if bounded and status is not CapacityStatus.UNKNOWN else None
    if status is CapacityStatus.SUFFICIENT and not bounded:
        status=CapacityStatus.UNKNOWN
    if status is CapacityStatus.INSUFFICIENT: repeats=0
    expiry=None
    if status is CapacityStatus.SUFFICIENT:
        deadlines=[]
        for r in requests:
            deadlines.extend((r.descriptor.context_limit.valid_until,r.descriptor.output_limit.valid_until))
        for c in totals:
            p=readings[c]; deadlines.append(c.window_end)
            if p.snapshot_context is not None: deadlines.append(p.snapshot_context.valid_until)
            deadlines.extend(x.valid_until for x in (p.limit,p.consumed,p.remaining))
            if (p.basis is AccountingBasis.EXCLUDES_RESERVED_UNCERTAIN or not bindings[(c.layer,c.counter_ref,c.unit)][2]
                    or (p.basis is AccountingBasis.INCLUDES_RESERVED_UNCERTAIN and _usable(p.outstanding,now)
                        and p.outstanding.observed_at>=c.window_start)):
                deadlines.append(p.outstanding.valid_until)
        if deadlines and all(x is not None and x>now for x in deadlines):
            expiry=min(deadlines)
        else:
            # Never produce a reusable unbounded positive projection.
            status=CapacityStatus.UNKNOWN; repeats=None
    return CapacityEstimate(status,tuple(results),repeats,context,now,expiry,catalog_revision,policy_revision)


def decimal_price_to_micros(value: str) -> int:
    """Convert exact decimal currency amount, rounding any positive fraction up.

    This is a conservative estimate, not a financial charge. No exponent/float input.
    """
    if type(value) is not str or re.fullmatch(r'[0-9]{1,16}(?:\.[0-9]{1,18})?',value) is None:
        raise ContractError('decimal price syntax')
    whole,_,fraction=value.partition('.')
    denominator=10**len(fraction)
    numerator=(int(whole)*denominator+int(fraction or '0'))*1000000
    return integer((numerator+denominator-1)//denominator,'microprice overflow')


class FreeStatus(str,Enum):
    CONFIRMED_FREE='CONFIRMED_FREE'
    NOT_FREE='NOT_FREE'
    UNKNOWN='UNKNOWN'


@dataclass(frozen=True, slots=True)
class TariffLine:
    metric: Metric
    tariff: Tariff
    def __post_init__(self):
        require(self.metric,Metric,'billing metric'); require(self.tariff,Tariff,'tariff')
        if self.metric in (Metric.RAM,Metric.VRAM,Metric.CONCURRENCY,Metric.ACTIONS,Metric.CALLS) or self.tariff.per_unit is not metric_unit(self.metric):
            raise ContractError('billing metric/unit mismatch')


@dataclass(frozen=True, slots=True)
class Pricing:
    resource: ResourceKey
    version: ResourceVersion
    settings_digest: str
    catalog_revision: str
    policy_revision: str
    source_ref: str
    lines: tuple[TariffLine,...]
    def __post_init__(self):
        require(self.resource,ResourceKey,'resource'); require(self.version,ResourceVersion,'version')
        hex_digest(self.settings_digest,'settings digest')
        for x in (self.catalog_revision,self.policy_revision,self.source_ref): identifier(x,'pricing reference')
        tuple_of(self.lines,TariffLine,'tariffs')
        metrics={x.metric for x in self.lines}
        if len(metrics)!=len(self.lines) or (Metric.TOTAL_TOKENS in metrics and metrics & {Metric.INPUT_TOKENS,Metric.OUTPUT_TOKENS}):
            raise ContractError('duplicate or overlapping tariff dimensions')
        object.__setattr__(self,'lines',tuple(sorted(self.lines,key=lambda x:x.metric.value)))


@dataclass(frozen=True, slots=True)
class MonetaryAmount:
    currency: str
    state: KnowledgeState
    amount_micros: int | None
    numeric_subtotal_micros: int


@dataclass(frozen=True, slots=True)
class CostProjection:
    state: KnowledgeState
    amounts: tuple[MonetaryAmount,...]
    free_only: FreeStatus
    missing_metrics: tuple[Metric,...]
    as_of: str
    valid_until: str | None


def estimate_cost(demand: ResourceDemand, pricing: Pricing, *, required_metrics: tuple[Metric,...],
                  catalog_revision: str, policy_revision: str, as_of: str) -> CostProjection:
    """Calculate ceil(quantity * integer microprice / tariff denominator) per billing line.

    Free-only requires a complete, current, known zero tariff for every required line.
    A zero demand under a positive tariff is not confirmed free. Currency totals are separate.
    """
    require(demand,ResourceDemand,'demand'); require(pricing,Pricing,'pricing')
    tuple_of(required_metrics,Metric,'required metrics'); now=utc_timestamp(as_of)
    identifier(catalog_revision,'catalog revision'); identifier(policy_revision,'policy revision')
    expected=set(required_metrics)
    if not expected or expected & {Metric.RAM,Metric.VRAM,Metric.CONCURRENCY,Metric.ACTIONS,Metric.CALLS} or len(expected)!=len(required_metrics) or (Metric.TOTAL_TOKENS in expected and expected & {Metric.INPUT_TOKENS,Metric.OUTPUT_TOKENS}):
        raise ContractError('explicit nonoverlapping billing coverage required')
    if (pricing.resource!=demand.resource or pricing.version!=demand.version or pricing.settings_digest!=demand.settings_digest or
        pricing.catalog_revision!=catalog_revision or pricing.policy_revision!=policy_revision):
        return CostProjection(K.UNKNOWN,(),FreeStatus.UNKNOWN,tuple(sorted(expected,key=lambda x:x.value)),now,None)
    actual={x.metric for x in pricing.lines}
    if actual-expected: raise ContractError('unexpected billing dimension')
    missing=expected-actual; totals={}; unknown=set(); positive=False; uncertain=False
    for line in pricing.lines:
        t=line.tariff; o=t.price.amount; q=demand.quantity(line.metric); cur=t.price.currency
        totals.setdefault(cur,0)
        if o.current_at(now) and o.knowledge_state is K.KNOWN and o.value>0: positive=True
        if type(q) is not int or not o.current_at(now) or o.knowledge_state not in (K.KNOWN,K.ESTIMATED):
            unknown.add(cur); missing.add(line.metric); uncertain=True; continue
        if o.knowledge_state is K.ESTIMATED: uncertain=True
        amount=(q*o.value+t.per_quantity-1)//t.per_quantity
        totals[cur]=_sum(totals[cur],integer(amount,'cost overflow'))
    amounts=tuple(MonetaryAmount(c,K.UNKNOWN if c in unknown or missing else K.ESTIMATED,
                      None if c in unknown or missing else n,n) for c,n in sorted(totals.items()))
    state=K.UNKNOWN if missing else K.ESTIMATED
    free=FreeStatus.NOT_FREE if (positive or (demand.resource.provider_id=='openrouter' and not demand.resource.native_id.endswith(':free'))) else FreeStatus.UNKNOWN if (missing or uncertain) else FreeStatus.CONFIRMED_FREE
    expiry=min(x.tariff.price.amount.valid_until for x in pricing.lines) if not missing else None
    return CostProjection(state,amounts,free,tuple(sorted(missing,key=lambda x:x.value)),now,expiry)


class ChargeState(str,Enum):
    SETTLED='SETTLED'
    RESERVED='RESERVED'
    UNCERTAIN='UNCERTAIN'


@dataclass(frozen=True, slots=True)
class ChargeProjection:
    ledger_ref: str
    charge_ref: str
    state: ChargeState
    amount: CostEstimate
    def __post_init__(self):
        identifier(self.ledger_ref,'ledger reference'); identifier(self.charge_ref,'charge reference')
        require(self.state,ChargeState,'charge state'); require(self.amount,CostEstimate,'charge amount')


@dataclass(frozen=True, slots=True)
class ChargeSummary:
    currency: str
    state: ChargeState
    knowledge_state: KnowledgeState
    amount_micros: int | None
    numeric_subtotal_micros: int


def summarize_charges(charges: tuple[ChargeProjection,...], *, as_of: str) -> tuple[ChargeSummary,...]:
    """Deduplicate exact ledger records, reject conflicts, never treat reservations as settled.

    Historical immutable records are not a current tariff; unknown/estimated amounts
    remain explicit. No mutations, refunds, replay, or cross-currency totals.
    """
    tuple_of(charges,ChargeProjection,'charges'); now=utc_timestamp(as_of); seen={}; totals={}; unknown=set(); estimates=set()
    for c in charges:
        key=(c.ledger_ref,c.charge_ref)
        if key in seen:
            if seen[key]!=c: raise ContractError('conflicting charge projection')
            continue
        seen[key]=c; group=(c.amount.currency,c.state); totals.setdefault(group,0); o=c.amount.amount
        if o.observed_at>now or o.knowledge_state not in (K.KNOWN,K.ESTIMATED): unknown.add(group)
        else:
            totals[group]=_sum(totals[group],o.value)
            if o.knowledge_state is K.ESTIMATED: estimates.add(group)
    return tuple(ChargeSummary(cur,s,K.UNKNOWN if (cur,s) in unknown else K.ESTIMATED if (cur,s) in estimates else K.KNOWN,
                None if (cur,s) in unknown else n,n) for (cur,s),n in sorted(totals.items(),key=lambda x:(x[0][0],x[0][1].value)))


def contract_record(value):
    """Explicit serializable projection for I2 values; R1 canonical is unchanged."""
    if type(value) in (CapacityStatus,Layer,AccountingBasis,LimitSemantics,Metric,FreeStatus,ChargeState):
        return value.value
    if type(value) in (ResourceDemand,CounterKey,Requirement,SnapshotContext,QuotaProjection,CapacityRequest,
                       CounterAssessment,CapacityEstimate,TariffLine,Pricing,MonetaryAmount,
                       CostProjection,ChargeProjection,ChargeSummary):
        return {f.name:contract_record(getattr(value,f.name)) for f in fields(value)}
    if type(value) is tuple:
        return [contract_record(x) for x in value]
    return json.loads(canonical(value))


def fingerprint(value):
    return digest({'version':VERSION,'contract':type(value).__name__,'value':contract_record(value)})
