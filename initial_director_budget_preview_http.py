"""NZ474 exact initial C fixture bridge; no independent endpoint/authority."""
import json

import adaptive_budget_snapshot as native
import adaptive_resource_budget as budget
import initial_director_budget_preview as initial
from http_routes import Route, parse

FixtureBinding = initial.FixtureBinding
_MODES = ("C_INITIAL", False, False, False)


def _encode(body):
    return json.dumps(body, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode("ascii")


def hold():
    return 503, _encode({"scope": "SYNTHETIC_FIXTURE", "operational_authority": False,
                         "status": "HOLD", "reason": "UNCONFIRMED", "preview": None})


def capture(binding):
    if type(binding) is not FixtureBinding:
        raise ValueError("HOLD")
    return (binding.owner, binding.permit, binding.observations, binding.proposal,
            binding.approval, binding.stop_latch)


def _same(binding, pinned):
    return all(a is b for a, b in zip(capture(binding), pinned)) and len(pinned) == 6


def current_binding(binding, pinned):
    """Late positive-response fence, no estimate/retry or ambient path lookup."""
    try:
        if not _same(binding, pinned):
            return False
        t, _, _ = initial._inputs(binding, *_MODES)
        path = native._owner(binding.owner, t.identity)
        initial._current(binding, path)
        initial._inputs(binding, *_MODES)
        return _same(binding, pinned)
    except Exception:
        return False


def _keys(value, names):
    return (type(value) is dict and len(value) == len(names)
            and all(type(k) is str for k in value) and set(value) == set(names))


def _public(result):
    if (not _keys(result, ("scope", "operational_authority", "status", "reason", "preview"))
            or type(result["scope"]) is not str or result["scope"] != "SYNTHETIC_FIXTURE"
            or result["operational_authority"] is not False
            or type(result["status"]) is not str or result["status"] != "ADVISORY_CONTINUE"
            or type(result["reason"]) is not str or result["reason"] != "ADVISORY"):
        return hold()
    p = result["preview"]
    if (not _keys(p, ("estimated_calls", "estimated_tokens", "estimated_seconds", "soft_remaining", "hard_remaining"))
            or not budget.integer(p["estimated_calls"], 1, 1)
            or not budget.integer(p["estimated_tokens"], 1, 32768)
            or not budget.integer(p["estimated_seconds"], 1, 240)
            or not budget.integer(p["soft_remaining"], 2, 2)):
        return hold()
    h = p["hard_remaining"]
    if not _keys(h, tuple(public for public, _, _ in initial._HARD_FIELDS)):
        return hold()
    hard = {}
    for public, _, cap in initial._HARD_FIELDS:
        if not budget.integer(h[public], 0, cap):
            return hold()
        hard[public] = h[public]
    if hard["mission_cloud"] != 0 or hard["deadline_seconds"] < p["estimated_seconds"]:
        return hold()
    # Copy only bounded allowlisted scalar values. Never serialize the raw result.
    return 200, _encode({"scope": "SYNTHETIC_FIXTURE", "operational_authority": False,
                         "status": "ADVISORY_CONTINUE", "reason": "ADVISORY",
                         "preview": {"estimated_calls": p["estimated_calls"],
                                     "estimated_tokens": p["estimated_tokens"],
                                     "estimated_seconds": p["estimated_seconds"],
                                     "soft_remaining": p["soft_remaining"], "hard_remaining": hard}})


def fixture_preview(route, binding, pinned, server_current):
    """Only invoked by the already authenticated canonical C GET branch."""
    try:
        if (type(route) is not Route or not route.private or len(route.parts) != 4
                or route.parts[:2] != ("api", "autonomous") or route.parts[3] != "budget-preview"
                or route != parse("GET", route.path)):
            return 400, b'{"error":"INVALID"}'
        if (type(binding) is not FixtureBinding or type(binding.permit) is not native.FixturePermit
                or type(binding.permit.identity) is not native.FixtureIdentity
                or not budget.ident(binding.permit.identity.mission_id)):
            return 403, b'{"error":"HOLD_DENIED"}'
        if route.parts[2] != binding.permit.identity.mission_id:
            return 404, b'{"error":"NOT_FOUND"}'
        if server_current() is not True or not _same(binding, pinned):
            return hold()
        # The handler checks actual server P/D exclusion and exact sole C
        # binding, not request-supplied mode flags. No continuation fallback.
        result = initial.preview(binding, mode="C_INITIAL", project_enabled=False,
                                 offline_demo=False, continuation_enabled=False)
        if server_current() is not True or not current_binding(binding, pinned):
            return hold()
        status, data = _public(result)
        if server_current() is not True or not _same(binding, pinned):
            return hold()
        return status, data
    except Exception:
        return hold()
