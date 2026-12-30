"""One independently confirmed synthetic P import; no runtime or HTTP authority."""
from abc import ABC, abstractmethod
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field, asdict, replace
import errno
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import stat
import sys
import threading
import time

import project_file_tree_fixture as tree
import project_file_text_preview_fixture as text
import project_memory_scope as pm
from project_scope import RootProof, _proof, _overlap

MAX_PINS=32
_LOCK=threading.Lock()
_BOUND={}
_need=tree._need


@dataclass(frozen=True, slots=True)
class IntakeProof:
    root: RootProof
    identity: tree.DirectoryIdentity
    name: str
    leaf: text.LeafFingerprint
    content_sha256: str


@dataclass(frozen=True, slots=True)
class StageProof:
    root: RootProof
    identity: tree.DirectoryIdentity
    token: str


@dataclass(frozen=True, slots=True)
class CustodyProof:
    namespace_id: str
    pid: int
    generation: str
    session_id: str


@dataclass(frozen=True, slots=True)
class ImportSlot:
    slot_id: str
    session_id: str
    directory_owner: tree.FileTreeOwner = field(repr=False)
    directory_approval: tree.FileTreeApproval = field(repr=False)
    intake: IntakeProof = field(repr=False)
    stage: StageProof = field(repr=False)
    custody: CustodyProof = field(repr=False)


class ImportFixtureOwner(ABC):
    """Independent cooperating host provisioner; no production implementation."""
    @abstractmethod
    def approved_slot(self) -> ImportSlot: ...
    @abstractmethod
    def observe_slot(self) -> ImportSlot: ...
    @abstractmethod
    def export_boundary(self) -> pm.FixtureExportBoundary: ...


@dataclass(frozen=True, slots=True)
class ImportPreview:
    name: str
    size: int
    relative_dir: str
    collision: bool=False
    status: str="PREVIEW_READY"
    operational_authority: bool=False


@dataclass(frozen=True, slots=True)
class _PreviewWitness:
    slot: ImportSlot = field(repr=False)
    sequence: int
    observed_at: float
    metadata_sha256: str
    chain: tuple = field(repr=False)
    inventory: tuple = field(repr=False)


@dataclass(frozen=True, slots=True)
class ImportApproval:
    approval_id: str
    slot: ImportSlot = field(repr=False)
    preview: _PreviewWitness = field(repr=False)
    preview_sha256: str
    source_sha256: str
    dest_absent: bool
    issued_at: float
    expires_at: float


class ImportConsentAuthority(ABC):
    """Independent confirmation, never minted by the import path."""
    @abstractmethod
    def approved_import(self) -> ImportApproval: ...
    @abstractmethod
    def observe_import(self) -> ImportApproval: ...


@dataclass(frozen=True, slots=True)
class ImportVerified:
    name: str
    size: int
    status: str="IMPORTED_VERIFIED"
    operational_authority: bool=False


@dataclass(frozen=True, slots=True)
class ImportHold:
    status: str="HOLD_PREPUBLICATION"
    operational_authority: bool=False


@dataclass(frozen=True, slots=True)
class ImportUncertain:
    status: str="UNCERTAIN"
    operational_authority: bool=False


@dataclass(frozen=True, slots=True)
class _Witness:
    slot: ImportSlot = field(repr=False)
    approval: ImportApproval = field(repr=False)
    phase: str
    last_phase: str|None=None
    stage_identity: tuple|None=None
    stage_fingerprint: text.LeafFingerprint|None=None
    publication_attempted: bool=False
    cleanup_attempted: bool=False
    destination: text.LeafFingerprint|None=None


@dataclass
class _Lane:
    owner: ImportFixtureOwner
    slot: ImportSlot
    active: object|None=None
    preview: _PreviewWitness|None=None
    sequence: int=0
    spent: bool=False
    taint: bool=False
    witness: _Witness|None=None


def _hex_id(value):
    return tree._hex(value,32) and value!="0"*32


def _sibling(proof,identity,path,d):
    _need(type(proof) is RootProof and _proof(proof) is proof
          and tree._valid_identity(identity) and identity.uid==os.geteuid()
          and identity.dev==d.directories[0].dev and identity not in d.directories
          and proof.canonical_path==proof.canonical_key==str(path)
          and proof.object_identity==tree._object(identity)
          and proof.ancestor_keys==tuple(str(p) for p in reversed(path.parents))
          and any(e is proof for e in d.exclusions)
          and not _overlap(proof,d.root)
          and all(e is proof or not _overlap(proof,e) for e in d.exclusions))


def _shape(owner,s,p,c,rev,relative,name):
    _need(isinstance(owner,ImportFixtureOwner) and not isinstance(owner,(tree.FileTreeOwner,text.FileTextOwner,ImportConsentAuthority))
          and type(s) is ImportSlot and isinstance(s.directory_owner,tree.FileTreeOwner)
          and not isinstance(s.directory_owner,(ImportFixtureOwner,text.FileTextOwner,ImportConsentAuthority))
          and s.directory_owner is not owner and _hex_id(s.slot_id) and _hex_id(s.session_id)
          and type(s.intake) is IntakeProof and type(s.stage) is StageProof
          and type(s.custody) is CustodyProof and type(s.custody.pid) is int
          and s.custody.pid==os.getpid() and _hex_id(s.custody.namespace_id)
          and s.custody.session_id==s.session_id)
    d=s.directory_approval
    tokens,path,base=tree._shape(d,p,c,rev,relative,"P")
    _need(s.custody.generation==d.generation and len({s.slot_id,s.session_id,s.custody.namespace_id,d.generation,d.approval_id,p,c})==7
          and type(name) is str and type(s.intake.name) is str and name==s.intake.name
          and tree._token(name)==name and name.endswith((".txt",".md"))
          and len(tokens)+1<=5 and len("/".join((*tokens,name)))<=512
          and tree._hex(s.intake.content_sha256,64)
          and type(s.stage.token) is str and s.stage.token=="stage_"+s.slot_id+".tmp")
    _sibling(s.intake.root,s.intake.identity,base/"intake",d)
    _sibling(s.stage.root,s.stage.identity,base/"import-stage",d)
    _need(s.stage.identity!=s.intake.identity and not _overlap(s.stage.root,s.intake.root))
    text._leaf_shape(s.intake.leaf,s.intake.identity)
    _need(s.intake.leaf.ino not in {i.ino for i in (*d.directories,s.stage.identity,s.intake.identity)})
    return tokens,path,base


def _detached(d):
    # The existing registries are observed only for denial, not admission.
    s=d.server
    for module,attr in (("project_file_tree_http","_project_file_tree_fixture"),
                        ("project_file_text_preview_http","_project_file_text_preview_fixture")):
        m=sys.modules.get(module)
        if m is not None:
            b,status=m._registered(s)
            _need(b is None and status==403 and not hasattr(s,attr))
            if module=="project_file_text_preview_http":_need(not m._known(s))
        else:_need(not hasattr(s,attr))
    _need(not any(hasattr(s,k) for k in ("_project_create_conversation_fixture","_project_append_note_fixture",
        "_project_draft_fixture","_project_register_fixture","_project_context_preview_fixture","_project_goal_preflight_fixture")))
    # Previously used detached content lane is also ineligible. Only
    # observe its existing denial bookkeeping, never reset or adopt it.
    with text._LOCK:
        _need(d.read.pin not in text._ACTIVE and not text._SPENT.get(d.read.pin))



def _ordinary(s):
    d=s.directory_approval
    _detached(d);tree._ordinary(d);tree._anchor(d)


def _scope_args(s):
    d=s.directory_approval
    return (d.project_id,d.conversation_id,d.revision,d.relative_dir,s.intake.name)


def _approval_shape(issuer,a,lane):
    s=lane.slot;w=lane.preview
    _need(isinstance(issuer,ImportConsentAuthority) and not isinstance(issuer,(ImportFixtureOwner,tree.FileTreeOwner,text.FileTextOwner))
          and issuer is not lane.owner and issuer is not s.directory_owner
          and type(a) is ImportApproval and a.slot is s and type(w) is _PreviewWitness and a.preview is w
          and _hex_id(a.approval_id) and a.approval_id not in {s.slot_id,s.session_id,s.custody.namespace_id,s.directory_approval.approval_id,s.directory_approval.generation,s.directory_approval.project_id,s.directory_approval.conversation_id}
          and a.preview_sha256==w.metadata_sha256 and type(a.preview_sha256) is str
          and a.source_sha256==s.intake.content_sha256 and type(a.source_sha256) is str
          and a.dest_absent is True and type(a.issued_at) is float and type(a.expires_at) is float
          and math.isfinite(a.issued_at) and math.isfinite(a.expires_at)
          and w.observed_at<=a.issued_at<=time.monotonic()<a.expires_at<=a.issued_at+120)


def _transport_check(slot,transport,stage,owner,issuer=None,approval=None):
    bridge=sys.modules.get("project_file_import_http")
    if bridge is None:
        _need(transport is None and not hasattr(slot.directory_approval.server,"_project_file_import_fixture"))
    else:
        _need(bridge._transport_current(slot,transport,stage,owner,issuer,approval))


def _start(owner,s,args,transport=None,stage="preview",issuer=None,approval=None):
    _shape(owner,s,*args)
    _transport_check(s,transport,stage,owner,issuer,approval)
    if transport is not None:
        _need(sys.modules["project_file_import_http"]._enter_core(s,transport,stage,owner,issuer,approval))
    pin=s.directory_approval.read.pin
    with _LOCK:
        lane=_BOUND.get(pin)
        _need(type(lane) is _Lane and lane.owner is owner and lane.slot is s
              and lane.active is None and not lane.spent and not lane.taint)
        lane.active=object()
        return lane,lane.active


def _end(lane,token):
    with _LOCK:
        if lane.active is token:lane.active=None


class _Current:
    def __init__(self,lane,token,issuer=None,approval=None,transport=None):
        self.lane=lane;self.token=token;self.issuer=issuer;self.approval=approval
        self.seen=[];self.dirs=[];self.consents=[];self.boundary=None
        self.slot=lane.slot;self.owner=lane.owner;self.lost=False;self.transport=transport

    def registered(self):
        l=self.lane;s=self.slot
        with _LOCK:
            _need(_BOUND.get(s.directory_approval.read.pin) is l and l.active is self.token
                  and l.slot is s and l.owner is self.owner and not l.taint and not self.lost)
        _transport_check(s,self.transport,"preview" if self.issuer is None else "confirm",
                         self.owner,self.issuer,self.approval)

    def transport_fence(self):
        # Last callback-free transport check at effect boundary. Detached
        # operation keeps its original physical/currentness checks unchanged.
        if self.transport is not None:
            try:_transport_check(self.slot,self.transport,"preview" if self.issuer is None else "confirm",
                                 self.owner,self.issuer,self.approval)
            except BaseException:
                self.lose()
                raise

    def lose(self):
        # A failed currentness observation after consume is permanent evidence.
        # A later healthy observation cannot authorize cleanup or a known HOLD.
        with _LOCK:
            if self.lane.spent:
                self.lost=True;self.lane.taint=True

    def fresh(self):
        try:return self._fresh()
        except BaseException:
            self.lose()
            raise

    def _fresh(self):
        l=self.lane;s=l.slot;d=s.directory_approval;o=l.owner;do=s.directory_owner
        self.registered();_ordinary(s)
        _need(o.approved_slot() is s and do.approved_tree() is d)
        f=o.observe_slot();g=do.observe_tree()
        _need(type(f) is ImportSlot and f is not s and f==s and all(f is not x for x in self.seen)
              and all(getattr(f,k) is getattr(s,k) for k in ("directory_owner","directory_approval","intake","stage","custody"))
              and type(g) is tree.FileTreeApproval and g is not d and g==d and all(g is not x for x in self.dirs)
              and all(getattr(g,k) is getattr(d,k) for k in ("server","read","lease","verifier","exclusions","stop_latch")))
        self.seen.append(f);self.dirs.append(g)
        _shape(o,f,*_scope_args(s));tree._shape(g,*_scope_args(s)[:4],"P")
        if self.issuer is not None:
            a=self.approval;_approval_shape(self.issuer,a,l)
            _need(self.issuer.approved_import() is a)
            obs=self.issuer.observe_import()
            _need(type(obs) is ImportApproval and obs is not a and obs==a and
                  obs.slot is s and obs.preview is a.preview and all(obs is not x for x in self.consents))
            self.consents.append(obs);_approval_shape(self.issuer,obs,l)
            _need(self.issuer.approved_import() is a)
        store=tree._checked_store(d.read)
        boundary=o.export_boundary()
        _need(store is d.read.store and store._lease is d.lease and do.export_boundary() is boundary and pm._boundary_bound(boundary))
        if self.boundary is None:self.boundary=boundary
        _need(boundary is self.boundary and o.approved_slot() is s and do.approved_tree() is d)
        if self.issuer is not None:
            _need(self.issuer.approved_import() is self.approval);_approval_shape(self.issuer,self.approval,l)
        _ordinary(s)
        _need(str(d.lease.db)==d.pin_identity.database and pm._boundary_bound(self.boundary))
        self.registered()
        return store

    def guard(self,value):
        self.fresh()
        try:pm._guard_record(value,self.boundary)
        except BaseException:
            self.lose()
            raise
        self.fresh()

    def content_guard(self,value):
        self.fresh()
        try:_need(pm._boundary_bound(self.boundary))
        except BaseException:
            self.lose()
            raise
        try:
            checked=self.boundary.checked_text(value)
        except PermissionError:
            # The exact synthetic boundary's ordinary dummy-secret refusal
            # is not loss of authority. Still require positive currentness.
            self.fresh()
            raise
        except BaseException:
            self.lose()
            raise
        try:_need(checked==value)
        except BaseException:
            self.lose()
            raise
        self.fresh()

    def checked(self):
        store=self.fresh()
        tree._checked_selection(self.lane.slot.directory_approval,store)
        _need(self.fresh() is store)


def _bind_import_fixture(owner,slot):
    _need(type(slot) is ImportSlot);_shape(owner,slot,*_scope_args(slot))
    d=slot.directory_approval;pin=d.read.pin;lane=_Lane(owner,slot,active=object())
    with _LOCK:
        _need(pin not in _BOUND and len(_BOUND)<MAX_PINS)
        _need(all(not ({x.slot.intake.identity,x.slot.stage.identity,x.slot.directory_approval.directories[-1]} &
                       {slot.intake.identity,slot.stage.identity,d.directories[-1]}) for x in _BOUND.values()))
        _BOUND[pin]=lane
    token=lane.active
    try:_Current(lane,token).fresh()
    except BaseException:
        lane.taint=True
        raise
    finally:_end(lane,token)


def retire_disposed_fixture(pin):
    """Trusted teardown only after the actual guarded fixture has retired."""
    _need(type(pin) is tree.host.FixturePin and pin._failed and
          tree.host._BOUNDED_FIXTURES.get(pin.identity.database) is None)
    try:Path(pin.identity.database).lstat()
    except FileNotFoundError:pass
    else:raise ValueError("HOLD")
    with _LOCK:
        lane=_BOUND.get(pin)
        _need(lane is not None and lane.active is None)
        del _BOUND[pin]


def _preview_witness(owner,slot):
    """Private host-side handoff; metadata is not consent."""
    _shape(owner,slot,*_scope_args(slot))
    with _LOCK:
        lane=_BOUND.get(slot.directory_approval.read.pin)
        _need(lane is not None and lane.owner is owner and lane.slot is slot and lane.active is None
              and not lane.spent and not lane.taint and type(lane.preview) is _PreviewWitness)
        return lane.preview


@dataclass
class _Node:
    path: PurePosixPath
    fd: int
    parent: int|None
    name: str
    private: bool
    snap: tuple


def _linked_stat(n):
    return os.stat(n.name,dir_fd=n.parent,follow_symlinks=False) if n.parent is not None else os.stat("/",follow_symlinks=False)


def _inventory(fd,exception=None):
    if exception is None:return tree._entries(fd)
    # Sole private exception: actual exact known two-link stage file.
    name,fp=exception;rows=[];names=set()
    with os.scandir(fd) as it:
        for index,entry in enumerate(it):
            _need(index<tree.MAX_ENTRIES)
            key=tree._token(entry.name);_need(key.lower() not in names);names.add(key.lower())
            st=os.stat(key,dir_fd=fd,follow_symlinks=False)
            _need(st.st_dev==os.fstat(fd).st_dev and st.st_uid==os.geteuid() and st.st_ino>0)
            if key==name:
                _need(tree._fingerprint(st)==fp and stat.S_ISREG(st.st_mode) and st.st_nlink==2)
                row=tree.FileEntry(key,"FILE",st.st_size)
            elif stat.S_ISDIR(st.st_mode):
                tree._directory_stat(st,None,True);row=tree.FileEntry(key,"DIRECTORY",0)
            else:
                _need(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and 0<=st.st_size<=tree.MAX_SIZE)
                row=tree.FileEntry(key,"FILE",st.st_size)
            rows.append((row,tree._fingerprint(st)))
    _need(any(row.name==name for row,_ in rows))
    return tuple(sorted(rows,key=lambda x:x[0].name))


def _entry(name,st):
    return (tree.FileEntry(name,"FILE",st.st_size),tree._fingerprint(st))


def _plus(rows,entry):
    _need(len(rows)<tree.MAX_ENTRIES and all(x[0].name.lower()!=entry[0].name.lower() for x in rows))
    return tuple(sorted((*rows,entry),key=lambda x:x[0].name))


class _Pins:
    def __init__(self,slot,stack):
        d=slot.directory_approval;self.slot=slot;self.nodes={};self.stack=stack
        tokens,path,base=tree._shape(d,*_scope_args(slot)[:4],"P");self.base=base
        self.dev=d.directories[0].dev
        flags=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW
        expected={}
        def add_root(proof):
            root=PurePosixPath(proof.canonical_path)
            nodes=tuple(reversed(root.parents))+(root,)
            for node,oid in zip(nodes,proof.ancestor_identities+(proof.object_identity,)):
                _need(node not in expected or expected[node]==oid);expected[node]=oid
        for proof in (d.root,slot.intake.root,slot.stage.root):add_root(proof)
        dest=path
        for token,identity in zip(tokens,d.directories[1:]):
            dest=dest/token;expected[dest]=tree._object(identity)
        for node,oid in sorted(expected.items(),key=lambda x:(len(x[0].parts),str(x[0]))):
            parent=self.nodes.get(node.parent) if str(node)!="/" else None
            _need(parent is not None or str(node)=="/")
            pfd=parent.fd if parent else None;name=node.name if parent else "/"
            private=node==base or base in node.parents
            if private and pfd is not None:tree._exact_child(pfd,name)
            pre=os.stat(name,dir_fd=pfd,follow_symlinks=False)
            ident=tree._directory_stat(pre,None,private);_need(tree._object(ident)==oid)
            if private:_need(ident.dev==self.dev and stat.S_IMODE(pre.st_mode)==0o700)
            try:fd=os.open(name,flags,dir_fd=pfd)
            except BaseException:raise _CustodyUnknown() from None
            stack.callback(_close_checked,fd)
            actual=os.fstat(fd);_need(tree._fingerprint(actual)==tree._fingerprint(pre))
            self.nodes[node]=_Node(node,fd,pfd,name,private,tree._fingerprint(actual))
        self.source=self.nodes[PurePosixPath(slot.intake.root.canonical_path)]
        self.stage=self.nodes[PurePosixPath(slot.stage.root.canonical_path)]
        self.dest=self.nodes[dest]
        self.check()

    def _stat(self,n,expected=None,mutable=False):
        actual=os.fstat(n.fd);link=_linked_stat(n)
        a,b=tree._fingerprint(actual),tree._fingerprint(link)
        old=n.snap if expected is None else expected
        tree._directory_stat(actual,old[0],n.private);tree._directory_stat(link,old[0],n.private)
        if n.private:
            if mutable:_need(a==b and a[:3]==old[:3])
            else:_need(a==b==old)
        else:_need(a[:2]==b[:2]==old[:2])
        return a

    def check(self,overrides=None):
        overrides=overrides or {}
        for n in self.nodes.values():
            self._stat(n,overrides.get(n.path))
            if n.private and n.parent is not None:tree._exact_child(n.parent,n.name)
        for n in self.nodes.values():self._stat(n,overrides.get(n.path))

    def signature(self):
        return tuple((str(n.path),n.snap if n.private else n.snap[:2]) for n in self.nodes.values())

    def transition(self,n,rows,exception=None,overrides=None,adopt=True):
        # Only the specified parent may change; verify exact inventory delta
        # and stable directory identity/mode/nlink before accepting its new stat.
        overrides=dict(overrides or {})
        snap=self._stat(n,mutable=True);overrides[n.path]=snap
        _need(_inventory(n.fd,exception)==rows);self.check(overrides)
        if adopt:n.snap=snap
        return snap

    def initial(self):
        s=self.slot
        src=_inventory(self.source.fd);stage=_inventory(self.stage.fd);dest=_inventory(self.dest.fd)
        st=os.stat(s.intake.name,dir_fd=self.source.fd,follow_symlinks=False)
        _need(text._fingerprint(st)==s.intake.leaf and src==(_entry(s.intake.name,st),) and stage==())
        self.check()
        if any(row.name.lower()==s.intake.name.lower() for row,_ in dest):raise _Collision()
        _need(len(dest)<tree.MAX_ENTRIES)
        _missing(self.dest.fd,s.intake.name)
        return src,stage,dest


def _missing(fd,name):
    try:os.stat(name,dir_fd=fd,follow_symlinks=False)
    except FileNotFoundError:return
    raise _Collision()


class _Collision(Exception):pass
class _CustodyUnknown(Exception):pass

def _close_checked(fd):
    try:os.close(fd)
    except BaseException:raise _CustodyUnknown() from None


@contextmanager
def _pins(slot):
    with ExitStack() as stack:yield _Pins(slot,stack)


def _digest_record(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def preview_import(owner,slot,p,c,revision,relative_dir,name,*,_transport=None):
    lane=None;token=None
    try:
        lane,token=_start(owner,slot,(p,c,revision,relative_dir,name),_transport)
        with _LOCK:lane.preview=None
        current=_Current(lane,token,transport=_transport);current.checked();current.guard({"name":name})
        with _pins(slot) as pins:
            inv=pins.initial();sig=pins.signature()
            result=ImportPreview(name,slot.intake.leaf.size,relative_dir)
            current.guard(asdict(result));current.checked()
            _need(pins.initial()==inv and pins.signature()==sig)
        _finish(current)
        with _LOCK:
            _need(lane.active is token and not lane.taint)
            lane.sequence+=1
            lane.preview=_PreviewWitness(slot,lane.sequence,time.monotonic(),_digest_record(asdict(result)),sig,inv)
        return result
    except _Collision:return ImportHold("HOLD_COLLISION")
    except BaseException:
        if lane is not None:lane.taint=True
        return ImportHold("HOLD")
    finally:
        if lane is not None:_end(lane,token)


def _finish(current):
    # No owner, lease-observer or verifier callback after the last physical
    # checks/positive close. Last independent observation was before those
    # checks; do not infer renewed authority from a merely healthy pin.
    s=current.slot;d=s.directory_approval;pin=d.read.pin
    current.registered()
    _shape(current.owner,s,*_scope_args(s))
    _detached(d);tree._ordinary(d)
    tree.host._require_policy_owner(d.lease.db,pin)
    _need(str(d.lease.db)==d.pin_identity.database
          and pm._boundary_bound(current.boundary))
    raw=tree.host._anchor_bytes(d.lease.db)
    _need(hashlib.sha256(raw).hexdigest()==d.anchor_sha256
          and tree.host._decode_anchor(raw)==d.pair)
    if current.issuer is not None:
        _approval_shape(current.issuer,current.approval,current.lane)
    current.registered()


def _platform():
    _need(os.name=="posix" and os.geteuid()!=0 and
          {"open","stat","link","unlink"}<={f.__name__ for f in os.supports_dir_fd} and
          {"stat","link"}<={f.__name__ for f in os.supports_follow_symlinks}
          and all(hasattr(os,n) for n in ("O_DIRECTORY","O_NOFOLLOW","O_NONBLOCK","O_EXCL","fsync","link")))


def _read(fd,size,fence):
    remaining=size+1;raw=bytearray();calls=0
    while remaining:
        calls+=1;_need(calls<=1024)
        fence();part=os.read(fd,remaining)
        _need(type(part) is bytes and len(part)<=remaining)
        if not part:
            _need(len(raw)==size)
            return bytes(raw)
        raw.extend(part);remaining-=len(part)
    raise ValueError("HOLD")


class _Commit:
    def __init__(self,lane,token,issuer,approval,transport=None):
        self.lane=lane;self.token=token;self.slot=lane.slot;self.approval=approval
        self.cur=_Current(lane,token,issuer,approval,transport)
        self.srcfd=None;self.fd=None;self.stage_id=None;self.stage_attempted=False
        self.attempted=False;self.cleanup_attempted=False;self.uncertain=False
        self.collision=False;self.consumed=False;self.final=None;self.overrides={}
        self.stage_rows=();self.dest_rows=None;self.src_rows=None;self.cleaned=False
        self.staged=None

    def mark(self,phase):
        with _LOCK:
            previous=self.lane.witness
            last=previous.phase if previous is not None else None
            self.lane.witness=_Witness(self.slot,self.approval,phase,last,self.stage_id,self.staged,
                                       self.attempted,self.cleanup_attempted,self.final)

    def checked(self):
        try:self.cur.checked()
        except BaseException:
            self.uncertain=True;raise

    def source(self,pins):
        a=self.slot.intake
        st=os.stat(a.name,dir_fd=pins.source.fd,follow_symlinks=False)
        _need(text._fingerprint(st)==a.leaf and _inventory(pins.source.fd)==self.src_rows)
        if self.srcfd is not None:_need(text._fingerprint(os.fstat(self.srcfd))==a.leaf)

    def stage_stat(self,pins,links,size=None,missing=False):
        st=os.fstat(self.fd);fp=text._fingerprint(st)
        _need(self.stage_id==(fp.dev,fp.ino,fp.uid) and stat.S_ISREG(fp.mode)
              and stat.S_IMODE(fp.mode)==0o600 and fp.nlink==links and 0<=fp.size<=text.MAX_BYTES
              and (size is None or fp.size==size))
        if missing:_missing(pins.stage.fd,self.slot.stage.token)
        else:_need(text._fingerprint(os.stat(self.slot.stage.token,dir_fd=pins.stage.fd,follow_symlinks=False))==fp)
        return st

    def check_inventory(self,pins,stage_rows,dest_rows,stage_exception=None,dest_exception=None):
        pins.check(self.overrides);self.source(pins)
        _need(_inventory(pins.stage.fd,stage_exception)==stage_rows and
              _inventory(pins.dest.fd,dest_exception)==dest_rows)
        pins.check(self.overrides);self.source(pins)

    def consume(self):
        with _LOCK:
            _need(self.lane.active is self.token and not self.lane.spent and not self.lane.taint)
            self.lane.spent=True;self.consumed=True
        self.mark("CONSUMED_NO_OPEN")

    def read_source(self,pins,stack):
        self.cur.fresh();self.check_inventory(pins,(),self.dest_rows)
        self.cur.transport_fence();self.consume();self.cur.transport_fence()
        try:self.srcfd=os.open(self.slot.intake.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=pins.source.fd)
        except BaseException:
            self.uncertain=True;self.mark('SOURCE_OPEN_UNKNOWN');raise
        stack.callback(_close_checked,self.srcfd)
        self.mark("SOURCE_OPEN")
        self.source(pins);pins.check()
        def fence():
            self.cur.fresh();self.check_inventory(pins,(),self.dest_rows);self.cur.transport_fence()
        raw=_read(self.srcfd,self.slot.intake.leaf.size,fence)
        fence();_need(hashlib.sha256(raw).hexdigest()==self.slot.intake.content_sha256)
        decoded=text._decode(raw);self.cur.content_guard(decoded);fence()
        return raw

    def create_stage(self,pins,stack,raw):
        self.cur.fresh();self.check_inventory(pins,(),self.dest_rows)
        self.cur.transport_fence();self.stage_attempted=True;self.mark("STAGE_OPEN_ATTEMPT")
        self.fd=os.open(self.slot.stage.token,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=pins.stage.fd)
        stack.callback(_close_checked,self.fd)
        st=os.fstat(self.fd);self.stage_id=(st.st_dev,st.st_ino,st.st_uid)
        _need(st.st_dev==pins.dev and st.st_uid==os.geteuid() and st.st_ino>0 and not os.get_inheritable(self.fd))
        st=self.stage_stat(pins,1,0);rows=(_entry(self.slot.stage.token,st),)
        pins.transition(pins.stage,rows);self.stage_rows=rows;self.mark("STAGE_OWNED")
        offset=0;calls=0
        while offset<len(raw):
            calls+=1;_need(calls<=1024)
            self.cur.fresh()
            st=self.stage_stat(pins,1,offset);self.stage_rows=(_entry(self.slot.stage.token,st),)
            self.check_inventory(pins,self.stage_rows,self.dest_rows)
            self.cur.transport_fence();n=os.write(self.fd,raw[offset:])
            _need(type(n) is int and 0<n<=len(raw)-offset)
            offset+=n
        self.cur.fresh();st=self.stage_stat(pins,1,len(raw));self.stage_rows=(_entry(self.slot.stage.token,st),)
        self.check_inventory(pins,self.stage_rows,self.dest_rows);os.fsync(self.fd)
        st=self.stage_stat(pins,1,len(raw));self.staged=text._fingerprint(st)
        self.stage_rows=(_entry(self.slot.stage.token,st),)
        self.verify_bytes(pins,raw,1,False,self.stage_rows,self.dest_rows)
        os.fsync(pins.stage.fd);self.mark("STAGED_VERIFIED")

    def verify_bytes(self,pins,raw,links,missing,stage_rows,dest_rows,stage_exception=None,dest_exception=None):
        st=self.stage_stat(pins,links,len(raw),missing);expected=text._fingerprint(st)
        _need(os.lseek(self.fd,0,os.SEEK_SET)==0)
        def fence():
            self.cur.fresh();self.check_inventory(pins,stage_rows,dest_rows,stage_exception,dest_exception)
            _need(text._fingerprint(self.stage_stat(pins,links,len(raw),missing))==expected)
            self.cur.transport_fence()
        verified=_read(self.fd,len(raw),fence)
        fence();_need(verified==raw and hashlib.sha256(verified).hexdigest()==self.slot.intake.content_sha256)

    def same_stage_content(self,st,links):
        fp=text._fingerprint(st);old=self.staged
        _need(old is not None and (fp.dev,fp.ino,fp.uid,fp.mode,fp.size,fp.mtime_ns)==
              (old.dev,old.ino,old.uid,old.mode,old.size,old.mtime_ns) and fp.nlink==links)

    def publish(self,pins,raw):
        s=self.slot;name=s.intake.name;stage=s.stage.token
        self.checked();self.cur.fresh()
        self.check_inventory(pins,self.stage_rows,self.dest_rows)
        self.same_stage_content(self.stage_stat(pins,1,len(raw)),1)
        _missing(pins.dest.fd,name);pins.check()
        self.cur.transport_fence();self.attempted=True;self.mark("LINK_ATTEMPTED")
        try:os.link(stage,name,src_dir_fd=pins.stage.fd,dst_dir_fd=pins.dest.fd,follow_symlinks=False)
        except OSError as exc:
            if exc.errno==errno.EEXIST:
                # A definite exact-name competitor must not be attributed.
                self.cur.fresh()
                own=self.stage_stat(pins,1,len(raw));self.same_stage_content(own,1)
                other=os.stat(name,dir_fd=pins.dest.fd,follow_symlinks=False)
                _need(stat.S_ISREG(other.st_mode) and other.st_nlink==1 and
                      (other.st_dev,other.st_ino)!=(own.st_dev,own.st_ino))
                collision_rows=_plus(self.dest_rows,_entry(name,other))
                snap=pins.transition(pins.dest,collision_rows,adopt=False)
                self.overrides={pins.dest.path:snap};self.dest_rows=collision_rows
                self.collision=True;self.mark("DEFINITE_EEXIST")
                raise _Collision() from None
            raise
        self.mark("LINK_RETURNED")
        st=self.stage_stat(pins,2,len(raw));self.same_stage_content(st,2)
        fp=tree._fingerprint(st);_need(tree._fingerprint(os.stat(name,dir_fd=pins.dest.fd,follow_symlinks=False))==fp)
        rows=_plus(self.dest_rows,_entry(name,st));stage_rows=(_entry(stage,st),)
        pins.transition(pins.dest,rows,(name,fp))
        self.check_inventory(pins,stage_rows,rows,(stage,fp),(name,fp))
        self.final=text._fingerprint(st);self.mark("LINK_TWO_ALIASES_VERIFIED")
        os.fsync(pins.dest.fd)
        self.cur.fresh();self.check_inventory(pins,stage_rows,rows,(stage,fp),(name,fp))
        _need(tree._fingerprint(self.stage_stat(pins,2,len(raw)))==fp)
        self.cur.transport_fence();self.cleanup_attempted=True;self.mark("OWN_STAGE_UNLINK_ATTEMPTED")
        os.unlink(stage,dir_fd=pins.stage.fd);self.cleaned=True
        st=self.stage_stat(pins,1,len(raw),True);self.same_stage_content(st,1)
        finalfp=tree._fingerprint(st)
        _need(tree._fingerprint(os.stat(name,dir_fd=pins.dest.fd,follow_symlinks=False))==finalfp)
        self.dest_rows=tuple(_entry(name,st) if x[0].name==name else x for x in rows)
        # Directory metadata need not change when a different directory's alias
        # is removed; only the known leaf's nlink/ctime transition is allowed.
        pins.transition(pins.stage,())
        self.stage_rows=()
        self.check_inventory(pins,(),self.dest_rows)
        self.final=text._fingerprint(st);self.mark("STAGE_ALIAS_REMOVED")
        os.fsync(self.fd);os.fsync(pins.stage.fd);os.fsync(pins.dest.fd)
        self.verify_bytes(pins,raw,1,True,(),self.dest_rows)
        self.final=text._fingerprint(os.fstat(self.fd))
        self.mark("PUBLISHED_VERIFIED_PENDING_EXIT")

    def cleanup_before_link(self,pins):
        # Never try to clean uncertain stage open or a possible publication.
        if self.uncertain or self.cur.lost or self.attempted and not self.collision:return False
        try:
            self.cur.fresh()
            if not self.stage_attempted:
                # A spent source-only failure needs positive independent
                # currentness AND exact no-publication/no-stage evidence.
                self.check_inventory(pins,(),self.dest_rows)
                _missing(pins.dest.fd,self.slot.intake.name)
                return True
            if self.fd is None or self.stage_id is None or self.cleanup_attempted:return False
            st=self.stage_stat(pins,1)
            rows=(_entry(self.slot.stage.token,st),)
            # If stage creation never verified its initial exact delta, do not
            # adopt arbitrary custody to make cleanup appear safe.
            _need(self.stage_rows and pins.stage.snap==tree._fingerprint(os.fstat(pins.stage.fd)))
            self.check_inventory(pins,rows,self.dest_rows)
            _need(text._fingerprint(self.stage_stat(pins,1))==text._fingerprint(st))
            self.cur.transport_fence();self.cleanup_attempted=True;self.mark("PRELINK_CLEANUP_ATTEMPTED")
            os.unlink(self.slot.stage.token,dir_fd=pins.stage.fd)
            st=self.stage_stat(pins,0,missing=True)
            pins.transition(pins.stage,(),overrides=self.overrides);os.fsync(pins.stage.fd)
            self.cleaned=True;self.stage_rows=()
            self.cur.fresh();self.check_inventory(pins,(),self.dest_rows)
            if not self.collision:_missing(pins.dest.fd,self.slot.intake.name)
            self.mark("OWN_STAGE_CLEANED")
            return True
        except BaseException:return False

    def run(self):
        s=self.slot;result=ImportVerified(s.intake.name,s.intake.leaf.size)
        _platform();self.checked()
        with _pins(s) as pins:
            inv=pins.initial()
            _need(inv==self.approval.preview.inventory and pins.signature()==self.approval.preview.chain)
            self.src_rows,self.stage_rows,self.dest_rows=inv
            self.cur.guard(asdict(result));self.check_inventory(pins,(),self.dest_rows)
            error=False
            with ExitStack() as leafs:
                try:
                    raw=self.read_source(pins,leafs)
                    self.create_stage(pins,leafs,raw)
                    self.publish(pins,raw)
                    self.checked();self.cur.guard(asdict(result))
                    self.check_inventory(pins,(),self.dest_rows)
                    _need(text._fingerprint(self.stage_stat(pins,1,len(raw),True))==self.final)
                    _need(text._fingerprint(os.stat(s.intake.name,dir_fd=pins.dest.fd,follow_symlinks=False))==self.final)
                except BaseException:
                    error=True
                    if self.uncertain or self.cur.lost or not self.cleanup_before_link(pins):self.uncertain=True
            # Positive file close; never reopen a leaf. Inspect retained links.
            if not error:
                _need(text._fingerprint(os.stat(s.intake.name,dir_fd=pins.source.fd,follow_symlinks=False))==s.intake.leaf
                      and text._fingerprint(os.stat(s.intake.name,dir_fd=pins.dest.fd,follow_symlinks=False))==self.final)
                _need(_inventory(pins.stage.fd)==() and _inventory(pins.dest.fd)==self.dest_rows)
                pins.check()
            elif not self.uncertain:
                _need(text._fingerprint(os.stat(s.intake.name,dir_fd=pins.source.fd,follow_symlinks=False))==s.intake.leaf
                      and _inventory(pins.source.fd)==self.src_rows
                      and _inventory(pins.stage.fd)==() and _inventory(pins.dest.fd)==self.dest_rows)
                if not self.collision:_missing(pins.dest.fd,s.intake.name)
                pins.check(self.overrides)
        _finish(self.cur)
        if error:
            if self.uncertain or self.attempted and not self.collision:return ImportUncertain()
            self.mark("HOLD_CONFIRMED")
            return ImportHold("HOLD_COLLISION" if self.collision else "HOLD_PREPUBLICATION")
        self.mark("IMPORTED_VERIFIED")
        return result


def commit_import(owner,slot,consent_authority,approval,p,c,revision,relative_dir,name,*,_transport=None):
    lane=None;token=None;op=None
    try:
        lane,token=_start(owner,slot,(p,c,revision,relative_dir,name),_transport,"confirm",consent_authority,approval)
        _approval_shape(consent_authority,approval,lane)
        op=_Commit(lane,token,consent_authority,approval,_transport)
        result=op.run()
        if type(result) is ImportUncertain:
            op.mark("UNCERTAIN");lane.taint=True
        return result
    except _Collision:
        if op is not None and (op.consumed or op.uncertain or op.attempted):
            op.mark("UNCERTAIN");lane.taint=True;return ImportUncertain()
        return ImportHold("HOLD_COLLISION")
    except BaseException as exc:
        if op is not None and (op.consumed or op.uncertain or op.attempted or isinstance(exc,_CustodyUnknown)):
            op.mark("UNCERTAIN");lane.taint=True;return ImportUncertain()
        return ImportHold()
    finally:
        if lane is not None:_end(lane,token)
