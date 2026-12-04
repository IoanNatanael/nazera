"""Trusted host execution context. Never passed to model or candidate code.

The durable lease is consumed in the same DB transaction as its operational
checkpoint. A later nonblocking child launch must pass the launch fence again.
No additional model-call reservation is made for a subsidiary provider call.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path
import math
import time

from security_control import (
    ExecutionRequest, MissionGrant, SecurityControl, SecurityDenied,
    LAUNCH_GATE, MAX_OPERATION_TOKENS, MAX_TOKENS, MAX_SECONDS,
)
import storage_paths

_ACTIVE = ContextVar("nazera_execution", default=None)


def control():
    return SecurityControl(storage_paths.workspace_data()/"studio.sqlite")


def install_for_mission(db, mission):
    """Only trusted mission admission may install an additive security schema."""
    installed = any('security_granted' in __import__('json').loads(row[0])
                    for row in db.execute("SELECT payload FROM agent_missions"))
    return SecurityControl.in_transaction(db, install=not installed)


def autonomous_grant(m):
    limits=m["limits"]
    caps={"calculate","isa","finish","stop"}
    routes=set()
    if m["mode"]=="live":
        caps.update(("inspect","director","delegate","review"))
        if limits["local"]:
            routes.add("local")
        if m["cloud_confirmed"] and limits["cloud"]:
            routes.update(m["routes"])
        if m["public_network"]:
            caps.update(("research","data"))
            routes.update(("crossref","nasa_power"))
        if m["lab"]:
            caps.add("lab")
        if m.get("engineering_models"):
            caps.add("simulate")
    calls=limits["local"]+limits["cloud"]
    return MissionGrant(m["id"],frozenset(caps),frozenset(routes),
                        limits["steps"]*2,calls,min(MAX_TOKENS,calls*MAX_OPERATION_TOKENS),
                        limits["seconds"],m["deadline"],
                        frozenset({"PUBLIC","LOCAL"} if m["cloud_confirmed"] or m["public_network"] else {"PUBLIC"}))


def request(m, kind, args, *, route="", refs=()):
    # Mission and provider quotas are ceilings on the same invocation, not
    # additive usage counters. The execution ledger stores one reservation.
    remaining=math.floor(m["deadline"]-time.time())-1
    caps={"director":240 if route=="local" else 180,
          "delegate":240 if route=="local" else 180,
          "review":240 if route=="local" else 180,
          "simulate":480,"lab":180,"research":45,"data":90}
    if remaining<1:
        raise SecurityDenied("deadline")
    model=kind in ("director","delegate","review","local_model")
    return ExecutionRequest.create(m["id"],kind,args,destination=route,
          references=tuple(refs), data_class="LOCAL",
          calls=int(model),tokens=MAX_OPERATION_TOKENS if model else 0,
          seconds=min(remaining,caps.get(kind,5)))


@dataclass
class ActiveExecution:
    mission_id: str
    execution_id: str
    action: str
    route: str
    seconds: int
    model_used: bool = False


@contextmanager
def scope(mission_id, execution_id, action, route="", seconds=1):
    if _ACTIVE.get() is not None:
        raise SecurityDenied("nested_execution")
    active=ActiveExecution(mission_id,execution_id,action,route,seconds)
    token=_ACTIVE.set(active)
    try:
        recheck(active)
        yield active
    finally:
        _ACTIVE.reset(token)


def current():
    return _ACTIVE.get()


def recheck(active=None):
    active=active or current()
    if active is None:
        raise SecurityDenied("lease_required")
    ledger=control()
    ledger.check_running(active.execution_id,active.mission_id)
    slot=ledger.activity()
    if slot is None or slot[0]!=active.mission_id:
        raise SecurityDenied("activity_owner_mismatch")
    return active


def use_model(m,route):
    active=recheck()
    if (active.mission_id!=m["id"] or active.action not in ("director","delegate","review","local_model")
            or active.route!=route or active.model_used):
        raise SecurityDenied("model_dispatch_denied")
    active.model_used=True
    return active


def guarded_launch(launch,*args,**kwargs):
    """Fence a nonblocking launch against trusted host revocation.

    The callback must launch and return a handle immediately, not wait for
    completion. Runtime-specific handle registration/cancellation is WP-04.
    """
    with LAUNCH_GATE:
        recheck()
        return launch(*args,**kwargs)
