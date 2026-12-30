"""NZ432 fixture-only project-local retrieval in one existing memory.sqlite.

A cooperating independent fixture owner supplies exact immutable approval,
project owner pin, semantic directory/DB identities and the held existing
profile_guard lock. The ordinary app never constructs this interface. The
semantic DB is NOT covered by the project anchor: a separately approved
whole-file byte pin and selected canonical inventory pin are verified, with
project/owner/STOP readback before release. This is not cross-DB atomicity,
physical isolation, native Windows qualification or real antirollback.
No ingestion, execution authority, live profile, embedding, or fallback.
"""
from abc import ABC, abstractmethod
from contextlib import closing
from dataclasses import dataclass, fields
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import stat

import execution_authority as authority
import export_guard
import profile_guard
import project_native_transaction_owner as project_owner
import security_state as host
import semantic_memory as memory
import stop_signal

VERSION = "project_memory_v1"
SPACE = "fixture:project-vector:v1"
DIMENSION = 8
MAX_DB = 8 * 1024 * 1024
MAX_PROJECTS = 2
MAX_ROWS = 128
MAX_TOTAL_ROWS = 256
MAX_TEXT = 4096
MAX_PROJECT_TEXT = 512 * 1024
MAX_VECTOR = 1024
MAX_QUERY = 2048
MAX_CONTEXT = 8192
_SCHEMA = "CREATE TABLE chunks (id TEXT, space TEXT, source TEXT, scope TEXT, content TEXT, vector TEXT, ts REAL, PRIMARY KEY(id,space))"


class _Hold(ValueError):
    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True, slots=True)
class MemoryHold:
    reason: str


@dataclass(frozen=True, slots=True)
class MemoryHit:
    id: str
    source: str
    text: str
    score: float
    space: str = SPACE


@dataclass(frozen=True, slots=True)
class MemoryFixtureIdentity:
    generation: str
    project_identity: host.FixtureIdentity
    semantic_identity: tuple[int, int, int]
    database_identity: tuple[int, int, int]
    semantic_lock: tuple[int, int, int, int]
    owner_pid: int


@dataclass(frozen=True, slots=True)
class ApprovedChunk:
    id: str
    project_id: str
    source_id: str
    ordinal: int
    content_sha256: str
    vector_sha256: str
    content_bytes: int
    vector_bytes: int
    timestamp: float


@dataclass(frozen=True, slots=True)
class ProjectMemoryPermit:
    version: str
    approval_id: str
    identity: MemoryFixtureIdentity
    project_id: str
    conversation_id: str | None
    root_sha256: str
    project_anchor_sha256: str
    project_ledger_sha256: str
    project_metadata_sha256: str
    memory_file_sha256: str
    inventory_sha256: str
    space: str
    dimension: int
    inventory: tuple[ApprovedChunk, ...]
    query_sha256: str


@dataclass(frozen=True, slots=True)
class FixtureExportBoundary:
    """Synthetic-only checked_text binding for a disposable harness.

    The real checked_text consults the live credential registry. Never invoke
    that path from this fixture adapter. A trusted offline harness must
    explicitly bind this exact method to checked_text; the adapter never
    changes export_guard, and an ordinary unbound call is HOLD. The original
    checked_record serialization and existing contains_secret are reused.
    Fixed dummy markers only; no actual secret or live credential lookup.
    """
    def checked_text(self, text):
        if type(text) is not str or export_guard.contains_secret(
                text.encode("utf-8"),{"SENSITIVE_FIXTURE_SENTINEL","SYNTHETIC_KNOWN_SECRET"}):
            raise PermissionError("fixture export blocked")
        return text


_CHECKED_RECORD=export_guard.checked_record


class ProjectMemoryFixtureOwner(ABC):
    """Trusted independent fixture-only port, never model or HTTP input.

    approved_permit returns the already approved immutable packet, not a
    Boolean or an approval computed from the request. observe returns fresh
    owner identity; actual held locks, private file identities and registered
    project pin are separately checked below.
    """
    @abstractmethod
    def project_store(self) -> project_owner.ProtectedFixtureStore: ...
    @abstractmethod
    def observe(self) -> MemoryFixtureIdentity: ...
    @abstractmethod
    def approved_permit(self) -> ProjectMemoryPermit: ...
    @abstractmethod
    def export_boundary(self) -> FixtureExportBoundary: ...


def _need(condition, reason="HOLD_INVALID"):
    if not condition:
        raise _Hold(reason)


def _hex(value, n):
    return type(value) is str and re.fullmatch(r"[a-f0-9]{"+str(n)+r"}",value) is not None


def _canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii")


def _hash(raw):
    return hashlib.sha256(raw).hexdigest()


def _text(value, maximum):
    _need(type(value) is str)
    raw = value.encode("utf-8", errors="strict")
    _need(0 < len(raw) <= maximum and bool(value.strip()),"HOLD_LIMIT")
    return raw


def _normal(value):
    try:
        _need(type(value) is list and len(value) == DIMENSION
              and all(type(x) in (int,float) and math.isfinite(x) for x in value),
              "HOLD_VECTOR")
        normalized = memory.vector(value)
    except (ValueError,TypeError,OverflowError):
        raise _Hold("HOLD_VECTOR") from None
    _need(len(normalized)==DIMENSION and all(math.isfinite(x) for x in normalized),
          "HOLD_VECTOR")
    return normalized


def chunk_identity(project, source, ordinal, content_sha256):
    _need(_hex(project,32) and _hex(source,32) and _hex(content_sha256,64)
          and type(ordinal) is int and 0<=ordinal<MAX_ROWS)
    return _hash(_canonical([VERSION,project,SPACE,source,ordinal,content_sha256]))


def _entry_values(entry):
    return [getattr(entry,f.name) for f in fields(ApprovedChunk)]


def inventory_digest(entries):
    return _hash(_canonical([VERSION,SPACE,DIMENSION,
                             [_entry_values(e) for e in entries]]))


def query_digest(permit, query, normalized):
    """Bind exact UTF8 query and canonical normalized vector to approval and
    all independently pinned relevant identities/digests, not path or text."""
    return _hash(_canonical([VERSION,permit.approval_id,permit.identity.generation,
        permit.project_id,permit.conversation_id,permit.root_sha256,
        permit.project_anchor_sha256,permit.project_ledger_sha256,
        permit.project_metadata_sha256,permit.memory_file_sha256,
        permit.inventory_sha256,SPACE,DIMENSION,_hash(_text(query,MAX_QUERY)),
        _hash(_canonical(normalized))]))


def _validate_permit(permit, query, query_vector, k):
    _need(type(permit) is ProjectMemoryPermit and permit.version==VERSION
          and permit.space==SPACE and type(permit.dimension) is int and permit.dimension==DIMENSION
          and _hex(permit.approval_id,32) and _hex(permit.project_id,32)
          and (permit.conversation_id is None or _hex(permit.conversation_id,32))
          and type(permit.identity) is MemoryFixtureIdentity and _hex(permit.identity.generation,32)
          and all(_hex(v,64) for v in (permit.root_sha256,permit.project_anchor_sha256,
              permit.project_ledger_sha256,permit.project_metadata_sha256,
              permit.memory_file_sha256,permit.inventory_sha256,permit.query_sha256))
          and type(permit.inventory) is tuple and len(permit.inventory)<=MAX_ROWS
          and type(k) is int and 1<=k<=8)
    _validate_inventory(permit.project_id,permit.inventory,permit.inventory_sha256)
    _text(query,MAX_QUERY)
    q=_normal(query_vector)
    _need(query_digest(permit,query,q)==permit.query_sha256,"HOLD_APPROVAL")
    return q



def _validate_inventory(project_id,inventory,expected_sha256):
    seen=set();total=0
    for e in inventory:
        _need(type(e) is ApprovedChunk and e.project_id==project_id
              and _hex(e.id,64) and _hex(e.source_id,32) and _hex(e.content_sha256,64)
              and _hex(e.vector_sha256,64) and type(e.ordinal) is int and 0<=e.ordinal<MAX_ROWS
              and type(e.content_bytes) is int and 1<=e.content_bytes<=MAX_TEXT
              and type(e.vector_bytes) is int and 1<=e.vector_bytes<=MAX_VECTOR
              and type(e.timestamp) is float and math.isfinite(e.timestamp) and e.timestamp>=0)
        _need(e.id==chunk_identity(e.project_id,e.source_id,e.ordinal,e.content_sha256)
              and (e.source_id,e.ordinal) not in seen)
        seen.add((e.source_id,e.ordinal));total+=e.content_bytes
    ids=tuple(e.id for e in inventory)
    _need(ids==tuple(sorted(set(ids))) and total<=MAX_PROJECT_TEXT,"HOLD_INVENTORY")
    _need(inventory_digest(inventory)==expected_sha256,"HOLD_INVENTORY")

def _file_id(path, directory=False):
    st=path.lstat()
    _need(path.resolve(strict=True)==path and not path.is_symlink()
          and st.st_uid==os.getuid() and stat.S_IMODE(st.st_mode)&0o077==0
          and (stat.S_ISDIR(st.st_mode) if directory else
               stat.S_ISREG(st.st_mode) and st.st_nlink==1),"HOLD_IDENTITY")
    return (st.st_dev,st.st_ino,st.st_uid)


def _identity3(value):
    return type(value) is tuple and len(value)==3 and all(type(x) is int and x>=0 for x in value) and value[1]>0


def _check_owner(owner, permit, expected_store=None):
    _need(os.name=="posix" and isinstance(owner,ProjectMemoryFixtureOwner),"HOLD_OWNER")
    approved=owner.approved_permit()
    _need(type(approved) is ProjectMemoryPermit and approved==permit,"HOLD_APPROVAL")
    ident=permit.identity
    fresh=owner.observe()
    _need(type(fresh) is MemoryFixtureIdentity and fresh==ident
          and type(ident.owner_pid) is int and ident.owner_pid==os.getpid()==profile_guard._PID
          and _identity3(ident.semantic_identity) and _identity3(ident.database_identity),
          "HOLD_OWNER")
    store=owner.project_store()
    _need(type(store) is project_owner.ProtectedFixtureStore
          and (expected_store is None or expected_store is store),"HOLD_OWNER")
    lease=store._lease
    _need(type(lease) is project_owner._ProtectedLease and type(lease.integrity) is host.FixturePin,
          "HOLD_OWNER")
    pin=lease.integrity
    _need(pin.mode==2 and pin.metadata_policy==host.PROJECT_METADATA_BOUNDS_V1
          and type(ident.project_identity) is host.FixtureIdentity
          and pin.identity==ident.project_identity and not pin._failed,"HOLD_OWNER")
    host._require_policy_owner(lease.db,pin)
    lease.check()
    profile=Path(pin.identity.profile)
    workspace=Path(pin.identity.workspace)
    # Only the explicitly provisioned disposable fixture layout is accepted.
    _need(profile.parent.name.startswith("nz434-") and profile.name=="profile"
          and workspace==profile/"workspace" and lease.db==workspace/"studio.sqlite",
          "HOLD_OWNER")
    _file_id(profile.parent,True);_file_id(profile,True);_file_id(workspace,True)
    _need(_file_id(profile,True)==pin.identity.profile_identity
          and _file_id(workspace,True)==pin.identity.workspace_identity
          and _file_id(lease.db)==pin.identity.database_identity,"HOLD_IDENTITY")
    if (authority._STOP.is_set() or pin.metadata_stop_observed()
            or stop_signal.requested(workspace)):
        raise _Hold("HOLD_STOP")
    return store,profile,workspace


def _project_check(store, permit):
    # The existing Store translates arbitrary exceptions inside its transaction
    # to STORE_ERROR. Preserve our fixed semantic HOLD without bypassing its
    # positive read-exit check; no data escapes on either failure path.
    reason=None
    ids=()
    try:
        with store._transaction():
            try:
                db=store._conn
                _need(type(db) is host.HostConnection and db.execute("PRAGMA query_only").fetchone()==(1,)
                      and type(db._before) is host.SnapshotPair,"HOLD_PROJECT")
                pair=db._before
                _need(pair.ledger_sha256==permit.project_ledger_sha256
                      and pair.metadata_sha256==permit.project_metadata_sha256
                      and _hash(host._anchor_bytes(store._lease.db))==permit.project_anchor_sha256,
                      "HOLD_PROJECT")
                _need(db.execute("SELECT stopped FROM control WHERE singleton=1").fetchone()==(0,),
                      "HOLD_STOP")
                if permit.conversation_id is not None:
                    store._owned(permit.project_id,permit.conversation_id)
                row=store._scope(permit.project_id)
                _need(_hash(_canonical([row[3],row[4]]))==permit.root_sha256,"HOLD_PROJECT")
                ids=tuple(r[0] for r in db.execute("SELECT id FROM projects ORDER BY id LIMIT 3"))
                _need(1<=len(ids)<=MAX_PROJECTS and permit.project_id in ids
                      and all(_hex(x,32) for x in ids),"HOLD_LIMIT")
            except _Hold as failure:
                reason=failure.reason
            except Exception:
                reason="HOLD_PROJECT"
    except Exception:
        raise _Hold("HOLD_PROJECT") from None
    if reason is not None:raise _Hold(reason)
    return ids


def _memory_identity(profile, ident):
    directory=profile/"semantic"
    path=directory/"memory.sqlite"
    _need(_file_id(directory,True)==ident.semantic_identity
          and _file_id(path)==ident.database_identity
          and 0<path.stat().st_size<=MAX_DB,"HOLD_IDENTITY")
    lock=ident.semantic_lock
    _need(type(lock) is tuple and len(lock)==4 and all(type(x) is int for x in lock),
          "HOLD_OWNER")
    with profile_guard._LOCK:
        fd=lock[0];st=os.fstat(fd)
        _need(profile_guard._HANDLES.get(str(directory))==fd
              and (st.st_dev,st.st_ino,st.st_uid)==lock[1:]
              and _file_id(directory/".nazera-process.lock")==lock[1:],"HOLD_OWNER")
    return path


def _memory_path(profile, ident):
    path=_memory_identity(profile,ident)
    _need(not any(os.path.lexists(str(path)+suffix) for suffix in ("-wal","-shm","-journal")),
          "HOLD_IDENTITY")
    return path


def _file_pin(path, ident):
    # Hash opaque bytes from an exact held regular-file descriptor. SQLite
    # itself is path-opened, hence cooperating exclusive owner + pre/post pins,
    # not a native race-free OS attestation.
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,"rb") as stream:
        first=os.fstat(stream.fileno())
        _need((first.st_dev,first.st_ino,first.st_uid)==ident.database_identity
              and stat.S_ISREG(first.st_mode) and first.st_nlink==1 and not stat.S_IMODE(first.st_mode)&0o077
              and 0<first.st_size<=MAX_DB,"HOLD_IDENTITY")
        h=hashlib.sha256();size=0
        while True:
            raw=stream.read(65536)
            if not raw:break
            size+=len(raw);_need(size<=MAX_DB,"HOLD_LIMIT");h.update(raw)
        last=os.fstat(stream.fileno())
        _need(size==first.st_size==last.st_size and first.st_mtime_ns==last.st_mtime_ns
              and first.st_ctime_ns==last.st_ctime_ns and first.st_mode==last.st_mode
              and (last.st_dev,last.st_ino,last.st_uid)==ident.database_identity,"HOLD_IDENTITY")
    _need(_file_id(path)==ident.database_identity,"HOLD_IDENTITY")
    return h.hexdigest()


def _schema(db,path):
    _need(db.execute("PRAGMA query_only").fetchone()==(1,)
          and db.execute("PRAGMA journal_mode").fetchone()==("delete",)
          and db.execute("PRAGMA encoding").fetchone()==("UTF-8",),"HOLD_SCHEMA")
    _schema_catalog(db,path)


def _schema_catalog(db,path):
    databases=db.execute("PRAGMA database_list").fetchall()
    _need(databases==[(0,"main",str(path))] or
          (databases==[(0,"main",str(path)),(1,"temp","")]
           and not db.execute("SELECT 1 FROM temp.sqlite_schema LIMIT 1").fetchone()),
          "HOLD_SCHEMA")
    rows=db.execute("SELECT type,name,tbl_name,CASE WHEN sql IS NULL OR length(CAST(sql AS BLOB))<=8192 THEN sql ELSE '__oversize__' END FROM sqlite_schema LIMIT 3").fetchall()
    _need(len(rows)==2 and set(rows)=={("table","chunks","chunks",_SCHEMA),
                     ("index","sqlite_autoindex_chunks_1","chunks",None)},"HOLD_SCHEMA")


def _metadata_rows(db,project_ids,project_id):
    # Global *bounded metadata only*, not text/vector columns. Exact selected
    # scope and space checked before materializing any selected content.
    names=("id","space","source","scope")
    caps=(64,256,500,64)
    safe=",".join("CASE WHEN typeof("+n+")='text' AND length(CAST("+n+" AS BLOB))<="+str(cap)+" THEN "+n+" END" for n,cap in zip(names,caps))
    rows=db.execute("SELECT "+safe+",typeof(content),length(CAST(content AS BLOB)),typeof(vector),length(CAST(vector AS BLOB)),ts FROM chunks ORDER BY scope COLLATE BINARY,space COLLATE BINARY,id COLLATE BINARY LIMIT 257").fetchall()
    _need(len(rows)<=MAX_TOTAL_ROWS,"HOLD_LIMIT")
    scopes={};selected=[]
    for cid,space,source,scope,ct,cb,vt,vb,ts in rows:
        _need(_hex(cid,64) and type(space) is str and bool(space)
              and type(source) is str and bool(source) and type(scope) is str
              and ct=="text" and vt=="text" and type(cb) is int and 1<=cb<=MAX_TEXT
              and type(vb) is int and 1<=vb<=MAX_VECTOR
              and type(ts) is float and math.isfinite(ts) and ts>=0,"HOLD_INVENTORY")
        if scope.startswith(memory.PROJECT_SCOPE_PREFIX):
            p=scope[len(memory.PROJECT_SCOPE_PREFIX):]
            _need(_hex(p,32) and p in project_ids and _hex(source,32) and space==SPACE,
                  "HOLD_INVENTORY")
            count,size=scopes.get(p,(0,0));scopes[p]=(count+1,size+cb)
            _need(count+1<=MAX_ROWS and size+cb<=MAX_PROJECT_TEXT,"HOLD_LIMIT")
            if p==project_id:selected.append((cid,source,cb,vb,ts))
        else:
            # Treat bounded legacy rows as ineligible distractors only.
            _need(scope=="global" or _hex(scope,12),"HOLD_INVENTORY")
    return tuple(rows),selected


def _verified_metadata(db,project_ids,permit):
    rows,selected=_metadata_rows(db,project_ids,permit.project_id)
    expected=[(e.id,e.source_id,e.content_bytes,e.vector_bytes,e.timestamp) for e in permit.inventory]
    _need(selected==expected,"HOLD_INVENTORY")
    return rows


def _metadata(db,project_ids,permit):
    _verified_metadata(db,project_ids,permit)


def _verified_selected(db,permit,boundary):
    scope=memory.PROJECT_SCOPE_PREFIX+permit.project_id
    rows=db.execute("SELECT id,source,content,vector,ts FROM chunks WHERE scope=? AND space=? ORDER BY id COLLATE BINARY LIMIT 129",(scope,SPACE)).fetchall()
    _need(len(rows)==len(permit.inventory)<=MAX_ROWS,"HOLD_INVENTORY")
    verified=[]
    for (cid,source,content,raw_vector,ts),e in zip(rows,permit.inventory):
        text_bytes=_text(content,MAX_TEXT)
        _need(type(raw_vector) is str and len(raw_vector.encode("utf-8"))<=MAX_VECTOR,
              "HOLD_VECTOR")
        vec_bytes=raw_vector.encode("utf-8")
        _need((cid,source,ts)==(e.id,e.source_id,e.timestamp)
              and len(text_bytes)==e.content_bytes and len(vec_bytes)==e.vector_bytes
              and _hash(text_bytes)==e.content_sha256 and _hash(vec_bytes)==e.vector_sha256,
              "HOLD_INVENTORY")
        try:
            def bad(_):raise ValueError("invalid")
            vec=json.loads(raw_vector,parse_constant=bad)
            normalized=_normal(vec)
            norm=math.sqrt(sum(x*x for x in vec))
            _need(math.isfinite(norm) and abs(norm-1.0)<=1e-9,"HOLD_VECTOR")
        except (ValueError,TypeError,OverflowError,RecursionError):
            raise _Hold("HOLD_VECTOR") from None
        verified.append((cid,source,content,normalized))
    # Approved source text is checked locally, before scoring, never sent to
    # a model or outside the selected scope.
    _guard_record({"approved_sources":[{"source":source,"text":content} for _,source,content,_ in verified]},boundary)
    return verified


def _selected(db,permit,q,k,boundary):
    verified=_verified_selected(db,permit,boundary)
    # Only after the *entire* exact selected inventory passed all checks.
    hits=[]
    for cid,source,content,normalized in verified:
        score=memory.dot_product(q,normalized)
        _need(math.isfinite(score),"HOLD_VECTOR")
        hits.append(MemoryHit(cid,source,content,score))
    hits.sort(key=lambda hit:(-hit.score,hit.id))
    top=tuple(hits[:k])
    _need(sum(len(h.text.encode("utf-8")) for h in top)<=MAX_CONTEXT,"HOLD_LIMIT")
    return top


def _boundary_bound(boundary):
    checked=export_guard.checked_text
    return (type(boundary) is FixtureExportBoundary
            and getattr(checked,"__self__",None) is boundary
            and getattr(checked,"__func__",None) is FixtureExportBoundary.checked_text)


def _guard_record(value,boundary):
    try:
        _need(_boundary_bound(boundary),"HOLD_EXPORT")
        expected=json.dumps(value,ensure_ascii=False,allow_nan=False)
        _need(_CHECKED_RECORD(value)==expected,"HOLD_EXPORT")
    except Exception:
        raise _Hold("HOLD_EXPORT") from None


def project_memory_search(owner,permit,query,query_vector,k=5):
    """Immutable scoped hits, or fixed typed HOLD. No raw detail on refusal."""
    try:
        q=_validate_permit(permit,query,query_vector,k)
        store,profile,workspace=_check_owner(owner,permit)
        ids=_project_check(store,permit)
        boundary=owner.export_boundary()
        _need(_boundary_bound(boundary),"HOLD_EXPORT")
        # Verify exact independently approved query/source metadata locally
        # through existing export guard before opening memory.sqlite.
        _guard_record({"query":query,"sources":[{"source":e.source_id,"content_sha256":e.content_sha256}
                                                for e in permit.inventory]},boundary)
        _check_owner(owner,permit,store)
        path=_memory_path(profile,permit.identity)
        _need(_file_pin(path,permit.identity)==permit.memory_file_sha256,"HOLD_INVENTORY")
        _check_owner(owner,permit,store)
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=.1,
                                     isolation_level=None)) as db:
            db.execute("PRAGMA query_only=ON")
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("BEGIN")
            _schema(db,path)
            _metadata(db,ids,permit)
            hits=_selected(db,permit,q,k,boundary)
            _schema(db,path)
            db.rollback()
        # No project writer or STOP gate held during ranking. Recheck both
        # independently pinned stores, including entire semantic byte pin,
        # after content and after export guard; discard on any ambiguity.
        _check_owner(owner,permit,store)
        _need(_memory_path(profile,permit.identity)==path
              and _file_pin(path,permit.identity)==permit.memory_file_sha256,"HOLD_INVENTORY")
        _need(_project_check(store,permit)==ids,"HOLD_PROJECT")
        _guard_record([{"id":h.id,"source":h.source,"text":h.text,"score":h.score,"space":h.space}
                       for h in hits],boundary)
        _check_owner(owner,permit,store)
        _need(_project_check(store,permit)==ids,"HOLD_PROJECT")
        _check_owner(owner,permit,store)
        _need(_memory_path(profile,permit.identity)==path
              and _file_pin(path,permit.identity)==permit.memory_file_sha256,"HOLD_INVENTORY")
        _check_owner(owner,permit,store)
        _need(_hash(host._anchor_bytes(store._lease.db))==permit.project_anchor_sha256,"HOLD_PROJECT")
        _check_owner(owner,permit,store)
        _need(owner.export_boundary() is boundary and _boundary_bound(boundary),"HOLD_EXPORT")
        return hits
    except _Hold as exc:
        return MemoryHold(exc.reason)
    except Exception:
        return MemoryHold("HOLD_UNCONFIRMED")
