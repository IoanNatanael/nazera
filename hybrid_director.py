"""Initial, disabled-by-default synthetic hybrid Director choice.

The host supplies independent immutable approvals and existing budget
projections. This module has no discovery, transport, reservation, persistence,
or authority to execute. The caller must separately obtain actual admission.
"""
from dataclasses import dataclass, asdict, replace
import re

import adaptive_resource_budget as budget

SCOPE = "SYNTHETIC_INITIAL_DIRECTOR"
MAX_CHOICES = 8


@dataclass(frozen=True, slots=True)
class RouteProof:
    source_sha256: str
    goal_sha256: str
    model: str
    production_eligible: bool
    approved_score: int
    score_suite: str
    export_approved: bool
    snapshot: budget.Snapshot
    proposal: budget.Proposal


@dataclass(frozen=True, slots=True)
class Approval:
    scope: str
    source_sha256: str
    goal_sha256: str
    project_id: str
    data_class: str
    offline: bool
    current_suite: str
    as_of: int
    expires: int
    proof_sha256: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Choice:
    status: str
    route: str | None = None
    model: str | None = None
    estimated_calls: int | None = None
    estimated_tokens: int | None = None
    estimated_seconds: int | None = None
    operational_authority: bool = False
    scope: str = SCOPE


def proof_digest(proof):
    budget._shape(proof, RouteProof)
    return budget._hash(asdict(proof))


def _common(snapshot):
    # No per-candidate inflation of inventory, account observations or hard
    # caps. Only the exact prospective Director/request can differ.
    return replace(snapshot, director_route="local", approved_next=None)


def _candidate(proof, approval, now, public=None):
    s, p = proof.snapshot, proof.proposal
    route = s.director_route
    budget.need(proof.source_sha256 == approval.source_sha256
                and proof.goal_sha256 == approval.goal_sha256
                and s.project_id == approval.project_id
                and proof.production_eligible is True
                and budget.integer(proof.approved_score, 1, 100)
                and proof.score_suite == approval.current_suite)
    budget.need(s.scope == "ISOLATED_SYNTHETIC" and s.stop is False
                and s.now == now and s.status == "running"
                and s.used == budget.Counters(0, 0, 0, 0)
                and not any(e.mission_id == s.mission_id for e in s.executions)
                and p.role == "director" and p.step == p.ordinal == 1
                and p.requested_route == route and p.payload_sha256 == approval.goal_sha256 and not p.continuation
                and not p.resume_ack)
    if route == "local":
        budget.need(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,149}", proof.model)
                    is not None and ".." not in proof.model and "//" not in proof.model)
    else:
        budget.need(approval.data_class == "PUBLIC" and approval.offline is False
                    and proof.export_approved is True and route.partition(":")[2] == proof.model)
        row = next(r for r in s.routes if r.route_id == route)
        account = next(a for a in s.accounts if a.provider == route.partition(":")[0])
        # Do not accept a missing shared *or* model window as a known FREE
        # entitlement. Existing evaluator handles identity, freshness, exact
        # scope and conservative consumption; these are extra admission filters.
        budget.need(bool(budget._window_set(account.shared, now))
                    and bool(budget._window_set(row.model, now)))
    d = budget.evaluate_selected_public(s,p,public) if public is not None else budget.evaluate(s, p)
    budget.need(d.status == "ADVISORY_CONTINUE" and d.route == route
                and d.estimated_calls == 1 and d.hard_remaining is not None)
    return Choice("SYNTHETIC_CHOSEN", route, proof.model, d.estimated_calls,
                  d.estimated_tokens, d.estimated_seconds)


def select(approval=None, proofs=(), *, enabled=False, now=None):
    return _select(approval,proofs,enabled=enabled,now=now,public=None)

def select_selected_public(approval,proofs,public,*,enabled=False,now=None):
    if (type(public) is not budget.SelectedPublicAdvisory or type(approval) is not Approval
            or approval.data_class!='PUBLIC' or approval.offline is not False or type(proofs) is not tuple or len(proofs)!=1
            or public.goal_sha256!=approval.goal_sha256 or public.source_sha256!=approval.source_sha256):
        return Choice('HOLD')
    return _select(approval,proofs,enabled=enabled,now=now,public=public)

def _select(approval=None, proofs=(), *, enabled=False, now=None, public=None):
    """Choose once before dispatch; no invocation or fallback after an effect.

    Caller-supplied proofs are not self-approval: the exact ordered digests
    and independent source/suite/goal/project pins must match the approval.
    Neither an approval nor a choice establishes real account eligibility.
    """
    held = Choice("HOLD")
    try:
        if enabled is not True:
            return held
        budget._shape(approval, Approval)
        budget.need(approval.scope == SCOPE and approval.data_class in ("PUBLIC", "PRIVATE")
                    and budget.pin(approval.source_sha256) and budget.pin(approval.goal_sha256)
                    and budget.ident(approval.project_id) and budget.integer(now, 1, 2**63-1)
                    and type(proofs) is tuple and 1 <= len(proofs) <= MAX_CHOICES
                    and len(approval.proof_sha256) == len(proofs))
        budget._fresh(approval.as_of, now, approval.expires)
        budget.need(tuple(proof_digest(p) for p in proofs) == approval.proof_sha256)
        budget.need(len({p.snapshot.director_route for p in proofs}) == len(proofs))
        budget.need(all(_common(p.snapshot) == _common(proofs[0].snapshot) for p in proofs))
        # Gemini first for explicitly approved public export; other proved
        # cloud routes by current-suite score, local last. Private/offline
        # candidates must be local. No route_preview or implicit fallback.
        order = sorted(proofs, key=lambda p: (
            0 if p.snapshot.director_route.startswith("gemini:") else
            2 if p.snapshot.director_route == "local" else 1,
            -p.approved_score, p.snapshot.director_route))
        for proof in order:
            try:
                return _candidate(proof, approval, now,public)
            except (ValueError, StopIteration, KeyError, TypeError):
                continue
        return held
    except (ValueError, TypeError, AttributeError, KeyError, OverflowError, RecursionError):
        return held
