"""Versioned *planning-only* candidate for specialist 2 + 3/4 continuation.

The existing evaluator and persistent qualification are NOT changed. Existing
evaluator accepts only ordinals <=4, and existing qualification only <=2.
This separate advisory can show that a larger requested plan fits the
already-approved current ceilings, not authorize/reserve/execute any future
invocation or bypass those guards. Every future request would still require
fresh exact payload, receipt, deadline, route, quota and execution admission
after a separately reviewed versioned product integration.

First bounded slice: a local Director, one explicitly selected Gemini
specialist route, no review calls included, no account/route switch, no
fallback. Full per-call authority token reservation conservatively also
bounds every applicable provider token window. No reset credit, paid calls
or refunds; no promise that time remains sufficient for later work.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
import hashlib

import adaptive_resource_budget as budget

VERSION = "adaptive_extension_plan_fixture_v1"
REASONS = ("PARTIAL_WORK_REQUIRES_COMPLETION","PARTIAL_WORK_REQUIRES_VALIDATION")
MAX_LEASE = 30
TOKEN = budget.MAX_TOKEN_RESERVATION


@dataclass(frozen=True, slots=True)
class ExtensionPlan:
    version: str
    project_id: str
    mission_id: str
    work_id: str
    grant_sha256: str
    checkpoint_sha256: str
    inventory_sha256: str
    snapshot_sha256: str
    next_proposal_sha256: str
    director_route: str
    delegate_route: str
    delegate_account: str
    delegate_config_sha256: str
    prior_receipts: tuple
    additional: int
    justification: str
    issued_at: int
    expires: int


@dataclass(frozen=True, slots=True)
class Approval:
    approval_id: str
    plan: ExtensionPlan
    plan_sha256: str
    confirmed: bool
    now: int


class FixtureAuthority(ABC):
    """Independent cooperating fixture owner; issuance and one-use claims."""

    @abstractmethod
    def approved(self) -> Approval: ...

    @abstractmethod
    def observe(self) -> Approval: ...

    @abstractmethod
    def claim(self, approval: Approval) -> bool: ...


@dataclass(frozen=True, slots=True)
class Projection:
    status: str
    reason: str
    planned_specialist_total: int = 0
    additional_director_calls: int = 0
    additional_specialist_calls: int = 0
    additional_total_calls: int = 0
    additional_reserved_tokens: int = 0
    remaining_grant_calls: int = 0
    remaining_project_calls: int = 0
    operational_authority: bool = False
    execution_admission: bool = False


def digest(obj):
    """Canonical exact snapshot/next request/plan binding, no model input."""
    return hashlib.sha256(budget._canonical(obj)).hexdigest()


def _need(condition, reason="INVALID"):
    if not condition:
        raise ValueError(reason)


def _plan_shape(plan):
    _need(type(plan) is ExtensionPlan and type(plan.version) is str and plan.version==VERSION)
    _need(all(budget.ident(x) for x in (plan.project_id,plan.mission_id,plan.work_id,
                                       plan.delegate_account)))
    _need(all(budget.pin(x) for x in (plan.grant_sha256,plan.checkpoint_sha256,
          plan.inventory_sha256,plan.snapshot_sha256,plan.next_proposal_sha256,
          plan.delegate_config_sha256)))
    _need(type(plan.director_route) is str and plan.director_route=="local"
          and budget.route_name(plan.delegate_route) and plan.delegate_route.startswith("gemini:")
          and type(plan.prior_receipts) is tuple and len(plan.prior_receipts)==2
          and all(budget.pin(x) for x in plan.prior_receipts)
          and len(set(plan.prior_receipts))==2
          and type(plan.additional) is int and plan.additional in (3,4)
          and type(plan.justification) is str and plan.justification in REASONS
          and budget.integer(plan.issued_at,0,2**53-1)
          and budget.integer(plan.expires,0,2**53-1)
          and 0<plan.expires-plan.issued_at<=MAX_LEASE)


def _check(owner,approval,plan,now):
    _need(isinstance(owner,FixtureAuthority) and type(approval) is Approval
          and owner.approved() is approval and budget.ident(approval.approval_id)
          and type(approval.plan) is ExtensionPlan and approval.plan==plan
          and budget.pin(approval.plan_sha256) and approval.plan_sha256==digest(plan)
          and approval.confirmed is True and type(approval.now) is int
          and approval.now==now and plan.issued_at<=now<plan.expires,"APPROVAL")
    observed=owner.observe()
    _need(type(observed) is Approval and observed is not approval and observed==approval
          and owner.approved() is approval,"APPROVAL")


def _cloud_windows(snapshot,plan):
    route=next((x for x in snapshot.routes if x.route_id==plan.delegate_route),None)
    account=next((x for x in snapshot.accounts if x.provider=="gemini"),None)
    _need(route is not None and account is not None and
          route.route_id in snapshot.approved_routes and route.route_id in snapshot.grant.routes
          and budget.ident(route.family_id) and route.family_id not in snapshot.excluded_families
          and route.account_id==account.account_id==plan.delegate_account
          and route.config_sha256==account.config_sha256==plan.delegate_config_sha256
          and account.binding_verified is True,"ACCOUNT_OR_ROUTE")
    _need(route.eligible is True and route.tier=="FREE" and route.zero_price is True
          and route.no_fallback is True and account.entitlement=="FREE"
          and account.entitlement_verified is True and "LOCAL" in snapshot.grant.cloud_data,
          "FREE_UNKNOWN")
    budget._fresh(route.as_of,snapshot.now,route.expires)
    budget._fresh(account.as_of,snapshot.now,account.expires)
    _need(route.cooldown_until is not None and route.cooldown_until<=snapshot.now,"COOLDOWN")
    _need(route.context_window is not None and route.input_limit is not None
          and budget.integer(route.context_window,1,2**31-1)
          and budget.integer(route.input_limit,1,route.context_window)
          and budget.integer(route.max_output,1,4096)
          and route.max_output<route.context_window
          and route.neurons_manual is None and route.neurons_input_rate is None
          and route.neurons_output_rate is None,"ROUTE_UNKNOWN")
    shared=budget._window_set(account.shared,snapshot.now)
    account_limits=budget._window_set(account.account,snapshot.now)
    model=budget._window_set(route.model,snapshot.now)
    # Strictly require complete shared, account and model daily evidence for
    # this wider candidate; absence does not become an unlimited window.
    _need("rpd" in shared and "rpd" in account_limits
          and all(k in model for k in ("rpm","tpm","rpd")),"QUOTA_UNKNOWN")
    for group in (shared,account_limits,model):
        for metric,left in group.items():
            _need(metric in ("rpm","rpd","monthly","tpm","tpd"),"QUOTA_UNKNOWN")
            demand=plan.additional*(TOKEN if metric in ("tpm","tpd") else 1)
            _need(left>=demand,"QUOTA_EXHAUSTED")
    if route.route_id in ("gemini:gemini-4-hydrogen","gemini:gemini-3.8-flash"):
        used=sum(e.reserved_calls for e in snapshot.executions
                 if e.mission_id==snapshot.mission_id and e.route==route.route_id)
        _need(used+plan.additional<=8,"HARD_CAP")


def evaluate_extension_plan(owner,approval,snapshot,proposal,plan,*,now,enabled,stop):
    """Return bounded plan capacity or fixed HOLD; never an execution grant."""
    if stop is not False or enabled is not True:
        return Projection("HOLD","STOP_OR_OFF")
    try:
        _plan_shape(plan)
        _need(type(snapshot) is budget.Snapshot and type(proposal) is budget.Proposal
              and type(now) is int and now==snapshot.now,"BINDING")
        # Actual unchanged evaluator MUST continue the first Director request;
        # this wrapper does not call private route cost or fabricate receipts
        # for later ordinals. Current STOP/uncertainty/caps remain decisive.
        baseline=budget.evaluate(snapshot,proposal)
        if baseline.status!="ADVISORY_CONTINUE":
            return Projection("HOLD",baseline.reason)
        _need(proposal.role=="director" and proposal.ordinal==3 and proposal.continuation is True
              and proposal.requested_route=="local" and baseline.route=="local"
              and snapshot.status=="running" and proposal.resume_ack is False
              and snapshot.soft_target==2 and baseline.soft_remaining==0
              and baseline.evidence_refs==plan.prior_receipts
              and plan.director_route==snapshot.director_route
              and (plan.project_id,plan.mission_id,plan.work_id,plan.grant_sha256,
                   plan.checkpoint_sha256,plan.inventory_sha256)==
                  (snapshot.project_id,snapshot.mission_id,snapshot.work_id,
                   snapshot.grant.grant_sha256,snapshot.checkpoint_sha256,snapshot.inventory_sha256)
              and plan.snapshot_sha256==digest(snapshot) and plan.next_proposal_sha256==digest(proposal),
              "BINDING")
        prior=tuple(e for e in snapshot.executions if e.mission_id==snapshot.mission_id
                    and e.work_id==snapshot.work_id and e.role=="delegate")
        _need(len(prior)==2 and all(e.route==plan.delegate_route for e in prior),
              "ACCOUNT_OR_ROUTE")
        _check(owner,approval,plan,now)
        _need(owner.claim(approval) is True,"APPROVAL")
        _check(owner,approval,plan,now)
        # One extra Director per specialist (and no review). Existing limits
        # immutable; check every applicable mission/project/grant residual.
        hard=baseline.hard_remaining
        n=plan.additional
        calls=2*n
        tokens=calls*TOKEN
        _need(type(hard) is budget.HardRemaining and hard.steps>=n
              and hard.local>=n and hard.cloud>=n and hard.project_steps>=n
              and hard.project_local>=n and hard.project_cloud>=n
              and hard.grant_actions>=calls and hard.grant_calls>=calls and hard.grant_tokens>=tokens
              and hard.project_actions>=calls and hard.project_calls>=calls and hard.project_tokens>=tokens
              and "delegate" in snapshot.grant.capabilities,"HARD_CAP")
        _need(snapshot.grant.seconds>=180 and snapshot.project_limit.seconds>=180
              and hard.deadline_seconds>180,"DEADLINE")
        _cloud_windows(snapshot,plan)
        _check(owner,approval,plan,now)
        _need(budget.evaluate(snapshot,proposal)==baseline,"BINDING")
        return Projection("PLANNING_CANDIDATE_ONLY","FITS_CURRENT_CEILINGS",2+n,n,n,calls,tokens,
                          hard.grant_calls-calls,hard.project_calls-calls)
    except budget._Hold as exc:
        return Projection("HOLD",exc.reason)
    except Exception as exc:
        # Fixed diagnostics only; never leak arbitrary exception text.
        reasons={"INVALID","APPROVAL","BINDING","ACCOUNT_OR_ROUTE","FREE_UNKNOWN",
                 "COOLDOWN","ROUTE_UNKNOWN","QUOTA_UNKNOWN","QUOTA_EXHAUSTED","HARD_CAP","DEADLINE"}
        reason=str(exc) if type(exc) is ValueError and str(exc) in reasons else "INVALID"
        return Projection("HOLD",reason)
