"""Pure, immutable RM-I1 value contracts; no operational authority.

Numeric quantities use integer base units. Unknown and not applicable have
no numeric value. No clocks, environment reads or external dependencies.
"""
from dataclasses import dataclass, fields
from datetime import datetime
from enum import Enum
import hashlib
import json
import re

VERSION = 'rm/1.0'
REASON_CODE_VERSION = VERSION
MAX_INT = 2**53 - 1
MAX_ITEMS = 4096
MAX_SCORE = 10000  # basis points, 0..100 percent

class ContractError(ValueError):
    pass

class KnowledgeState(str, Enum):
    KNOWN = 'KNOWN'
    ESTIMATED = 'ESTIMATED'
    UNKNOWN = 'UNKNOWN'
    NOT_APPLICABLE = 'NOT_APPLICABLE'

class ResourceKind(str, Enum):
    MODEL_LOCAL = 'MODEL_LOCAL'
    MODEL_CLOUD = 'MODEL_CLOUD'
    SPECIALIST = 'SPECIALIST'
    TOOL = 'TOOL'

MODEL_KINDS = frozenset((ResourceKind.MODEL_LOCAL, ResourceKind.MODEL_CLOUD, ResourceKind.SPECIALIST))
LLM_KINDS = frozenset((ResourceKind.MODEL_LOCAL, ResourceKind.MODEL_CLOUD))

class Unit(str, Enum):
    BOOLEAN = 'boolean'
    COUNT = 'count'
    REQUESTS = 'requests'
    TOKENS = 'tokens'
    BYTES = 'bytes'
    MILLISECONDS = 'ms'
    COST_MICROS = 'cost_micros'
    NEURONS = 'neurons'
    MILLIWATT_HOURS = 'mWh'
    BASIS_POINTS = 'basis_points'
    RPM = 'rpm'
    TPM = 'tpm'
    RPD = 'rpd'
    TPD = 'tpd'
    MONTHLY_CALLS = 'monthly_calls'

class ScopeKind(str, Enum):
    PROVIDER = 'provider'
    MODEL = 'model'
    SHARED = 'shared'


class SourceKind(str, Enum):
    CONFIGURATION = 'CONFIGURATION'
    LEDGER = 'LEDGER'
    CATALOG = 'CATALOG'
    API = 'API'
    MEASUREMENT = 'MEASUREMENT'
    BENCHMARK = 'BENCHMARK'


class ReasonCode(str, Enum):
    """Vocabulary of rm/1.0; extensions require explicit contract revision."""
    NONE = 'NONE'
    UNKNOWN_VALUE = 'UNKNOWN_VALUE'
    NOT_APPLICABLE = 'NOT_APPLICABLE'
    UNAVAILABLE = 'UNAVAILABLE'
    NOT_REPORTED = 'NOT_REPORTED'
    NOT_QUALIFIED = 'NOT_QUALIFIED'
    NOT_PERMITTED = 'NOT_PERMITTED'
    UNAPPROVED = 'UNAPPROVED'
    IDENTITY_MISMATCH = 'IDENTITY_MISMATCH'
    SUITE_MISMATCH = 'SUITE_MISMATCH'
    COMPATIBILITY_UNKNOWN = 'COMPATIBILITY_UNKNOWN'
    MISSING_DIMENSION = 'MISSING_DIMENSION'
    APPROVED_EXACT_PROFILE = 'APPROVED_EXACT_PROFILE'


class Freshness(str, Enum):
    FRESH = 'FRESH'
    FUTURE = 'FUTURE'
    EXPIRED = 'EXPIRED'
    UNKNOWN = 'UNKNOWN'


class AdministrativeState(str, Enum):
    ENABLED = 'ENABLED'
    DISABLED = 'DISABLED'
    UNKNOWN = 'UNKNOWN'


def require(value, cls, label):
    if type(value) is not cls:
        raise ContractError(label)
    return value


def integer(value, label, low=0, high=MAX_INT):
    if type(value) is not int or not low <= value <= high:
        raise ContractError(label)
    return value


def identifier(value, label, *, provider=False):
    pattern = r'[a-z0-9][a-z0-9_.-]{0,63}' if provider else r'[A-Za-z0-9@][A-Za-z0-9@._:/+\-]{0,199}'
    if type(value) is not str or re.fullmatch(pattern, value) is None:
        raise ContractError(label)
    return value


def hex_digest(value, label):
    if type(value) is not str or re.fullmatch(r'[0-9a-f]{64}', value) is None:
        raise ContractError(label)
    return value


def tuple_of(value, cls, label):
    if type(value) is not tuple or len(value) > MAX_ITEMS or any(type(x) is not cls for x in value):
        raise ContractError(label)
    return value


@dataclass(frozen=True, slots=True)
class ResourceKey:
    kind: ResourceKind
    provider_id: str
    native_id: str

    def __post_init__(self):
        require(self.kind, ResourceKind, 'kind')
        identifier(self.provider_id, 'provider_id', provider=True)
        identifier(self.native_id, 'native_id')

    def sort_key(self):
        return self.kind.value, self.provider_id, self.native_id


def utc_timestamp(value):
    """Validate UTC ISO 8601 with explicit timezone; normalize equivalent spellings.

    Precision is at most microseconds. Never reads the system clock.
    """
    if type(value) is not str or re.fullmatch(
            r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|\+00:00)', value) is None:
        raise ContractError('UTC ISO 8601 timestamp required')
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError as exc:
        raise ContractError('invalid timestamp') from exc
    return parsed.isoformat(timespec='microseconds').replace('+00:00', 'Z')


def _temporal(observed_at, valid_until):
    observed_at = utc_timestamp(observed_at)
    if valid_until is not None:
        valid_until = utc_timestamp(valid_until)
        if valid_until <= observed_at:
            raise ContractError('expiry must follow observation')
    return observed_at, valid_until


def _freshness(observed_at, valid_until, as_of):
    as_of = utc_timestamp(as_of)
    if as_of < observed_at:
        return Freshness.FUTURE
    if valid_until is None:
        return Freshness.UNKNOWN
    return Freshness.FRESH if as_of < valid_until else Freshness.EXPIRED


def _reference(value, label, *, not_applicable=False):
    # References are sanitized opaque IDs supplied by the caller, not credentials
    # or paths to be opened. Syntax validation does not establish provenance.
    if value is KnowledgeState.UNKNOWN or (not_applicable and value is KnowledgeState.NOT_APPLICABLE):
        return value
    return identifier(value, label)


def _digest_or_unknown(value, label):
    return value if value is KnowledgeState.UNKNOWN else hex_digest(value, label)


@dataclass(frozen=True, slots=True)
class ResourceVersion:
    revision: str
    config_digest: str
    adapter_revision: str

    def __post_init__(self):
        identifier(self.revision, 'resource revision')
        hex_digest(self.config_digest, 'resource configuration digest')
        identifier(self.adapter_revision, 'adapter revision')


def _version(value):
    if value is not KnowledgeState.UNKNOWN:
        require(value, ResourceVersion, 'resource version or explicit UNKNOWN')
    return value


@dataclass(frozen=True, slots=True)
class ModelFamily:
    family_id: str
    revision: str
    source_ref: str

    def __post_init__(self):
        identifier(self.family_id, 'model family')
        identifier(self.revision, 'family mapping revision')
        identifier(self.source_ref, 'family source reference')


@dataclass(frozen=True, slots=True)
class RouteMapping:
    destination: str
    revision: str

    def __post_init__(self):
        identifier(self.destination, 'route destination')
        identifier(self.revision, 'route mapping revision')


@dataclass(frozen=True, slots=True)
class Observation:
    value: int | bool | None
    unit: Unit
    knowledge_state: KnowledgeState
    source_kind: SourceKind
    source_ref: str
    observed_at: str
    valid_until: str | None
    method_revision: str | None
    reason_code: ReasonCode
    reason_code_version: str = REASON_CODE_VERSION

    def __post_init__(self):
        require(self.knowledge_state, KnowledgeState, 'knowledge state')
        require(self.unit, Unit, 'unit')
        require(self.source_kind, SourceKind, 'source kind')
        identifier(self.source_ref, 'source reference')
        require(self.reason_code, ReasonCode, 'reason code')
        if type(self.reason_code_version) is not str or self.reason_code_version != REASON_CODE_VERSION:
            raise ContractError('reason code version')
        at, expiry = _temporal(self.observed_at, self.valid_until)
        object.__setattr__(self, 'observed_at', at)
        object.__setattr__(self, 'valid_until', expiry)
        if self.method_revision is not None:
            identifier(self.method_revision, 'method revision')
        if self.knowledge_state is KnowledgeState.ESTIMATED and self.method_revision is None:
            raise ContractError('estimate requires method revision')
        if self.knowledge_state in (KnowledgeState.UNKNOWN, KnowledgeState.NOT_APPLICABLE):
            if self.value is not None or self.reason_code is ReasonCode.NONE:
                raise ContractError('absent knowledge requires no value and explicit reason')
            if self.knowledge_state is KnowledgeState.NOT_APPLICABLE and self.reason_code is not ReasonCode.NOT_APPLICABLE:
                raise ContractError('not applicable reason')
            if self.knowledge_state is KnowledgeState.UNKNOWN and self.reason_code is ReasonCode.NOT_APPLICABLE:
                raise ContractError('unknown is not not applicable')
        else:
            if self.reason_code in (ReasonCode.UNKNOWN_VALUE, ReasonCode.NOT_APPLICABLE, ReasonCode.NOT_REPORTED):
                raise ContractError('reason conflicts with value')
            if self.unit is Unit.BOOLEAN:
                require(self.value, bool, 'boolean observation')
            else:
                integer(self.value, 'quantity', high=MAX_SCORE if self.unit is Unit.BASIS_POINTS else MAX_INT)

    def freshness_at(self, as_of):
        """Temporal property only, including fresh statements of UNKNOWN."""
        return _freshness(self.observed_at, self.valid_until, as_of)

    def current_at(self, as_of):
        return self.freshness_at(as_of) is Freshness.FRESH


@dataclass(frozen=True, slots=True)
class QuotaScope:
    provider_id: str
    kind: ScopeKind
    scope_id: str
    model: ResourceKey | None = None

    def __post_init__(self):
        identifier(self.provider_id, 'provider_id', provider=True)
        require(self.kind, ScopeKind, 'scope kind')
        identifier(self.scope_id, 'scope_id')
        if self.kind is ScopeKind.MODEL:
            require(self.model, ResourceKey, 'model scope')
            if self.model.kind not in MODEL_KINDS or self.model.provider_id != self.provider_id:
                raise ContractError('model scope provider mismatch')
        elif self.model is not None:
            raise ContractError('shared/provider scope must not bind a model')


def _scopes(items, provider_id):
    tuple_of(items, QuotaScope, 'quota scopes')
    if any(s.provider_id != provider_id for s in items) or len(set(items)) != len(items):
        raise ContractError('invalid or duplicate quota scope')
    return tuple(sorted(items, key=canonical))


def _observation(observation, unit, label):
    require(observation, Observation, label)
    if observation.unit is not unit:
        raise ContractError(label + ' unit mismatch')
    return observation


def _flag(observation):
    return _observation(observation, Unit.BOOLEAN, 'availability flag')


def _identifiers(values, label):
    tuple_of(values, str, label)
    for value in values:
        identifier(value, label)
    if len(set(values)) != len(values):
        raise ContractError('duplicate ' + label)
    return tuple(sorted(values))


@dataclass(frozen=True, slots=True)
class ResourceDescriptor:
    key: ResourceKey
    resource_version: ResourceVersion | KnowledgeState
    detected: Observation
    qualified: Observation
    permitted: Observation
    capabilities: tuple[str, ...]
    input_modalities: tuple[str, ...]
    output_modalities: tuple[str, ...]
    adapter_ref: str
    qualification_ref: str | KnowledgeState
    administrative_state: AdministrativeState
    model_family: ModelFamily | KnowledgeState
    context_limit: Observation
    output_limit: Observation
    quota_scopes: tuple[QuotaScope, ...]
    config_digest: str | KnowledgeState
    settings_revision: str | KnowledgeState
    settings_digest: str | KnowledgeState
    route_mapping: RouteMapping | KnowledgeState

    def __post_init__(self):
        require(self.key, ResourceKey, 'resource key')
        _version(self.resource_version)
        _digest_or_unknown(self.config_digest, 'configuration digest')
        _digest_or_unknown(self.settings_digest, 'settings digest')
        _reference(self.settings_revision, 'settings revision')
        if type(self.resource_version) is ResourceVersion and self.config_digest != self.resource_version.config_digest:
            raise ContractError('resource version configuration mismatch')
        for flag in (self.detected, self.qualified, self.permitted):
            _flag(flag)
        identifier(self.adapter_ref, 'adapter reference')
        _reference(self.qualification_ref, 'qualification reference', not_applicable=True)
        if (self.qualified.knowledge_state is KnowledgeState.KNOWN and self.qualified.value is True
                and type(self.qualification_ref) is not str):
            raise ContractError('known qualification requires reference')
        require(self.administrative_state, AdministrativeState, 'administrative state')
        if self.key.kind in MODEL_KINDS:
            if self.model_family is not KnowledgeState.UNKNOWN:
                require(self.model_family, ModelFamily, 'model family or explicit UNKNOWN')
        elif self.model_family is not KnowledgeState.NOT_APPLICABLE:
            raise ContractError('non-model family must be NOT_APPLICABLE')
        for label in ('capabilities', 'input_modalities', 'output_modalities'):
            object.__setattr__(self, label, _identifiers(getattr(self, label), label))
        for limit in (self.context_limit, self.output_limit):
            _observation(limit, Unit.TOKENS, 'model token limit')
            if self.key.kind in LLM_KINDS and limit.knowledge_state is KnowledgeState.NOT_APPLICABLE:
                raise ContractError('LLM token limit requires value or UNKNOWN')
        scopes = _scopes(self.quota_scopes, self.key.provider_id)
        if any(s.model is not None and s.model != self.key for s in scopes):
            raise ContractError('scope resource mismatch')
        object.__setattr__(self, 'quota_scopes', scopes)
        if self.route_mapping not in (KnowledgeState.UNKNOWN, KnowledgeState.NOT_APPLICABLE):
            require(self.route_mapping, RouteMapping, 'route mapping')
            if self.route_mapping.destination == 'local' and self.key.kind is not ResourceKind.MODEL_LOCAL:
                raise ContractError('local model route requires local model identity')
        elif type(self.route_mapping) is not KnowledgeState:
            raise ContractError('explicit route mapping state')


QUOTA_UNITS = frozenset((Unit.REQUESTS, Unit.TOKENS, Unit.RPM, Unit.TPM, Unit.RPD,
                         Unit.TPD, Unit.MONTHLY_CALLS, Unit.NEURONS))


@dataclass(frozen=True, slots=True)
class QuotaObservation:
    scope: QuotaScope
    limit: Observation
    consumed: Observation
    remaining: Observation

    def __post_init__(self):
        require(self.scope, QuotaScope, 'quota scope')
        require(self.limit, Observation, 'quota limit')
        if self.limit.unit not in QUOTA_UNITS:
            raise ContractError('quota unit')
        _observation(self.consumed, self.limit.unit, 'quota consumption')
        _observation(self.remaining, self.limit.unit, 'quota remaining')
        # Do not infer arithmetic equality from independently observed values.


@dataclass(frozen=True, slots=True)
class CostEstimate:
    amount: Observation
    currency: str

    def __post_init__(self):
        require(self.amount, Observation, 'cost')
        if self.amount.unit is not Unit.COST_MICROS:
            raise ContractError('cost unit')
        if type(self.currency) is not str or re.fullmatch(r'[A-Z]{3}', self.currency) is None:
            raise ContractError('currency code')

    def confirmed_free_at(self, as_of):
        """Informational only; no permission, reservation or tariff inference."""
        return (self.amount.current_at(as_of)
                and self.amount.knowledge_state is KnowledgeState.KNOWN and self.amount.value == 0)


@dataclass(frozen=True, slots=True)
class Tariff:
    price: CostEstimate
    per_unit: Unit
    per_quantity: int

    def __post_init__(self):
        require(self.price, CostEstimate, 'tariff price')
        require(self.per_unit, Unit, 'tariff denominator unit')
        if self.per_unit not in (Unit.TOKENS, Unit.REQUESTS, Unit.NEURONS, Unit.MILLISECONDS, Unit.MILLIWATT_HOURS):
            raise ContractError('invalid tariff denominator')
        integer(self.per_quantity, 'tariff denominator', 1)


def _optional_contract(value, cls, label):
    if type(value) is KnowledgeState and value in (KnowledgeState.UNKNOWN, KnowledgeState.NOT_APPLICABLE):
        return value
    return require(value, cls, label)


@dataclass(frozen=True, slots=True)
class ResourceSnapshot:
    snapshot_id: str
    resource: ResourceKey
    resource_version: ResourceVersion | KnowledgeState
    catalog_revision: str
    policy_revision: str
    availability: Observation
    qualification: Observation
    permission: Observation
    quotas: tuple[QuotaObservation, ...]
    ram: Observation
    vram: Observation
    concurrency: Observation
    tariff: Tariff | KnowledgeState
    cost_estimate: CostEstimate | KnowledgeState
    latency_observations: tuple[Observation, ...]
    latency_estimate: Observation
    approved_profile_ref: str | KnowledgeState
    observed_at: str
    valid_until: str | None

    def __post_init__(self):
        identifier(self.snapshot_id, 'snapshot id')
        require(self.resource, ResourceKey, 'snapshot resource')
        _version(self.resource_version)
        identifier(self.catalog_revision, 'catalog revision')
        identifier(self.policy_revision, 'policy revision')
        _reference(self.approved_profile_ref, 'approved profile reference', not_applicable=True)
        at, expiry = _temporal(self.observed_at, self.valid_until)
        object.__setattr__(self, 'observed_at', at)
        object.__setattr__(self, 'valid_until', expiry)
        values = [self.availability, self.qualification, self.permission]
        for flag in values:
            _flag(flag)
        if self.availability.value is False and self.availability.reason_code is ReasonCode.NONE:
            raise ContractError('unavailable observation requires reason')
        for item, unit, label in ((self.ram, Unit.BYTES, 'RAM'), (self.vram, Unit.BYTES, 'VRAM'),
                                  (self.concurrency, Unit.COUNT, 'concurrency'),
                                  (self.latency_estimate, Unit.MILLISECONDS, 'latency estimate')):
            values.append(_observation(item, unit, label))
        tuple_of(self.quotas, QuotaObservation, 'quota observations')
        seen = set()
        for quota in self.quotas:
            scope = quota.scope
            qkey = (scope, quota.limit.unit)
            if (scope.provider_id != self.resource.provider_id or
                    (scope.model is not None and scope.model != self.resource) or qkey in seen):
                raise ContractError('quota scope mismatch or duplicate quota observation')
            seen.add(qkey)
            values.extend((quota.limit, quota.consumed, quota.remaining))
        object.__setattr__(self, 'quotas', tuple(sorted(self.quotas, key=canonical)))
        tuple_of(self.latency_observations, Observation, 'latency observations')
        for item in self.latency_observations:
            values.append(_observation(item, Unit.MILLISECONDS, 'latency observation'))
        object.__setattr__(self, 'latency_observations', tuple(sorted(self.latency_observations, key=canonical)))
        _optional_contract(self.tariff, Tariff, 'tariff')
        _optional_contract(self.cost_estimate, CostEstimate, 'cost estimate')
        if type(self.tariff) is Tariff:
            values.append(self.tariff.price.amount)
        if type(self.cost_estimate) is CostEstimate:
            values.append(self.cost_estimate.amount)
        if any(value.observed_at > at for value in values):
            raise ContractError('future observation in snapshot')

    def freshness_at(self, as_of):
        """Freshness of snapshot metadata only, not validity of each member."""
        return _freshness(self.observed_at, self.valid_until, as_of)


def _record(value):
    # Only known value types. No arbitrary to_json or user supplied methods.
    if type(value) in (KnowledgeState, Unit, ResourceKind, ScopeKind, SourceKind, ReasonCode, Freshness, AdministrativeState):
        return value.value
    if type(value) is int:
        return integer(value, 'canonical integer', -MAX_INT, MAX_INT)
    if value is None or type(value) in (str, bool):
        return value
    if type(value) in (tuple, list):
        return [_record(v) for v in value]
    if type(value) is dict:
        if any(type(k) is not str for k in value):
            raise ContractError('non-string canonical key')
        return {k: _record(v) for k, v in value.items()}
    if type(value) in (ResourceKey, ResourceVersion, ModelFamily, RouteMapping, Observation, QuotaScope,
                       ResourceDescriptor, QuotaObservation, ResourceSnapshot, CostEstimate, Tariff):
        return {f.name: _record(getattr(value, f.name)) for f in fields(value)}
    raise ContractError('unsupported canonical value')


def canonical(value):
    return json.dumps(_record(value), sort_keys=True, ensure_ascii=True,
                      separators=(',', ':'), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode('ascii')).hexdigest()
