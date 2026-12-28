"""Initial Director advisory for one independently approved NZ418 fixture.

Detached only: no runtime admission, HTTP, model selection, credentials,
counter mutation or proposal reconstruction. The approval is injected by
trusted synthetic provisioning, never inferred from a request or ledger.
"""
from dataclasses import asdict, dataclass
import threading

import adaptive_budget_snapshot as native
import adaptive_resource_budget as budget
import execution_authority as authority
import security_state as host
import stop_signal

_HARD_FIELDS = (
    ("mission_steps", "steps", 40), ("mission_local", "local", 40),
    ("mission_cloud", "cloud", 30), ("mission_tool", "tool", 24),
    ("grant_actions", "grant_actions", 80), ("grant_calls", "grant_calls", 70),
    ("grant_tokens", "grant_tokens", 2000000),
    ("project_steps", "project_steps", 1280), ("project_local", "project_local", 1280),
    ("project_cloud", "project_cloud", 1280), ("project_tool", "project_tool", 1280),
    ("project_actions", "project_actions", 32000), ("project_calls", "project_calls", 6400),
    ("project_tokens", "project_tokens", 64000000), ("deadline_seconds", "deadline_seconds", 86400),
)
_ZERO = budget.Counters(0, 0, 0, 0)


@dataclass(frozen=True, slots=True)
class FixtureApproval:
    """Independent exact pins, not approval minted by this projection."""
    owner: native.FixtureOwner
    permit_sha256: str
    observations_sha256: str
    proposal_sha256: str
    policy: str


@dataclass(frozen=True, slots=True)
class FixtureBinding:
    owner: native.FixtureOwner
    permit: native.FixturePermit
    observations: native.SyntheticObservations
    proposal: budget.Proposal
    approval: FixtureApproval
    stop_latch: threading.Event


def _need(ok):
    if not ok:
        raise ValueError("HOLD")


def _held():
    return {"scope": "SYNTHETIC_FIXTURE", "operational_authority": False,
            "status": "HOLD", "reason": "UNCONFIRMED", "preview": None}


def _inputs(binding, mode, project_enabled, offline_demo, continuation_enabled):
    _need(type(mode) is str and mode == "C_INITIAL" and project_enabled is False
          and offline_demo is False and continuation_enabled is False)
    _need(type(binding) is FixtureBinding and isinstance(binding.owner, native.FixtureOwner)
          and type(binding.approval) is FixtureApproval
          and binding.approval.owner is binding.owner
          and type(binding.approval.policy) is str
          and binding.approval.policy == "RESTRICTED_FREE_ONLY"
          and type(binding.stop_latch) is threading.Event
          and binding.stop_latch is authority._STOP and not binding.stop_latch.is_set())
    t, o, p, a = binding.permit, binding.observations, binding.proposal, binding.approval
    # Exact types before equality/digest; no mutable nested approval input.
    budget._shape(t, native.FixturePermit)
    budget._shape(o, native.SyntheticObservations)
    budget._shape(p, budget.Proposal)
    _need(all(budget.pin(pin) for pin in (a.permit_sha256, a.observations_sha256, a.proposal_sha256))
          and a.permit_sha256 == native.digest(asdict(t))
          and a.observations_sha256 == native.digest(asdict(o))
          and a.proposal_sha256 == native.digest(asdict(p)))
    _need(t.identity.scope == o.scope == "ISOLATED_SYNTHETIC"
          and t.identity.generation == o.fixture_generation
          and (t.checkpoint_sha256, t.journal_sha256, t.ledger_sha256, t.as_of)
              == (o.checkpoint_sha256, o.journal_sha256, o.ledger_sha256, o.as_of)
          and 0 <= t.now - t.as_of <= budget.MAX_AGE
          and p.mission_id == t.identity.mission_id
          and p.checkpoint_sha256 == t.checkpoint_sha256 and p.snapshot_as_of == t.as_of
          and p == o.approved_next and p.work_id == o.work_id and o.project_complete is True
          and o.learning_off is True and o.pro_enabled is False and o.decision2 is False
          and p.schema == 1 and p.role == "director" and p.step == p.ordinal == 1
          and p.requested_route == "local" and p.continuation is False and p.resume_ack is False
          and len(p.proofs) == 1 and p.proofs[0].route_id == "local"
          and o.accounts == () and len(o.routes) == 1 and o.routes[0].route_id == "local")
    r = o.routes[0]
    _need(r.eligible is True and r.tier == "FREE" and r.zero_price is True and r.no_fallback is True
          and r.account_id is None and r.model is None and r.neurons_manual is None
          and r.neurons_input_rate is None and r.neurons_output_rate is None
          and r.as_of <= t.now < r.expires and 0 <= t.now - r.as_of <= budget.MAX_AGE)
    return t, o, p


def _current(binding, path):
    _need(binding.stop_latch is authority._STOP and not binding.stop_latch.is_set()
          and native._owner(binding.owner, binding.permit.identity) == path)
    native._anchor(path, binding.permit)
    _need(not stop_signal.requested(path.parent) and not binding.stop_latch.is_set())


def _positive(result, t, o, p):
    _need(type(result) is native.Projection and result.operational_authority is False
          and result.status == "ADVISORY_CONTINUE" and result.reason == "ADVISORY")
    n, s, d = result.native, result.snapshot, result.decision
    _need(type(n) is native.NativeSnapshot and type(s) is budget.Snapshot
          and type(d) is budget.Decision)
    budget._shape(s, budget.Snapshot)
    budget._shape(d, budget.Decision)
    _need(n.scope == "SINGLE_SYNTHETIC_FIXTURE" and n.native_inventory_complete is True
          and (n.fixture_generation, n.mission_id, n.source_id) ==
              (t.identity.generation, t.identity.mission_id, t.identity.source_id)
          and (n.checkpoint_sha256, n.journal_sha256, n.ledger_sha256, n.anchor_sha256, n.as_of, n.now)
              == (t.checkpoint_sha256, t.journal_sha256, t.ledger_sha256, t.anchor_sha256, t.as_of, t.now)
          and n.status == "running" and n.activity == (n.mission_id, "autonomous")
          and n.stopped is False and n.pause_requested is False and n.inflight is None
          and type(n.used) is budget.Counters and n.used == _ZERO and n.executions == ()
          and all(type(v) is int and v == 0 for v in (n.attempts, n.evidence_count, n.review_count,
                n.diagnostic_count, n.uncertain_count, n.observations_count))
          and type(n.events) is tuple and len(n.events) == 2
          and all(type(e) is native.Event for e in n.events)
          and tuple(e.kind for e in n.events) == ("created", "started")
          and n.director_route == "local" and n.approved_routes == ("local",)
          and n.limits.cloud == 0 and n.grant.routes == ("local",) and n.grant.revoked is False)
    _need(s.schema == 1 and s.scope == "ISOLATED_SYNTHETIC"
          and s.project_complete is True and s.inventory_complete is True
          and (s.project_id, s.project_binding_sha256, s.project_limit) ==
              (o.project_id, o.project_binding_sha256, o.project_limit)
          and (s.mission_id, s.checkpoint_sha256, s.grant, s.limits, s.used) ==
              (n.mission_id, n.checkpoint_sha256, n.grant, n.limits, n.used)
          and s.inventory_sha256 == p.inventory_sha256 and s.work_id == p.work_id
          and s.approved_next == p and s.as_of == t.as_of and s.now == t.now
          and s.deadline == int(n.original_deadline) and s.status == "running"
          and s.stop is False and s.inflight_clear is True and s.learning_off is True
          and s.pro_enabled is False and s.decision2 is False and s.soft_target == 2
          and s.director_route == "local" and s.approved_routes == ("local",)
          and s.excluded_families == o.excluded_families and s.routes == o.routes
          and s.accounts == () and s.executions == ()
          and s.missions == (budget.MissionUsage(n.mission_id, o.project_id, _ZERO),))
    _need(d.status == "ADVISORY_CONTINUE" and d.reason == "ADVISORY" and d.route == "local"
          and d.evidence_refs == () and d.soft_remaining == 2
          and budget.integer(d.estimated_calls, 1, 1)
          and budget.integer(d.estimated_tokens, 1, 32768)
          and budget.integer(d.estimated_seconds, 1, 240)
          and type(d.hard_remaining) is budget.HardRemaining and d.hard_remaining.windows == ())
    hard = {}
    for public, source, cap in _HARD_FIELDS:
        value = getattr(d.hard_remaining, source)
        _need(budget.integer(value, 0, cap))
        hard[public] = value
    # Zero-history residuals are pre-call limits, not a second estimation.
    expected = (n.limits.steps, n.limits.local, n.limits.cloud, n.limits.tool,
                n.grant.actions, n.grant.calls, n.grant.tokens,
                o.project_limit.steps, o.project_limit.local, o.project_limit.cloud, o.project_limit.tool,
                o.project_limit.actions, o.project_limit.calls, o.project_limit.tokens)
    _need(tuple(hard[k] for k, _, _ in _HARD_FIELDS[:-1]) == expected
          and hard["deadline_seconds"] == min(s.deadline, n.grant.deadline, o.project_limit.deadline) - t.now
          and hard["deadline_seconds"] >= d.estimated_seconds
          and hard["mission_cloud"] == 0)
    return {"scope": "SYNTHETIC_FIXTURE", "operational_authority": False,
            "status": "ADVISORY_CONTINUE", "reason": "ADVISORY",
            "preview": {"estimated_calls": d.estimated_calls, "estimated_tokens": d.estimated_tokens,
                        "estimated_seconds": d.estimated_seconds, "soft_remaining": d.soft_remaining,
                        "hard_remaining": hard}}


def preview(binding=None, *, mode=None, project_enabled=None, offline_demo=None,
            continuation_enabled=None):
    """One explicit local first-decision evaluation; all ambiguity is HOLD."""
    try:
        args = (mode, project_enabled, offline_demo, continuation_enabled)
        t, o, p = _inputs(binding, *args)
        pinned = (binding.owner, binding.permit, binding.observations, binding.proposal,
                  binding.approval, binding.stop_latch)
        def recheck():
            current = (binding.owner, binding.permit, binding.observations, binding.proposal,
                       binding.approval, binding.stop_latch)
            _need(all(x is y for x, y in zip(current, pinned)))
            _inputs(binding, *args)
            _current(binding, path)
            # Owner observation is an independent callback. Do not release
            # after it if the approved binding itself changed meanwhile.
            current = (binding.owner, binding.permit, binding.observations, binding.proposal,
                       binding.approval, binding.stop_latch)
            _need(all(x is y for x, y in zip(current, pinned)))
            _inputs(binding, *args)

        path = native._owner(binding.owner, t.identity)
        recheck()
        result = native.project(binding.owner, t, o, p)
        recheck()
        public = _positive(result, t, o, p)
        # Native approval in NZ418 is a point-in-time read. Check the exact
        # independent checkpoint/journal pins again after evaluation, not
        # just the ledger anchor (which does not cover those tables).
        with host.read_transaction(path) as db:
            final, report_count = native._native(db, t)
            _need(type(final) is native.NativeSnapshot and final == result.native
                  and type(report_count) is int and report_count == 0)
            recheck()
        recheck()
        return public
    except Exception:
        return _held()
