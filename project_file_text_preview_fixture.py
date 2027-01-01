"""One independently authorized synthetic plain-text file, no runtime grant."""
from abc import ABC, abstractmethod
from contextlib import contextmanager
from dataclasses import asdict, dataclass
import hashlib
import os
import stat
import sys
import threading
import weakref

import project_file_tree_fixture as tree
import project_memory_scope as pm

MAX_BYTES = 64 * 1024
_MAX_ATTEMPTS = 128
_LOCK = threading.Lock()
_ACTIVE = weakref.WeakKeyDictionary()
_SPENT = weakref.WeakKeyDictionary()


@dataclass(frozen=True, slots=True)
class LeafFingerprint:
    dev: int
    ino: int
    uid: int
    mode: int
    nlink: int
    size: int
    mtime_ns: int
    ctime_ns: int


@dataclass(frozen=True, slots=True)
class FileTextApproval:
    approval_id: str
    session_id: str
    directory_owner: tree.FileTreeOwner
    directory_approval: tree.FileTreeApproval
    name: str
    leaf: LeafFingerprint
    content_sha256: str


class FileTextOwner(ABC):
    """External cooperating synthetic approval; no production implementation."""
    @abstractmethod
    def approved_file(self) -> FileTextApproval: ...
    @abstractmethod
    def observe_file(self) -> FileTextApproval: ...
    @abstractmethod
    def export_boundary(self) -> pm.FixtureExportBoundary: ...


@dataclass(frozen=True, slots=True)
class FileTextPreview:
    name: str
    size: int
    text: str
    status: str = "SYNTHETIC_FILE_TEXT_ONLY"
    operational_authority: bool = False


@dataclass(frozen=True, slots=True)
class FileTextHold:
    status: str = "HOLD"
    operational_authority: bool = False


def _need(condition):
    if not condition:raise ValueError("HOLD")


def _leaf_shape(leaf,parent):
    _need(type(leaf) is LeafFingerprint
          and all(type(v) is int for v in (leaf.dev,leaf.ino,leaf.uid,leaf.mode,leaf.nlink,
                                           leaf.size,leaf.mtime_ns,leaf.ctime_ns))
          and leaf.dev==parent.dev and leaf.uid==parent.uid==os.geteuid()
          and leaf.dev>=0 and leaf.ino>0 and leaf.ino!=parent.ino
          and 0<=leaf.mode<=0xffff and stat.S_ISREG(leaf.mode)
          and leaf.mode&0o077==0 and leaf.mode&0o7111==0 and leaf.mode&0o400!=0
          and leaf.nlink==1 and 1<=leaf.size<=MAX_BYTES
          and leaf.mtime_ns>=0 and leaf.ctime_ns>=0)


def _shape(owner,a,p,c,revision,relative,name,mode):
    _need(isinstance(owner,FileTextOwner) and not isinstance(owner,tree.FileTreeOwner)
          and type(a) is FileTextApproval
          and isinstance(a.directory_owner,tree.FileTreeOwner)
          and not isinstance(a.directory_owner,FileTextOwner)
          and a.directory_owner is not owner
          and tree._hex(a.approval_id,32) and a.approval_id!="0"*32
          and tree._hex(a.session_id,32) and a.session_id!="0"*32
          and tree._hex(a.content_sha256,64)
          and type(name) is str and type(a.name) is str and name==a.name
          and tree._token(name)==name and name.endswith((".txt",".md")))
    d=a.directory_approval
    tokens,path,base=tree._shape(d,p,c,revision,relative,mode)
    _need(len(tokens)+1<=5 and len("/".join((*tokens,name)).encode("ascii"))<=512
          and len({a.approval_id,a.session_id,d.approval_id,d.generation,p,c})==6)
    _leaf_shape(a.leaf,d.directories[-1])
    return tokens,path,base


def _ordinary(a, http_scope=None):
    d=a.directory_approval
    tree._ordinary(d)
    if http_scope is not None:
        import project_file_text_preview_http as bridge
        _need(bridge._admitted(http_scope,a))
        tree._anchor(d)
        return
    # This detached fixture does not adopt an HTTP presentation/binding.
    _need(not hasattr(d.server,"_project_file_tree_fixture"))
    # Denial-only observation of an already loaded HTTP registry. A
    # removed registered marker must not convert that server to this port.
    http=sys.modules.get("project_file_tree_http")
    if http is not None:
        registered,status=http._registered(d.server)
        _need(registered is None and status==403)
    text_http=sys.modules.get("project_file_text_preview_http")
    if text_http is not None:
        registered,status=text_http._registered(d.server)
        _need(registered is None and status==403 and not text_http._known(d.server))
    _need(not hasattr(d.server,"_project_file_text_preview_fixture"))
    tree._anchor(d)


def _fingerprint(st):
    identity,mode,links,size,mtime,ctime=tree._fingerprint(st)
    return LeafFingerprint(identity.dev,identity.ino,identity.uid,mode,links,size,mtime,ctime)


def _checked_leaf(st,a):
    actual=_fingerprint(st)
    _leaf_shape(actual,a.directory_approval.directories[-1])
    _need(actual==a.leaf)
    return actual


def _read_once(fd,expected,a,http_scope=None):
    # A single bounded content acquisition. Short syscalls are allowed but
    # every byte comes from this exact descriptor; an extra byte or missing
    # EOF refuses. Never read more than the independently approved size+1.
    remaining=expected+1
    data=bytearray()
    while remaining:
        _ordinary(a,http_scope)
        part=os.read(fd,remaining)
        _need(type(part) is bytes and len(part)<=remaining)
        if not part:
            _need(len(data)==expected)
            return bytes(data)
        data.extend(part);remaining-=len(part)
    raise ValueError("HOLD")


def _decode(raw):
    text=raw.decode("utf-8","strict")
    _need(bool(text) and text.encode("utf-8","strict")==raw and "\ufeff" not in text
          and all(ch in "\t\n\r" or not (ord(ch)<32 or 127<=ord(ch)<=159) for ch in text))
    return text


@contextmanager
def _checked_file(owner,approval,project_id,conversation_id,revision,relative_dir,name,*,mode="P",_http_scope=None):
    """Private temporary candidate; only its exact once-only release may pass."""
    pin=None;reservation=None
    try:
        a=approval
        tokens,path,base=_shape(owner,a,project_id,conversation_id,revision,relative_dir,name,mode)
        d=a.directory_approval;directory_owner=a.directory_owner;pin=d.read.pin
        if _http_scope is not None:
            import project_file_text_preview_http as bridge
            _need(bridge._admitted(_http_scope,a,owner=owner))
        reservation=object()
        with _LOCK:
            spent=_SPENT.get(pin,set())
            _need(pin not in _ACTIVE and a.approval_id not in spent and len(spent)<_MAX_ATTEMPTS)
            _ACTIVE[pin]=reservation
        seen_files=[];seen_dirs=[]
        def current():
            _ordinary(a,_http_scope)
            _need(owner.approved_file() is a and directory_owner.approved_tree() is d)
            observed=directory_owner.observe_tree()
            _need(type(observed) is tree.FileTreeApproval and observed is not d
                  and all(observed is not old for old in seen_dirs)
                  and all(getattr(observed,k) is getattr(d,k) for k in
                          ("server","read","lease","verifier","exclusions","stop_latch"))
                  and observed==d and tree._shape(observed,project_id,conversation_id,revision,relative_dir,mode)==(tokens,path,base))
            seen_dirs.append(observed)
            fo=owner.observe_file()
            _need(type(fo) is FileTextApproval and fo is not a
                  and all(fo is not old for old in seen_files)
                  and fo.directory_approval is d and fo.directory_owner is directory_owner
                  and fo.leaf is a.leaf and fo==a
                  and _shape(owner,fo,project_id,conversation_id,revision,relative_dir,name,mode)==(tokens,path,base))
            seen_files.append(fo)
            _need(owner.approved_file() is a and directory_owner.approved_tree() is d)
            store=tree._checked_store(d.read)
            _need(store is d.read.store and store._lease is d.lease
                  and owner.approved_file() is a and directory_owner.approved_tree() is d)
            _ordinary(a,_http_scope)
            with _LOCK:_need(_ACTIVE.get(pin) is reservation)
            return store
        store=current()
        tree._checked_selection(d,store)
        _need(current() is store)
        boundary=owner.export_boundary()
        _need(directory_owner.export_boundary() is boundary and pm._boundary_bound(boundary))
        pm._guard_record({"name":name},boundary)
        def owner_fence():
            _need(current() is store and owner.export_boundary() is boundary
                  and directory_owner.export_boundary() is boundary and pm._boundary_bound(boundary))
            _need(current() is store)
        owner_fence()
        with tree._pinned(d,tokens,path,base) as (parent,recheck):
            tree._exact_child(parent,name)
            _checked_leaf(os.stat(name,dir_fd=parent,follow_symlinks=False),a)
            owner_fence()
            # Exact last metadata check before opening; no ambient reopen.
            recheck(aliases=True);tree._exact_child(parent,name)
            _checked_leaf(os.stat(name,dir_fd=parent,follow_symlinks=False),a)
            _ordinary(a,_http_scope)
            with _LOCK:
                _need(_ACTIVE.get(pin) is reservation)
                spent=_SPENT.setdefault(pin,set())
                _need(a.approval_id not in spent and len(spent)<_MAX_ATTEMPTS)
                spent.add(a.approval_id)  # deny retry even on open/read/close loss
            fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=parent)
            try:
                def leaf_fence(*,aliases=False):
                    recheck(aliases=aliases)
                    if aliases:
                        tree._exact_child(parent,name)
                        recheck()
                    _checked_leaf(os.fstat(fd),a)
                    _checked_leaf(os.stat(name,dir_fd=parent,follow_symlinks=False),a)
                leaf_fence()
                _ordinary(a,_http_scope)
                raw=_read_once(fd,a.leaf.size,a,_http_scope)
                leaf_fence()
                _need(len(raw)==a.leaf.size and hashlib.sha256(raw).hexdigest()==a.content_sha256)
                text=_decode(raw)
                owner_fence()
                leaf_fence(aliases=True)
                result=FileTextPreview(name,len(raw),text)
                pm._guard_record(asdict(result),boundary)
                owner_fence()
                # Preserve the second checked exit in the direct port; HTTP
                # also checks it before export and repeats it at release.
                if _http_scope is not None:
                    tree._checked_selection(d,store)
                    owner_fence()
                leaf_fence(aliases=True)
                _ordinary(a,_http_scope)
                active=True;used=False
                def release(candidate):
                    nonlocal used
                    if not active or used:return False
                    used=True
                    try:
                        _need(candidate is result and type(candidate) is FileTextPreview
                              and candidate.name==name and candidate.size==len(raw)
                              and candidate.text.encode("utf-8","strict")==raw
                              and candidate.status=="SYNTHETIC_FILE_TEXT_ONLY"
                              and candidate.operational_authority is False
                              and hashlib.sha256(raw).hexdigest()==a.content_sha256)
                        owner_fence()
                        tree._checked_selection(d,store)
                        owner_fence()
                        if _http_scope is not None:
                            # HTTP release must not rely on the selected
                            # root/approval readback BEFORE the last owner
                            # callbacks. Confirm the same scope again, then
                            # check the original open leaf/link, never read
                            # file bytes a second time.
                            _need(owner.export_boundary() is boundary
                                  and directory_owner.export_boundary() is boundary
                                  and pm._boundary_bound(boundary)
                                  and owner.approved_file() is a
                                  and directory_owner.approved_tree() is d)
                            tree._checked_selection(d,store)
                            _need(pm._boundary_bound(boundary))
                        _ordinary(a,_http_scope)
                        leaf_fence(aliases=True)
                        return True
                    except Exception:return False
                try:yield result,release
                finally:active=False
            finally:os.close(fd)
            # Close loss never releases a result. While the parent is
            # still pinned, also check the leaf link after positive close.
            _checked_leaf(os.stat(name,dir_fd=parent,follow_symlinks=False),a)
            recheck()
        _ordinary(a,_http_scope)
    finally:
        if pin is not None and reservation is not None:
            with _LOCK:
                if _ACTIVE.get(pin) is reservation:del _ACTIVE[pin]


def preview(owner,approval,project_id,conversation_id,revision,relative_dir,name,*,mode="P"):
    """Read exactly one approved file; positive only after checked close."""
    try:
        with _checked_file(owner,approval,project_id,conversation_id,revision,relative_dir,name,mode=mode) as (result,release):
            _need(release(result) is True)
        return result
    except Exception:return FileTextHold()
