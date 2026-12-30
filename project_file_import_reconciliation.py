"""One independent read-only observation of a retained synthetic import witness.

No import, cleanup, permission transfer, repair, adoption or restart recovery.
"""
from abc import ABC, abstractmethod
from contextlib import ExitStack
from dataclasses import dataclass, field, asdict
import hashlib
import math
import os
from pathlib import Path
import stat
import threading
import time

import project_file_import_fixture as imp
import project_file_tree_fixture as tree
import project_file_text_preview_fixture as text
import project_memory_scope as pm

_need=imp._need
MAX_PINS=32
_LOCK=threading.Lock()
_BOUND={}


@dataclass(frozen=True, slots=True)
class ReconciliationPermit:
    read_id: str
    lane: imp._Lane=field(repr=False)
    slot: imp.ImportSlot=field(repr=False)
    import_owner: imp.ImportFixtureOwner=field(repr=False)
    preview: imp._PreviewWitness=field(repr=False)
    witness: imp._Witness=field(repr=False)
    tainted: bool
    # Current independent host observations, never inferred from caller paths.
    stage_parent: tuple=field(repr=False)
    destination_parent: tuple=field(repr=False)
    leaf_kind: str
    leaf: text.LeafFingerprint|None=field(repr=False)
    expected_sha256: str=field(repr=False)
    issued_at: float
    expires_at: float


class ReconciliationOwner(ABC):
    """Separate trusted fixture-side A2 authority; no production implementation."""
    @abstractmethod
    def approved_read(self) -> ReconciliationPermit: ...
    @abstractmethod
    def observe_read(self) -> ReconciliationPermit: ...
    @abstractmethod
    def export_boundary(self) -> pm.FixtureExportBoundary: ...


@dataclass(frozen=True, slots=True)
class ReconciliationObservation:
    status: str
    operational_authority: bool=False


@dataclass(frozen=True, slots=True)
class ReconciliationHold:
    status: str="UNKNOWN_HOLD"
    operational_authority: bool=False


@dataclass
class _Reservation:
    owner: ReconciliationOwner
    permit: ReconciliationPermit
    active: object|None=None
    spent: bool=False


def _original(p):
    """Only original live in-memory terminal lane; never register/adopt it."""
    s=p.slot;d=s.directory_approval;l=p.lane
    with imp._LOCK:
        _need(imp._BOUND.get(d.read.pin) is l and type(l) is imp._Lane
              and l.owner is p.import_owner and l.slot is s and l.preview is p.preview
              and l.witness is p.witness and l.spent is True and l.taint is p.tainted
              and l.active is None and type(l.sequence) is int and l.sequence==p.preview.sequence)
    _need(type(p.witness) is imp._Witness and p.witness.slot is s
          and type(p.witness.approval) is imp.ImportApproval
          and p.witness.approval.slot is s and p.witness.approval.preview is p.preview
          and type(p.preview) is imp._PreviewWitness and p.preview.slot is s
          and p.witness.approval.preview_sha256==p.preview.metadata_sha256
          and p.witness.approval.source_sha256==p.expected_sha256==s.intake.content_sha256
          and p.witness.approval.dest_absent is True)


def _leaf(p,links):
    f=p.leaf;s=p.slot;w=p.witness
    _need(type(f) is text.LeafFingerprint and type(links) is int
          and all(type(getattr(f,k)) is int for k in ("dev","ino","uid","mode","nlink","size","mtime_ns","ctime_ns"))
          and f.dev==s.stage.identity.dev and f.uid==s.stage.identity.uid
          and f.ino>0 and stat.S_ISREG(f.mode) and stat.S_IMODE(f.mode)==0o600
          and f.size==s.intake.leaf.size and 1<=f.size<=text.MAX_BYTES and f.nlink==links
          and (f.dev,f.ino,f.uid)==w.stage_identity)
    old=w.stage_fingerprint
    _need(type(old) is text.LeafFingerprint and old.nlink==1
          and (f.dev,f.ino,f.uid,f.mode,f.size,f.mtime_ns)==
              (old.dev,old.ino,old.uid,old.mode,old.size,old.mtime_ns)
          and f.ino!=s.intake.leaf.ino)


def _plan(p):
    """Classification only from the retained immutable A1 phase and permit.

    The physical observation below must independently prove the exact case.
    Never classify an attempted but absent link, unrecorded competitor, or
    ambiguous cleanup as no publication.
    """
    w=p.witness
    _need(type(w.publication_attempted) is bool and type(w.cleanup_attempted) is bool
          and type(p.tainted) is bool)
    if w.phase=="IMPORTED_VERIFIED" or (w.phase=="UNCERTAIN" and w.last_phase=="PUBLISHED_VERIFIED_PENDING_EXIT"):
        _need((w.phase=="IMPORTED_VERIFIED" and not p.tainted or w.phase=="UNCERTAIN" and p.tainted)
              and w.last_phase=="PUBLISHED_VERIFIED_PENDING_EXIT"
              and w.publication_attempted and w.cleanup_attempted and p.leaf_kind=="DESTINATION"
              and type(w.destination) is text.LeafFingerprint and p.leaf==w.destination)
        _leaf(p,1)
        return ("OBSERVED_VERIFIED_PUBLICATION",True,True)
    if (w.phase=="UNCERTAIN" and p.tainted and w.publication_attempted
            and not w.cleanup_attempted and w.last_phase in ("LINK_ATTEMPTED","LINK_RETURNED","LINK_TWO_ALIASES_VERIFIED")):
        _need(p.leaf_kind=="STAGE" and (w.destination is None or w.destination==p.leaf))
        _leaf(p,2)
        return ("OBSERVED_PARTIAL_PUBLICATION",True,True)
    if not w.publication_attempted and w.destination is None:
        if (w.phase=="UNCERTAIN" and p.tainted and w.last_phase=="STAGED_VERIFIED"
                and not w.cleanup_attempted):
            _need(p.leaf_kind=="STAGE" and p.leaf==w.stage_fingerprint)
            _leaf(p,1)
            return ("OBSERVED_NO_OWN_PUBLICATION",True,False)
        if (w.phase=="UNCERTAIN" and p.tainted or w.phase=="HOLD_CONFIRMED" and not p.tainted):
            if (w.last_phase=="SOURCE_OPEN" and not w.cleanup_attempted
                    and w.stage_identity is None and w.stage_fingerprint is None):
                _need(p.leaf_kind=="NONE" and p.leaf is None)
                return ("OBSERVED_NO_OWN_PUBLICATION",False,False)
            if (w.phase=="HOLD_CONFIRMED" and w.last_phase=="OWN_STAGE_CLEANED"
                    and w.cleanup_attempted and w.stage_identity is not None):
                _need(p.leaf_kind=="NONE" and p.leaf is None)
                return ("OBSERVED_NO_OWN_PUBLICATION",True,False)
    raise ValueError("HOLD")


def _parent_shape(value,identity):
    _need(type(value) is tuple and len(value)==6 and value[0]==identity
          and type(value[0]) is tree.DirectoryIdentity
          and all(type(x) is int for x in value[1:])
          and stat.S_ISDIR(value[1]) and stat.S_IMODE(value[1])==0o700
          and value[2]>0 and value[3]>=0)


def _shape(owner,p,args):
    _need(isinstance(owner,ReconciliationOwner) and not isinstance(owner,(
        imp.ImportFixtureOwner,imp.ImportConsentAuthority,tree.FileTreeOwner,text.FileTextOwner))
        and type(p) is ReconciliationPermit and type(p.slot) is imp.ImportSlot
        and type(p.lane) is imp._Lane and type(p.preview) is imp._PreviewWitness
        and type(p.witness) is imp._Witness and type(p.witness.approval) is imp.ImportApproval)
    s=p.slot;d=s.directory_approval
    imp._shape(p.import_owner,s,*args)
    _need(imp._hex_id(p.read_id) and p.read_id not in {s.slot_id,s.session_id,s.custody.namespace_id,
        d.generation,d.approval_id,d.project_id,d.conversation_id,p.witness.approval.approval_id}
        and tree._hex(p.expected_sha256,64) and p.expected_sha256==s.intake.content_sha256
        and type(p.tainted) is bool and type(p.leaf_kind) is str
        and p.leaf_kind in ("NONE","STAGE","DESTINATION")
        and type(p.issued_at) is float and type(p.expires_at) is float
        and math.isfinite(p.issued_at) and math.isfinite(p.expires_at)
        and p.preview.observed_at<=p.witness.approval.issued_at<=p.issued_at<=time.monotonic()<p.expires_at<=p.issued_at+120)
    _parent_shape(p.stage_parent,s.stage.identity)
    _parent_shape(p.destination_parent,d.directories[-1])
    _original(p)
    return _plan(p)


def _bind_fixture(owner,permit):
    """Trusted independent injection, not callable from HTTP or A1."""
    _need(type(permit) is ReconciliationPermit and type(permit.slot) is imp.ImportSlot)
    _shape(owner,permit,imp._scope_args(permit.slot))
    pin=permit.slot.directory_approval.read.pin
    with _LOCK:
        _need(pin not in _BOUND and len(_BOUND)<MAX_PINS)
        _need(all(x.permit.read_id!=permit.read_id for x in _BOUND.values()))
        _BOUND[pin]=_Reservation(owner,permit)


def retire_disposed_fixture(pin):
    """Trusted disposal only; no reset while original fixture or DB survives."""
    _need(type(pin) is tree.host.FixturePin and pin._failed
          and tree.host._BOUNDED_FIXTURES.get(pin.identity.database) is None)
    with imp._LOCK:_need(pin not in imp._BOUND)
    try:Path(pin.identity.database).lstat()
    except FileNotFoundError:pass
    else:raise ValueError("HOLD")
    with _LOCK:
        entry=_BOUND.get(pin);_need(type(entry) is _Reservation and entry.active is None)
        del _BOUND[pin]


def _reserve(owner,p):
    pin=p.slot.directory_approval.read.pin
    with _LOCK:
        entry=_BOUND.get(pin)
        _need(type(entry) is _Reservation and entry.owner is owner and entry.permit is p
              and not entry.spent and entry.active is None)
        entry.spent=True;entry.active=object()
        return entry,entry.active


class _Current:
    def __init__(self,owner,p,entry,token,transport=None):
        self.owner=owner;self.p=p;self.entry=entry;self.token=token
        self.boundary=None;self.seen=[];self.slots=[];self.trees=[];self.transport=transport

    def registered(self):
        p=self.p;pin=p.slot.directory_approval.read.pin
        with _LOCK:
            _need(_BOUND.get(pin) is self.entry and self.entry.owner is self.owner
                  and self.entry.permit is p and self.entry.active is self.token and self.entry.spent is True)
        _original(p)
        imp._transport_check(p.slot,self.transport,"reconcile",self.owner,approval=p)

    def metadata_current(self):
        # Callback-free final metadata fence. Original last owner/lease
        # observation must already have been made before physical recheck.
        p=self.p;s=p.slot;d=s.directory_approval;pin=d.read.pin
        self.registered();_shape(self.owner,p,imp._scope_args(s));imp._detached(d);tree._ordinary(d)
        tree.host._require_policy_owner(d.lease.db,pin)
        _need(str(d.lease.db)==d.pin_identity.database and pm._boundary_bound(self.boundary))
        raw=tree.host._anchor_bytes(d.lease.db)
        _need(hashlib.sha256(raw).hexdigest()==d.anchor_sha256 and tree.host._decode_anchor(raw)==d.pair)
        self.registered()

    def fresh(self):
        p=self.p;s=p.slot;d=s.directory_approval;io=p.import_owner;do=s.directory_owner
        self.registered();_shape(self.owner,p,imp._scope_args(s));imp._ordinary(s)
        _need(self.owner.approved_read() is p and io.approved_slot() is s and do.approved_tree() is d)
        r=self.owner.observe_read();u=io.observe_slot();v=do.observe_tree()
        _need(type(r) is ReconciliationPermit and r is not p and r==p
              and all(r is not old for old in self.seen)
              and all(getattr(r,k) is getattr(p,k) for k in ("lane","slot","import_owner","preview","witness"))
              and type(u) is imp.ImportSlot and u is not s and u==s and all(u is not old for old in self.slots)
              and all(getattr(u,k) is getattr(s,k) for k in ("directory_owner","directory_approval","intake","stage","custody"))
              and type(v) is tree.FileTreeApproval and v is not d and v==d and all(v is not old for old in self.trees)
              and all(getattr(v,k) is getattr(d,k) for k in ("server","read","lease","verifier","exclusions","stop_latch")))
        self.seen.append(r);self.slots.append(u);self.trees.append(v)
        imp._shape(io,u,*imp._scope_args(s));tree._shape(v,*imp._scope_args(s)[:4],"P")
        store=tree._checked_store(d.read)
        boundary=self.owner.export_boundary()
        _need(store is d.read.store and store._lease is d.lease
              and io.export_boundary() is boundary and do.export_boundary() is boundary
              and pm._boundary_bound(boundary))
        if self.boundary is None:self.boundary=boundary
        _need(self.boundary is boundary and self.owner.approved_read() is p
              and io.approved_slot() is s and do.approved_tree() is d)
        self.metadata_current()
        return store

    def checked(self):
        store=self.fresh()
        tree._checked_selection(self.p.slot.directory_approval,store)
        _need(self.fresh() is store)


def _physical(p,pins,plan,fd=None):
    """Use retained descriptors; compare only phase-justified inventory delta."""
    s=p.slot;status,stage_changed,dest_changed=plan
    old=p.preview.chain;actual=pins.signature()
    _need(type(old) is tuple and len(old)==len(actual))
    stage_path=str(pins.stage.path);dest_path=str(pins.dest.path)
    allowed={stage_path:p.stage_parent,dest_path:p.destination_parent}
    for (old_path,old_fp),(path,fp) in zip(old,actual):
        _need(old_path==path)
        permitted=(path==stage_path and stage_changed or path==dest_path and dest_changed)
        if path in allowed:_need(fp==allowed[path])
        if permitted:_need(fp[:3]==old_fp[:3])
        else:_need(fp==old_fp)
    src,stage,dest=p.preview.inventory
    _need(stage==())
    pins.check()
    source=os.stat(s.intake.name,dir_fd=pins.source.fd,follow_symlinks=False)
    _need(text._fingerprint(source)==s.intake.leaf
          and imp._inventory(pins.source.fd)==src== (imp._entry(s.intake.name,source),))
    own_stage=None;own_dest=None
    if p.leaf_kind=="STAGE":
        own_stage=os.stat(s.stage.token,dir_fd=pins.stage.fd,follow_symlinks=False)
        _need(text._fingerprint(own_stage)==p.leaf)
    else:imp._missing(pins.stage.fd,s.stage.token)
    if dest_changed:
        own_dest=os.stat(s.intake.name,dir_fd=pins.dest.fd,follow_symlinks=False)
        _need(text._fingerprint(own_dest)==p.leaf)
    else:imp._missing(pins.dest.fd,s.intake.name)
    stage_rows=() if own_stage is None else (imp._entry(s.stage.token,own_stage),)
    dest_rows=dest if own_dest is None else imp._plus(dest,imp._entry(s.intake.name,own_dest))
    stage_exception=(s.stage.token,tree._fingerprint(own_stage)) if own_stage is not None and p.leaf.nlink==2 else None
    dest_exception=(s.intake.name,tree._fingerprint(own_dest)) if own_dest is not None and p.leaf.nlink==2 else None
    _need(imp._inventory(pins.stage.fd,stage_exception)==stage_rows
          and imp._inventory(pins.dest.fd,dest_exception)==dest_rows)
    if fd is not None:_need(text._fingerprint(os.fstat(fd))==p.leaf)
    pins.check()


def reconcile(owner,permit,project_id,conversation_id,revision,relative_dir,name,*,_transport=None):
    """Fixed status only. A single spent A2 attempt, never an import receipt."""
    entry=None;token=None
    try:
        p=permit;plan=_shape(owner,p,(project_id,conversation_id,revision,relative_dir,name))
        imp._transport_check(p.slot,_transport,"reconcile",owner,approval=p)
        if _transport is not None:
            _need(imp.sys.modules["project_file_import_http"]._enter_core(p.slot,_transport,"reconcile",owner,approval=p))
        entry,token=_reserve(owner,p);current=_Current(owner,p,entry,token,_transport)
        s=p.slot;result=ReconciliationObservation(plan[0])
        current.checked()
        pm._guard_record({"name":name},current.boundary);current.fresh()
        with imp._pins(s) as pins:
            _physical(p,pins,plan)
            with ExitStack() as leafs:
                fd=None
                if p.leaf_kind!="NONE":
                    parent,leaf=(pins.stage,s.stage.token) if p.leaf_kind=="STAGE" else (pins.dest,name)
                    current.fresh();_physical(p,pins,plan)
                    if _transport is not None:current.registered()
                    fd=os.open(leaf,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=parent.fd)
                    leafs.callback(imp._close_checked,fd)
                    _need(text._fingerprint(os.fstat(fd))==p.leaf)
                    def fence():
                        current.fresh();_physical(p,pins,plan,fd)
                        if _transport is not None:current.registered()
                    fence()
                    raw=imp._read(fd,p.leaf.size,fence)
                    fence();_need(hashlib.sha256(raw).hexdigest()==p.expected_sha256)
                    decoded=text._decode(raw)
                    _need(pm._boundary_bound(current.boundary) and current.boundary.checked_text(decoded)==decoded)
                    current.fresh();_physical(p,pins,plan,fd)
                pm._guard_record(asdict(result),current.boundary)
                current.checked();_physical(p,pins,plan,fd)
            _physical(p,pins,plan)
        current.metadata_current()
        return result
    except BaseException:
        return ReconciliationHold()
    finally:
        if entry is not None:
            with _LOCK:
                if entry.active is token:entry.active=None
