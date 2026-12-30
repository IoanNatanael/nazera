"""Private, explicitly enrolled import transport for a single synthetic P slot."""
from contextlib import contextmanager
from dataclasses import dataclass, field, asdict
import hashlib
import json
import sys
import threading
import weakref
import os

from http_routes import Route, parse, file_tree_revision
import project_file_import_fixture as imp
import project_file_import_reconciliation as rec
import project_file_tree_fixture as tree
import project_file_text_preview_fixture as text
import project_memory_scope as pm

ATTR="_project_file_import_fixture"
HOLD=b'{"error":"HOLD_DENIED"}'
INVALID=b'{"error":"INVALID"}'
MISSING=b'{"error":"NOT_FOUND"}'
UNCERTAIN=b'{"error":"HOLD_DENIED","outcome":"UNCERTAIN"}'
CONFIRM=b'{"confirm":true}'
_LOCK=threading.Lock()
_BOUND=weakref.WeakKeyDictionary()
_BLOCKED=weakref.WeakSet()
_need=imp._need


@dataclass(frozen=True, slots=True, weakref_slot=True)
class Binding:
    server: object=field(repr=False)
    read: object=field(repr=False)
    token: str=field(repr=False)
    owner: imp.ImportFixtureOwner=field(repr=False)
    slot: imp.ImportSlot=field(repr=False)
    lane: imp._Lane=field(repr=False)


@dataclass
class _State:
    ref: object
    phase: str="FRESH"
    consent: tuple|None=None
    reconciliation: tuple|None=None
    active: object|None=None
    preview: imp._PreviewWitness|None=None
    entered: bool=False
    executing: bool=False


@dataclass(frozen=True, slots=True)
class _Ticket:
    binding: Binding
    handler: object=field(repr=False)
    header_items: tuple=field(repr=False)
    route: Route
    stage: str
    thread: int
    consent: tuple|None=field(repr=False)
    reconciliation: tuple|None=field(repr=False)


def _mixed(b):
    # Existing detached restrictions, including sticky tree/text registries,
    # are not waived by this transport.
    try:
        imp._detached(b.slot.directory_approval)
        return tree.hand.isolated_server(b.server) or any(
            hasattr(b.server,k) for k in tree._MARKERS)
    except Exception:return True


def _registered(server):
    if server is None:return None,None
    with _LOCK:
        state=_BOUND.get(server)
        if server in _BLOCKED:return None,None
        if state is None:
            if hasattr(server,ATTR):_BLOCKED.add(server)
            return None,None
        b=state.ref()
        if (type(b) is not Binding or b.server is not server
                or getattr(server,ATTR,None) is not b
                or getattr(server,"_project_read_only_fixture",None) is not b.read):
            _BLOCKED.add(server);return None,None
    app=sys.modules.get("app")
    # Actual session replacement is sticky; a wrong request header does not
    # itself quarantine an independently current, correctly paired binding.
    if (_mixed(b) or app is None or app._session_token!=b.token
            or app._closing or getattr(server,"_closing",False)):
        with _LOCK:_BLOCKED.add(server)
        return None,None
    return b,state


def observed(server):
    # Called even on non-import requests, including pairing and rendering.
    if server is None:return False
    try:
        _registered(server)
        with _LOCK:return server in _BOUND or server in _BLOCKED or hasattr(server,ATTR)
    except TypeError:return hasattr(server,ATTR)


def _original(b):
    s=b.slot;d=s.directory_approval
    imp._shape(b.owner,s,*imp._scope_args(s))
    _need(d.server is b.server and d.read is b.read)
    with imp._LOCK:
        _need(imp._BOUND.get(d.read.pin) is b.lane and b.lane.owner is b.owner
              and b.lane.slot is s)


def _app_current(b,h=None):
    a=sys.modules.get("app")
    if a is None:return False
    if (a.OFFLINE_DEMO or a._closing or getattr(b.server,"_closing",False)
            or not a._valid_token(b.token) or a.authority._STOP.is_set()):return False
    if h is None:return True
    return (type(h) is a.Handler and h.server is b.server
            and a._header_token(h.headers)==b.token)


def _bind_fixture(server,token,owner,slot):
    """Trusted in-process injection of an already enrolled, untouched A1."""
    d=slot.directory_approval
    _need(d.server is server and type(token) is str and token.isascii() and 1<=len(token)<=128)
    with imp._LOCK:
        lane=imp._BOUND.get(d.read.pin)
        _need(type(lane) is imp._Lane and lane.active is None and not lane.spent
              and not lane.taint and lane.preview is None and lane.witness is None)
    b=Binding(server,d.read,token,owner,slot,lane)
    _original(b);tree._ordinary(d);tree._anchor(d)
    _need(not _mixed(b) and _app_current(b))
    with _LOCK:
        _need(server not in _BOUND and server not in _BLOCKED and not hasattr(server,ATTR))
        _BOUND[server]=_State(weakref.ref(b));setattr(server,ATTR,b)
    return b


def _authorize_confirm(b,issuer,approval):
    """Trusted issuance after actual successful preview; never from a request."""
    actual,state=_registered(b.server);_need(actual is b and _app_current(b))
    _original(b)
    imp._approval_shape(issuer,approval,b.lane)
    _need(issuer.approved_import() is approval)
    with imp._LOCK:
        _need(b.lane.active is None and not b.lane.spent and not b.lane.taint
              and b.lane.preview is approval.preview)
    actual,again=_registered(b.server);_need(actual is b and again is state and _app_current(b))
    with _LOCK:
        _need(state.active is None and state.phase=="PREVIEW_OK"
              and state.preview is approval.preview and state.consent is None)
        state.consent=(issuer,approval);state.phase="CONFIRM_READY"


def _authorize_reconciliation(b,owner,permit):
    """Trusted injection only after retained terminal A1; no automatic A2."""
    actual,state=_registered(b.server);_need(actual is b and _app_current(b))
    _original(b)
    _need(permit.slot is b.slot and permit.lane is b.lane and permit.import_owner is b.owner)
    rec._shape(owner,permit,imp._scope_args(b.slot))
    with rec._LOCK:
        entry=rec._BOUND.get(b.slot.directory_approval.read.pin)
        _need(type(entry) is rec._Reservation and entry.owner is owner
              and entry.permit is permit and not entry.spent and entry.active is None)
    actual,again=_registered(b.server);_need(actual is b and again is state and _app_current(b))
    with _LOCK:
        _need(state.active is None and state.phase=="TERMINAL" and state.reconciliation is None)
        state.reconciliation=(owner,permit);state.phase="READ_READY"


def is_route(route,write=False):
    return (type(route) is Route and route.private and len(route.parts)==9
            and route.parts[:2]==("api","projects") and route.parts[3]=="conversations"
            and route.parts[5]=="file-import"
            and route.parts[8] in (("confirm",) if write else ("preview","reconcile")))


def _ticket_current(t):
    # Callback-free: exact registered ticket, captured Handler, actual paired
    # token/headers, stage, thread, original slot and sticky marker classification.
    b=t.binding
    actual,state=_registered(b.server)
    if actual is not b or not _app_current(b,t.handler):return False
    if (threading.get_ident()!=t.thread or t.handler.route is not t.route
            or tuple(t.handler.headers.items())!=t.header_items):return False
    with _LOCK:
        return (state.active is t and state.consent is t.consent
                and state.reconciliation is t.reconciliation
                and state.phase=={"preview":"PREVIEW_ATTEMPTED","confirm":"CONFIRM_ATTEMPTED",
                                  "reconcile":"READ_ATTEMPTED"}[t.stage])


def _transport_current(slot,t,stage,owner,issuer=None,approval=None):
    """Only the live exact Handler ticket, not a supplied callback/boolean.
    A detached call on an observed import HTTP server is permanently denied.
    """
    s=slot.directory_approval.server
    if t is None:return not observed(s)
    if (type(t) is not _Ticket or t.binding.slot is not slot or t.stage!=stage
            or not _ticket_current(t)):return False
    if stage=="reconcile":
        return t.reconciliation is not None and t.reconciliation[0] is owner and t.reconciliation[1] is approval
    if t.binding.owner is not owner:return False
    if stage=="confirm":
        return t.consent is not None and t.consent[0] is issuer and t.consent[1] is approval
    return True


def _enter_core(slot,t,stage,owner,issuer=None,approval=None):
    if not _transport_current(slot,t,stage,owner,issuer,approval):return False
    if t is None:return True
    with _LOCK:
        state=_BOUND.get(t.binding.server)
        if state is None or state.active is not t or not state.executing or state.entered:return False
        state.entered=True
        return True


def capture(route,handler,token,write):
    try:
        if not is_route(route,write) or route!=parse("POST" if write else "GET",route.path):
            return 400,INVALID,None
        b,state=_registered(handler.server)
        if b is None:return 403,HOLD,None
        s=b.slot;d=s.directory_approval
        if (route.parts[2],route.parts[4],file_tree_revision(route.parts[6]),route.parts[7])!=(
                d.project_id,d.conversation_id,d.revision,s.slot_id):
            return 404,MISSING,None
        _original(b)
        if token!=b.token or not _app_current(b,handler):return 503,HOLD,None
        stage=route.parts[8]
        with _LOCK:
            expected={"preview":"FRESH","confirm":"CONFIRM_READY","reconcile":"READ_READY"}[stage]
            if state.active is not None or state.phase!=expected:return 403,HOLD,None
            t=_Ticket(b,handler,tuple(handler.headers.items()),route,stage,threading.get_ident(),
                      state.consent,state.reconciliation)
            # One request attempt even if its response or final fence is lost.
            state.phase={"preview":"PREVIEW_ATTEMPTED","confirm":"CONFIRM_ATTEMPTED",
                         "reconcile":"READ_ATTEMPTED"}[stage]
            state.active=t;state.entered=False;state.executing=False
        return 200,None,t
    except Exception:return 403,HOLD,None


def _observations(t):
    """Fresh owner/permit checks for wire release; no grant or leaf read."""
    b=t.binding;s=b.slot;d=s.directory_approval;o=b.owner;do=s.directory_owner
    _need(_ticket_current(t));_original(b);tree._ordinary(d);tree._anchor(d)
    _need(o.approved_slot() is s and do.approved_tree() is d)
    f=o.observe_slot();g=do.observe_tree()
    _need(type(f) is imp.ImportSlot and f is not s and f==s
          and all(getattr(f,k) is getattr(s,k) for k in ("directory_owner","directory_approval","intake","stage","custody"))
          and type(g) is tree.FileTreeApproval and g is not d and g==d
          and all(getattr(g,k) is getattr(d,k) for k in ("server","read","lease","verifier","exclusions","stop_latch")))
    store=tree._checked_store(d.read);_need(store is d.read.store and store._lease is d.lease)
    boundary=o.export_boundary()
    _need(do.export_boundary() is boundary and pm._boundary_bound(boundary))
    consent_seen=None;read_seen=None
    if t.stage=="confirm":
        issuer,a=t.consent
        imp._approval_shape(issuer,a,b.lane)
        obs=issuer.observe_import()
        _need(issuer.approved_import() is a and type(obs) is imp.ImportApproval and obs is not a
              and obs==a and obs.slot is s and obs.preview is a.preview)
        imp._approval_shape(issuer,obs,b.lane);consent_seen=obs
    if t.stage=="reconcile":
        owner,p=t.reconciliation
        rec._shape(owner,p,imp._scope_args(s))
        obs=owner.observe_read()
        _need(owner.approved_read() is p and type(obs) is rec.ReconciliationPermit and obs is not p
              and obs==p and all(getattr(obs,k) is getattr(p,k) for k in
                                 ("lane","slot","import_owner","preview","witness"))
              and owner.export_boundary() is boundary)
        read_seen=obs
    _need(o.approved_slot() is s and do.approved_tree() is d)
    if t.stage=="confirm":_need(issuer.approved_import() is a)
    if t.stage=="reconcile":_need(owner.approved_read() is p)
    _need(_ticket_current(t))
    return store,boundary,(f,g,consent_seen,read_seen)


def _encode(result,t):
    s=t.binding.slot
    if t.stage=="preview":
        _need(type(result) is imp.ImportPreview and type(result.name) is str and type(result.size) is int
              and type(result.relative_dir) is str and result.collision is False
              and type(result.status) is str and result.operational_authority is False
              and result==imp.ImportPreview(s.intake.name,s.intake.leaf.size,s.directory_approval.relative_dir))
    elif t.stage=="confirm":
        _need(type(result) is imp.ImportVerified and type(result.name) is str and type(result.size) is int
              and type(result.status) is str and result.operational_authority is False
              and result==imp.ImportVerified(s.intake.name,s.intake.leaf.size))
    else:
        _need(type(result) is rec.ReconciliationObservation and type(result.status) is str and result.status in (
            "OBSERVED_VERIFIED_PUBLICATION","OBSERVED_PARTIAL_PUBLICATION","OBSERVED_NO_OWN_PUBLICATION")
            and result.operational_authority is False)
    raw=json.dumps(asdict(result),ensure_ascii=True,separators=(",",":"),allow_nan=False).encode("ascii")
    _need(0<len(raw)<=2048)
    return raw


def _physical(t,pins,witness):
    b=t.binding;s=b.slot
    if t.stage=="preview":
        _need(pins.initial()==witness.inventory and pins.signature()==witness.chain)
    elif t.stage=="reconcile":
        _,p=t.reconciliation
        rec._physical(p,pins,rec._plan(p))
    else:
        # Exact completed witness and original inventory; only the two
        # deliberately changed directory metadata bands may differ.
        w=witness;v=w.approval.preview
        _need(w.phase=="IMPORTED_VERIFIED" and w.slot is s and w.publication_attempted
              and w.cleanup_attempted and type(w.destination) is text.LeafFingerprint
              and w.destination.nlink==1 and w.stage_identity==(w.destination.dev,w.destination.ino,w.destination.uid))
        actual=pins.signature();_need(len(actual)==len(v.chain))
        for (old_path,old),(path,fp) in zip(v.chain,actual):
            _need(path==old_path and (fp[:3]==old[:3] if path in
                        (str(pins.stage.path),str(pins.dest.path)) else fp==old))
        src,stage,dest=v.inventory;_need(stage==())
        st=os.stat(s.intake.name,dir_fd=pins.dest.fd,follow_symlinks=False)
        _need(text._fingerprint(st)==w.destination)
        _need(text._fingerprint(os.stat(s.intake.name,dir_fd=pins.source.fd,follow_symlinks=False))==s.intake.leaf
              and imp._inventory(pins.source.fd)==src and imp._inventory(pins.stage.fd)==()
              and imp._inventory(pins.dest.fd)==imp._plus(dest,imp._entry(s.intake.name,st)))
        pins.check()


def _release(t,result,raw,witness):
    b=t.binding;s=b.slot;d=s.directory_approval;l=b.lane
    _need(_ticket_current(t) and _encode(result,t)==raw)
    # Additional read-only checked selection after actual HTTP export. No
    # content reopening, no rerun, no new witness or consent.
    store,boundary,first=_observations(t)
    tree._checked_selection(d,store)
    again,guard,second=_observations(t)
    _need(again is store and guard is boundary
          and all(a is not z for a,z in zip(first,second) if a is not None))
    with imp._LOCK:
        _need(l.active is None and (l.preview is witness and not l.spent and not l.taint if t.stage=="preview"
                                    else l.witness is witness and l.spent))
        if t.stage=="confirm":_need(not l.taint and witness.approval is t.consent[1])
    with imp._pins(s) as pins:_physical(t,pins,witness)
    # Last fence is callback-free after positive checked descriptor close.
    _need(_ticket_current(t));_original(b);tree._ordinary(d);tree._anchor(d)
    tree.host._require_policy_owner(d.lease.db,d.read.pin)
    anchor=tree.host._anchor_bytes(d.lease.db)
    _need(str(d.lease.db)==d.pin_identity.database and pm._boundary_bound(boundary)
          and hashlib.sha256(anchor).hexdigest()==d.anchor_sha256
          and tree.host._decode_anchor(anchor)==d.pair)
    with imp._LOCK:
        _need(l.active is None and (l.preview is witness and not l.spent and not l.taint if t.stage=="preview"
                                    else l.witness is witness and l.spent))
        if t.stage=="confirm":_need(not l.taint and witness.approval is t.consent[1])
    if t.stage=="confirm":imp._approval_shape(*t.consent,l)
    if t.stage=="reconcile":
        rec._shape(*t.reconciliation,imp._scope_args(s))
        with rec._LOCK:
            entry=rec._BOUND.get(d.read.pin)
            _need(type(entry) is rec._Reservation and entry.owner is t.reconciliation[0]
                  and entry.permit is t.reconciliation[1] and entry.spent and entry.active is None)
    return _ticket_current(t)


@contextmanager
def execute(t):
    """Keep admission live through actual Handler export and one wire attempt."""
    b=t.binding;l=b.lane;s=b.slot;stage=t.stage
    called=False;released=False;completed=False
    with _LOCK:
        state=_BOUND.get(b.server)
        admitted=(state is not None and state.active is t and not state.executing)
        if admitted:state.executing=True
    if not admitted:
        yield 403,HOLD,None,False
        return
    try:
        try:
            _need(_ticket_current(t))
            args=imp._scope_args(s)
            if stage=="preview":
                called=True;result=imp.preview_import(b.owner,s,*args,_transport=t)
                witness=l.preview
            elif stage=="confirm":
                called=True;result=imp.commit_import(b.owner,s,*t.consent,*args,_transport=t)
                witness=l.witness
            else:
                called=True;result=rec.reconcile(*t.reconciliation,*args,_transport=t)
                witness=l.witness
            collision=(stage=="preview" and type(result) is imp.ImportHold and result.status=="HOLD_COLLISION")
            raw=None if collision else _encode(result,t)
            _need(_ticket_current(t))
        except Exception:
            if stage=="confirm" and called:
                # The core's retained outcome is never rewritten by transport.
                # A nonpositive response cannot authorize repeat.
                yield 503,UNCERTAIN,None,True
            else:yield 503,HOLD,None,False
            return
        if collision:
            yield 409,b'{"status":"HOLD_COLLISION","operational_authority":false}',None,False
            return
        used=False
        def fence():
            nonlocal used,released
            if used:return False
            used=True
            try:released=_release(t,result,raw,witness) is True
            except Exception:released=False
            return released
        yield 200,raw,fence,stage=="confirm"
        completed=True
    finally:
        # No retry even on a failed wire or export, no rollback of A1/A2.
        with _LOCK:
            state=_BOUND.get(b.server)
            if state is not None and state.active is t:
                state.active=None
                if stage=="preview" and released and completed:
                    state.phase="PREVIEW_OK";state.preview=witness
                elif stage=="confirm":state.phase="TERMINAL"
