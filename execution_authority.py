"""Trusted host execution context. Never passed to model or candidate code.

The durable lease is consumed in the same DB transaction as its operational
checkpoint. A later nonblocking child launch must pass the launch fence again.
No additional model-call reservation is made for a subsidiary provider call.
"""
from contextlib import contextmanager, closing
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path
import math
import json
import hashlib
import uuid
import time
import threading
import stat

import restricted_policy

from security_control import (
    ExecutionRequest, MissionGrant, SecurityControl, SecurityDenied,
    LAUNCH_GATE, MAX_OPERATION_TOKENS, MAX_TOKENS, MAX_SECONDS, ExecutionOutcome, crossref_wire,
    _deny_scanner, _ScannerFixture, _ScannerPlan, _scanner_fixture_path, _scanner_plan_validate,
)
import storage_paths
import stop_signal

_ACTIVE = ContextVar("nazera_execution", default=None)
_STOP = threading.Event()
_STOP_FLIGHT = threading.Lock()
_STOP_RESULT = None
_STOP_COMPLETE = threading.Event()
_LIVE = {}
_OPERATOR_OWNERS = set()
# Pin the process policy at common-authority initialization, before any caller
# can create a grant, reserve a lease, or enter an operator session.
RESTRICTED_SESSION = restricted_policy.RESTRICTED_SESSION


def native_simulation_denied():
    return RESTRICTED_SESSION


def is_stopped():
    return _STOP.is_set() or stop_signal.requested(storage_paths.workspace_data())

def control():
    return SecurityControl(storage_paths.workspace_data()/"studio.sqlite",anchored=True)


def install_for_mission(db, mission):
    """Only trusted mission admission may install an additive security schema."""
    _deny_scanner(mission.get("id"))
    tables={row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    installed=any('security_granted' in json.loads(row[0])
                  for table in ('missions','agent_missions') if table in tables
                  for row in db.execute("SELECT payload FROM "+table))
    return SecurityControl.in_transaction(db, install=not installed)


def autonomous_grant(m):
    _deny_scanner(m.get("id"))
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
        if m.get("lab") is True:
            import python_lab
            if python_lab.status().get("ready") is True:caps.add("lab")
        if m.get("engineering_models") and not native_simulation_denied():
            caps.add("simulate")
    calls=limits["local"]+limits["cloud"]
    return MissionGrant(m["id"],frozenset(caps),frozenset(routes),
                        limits["steps"]*2,calls,min(MAX_TOKENS,calls*MAX_OPERATION_TOKENS),
                        limits["seconds"],m["deadline"],
                        frozenset({"PUBLIC","LOCAL"} if m["cloud_confirmed"] or m["public_network"] else {"PUBLIC"}))


def request(m, kind, args, *, route="", refs=(),_run=None):
    _deny_scanner(m.get("id"),kind)
    # Mission and provider quotas are ceilings on the same invocation, not
    # additive usage counters. The execution ledger stores one reservation.
    data_class='LOCAL'
    if _run is not None:
        from project_mission_execution import _run_current,_check_action,LocalRun,GeminiRun,SoftwareRun,_full_gemini,ResearchRun,PumpRun
        _run_current(_run,m['id'])
        if type(_run) is PumpRun:
            if kind!='pump_publish_v1' or route or refs or _run.phase!='action':raise SecurityDenied('selected_recipe')
            _check_action(_run,args)
        elif type(_run) is ResearchRun:
            if kind!='research_publish_v1' or route or refs or _run.phase!='action':raise SecurityDenied('selected_recipe')
            _check_action(_run,args)
        elif type(_run) is SoftwareRun:
            if kind!='software_publish_v1' or route or refs or _run.phase!='action':raise SecurityDenied('selected_recipe')
            _check_action(_run,args)
        elif type(_run) is GeminiRun and kind=='director':
            if _run.phase!='decision' or kind!='director' or route!='gemini:gemini-4-hydrogen' or refs or args!={'prompt':_run.prompt,'structured':True}:raise SecurityDenied('selected_recipe')
            data_class='PUBLIC'
        elif type(_run) is LocalRun and kind=='director':
            if _run.phase!='decision' or route!='local' or refs or args!={'prompt':_run.prompt,'structured':True}:raise SecurityDenied('selected_recipe')
        else:
            _check_action(_run,args)
            if kind not in ('calculate','isa','finish') or kind!=args['kind'] or route or list(refs)!=args['evidence']:raise SecurityDenied('selected_recipe')
    elif is_stopped():raise SecurityDenied('emergency_stop')
    if kind == "simulate" and native_simulation_denied():
        raise SecurityDenied("restricted_native_simulation")
    remaining=math.floor(m["deadline"]-time.time())-1
    caps={"director":240 if route=="local" else 180,
          "delegate":240 if route=="local" else 180,
          "review":240 if route=="local" else 180,
          "local_model":240,"memory":90,
          "simulate":480,"lab":180,"research":45,"data":90,"metadata":120}
    if remaining<1:
        raise SecurityDenied("deadline")
    model=kind in ("director","delegate","review","local_model","memory")
    return ExecutionRequest.create(m["id"],kind,args,destination=route,
          references=tuple(refs), data_class=data_class,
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
    prompt_digest: str = ""
    effect_used: bool = False
    transport_used: bool = False
    transport_claimed: bool = False
    arguments: dict = None
    local_model: str = ""
    references: tuple = ()
    effect_payload: dict = None
    _selected_run: object = None


@contextmanager
def scope(mission_id, execution_id, action, route="", seconds=1, args=None, local_model="", refs=(),*,_run=None):
    _deny_scanner(mission_id,action)
    if _ACTIVE.get() is not None:
        raise SecurityDenied("nested_execution")
    active=ActiveExecution(mission_id,execution_id,action,route,seconds,
                           arguments=json.loads(json.dumps(args or {},allow_nan=False)),local_model=local_model,references=tuple(refs),_selected_run=_run)
    token=_ACTIVE.set(active)
    try:
        if _run is not None:recheck(active,_run=_run)
        else:recheck(active)
        yield active
    finally:
        _ACTIVE.reset(token)


def current():
    return _ACTIVE.get()


def recheck(active=None,*,_run=None):
    active=active or current()
    if active is not None and active._selected_run is not None:
        from project_mission_execution import LocalRun,GeminiRun,SoftwareRun,_reader,_run_current,_check_action,ResearchRun,PumpRun
        scope_run=active._selected_run
        if type(scope_run) is SoftwareRun:
            if active is not current() or (_run is not None and _run is not scope_run) or scope_run.phase!='tool' or active.action!='software_publish_v1' or active.route or active.references or active.local_model or not 1<=active.seconds<=5:raise SecurityDenied('selected_scope')
            _run_current(scope_run,active.mission_id);_check_action(scope_run,active.arguments)
            req=ExecutionRequest.create(active.mission_id,active.action,active.arguments,seconds=active.seconds)
            with _reader(scope_run) as db:
                ledger=SecurityControl.in_transaction(db)
                ledger.check_running(active.execution_id,active.mission_id,binding=req.binding)
                import autonomous_engine as ae
                f=ae.load(db,active.mission_id)['inflight']
                if ledger.activity()!=(active.mission_id,'autonomous') or f.get('security_execution')!=active.execution_id:raise SecurityDenied('selected_scope')
            return active
        if type(scope_run) is ResearchRun:
            if active is not current() or (_run is not None and _run is not scope_run) or scope_run.phase!='tool' or active.execution_id!=scope_run.eid or active.action!='research_publish_v1' or active.route or active.references or active.local_model or not 1<=active.seconds<=5 or any((active.model_used,active.effect_used,active.transport_used,active.transport_claimed)):raise SecurityDenied('selected_scope')
            _run_current(scope_run,active.mission_id);_check_action(scope_run,active.arguments)
            req=ExecutionRequest.create(active.mission_id,active.action,active.arguments,seconds=active.seconds)
            with _reader(scope_run) as db:
                ledger=SecurityControl.in_transaction(db)
                ledger.check_running(active.execution_id,active.mission_id,binding=req.binding)
                import autonomous_engine as ae
                f=ae.load(db,active.mission_id)['inflight']
                if ledger.activity()!=(active.mission_id,'autonomous') or f.get('security_execution')!=active.execution_id:raise SecurityDenied('selected_scope')
            return active
        if type(scope_run) is PumpRun:
            if active is not current() or (_run is not None and _run is not scope_run) or scope_run.phase!='tool' or active.execution_id!=scope_run.eid or active.action!='pump_publish_v1' or active.route or active.references or active.local_model or not 1<=active.seconds<=5 or any((active.model_used,active.effect_used,active.transport_used,active.transport_claimed)):raise SecurityDenied('selected_scope')
            _run_current(scope_run,active.mission_id);_check_action(scope_run,active.arguments)
            req=ExecutionRequest.create(active.mission_id,active.action,active.arguments,seconds=active.seconds)
            with _reader(scope_run) as db:
                ledger=SecurityControl.in_transaction(db)
                ledger.check_running(active.execution_id,active.mission_id,binding=req.binding)
                import autonomous_engine as ae
                f=ae.load(db,active.mission_id)['inflight']
                if ledger.activity()!=(active.mission_id,'autonomous') or f.get('security_execution')!=active.execution_id:raise SecurityDenied('selected_scope')
            return active
        if type(scope_run) is GeminiRun:
            from project_mission_execution import _full_gemini,_verify_full_quota,_quota_anchor_fence
            from project_mission_gemini_turn_schema import GEMINI_TURN_ROUTE
            if (not _full_gemini(scope_run) or active is not current() or (_run is not None and _run is not scope_run)):
                raise SecurityDenied('selected_gemini_no_transport')
            _run_current(scope_run,active.mission_id)
            if active.action=='director':
                if (scope_run.phase not in ('quota_bound','transport') or active.route!=GEMINI_TURN_ROUTE
                        or active.execution_id!=scope_run.eid or active.local_model or active.references
                        or active.arguments!={'prompt':scope_run.prompt,'structured':True}):raise SecurityDenied('selected_scope')
                calls,tokens,data=1,32768,'PUBLIC'
            else:
                if scope_run.phase!='tool' or active.action!='calculate' or active.route or active.references:raise SecurityDenied('selected_scope')
                _check_action(scope_run,active.arguments);calls,tokens,data=0,0,'LOCAL'
            _verify_full_quota(scope_run)
            req=ExecutionRequest.create(active.mission_id,active.action,active.arguments,destination=active.route,
                references=active.references,data_class=data,calls=calls,tokens=tokens,seconds=active.seconds)
            with _reader(scope_run) as db:
                ledger=SecurityControl.in_transaction(db)
                ledger.check_running(active.execution_id,active.mission_id,binding=req.binding)
                import autonomous_engine as ae
                f=ae.load(db,active.mission_id)['inflight']
                if ledger.activity()!=(active.mission_id,'autonomous') or f.get('security_execution')!=active.execution_id:raise SecurityDenied('selected_scope')
                if db.execute('SELECT quota_receipt,transport_started FROM executions WHERE id=?',(scope_run.eid,)).fetchone()!=(scope_run.witness.reference,int(scope_run.phase!='quota_bound')):raise SecurityDenied('selected_quota_reference')
            _quota_anchor_fence(scope_run)
            return active
        if type(scope_run) is LocalRun:
            if active is not current() or (_run is not None and _run is not scope_run):raise SecurityDenied('selected_scope')
            _run_current(scope_run,active.mission_id)
            if active.action=='director':
                if (scope_run.phase not in ('director','effect','transport') or active.route!='local' or active.local_model!='fixture-inert'
                        or active.references or active.arguments!={'prompt':scope_run.prompt,'structured':True}):raise SecurityDenied('selected_scope')
                calls,tokens=1,32768
            else:
                if scope_run.phase!='tool' or active.action!='calculate' or active.route or active.references:raise SecurityDenied('selected_scope')
                _check_action(scope_run,active.arguments);calls,tokens=0,0
            req=ExecutionRequest.create(active.mission_id,active.action,active.arguments,destination=active.route,
                references=active.references,data_class='LOCAL',calls=calls,tokens=tokens,seconds=active.seconds)
            with _reader(scope_run) as db:
                ledger=SecurityControl.in_transaction(db)
                ledger.check_running(active.execution_id,active.mission_id,binding=req.binding)
                import autonomous_engine as ae
                f=ae.load(db,active.mission_id)['inflight']
                if ledger.activity()!=(active.mission_id,'autonomous') or f.get('security_execution')!=active.execution_id:raise SecurityDenied('selected_scope')
            return active
    if _run is not None or (active is not None and active._selected_run is not None):
        from project_mission_execution import _reader,_run_current,_check_action
        if (active is None or active._selected_run is not _run or _run is None
                or active.action not in ('calculate','isa','finish') or active.action!=active.arguments.get('kind') or active.route or list(active.references)!=active.arguments.get('evidence') or _run.phase not in ('dispatched','dispatched2','dispatched3')):
            raise SecurityDenied('selected_scope')
        _run_current(_run,active.mission_id);_check_action(_run,active.arguments)
        req=ExecutionRequest.create(active.mission_id,active.action,active.arguments,destination='',
            references=active.references,data_class='LOCAL',calls=0,tokens=0,seconds=active.seconds)
        with _reader(_run) as db:
            ledger=SecurityControl.in_transaction(db)
            ledger.check_running(active.execution_id,active.mission_id,binding=req.binding)
            if ledger.activity()!=(active.mission_id,'autonomous'):raise SecurityDenied('activity_owner_mismatch')
        return active
    if active is not None:_deny_scanner(active.mission_id,active.action)
    if is_stopped():raise SecurityDenied('emergency_stop')
    if active is None:
        raise SecurityDenied("lease_required")
    ledger=control()
    model=active.action in ('director','delegate','review','local_model','memory')
    req=ExecutionRequest.create(active.mission_id,active.action,active.arguments,destination=active.route,
            references=active.references,data_class='LOCAL',calls=int(model),tokens=MAX_OPERATION_TOKENS if model else 0,
            seconds=active.seconds)
    ledger.check_running(active.execution_id,active.mission_id,binding=req.binding)
    # Check successor lineage/plan, exact prompt and selected source bytes at
    # every effect-side recheck. This read ends before quota-store acquisition.
    if len(active.mission_id)==12:
        from security_state import read_transaction,revision_for
        with read_transaction(storage_paths.workspace_data()/'studio.sqlite') as db:
            edge=revision_for(db,active.mission_id)
            if edge:
                import engine
                m=engine._classic_checkpoint(db,active.mission_id)
                joined=SecurityControl.in_transaction(db)
                engine._revision_edge(joined,m)
                engine._revision_route_check(edge)
                row=db.execute('SELECT result_binding FROM executions WHERE id=?',(active.execution_id,)).fetchone()
                pending=json.loads(row[0]) if row and row[0] else {}
                t=engine._classic_task(m,pending.get('task_id'))
                from security_control import classic_task_digest
                if (m['status']!='running' or t['status']!='running' or pending.get('version')!='classic_v2'
                        or pending.get('task_sha256')!=classic_task_digest(t)
                        or active.route!=edge['proposal']['routes'][int(t['kind']=='review')]
                        or pending['source_binding']['prompt_sha256']!=hashlib.sha256(active.arguments['prompt'].encode('utf-8')).hexdigest()):
                    raise SecurityDenied('classic_revision_effect')
                engine.check_classic_sources(m,t,joined,pending['source_binding'])
    if active.route=='local' and active.action in ('director','delegate','review','local_model'):
        expected=active.arguments.get('model')
        if expected is None and not active.mission_id.startswith('operator:') and len(active.mission_id)==32:
            import autonomous_engine
            expected=autonomous_engine.get(active.mission_id)['local_model']
        if expected is not None and active.local_model!=expected:
            raise SecurityDenied('model_binding_mismatch')
    slot=ledger.activity()
    if slot is None or slot[0]!=active.mission_id:
        raise SecurityDenied("activity_owner_mismatch")
    return active


def use_model(m,route,prompt):
    active=recheck()
    if (active.mission_id!=m["id"] or active.action not in ("director","delegate","review","local_model")
            or active.route!=route or active.model_used or not isinstance(prompt,str)
            or ("prompt" in active.arguments and active.arguments["prompt"]!=prompt)):
        raise SecurityDenied("model_dispatch_denied")
    active.model_used=True
    active.prompt_digest=hashlib.sha256(prompt.encode("utf-8")).hexdigest()
    return active

def provider_sink(route,prompt,settings=None):
    """Last trusted adapter check before an external/local inference request."""
    with LAUNCH_GATE:
        active=recheck()
        from project_mission_execution import _full_gemini
        if _full_gemini(active._selected_run):raise SecurityDenied('selected_prebound_effect')
        if not isinstance(prompt,str) or (settings is not None and not isinstance(settings,dict)):
            raise SecurityDenied("provider_effect_denied")
        digest=hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        if (not active.model_used or active.route!=route or active.prompt_digest!=digest
                or active.effect_used or (route=="local" and active.local_model
                                          and (settings or {}).get("model")!=active.local_model)):
            raise SecurityDenied("provider_effect_denied")
        if route=='local':
            from secure_http import _deny_local_cloud_model
            _deny_local_cloud_model((settings or {}).get('model'))
        import export_guard
        if not export_guard.permitted(prompt.encode("utf-8")):
            raise SecurityDenied("known_secret_or_registry_unavailable")
        payload={"prompt_sha256":digest,"settings":settings or {}}
        from project_mission_execution import LocalRun,_phase_writer
        if type(active._selected_run) is LocalRun:
            from project_mission_local_turn_schema import settings as expected_settings
            if payload!={'prompt_sha256':digest,'settings':expected_settings(active.seconds)}:raise SecurityDenied('selected_effect')
            with _phase_writer(active._selected_run,'local_effect') as db:
                SecurityControl.in_transaction(db).bind_effect(active.execution_id,active.mission_id,route,payload,identity={'prompt_sha256':digest})
        else:control().bind_effect(active.execution_id,active.mission_id,route,payload,
                              identity={"prompt_sha256":digest})
        active.effect_payload=json.loads(json.dumps(payload,allow_nan=False))
        active.effect_used=True
        return active

def tool_sink(kind,route,payload):
    with LAUNCH_GATE:
        active=recheck()
        if (not isinstance(kind,str) or not isinstance(route,str) or not isinstance(payload,dict)
                or active.action!=kind or active.route!=route or active.effect_used):
            raise SecurityDenied("tool_effect_denied")
        if not isinstance(active.arguments,dict):raise SecurityDenied("tool_arguments_changed")
        expected=active.arguments.get("args",active.arguments)
        if not isinstance(expected,dict):raise SecurityDenied("tool_arguments_changed")
        if kind=="research" and expected.get("query")!=payload.get("query"):
            raise SecurityDenied("tool_arguments_changed")
        if route=="crossref":
            if kind!="research" or set(payload)!={"query"}:raise SecurityDenied("crossref_disclosure_denied")
            crossref_wire(payload["query"])  # bind_effect checks the reserved approval atomically
        if kind=="data" and expected!=payload:
            raise SecurityDenied("tool_arguments_changed")
        if kind=="memory" and payload.get("texts")!=expected.get("texts",[expected.get("query")]):
            raise SecurityDenied("tool_arguments_changed")
        import export_guard
        if not export_guard.permitted(json.dumps(payload,ensure_ascii=False,allow_nan=False).encode()):
            raise SecurityDenied('known_secret_or_registry_unavailable')
        control().bind_effect(active.execution_id,active.mission_id,route,payload)
        active.effect_payload=json.loads(json.dumps(payload,allow_nan=False))
        active.effect_used=True
        return active


def effect_payload():
    active=recheck()
    if not active.effect_used or active.effect_payload is None:raise SecurityDenied('effect_not_bound')
    from project_mission_execution import LocalRun,_reader,_full_gemini
    if type(active._selected_run) is LocalRun or _full_gemini(active._selected_run):
        with _reader(active._selected_run) as db:SecurityControl.in_transaction(db).verify_effect(active.execution_id,active.effect_payload)
    else:control().verify_effect(active.execution_id,active.effect_payload)
    return active.effect_payload


def provider_reservation(route):
    active=recheck()
    from project_mission_execution import _full_gemini
    if _full_gemini(active._selected_run):raise SecurityDenied('selected_prebound_quota')
    if active.route!=route or not active.effect_used or active.transport_claimed:
        raise SecurityDenied("quota_binding_denied")
    return active.execution_id

def quota_lineage(mission,execution_id,model,cap):
    _deny_scanner(mission)
    from security_state import read_transaction,revision_for,anchor_path
    path=storage_paths.workspace_data()/'studio.sqlite'
    if not mission or not path.exists() and not anchor_path(path).exists():return (mission,),cap,()
    with read_transaction(path) as db:
        edge=revision_for(db,mission)
        if not edge:return (mission,),cap,()
    active=current()
    if (edge['successor']!=mission or active is None or active.execution_id!=execution_id
            or active.mission_id!=mission or active.route!='gemini:'+model or not active.effect_used or active.transport_claimed):
        raise SecurityDenied('classic_revision_quota')
    recheck(active)
    if cap!=edge['proposal']['limits']['calls']:raise SecurityDenied('classic_revision_quota')
    return (edge['predecessor'],edge['successor']),cap,tuple(edge['proposal']['quota_links'])


def validate_quota(active,receipt):
    if not isinstance(receipt,str) or ':' not in receipt or ':' not in active.route:
        raise SecurityDenied('quota_binding_denied')
    provider,model=active.route.split(':',1)
    source,_,ident=receipt.partition(':')
    if source!=provider or not ident.isascii() or not ident.isdecimal() or len(ident)>18 or int(ident)<1:
        raise SecurityDenied('quota_binding_denied')
    if provider=='gemini':
        import quotas
        valid=quotas.reservation_matches(active.execution_id,model,int(ident))
    else:
        import external_providers as xp
        valid=xp.reservation_matches(active.execution_id,provider,model,int(ident))
    if not valid:raise SecurityDenied('quota_binding_denied')


def record_quota(route,receipt):
    with LAUNCH_GATE:
        active=recheck()
        from project_mission_execution import _full_gemini
        if _full_gemini(active._selected_run):raise SecurityDenied('selected_prebound_quota')
        if active.route!=route or not active.effect_used:
            raise SecurityDenied("quota_binding_denied")
        validate_quota(active,receipt)
        control().record_quota(active.execution_id,active.mission_id,receipt)

def begin_transport():
    """Called under launch gate at the actual first byte of a request."""
    active=recheck()
    if not active.effect_used or active.transport_claimed:
        raise SecurityDenied("transport_not_authorized")
    quota_required=active.action in ('director','delegate','review','local_model') and active.route!='local'
    # NVIDIA specialized operator calls also consume an external reservation.
    quota_required=quota_required or (active.route.startswith('nvidia:') and active.action!='metadata')
    from project_mission_execution import LocalRun,_phase_writer,_full_gemini,_verify_full_quota
    if _full_gemini(active._selected_run):
        run=active._selected_run
        if not quota_required or active.action!='director' or run.phase!='quota_bound' or active.execution_id!=run.eid:
            raise SecurityDenied('selected_transport')
        _verify_full_quota(run)
        with _phase_writer(run,'gemini_transport') as db:
            ledger=SecurityControl.in_transaction(db)
            if ledger.quota_receipt(run.eid)!=run.witness.reference:raise SecurityDenied('selected_quota_reference')
            ledger.begin_transport(active.execution_id,active.mission_id,active.route,True)
        active.transport_claimed=True
        return
    if type(active._selected_run) is LocalRun:
        if quota_required or active.route!='local' or active.action!='director':raise SecurityDenied('selected_transport')
        with _phase_writer(active._selected_run,'local_transport') as db:
            SecurityControl.in_transaction(db).begin_transport(active.execution_id,active.mission_id,'local',False)
        active.transport_claimed=True
        return
    ledger=control()
    if quota_required:validate_quota(active,ledger.quota_receipt(active.execution_id))
    if active.route=="crossref":
        query=effect_payload()["query"]
        ledger.begin_transport(active.execution_id,active.mission_id,active.route,quota_required,crossref_query=query)
    else:
        ledger.begin_transport(active.execution_id,active.mission_id,active.route,quota_required)
    active.transport_claimed=True

def approve_crossref(mission,query):
    """Only the authenticated operator route calls this trusted entry point."""
    _deny_scanner(mission)
    with LAUNCH_GATE:
        if current() is not None or is_stopped():raise SecurityDenied("crossref_operator_required")
        url,_,_,_=crossref_wire(query)
        import export_guard
        if not export_guard.permitted(query.encode("utf-8")) or not export_guard.permitted(url.encode("ascii")):
            raise SecurityDenied("known_secret_or_registry_unavailable")
        return control().approve_crossref(mission,query)


def crossref_transport():
    """Revalidate the exact bound disclosure immediately before HTTP admission/send."""
    active=recheck()
    if active.route!="crossref" or active.action!="research" or active.transport_claimed:
        raise SecurityDenied("crossref_disclosure_denied")
    effect=effect_payload()
    if set(effect)!={"query"}:raise SecurityDenied("crossref_disclosure_denied")
    control().check_crossref(active.execution_id,active.mission_id,effect["query"])
    return crossref_wire(effect["query"])


def guarded_launch(launch,*args,**kwargs):
    """Fence a nonblocking launch against trusted host revocation.

    The callback must launch and return a handle immediately, not wait for
    completion. Runtime-specific handle registration/cancellation is WP-04.
    """
    with LAUNCH_GATE:
        recheck()
        return launch(*args,**kwargs)

def tracked_launch(launch,cancel):
    """Atomically register a trusted nonblocking child launch before releasing the fence."""
    with LAUNCH_GATE:
        active=recheck()
        handle=launch()
        token=uuid.uuid4().hex
        _LIVE[token]=(active.mission_id,active.execution_id,lambda:cancel(handle))
        return handle,token

def untrack(token):
    with LAUNCH_GATE:
        _LIVE.pop(token,None)

def _cancel_callbacks(mid=None):
    with LAUNCH_GATE:
        return [fn for owner,_,fn in _LIVE.values() if mid is None or mid==owner]

def _cancel_all(callbacks):
    errors=0
    for callback in callbacks:
        try:callback()
        except Exception:errors+=1
    return errors

def request_emergency_stop():
    """Authenticated host ingress: only latch, no gate, storage or callback."""
    _STOP.set()
    return {"state":"STOP_REQUESTED","stopped":True,"persisted":False,
            "persistence":"PERSISTENCE_UNCONFIRMED","pending":None,"cleanup":"UNCONFIRMED"}


class _StopResult(dict):
    """Private completed/pending flight observation with its exact read owner.

    The witness is not part of the public mapping. In particular a mode-2
    fixture pin comes only from the actual checked STOP writer, never from an
    ambient registry, request, or model. Returning dict(result) cannot expose
    this owner capability.
    """
    __slots__=('_read_witness',)

    def __init__(self,value,read_witness):
        super().__init__(value)
        self._read_witness=read_witness


def emergency_stop():
    """Existing synchronous entry, also the single reconciliation worker.

    A consumed flight is never reset, including on failure. The memory latch
    takes effect first; persistence and cancellation are separate observations.
    """
    global _STOP_RESULT
    requested=request_emergency_stop()
    if not _STOP_FLIGHT.acquire(blocking=False):
        return dict(_STOP_RESULT or requested)
    marker=False;persisted=False;pending=None;errors=None;read_witness=None;marker_root=None
    try:
        try:
            marker_root=Path(storage_paths.workspace_data()).absolute()
            stop_signal.request(marker_root)
            marker=True
        except Exception:
            pass
        try:
            import engine
            with LAUNCH_GATE,engine.conn() as db:
                db.execute("BEGIN IMMEDIATE")
                ledger=install_for_mission(db,{"id":"operator:stop"})
                pending=len(ledger.emergency_stop())
                # Retain only the owner already used by this checked writer.
                # No added read, traversal or authority at STOP admission.
                from security_state import HostConnection
                if type(db) is HostConnection and db._checked:
                    read_witness=(db.host_path,db._fixture,storage_paths._session_paths,
                                  storage_paths.workspace_data,marker_root)
            persisted=True
        except Exception:
            pending=None
        _STOP_RESULT=_StopResult({**requested,"persisted":persisted,"marker_requested":marker,
                      "persistence":"PERSISTENCE_RECORDED" if persisted and marker else "PERSISTENCE_UNCONFIRMED",
                      "pending":pending,"cleanup_errors":None},read_witness if persisted else None)
        try:errors=_cancel_all(_cancel_callbacks())
        except Exception:pass
    finally:
        _STOP_RESULT=_StopResult({**requested,"persisted":persisted,"marker_requested":marker,
                      "persistence":"PERSISTENCE_RECORDED" if persisted and marker else "PERSISTENCE_UNCONFIRMED",
                      "pending":pending,"cleanup_errors":errors,
                      "note":"Remote in-flight effects may be uncertain; no automatic replay."},
                     read_witness if persisted else None)
        _STOP_COMPLETE.set()
    return dict(_STOP_RESULT)


def finish_stop(done, watcher, timeout=2.0):
    """Wake the watcher and report only an observed completed flight."""
    done.set()
    if not _STOP.is_set():
        watcher.join(timeout)
        if not _STOP.is_set():
            return not watcher.is_alive()
    else:
        if not _STOP_COMPLETE.wait(timeout):
            return False
    return bool(_STOP_COMPLETE.is_set() and _STOP_RESULT and
                _STOP_RESULT["persistence"] == "PERSISTENCE_RECORDED")


def watch_stop(done,workspace):
    """Existing independent worker; also sees the fast authenticated latch."""
    while True:
        closing=done.wait(.1)
        try:
            requested=_STOP.is_set() or stop_signal.requested(workspace)
        except Exception:
            requested=True
        if requested:
            emergency_stop()
            return
        if closing:
            return


def revoke_mission(mid):
    with LAUNCH_GATE:
        pending=control().revoke_mission(mid)
    errors=_cancel_all(_cancel_callbacks(mid))
    return {"revoked":True,"pending":len(pending),"cleanup_errors":errors}

def _latched_status():
    result=_STOP_RESULT or {"state":"STOP_REQUESTED","stopped":True,"persisted":False,
                           "persistence":"PERSISTENCE_UNCONFIRMED","pending":None,"cleanup":"UNCONFIRMED"}
    # A mere latch or failed/incomplete flight must return immediately; never
    # create a ledger or retry persistence in response to a status request.
    if result["persisted"] is not True:
        return {**result,"available":False}

    def unknown():
        return {**result,"stopped":True,"persisted":False,"available":False,
                "persistence":"PERSISTENCE_UNCONFIRMED","pending":None,
                "marker_requested":False}

    try:
        # Cached success was historical, not a current anchor observation.
        if type(result) is not _StopResult or result._read_witness is None:
            return unknown()
        path,pin,session,selector,marker_root=result._read_witness
        # The writer already resolved the active workspace. Do not select or
        # initialize any profile from a status poll, even if the singleton
        # disappeared. Cooperating fixtures provide their own exact writer.
        if (path.name!="studio.sqlite" or storage_paths._session_paths is not session
                or storage_paths.workspace_data is not selector
                or session is not None and Path(session.workspace).absolute()!=path.parent):
            return unknown()
        workspace=path.parent
        from security_state import read_transaction
        # The existing protected read has a short SQLite lock timeout and
        # checks the anchor again on exit. It is not a physical I/O deadline.
        # Passing the pin from the actual writer preserves fixture ownership.
        with read_transaction(path,timeout=.1,fixture=pin) as db:
            if db._before is None:
                return unknown()
            current=SecurityControl.in_transaction(db).status()
            if current["stopped"] is not True:
                return unknown()
            marker=False
            if result.get("marker_requested") is True and marker_root==workspace:
                try:marker=stat.S_ISREG((workspace/stop_signal.NAME).lstat().st_mode)
                except OSError:pass
        # No positive projection before a successful reader exit. If the
        # worker published a different flight observation, do not retry.
        if _STOP_RESULT is not result or not _STOP.is_set():
            return unknown()
        return {**result,"stopped":True,"persisted":True,"available":True,
                "marker_requested":marker,"pending":current["pending"],
                "persistence":"PERSISTENCE_RECORDED" if marker and
                   result["persistence"]=="PERSISTENCE_RECORDED" else "PERSISTENCE_UNCONFIRMED"}
    except Exception:
        return unknown()


def status():
    if _STOP.is_set():
        return _latched_status()
    try:
        result=control().status()
        return {**result,"stopped":result["stopped"] or is_stopped(),"available":True}
    except Exception:
        return {"stopped":True,"available":False,"pending":None}

def startup_recover():
    """Only call after acquiring the exclusive application socket."""
    import engine
    import autonomous_engine
    with LAUNCH_GATE:
        if current() is not None or engine.ACTIVE or autonomous_engine.ACTIVE or _OPERATOR_OWNERS or _LIVE:
            raise SecurityDenied('recovery_requires_idle_owner')
        if stop_signal.requested(storage_paths.workspace_data()):emergency_stop()
        with engine.conn() as db:
            db.execute("BEGIN IMMEDIATE")
            ledger=install_for_mission(db,{"id":"operator:startup"})
            if ledger.status()["stopped"]:_STOP.set()
            ledger.recover()



class UncertainExecution(SecurityDenied):
    """The effect may have started. No automatic fallback/retry is permitted."""


def classic_grant(m):
    caps={"calculate","isa","finish","stop"}
    routes=set()
    calls=0
    if m["mode"]=="live":
        caps.add("local_model")
        routes.add("local")
        calls=m.get("budget",60)
        providers=set(m["providers"])
        if "gemini" in providers:
            caps.add("delegate")
            routes.update("gemini:"+x for x in m.get("models",[]))
        if "external_ai" in providers:
            caps.add("delegate")
            routes.update(m.get("external_routes",[]))
        if "lab" in providers:
            import python_lab
            if python_lab.status().get("ready") is True:caps.add("lab")
        if "research" in providers:
            caps.add("research")
            routes.add("crossref")
        if "data" in providers:
            caps.add("data")
            routes.add("nasa_power")
        if "memory" in providers:
            caps.add("memory")
    return MissionGrant(m["id"],frozenset(caps),frozenset(routes),400,calls,
                        min(MAX_TOKENS,calls*MAX_OPERATION_TOKENS),7200,m["security_deadline"],
                        frozenset({"PUBLIC","LOCAL"}))


def claim_classic(db,m):
    if is_stopped():raise SecurityDenied('emergency_stop')
    from security_state import revision_for
    if revision_for(db,m['id']) or m.get('revision_id'):raise SecurityDenied('classic_revision_explicit_start')
    ledger=install_for_mission(db,m)
    if m.get("security_granted"):
        if not ledger.grant_exists(m["id"]):
            raise SecurityDenied("grant_unavailable")
    else:
        m["security_deadline"]=time.time()+7200
        ledger.register_grant(classic_grant(m))
        m["security_granted"]=True
    if m["security_deadline"]<=time.time():
        raise SecurityDenied("deadline")
    if ledger.activity() is not None:
        raise SecurityDenied("activity_busy")
    tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "agent_missions" in tables and any(json.loads(r[0])["status"]=="running"
                    for r in db.execute("SELECT payload FROM agent_missions")):
        raise SecurityDenied("activity_busy")
    if any(json.loads(r[0])["id"]!=m["id"] and json.loads(r[0])["status"] in ("running","planning")
           for r in db.execute("SELECT payload FROM missions")):
        raise SecurityDenied("activity_busy")
    ledger.acquire_activity(m["id"],"classic")


def classic_state(mid):
    import engine
    m=engine.get(mid)
    if (m["status"] not in ("running","planning") or not m.get("security_granted")
            or control().activity()!=(mid,"classic")):
        raise SecurityDenied("classic_mission_not_authorized")
    return m


def _classic_call_legacy(mid,kind,args,callback,route=""):
    """Reserve/consume one exact leaf operation, never authorize a router loop."""
    import engine
    with LAUNCH_GATE,engine.conn() as db:
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("SELECT payload FROM missions WHERE id=?",(mid,)).fetchone()
        if row is None:
            raise SecurityDenied("classic_mission_not_authorized")
        m=json.loads(row[0])
        ledger=SecurityControl.in_transaction(db)
        if engine._revision_edge(ledger,m):raise SecurityDenied('classic_revision_legacy_call')
        if (m["status"] not in ("running","planning") or not m.get("security_granted")
                or ledger.activity()!=(mid,"classic")):
            raise SecurityDenied("classic_mission_not_authorized")
        if kind=="lab":
            import python_lab
            if python_lab.status().get("ready") is not True:raise SecurityDenied("lab_runtime_not_qualified")
        req=request({**m,"deadline":m["security_deadline"]},kind,args,route=route)
        lease=ledger.reserve(req)
        ledger.dispatch(lease,req)
    try:
        with scope(mid,lease.execution_id,kind,route,req.seconds,args=args,local_model=args.get("model","")):
            if kind in ("local_model","delegate","review"):
                use_model(m,route,args["prompt"])
            result=callback()
    except Exception as exc:
        uncertain=kind in ("local_model","memory","delegate","review","lab","research","data","simulate")
        control().finalize(lease.execution_id,ExecutionOutcome("uncertain" if uncertain else "failed",
                                                              not uncertain,uncertain))
        if uncertain:
            raise UncertainExecution("execution_uncertain_no_retry") from None
        raise
    state=control().finalize(lease.execution_id,ExecutionOutcome("succeeded",True,
                                                               observed_calls=req.calls))
    if state!="succeeded":
        raise UncertainExecution("execution_uncertain_no_retry")
    return result



@dataclass(frozen=True)
class ClassicLeaf:
    mission_id: str
    task_id: str
    attempt: str
    execution_id: str
    path: str
    text: str


def classic_call(mid,kind,args,callback,route="",*,task=None,source_binding=None):
    """One exact leaf. Planning keeps its existing non-artifact interface.
    An artifact-producing call must identify the persisted task attempt explicitly.
    """
    if task is None:return _classic_call_legacy(mid,kind,args,callback,route)
    import engine
    import safe_artifacts as safe
    from security_control import classic_prefix
    if type(task) is not tuple or len(task)!=2:
        raise SecurityDenied("classic_result_identity")
    task_id,attempt=task
    with LAUNCH_GATE,engine.conn() as db:
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("SELECT payload FROM missions WHERE id=?",(mid,)).fetchone()
        if row is None:raise SecurityDenied("classic_mission_not_authorized")
        m=json.loads(row[0]);ledger=SecurityControl.in_transaction(db)
        matches=[t for t in m["tasks"] if t["id"]==task_id]
        if (m["status"]!="running" or not m.get("security_granted") or ledger.activity()!=(mid,"classic")
                or len(matches)!=1 or matches[0]["status"]!="running" or matches[0].get("classic_attempt")!=attempt
                or matches[0].get("classic_uncertain")):
            raise SecurityDenied("classic_task_not_authorized")
        saved=matches[0]
        if "manual_input" in saved or "manual_input_digest" in saved:
            raise SecurityDenied("classic_input_not_leaf")
        provider=saved["provider"]
        edge=engine._revision_edge(ledger,m)
        if edge:
            engine._revision_route_check(edge)
            chosen=edge['proposal']['routes'][int(saved['kind']=='review')]
            if kind!='delegate' or route!=chosen:
                raise SecurityDenied('classic_revision_route')
            if db.execute("SELECT 1 FROM executions WHERE mission=? AND result_binding IS NOT NULL AND json_extract(result_binding,'$.task_id')=?",(mid,task_id)).fetchone():
                raise SecurityDenied('classic_revision_no_retry')
        if not ((provider=="ollama" and kind=="local_model" and route=="local")
                or (provider=="gemini" and kind=="delegate" and route.startswith("gemini:"))
                or (provider=="external_ai" and kind=="delegate" and route in m.get("external_routes",[]))
                or (provider=="research" and kind=="research" and route=="crossref")
                or (provider=="python" and kind=="isa" and route=="")
                or (provider=="demo" and kind=="calculate" and route=="")):
            raise SecurityDenied("classic_result_route_hold")
        # Rebuild from current authenticated snapshots in the same reservation
        # transaction. Bind the actual prompt (not just declared dependency IDs).
        source_binding=engine.admit_classic_sources(m,saved,ledger,args,source_binding)
        req=request({**m,"deadline":m["security_deadline"]},kind,args,route=route)
        lease=ledger.reserve(req);ledger.dispatch(lease,req)
        pending=ledger.bind_classic_leaf(lease.execution_id,mid,saved,req,source_binding)
    capture=None;entries=None;digest=None;callback_returned=False;failure=None
    try:
        root=engine.workspace(mid)
        # Recheck at the last host checkpoint before invoking the leaf. The
        # transaction ends before callback; physical scheduling is not fenced.
        with LAUNCH_GATE,engine.conn() as db:
            db.execute("BEGIN IMMEDIATE")
            current=engine._classic_checkpoint(db,mid)
            current_task=engine._classic_task(current,task_id)
            ledger=SecurityControl.in_transaction(db)
            if (current.get('status')!='running' or ledger.activity()!=(mid,'classic')
                    or current_task.get('status')!='running'
                    or current_task.get('classic_uncertain')
                    or is_stopped()):
                raise SecurityDenied('classic_source_not_current')
            from security_control import classic_task_digest
            if classic_task_digest(current_task)!=pending['task_sha256']:
                raise SecurityDenied('classic_source_not_current')
            engine.check_classic_sources(current,current_task,ledger,pending['source_binding'])
        with scope(mid,lease.execution_id,kind,route,req.seconds,args=args,local_model=args.get("model","")):
            if kind in ("local_model","delegate","review"):
                use_model(m,route,args["prompt"])
            with safe.capture_classic_result(root,mid,task_id,attempt,lease.execution_id) as capture:
                result=callback();callback_returned=True
                if type(result) is not str or not result.strip():
                    raise ValueError("Classic result is not bounded text")
                # Exact writer serialization, fixed per-execution destination;
                # no later task-wide materialization or filename attribution.
                digest=safe.write_text(safe.classic_output_folder(),"result.md",result,exclusive=True)
            entries=capture.rows("output")
    except Exception as exc:
        failure=exc
        if capture is not None:
            try:entries=capture.rows("diagnostic")
            except (ValueError,OSError,TypeError,KeyError):entries=None
    uncertain=failure is not None and (callback_returned or capture is None or capture.invalid
                or kind in ("local_model","memory","delegate","review","lab","research","data","simulate"))
    outcome=ExecutionOutcome("uncertain" if uncertain else "failed" if failure else "succeeded",
                             not uncertain,uncertain,observed_calls=req.calls if failure is None else 0)
    try:
        # The callback ran outside the transaction. Terminal outcome and receipt
        # are atomic; anything not captured is never a successful receipt.
        with LAUNCH_GATE,engine.conn() as db:
            db.execute("BEGIN IMMEDIATE")
            ledger=SecurityControl.in_transaction(db)
            fresh=json.loads(db.execute("SELECT payload FROM missions WHERE id=?",(mid,)).fetchone()[0])
            latest=[t for t in fresh["tasks"] if t["id"]==task_id]
            from security_control import classic_task_digest
            if (fresh["status"]!="running" or len(latest)!=1 or latest[0]["status"]!="running"
                    or latest[0].get("classic_uncertain")
                    or classic_task_digest(latest[0])!=pending["task_sha256"]
                    or ledger.activity()!=(mid,"classic")):
                outcome=ExecutionOutcome("uncertain",False,True)
            if outcome.state=="succeeded":
                try:engine.check_classic_sources(fresh,latest[0],ledger,pending["source_binding"])
                except (SecurityDenied,ValueError,TypeError,KeyError,OSError):
                    outcome=ExecutionOutcome("uncertain",False,True)
            state=ledger.finalize(lease.execution_id,outcome)
            if entries:
                if state!="succeeded":entries=[{**entry,"role":"diagnostic"} for entry in entries]
                ledger.seal_classic_leaf(pending,state,entries,capture.folder_identity,digest if state=="succeeded" else None)
            elif state=="succeeded":
                raise SecurityDenied("classic_result_unconfirmed")
    except Exception:
        raise UncertainExecution("execution_uncertain_no_retry") from None
    if state=="uncertain":raise UncertainExecution("execution_uncertain_no_retry") from None
    if failure is not None:raise failure
    if state!="succeeded":raise UncertainExecution("execution_uncertain_no_retry")
    return ClassicLeaf(mid,task_id,attempt,lease.execution_id,
                       classic_prefix(task_id,attempt,lease.execution_id)+"/result.md",result)


@dataclass(frozen=True)
class OperatorSession:
    owner: str
    deadline: float


@contextmanager
def operator_session(capabilities,routes,actions,calls):
    """Exclusive trusted operator activity; bounded, no candidate access."""
    capabilities=frozenset(capabilities)
    for cap in capabilities:_deny_scanner(action=cap)
    if "simulate" in capabilities and native_simulation_denied():
        raise SecurityDenied("restricted_native_simulation")
    import engine
    if current() is not None:
        raise SecurityDenied("nested_execution")
    if is_stopped():raise SecurityDenied('emergency_stop')
    mid="operator:"+uuid.uuid4().hex
    deadline=time.time()+7200
    from security_state import operator_admission
    with LAUNCH_GATE:
        if is_stopped():raise SecurityDenied('emergency_stop')
        with operator_admission(storage_paths.workspace_data()/"studio.sqlite") as db:
            if is_stopped():raise SecurityDenied('emergency_stop')
            ledger=install_for_mission(db,{"id":mid})
            if ledger.activity() is not None:
                raise SecurityDenied("activity_busy")
            tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            for table in ("missions","agent_missions"):
                if table in tables and any(json.loads(r[0])["status"] in ("running","planning")
                                           for r in db.execute("SELECT payload FROM "+table)):
                    raise SecurityDenied("activity_busy")
            ledger.register_grant(MissionGrant(mid,capabilities,frozenset(routes),
                                  actions,calls,min(MAX_TOKENS,calls*MAX_OPERATION_TOKENS),7200,deadline,
                                  frozenset({"LOCAL","PUBLIC"})))
            ledger.acquire_activity(mid,"operator")
        _OPERATOR_OWNERS.add(mid)
    try:
        yield OperatorSession(mid,deadline)
    finally:
        with LAUNCH_GATE:
            try:
                with engine.conn() as db:
                    db.execute("BEGIN IMMEDIATE")
                    ledger=SecurityControl.in_transaction(db)
                    ledger.interrupt_mission(mid)
                    ledger.release_activity(mid)
            finally:
                _OPERATOR_OWNERS.discard(mid)


def operator_leaf(session,kind,args,callback,route=""):
    if type(session) is not OperatorSession:
        raise SecurityDenied("operator_session_required")
    mid=session.owner
    _deny_scanner(mid,kind)
    import engine
    req=request({"id":mid,"deadline":session.deadline},kind,args,route=route)
    with LAUNCH_GATE,engine.conn() as db:
        db.execute("BEGIN IMMEDIATE")
        ledger=SecurityControl.in_transaction(db)
        if ledger.activity()!=(mid,"operator"):
            raise SecurityDenied("activity_owner_mismatch")
        lease=ledger.reserve(req)
        ledger.dispatch(lease,req)
    state="uncertain"
    try:
        with scope(mid,lease.execution_id,kind,route,req.seconds,args=args,local_model=args.get("model","")):
            if kind in ("local_model","delegate","review","director"):
                use_model({"id":mid},route,args["prompt"])
            result=callback()
        state="succeeded"
    finally:
        state=control().finalize(lease.execution_id,ExecutionOutcome(state,state=="succeeded",
                                   state!="succeeded",observed_calls=req.calls if state=="succeeded" else 0))
    if state!="succeeded":
        raise UncertainExecution("execution_uncertain_no_retry")
    return result


def operator_call(kind,args,callback,route=""):
    """One explicit operator effect, using the same single authority."""
    calls=int(kind in ("director","delegate","review","local_model","memory"))
    with operator_session({kind},{route} if route else (),1,calls) as session:
        return operator_leaf(session,kind,args,callback,route)

def operator_mutation(session,callback):
    if type(session) is not OperatorSession:raise SecurityDenied('operator_session_required')
    _deny_scanner(session.owner)
    with LAUNCH_GATE:
        ledger=control()
        if (is_stopped() or ledger.status()['stopped'] or ledger.activity()!=(session.owner,'operator')
                or not ledger.grant_exists(session.owner)):
            raise SecurityDenied('operator_configuration_denied')
        return callback()

def operator_configuration(callback):
    """Explicit trusted operator mutation, exclusive with execution/SHADOW."""
    with operator_session(set(),set(),1,0) as session:
        return operator_mutation(session,callback)


# NZ422 Slice A. The ONLY public scanner admission is unconditionally
# unavailable. No flag, environment, manifest, proof object or callback can
# enable it. The private fixture functions below cannot launch anything.
def scanner_admission(*args,**kwargs):
    raise SecurityDenied("HOLD_SCANNER_EGRESS_UNAVAILABLE")


class _ScannerProcessClaim:
    """One local fixture attempt, not a persistent admission or OS identity."""
    def __init__(self):
        self.spent=False
        self.owner=None
        self.token=None


@dataclass(frozen=True,slots=True)
class _ScannerFixtureRun:
    plan:_ScannerPlan
    lease:object
    wall_clock:object
    monotonic_clock:object
    _process_claim:_ScannerProcessClaim=field(default_factory=_ScannerProcessClaim,init=False,repr=False,compare=False)


@dataclass(frozen=True,slots=True)
class _ScannerFixtureTerminal:
    state:str
    cleanup_verified:bool
    operational_authority:bool=False


def _scanner_stopped(fixture):
    path=_scanner_fixture_path(fixture)
    return _STOP.is_set() or stop_signal.requested(path.parent)


@contextmanager
def _scanner_fixture_writer(fixture,clock):
    """Actual anchored writer, never initialize, migrate, select live profile."""
    from security_state import connect
    path=_scanner_fixture_path(fixture)
    with closing(connect(path,must_exist=True,timeout=0.1)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")
        try:
            ledger=SecurityControl.in_transaction(db,clock=clock)
            yield ledger
            db.commit()
        except BaseException:
            try:db.rollback()
            except Exception:pass
            raise


def _scanner_fixture_readback(run,state,cleanup=None):
    from security_state import read_transaction
    path=_scanner_fixture_path(run.plan.fixture)
    try:
        with read_transaction(path) as db:
            ledger=SecurityControl.in_transaction(db,clock=run.wall_clock)
            ledger._scanner_readback_fixture(run.plan,run.lease,state,cleanup)
    except Exception:
        raise SecurityDenied("scanner_readback_unconfirmed") from None


def _scanner_fixture_reserve(fixture,approval,manifest,*,clock=time.time,monotonic_clock=time.monotonic_ns):
    """Offline private admission of inert ledger reservation only. The clocks
    are trusted deterministic fixture inputs, NOT authority or proof ports."""
    if current() is not None:raise SecurityDenied("nested_execution")
    start=monotonic_clock()
    wall=math.floor(clock()*1000)
    plan=_ScannerPlan(fixture,approval,manifest,wall,start)
    _scanner_plan_validate(plan)
    with LAUNCH_GATE:
        if _scanner_stopped(fixture):raise SecurityDenied("emergency_stop")
        try:
            with _scanner_fixture_writer(fixture,clock) as ledger:
                if _scanner_stopped(fixture):raise SecurityDenied("emergency_stop")
                lease=ledger._scanner_admit_fixture(plan,monotonic_clock())
                if _scanner_stopped(fixture):raise SecurityDenied("emergency_stop")
        except SecurityDenied:raise
        except Exception:raise SecurityDenied("scanner_transaction_unconfirmed") from None
        run=_ScannerFixtureRun(plan,lease,clock,monotonic_clock)
        _scanner_fixture_readback(run,"reserved")
        if _scanner_stopped(fixture) or monotonic_clock()>=start+90000000000:
            raise SecurityDenied("scanner_readback_unconfirmed")
        return run


def _scanner_fixture_dispatch(run,request):
    """Consume the exact inert fixture lease. Does not expose a launch API."""
    if type(run) is not _ScannerFixtureRun or current() is not None:
        raise SecurityDenied("scanner_fixture_denied")
    fixture=run.plan.fixture
    with LAUNCH_GATE:
        if _scanner_stopped(fixture):raise SecurityDenied("emergency_stop")
        try:
            with _scanner_fixture_writer(fixture,run.wall_clock) as ledger:
                if _scanner_stopped(fixture):raise SecurityDenied("emergency_stop")
                ident=ledger._scanner_dispatch_fixture(run.plan,run.lease,request,run.monotonic_clock())
                if _scanner_stopped(fixture):raise SecurityDenied("emergency_stop")
        except SecurityDenied:raise
        except Exception:raise SecurityDenied("scanner_transaction_unconfirmed") from None
        _scanner_fixture_readback(run,"started")
        if _scanner_stopped(fixture) or run.monotonic_clock()>=run.plan.started_monotonic_ns+90000000000:
            raise SecurityDenied("scanner_readback_unconfirmed")
        return ident


def _scanner_fixture_recheck(run,request):
    """Read-only fixture check, no generic active context or callback."""
    if type(run) is not _ScannerFixtureRun or current() is not None:
        raise SecurityDenied("scanner_fixture_denied")
    from security_state import read_transaction
    fixture=run.plan.fixture
    with LAUNCH_GATE:
        if _scanner_stopped(fixture):raise SecurityDenied("emergency_stop")
        with read_transaction(_scanner_fixture_path(fixture)) as db:
            ledger=SecurityControl.in_transaction(db,clock=run.wall_clock)
            ledger._scanner_recheck_fixture(run.plan,run.lease,request,run.monotonic_clock())
        if _scanner_stopped(fixture) or run.monotonic_clock()>=run.plan.started_monotonic_ns+90000000000:
            raise SecurityDenied("scanner_readback_unconfirmed")
        return True


def _scanner_fixture_terminal(run,cleanup):
    """Typed fixture terminal transition. No outcome callback or generic
    finalize; loss of acknowledgment remains HOLD, without retry."""
    if type(run) is not _ScannerFixtureRun or current() is not None:
        raise SecurityDenied("scanner_fixture_denied")
    fixture=run.plan.fixture
    with LAUNCH_GATE:
        try:
            with _scanner_fixture_writer(fixture,run.wall_clock) as ledger:
                state,idle=ledger._scanner_terminal_fixture(run.plan,run.lease,cleanup,
                            run.monotonic_clock(),stopped=_scanner_stopped(fixture))
                if state=="succeeded" and (_scanner_stopped(fixture)
                        or run.monotonic_clock()>=run.plan.started_monotonic_ns+90000000000):
                    ledger._scanner_uncertain_before_commit(run.plan,run.lease)
                    state="uncertain"
        except SecurityDenied:raise
        except Exception:raise SecurityDenied("scanner_transaction_unconfirmed") from None
        _scanner_fixture_readback(run,state,idle)
        # A success acknowledgment racing expiry/STOP is conservatively HOLD.
        # The durable state is not rewritten or retried.
        if state=="succeeded" and (_scanner_stopped(fixture)
                or run.monotonic_clock()>=run.plan.started_monotonic_ns+90000000000):
            raise SecurityDenied("scanner_readback_unconfirmed")
        return _ScannerFixtureTerminal(state,idle)


def _scanner_fixture_process(run,request,fixture_name,*,port=None):
    """Slice B offline lifecycle only, never dispatch or finalize a scanner.

    The synthetic fixture must already have an actual accepted Slice A
    started row. That row does not authorize a native process. The only
    backend here is an explicitly supplied cooperating offline fixture
    port; no default native adapter, caller command or normal tool context.
    Retain uncertain cancellation ownership in the existing _LIVE map.
    """
    import managed_process as mp
    if (type(run) is not _ScannerFixtureRun or current() is not None
            or type(fixture_name) is not str or fixture_name not in mp._SCANNER_CATALOG
            or not isinstance(port,mp._ScannerFixturePort) or type(port) is mp._ScannerFixturePort
            or port.job is not None or port.root is not None):
        raise SecurityDenied("scanner_process_fixture_denied")
    claim=run._process_claim
    fixture=run.plan.fixture
    def stopped():return _scanner_stopped(fixture)
    with LAUNCH_GATE:
        if claim.spent:raise SecurityDenied("scanner_process_fixture_spent")
        claim.spent=True
        _scanner_fixture_recheck(run,request)
        now=run.monotonic_clock()
        wall_end=min(run.plan.approval.expires_at_ms,run.plan.started_wall_ms+90000)
        wall_remaining=wall_end-math.ceil(run.wall_clock()*1000)
        end=min(run.plan.started_monotonic_ns+mp._SCANNER_LIMIT_NS,now+wall_remaining*1_000_000)
        if stopped() or now>=end-mp._SCANNER_CLEANUP_NS:
            raise SecurityDenied("scanner_process_fixture_deadline")
        owner=mp._ScannerProcessOwner(port,mp._SCANNER_CATALOG[fixture_name],run.monotonic_clock,end)
        claim.owner=owner
    def stop_reason():
        if stopped():return "STOP"
        if math.ceil(run.wall_clock()*1000)>=wall_end:return "DEADLINE"
        return None
    token=None;reason="PREPARATION"
    try:
        # Waiting bootstrap, assigned Job and pipe readers before gate.
        owner.prepare()
        reason="REGISTRATION"
        with LAUNCH_GATE:
            token=uuid.uuid4().hex
            if token in _LIVE or any(eid==run.lease.execution_id for _,eid,_ in _LIVE.values()):
                raise SecurityDenied("scanner_process_registration")
            entry=(request.mission_id,run.lease.execution_id,owner.request_cancel)
            try:
                _LIVE[token]=entry
                if _LIVE.get(token)!=entry:raise SecurityDenied("scanner_process_registration")
                claim.token=token
            except Exception:
                # A registration write can fail after insertion. Preserve
                # exactly our own cancellation entry for cleanup/untracking.
                if _LIVE.get(token)==entry:claim.token=token
                raise
            reason="RECHECK"
            _scanner_fixture_recheck(run,request)
            if stopped():reason="STOP"
            else:
                reason=owner._reason(stop_reason) or "RELEASE"
                if reason=="RELEASE":
                    owner.release()
                    reason=stop_reason() or "RUNNING"
        # No process wait, pipe join or cleanup under the broad launch gate.
        if reason=="RUNNING":reason=owner.observe_until_idle(stop_reason)
    except Exception:
        try:
            if stopped():reason="STOP"
        except Exception:reason="RECHECK"
    try:cleanup=owner.cleanup(reason)
    except Exception:cleanup=False
    if not cleanup:
        # Cleanup itself can fail after a normal observation. If the Job
        # handle is still unambiguously held, attempt termination once;
        # never re-terminate or touch a handle after ambiguous close.
        owner._terminate_once()
    # Even a clean fixture run cannot release success after STOP, lost
    # readback or expiry. No ledger terminal write from this slice.
    if reason=="COMPLETE" and cleanup:
        try:
            with LAUNCH_GATE:
                _scanner_fixture_recheck(run,request)
                if stopped():reason="STOP"
                elif owner.clock()>=owner.deadline:reason="DEADLINE"
        except Exception:reason="STOP" if _STOP.is_set() else "READBACK"
    if cleanup:
        try:
            with LAUNCH_GATE:
                if claim.token is not None:
                    entry=_LIVE.get(claim.token)
                    if entry!=(request.mission_id,run.lease.execution_id,owner.request_cancel):
                        raise SecurityDenied("scanner_process_registration")
                    untrack(claim.token)
                    if claim.token in _LIVE:raise SecurityDenied("scanner_process_registration")
            claim.owner=None
        except Exception:reason="REGISTRATION"
    else:
        # Preparation/registration failure may leave a waiting root or Job.
        # Keep the actual owner reachable in claim even if registering failed;
        # never overwrite another entry. Best-effort retain in the same map.
        if (port.job is not None or port.root is not None) and claim.token is None:
            try:
                with LAUNCH_GATE:
                    if token is None or token in _LIVE:token=uuid.uuid4().hex
                    if token not in _LIVE:
                        _LIVE[token]=(request.mission_id,run.lease.execution_id,owner.request_cancel)
                        claim.token=token
            except Exception:pass
    try:reason=stop_reason() or reason
    except Exception:reason="READBACK"
    if reason=="COMPLETE" and owner.cancel.is_set():reason="CANCELLED"
    return owner.result(reason,cleanup)

def bind_gemini_prewire(run,eid):
    """Joined actual effect binding for selected PUBLIC fixture, no model/sink/transport."""
    from project_mission_execution import GeminiRun,_run_current,_reader,_phase_writer
    from project_mission_gemini_turn_schema import GEMINI_TURN_ROUTE,settings
    import autonomous_engine as ae
    import export_guard
    if type(run) is not GeminiRun or run.phase!='director' or eid!=run.eid:raise SecurityDenied('selected_gemini_prewire')
    _run_current(run)
    with _reader(run) as db:
        m=ae.load(db,run.mid);f=m['inflight']
        if f['security_execution']!=eid or not export_guard.permitted(run.prompt.encode()):raise SecurityDenied('selected_gemini_prewire')
        req=ExecutionRequest.create(run.mid,'director',{'prompt':run.prompt,'structured':True},
            destination=GEMINI_TURN_ROUTE,data_class='PUBLIC',calls=1,tokens=32768,seconds=f['security_seconds'])
        ledger=SecurityControl.in_transaction(db);ledger.check_running(eid,run.mid,binding=req.binding)
        if ledger.activity()!=(run.mid,'autonomous'):raise SecurityDenied('selected_scope')
    digest=hashlib.sha256(run.prompt.encode()).hexdigest()
    payload={'prompt_sha256':digest,'settings':settings(f['security_seconds'])}
    with _phase_writer(run,'gemini_effect') as db:
        SecurityControl.in_transaction(db).bind_effect(eid,run.mid,GEMINI_TURN_ROUTE,payload,identity={'prompt_sha256':digest})

def record_gemini_prewire_quota(run,eid):
    """Only the verified selected opaque reference is bound; no legacy receipt conversion."""
    from project_mission_execution import GeminiRun,_phase_writer,_quota_anchor_fence,_check_quota_scope
    from scoped_cloud_budget import VerifiedReservation,verify_reservation,reference_matches
    if (type(run) is not GeminiRun or run.phase!='effect' or eid!=run.eid or
            type(run.witness) is not VerifiedReservation or run.witness.execution_id!=eid):
        raise SecurityDenied('selected_gemini_prewire')
    if not reference_matches(run.witness):raise SecurityDenied('selected_quota_reference')
    binding,_=_check_quota_scope(run)
    if verify_reservation(binding,eid,run.witness.row_id)!=run.witness:raise SecurityDenied('selected_quota_reference')
    _quota_anchor_fence(run)
    with _phase_writer(run,'gemini_quota') as db:
        SecurityControl.in_transaction(db).record_quota(eid,run.mid,run.witness.reference)

def selected_gemini_sink(prompt,model,mission,settings):
    """Verify the already bound effect; no duplicate bind or reservation."""
    from project_mission_execution import _full_gemini,_reader
    from project_mission_gemini_turn_schema import GEMINI_TURN_ROUTE,settings as expected
    with LAUNCH_GATE:
        active=recheck();run=active._selected_run
        if (not _full_gemini(run) or run.phase!='quota_bound' or active.effect_used or not active.model_used
                or active.route!=GEMINI_TURN_ROUTE or 'gemini:'+model!=active.route or mission!=run.mid
                or prompt!=run.prompt or settings!=expected(active.seconds)
                or active.prompt_digest!=hashlib.sha256(prompt.encode()).hexdigest()):
            raise SecurityDenied('selected_prebound_effect')
        payload={'prompt_sha256':active.prompt_digest,'settings':settings}
        with _reader(run) as db:
            SecurityControl.in_transaction(db).verify_effect(active.execution_id,payload)
        active.effect_payload=json.loads(json.dumps(payload,allow_nan=False));active.effect_used=True
        return active
