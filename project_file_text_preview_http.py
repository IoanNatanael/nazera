"""One private, separately approved synthetic text preview over the P tree binding."""
from contextlib import contextmanager, ExitStack
from dataclasses import dataclass, field, asdict
import hashlib
import json
import threading
import weakref

from http_routes import Route, parse, file_tree_tokens, file_tree_revision
import project_file_tree_http as tree_http
import project_file_text_preview_fixture as preview
import execution_authority as authority

ATTR="_project_file_text_preview_fixture"
HOLD=tree_http.HOLD
INVALID=tree_http.INVALID
MISSING=tree_http.MISSING
MAX_WIRE=256*1024
_LOCK=threading.Lock()
_BOUND=weakref.WeakKeyDictionary()
_BLOCKED=weakref.WeakSet()
_ACTIVE=weakref.WeakKeyDictionary()
_need=tree_http._need


@dataclass(frozen=True, slots=True)
class Slot:
    owner: preview.FileTextOwner
    approval: preview.FileTextApproval


@dataclass(frozen=True, slots=True, weakref_slot=True)
class Binding:
    tree_binding: tree_http.Binding = field(repr=False)
    slots: tuple[Slot,...] = field(repr=False)


@dataclass(frozen=True, slots=True)
class _Capture:
    binding: Binding
    slot: Slot
    slots: tuple[Slot,...] = field(repr=False)
    directory: tree_http.Slot = field(repr=False)
    owner: preview.FileTextOwner = field(repr=False)
    approval: preview.FileTextApproval = field(repr=False)
    token: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class _Scope:
    capture: _Capture
    current: object = field(repr=False)


def _directory(b,s):
    a=s.approval
    return next((d for d in b.tree_binding.slots if d.owner is a.directory_owner
                 and d.approval is a.directory_approval),None)


def _shape(b):
    _need(type(b) is Binding and type(b.tree_binding) is tree_http.Binding
          and type(b.slots) is tuple and 1<=len(b.slots)<=3)
    tree_http._shape(b.tree_binding)
    for s in b.slots:
        _need(type(s) is Slot and type(s.approval) is preview.FileTextApproval)
        a=s.approval;_need(_directory(b,s) is not None)
        d=a.directory_approval
        preview._shape(s.owner,a,d.project_id,d.conversation_id,d.revision,d.relative_dir,a.name,"P")
    _need(len({s.approval.approval_id for s in b.slots})==len(b.slots)
          and len({id(s.owner) for s in b.slots})==len(b.slots)
          and len({s.approval.name.lower() for s in b.slots})==len(b.slots)
          and len({s.approval.session_id for s in b.slots})==1)


def _known(server):
    try:
        with _LOCK:return server in _BOUND or server in _BLOCKED
    except TypeError:return False


def _registered(server):
    if server is None:return None,403
    # Observe both registries without holding a lock across the other one.
    known=_known(server) or hasattr(server,ATTR)
    if not known:return None,403
    tb,ts=tree_http._registered(server)
    mixed=tree_http._mixed(server)
    with _LOCK:
        if server in _BLOCKED:return None,403 if mixed or server not in _BOUND else 503
        ref=_BOUND.get(server);b=ref() if ref is not None else None
        if ref is None:
            _BLOCKED.add(server)
            return None,403
        if (type(b) is not Binding or getattr(server,ATTR,None) is not b
                or ts!=200 or b.tree_binding is not tb or mixed):
            _BLOCKED.add(server)
            return None,403 if mixed else 503
        return b,200


def _bind_fixture(server,token,slots):
    """Trusted independent fixture injection, not callable from HTTP routes."""
    tb,status=tree_http._registered(server)
    _need(status==200 and type(token) is str and tb.token==token and not tree_http._mixed(server))
    b=Binding(tb,slots);_shape(b)
    _need(not _known(server) and not hasattr(server,ATTR))
    for s in slots:
        a=s.approval;d=a.directory_approval
        preview.tree._ordinary(d);preview.tree._anchor(d)
        _need(s.owner.approved_file() is a and a.directory_owner.approved_tree() is d)
        observed=s.owner.observe_file()
        _need(type(observed) is preview.FileTextApproval and observed is not a and observed==a
              and observed.directory_owner is a.directory_owner and observed.directory_approval is d
              and observed.leaf is a.leaf)
        preview._shape(s.owner,observed,d.project_id,d.conversation_id,d.revision,d.relative_dir,a.name,"P")
        directory=a.directory_owner.observe_tree()
        _need(type(directory) is preview.tree.FileTreeApproval and directory is not d and directory==d
              and all(getattr(directory,k) is getattr(d,k) for k in
                      ("server","read","lease","verifier","exclusions","stop_latch")))
        preview.tree._shape(directory,d.project_id,d.conversation_id,d.revision,d.relative_dir,"P")
        _need(s.owner.approved_file() is a and a.directory_owner.approved_tree() is d)
        preview.tree._ordinary(d);preview.tree._anchor(d)
    current,status=tree_http._registered(server)
    _need(status==200 and current is tb and not tree_http._mixed(server))
    with _LOCK:
        _need(server not in _BOUND and server not in _BLOCKED and not hasattr(server,ATTR))
        _BOUND[server]=weakref.ref(b);setattr(server,ATTR,b)
    return b


def is_route(route):
    return (type(route) is Route and route.private and 8<=len(route.parts)<=12
            and route.parts[:2]==("api","projects") and route.parts[3]=="conversations"
            and route.parts[5]=="file-text")


def capture(route,server,token):
    try:
        if not is_route(route) or route!=parse("GET",route.path):return 400,INVALID,None
        if tree_http._mixed(server):
            _registered(server)
            return 403,HOLD,None
        b,status=_registered(server)
        if b is None:return status,HOLD,None
        _shape(b)
        p,c=route.parts[2],route.parts[4];rev=file_tree_revision(route.parts[6])
        tokens=file_tree_tokens("/".join(route.parts[7:]))
        rel="/".join(tokens[:-1]);name=tokens[-1]
        s=next((s for s in b.slots if (s.approval.directory_approval.project_id,
               s.approval.directory_approval.conversation_id,s.approval.directory_approval.revision,
               s.approval.directory_approval.relative_dir,s.approval.name)==(p,c,rev,rel,name)),None)
        if s is None:return 404,MISSING,None
        if type(token) is not str or token!=b.tree_binding.token or getattr(server,"_closing",False):
            return 503,HOLD,None
        return 200,None,_Capture(b,s,b.slots,_directory(b,s),s.owner,s.approval,token)
    except Exception:return 403,HOLD,None


def _current(c,server_current):
    if type(c) is not _Capture:return False
    b=c.binding;tb=b.tree_binding;server=tb.server
    registered,status=_registered(server)
    return (status==200 and registered is b and b.slots is c.slots
            and any(s is c.slot for s in b.slots)
            and c.slot.owner is c.owner and c.slot.approval is c.approval
            and _directory(b,c.slot) is c.directory and c.directory is not None
            and tb.token==c.token and not getattr(server,"_closing",False)
            and not authority._STOP.is_set() and server_current() is True)


def _admitted(scope,a,*,owner=None):
    if type(scope) is not _Scope or type(scope.capture) is not _Capture:return False
    c=scope.capture;server=c.binding.tree_binding.server
    with _LOCK:
        if _ACTIVE.get(server) is not scope:return False
    return c.approval is a and (owner is None or c.owner is owner) and _current(c,scope.current)


def _encoded(result,a):
    _need(type(result) is preview.FileTextPreview and type(result.name) is str
          and result.name==a.name and type(result.size) is int and result.size==a.leaf.size
          and type(result.text) is str and 0<len(result.text)<=result.size and type(result.status) is str
          and result.status=="SYNTHETIC_FILE_TEXT_ONLY" and result.operational_authority is False)
    content=result.text.encode("utf-8","strict")
    _need(len(content)==result.size and preview._decode(content)==result.text
          and hashlib.sha256(content).hexdigest()==a.content_sha256)
    raw=json.dumps(asdict(result),ensure_ascii=False,separators=(",",":"),allow_nan=False).encode("utf-8")
    _need(0<len(raw)<=MAX_WIRE)
    return raw


@contextmanager
def execute(c,server_current):
    """Keep actual original descriptor chain live through export, release and wire."""
    scope=None;server=None
    try:
        with ExitStack() as stack:
            try:
                _need(_current(c,server_current));_shape(c.binding)
                server=c.binding.tree_binding.server
                scope=_Scope(c,server_current)
                with _LOCK:
                    _need(server not in _ACTIVE);_ACTIVE[server]=scope
                a=c.approval;d=a.directory_approval
                result,checked=stack.enter_context(preview._checked_file(c.owner,a,d.project_id,
                    d.conversation_id,d.revision,d.relative_dir,a.name,_http_scope=scope))
                raw=_encoded(result,a)
                _need(_admitted(scope,a))
            except Exception:
                yield 503,HOLD,None
                return
            active=True;used=False
            def fence():
                nonlocal used
                if not active or used:return False
                used=True
                try:
                    return (_admitted(scope,a) and _encoded(result,a)==raw
                            and checked(result) is True and _admitted(scope,a))
                except Exception:return False
            try:yield 200,raw,fence
            finally:active=False
    finally:
        if server is not None and scope is not None:
            with _LOCK:
                if _ACTIVE.get(server) is scope:del _ACTIVE[server]


def presentation(server,token,current):
    """Metadata-only conjunction of the exact text and tree presentations.

    No selected transaction, root verifier, content access or spend. The
    marker does not disclose approved names and is not read authority.
    """
    try:
        b,status=_registered(server)
        if b is None or status!=200:return False
        _shape(b);tb=b.tree_binding;slots=b.slots
        if (type(token) is not str or token!=tb.token or current() is not True
                or not tree_http.presentation(server,token,current)):
            return False
        file_observations=[];directory_observations=[]
        def same():
            actual,code=_registered(server)
            return (code==200 and actual is b and b.slots is slots
                    and b.tree_binding is tb and tb.token==token
                    and not tree_http._mixed(server) and not getattr(server,"_closing",False)
                    and not authority._STOP.is_set() and current() is True)
        for s in slots:
            a=s.approval;d=a.directory_approval
            preview.tree._ordinary(d)
            if not same() or _directory(b,s) is None:return False
            if s.owner.approved_file() is not a or a.directory_owner.approved_tree() is not d:return False
            fo=s.owner.observe_file();do=a.directory_owner.observe_tree()
            if (type(fo) is not preview.FileTextApproval or fo is a or fo!=a
                    or any(fo is old for old in file_observations)
                    or fo.directory_owner is not a.directory_owner or fo.directory_approval is not d
                    or fo.leaf is not a.leaf or type(do) is not preview.tree.FileTreeApproval
                    or do is d or do!=d or any(do is old for old in directory_observations)
                    or any(getattr(do,k) is not getattr(d,k) for k in
                           ("server","read","lease","verifier","exclusions","stop_latch"))):
                return False
            file_observations.append(fo);directory_observations.append(do)
            preview._shape(s.owner,fo,d.project_id,d.conversation_id,d.revision,d.relative_dir,a.name,"P")
            preview.tree._shape(do,d.project_id,d.conversation_id,d.revision,d.relative_dir,"P")
            if preview.tree._checked_store(d.read) is not d.read.store:return False
            if s.owner.approved_file() is not a or a.directory_owner.approved_tree() is not d:return False
            preview.tree._ordinary(d);preview.tree._anchor(d)
            if not same():return False
        if not tree_http.presentation(server,token,current):return False
        for s in slots:
            a=s.approval;d=a.directory_approval
            if s.owner.approved_file() is not a or a.directory_owner.approved_tree() is not d:return False
            if preview.tree._checked_store(d.read) is not d.read.store:return False
            preview.tree._ordinary(d);preview.tree._anchor(d)
        return same()
    except Exception:return False
