"""Authenticated GET projection of an independently approved same-pin history."""
from dataclasses import dataclass,field
import secrets
import weakref
import project_pump_input as api
import project_pump_input_ready as ready
import project_pump_ready_run as lane
import project_pump_ready_history as history
import project_mission_handoff as hand
import project_mission_pump_http as shared
import execution_authority as authority

ATTR,READ_ATTR=shared.ATTR,shared.READ_ATTR
HOLD,INVALID,MISSING,MIME=shared.HOLD,shared.INVALID,shared.MISSING,shared.MIME
_BOUND=weakref.WeakKeyDictionary() # protected by api._LOCK; never a grant

@dataclass(frozen=True,slots=True)
class Binding:
    server:object=field(repr=False)
    owner:history.HistoryOwner=field(repr=False)
    permit:history.HistoryPermit=field(repr=False)
    pin:object=field(repr=False)

def markers_locked(old):
    """Metadata only, called under the original registry lock.
    An unbound terminal may have neither marker; observed loss is sticky
    through the original retired observer, even on unrelated routes.
    """
    s=old.permit.bridge.slot.approval.server
    b=_BOUND.get(s)
    present=hasattr(s,ATTR) or hasattr(s,READ_ATTR)
    if b is None:return not present
    if type(b) is not Binding or type(b.permit) is not history.HistoryPermit:return False
    t=b.permit.terminal
    if type(t) is not history.TerminalPublication:return False
    ctx=t.context
    return (type(b) is Binding and b.server is s and b.pin is old.pin
            and history._TERMINALS.get(old.pin) is t
            and lane._PREFLIGHT.get(old.pin) is ctx
            and t.envelope.proof.context is old and ctx.phase=='PAUSED_NO_FURTHER_DISPATCH'
            and getattr(s,ATTR,None) is b and getattr(s,READ_ATTR,None) is b.permit)

def registered_locked(old,owner,p):
    s=old.permit.bridge.slot.approval.server
    b=_BOUND.get(s)
    return (markers_locked(old) and (b is None or
            (b.owner is owner and b.permit is p)))

def _ids(p):
    q=p.terminal.envelope.proof.claim
    return q.project_id,q.conversation_id,q.mission_id

def _bind_fixture(server,owner,p):
    # Trusted injection only. Shape before any independent callback.
    if type(p) is not history.HistoryPermit or type(p.terminal) is not history.TerminalPublication:api._deny()
    t=p.terminal;old=t.envelope.proof.context;ctx=t.context;pin=ctx.pin
    if old.permit.bridge.slot.approval.server is not server:api._deny()
    history._shape(owner,p,*_ids(p))
    def available():
        a=history._APPROVED.get(pin)
        return (server not in _BOUND and not hasattr(server,ATTR) and not hasattr(server,READ_ATTR)
                and (a is None or (a[0] is owner and a[1] is p))
                and pin not in history._ACTIVE and not lane._READS.get(pin)
                and not ctx.observing and ready._registered_locked(old))
    with api._LOCK:
        if not available():api._deny()
    history._structural(t,registered=True)
    if not ready._paired(old.permit.bridge.slot):api._deny()
    with lane.callback_guard(pin):
        if owner.approved_history() is not p:api._deny()
        seen=owner.observe_history()
        if (owner.approved_history() is not p or not ready._paired(old.permit.bridge.slot)
                or type(seen) is not history.HistoryPermit
                or seen is p or seen!=p or seen.terminal is not t or seen.original is not p.original):api._deny()
    history._shape(owner,p,*_ids(p))
    history._structural(t,registered=True)
    b=Binding(server,owner,p,pin)
    with api._LOCK:
        if not available() or authority._STOP.is_set():api._deny()
        _BOUND[server]=b
        setattr(server,ATTR,b);setattr(server,READ_ATTR,p)
    return b

@dataclass(frozen=True,slots=True)
class Capture:
    binding:Binding
    artifact:str|None
    token:str=field(repr=False)

    @property
    def permit(self):return self.binding.permit.original

def isolated(server):return hand.pump_input_isolated(server)

def pinned(c):
    try:
        if type(c) is not Capture or type(c.binding) is not Binding:return False
        b=c.binding;p=b.permit;old=p.terminal.envelope.proof.context
        with api._LOCK:
            if _BOUND.get(b.server) is not b or not ready._registered_locked(old):return False
        return (not authority._STOP.is_set() and not b.pin._failed
                and not getattr(p.original.original.session,'closing',True)
                and c.token==p.original.original.session.token
                and api._expiry(p.original.expires_ns)
                and (c.artifact is None or type(c.artifact) is str and c.artifact in MIME))
    except Exception:return False

def capture(route,server,token):
    if not shared.is_route(route):return 400,INVALID,None
    with api._LOCK:b=_BOUND.get(server)
    if type(b) is not Binding or b.server is not server:return 403,HOLD,None
    # Foreign composite before owner, root, source or SQL.
    if (route.parts[2],route.parts[4],route.parts[6])!=_ids(b.permit):return 404,MISSING,None
    if type(token) is not str or not token.isascii() or not token or not secrets.compare_digest(token,b.permit.original.original.session.token):
        return 403,HOLD,None
    c=Capture(b,route.parts[9] if len(route.parts)==10 else None,token)
    return (200,b'',c) if pinned(c) else (403,HOLD,None)

def _proof(c,current):
    if not pinned(c) or current() is not True:api._deny()
    b=c.binding
    # One complete historical verification returns both proof and bytes.
    result=history._verified(b.owner,b.permit,*_ids(b.permit),c.artifact)
    if result is None:api._deny()
    proof,raw=result
    encoded=shared.encoded(proof,c)
    if c.artifact is None:
        if raw is not None:api._deny()
        raw=encoded
    elif not shared._exact(c,c.artifact,raw):api._deny()
    if not pinned(c) or current() is not True:api._deny()
    return proof,raw

def execute(c,current):
    try:
        proof,raw=_proof(c,current)
        return 200,raw,proof
    except Exception:return 503,HOLD,None

def _export(c,data,current):
    import export_guard
    if not pinned(c) or current() is not True:return False
    name=c.artifact
    if name is not None and not shared._exact(c,name,data):return False
    extra=shared._secrets(c)
    with lane.callback_guard(c.binding.pin):
        if export_guard.checked_bytes(data)!=data or not export_guard.permitted(data,extra=extra):return False
        if name is not None:
            if not export_guard.permitted(name.encode('ascii'),extra=extra):return False
            if name!='curve.svg' and not export_guard.downloadable(name,data,extra=extra):return False
    return pinned(c) and current() is True

def downloadable(c,name,raw,current):
    try:return (type(c) is Capture and name in MIME and c.artifact==name and _export(c,raw,current))
    except Exception:return False

def release(c,data,proof,current):
    try:
        if not _export(c,data,current):return False
        now,raw=_proof(c,current)
        return now==proof and raw==data and pinned(c) and current() is True
    except Exception:return False
