"""NZ462 aggregate, read-only C fixture preview; never operational authority.

One trusted in-process fixed argument binding. No request-derived path or
permit, no ambient owner, clock, quota or evaluation fallback.
"""
from dataclasses import dataclass
import json
import threading

import adaptive_budget_snapshot as native
import adaptive_resource_budget as budget
import continuation_history_projection as history
import execution_authority as authority
from http_routes import Route, parse

_SCOPE="SYNTHETIC_FIXTURE"
_MAX_SAFE=2**53-1
_HARD_FIELDS=(
    ("mission_steps","steps",40),("mission_local","local",40),
    ("mission_cloud","cloud",30),("mission_tool","tool",24),
    ("grant_actions","grant_actions",80),("grant_calls","grant_calls",70),
    ("grant_tokens","grant_tokens",2000000),
    ("project_steps","project_steps",1280),("project_local","project_local",1280),
    ("project_cloud","project_cloud",1280),("project_tool","project_tool",1280),
    ("project_actions","project_actions",32000),("project_calls","project_calls",6400),
    ("project_tokens","project_tokens",64000000),("deadline_seconds","deadline_seconds",86400),
)


@dataclass(frozen=True,slots=True)
class _FixtureBudgetBinding:
    mission_id:str
    owner:object
    permit:native.FixturePermit
    verifier:history.CurrentVerifier
    witnesses:tuple
    approval:history.PreviewApproval
    observations:native.SyntheticObservations
    proposal:budget.Proposal
    stop_latch:threading.Event


def _valid(binding):
    return (type(binding) is _FixtureBudgetBinding
            and isinstance(binding.owner,native.FixtureOwner)
            and type(binding.permit) is native.FixturePermit
            and type(binding.permit.identity) is native.FixtureIdentity
            and binding.permit.identity.scope=="ISOLATED_SYNTHETIC"
            and budget.ident(binding.mission_id)
            and binding.permit.identity.mission_id==binding.mission_id
            and type(binding.verifier) is history.CurrentVerifier
            and type(binding.witnesses) is tuple and len(binding.witnesses)<=2
            and all(type(w) is history.CurrentReceiptWitness for w in binding.witnesses)
            and type(binding.approval) is history.PreviewApproval
            and type(binding.observations) is native.SyntheticObservations
            and type(binding.proposal) is budget.Proposal
            and binding.proposal.mission_id==binding.mission_id
            and type(binding.stop_latch) is threading.Event
            and binding.stop_latch is authority._STOP)


def _bind_fixture(owner,permit,verifier,witnesses,approval,observations,proposal):
    """Trusted independent fixture injection only. No ordinary setup or lookup."""
    if type(permit) is not native.FixturePermit or type(permit.identity) is not native.FixtureIdentity:
        raise ValueError("HOLD_DENIED")
    binding=_FixtureBudgetBinding(permit.identity.mission_id,owner,permit,verifier,witnesses,
                                  approval,observations,proposal,authority._STOP)
    if not _valid(binding) or binding.stop_latch.is_set():
        raise ValueError("HOLD_DENIED")
    return binding


def _encoded(value):
    return json.dumps(value,ensure_ascii=True,allow_nan=False,separators=(",",":")).encode("ascii")


def _result(status,reason,preview=None,http=200):
    return http,_encoded({"scope":_SCOPE,"operational_authority":False,
                          "status":status,"reason":reason,"preview":preview})


def _number(value,maximum,minimum=0):
    return type(value) is int and minimum<=value<=min(maximum,_MAX_SAFE)


def _public(result,binding):
    """Allowlist counts only. Invalid or inconsistent outputs never escape."""
    if (type(result) is not history.Projection or result.operational_authority is not False
            or type(result.status) is not str or result.status not in ("ADVISORY_CONTINUE","PARTIAL_HOLD","HOLD")
            or type(result.reason) is not str):
        raise ValueError("HOLD")
    if result.decision is None:
        if result.status!="HOLD" or result.snapshot is not None or result.reason not in history._REASONS:
            raise ValueError("HOLD")
        return _result("HOLD",result.reason,http=503)
    d=result.decision
    if type(d) is not budget.Decision or d.status!=result.status or d.reason!=result.reason or d.reason not in budget.REASONS:
        raise ValueError("HOLD")
    budget._shape(d,budget.Decision)
    refs=tuple(w.qualification_sha256 for w in binding.witnesses)
    if d.status in ("ADVISORY_CONTINUE","PARTIAL_HOLD"):
        if not refs or d.evidence_refs!=refs or not all(budget.pin(v) for v in refs):
            raise ValueError("HOLD")
    elif d.evidence_refs:
        raise ValueError("HOLD")
    if d.status=="ADVISORY_CONTINUE":
        snap=result.snapshot
        if (type(snap) is not budget.Snapshot or snap.scope!="ISOLATED_SYNTHETIC"
                or snap.mission_id!=binding.mission_id or snap.approved_next!=binding.proposal
                or snap.as_of!=binding.permit.as_of or snap.now!=binding.permit.now
                or snap.stop is not False or d.route!=snap.director_route
                or d.reason!="ADVISORY" or not budget.route_name(d.route)
                or not _number(d.estimated_calls,1,1) or not _number(d.estimated_tokens,32768,1)
                or not _number(d.estimated_seconds,240,1)):
            raise ValueError("HOLD")
    elif (result.snapshot is not None or d.reason=="ADVISORY" or d.route is not None
          or any(v is not None for v in (d.estimated_calls,d.estimated_tokens,d.estimated_seconds))):
        raise ValueError("HOLD")
    if d.soft_remaining is not None and not _number(d.soft_remaining,2):
        raise ValueError("HOLD")
    if d.status in ("ADVISORY_CONTINUE","PARTIAL_HOLD") and d.soft_remaining!=2-len(refs):
        raise ValueError("HOLD")
    h=d.hard_remaining
    if h is None:
        if d.status=="ADVISORY_CONTINUE":raise ValueError("HOLD")
        return _result(d.status,d.reason)
    if type(h) is not budget.HardRemaining or d.soft_remaining is None:
        raise ValueError("HOLD")
    hard={}
    for public,source,cap in _HARD_FIELDS:
        value=getattr(h,source)
        if not _number(value,cap):raise ValueError("HOLD")
        hard[public]=value
    # Never emit windows, route, evidence refs, snapshot or identity.
    return _result(d.status,d.reason,{"estimated_calls":d.estimated_calls,
        "estimated_tokens":d.estimated_tokens,"estimated_seconds":d.estimated_seconds,
        "soft_remaining":d.soft_remaining,"hard_remaining":hard})


def fixture_preview(route,binding):
    if (type(route) is not Route or not route.private or len(route.parts)!=4
            or route.parts[:2]!=("api","autonomous") or route.parts[3]!="budget-preview"):
        return 400,_encoded({"error":"INVALID"})
    try:
        if route!=parse("GET",route.path):return 400,_encoded({"error":"INVALID"})
        if not _valid(binding):return 403,_encoded({"error":"HOLD_DENIED"})
        if route.parts[2]!=binding.mission_id:return 404,_encoded({"error":"NOT_FOUND"})
        if binding.stop_latch.is_set():return _result("HOLD","STOP",http=503)
        result=history.project(binding.owner,binding.permit,binding.verifier,binding.witnesses,
                               binding.approval,binding.observations,binding.proposal)
        if not _valid(binding) or binding.stop_latch.is_set():return _result("HOLD","STOP",http=503)
        output=_public(result,binding)
        if not _valid(binding) or binding.stop_latch.is_set():return _result("HOLD","STOP",http=503)
        return output
    except Exception:
        return _result("HOLD","READBACK",http=503)
