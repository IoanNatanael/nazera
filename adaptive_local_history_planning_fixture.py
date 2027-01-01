"""Versioned LOCAL-only empirical advisory; literal no-account scope.

Uses the existing exact read-only disposable ledger and independent synthetic
witnesses. The current local Route stores a config pin, not model bytes or
measured finish; independent cooperating owners supply those synthetic
identities and times. No model access, provider, P/C route, execution, grant,
quota, learning change or persistent profile. Cloud V1 entry points unchanged.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import re
import sqlite3

import adaptive_history_estimator_fixture as history
import adaptive_history_planning_bridge_fixture as old_bridge
import adaptive_resource_budget as budget

VERSION="historical_budget_local_fixture_v2"
PLAN_VERSION="historical_director_local_planning_fixture_v2"
MAX_LEASE=60


@dataclass(frozen=True,slots=True)
class ModelIdentity:
    label: str
    identity_sha256: str
    config_sha256: str


@dataclass(frozen=True,slots=True)
class Scope:
    version: str
    project: str
    objective: str
    role: str
    route: str
    model: ModelIdentity
    account: None = None


@dataclass(frozen=True,slots=True)
class Baseline:
    scope: Scope
    static: history.Amount
    hard: history.Amount


@dataclass(frozen=True,slots=True)
class Receipt:
    version: str
    receipt_id: str
    observer_id: str
    mission_id: str
    scope: Scope
    model_observation_sha256: str
    completed: int
    expires: int
    executions: tuple[history.ExecutionWitness,...]


@dataclass(frozen=True,slots=True)
class Approval:
    version: str
    approval_id: str
    connection: sqlite3.Connection = field(repr=False)
    scope: Scope
    baseline_sha256: str
    receipts_sha256: str
    now: int
    expires: int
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
class CurrentModelWitness:
    version: str
    observation_id: str
    source_sha256: str
    scope: Scope
    mission_id: str
    work_id: str
    snapshot_sha256: str
    proposal_sha256: str
    as_of: int
    expires: int


@dataclass(frozen=True,slots=True)
class PlanApproval:
    version: str
    approval_id: str
    current: CurrentModelWitness
    baseline_sha256: str
    receipts_sha256: str
    history_approval_id: str
    connection: object = field(repr=False)
    now: int
    enabled: bool
    stop: bool
    confirmed: bool


class PlanAuthority(ABC):
    @abstractmethod
    def approved(self) -> PlanApproval: ...
    @abstractmethod
    def observe(self) -> PlanApproval: ...
    @abstractmethod
    def claim(self,approval:PlanApproval) -> bool: ...


_need=history._need
digest=history.digest


def _model(model):
    _need(type(model) is ModelIdentity and type(model.label) is str
          and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,149}",model.label) is not None
          and ".." not in model.label and "//" not in model.label
          and budget.pin(model.identity_sha256) and budget.pin(model.config_sha256),"SCOPE")


def _scope(scope):
    _need(type(scope) is Scope and type(scope.version) is str and scope.version==VERSION and budget.ident(scope.project)
          and type(scope.objective) is str and scope.objective in ("software-test","engineering-calc","research-check")
          and type(scope.role) is str and scope.role in budget.ROLES and type(scope.route) is str and scope.route=="local"
          and scope.account is None,"SCOPE")
    _model(scope.model)


def _receipt(r):
    _need(type(r) is Receipt and type(r.version) is str and r.version==VERSION and budget.pin(r.model_observation_sha256))
    history._receipt_fields(r,_scope)


def _check(owner,a,conn,base,receipts,now):
    _need(isinstance(owner,FixtureAuthority) and type(a) is Approval and owner.approved() is a
          and type(a.version) is str and a.version==VERSION and budget.ident(a.approval_id) and a.connection is conn
          and type(a.scope) is Scope and a.scope==base.scope and a.baseline_sha256==digest(base)
          and a.receipts_sha256==digest(receipts) and type(a.now) is int and a.now==now
          and history._time(a.expires) and now<a.expires<=now+MAX_LEASE
          and a.enabled is True and a.stop is False and a.confirmed is True
          and all(a.approval_id not in (r.receipt_id,r.observer_id,r.mission_id) for r in receipts),"APPROVAL")
    second=owner.observe()
    _need(type(second) is Approval and second is not a and second==a and owner.approved() is a,"APPROVAL")
    history._schema(conn)


def estimate(owner,approval,connection,base,receipts,*,now,enabled,stop):
    """LOCAL exact no-account forecast; existing SQL/readback and p90 reused."""
    if stop is not False or enabled is not True:
        return history.Estimate("HOLD","STOP_OR_OFF")
    try:
        _need(type(base) is Baseline and history._time(now))
        _scope(base.scope);history._amount(base.static);history._amount(base.hard)
        _need(all(getattr(base.static,k)<=getattr(base.hard,k) for k in ("calls","tokens","seconds")))
        _need(type(receipts) is tuple and len(receipts)<=history.MAX_JOBS)
        for r in receipts:_receipt(r)
        _need(len({r.receipt_id for r in receipts})==len(receipts)
              and len({r.mission_id for r in receipts})==len(receipts)
              and len({r.model_observation_sha256 for r in receipts})==len(receipts)
              and len({w.execution_id for r in receipts for w in r.executions})==sum(len(r.executions) for r in receipts),"DUPLICATE")
        _check(owner,approval,connection,base,receipts,now)
        _need(owner.claim(approval) is True,"APPROVAL")
        _check(owner,approval,connection,base,receipts,now)
        first=history._read(connection,base,receipts,now)
        _check(owner,approval,connection,base,receipts,now)
        _need(first==history._read(connection,base,receipts,now),"EVIDENCE_MISMATCH")
        _check(owner,approval,connection,base,receipts,now)
        observed,reserved,sources=first;n=len(sources)
        if n<history.MIN_JOBS:
            return history.Estimate("INSUFFICIENT_EVIDENCE","NEED_FIVE_SUCCESSFUL_SIMILAR_JOBS",n,len(receipts)-n,
                                    unchanged_hard=base.hard)
        op,rp=history._p90(observed),history._p90(reserved)
        proposed=history.Amount(*(max(getattr(op,k),getattr(base.static,k)) for k in ("calls","tokens","seconds")))
        fits=all(getattr(proposed,k)<=getattr(base.hard,k) for k in ("calls","tokens","seconds"))
        return history.Estimate("ADVISORY_ONLY" if fits else "HOLD_HARD_CAP",
                    "OBSERVED_P90_STATIC_FLOOR" if fits else "HISTORY_EXCEEDS_EXISTING_CAP",
                    n,len(receipts)-n,op,rp,proposed,base.hard,digest(sources))
    except Exception as exc:
        fixed={"INVALID","APPROVAL","STOP","DUPLICATE","EVIDENCE_MISMATCH","SCOPE"}
        return history.Estimate("HOLD",str(exc) if type(exc) is ValueError and str(exc) in fixed else "INVALID")


def hard_limits(decision):
    """Exact current LOCAL Director residual. Cloud buckets are not borrowed."""
    h=decision.hard_remaining
    _need(type(h) is budget.HardRemaining and decision.route=="local" and h.windows==(),"HARD_BINDING")
    return history.Amount(min(h.steps,h.local,h.grant_actions,h.grant_calls,h.project_steps,
                              h.project_local,h.project_actions,h.project_calls),
                          min(h.grant_tokens,h.project_tokens),h.deadline_seconds)


def _plan_check(owner,a,s,p,base,receipts,h_approval,conn,now):
    _scope(base.scope)
    _need(isinstance(owner,PlanAuthority) and type(a) is PlanApproval and owner.approved() is a
          and type(a.version) is str and a.version==PLAN_VERSION and budget.ident(a.approval_id)
          and type(a.current) is CurrentModelWitness and type(h_approval) is Approval
          and a.connection is conn and a.history_approval_id==h_approval.approval_id
          and a.approval_id!=a.history_approval_id
          and a.baseline_sha256==digest(base) and a.receipts_sha256==digest(receipts)
          and type(a.now) is int and a.now==now==s.now and a.enabled is True
          and a.stop is False and a.confirmed is True,"APPROVAL")
    w=a.current
    _need(type(w.version) is str and w.version==PLAN_VERSION and budget.ident(w.observation_id) and budget.pin(w.source_sha256)
          and w.observation_id not in (a.approval_id,a.history_approval_id,s.mission_id)
          and type(w.scope) is Scope and type(h_approval.scope) is Scope
          and w.scope==base.scope==h_approval.scope and w.mission_id==s.mission_id
          and w.work_id==s.work_id==p.work_id and w.snapshot_sha256==digest(s)
          and w.proposal_sha256==digest(p) and history._time(w.as_of) and history._time(w.expires)
          and w.as_of<=now<w.expires<=w.as_of+MAX_LEASE
          and all(w.observation_id not in (r.receipt_id,r.observer_id,r.mission_id)
                  and w.source_sha256!=r.model_observation_sha256 for r in receipts)
          and all(r.mission_id!=s.mission_id for r in receipts),"BINDING")
    r=next((x for x in s.routes if x.route_id=="local"),None)
    _need(p.role==base.scope.role=="director" and p.requested_route==s.director_route=="local"
          and base.scope.project==s.project_id and r is not None and r.account_id is None
          and r.model is None and r.config_sha256==base.scope.model.config_sha256,"SCOPE")
    observed=owner.observe()
    _need(type(observed) is PlanApproval and observed is not a and observed==a and owner.approved() is a,"APPROVAL")


def plan(owner,approval,snapshot,proposal,history_owner,history_approval,connection,base,receipts,
         *,now,enabled,stop):
    """One read-only local planning view; no extension/admission authority."""
    View=old_bridge.PlanningView
    if stop is not False or enabled is not True:return View("HOLD","STOP_OR_OFF")
    try:
        _need(type(snapshot) is budget.Snapshot and type(proposal) is budget.Proposal
              and type(base) is Baseline and type(history_approval) is Approval
              and history._time(now) and now==snapshot.now)
        current=budget.evaluate(snapshot,proposal)
        if current.status!="ADVISORY_CONTINUE":return View("HOLD",current.reason,current)
        _need(current.route=="local" and current.estimated_calls==1,"SCOPE")
        _need(type(receipts) is tuple and len(receipts)<=history.MAX_JOBS)
        for r in receipts:_receipt(r)
        _plan_check(owner,approval,snapshot,proposal,base,receipts,history_approval,connection,now)
        _need(owner.claim(approval) is True,"APPROVAL")
        _plan_check(owner,approval,snapshot,proposal,base,receipts,history_approval,connection,now)
        hard=hard_limits(current)
        _need(base.hard==hard and base.static.calls>=current.estimated_calls
              and base.static.tokens>=current.estimated_tokens,"HARD_BINDING")
        forecast=estimate(history_owner,history_approval,connection,base,receipts,now=now,enabled=enabled,stop=stop)
        _plan_check(owner,approval,snapshot,proposal,base,receipts,history_approval,connection,now)
        _need(budget.evaluate(snapshot,proposal)==current,"BINDING")
        # A failed history read/approval/STOP is not an actionable current
        # planning view. Insufficient evidence or measured hard-cap HOLD can
        # retain descriptive current/forecast values, but a generic HOLD cannot.
        if forecast.status=="HOLD":return View("HOLD",forecast.reason)
        if forecast.status!="ADVISORY_ONLY":return View(forecast.status,forecast.reason,current,forecast)
        f=forecast.planning_proposal
        _need(type(f) is history.Amount and forecast.unchanged_hard==hard
              and forecast.operational_authority is False and forecast.cap_change is False
              and forecast.learning_change is False)
        liability=f.calls*budget.MAX_TOKEN_RESERVATION
        if liability>hard.tokens:return View("HOLD_HARD_CAP","FULL_TOKEN_RESERVATION_EXCEEDS_CAP",current,forecast,liability)
        return View("ADVISORY_CONTEXT_ONLY","FITS_CURRENT_LOCAL_CEILINGS",current,forecast,liability)
    except Exception as exc:
        fixed={"BINDING","APPROVAL","SCOPE","HARD_BINDING"}
        return View("HOLD",str(exc) if type(exc) is ValueError and str(exc) in fixed else "INVALID")
