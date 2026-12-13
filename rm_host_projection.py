"""M-093 / M092-P1: detached, synthetic Host projection only.

This module has no acquisition or execution entry point. The independent
approval/expectation values are supplied by the fixture composition owner,
not derived from the evaluated payload. They do not authenticate production
sources and are not grants or receipts.
"""
from dataclasses import dataclass, replace

from resource_management import contracts as rm, capacity as cap
from resource_management import competency as comp, telemetry as tel, router as rt
from resource_management.catalog import Catalog

K = rm.KnowledgeState


class ProjectionRefused(rm.ContractError):
    """Controlled refusal with a fixed, non-payload diagnostic code."""


@dataclass(frozen=True, slots=True)
class TaskContext:
    task: rt.TaskRequirements
    source_ref: str


@dataclass(frozen=True, slots=True)
class SnapshotCounter:
    counter: cap.CounterKey
    outstanding: rm.Observation
    basis: cap.AccountingBasis


@dataclass(frozen=True, slots=True)
class CandidateSource:
    record_ref: str
    task_digest: str
    resource_ref: rt.ResourceRef
    descriptor: rm.ResourceDescriptor
    snapshot: rm.ResourceSnapshot
    qualification: rt.QualificationEvidence
    profile: comp.CompetencyProfile | rm.KnowledgeState
    demand: cap.ResourceDemand
    demand_method: str
    demand_observed_at: str
    demand_valid_until: str
    requirements: tuple[cap.Requirement, ...]
    ledger_projections: tuple[cap.QuotaProjection, ...]
    snapshot_counters: tuple[SnapshotCounter, ...]
    pricing: cap.Pricing
    cooldown: rm.Observation | rm.KnowledgeState
    hardware_bindings: tuple[rt.HardwareBinding, ...] = ()


@dataclass(frozen=True, slots=True)
class CandidateExpectation:
    # Independent synthetic declaration of the exact source and leaf coverage.
    resource_ref: rt.ResourceRef
    record_ref: str
    snapshot_id: str
    qualification_ref: str
    qualification_source_ref: str
    pricing_source_ref: str
    demand_digest: str
    requirements: tuple[cap.Requirement, ...]
    billing_metrics: tuple[cap.Metric, ...]


@dataclass(frozen=True, slots=True)
class SourceView:
    source_ref: str
    task_digest: str
    catalog_revision: str
    grant_view: rt.RoutingConstraints
    ranking_policy: rt.RankingPolicy
    candidates: tuple[CandidateSource, ...]
    observed_at: str
    valid_until: str


@dataclass(frozen=True, slots=True)
class ApprovedContext:
    # All fields come from the separate fixture owner. Not a public attestation.
    approval_ref: str
    task_source_ref: str
    task_digest: str
    source_ref: str
    grant_source_ref: str
    catalog_revision: str
    ranking_policy_revision: str
    ranking_policy_digest: str
    scope: rt.RoutingConstraints
    expectations: tuple[CandidateExpectation, ...]
    observed_at: str
    valid_until: str


def _check(condition, code):
    if not condition:
        raise ProjectionRefused(code)


def _window(observed_at, valid_until, now):
    a = rm.utc_timestamp(observed_at)
    _check(valid_until is not None, 'MISSING_VALIDITY')
    b = rm.utc_timestamp(valid_until)
    _check(a <= now < b, 'STALE_OR_FUTURE_SOURCE')
    return a, b


def _scope(value, task, now):
    rm.require(value, rt.RoutingConstraints, 'scope')
    _window(value.observed_at, value.valid_until, now)
    _check(value.mission_ref == task.mission_id and
           value.restricted is True and value.free_only is True and
           value.data_class == task.data_class and
           value.risk_class == task.risk_class and
           all(x is not K.UNKNOWN for x in
               (value.allowed_resource_refs, value.allowed_destinations,
                value.allowed_capabilities, value.data_class, value.risk_class)),
           'INVALID_SCOPE')
    return value


def _intersection(left, right):
    # Existing RoutingConstraints canonicalizes ordering of each tuple.
    return tuple(set(left).intersection(right))


def _constraints(ctx, view, approved, now, source_window, approval_window):
    task = ctx.task
    grant = _scope(view.grant_view, task, now)
    scope = _scope(approved.scope, task, now)
    _check(grant.source_ref == approved.grant_source_ref and
           grant.policy_revision == scope.policy_revision, 'SCOPE_MISMATCH')
    _check(grant.observed_at <= source_window[0], 'SOURCE_EPOCH_MISMATCH')
    start = max(grant.observed_at, scope.observed_at,
                source_window[0], approval_window[0])
    expiry = min(grant.valid_until, scope.valid_until,
                 source_window[1], approval_window[1])
    # Reference joins source records for traceability, not authentication.
    source_ref = 'p1-' + rm.digest({
        'task_source': ctx.source_ref, 'source': view.source_ref,
        'grant': grant.source_ref, 'approved_scope': scope.source_ref,
        'policy_approval': approved.approval_ref,
    })
    return rt.RoutingConstraints(
        mission_ref=task.mission_id, policy_revision=grant.policy_revision,
        restricted=True, free_only=True,
        allowed_resource_refs=_intersection(grant.allowed_resource_refs,
                                            scope.allowed_resource_refs),
        allowed_destinations=_intersection(grant.allowed_destinations,
                                           scope.allowed_destinations),
        allowed_capabilities=_intersection(grant.allowed_capabilities,
                                          scope.allowed_capabilities),
        data_class=task.data_class, risk_class=task.risk_class,
        observed_at=start, valid_until=expiry, source_ref=source_ref,
        approved_profile_digests=_intersection(grant.approved_profile_digests,
                                               scope.approved_profile_digests),
    )


def _expected_map(items):
    rm.tuple_of(items, CandidateExpectation, 'expected sources')
    _check(1 <= len(items) <= 2, 'P1_SOURCE_COUNT')
    result = {}
    refs = set()
    for e in items:
        rm.require(e.resource_ref, rt.ResourceRef, 'expected resource')
        for ref in (e.record_ref, e.snapshot_id, e.qualification_ref,
                    e.qualification_source_ref, e.pricing_source_ref):
            rm.identifier(ref, 'expected source reference')
        rm.hex_digest(e.demand_digest, 'expected demand digest')
        rm.tuple_of(e.requirements, cap.Requirement, 'expected counters')
        rm.tuple_of(e.billing_metrics, cap.Metric, 'expected billing')
        _check(bool(e.requirements) and bool(e.billing_metrics) and
               len({r.counter for r in e.requirements}) == len(e.requirements) and
               len(set(e.billing_metrics)) == len(e.billing_metrics),
               'INVALID_EXPECTED_COVERAGE')
        _check(e.resource_ref.key not in result and e.record_ref not in refs,
               'DUPLICATE_EXPECTATION')
        result[e.resource_ref.key] = e
        refs.add(e.record_ref)
    return result


def _candidate(record, expected, task, policy, constraints, catalog_revision,
               source_window, now):
    d = rm.require(record.descriptor, rm.ResourceDescriptor, 'descriptor')
    s = rm.require(record.snapshot, rm.ResourceSnapshot, 'snapshot')
    q = rm.require(record.qualification, rt.QualificationEvidence, 'qualification')
    demand = rm.require(record.demand, cap.ResourceDemand, 'demand')
    pricing = rm.require(record.pricing, cap.Pricing, 'pricing')
    if record.profile is not K.UNKNOWN:
        rm.require(record.profile, comp.CompetencyProfile, 'profile')
    if record.cooldown is not K.UNKNOWN:
        rm.require(record.cooldown, rm.Observation, 'cooldown')
    ref = rm.require(record.resource_ref, rt.ResourceRef, 'source resource')
    _check(d.key.kind in rm.LLM_KINDS and
           rt.ResourceRef.of(d) == ref == expected.resource_ref and
           s.resource == d.key and s.resource_version == d.resource_version and
           s.snapshot_id == expected.snapshot_id and
           s.catalog_revision == catalog_revision and
           s.policy_revision == constraints.policy_revision and
           q.resource_ref == ref and q.qualification_ref == d.qualification_ref
           == expected.qualification_ref and
           q.source_ref == expected.qualification_source_ref and
           pricing.source_ref == expected.pricing_source_ref,
           'SOURCE_IDENTITY_MISMATCH')
    _check(record.record_ref == expected.record_ref and
           record.task_digest == task.request_digest and
           cap.fingerprint(demand) == expected.demand_digest and
           demand.requests == task.requests, 'TASK_DEMAND_MISMATCH')
    rm.identifier(record.demand_method, 'demand method')
    demand_at, demand_end = _window(record.demand_observed_at,
                                   record.demand_valid_until, now)
    snap_at, snap_end = _window(s.observed_at, s.valid_until, now)
    _window(q.observed_at, q.valid_until, now)
    _check(snap_at <= demand_at <= source_window[0] and
           q.observed_at <= source_window[0], 'SOURCE_EPOCH_MISMATCH')

    rm.tuple_of(record.requirements, cap.Requirement, 'source counters')
    _check(len({r.counter for r in record.requirements}) == len(record.requirements)
           and set(record.requirements) == set(expected.requirements),
           'INCOMPLETE_COUNTER_INVENTORY')
    # Completeness is relative to the independently declared synthetic leaf.
    # No caller-supplied "complete=True" is accepted.
    cr = cap.CapacityRequest(d, demand, record.requirements, catalog_revision,
                             constraints.policy_revision, True)
    rm.tuple_of(record.ledger_projections, cap.QuotaProjection, 'ledger readings')
    rm.tuple_of(record.snapshot_counters, SnapshotCounter, 'snapshot readings')
    rm.tuple_of(record.hardware_bindings, rt.HardwareBinding, 'hardware relations')
    # A detached source set cannot contain a reading collected after its
    # declared observation epoch. Preserve original timestamps and expiries.
    observations = [d.detected, d.qualified, d.permitted,
                    d.context_limit, d.output_limit]
    observations.extend(line.tariff.price.amount for line in pricing.lines)
    if type(record.cooldown) is rm.Observation:
        observations.append(record.cooldown)
    for reading in record.ledger_projections:
        observations.extend((reading.limit, reading.consumed,
                             reading.remaining, reading.outstanding))
    for entry in record.snapshot_counters:
        observations.append(rm.require(entry.outstanding, rm.Observation,
                                       'snapshot outstanding'))
    _check(all(o.observed_at <= source_window[0] for o in observations),
           'SOURCE_EPOCH_MISMATCH')
    projections = list(record.ledger_projections)
    _check(all(p.snapshot_context is None for p in projections),
           'UNEXPECTED_PREBUILT_SNAPSHOT_CONTEXT')
    snapshot_keys = set()
    for entry in record.snapshot_counters:
        rm.require(entry.counter, cap.CounterKey, 'snapshot counter')
        key = (entry.counter.scope, entry.counter.unit)
        _check(key not in snapshot_keys, 'DUPLICATE_SNAPSHOT_COUNTER')
        snapshot_keys.add(key)
        projection = cap.projection_from_snapshot(
            d, s, entry.counter, outstanding=entry.outstanding, basis=entry.basis,
            as_of=now, catalog_revision=catalog_revision,
            policy_revision=constraints.policy_revision)
        _check(projection is not None, 'MISSING_SNAPSHOT_PROJECTION')
        projections.append(projection)
    _check(snapshot_keys == {(q.scope, q.limit.unit) for q in s.quotas},
           'INCOMPLETE_SNAPSHOT_INVENTORY')
    _check(len({p.counter for p in projections}) == len(projections) and
           {p.counter for p in projections} == {r.counter for r in cr.requirements},
           'MISSING_OR_DUPLICATE_READING')
    ps = tuple(projections)
    ce = cap.estimate_capacity((cr,), ps, as_of=now,
                               catalog_revision=catalog_revision,
                               policy_revision=constraints.policy_revision)
    binding = rt.DemandBinding.from_inputs(
        task, s, cr, ps, ce, method=record.demand_method,
        observed_at=demand_at,
        valid_until=min(demand_end, snap_end, constraints.valid_until))
    cost = cap.estimate_cost(
        demand, pricing, required_metrics=expected.billing_metrics,
        catalog_revision=catalog_revision,
        policy_revision=constraints.policy_revision, as_of=now)
    tp = policy.telemetry_policy
    latency = tel.latency(s.latency_observations, as_of=now,
                          max_age_ms=tp.max_age_ms, min_samples=tp.min_samples)
    # Router rechecks the supplied projections, qualification, competency,
    # availability, hardware, temporal bounds and shared counter coherence.
    return rt.CandidateInput(
        d, s, q, record.profile, cr, ps, ce, binding, pricing,
        expected.billing_metrics, cost, latency, rt.fingerprint(tp),
        record.cooldown, record.hardware_bindings)


def _project(ctx, view, approved, as_of):
    rm.require(ctx, TaskContext, 'host task context')
    rm.require(view, SourceView, 'source view')
    rm.require(approved, ApprovedContext, 'approved context')
    task = rm.require(ctx.task, rt.TaskRequirements, 'task')
    now = rm.utc_timestamp(as_of)
    for ref in (ctx.source_ref, view.source_ref, approved.approval_ref,
                approved.task_source_ref, approved.source_ref,
                approved.grant_source_ref, view.catalog_revision,
                approved.catalog_revision, approved.ranking_policy_revision):
        rm.identifier(ref, 'composition reference')
    for digest in (view.task_digest, approved.task_digest,
                   approved.ranking_policy_digest):
        rm.hex_digest(digest, 'composition digest')
    _check(ctx.source_ref == approved.task_source_ref and
           view.source_ref == approved.source_ref and
           task.request_digest == view.task_digest == approved.task_digest and
           view.catalog_revision == approved.catalog_revision,
           'COMPOSITION_MISMATCH')
    _check(task.input_modalities == ('text',) and
           task.output_modalities == ('text',) and
           not task.exact_deterministic and
           all(x is not K.UNKNOWN for x in
               (task.data_class, task.risk_class, task.deadline)),
           'P1_TASK_OUT_OF_SCOPE')
    source_window = _window(view.observed_at, view.valid_until, now)
    approval_window = _window(approved.observed_at, approved.valid_until, now)
    policy = rt.validate_policy(view.ranking_policy)
    _check(policy.policy_revision == approved.ranking_policy_revision and
           policy.policy_digest == approved.ranking_policy_digest and
           policy.profile is task.selection_profile, 'POLICY_NOT_APPROVED')
    constraints = _constraints(ctx, view, approved, now,
                               source_window, approval_window)
    expected = _expected_map(approved.expectations)
    rm.tuple_of(view.candidates, CandidateSource, 'source records')
    _check(len(view.candidates) == len(expected), 'INCOMPLETE_SOURCE_SET')
    candidates = []
    seen = set()
    counter_meanings = {}
    for record in view.candidates:
        ref = rm.require(record.resource_ref, rt.ResourceRef, 'source identity')
        _check(ref.key in expected and ref.key not in seen,
               'UNEXPECTED_OR_DUPLICATE_SOURCE')
        seen.add(ref.key)
        c = _candidate(record, expected[ref.key], task, policy, constraints,
                       view.catalog_revision, source_window, now)
        for requirement in c.capacity_request.requirements:
            prior = counter_meanings.get(requirement.counter)
            _check(prior is None or prior == requirement,
                   'CONFLICTING_COUNTER_SEMANTICS')
            counter_meanings[requirement.counter] = requirement
        candidates.append(c)
    # A supplied profile cannot populate approval digests by itself. Retain
    # only already-approved, exact compatible records in the intersected scope.
    valid_profiles = set()
    for c in candidates:
        profile = c.profile
        if (type(profile) is comp.CompetencyProfile and
                profile.approval_status is comp.ApprovalStatus.APPROVED and
                comp.compatibility(profile, c.descriptor, policy.required_suite)
                is comp.Compatibility.COMPATIBLE and
                c.snapshot.approved_profile_ref == profile.profile_id and
                profile.fingerprint() in constraints.approved_profile_digests):
            valid_profiles.add(profile.fingerprint())
    constraints = replace(constraints,
                          approved_profile_digests=tuple(sorted(valid_profiles)))
    catalog = Catalog(tuple(c.descriptor for c in candidates))
    return rt.RoutingRequest(task, constraints, catalog, view.catalog_revision,
                             catalog.fingerprint(), tuple(candidates), policy, now)


def project_request(task_context, source_view, approved_context, *, as_of):
    """Pure conversion; return the existing request or controlled refusal."""
    try:
        return _project(task_context, source_view, approved_context, as_of)
    except ProjectionRefused:
        raise
    except (rm.ContractError, TypeError, ValueError, AttributeError, OverflowError):
        raise ProjectionRefused('INVALID_SOURCE_RECORD') from None


def preview_plan(task_context, source_view, approved_context, *, as_of):
    """Evaluate the existing Router once. No alternative selection/effects."""
    req = project_request(task_context, source_view, approved_context, as_of=as_of)
    try:
        return rt.plan(req)
    except (rm.ContractError, TypeError, ValueError, AttributeError, OverflowError):
        raise ProjectionRefused('INVALID_ROUTING_REQUEST') from None
