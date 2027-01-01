"""Private POSIX fixture-only directory metadata. No file content or authority."""
from abc import ABC, abstractmethod
from contextlib import ExitStack, contextmanager
from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import PurePosixPath, Path
import re
import stat
import threading

import execution_authority as authority
import restricted_policy
import security_state as host
import stop_signal
import project_mission_handoff as hand
import project_memory_scope as pm
from project_scope import RootProof, _proof, _id, _revision
from project_read_only_http import _FixtureReadBinding, _checked_store
from project_native_transaction_owner import ProtectedFixtureStore, _ProtectedLease
from http_routes import file_tree_token, file_tree_tokens

MAX_ENTRIES = 128
MAX_BYTES = 32768
MAX_SIZE = 2**53-1
_MARKERS = (
    "_adaptive_budget_preview_fixture","_project_mission_handoff_fixture",
    "_project_mission_handoff_read_permit","_project_mission_execution_fixture",
    "_project_mission_execution_http_fixture","_project_mission_execution_http_read_permit",
    "_project_mission_software_http_fixture","_project_mission_software_http_read_permit",
    "_project_mission_research_http_fixture","_project_mission_research_http_read_permit",
    "_project_mission_pump_http_fixture","_project_mission_pump_http_read_permit",
    "_project_pump_input_fixture","_project_pump_input_read_permit",
    "_project_pump_input_http_fixture","_project_pump_input_http_read_permit")


@dataclass(frozen=True, slots=True)
class DirectoryIdentity:
    dev: int
    ino: int
    uid: int


@dataclass(frozen=True, slots=True)
class FileTreeApproval:
    approval_id: str
    server: object
    read: _FixtureReadBinding
    lease: object
    pin_identity: host.FixtureIdentity
    generation: str
    verifier: object
    exclusions: tuple
    stop_latch: object
    project_id: str
    conversation_id: str
    revision: int
    pair: host.SnapshotPair
    anchor_sha256: str
    root: RootProof
    relative_dir: str
    directories: tuple[DirectoryIdentity, ...]
    mode: str = "P"


class FileTreeOwner(ABC):
    """External cooperating fixture authority; no production implementation."""
    @abstractmethod
    def approved_tree(self) -> FileTreeApproval: ...
    @abstractmethod
    def observe_tree(self) -> FileTreeApproval: ...
    @abstractmethod
    def export_boundary(self) -> pm.FixtureExportBoundary: ...


@dataclass(frozen=True, slots=True)
class FileEntry:
    name: str
    kind: str
    size: int


@dataclass(frozen=True, slots=True)
class FileTree:
    entries: tuple[FileEntry, ...]
    status: str = "SYNTHETIC_FILE_METADATA_ONLY"
    operational_authority: bool = False


@dataclass(frozen=True, slots=True)
class FileTreeHold:
    status: str = "HOLD"
    operational_authority: bool = False


def _need(condition):
    if not condition:raise ValueError("HOLD")


def _hex(value,n):
    return type(value) is str and re.fullmatch(r"[a-f0-9]{"+str(n)+"}",value) is not None


def _token(value):
    return file_tree_token(value)


def _tokens(relative):
    return file_tree_tokens(relative)


def _identity(st):
    return DirectoryIdentity(st.st_dev,st.st_ino,st.st_uid)


def _valid_identity(i):
    return (type(i) is DirectoryIdentity and all(type(v) is int for v in (i.dev,i.ino,i.uid))
            and i.dev>=0 and i.ino>0 and i.uid>=0)


def _object(i):
    return f"posix:{i.dev}:{i.ino}:{i.uid}"


def _shape(a,p,c,revision,relative,mode):
    _need(os.name=="posix" and os.geteuid()!=0 and type(a) is FileTreeApproval
          and type(mode) is str and mode=="P" and type(a.mode) is str and a.mode=="P"
          and _id(p)==_id(a.project_id) and _id(c)==_id(a.conversation_id)
          and _revision(revision)==_revision(a.revision)
          and type(relative) is str and type(a.relative_dir) is str and relative==a.relative_dir
          and _hex(a.approval_id,32) and a.approval_id!="0"*32
          and _hex(a.generation,32) and a.generation!="0"*32
          and len({a.approval_id,a.generation,p,c})==4)
    tokens=_tokens(relative)
    _need(type(a.read) is _FixtureReadBinding and type(a.read.store) is ProtectedFixtureStore
          and type(a.read.pin) is host.FixturePin and type(a.lease) is _ProtectedLease
          and type(a.pin_identity) is host.FixtureIdentity
          and type(a.pair) is host.SnapshotPair and _hex(a.pair.ledger_sha256,64)
          and _hex(a.pair.metadata_sha256,64) and _hex(a.anchor_sha256,64)
          and type(a.stop_latch) is threading.Event and type(a.root) is RootProof
          and type(a.directories) is tuple and len(a.directories)==len(tokens)+1
          and all(_valid_identity(i) for i in a.directories)
          and len(set(a.directories))==len(a.directories)
          and all(i.uid==os.geteuid() and i.dev==a.directories[0].dev for i in a.directories))
    root=_proof(a.root)
    _need(type(a.pin_identity.profile) is str and len(a.pin_identity.profile)<=4096)
    profile=PurePosixPath(a.pin_identity.profile)
    base=profile.parent
    path=PurePosixPath(root.canonical_path)
    _need(profile.is_absolute() and profile.name=="profile" and ".." not in profile.parts
          and re.fullmatch(r"nz556-[A-Za-z0-9_-]{1,80}",base.name) is not None
          and str(profile)==a.pin_identity.profile
          and a.pin_identity.workspace==str(profile/"workspace")
          and a.pin_identity.database==str(profile/"workspace"/"studio.sqlite")
          and path.is_absolute() and str(path)==root.canonical_path
          and path.parent==base/"projects" and _token(path.name)==path.name
          and root.canonical_key==root.canonical_path and root.object_identity==_object(a.directories[0])
          and root.ancestor_keys==tuple(str(v) for v in reversed(path.parents))
          and type(a.exclusions) is tuple and 1<=len(a.exclusions)<=128
          and any(type(e) is RootProof and e.canonical_path==str(profile) for e in a.exclusions))
    return tokens,path,base


def _ordinary(a):
    s=a.server;store=a.read.store;pin=a.read.pin
    _need(s is not None and not getattr(s,"_closing",False)
          and getattr(s,"_project_read_only_fixture",None) is a.read
          and not hand.isolated_server(s) and not any(hasattr(s,k) for k in _MARKERS)
          and restricted_policy.RESTRICTED_SESSION is True
          and authority.RESTRICTED_SESSION is True and restricted_policy.OFFLINE_DEMO is False
          and authority._STOP is a.stop_latch and pin._stop_latch is a.stop_latch
          and not a.stop_latch.is_set()
          and type(pin.mode) is int and pin.mode==2 and not pin._failed
          and pin.metadata_policy==host.PROJECT_METADATA_BOUNDS_V1
          and pin.identity==a.pin_identity and store._lease is a.lease
          and a.lease.integrity is pin and store._verifier is a.verifier
          and a.verifier is not None and store._exclusions is a.exclusions
          and not pin.metadata_stop_observed()
          and not stop_signal.requested(Path(pin.identity.workspace)))


def _anchor(a):
    _need(hashlib.sha256(host._anchor_bytes(a.lease.db)).hexdigest()==a.anchor_sha256)


def _checked_selection(a,store):
    with store._transaction():
        db=store._conn
        _need(type(db) is host.HostConnection and db._before==a.pair
              and db.execute("PRAGMA query_only").fetchone()==(1,)
              and db.execute("SELECT stopped FROM control WHERE singleton=1").fetchone()==(0,))
        summary=store._owned(a.project_id,a.conversation_id)
        _need(summary.revision==a.revision)
        row=store._scope(a.project_id)
        _need(row[2:]==(a.root.canonical_path,a.root.canonical_key,a.root.object_identity))
        # Confirm actual fresh complete root proof, not a string or old cached anchor.
        fresh=store._recheck(RootProof(row[2],row[3],row[4],(),(),"ANCHOR_ONLY"))
        _need(fresh==a.root)
    _anchor(a)


def _fingerprint(st):
    return (_identity(st),st.st_mode,st.st_nlink,st.st_size,st.st_mtime_ns,st.st_ctime_ns)


def _directory_stat(st,expected,private):
    identity=_identity(st)
    _need(_valid_identity(identity) and stat.S_ISDIR(st.st_mode)
          and (expected is None or identity==expected)
          and (not private or (st.st_uid==os.geteuid() and st.st_mode&0o077==0)))
    return identity


def _entries(fd):
    """Incremental bounded one-level metadata; 129th is rejected before stat."""
    rows=[];names=set()
    with os.scandir(fd) as it:
        for index,entry in enumerate(it):
            _need(index<MAX_ENTRIES)
            name=_token(entry.name)
            lower=name.lower()
            _need(lower not in names);names.add(lower)
            st=os.stat(name,dir_fd=fd,follow_symlinks=False)
            _need(st.st_dev==os.fstat(fd).st_dev and st.st_uid==os.geteuid() and st.st_ino>0)
            if stat.S_ISDIR(st.st_mode):
                _directory_stat(st,None,True);row=FileEntry(name,"DIRECTORY",0)
            else:
                _need(stat.S_ISREG(st.st_mode) and st.st_nlink==1
                      and type(st.st_size) is int and 0<=st.st_size<=MAX_SIZE)
                row=FileEntry(name,"FILE",st.st_size)
            rows.append((row,_fingerprint(st)))
    return tuple(sorted(rows,key=lambda x:x[0].name))


def _exact_child(fd,token):
    # No parent rows/metadata projected; check ambiguity of the explicit
    # path component only, with the same bounded incremental rule.
    aliases=[]
    with os.scandir(fd) as it:
        for i,entry in enumerate(it):
            _need(i<MAX_ENTRIES)
            if entry.name.lower()==token.lower():aliases.append(entry.name)
    _need(aliases==[token])


@contextmanager
def _pinned(a,tokens,path,base):
    # The existing safe_artifacts._directory yields only the last descriptor.
    # This narrow adapter keeps all ancestors for actual link readback.
    flags=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW
    nodes=tuple(reversed(path.parents))+(path,)
    root_index=len(nodes)-1
    base_index=nodes.index(base)
    object_ids=a.root.ancestor_identities+(a.root.object_identity,)
    fds=[];snap=[];edges=[]
    with ExitStack() as stack:
        for i,node in enumerate(nodes):
            parent=fds[-1] if fds else None
            name=node.name if parent is not None else "/"
            pre=os.stat(name,dir_fd=parent,follow_symlinks=False) if parent is not None else os.stat(name,follow_symlinks=False)
            identity=_directory_stat(pre,None,i>=base_index)
            _need(_object(identity)==object_ids[i])
            if i>=base_index:_need(identity.dev==a.directories[0].dev)
            fd=os.open(name,flags,dir_fd=parent) if parent is not None else os.open(name,flags)
            stack.callback(os.close,fd)
            actual=os.fstat(fd);_need(_directory_stat(actual,identity,i>=base_index)==identity)
            _need(_fingerprint(actual)==_fingerprint(pre))
            fds.append(fd);snap.append(_fingerprint(actual));edges.append(name)
        _need(_identity(os.fstat(fds[-1]))==a.directories[0])
        for i,token in enumerate(tokens):
            parent=fds[-1];_exact_child(parent,token)
            pre=os.stat(token,dir_fd=parent,follow_symlinks=False)
            _directory_stat(pre,a.directories[i+1],True)
            fd=os.open(token,flags,dir_fd=parent);stack.callback(os.close,fd)
            actual=os.fstat(fd)
            _directory_stat(actual,a.directories[i+1],True)
            _need(_fingerprint(actual)==_fingerprint(pre))
            fds.append(fd);snap.append(_fingerprint(actual));edges.append(token)
        def recheck(*,aliases=False):
            for i,(fd,old,name) in enumerate(zip(fds,snap,edges)):
                current=os.fstat(fd)
                link=os.stat(name,dir_fd=fds[i-1],follow_symlinks=False) if i else os.stat("/",follow_symlinks=False)
                _directory_stat(current,old[0],i>=base_index)
                _directory_stat(link,old[0],i>=base_index)
                # Volatile global ancestor timestamps are not fixture state;
                # all private fixture directories retain full fingerprints.
                if i>=base_index:_need(_fingerprint(current)==old==_fingerprint(link))
                else:_need(current.st_mode==link.st_mode==old[1])
                if aliases and i>root_index:_exact_child(fds[i-1],name)
        recheck()
        yield fds[-1],recheck


@contextmanager
def _checked_tree(owner,approval,project_id,conversation_id,revision,relative_dir="",*,mode="P",_server_current=None):
    """Temporary checked candidate, one release while original descriptors live.
    The private caller may not send positive bytes unless release returns True.
    """
    a=approval
    tokens,path,base=_shape(a,project_id,conversation_id,revision,relative_dir,mode)
    _need(isinstance(owner,FileTreeOwner))
    observations=[]
    def external():
        if _server_current is not None:_need(_server_current() is True)
    def current():
        external()
        _ordinary(a)
        _need(owner.approved_tree() is a)
        obs=owner.observe_tree()
        _need(type(obs) is FileTreeApproval and obs is not a
              and all(obs is not x for x in observations)
              and all(getattr(obs,k) is getattr(a,k) for k in
                      ("server","read","lease","verifier","exclusions","stop_latch"))
              and obs==a and _shape(obs,project_id,conversation_id,revision,relative_dir,mode)==(tokens,path,base))
        observations.append(obs)
        _need(owner.approved_tree() is a)
        store=_checked_store(a.read)
        _need(store is a.read.store and owner.approved_tree() is a)
        _ordinary(a);_anchor(a);external()
        return store
    store=current()
    _checked_selection(a,store)
    _need(current() is store)
    boundary=owner.export_boundary()
    _need(pm._boundary_bound(boundary) and current() is store)
    with _pinned(a,tokens,path,base) as (fd,recheck):
        first=_entries(fd);recheck()
        _need(current() is store)
        _checked_selection(a,store)
        _need(current() is store and owner.export_boundary() is boundary)
        result=FileTree(tuple(row for row,_ in first))
        value=asdict(result)
        _need(len(json.dumps(value,ensure_ascii=True,separators=(",",":"),allow_nan=False).encode("ascii"))<=MAX_BYTES)
        for row in result.entries:pm._guard_record({"name":row.name},boundary)
        pm._guard_record(value,boundary)
        active=True;used=False;released=False
        def release(candidate):
            nonlocal used,released
            if not active or used:return False
            used=True
            try:
                _need(candidate is result and candidate==FileTree(tuple(row for row,_ in first)))
                _need(current() is store and owner.export_boundary() is boundary and pm._boundary_bound(boundary))
                _checked_selection(a,store)
                _need(current() is store)
                recheck(aliases=True)
                _need(_entries(fd)==first)
                _need(current() is store)
                if _server_current is not None:
                    _need(owner.export_boundary() is boundary and pm._boundary_bound(boundary)
                          and owner.approved_tree() is a)
                    external()
                    # HTTP post-export: late cooperating owner/boundary
                    # callbacks follow the earlier selected read. Recheck
                    # the original selected root, revision and protected
                    # pair after those callbacks; retain the descriptor
                    # chain and do not enumerate another listing.
                    _checked_selection(a,store)
                    _need(pm._boundary_bound(boundary))
                # Final exact entry/link check after the last owner callback;
                # no reopening the target or rendering a second listing.
                for row,identity in first:
                    _need(_fingerprint(os.stat(row.name,dir_fd=fd,follow_symlinks=False))==identity)
                recheck()
                _ordinary(a);_anchor(a);external()
                released=True
                return True
            except Exception:
                return False
        try:
            yield result,release
        finally:
            active=False
    if released:_ordinary(a)


def list_directory(owner,approval,project_id,conversation_id,revision,relative_dir="",*,mode="P"):
    """Read one independently approved selected directory, or no-content HOLD."""
    try:
        with _checked_tree(owner,approval,project_id,conversation_id,revision,relative_dir,mode=mode) as (result,release):
            _need(release(result) is True)
        return result
    except Exception:
        return FileTreeHold()
