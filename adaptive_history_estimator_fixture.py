"""Empirical job budget advisory from actual disposable ledger observations.

Existing adaptive_resource_budget is unchanged. No production DB, grant,
reservation, provider, learning weight or dispatch. The independent cooperating
fixture authority supplies exact objective/model/account/scope and terminal
time witnesses absent from the existing execution ledger. Dispatch timestamp
is checked via operation_deadline minus reserved_seconds; finish time is an
independent synthetic observation, NOT inferred from timeout. Only successful
complete rows with exact observed/reserved metrics are counted as one job.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict, field
import hashlib
import json
import sqlite3

import adaptive_resource_budget as budget

VERSION="historical_budget_advisory_fixture_v1"
MAX_JOBS=64
MAX_CALLS_PER_JOB=16
MIN_JOBS=5
MAX_AGE=30*86400
MAX_METADATA=128*1024


@dataclass(frozen=True,slots=True)
class Scope:
    project: str
    objective: str
    role: str
    route: str
    model: str
    account: str


@dataclass(frozen=True,slots=True)
class Amount:
    calls: int
    tokens: int
    seconds: int


@dataclass(frozen=True,slots=True)
class JobBaseline:
    scope: Scope
    static: Amount
    hard: Amount


@dataclass(frozen=True,slots=True)
class ExecutionWitness:
    execution_id: str
    fingerprint: str
    binding: str
    started: int
    finished: int
    observed_calls: int
    observed_tokens: int
    reserved_calls: int
    reserved_tokens: int
    reserved_seconds: int


@dataclass(frozen=True,slots=True)
class JobReceipt:
    receipt_id: str
    observer_id: str
    mission_id: str
    scope: Scope
    completed: int
    expires: int
    executions: tuple[ExecutionWitness,...]


@dataclass(frozen=True,slots=True)
class Approval:
    version: str
    approval_id: str
    connection: sqlite3.Connection = field(repr=False)
    scope: Scope
    baseline_sha256: str
    receipts_sha256: str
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
class Estimate:
    status: str
    reason: str
    jobs: int=0
    excluded: int=0
    observed_p90: Amount | None=None
    reserved_p90: Amount | None=None
    planning_proposal: Amount | None=None
    unchanged_hard: Amount | None=None
    evidence_sha256: str | None=None
    operational_authority: bool=False
    cap_change: bool=False
    learning_change: bool=False


def _need(ok,reason="INVALID"):
    if not ok:
        raise ValueError(reason)


def digest(value):
    serial=[asdict(x) for x in value] if type(value) is tuple else asdict(value)
    raw=json.dumps(serial,ensure_ascii=True,sort_keys=True,separators=(",",":"),allow_nan=False).encode("ascii")
    _need(len(raw)<=MAX_METADATA)
    return hashlib.sha256(raw).hexdigest()


def _scope(s):
    _need(type(s) is Scope and budget.ident(s.project)
          and type(s.objective) is str and s.objective in ("software-test","engineering-calc","research-check")
          and type(s.role) is str and s.role in budget.ROLES and budget.route_name(s.route)
          and budget.ident(s.model) and budget.ident(s.account))


def _amount(a):
    _need(type(a) is Amount and budget.integer(a.calls,1,6400)
          and budget.integer(a.tokens,1,64000000) and budget.integer(a.seconds,1,86400))


def _time(v):
    return budget.integer(v,0,2**53-1)


def _receipt(r):
    _need(type(r) is JobReceipt)
    _receipt_fields(r,_scope)


def _receipt_fields(r,scope_check):
    # Shared witness checks for versioned fixture-only history scopes; each
    # entry point checks its exact receipt class and its own scope first.
    _need(all(budget.ident(x) for x in (r.receipt_id,r.observer_id,r.mission_id))
          and r.receipt_id!=r.observer_id and r.mission_id!=r.observer_id
          and _time(r.completed) and _time(r.expires) and 0<r.expires-r.completed<=MAX_AGE
          and type(r.executions) is tuple and 1<=len(r.executions)<=MAX_CALLS_PER_JOB)
    scope_check(r.scope)
    for w in r.executions:
        _need(type(w) is ExecutionWitness and budget.ident(w.execution_id)
              and budget.pin(w.fingerprint) and budget.pin(w.binding)
              and _time(w.started) and _time(w.finished) and 0<w.finished-w.started<=w.reserved_seconds
              and type(w.observed_calls) is int and w.observed_calls==1
              and type(w.reserved_calls) is int and w.reserved_calls==1
              and budget.integer(w.reserved_tokens,1,budget.MAX_TOKEN_RESERVATION)
              and budget.integer(w.observed_tokens,1,w.reserved_tokens)
              and budget.integer(w.reserved_seconds,1,480))
    _need(len({w.execution_id for w in r.executions})==len(r.executions)
          and tuple(sorted(r.executions,key=lambda w:w.started))==r.executions
          and all(a.finished<=b.started for a,b in zip(r.executions,r.executions[1:]))
          and r.completed==r.executions[-1].finished)


def _schema(conn):
    _need(type(conn) is sqlite3.Connection and not conn.in_transaction
          and conn.row_factory is None and conn.text_factory is str)
    # This first slice accepts exclusively an in-memory disposable ledger:
    # even a valid-looking persistent real profile is rejected.
    _need(conn.execute("PRAGMA database_list").fetchall()==[(0,"main","")]
          and conn.execute("PRAGMA query_only").fetchone()==(1,)
          and conn.execute("PRAGMA encoding").fetchone()==("UTF-8",))
    from security_control import _SCHEMA
    expected=sorted(stmt.strip() for stmt in _SCHEMA.split(";") if stmt.strip())
    actual=sorted(row[0] for row in conn.execute(
        "SELECT CASE WHEN length(CAST(sql AS BLOB))<=8192 THEN sql ELSE '__oversize__' END "
        "FROM sqlite_schema WHERE sql IS NOT NULL LIMIT 16").fetchall())
    _need(actual==expected and conn.execute(
        "SELECT 1 FROM sqlite_schema WHERE type IN ('view','trigger') LIMIT 1").fetchone() is None)
    _need(conn.execute("SELECT policy,stopped FROM control").fetchall()==[(budget.POLICY_SHA256,0)],"STOP")


def _approval(owner,a,conn,base,receipts,now):
    _need(isinstance(owner,FixtureAuthority) and type(a) is Approval and owner.approved() is a
          and a.version==VERSION and budget.ident(a.approval_id) and a.connection is conn
          and a.scope==base.scope and a.baseline_sha256==digest(base)
          and a.receipts_sha256==digest(receipts) and type(a.now) is int and a.now==now
          and a.enabled is True and a.stop is False and a.confirmed is True,"APPROVAL")
    current=owner.observe()
    _need(type(current) is Approval and current is not a and current==a and owner.approved() is a,"APPROVAL")
    _schema(conn)


def _read(conn,base,receipts,now):
    observed=[];reserved=[];sources=[]
    for r in receipts:
        # Never fetch a foreign/expired job's row contents.
        if r.scope!=base.scope or not r.completed<=now<r.expires or now-r.completed>MAX_AGE:
            continue
        rows=conn.execute("SELECT id,state,cleanup,fingerprint,binding,action,destination,calls,tokens,seconds,"
                          "observed_calls,observed_tokens,operation_deadline,policy FROM main.executions "
                          "WHERE mission=? ORDER BY operation_deadline,id LIMIT ?",
                          (r.mission_id,MAX_CALLS_PER_JOB+1)).fetchall()
        if not rows or any(row[1]!="succeeded" or row[2]!=1 for row in rows):
            continue
        _need(len(rows)==len(r.executions),"EVIDENCE_MISMATCH")
        by_id={row[0]:row for row in rows}
        for w in r.executions:
            row=by_id.get(w.execution_id)
            expected=(w.execution_id,"succeeded",1,w.fingerprint,w.binding,r.scope.role,r.scope.route,
                      w.reserved_calls,w.reserved_tokens,w.reserved_seconds,w.observed_calls,w.observed_tokens,
                      w.started+w.reserved_seconds,budget.POLICY_SHA256)
            _need(row==expected,"EVIDENCE_MISMATCH")
        observed.append(Amount(sum(w.observed_calls for w in r.executions),
                               sum(w.observed_tokens for w in r.executions),
                               r.completed-r.executions[0].started))
        # Sum of per-operation timeout reservations is descriptive liability,
        # not a measured wall-clock duration or a grant deadline.
        reserved.append(Amount(sum(w.reserved_calls for w in r.executions),
                               sum(w.reserved_tokens for w in r.executions),
                               sum(w.reserved_seconds for w in r.executions)))
        sources.append(r)
    return tuple(observed),tuple(reserved),tuple(sources)


def _p90(values):
    # Nearest rank; for five to nine jobs this equals the conservative max.
    index=(9*len(values)+9)//10-1
    return Amount(*(sorted(getattr(v,k) for v in values)[index] for k in ("calls","tokens","seconds")))


def estimate(owner,approval,connection,base,receipts,*,now,enabled,stop):
    """Read-only advisory. Never converts historical usage to permission."""
    if stop is not False or enabled is not True:
        return Estimate("HOLD","STOP_OR_OFF")
    try:
        _need(type(base) is JobBaseline and _time(now))
        _scope(base.scope);_amount(base.static);_amount(base.hard)
        _need(all(getattr(base.static,k)<=getattr(base.hard,k) for k in ("calls","tokens","seconds")))
        _need(type(receipts) is tuple and len(receipts)<=MAX_JOBS)
        for r in receipts:
            _receipt(r)
        _need(len({r.receipt_id for r in receipts})==len(receipts)
              and len({r.mission_id for r in receipts})==len(receipts)
              and len({w.execution_id for r in receipts for w in r.executions})==
                  sum(len(r.executions) for r in receipts),"DUPLICATE")
        _approval(owner,approval,connection,base,receipts,now)
        _need(owner.claim(approval) is True,"APPROVAL")
        _approval(owner,approval,connection,base,receipts,now)
        first=_read(connection,base,receipts,now)
        _approval(owner,approval,connection,base,receipts,now)
        _need(first==_read(connection,base,receipts,now),"EVIDENCE_MISMATCH")
        observed,reserved,sources=first
        n=len(sources)
        if n<MIN_JOBS:
            return Estimate("INSUFFICIENT_EVIDENCE","NEED_FIVE_SUCCESSFUL_SIMILAR_JOBS",n,len(receipts)-n,
                            unchanged_hard=base.hard)
        op,rp=_p90(observed),_p90(reserved)
        proposed=Amount(*(max(getattr(op,k),getattr(base.static,k)) for k in ("calls","tokens","seconds")))
        fits=all(getattr(proposed,k)<=getattr(base.hard,k) for k in ("calls","tokens","seconds"))
        return Estimate("ADVISORY_ONLY" if fits else "HOLD_HARD_CAP",
                        "OBSERVED_P90_STATIC_FLOOR" if fits else "HISTORY_EXCEEDS_EXISTING_CAP",
                        n,len(receipts)-n,op,rp,proposed,base.hard,digest(sources))
    except Exception as exc:
        fixed={"INVALID","APPROVAL","STOP","DUPLICATE","EVIDENCE_MISMATCH"}
        return Estimate("HOLD",str(exc) if type(exc) is ValueError and str(exc) in fixed else "INVALID")
