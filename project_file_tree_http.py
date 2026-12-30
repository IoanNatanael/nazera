"""Private NZ556 metadata fixture bridge, never an ambient filesystem API."""
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field
import json
import threading
import weakref

from http_routes import Route, parse, file_tree_revision, file_tree_tokens
import project_file_tree_fixture as tree
import project_mission_handoff as hand
import restricted_policy
import execution_authority as authority

ATTR="_project_file_tree_fixture"
HOLD=b'{"error":"HOLD_DENIED"}'
INVALID=b'{"error":"INVALID"}'
MISSING=b'{"error":"NOT_FOUND"}'
_LOCK=threading.Lock()
_BOUND=weakref.WeakKeyDictionary()
_BLOCKED=weakref.WeakSet()


@dataclass(frozen=True, slots=True)
class Slot:
    owner: tree.FileTreeOwner
    approval: tree.FileTreeApproval


@dataclass(frozen=True, slots=True, weakref_slot=True)
class Binding:
    server: object = field(repr=False)
    read: object = field(repr=False)
    token: str = field(repr=False)
    slots: tuple[Slot,...] = field(repr=False)


@dataclass(frozen=True, slots=True)
class _Capture:
    binding: Binding
    slot: Slot
    slots: tuple[Slot,...] = field(repr=False)
    read: object = field(repr=False)
    owner: tree.FileTreeOwner = field(repr=False)
    approval: tree.FileTreeApproval = field(repr=False)
    token: str = field(repr=False)


def _need(value):
    if not value:raise ValueError("HOLD")


def is_route(route):
    return (type(route) is Route and route.private and 7<=len(route.parts)<=12
            and route.parts[:2]==("api","projects") and route.parts[3]=="conversations"
            and route.parts[5]=="file-tree")


def _mixed(server):
    return (server is None or hand.isolated_server(server)
            or any(hasattr(server,k) for k in tree._MARKERS)
            or restricted_policy.OFFLINE_DEMO is not False
            or restricted_policy.RESTRICTED_SESSION is not True
            or authority.RESTRICTED_SESSION is not True)


def _shape(b):
    _need(type(b) is Binding and type(b.token) is str and b.token.isascii()
          and 1<=len(b.token)<=128 and type(b.slots) is tuple and 1<=len(b.slots)<=3)
    _need(all(type(s) is Slot and isinstance(s.owner,tree.FileTreeOwner)
              and type(s.approval) is tree.FileTreeApproval for s in b.slots))
    first=b.slots[0].approval
    for s in b.slots:
        a=s.approval
        tree._shape(a,a.project_id,a.conversation_id,a.revision,a.relative_dir,"P")
        _need(a.server is b.server and a.read is b.read
              and all(getattr(a,k) is getattr(first,k) for k in
                      ("read","lease","verifier","exclusions","stop_latch"))
              and all(getattr(a,k)==getattr(first,k) for k in
                      ("project_id","conversation_id","revision","generation",
                       "pin_identity","root","pair","anchor_sha256")))
    _need(len({s.approval.relative_dir for s in b.slots})==len(b.slots)
          and len({s.approval.approval_id for s in b.slots})==len(b.slots)
          and len({id(s.owner) for s in b.slots})==len(b.slots))


def _bind_fixture(server,token,slots):
    """Trusted in-process injection only; no HTTP issuance or rebinding."""
    b=Binding(server,getattr(server,"_project_read_only_fixture",None),token,slots)
    _shape(b);_need(not _mixed(server) and not getattr(server,"_closing",False))
    with _LOCK:
        _need(server not in _BOUND and server not in _BLOCKED and not hasattr(server,ATTR))
    for s in b.slots:
        a=s.approval
        tree._ordinary(a)
        _need(s.owner.approved_tree() is a)
        obs=s.owner.observe_tree()
        _need(type(obs) is tree.FileTreeApproval and obs is not a and obs==a
              and all(getattr(obs,k) is getattr(a,k) for k in
                      ("server","read","lease","verifier","exclusions","stop_latch")))
        tree._shape(obs,a.project_id,a.conversation_id,a.revision,a.relative_dir,"P")
        _need(s.owner.approved_tree() is a)
    _need(not _mixed(server) and getattr(server,"_project_read_only_fixture",None) is b.read)
    with _LOCK:
        _need(server not in _BOUND and server not in _BLOCKED and not hasattr(server,ATTR))
        _BOUND[server]=weakref.ref(b)
        setattr(server,ATTR,b)
    return b


def _registered(server):
    # Pure marker/registry classification; no callbacks or IO under lock.
    # Refuse orphan/replaced/removed marker and prevent later adoption.
    with _LOCK:
        if server in _BLOCKED:return None,503
        ref=_BOUND.get(server);b=ref() if ref is not None else None
        if ref is None:
            if hasattr(server,ATTR):_BLOCKED.add(server)
            return None,403
        if (type(b) is not Binding or b.server is not server
                or getattr(server,ATTR,None) is not b
                or getattr(server,"_project_read_only_fixture",None) is not b.read):
            _BLOCKED.add(server)
            return None,503
        return b,200


def capture(route,server,token):
    try:
        if not is_route(route) or route!=parse("GET",route.path):return 400,INVALID,None
        if _mixed(server):return 403,HOLD,None
        b,status=_registered(server)
        if b is None:return status,HOLD,None
        _shape(b)
        p,c=route.parts[2],route.parts[4]
        rev=file_tree_revision(route.parts[6]);rel="/".join(file_tree_tokens("/".join(route.parts[7:])))
        # Every unknown combination shares one no-content result before
        # any owner port, root verifier, DB or file enumeration.
        slot=next((s for s in b.slots if (s.approval.project_id,s.approval.conversation_id,
                    s.approval.revision,s.approval.relative_dir)==(p,c,rev,rel)),None)
        if slot is None:return 404,MISSING,None
        if type(token) is not str or token!=b.token or getattr(server,"_closing",False):
            return 503,HOLD,None
        return 200,None,_Capture(b,slot,b.slots,b.read,slot.owner,slot.approval,token)
    except Exception:return 403,HOLD,None


def _current(c,server_current):
    b=c.binding
    if (server_current() is not True or _mixed(b.server)
            or getattr(b.server,"_closing",False) or authority._STOP.is_set()):return False
    registered,status=_registered(b.server)
    return (status==200 and registered is b and b.slots is c.slots and b.read is c.read
            and b.token==c.token and c.slot.owner is c.owner and c.slot.approval is c.approval
            and any(s is c.slot for s in b.slots))


def _encoded(result):
    _need(type(result) is tree.FileTree and type(result.status) is str
          and result.status=="SYNTHETIC_FILE_METADATA_ONLY" and result.operational_authority is False
          and type(result.entries) is tuple and len(result.entries)<=tree.MAX_ENTRIES)
    names=set();rows=[];last=None
    for row in result.entries:
        _need(type(row) is tree.FileEntry and tree._token(row.name)==row.name
              and type(row.kind) is str and row.kind in ("FILE","DIRECTORY")
              and type(row.size) is int and 0<=row.size<=tree.MAX_SIZE
              and (row.kind!="DIRECTORY" or row.size==0)
              and row.name.lower() not in names and (last is None or row.name>last))
        names.add(row.name.lower());last=row.name
        rows.append({"name":row.name,"kind":row.kind,"size":row.size})
    raw=json.dumps({"status":result.status,"operational_authority":False,"entries":rows},
                   ensure_ascii=True,separators=(",",":"),allow_nan=False).encode("ascii")
    _need(0<len(raw)<=tree.MAX_BYTES)
    return raw


@contextmanager
def execute(c,server_current):
    """Yield temporary wire candidate + once-only post-export gate.
    Hold the actual NZ556 context across Handler.respond and wire write.
    Never catch a send/cleanup failure and produce another response.
    """
    with ExitStack() as stack:
        try:
            _need(type(c) is _Capture and _current(c,server_current))
            a=c.approval
            result,checked=stack.enter_context(tree._checked_tree(c.owner,a,
                a.project_id,a.conversation_id,a.revision,a.relative_dir,
                _server_current=lambda:_current(c,server_current)))
            raw=_encoded(result)
            _need(_current(c,server_current))
        except Exception:
            yield 503,HOLD,None
            return
        active=True;used=False
        def fence():
            nonlocal used
            if not active or used:return False
            used=True
            try:
                return (_current(c,server_current) and _encoded(result)==raw
                        and checked(result) is True and _current(c,server_current))
            except Exception:return False
        try:yield 200,raw,fence
        finally:active=False


def presentation(server,token,current):
    """Metadata-only marker decision. No directory/selected DB read or authority."""
    try:
        # Observe missing/replaced markers even when pairing is unavailable.
        b,status=_registered(server)
        if b is None or status!=200:return False
        _shape(b)
        if (type(token) is not str or token!=b.token or current() is not True
                or _mixed(server) or getattr(server,"_closing",False)
                or not any(s.approval.relative_dir=="" for s in b.slots)):
            return False
        # The same independently observed P binding. _checked_store only
        # validates the registered lease/pin/locks; no selected transaction.
        slots=b.slots
        observations=[]
        for s in slots:
            a=s.approval
            tree._ordinary(a)
            if s.owner.approved_tree() is not a:return False
            obs=s.owner.observe_tree()
            if (type(obs) is not tree.FileTreeApproval or obs is a
                    or any(obs is old for old in observations) or obs!=a
                    or any(getattr(obs,k) is not getattr(a,k) for k in
                           ("server","read","lease","verifier","exclusions","stop_latch"))):
                return False
            observations.append(obs)
            tree._shape(obs,a.project_id,a.conversation_id,a.revision,a.relative_dir,"P")
            if tree._checked_store(a.read) is not a.read.store:return False
            tree._ordinary(a);tree._anchor(a)
            if s.owner.approved_tree() is not a or current() is not True:return False
        for s in slots:
            if s.owner.approved_tree() is not s.approval:return False
            tree._ordinary(s.approval);tree._anchor(s.approval)
        actual,status=_registered(server)
        return (status==200 and actual is b and b.slots is slots and b.token==token
                and not _mixed(server) and not getattr(server,"_closing",False)
                and current() is True)
    except Exception:return False
