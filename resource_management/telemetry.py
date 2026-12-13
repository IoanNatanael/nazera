"""RM-I2 pure telemetry projections; no clock, polling or authorization."""
from dataclasses import dataclass, fields
from datetime import datetime
from enum import Enum
import json
from .contracts import (Observation, ResourceDescriptor, ResourceSnapshot, ResourceVersion,
                        KnowledgeState, Freshness, Unit, AdministrativeState, ContractError,
                        require, integer, tuple_of, utc_timestamp, identifier, canonical, digest, VERSION)

K = KnowledgeState


def freshness(observation: Observation, as_of: str, *, max_age_ms: int | None = None) -> Freshness:
    """An optional caller policy tightens, never extends, explicit validity."""
    require(observation, Observation, 'observation')
    now = utc_timestamp(as_of)
    if max_age_ms is not None:
        integer(max_age_ms, 'max age ms', 1)
    state = observation.freshness_at(now)
    if state is Freshness.FRESH and max_age_ms is not None:
        delta = datetime.fromisoformat(now.replace('Z', '+00:00')) - datetime.fromisoformat(observation.observed_at.replace('Z', '+00:00'))
        age_us = (delta.days * 86400 + delta.seconds) * 1000000 + delta.microseconds
        if age_us >= max_age_ms * 1000:
            return Freshness.EXPIRED
    return state


@dataclass(frozen=True, slots=True)
class FlagView:
    state: KnowledgeState
    value: bool | None
    freshness: Freshness
    source: Observation | None = None


def flag_view(observation: Observation, as_of: str, *, max_age_ms=None) -> FlagView:
    require(observation, Observation, 'flag')
    if observation.unit is not Unit.BOOLEAN:
        raise ContractError('flag unit')
    f = freshness(observation, as_of, max_age_ms=max_age_ms)
    if f is not Freshness.FRESH:
        return FlagView(K.UNKNOWN, None, f, observation)
    return FlagView(observation.knowledge_state, observation.value, f, observation)


class CooldownState(str, Enum):
    ACTIVE = 'ACTIVE'
    ELAPSED = 'ELAPSED'
    NONE = 'NONE'
    UNKNOWN = 'UNKNOWN'
    NOT_APPLICABLE = 'NOT_APPLICABLE'


@dataclass(frozen=True, slots=True)
class CooldownView:
    state: CooldownState
    remaining_ms: int | None
    freshness: Freshness


def cooldown_view(observation: Observation, *, as_of: str, max_age_ms: int | None = None) -> CooldownView:
    """Remaining cooldown observed in ms, not an assurance of provider availability."""
    require(observation, Observation, 'cooldown')
    if observation.unit is not Unit.MILLISECONDS:
        raise ContractError('cooldown unit')
    now = utc_timestamp(as_of)
    f = freshness(observation, now, max_age_ms=max_age_ms)
    if f is not Freshness.FRESH:
        return CooldownView(CooldownState.UNKNOWN, None, f)
    if observation.knowledge_state is K.NOT_APPLICABLE:
        return CooldownView(CooldownState.NOT_APPLICABLE, None, f)
    if observation.knowledge_state is not K.KNOWN:
        return CooldownView(CooldownState.UNKNOWN, None, f)
    if observation.value == 0:
        return CooldownView(CooldownState.NONE, 0, f)
    delta = datetime.fromisoformat(now.replace('Z','+00:00')) - datetime.fromisoformat(observation.observed_at.replace('Z','+00:00'))
    age_us = (delta.days*86400+delta.seconds)*1000000+delta.microseconds
    left = max(0, observation.value - age_us//1000)
    return CooldownView(CooldownState.ACTIVE if left else CooldownState.ELAPSED, left, f)


@dataclass(frozen=True, slots=True)
class AvailabilityView:
    identity_matches: bool
    snapshot_freshness: Freshness
    administrative_state: AdministrativeState
    detected: FlagView
    available: FlagView
    descriptor_qualification: FlagView
    snapshot_qualification: FlagView
    descriptor_permission: FlagView
    snapshot_permission: FlagView
    cooldown: CooldownView
    as_of: str
    snapshot_valid_until: str | None


def availability(descriptor: ResourceDescriptor, snapshot: ResourceSnapshot, *, as_of: str,
                 catalog_revision: str, policy_revision: str, max_age_ms: int | None = None,
                 cooldown: Observation | None = None) -> AvailabilityView:
    """Distinct facts only. No combined ready flag or operational authorization."""
    require(descriptor, ResourceDescriptor, 'descriptor')
    require(snapshot, ResourceSnapshot, 'snapshot')
    identifier(catalog_revision, 'catalog revision'); identifier(policy_revision, 'policy revision')
    now = utc_timestamp(as_of)
    if max_age_ms is not None:
        integer(max_age_ms, 'max age ms', 1)
    match = (descriptor.key == snapshot.resource and type(descriptor.resource_version) is ResourceVersion
             and descriptor.resource_version == snapshot.resource_version
             and snapshot.catalog_revision == catalog_revision and snapshot.policy_revision == policy_revision)
    sf = snapshot.freshness_at(now)
    if sf is Freshness.FRESH and max_age_ms is not None:
        delta = datetime.fromisoformat(now.replace('Z','+00:00')) - datetime.fromisoformat(snapshot.observed_at.replace('Z','+00:00'))
        if (delta.days*86400+delta.seconds)*1000000+delta.microseconds >= max_age_ms*1000:
            sf = Freshness.EXPIRED
    def d(x): return flag_view(x, now, max_age_ms=max_age_ms)
    def s(x):
        return d(x) if match and sf is Freshness.FRESH else FlagView(K.UNKNOWN, None, Freshness.UNKNOWN if not match else sf)
    if cooldown is not None:
        require(cooldown, Observation, 'cooldown')
        if cooldown.observed_at > snapshot.observed_at or cooldown.unit is not Unit.MILLISECONDS:
            raise ContractError('cooldown not bound to snapshot time/unit')
    cd = (cooldown_view(cooldown, as_of=now, max_age_ms=max_age_ms)
          if cooldown is not None and match and sf is Freshness.FRESH else
          CooldownView(CooldownState.UNKNOWN, None, Freshness.UNKNOWN if not match or cooldown is None else sf))
    return AvailabilityView(match, sf, descriptor.administrative_state, d(descriptor.detected),
                            s(snapshot.availability), d(descriptor.qualified), s(snapshot.qualification),
                            d(descriptor.permitted), s(snapshot.permission), cd, now, snapshot.valid_until)


@dataclass(frozen=True, slots=True)
class LatencyEstimate:
    state: KnowledgeState
    mean_ms: int | None
    p50_ms: int | None
    p95_ms: int | None
    samples: int
    excluded: int
    as_of: str
    max_age_ms: int
    min_samples: int


def latency(samples: tuple[Observation, ...], *, as_of: str, max_age_ms: int, min_samples: int) -> LatencyEstimate:
    """Exact ceiling mean and nearest-rank p50/p95; explicit caller policy.

    For n accepted sorted observations, percentile p uses the one-based rank
    ceil(p*n/100). No interpolation; an even-sized P50 uses the lower middle.
    All three indicators are absent when the sample minimum is not met.
    """
    tuple_of(samples, Observation, 'latency samples'); now = utc_timestamp(as_of)
    integer(max_age_ms, 'window ms', 1); integer(min_samples, 'min samples', 1, 4096)
    unique = {}
    for x in samples:
        if x.unit is not Unit.MILLISECONDS:
            raise ContractError('latency unit')
        key = (x.source_kind, x.source_ref, x.observed_at)
        if key in unique and unique[key] != x:
            raise ContractError('conflicting latency sample')
        unique[key] = x
    values = sorted(x.value for x in unique.values() if x.knowledge_state is K.KNOWN
                    and freshness(x, now, max_age_ms=max_age_ms) is Freshness.FRESH)
    n = len(values); excluded = len(unique)-n
    if n < min_samples:
        return LatencyEstimate(K.UNKNOWN, None, None, None, n, excluded, now, max_age_ms, min_samples)
    return LatencyEstimate(K.ESTIMATED, (sum(values)+n-1)//n,
                           values[(50*n+99)//100-1], values[(95*n+99)//100-1],
                           n, excluded, now, max_age_ms, min_samples)


def contract_record(value):
    if type(value) is CooldownState:
        return value.value
    if type(value) in (FlagView,CooldownView,AvailabilityView,LatencyEstimate):
        return {f.name:contract_record(getattr(value,f.name)) for f in fields(value)}
    return json.loads(canonical(value))


def fingerprint(value):
    return digest({'version':VERSION,'contract':type(value).__name__,'value':contract_record(value)})
