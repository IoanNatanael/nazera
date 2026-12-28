"""Private canonical fixture bridge, never issues consent or starts a mission."""
from dataclasses import asdict, dataclass
import json
import threading
import weakref

import project_mission_handoff as hand
import project_mission_handoff_schema as mh
import project_goal_preflight as goal
import security_state as host
from project_read_only_http import _FixtureReadBinding
from http_routes import Route, parse

MAX_BODY_BYTES=256
MAX_RESPONSE_BYTES=4096
READ_ATTR='_project_mission_handoff_read_permit'
# Denial-only, one HTTP invocation per exact registered fresh pin (even if
# prepare returns HOLD before consuming). Durable claim and independent
# Owner.consume_handoff remain the real host/consent guards.
_ATTEMPTED=weakref.WeakSet()
_ATTEMPT_LOCK=threading.Lock()

HOLD=b'{"error":"HOLD_DENIED"}'
UNCERTAIN=b'{"error":"HOLD_DENIED","outcome":"UNCERTAIN"}'
INVALID=b'{"error":"INVALID"}'
MISSING=b'{"error":"NOT_FOUND"}'

def _unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError('duplicate')
        out[k]=v
    return out

def _constant(_):
    raise ValueError('constant')

def _handle(raw):
    if type(raw) is not bytes or not 1<=len(raw)<=MAX_BODY_BYTES:raise ValueError('body')
    obj=json.loads(raw.decode('utf-8','strict'),object_pairs_hook=_unique,parse_constant=_constant)
    if type(obj) is not dict or set(obj)!={'consent_handle'} or not mh.hexvalue(obj['consent_handle'],32):
        raise ValueError('body')
    return obj['consent_handle']

@dataclass(frozen=True,slots=True)
class Capture:
    server: object
    binding: hand.Binding
    approval: hand.Approval | None
    permit: hand.ReadPermit
    goal_binding: goal.GoalBinding
    selected: goal.GoalSelection
    claim: mh.Claim
    pin: host.FixturePin
    write: bool

def _route(route,write):
    if type(route) is not Route or type(write) is not bool or not route.private:
        return False
    try:
        return (route==parse('POST' if write else 'GET',route.path)
                and len(route.parts)==(6 if write else 7)
                and route.parts[:2]==('api','projects') and route.parts[3]=='conversations'
                and route.parts[5]=='mission-preparation')
    except (ValueError,TypeError):
        return False

def capture(route,server,write,raw=None):
    """No owner calls, selected content, filesystem or DB until pair/mid
    comparison against already injected immutable pointers. READ_ATTR is a
    reference only: hand._read_permit verifies actual independent issuance.
    """
    if not _route(route,write):return 400,INVALID,None
    handle=None
    if write:
        try:handle=_handle(raw)
        except (ValueError,TypeError,UnicodeError,RecursionError):return 400,INVALID,None
    b=getattr(server,hand._ATTR,None)
    if type(b) is not hand.Binding or type(b.goal) is not goal.GoalBinding:
        return 403,HOLD,None
    ga=b.goal.approval
    if type(ga) is not goal.GoalApproval or type(ga.selection) is not goal.GoalSelection or ga.server is not server:
        return 403,HOLD,None
    s=ga.selection
    if (route.parts[2],route.parts[4])!=(s.project_id,s.conversation_id):
        return 404,MISSING,None
    a=b.approval
    if write and (type(a) is not hand.Approval or a.goal is not b.goal or a.approval_id!=handle):
        return 403,HOLD,None
    p=getattr(server,READ_ATTR,None)
    if type(p) is not hand.ReadPermit or p.goal is not b.goal or type(p.claim) is not mh.Claim:
        return 403,HOLD,None
    c=p.claim
    if not write and route.parts[6]!=c.mission_id:return 404,MISSING,None
    if (c.project_id,c.conversation_id,c.saved_revision,c.draft_sha256,c.owner_generation)!=(
            s.project_id,s.conversation_id,s.revision,s.draft_sha256,ga.generation):
        return 403,HOLD,None
    if write and (c.mission_id!=a.mission_id or c.approval_id!=a.approval_id):
        return 403,HOLD,None
    if type(ga.read) is not _FixtureReadBinding:return 403,HOLD,None
    pin=ga.read.pin
    if type(pin) is not host.FixturePin or pin.metadata_policy!=host.PROJECT_MISSION_HANDOFF_V1:
        return 403,HOLD,None
    return 200,b'',Capture(server,b,a,p,b.goal,s,c,pin,write)

def pinned(c):
    try:
        b=c.binding
        ga=b.goal.approval
        return (type(c) is Capture and getattr(c.server,hand._ATTR,None) is b
                and getattr(c.server,READ_ATTR,None) is c.permit
                and b.goal is c.goal_binding and ga.selection is c.selected
                and b.approval is c.approval and c.permit.claim is c.claim
                and ga.read.pin is c.pin and ga.server is c.server
                and getattr(c.server,'_project_read_only_fixture',None) is ga.read
                and getattr(c.server,'_project_draft_fixture',None) is ga.draft
                and not hasattr(c.server,'_adaptive_budget_preview_fixture'))
    except Exception:return False

def _check(c,current):
    if not pinned(c) or current() is not True:raise ValueError('fence')
    if c.write:
        store=hand._approval(c.binding,c.approval)
        # Exact independently prepared claim, not derived as an approval by
        # this endpoint. Read permit must already be approved before mutation.
        if hand._read_permit(c.binding,c.permit,c.claim.mission_id) is not store:
            raise ValueError('permit')
        if hand._claim(c.binding,c.approval,store)!=c.claim:raise ValueError('claim')
    else:
        hand._read_permit(c.binding,c.permit,c.claim.mission_id)
    if not pinned(c) or current() is not True:raise ValueError('fence')

def encoded(receipt,c):
    # Strict exact types and canonical shape; dataclass equality alone would
    # permit bool/int substitutions in Python.
    if (type(receipt) is not hand.Receipt or type(receipt.used) is not hand.Used
            or type(receipt.status) is not str or receipt.status!='READY'
            or type(receipt.execution) is not str or receipt.execution!='HOLD_NOT_STARTED'
            or receipt.operational_authority is not False
            or type(receipt.mode) is not str or receipt.mode!='demo'
            or type(receipt.saved_revision) is not int or receipt.saved_revision!=c.claim.saved_revision
            or not all(type(v) is str for v in (receipt.mission_id,receipt.project_id,receipt.conversation_id))
            or (receipt.mission_id,receipt.project_id,receipt.conversation_id)!=(
                c.claim.mission_id,c.claim.project_id,c.claim.conversation_id)
            or any(type(v) is not int or v!=0 for v in (receipt.used.steps,receipt.used.local,receipt.used.cloud,receipt.used.tool))):
        raise ValueError('receipt')
    raw=json.dumps(asdict(receipt),ensure_ascii=True,allow_nan=False,separators=(',',':')).encode('ascii')
    if len(raw)>MAX_RESPONSE_BYTES:raise ValueError('size')
    return raw

def execute(c,current):
    """Returns status, bytes, possible-effect; exactly one prepare invocation."""
    try:
        if c.write:
            with _ATTEMPT_LOCK:
                if c.pin in _ATTEMPTED or c.binding.owner._spent:return 503,UNCERTAIN,True
        _check(c,current)
    except Exception:
        if c.write:
            with _ATTEMPT_LOCK:
                if c.pin in _ATTEMPTED:return 503,UNCERTAIN,True
        return 503,HOLD,False
    if c.write:
        # Atomic denial-only claim; never reset even on HOLD or lost wire.
        with _ATTEMPT_LOCK:
            if c.pin in _ATTEMPTED or c.binding.owner._spent:return 503,UNCERTAIN,True
            if not pinned(c) or current() is not True:return 503,HOLD,False
            _ATTEMPTED.add(c.pin)
        try:
            result=hand.prepare_ready(c.binding,c.approval)
            raw=encoded(result,c)
            if not pinned(c) or current() is not True:raise ValueError('fence')
            return 200,raw,True
        except Exception:
            return 503,UNCERTAIN,True
    try:
        result=hand.read_ready(c.binding,c.permit,c.claim.mission_id)
        raw=encoded(result,c)
        if not pinned(c) or current() is not True:raise ValueError('fence')
        return 200,raw,False
    except Exception:return 503,HOLD,False

def release(c,expected,current):
    """Only invoked after successful export of positive bytes; never writes."""
    try:
        if not pinned(c) or current() is not True:return False
        result=(hand.verify_current_ready(c.binding,c.approval,c.permit,c.claim.mission_id)
                if c.write else hand.read_ready(c.binding,c.permit,c.claim.mission_id))
        return encoded(result,c)==expected and pinned(c) and current() is True
    except Exception:return False
