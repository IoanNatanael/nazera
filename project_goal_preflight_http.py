"""Explicit selected P fixture GET, fixed preparation data only."""
from dataclasses import asdict, fields
import json

from http_routes import Route, parse
import project_goal_preflight as goal
from project_goal_preflight import GoalBinding, GoalApproval, GoalSelection

MAX_RESPONSE_BYTES = 4096
_CATEGORIES = {"software": "SOFTWARE", "engineering": "ENGINEERING", "research": "RESEARCH"}


def hold():
    return 503, b'{"error":"HOLD_DENIED"}'


def capture(binding):
    if type(binding) is not GoalBinding or type(binding.approval) is not GoalApproval:
        return None
    a = binding.approval
    return (binding.owner, a, a.selection, a.server, a.read, a.draft, a.lease,
            a.pin_identity, a.verifier, a.exclusions, a.stop_latch)


def _same(binding, pinned):
    now = capture(binding)
    return (type(now) is tuple and type(pinned) is tuple and len(now) == len(pinned)
            and all(a is b for a, b in zip(now, pinned)))


def _current(binding, read, draft, server, pinned, server_current):
    if (server_current() is not True or not _same(binding, pinned)
            or binding.approval.server is not server
            or binding.approval.read is not read or binding.approval.draft is not draft):
        raise ValueError("HOLD")
    s = binding.approval.selection
    store = goal._current(binding, s, "P")
    if (store is not read.store or not _same(binding, pinned)
            or server_current() is not True):
        raise ValueError("HOLD")
    return store


def current_binding(binding, read, draft, server, pinned, server_current):
    """One exact original protected read after export; no second preview."""
    try:
        store = _current(binding, read, draft, server, pinned, server_current)
        goal._read(store, pinned[2])
        return _current(binding, read, draft, server, pinned, server_current) is store
    except Exception:
        return False


def _wire(result, category):
    # Compare exact typed immutable values before serializing. Equality alone
    # would permit bool/int aliases or custom containers. No result-supplied
    # extra fields or goal-derived text leave the boundary.
    if type(result) is not goal.GoalPreview:
        raise ValueError("HOLD")
    expected = goal._template(category)
    for f in fields(goal.GoalPreview):
        v, e = getattr(result, f.name), getattr(expected, f.name)
        if (type(v) is not type(e)
                or (type(v) is tuple and any(type(x) is not str for x in v))
                or v != e):
            raise ValueError("HOLD")
    raw = json.dumps(asdict(expected), ensure_ascii=True, allow_nan=False,
                     separators=(",", ":")).encode("ascii")
    if not 0 < len(raw) <= MAX_RESPONSE_BYTES:
        raise ValueError("HOLD")
    return raw


def fixture_get(route, binding, read, draft, server, pinned, server_current):
    try:
        if (type(route) is not Route or not route.private or len(route.parts) != 7
                or route.parts[:2] != ("api", "projects")
                or route.parts[3] != "conversations" or route.parts[5] != "goal-preflight"
                or route.parts[6] not in _CATEGORIES or route != parse("GET", route.path)):
            return 400, b'{"error":"INVALID"}'
        if not _same(binding, pinned) or type(binding.approval.selection) is not GoalSelection:
            return 403, b'{"error":"HOLD_DENIED"}'
        s = goal._selection(binding.approval.selection)
        # Exact independently approved pair/category before owner, root or draft.
        if (route.parts[2], route.parts[4], _CATEGORIES[route.parts[6]]) != (
                s.project_id, s.conversation_id, s.category):
            return 404, b'{"error":"NOT_FOUND"}'
        _current(binding, read, draft, server, pinned, server_current)
        result = goal.preview(binding, s, mode="P")
        raw = _wire(result, s.category)
        _current(binding, read, draft, server, pinned, server_current)
        return 200, raw
    except Exception:
        return hold()
