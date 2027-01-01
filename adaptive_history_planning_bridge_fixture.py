"""Combine current adaptive Director advisory and scoped historical forecast.

Two independent cooperating approvals: exact current planning snapshot/next
proposal plus independently observed history from NZ684. The unchanged
adaptive evaluator retains all caps and next-call limits. A job forecast
does not authorize any future calls, lower reservation liability or replace
the current per-operation timeout. Current quota residuals are ceilings,
never pooled; conservative future token liability is full authority charge.

This is a detached, synthetic read-only bridge, not initial/live Director
admission, provider, transport, learning, grant or UI mutation.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import adaptive_resource_budget as budget
import adaptive_history_estimator_fixture as history

VERSION="historical_director_planning_bridge_fixture_v1"
TOKEN=budget.MAX_TOKEN_RESERVATION


@dataclass(frozen=True,slots=True)
class Approval:
    version: str
    approval_id: str
    scope: history.Scope
    route_config_sha256: str
    snapshot_sha256: str
    proposal_sha256: str
    baseline_sha256: str
    history_receipts_sha256: str
    history_approval_id: str
    connection: object = field(repr=False)
    now: int
    enabled: bool
    stop: bool
    confirmed: bool


class FixtureAuthority(ABC):
    @abstractmethod
    def approved(self) -> Approval: ...
    @abstractmethod
    def observe(self) -> Approval: ...
    @abstractmethod
    def claim(self,approval:Approval) -> bool: ...


@dataclass(frozen=True,slots=True)
class PlanningView:
    status: str
    reason: str
    current: budget.Decision | None=None
    historical: history.Estimate | None=None
    full_token_reservation_if_planned: int | None=None
    operational_authority: bool=False
    cap_change: bool=False
    quota_change: bool=False
    learning_change: bool=False


def _need(ok,reason="BINDING"):
    if not ok:
        raise ValueError(reason)


def _check(owner,a,s,p,base,receipts,h_approval,conn,now):
    # The current running mission is not an independent completed historical
    # job. Its actual calls already contribute to current hard residuals.
    # Match the existing LOCAL V2 contract: refuse the whole approved set
    # rather than silently shrink it or reuse it as a fifth history sample.
    _need(type(receipts) is tuple and len(receipts)<=history.MAX_JOBS
          and all(type(r) is history.JobReceipt and r.mission_id!=s.mission_id
                  for r in receipts),"BINDING")
    _need(isinstance(owner,FixtureAuthority) and type(a) is Approval and owner.approved() is a
          and a.version==VERSION and budget.ident(a.approval_id)
          and type(a.scope) is history.Scope and a.scope==base.scope
          and a.connection is conn and a.history_approval_id==h_approval.approval_id
          and a.approval_id!=a.history_approval_id
          and a.snapshot_sha256==history.digest(s) and a.proposal_sha256==history.digest(p)
          and a.baseline_sha256==history.digest(base)
          and a.history_receipts_sha256==history.digest(receipts)
          and type(a.now) is int and a.now==now==s.now and a.enabled is True
          and a.stop is False and a.confirmed is True,"APPROVAL")
    r=next((r for r in s.routes if r.route_id==p.requested_route),None)
    _need(r is not None and budget.pin(a.route_config_sha256)
          and r.config_sha256==a.route_config_sha256,"SCOPE")
    # Local model/account aliases have no live identity evidence here. This
    # first slice restricts to explicit cloud route with a matching account
    # in the current evaluator; model alias is independently approved metadata.
    _need(p.role==base.scope.role=="director" and p.requested_route==base.scope.route
          and base.scope.project==s.project_id and r.route_id!="local"
          and r.account_id==base.scope.account and budget.ident(base.scope.model),"SCOPE")
    other=owner.observe()
    _need(type(other) is Approval and other is not a and other==a and owner.approved() is a,"APPROVAL")


def _hard_limits(decision):
    h=decision.hard_remaining
    _need(type(h) is budget.HardRemaining)
    # All next planned calls are the same Director role/explicit cloud route;
    # every call consumes a step, one cloud call and a grant/project action.
    return history.Amount(min(h.steps,h.cloud,h.grant_actions,h.grant_calls,h.project_steps,
                              h.project_cloud,h.project_actions,h.project_calls),
                          min(h.grant_tokens,h.project_tokens),h.deadline_seconds)


def plan(owner,approval,snapshot,proposal,history_owner,history_approval,connection,base,receipts,
         *,now,enabled,stop):
    if stop is not False or enabled is not True:
        return PlanningView("HOLD","STOP_OR_OFF")
    try:
        _need(type(snapshot) is budget.Snapshot and type(proposal) is budget.Proposal
              and type(base) is history.JobBaseline and type(history_approval) is history.Approval
              and type(now) is int and now==snapshot.now)
        current=budget.evaluate(snapshot,proposal)
        if current.status!="ADVISORY_CONTINUE":
            return PlanningView("HOLD",current.reason,current)
        _need(current.route==proposal.requested_route and current.estimated_calls==1)
        _check(owner,approval,snapshot,proposal,base,receipts,history_approval,connection,now)
        _need(owner.claim(approval) is True,"APPROVAL")
        _check(owner,approval,snapshot,proposal,base,receipts,history_approval,connection,now)
        hard=_hard_limits(current)
        # Exact hard ceilings, not arbitrary job budgets. The static job
        # token and call forecast must cover the existing next-call estimate;
        # its seconds forecast is observed wall time, NOT operation timeout.
        _need(base.hard==hard and base.static.calls>=current.estimated_calls
              and base.static.tokens>=current.estimated_tokens,"HARD_BINDING")
        forecast=history.estimate(history_owner,history_approval,connection,base,receipts,
                                  now=now,enabled=enabled,stop=stop)
        _check(owner,approval,snapshot,proposal,base,receipts,history_approval,connection,now)
        _need(budget.evaluate(snapshot,proposal)==current,"BINDING")
        if forecast.status!="ADVISORY_ONLY":
            return PlanningView(forecast.status,forecast.reason,current,forecast)
        f=forecast.planning_proposal
        _need(type(f) is history.Amount and forecast.unchanged_hard==hard
              and forecast.operational_authority is False and forecast.cap_change is False
              and forecast.learning_change is False)
        liability=f.calls*TOKEN
        if liability>hard.tokens:
            return PlanningView("HOLD_HARD_CAP","FULL_TOKEN_RESERVATION_EXCEEDS_CAP",current,forecast,liability)
        for scope,metric,left in current.hard_remaining.windows:
            if metric in ("rpm","rpd","monthly","safety_rpd"):
                demand=f.calls
            elif metric in ("tpm","tpd"):
                demand=liability
            else:
                return PlanningView("HOLD","QUOTA_METRIC_UNSUPPORTED",current,forecast,liability)
            if demand>left:
                return PlanningView("HOLD_QUOTA","FORECAST_EXCEEDS_CURRENT_WINDOW",current,forecast,liability)
        return PlanningView("ADVISORY_CONTEXT_ONLY","FITS_CURRENT_OBSERVED_CEILINGS",current,forecast,liability)
    except Exception as exc:
        fixed={"BINDING","APPROVAL","SCOPE","HARD_BINDING"}
        return PlanningView("HOLD",str(exc) if type(exc) is ValueError and str(exc) in fixed else "INVALID")
