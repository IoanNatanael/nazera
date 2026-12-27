"""NZ394 offline comparison. Run only with the isolated test fixture.

The fixture supplies the real autonomous_engine module with inert I/O
dependencies. No mission, free text, route string or policy is accepted.
"""

from dataclasses import dataclass
from enum import Enum, auto
from types import ModuleType

import adapter


def preview(role):
    if role not in ("general", "review"):
        raise AssertionError(role)
    return [{"provider": "fixture", "model": name} for name in ("outside", "a", "b")]


def empty_workspace(_):
    return None


def synthetic_registry():
    return {"fixture-blocked"}


def blocked_registry():
    return {"fixture-only"}


class Sample(Enum):
    ADD = ("synthetic", "Add 2 and 3.")
    FRACTIONS = ("synthetic", "Explain how to add two fractions.")
    PRIME = ("public", "What is a prime number?")


class Case(Enum):
    AUTO = auto()
    LOCAL = auto()
    UNAPPROVED = auto()
    CLOUD_SPENT = auto()
    NO_ROUTE = auto()
    STEPS_SPENT = auto()
    DEMO = auto()
    EXCLUDED = auto()


@dataclass(frozen=True)
class Observation:
    route: str | None
    refusal: str | None
    fingerprint: str | None
    grant: object
    permitted: tuple[str, ...]
    used: tuple
    limits: tuple


@dataclass(frozen=True)
class Comparison:
    deterministic: Observation
    recommendation: adapter.Advice


def _state(case):
    return {
        "id": "0" * 32, "mode": "demo" if case is Case.DEMO else "live",
        "local_model": "fixture", "director": "local", "public_network": False,
        "cloud_confirmed": True, "routes": ["fixture:a", "fixture:b"],
        "limits": {"local": 1, "cloud": 1, "steps": 4, "seconds": 60},
        "used": {"local": int(case is Case.NO_ROUTE),
                 "cloud": int(case in (Case.CLOUD_SPENT, Case.NO_ROUTE)),
                 "steps": 4 if case is Case.STEPS_SPENT else 0},
        "deadline": None, "pause_requested": False, "attempts": {}, "evidence": [],
    }


def _decision(engine, state, case):
    # Direct selector probes isolate route exhaustion from director exhaustion.
    if case is Case.NO_ROUTE:
        return engine.tools.choose_route(state, "general"), None, None
    if case is Case.EXCLUDED:
        return engine.tools.choose_route(state, "review", excluded=("fixture:a",)), None, None
    stop = engine.can_run(state)
    if stop:
        return None, stop[0], None
    requested = {Case.LOCAL: "local", Case.UNAPPROVED: "fixture:outside"}.get(case, "auto")
    action = engine.validate(state, {
        "kind": "delegate", "reason": "fixture", "evidence": [],
        "args": {"task": "fixture-only", "role": "general", "route": requested},
    })
    return action["route"], None, action["fingerprint"]


def compare(engine: ModuleType, case: Case, sample: Sample, *, enabled=False,
            transport: adapter.MemoryTransport | None = None) -> Comparison:
    """Observe a completed decision. Only catalog constants reach the adapter."""
    if (engine.tools.ecosystem.route_preview is not preview
            or engine.workspace is not empty_workspace
            or engine.export_guard.known_secrets not in (synthetic_registry, blocked_registry)
            or not engine.authority.RESTRICTED_SESSION):
        raise RuntimeError("isolated routing fixture required")
    if type(case) is not Case:
        raise ValueError("unknown fixture")
    state = _state(case)
    grant = engine.authority.autonomous_grant(state)
    try:
        route, refusal, fingerprint = _decision(engine, state, case)
    except engine.errors.ExecutionError as error:
        route, refusal, fingerprint = None, error.causes[0].code, None
    except ValueError as error:
        route, refusal, fingerprint = None, str(error), None

    advice = adapter.Advice("disabled")
    if enabled is True:
        if type(sample) is not Sample:
            advice = adapter.Advice("unsupported")
        else:
            advice = adapter.advise(*sample.value, enabled=True, transport=transport)

    if state != _state(case) or grant != engine.authority.autonomous_grant(state):
        raise AssertionError("fixture state or authority changed")
    result = Observation(route, refusal, fingerprint, grant, tuple(state["routes"]),
                         tuple(state["used"].items()), tuple(state["limits"].items()))
    return Comparison(result, advice)
