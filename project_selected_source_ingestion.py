"""Private, detached synthetic selected source ingestion into ONE existing schema.

No ambient storage, real embedding, general SQL input or runtime admission.
The independent cooperating harness owns the exclusive fixture and resource
envelope. All receipts are volatile and never confer production authority.
"""
from abc import ABC, abstractmethod
from contextlib import closing
from dataclasses import dataclass, asdict
import math
import os
from pathlib import Path
import resource
import sqlite3
import threading
import time

import profile_guard
import project_file_source_packet as source
import project_file_text_preview_fixture as file
import project_file_tree_fixture as tree
import project_memory_scope as pm

LIMIT = 12 * 1024 * 1024
SCRATCH = 32 * 1024 * 1024
MAX_SLOTS = 32
_LOCK = threading.Lock()
_SLOTS = {}
_INODES = {}

def _need(ok):
    if not ok:
        raise ValueError("HOLD")

def _sha(v):
    return pm._hash(pm._canonical(v))

def _id(v):
    return pm._hex(v,32) and v != "0"*32

def _deadline(v):
    return type(v) is int and 0 < v-time.monotonic_ns() <= 120_000_000_000

@dataclass(frozen=True, slots=True)
class ProjectFacts:
    project_id: str
    conversation_id: str
    root_sha256: str
    project_anchor_sha256: str
    project_ledger_sha256: str
    project_metadata_sha256: str
    inventory: tuple = ()

@dataclass(frozen=True, slots=True)
class SourceIngestionBinding:
    origin_owner: "OriginOwner"
    source_approval: source.SourcePacketApproval
    identity: pm.MemoryFixtureIdentity
    session_id: str
    other_fixture_bytes: int
    other_fixture_sha256: str
    expires_ns: int

@dataclass(frozen=True, slots=True)
class OriginPermit:
    capture_id: str
    binding: SourceIngestionBinding
    memory_sha256: str
    inventory: tuple
    inventory_sha256: str
    metadata: tuple
    metadata_sha256: str
    expires_ns: int

@dataclass(frozen=True, slots=True)
class SourceOriginWitness:
    permit: OriginPermit
    packet: source.SourcePacket
    physical: tuple
    project_ids: tuple
    status: str = "SOURCE_OBSERVED"
    operational_authority: bool = False

@dataclass(frozen=True, slots=True)
class AppendApproval:
    append_id: str
    witness: SourceOriginWitness
    issuer: "AppendIssuer"
    vectors: tuple
    timestamps: tuple
    before_inventory_sha256: str
    after_inventory: tuple
    after_inventory_sha256: str
    before_metadata_sha256: str
    after_metadata: tuple
    after_metadata_sha256: str
    row_plan_sha256: str
    expires_ns: int

@dataclass(frozen=True, slots=True)
class PostCommitWitness:
    approval: AppendApproval
    memory_sha256: str
    memory_size: int
    status: str = "COMMIT_ACKNOWLEDGED_READBACK_PENDING"
    operational_authority: bool = False

@dataclass(frozen=True, slots=True)
class ParityWitness:
    commit: PostCommitWitness
    selected_before_sha256: str
    peer_before_sha256: str
    legacy_before_sha256: str
    selected_after_sha256: str
    peer_after_sha256: str
    legacy_after_sha256: str

@dataclass(frozen=True, slots=True)
class SelectedSourceReadPermit:
    read_id: str
    owner: "ReadOwner"
    issuer: "ReadIssuer"
    parity_owner: "ParityOwner"
    parity: ParityWitness
    commit: PostCommitWitness
    inner: pm.ProjectMemoryPermit
    k: int
    digest: str
    expires_ns: int

@dataclass(frozen=True, slots=True)
class Outcome:
    status: str
    operational_authority: bool = False

@dataclass(frozen=True, slots=True)
class ReadObservation:
    hits: tuple
    source_id: str
    packet_sha256: str
    status: str = "OBSERVED_SYNTHETIC_APPEND_VERIFIED"
    operational_authority: bool = False
    embedding: str = "NOT_REAL_EMBEDDINGS"

class OriginOwner(ABC):
    @abstractmethod
    def approved_origin(self): ...
    @abstractmethod
    def observe_origin(self): ...
    @abstractmethod
    def observe_identity(self): ...
    @abstractmethod
    def observe_other_fixture(self): ...

class AppendIssuer(ABC):
    @abstractmethod
    def approved_append(self): ...
    @abstractmethod
    def observe_append(self): ...

class ParityOwner(ABC):
    @abstractmethod
    def observed_parity(self): ...

class ReadIssuer(ABC):
    @abstractmethod
    def approved_read(self): ...
    @abstractmethod
    def observe_read(self): ...

class ReadOwner(ABC):
    @abstractmethod
    def observe_read_owner(self): ...

class _Slot:
    def __init__(self,b,permit):
        self.b=b;self.permit=permit;self.phase="CAPTURING"
        self.origin=None;self.append=None;self.commit=None;self.read=None
        self.active=True;self.seen=[];self.physical=None
        self.journal=None
        # Volatile conservative evidence, not an authority receipt.
        self.begin_attempted=False;self.begin_acknowledged=False
        self.insert_attempts=0;self.insert_acknowledged=0
        self.commit_attempted=False;self.commit_acknowledged=False
        self.rollback_attempted=False;self.rollback_acknowledged=False
        self.writer_close_attempted=False;self.writer_close_acknowledged=False
        self.reader_attempted=False;self.reader_close_acknowledged=False

def _parts(b):
    a=b.source_approval;fa=a.file_approval;d=fa.directory_approval
    return a,fa,d

def _shape(b,p,c,rev,source_id=None):
    _need(type(b) is SourceIngestionBinding and isinstance(b.origin_owner,OriginOwner)
          and type(b.source_approval) is source.SourcePacketApproval
          and type(b.identity) is pm.MemoryFixtureIdentity and _id(b.session_id)
          and _deadline(b.expires_ns) and type(b.other_fixture_bytes) is int
          and 0<=b.other_fixture_bytes<=SCRATCH-2*LIMIT and pm._hex(b.other_fixture_sha256,64))
    a,fa,d=_parts(b)
    tokens,path,base=source._shape(a.issuer,a,p,c,rev,d.relative_dir,fa.name,"P")
    _need(source_id is None or source_id==a.source_id)
    _need(b.identity.generation==d.generation and b.identity.project_identity==d.pin_identity
          and b.identity.owner_pid==os.getpid()==profile_guard._PID
          and pm._identity3(b.identity.semantic_identity) and pm._identity3(b.identity.database_identity)
          and b.identity.semantic_identity[0]==b.identity.database_identity[0]==d.pin_identity.profile_identity[0]
          and b.identity.semantic_identity[2]==b.identity.database_identity[2]==os.geteuid()
          and b.origin_owner is not a.issuer and b.origin_owner is not a.file_owner
          and b.origin_owner is not fa.directory_owner
          and b.session_id not in (p,c,d.generation,a.approval_id,a.source_id,fa.approval_id,
                                   fa.session_id,d.approval_id))
    return tokens,path,base

def _slot(b,phase):
    pin=_parts(b)[2].read.pin
    with _LOCK:
        s=_SLOTS.get(pin)
        _need(s is not None and s.b is b and s.phase==phase and not s.active
              and _INODES.get(b.identity.database_identity) is s)
        s.active=True
        s.phase=("SPENT_APPEND" if phase=="SOURCE_OBSERVED" else "SPENT_READBACK")
        return s

def _finish(s,phase):
    if s is not None:
        with _LOCK:
            s.phase=phase;s.active=False

def _fresh(s,owner,approved,observe,expected):
    _need(approved() is expected)
    o=observe()
    _need(type(o) is type(expected) and o is not expected and o==expected
          and all(o is not x for x in s.seen) and approved() is expected)
    s.seen.append(o)
    # Bound total observations, no infinite retries.
    _need(len(s.seen)<=512)
    return o

def _facts(d,inv=()):
    return ProjectFacts(d.project_id,d.conversation_id,
                        _sha([d.root.canonical_key,d.root.object_identity]),
                        d.anchor_sha256,d.pair.ledger_sha256,d.pair.metadata_sha256,inv)

def _physical(s, *, journal=False):
    b=s.b;a,fa,d=_parts(b)
    source._lane(d);file._ordinary(fa)
    profile=Path(d.pin_identity.profile)
    path=pm._memory_identity(profile,b.identity)
    _need(pm._file_id(profile,True)==d.pin_identity.profile_identity
          and pm._file_id(Path(d.pin_identity.workspace),True)==d.pin_identity.workspace_identity
          and pm._file_id(d.lease.db)==d.pin_identity.database_identity)
    names=set()
    with os.scandir(path.parent) as scan:
        for entry in scan:
            _need(entry.name in (".nazera-process.lock","memory.sqlite","memory.sqlite-journal")
                  and entry.name not in names)
            names.add(entry.name)
            if entry.name=="memory.sqlite-journal":
                _need(journal)
                js=entry.stat(follow_symlinks=False)
                ident=pm._file_id(path.parent/entry.name)
                _need(ident[0]==b.identity.database_identity[0] and 0<=js.st_size<=LIMIT)
                if s.journal is None:s.journal=ident
                _need(ident==s.journal)
    _need({".nazera-process.lock","memory.sqlite"}<=names)
    if journal:_need("memory.sqlite-journal" in names)
    else:_need(len(names)==2)
    _need(_deadline(b.expires_ns) and _deadline(s.permit.expires_ns))
    return path

def _envelope(s):
    # The privilege-free harness lowers BOTH inherited limits before entry.
    # No attempt to change the process limit from this module.
    _need(resource.getrlimit(resource.RLIMIT_FSIZE)==(LIMIT,LIMIT)
          and s.b.origin_owner.observe_other_fixture()==(s.b.other_fixture_bytes,s.b.other_fixture_sha256)
          and s.b.other_fixture_bytes+2*LIMIT<=SCRATCH)

def _current(s,*,spent, journal=False):
    b=s.b;a,fa,d=_parts(b);owner=a.file_owner;directory=fa.directory_owner
    tokens,root,base=_shape(b,d.project_id,d.conversation_id,d.revision,a.source_id)
    _need(_deadline(s.permit.expires_ns) and tree._checked_store(d.read) is d.read.store)
    x=_fresh(s,b.origin_owner,b.origin_owner.approved_origin,b.origin_owner.observe_origin,s.permit)
    _need(x.binding is b)
    ident=b.origin_owner.observe_identity()
    _need(type(ident) is pm.MemoryFixtureIdentity and ident is not b.identity and ident==b.identity
          and all(ident is not old for old in s.seen));s.seen.append(ident)
    x=_fresh(s,a.issuer,a.issuer.approved_source,a.issuer.observe_source,a)
    _need(x.issuer is a.issuer and x.file_owner is owner and x.file_approval is fa)
    x=_fresh(s,owner,owner.approved_file,owner.observe_file,fa)
    _need(x.directory_owner is directory and x.directory_approval is d and x.leaf is fa.leaf)
    x=_fresh(s,directory,directory.approved_tree,directory.observe_tree,d)
    _need(all(getattr(x,k) is getattr(d,k) for k in ("server","read","lease","verifier","exclusions","stop_latch")))
    boundary=owner.export_boundary()
    _need(directory.export_boundary() is boundary and pm._boundary_bound(boundary))
    tree._checked_selection(d,d.read.store)
    ids=pm._project_check(d.read.store,_facts(d))
    path=_physical(s,journal=journal)
    snapshot=source._metadata_snapshot(d,tokens,root,base,fa)
    if s.physical is not None:_need(snapshot==s.physical)
    with file._LOCK:
        _need(d.read.pin not in file._ACTIVE and
              (fa.approval_id in file._SPENT.get(d.read.pin,())) is spent)
    with source._LOCK:
        _need(d.read.pin not in source._ACTIVE and d.read.pin not in source._BLOCKED)
        got=source._SPENT.get(d.read.pin,())
        expected={a.approval_id,a.source_id,fa.approval_id}
        _need(expected<=set(got) if spent else not expected & set(got))
    _envelope(s)
    _need(owner.export_boundary() is boundary and directory.export_boundary() is boundary
          and b.origin_owner.approved_origin() is s.permit and a.issuer.approved_source() is a
          and owner.approved_file() is fa and directory.approved_tree() is d
          and pm._boundary_bound(boundary))
    _need(_physical(s,journal=journal)==path)
    _need(source._metadata_snapshot(d,tokens,root,base,fa)==snapshot)
    return path,boundary,ids,snapshot

def _final_physical(s,path,*,journal=False):
    a,fa,d=_parts(s.b)
    tokens,root,base=_shape(s.b,d.project_id,d.conversation_id,d.revision,a.source_id)
    _need(_physical(s,journal=journal)==path
          and source._metadata_snapshot(d,tokens,root,base,fa)==s.physical
          and not d.stop_latch.is_set())

def _catalog(db,path,write):
    if write:
        _need(db.execute("PRAGMA query_only").fetchone()==(0,)
              and db.execute("PRAGMA journal_mode").fetchone()==("delete",)
              and db.execute("PRAGMA encoding").fetchone()==("UTF-8",))
        pm._schema_catalog(db,path)
    else:
        pm._schema(db,path)
    _need(db.execute("PRAGMA temp_store").fetchone()==(2,)
          and db.execute("PRAGMA trusted_schema").fetchone()==(0,))
    size=db.execute("PRAGMA page_size").fetchone()[0]
    count=db.execute("PRAGMA page_count").fetchone()[0]
    _need(type(size) is int and type(count) is int and 0<size*count<=pm.MAX_DB)

class _SqlGate:
    # Fixed SQL below plus opcode intersection. No external SQL/callbacks.
    def __init__(self,write=False):
        self.write=write;self.phase="setup";self.denied=0
    def __call__(self,action,p1,p2,db,trigger):
        ok=False
        if trigger is None:
            if action==sqlite3.SQLITE_SELECT:ok=True
            elif action==sqlite3.SQLITE_READ:
                ok=(db=="main" and ((p1=="chunks" and p2 in ("id","space","source","scope","content","vector","ts"))
                     or (p1 in ("sqlite_master","sqlite_schema") and p2 in ("type","name","tbl_name","sql")))) or (
                     db=="temp" and p1 in ("sqlite_temp_master","sqlite_master","sqlite_schema") and p2 in ("",None))
            elif action==sqlite3.SQLITE_FUNCTION:ok=p2 in ("typeof","length")
            elif action==sqlite3.SQLITE_PRAGMA:ok=p2 is None and p1 in (
                  "query_only","journal_mode","encoding","database_list","trusted_schema","temp_store","page_size","page_count","synchronous")
            elif action==sqlite3.SQLITE_TRANSACTION:
                ok=(p1=="BEGIN" and self.phase=="begin" or p1=="COMMIT" and self.write and self.phase=="commit"
                    or p1=="ROLLBACK" and self.phase=="rollback")
            elif action==sqlite3.SQLITE_INSERT:
                ok=self.write and self.phase=="insert" and db=="main" and p1=="chunks"
        if not ok:self.denied+=1
        return sqlite3.SQLITE_OK if ok else sqlite3.SQLITE_DENY

def _connect(path,write):
    db=sqlite3.connect(path.as_uri()+("?mode=rw" if write else "?mode=ro"),uri=True,
                       timeout=.1,isolation_level=None,cached_statements=0)
    try:
        # Connection-local, no persistent schema or mode mutation.
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA temp_store=MEMORY")
        if not write:db.execute("PRAGMA query_only=ON")
        _need(not write or db.execute("PRAGMA synchronous").fetchone()==(2,))
        gate=_SqlGate(write);db.set_authorizer(gate)
        _catalog(db,path,write)
        return db,gate
    except Exception:
        db.close();raise

def _metadata_shape(rows):
    _need(type(rows) is tuple and len(rows)<=pm.MAX_TOTAL_ROWS)
    keys=[]
    for r in rows:
        _need(type(r) is tuple and len(r)==9)
        cid,space,sid,scope,ct,cb,vt,vb,ts=r
        _need(pm._hex(cid,64) and all(type(v) is str and 0<len(v)<=cap and len(v.encode("utf-8"))<=cap
              for v,cap in ((space,256),(sid,500),(scope,64))) and ct=="text" and vt=="text"
              and type(cb) is int and 1<=cb<=pm.MAX_TEXT and type(vb) is int and 1<=vb<=pm.MAX_VECTOR
              and type(ts) is float and math.isfinite(ts) and ts>=0)
        keys.append((scope,space,cid))
    _need(keys==sorted(keys) and len({(sp,cid) for _,sp,cid in keys})==len(keys))

def _metadata_digest(rows):
    _metadata_shape(rows)
    return _sha(["selected-source-ingestion-metadata-v1",rows])

def _metadata(db,ids,d,inventory,metadata):
    rows=pm._verified_metadata(db,ids,_facts(d,inventory))
    _need(type(metadata) is tuple and tuple(rows)==metadata)
    return rows

def _read_inventory(path,ids,d,inventory,metadata,boundary):
    db,gate=_connect(path,False)
    with closing(db):
        gate.phase="begin";db.execute("BEGIN");gate.phase="read"
        _catalog(db,path,False)
        _metadata(db,ids,d,inventory,metadata)
        pm._verified_selected(db,_facts(d,inventory),boundary)
        _catalog(db,path,False)
        gate.phase="rollback";db.rollback()
        _need(not db.in_transaction and gate.denied==0)

def _verify_packet(s,packet):
    a,fa,d=_parts(s.b)
    _need(type(packet) is source.SourcePacket and packet.status=="SOURCE_PACKET_SYNTHETIC_NOT_INDEXED"
          and packet.operational_authority is False and packet.embedding==packet.token_count=="UNKNOWN"
          and packet.domain==source.DOMAIN and packet.policy==source.POLICY
          and packet.packet_sha256==a.expected_packet_sha256
          and len(packet.canonical_bytes)<=source.MAX_PACKET
          and (packet.project_id,packet.conversation_id,packet.revision,packet.source_id)==
              (d.project_id,d.conversation_id,d.revision,a.source_id)
          and 1<=len(packet.chunks)<=source.MAX_CHUNKS)
    raw=bytearray()
    for n,ch in enumerate(packet.chunks):
        _need(type(ch) is source.SourceChunk and (ch.project_id,ch.conversation_id,ch.revision,ch.source_id,ch.ordinal)==
              (d.project_id,d.conversation_id,d.revision,a.source_id,n))
        data=ch.text.encode("utf-8","strict")
        _need(1<=len(data)<=source.MAX_CHUNK and ch.start_byte==len(raw)
              and ch.end_byte==len(raw)+len(data) and pm._hash(data)==ch.content_sha256)
        raw.extend(data)
    _need(len(raw)==packet.content_bytes==fa.leaf.size and pm._hash(raw)==packet.content_sha256==a.expected_file_sha256)

def capture_selected_source(b,owner,issuer,a,p,c,revision,relative,name):
    s=None
    try:
        _shape(b,p,c,revision)
        aa,fa,d=_parts(b)
        _need(owner is b.origin_owner and issuer is aa.issuer and a is aa and relative==d.relative_dir and name==fa.name)
        source._lane(d)
        # One registry admission before independent port invocation.
        pin=d.read.pin
        with _LOCK:
            _need(pin not in _SLOTS and b.identity.database_identity not in _INODES and len(_SLOTS)<MAX_SLOTS)
            s=_Slot(b,None);_SLOTS[pin]=s;_INODES[b.identity.database_identity]=s
        permit=owner.approved_origin();s.permit=permit
        _need(type(permit) is OriginPermit and permit.binding is b and _id(permit.capture_id)
              and permit.capture_id not in (a.source_id,a.approval_id,b.session_id,fa.approval_id,fa.session_id,d.approval_id,d.generation,p,c)
              and _deadline(permit.expires_ns) and pm._hex(permit.memory_sha256,64)
              and type(permit.inventory) is tuple and len(permit.inventory)<=pm.MAX_ROWS
              and type(permit.metadata) is tuple and len(permit.metadata)<=pm.MAX_TOTAL_ROWS)
        pm._validate_inventory(p,permit.inventory,permit.inventory_sha256)
        _need(_metadata_digest(permit.metadata)==permit.metadata_sha256)
        path,boundary,ids,physical=_current(s,spent=False);s.physical=physical
        _need(pm._file_pin(path,b.identity)==permit.memory_sha256)
        _read_inventory(path,ids,d,permit.inventory,permit.metadata,boundary)
        _need(pm._file_pin(path,b.identity)==permit.memory_sha256)
        _current(s,spent=False)
        packet=source.prepare_source_packet(issuer,a,p,c,revision,relative,name)
        _verify_packet(s,packet)
        path,boundary,again,snapshot=_current(s,spent=True)
        _need(again==ids and snapshot==physical and pm._file_pin(path,b.identity)==permit.memory_sha256)
        _final_physical(s,path)
        s.origin=SourceOriginWitness(permit,packet,physical,ids)
        _finish(s,"SOURCE_OBSERVED")
        return s.origin
    except Exception:
        _finish(s,"HOLD")
        return Outcome("HOLD")

def _append_current(s,a,*,journal=False):
    source._lane(_parts(s.b)[2])
    _need(a is s.append and _deadline(a.expires_ns))
    x=_fresh(s,a.issuer,a.issuer.approved_append,a.issuer.observe_append,a)
    _need(x.witness is s.origin and x.issuer is a.issuer)
    result=_current(s,spent=True,journal=journal)
    _need(a.issuer.approved_append() is a and _deadline(a.expires_ns) and
          _physical(s,journal=journal)==result[0] and pm._boundary_bound(result[1]))
    aa,fa,d=_parts(s.b)
    tokens,root,base=_shape(s.b,d.project_id,d.conversation_id,d.revision,aa.source_id)
    _need(source._metadata_snapshot(d,tokens,root,base,fa)==s.physical)
    return result

def _row_plan(s,a,boundary):
    packet=s.origin.packet;_verify_packet(s,packet);d=_parts(s.b)[2]
    _need(type(a.vectors) is tuple and type(a.timestamps) is tuple and
          len(a.vectors)==len(a.timestamps)==len(packet.chunks))
    rows=[];entries=[];values=[]
    for ch,v,ts in zip(packet.chunks,a.vectors,a.timestamps):
        _need(type(v) is tuple and len(v)==8 and all(type(x) in (int,float) and math.isfinite(x) for x in v)
              and type(ts) is float and math.isfinite(ts) and ts>=0)
        raw=pm._text(ch.text,source.MAX_CHUNK)
        vec=pm._normal(list(v));vr=pm._canonical(vec)
        cid=pm.chunk_identity(d.project_id,packet.source_id,ch.ordinal,ch.content_sha256)
        e=pm.ApprovedChunk(cid,d.project_id,packet.source_id,ch.ordinal,ch.content_sha256,
                           pm._hash(vr),len(raw),len(vr),ts)
        entries.append(e)
        values.append([*pm._entry_values(e),ch.start_byte,ch.end_byte,_sha(v)])
        rows.append((cid,pm.SPACE,packet.source_id,"project:v1:"+d.project_id,ch.text,vr.decode("ascii"),ts))
    _need(_sha(["selected-source-ingestion-rows-v1",packet.source_id,d.project_id,d.conversation_id,
                d.revision,packet.packet_sha256,values])==a.row_plan_sha256)
    old=s.permit.inventory
    _need(not any(e.source_id==packet.source_id for e in old)
          and pm.inventory_digest(old)==a.before_inventory_sha256)
    post=tuple(sorted((*old,*entries),key=lambda e:e.id))
    _need(type(a.after_inventory) is tuple and len(a.after_inventory)<=pm.MAX_ROWS)
    pm._validate_inventory(d.project_id,a.after_inventory,a.after_inventory_sha256)
    _need(len(post)<=pm.MAX_ROWS and len(set(e.id for e in post))==len(post)
          and sum(e.content_bytes for e in post)<=pm.MAX_PROJECT_TEXT
          and post==a.after_inventory and pm.inventory_digest(post)==a.after_inventory_sha256)
    before=s.permit.metadata
    _need(_metadata_digest(before)==a.before_metadata_sha256
          and not {(r[0],r[1]) for r in rows} & {(r[0],r[1]) for r in before})
    added=tuple((cid,space,sid,scope,"text",len(text.encode()),"text",len(vec.encode()),ts)
                for cid,space,sid,scope,text,vec,ts in rows)
    after=tuple(sorted((*before,*added),key=lambda r:(r[3],r[1],r[0])))
    _need(len(after)<=pm.MAX_TOTAL_ROWS and after==a.after_metadata and _metadata_digest(after)==a.after_metadata_sha256)
    pm._guard_record(asdict(packet),boundary)
    pm._guard_record(rows,boundary)
    return tuple(rows)

def append_selected_source(b,issuer,a,p,c,revision,source_id):
    s=db=gate=None; attempted=False;close_attempted=False;started=False;opening=False
    try:
        _need(_id(source_id))
        _shape(b,p,c,revision,source_id)
        _need(type(a) is AppendApproval and isinstance(issuer,AppendIssuer) and a.issuer is issuer
              and _id(a.append_id) and _deadline(a.expires_ns))
        aa,fa,d=_parts(b)
        _need(all(issuer is not o for o in (b.origin_owner,aa.issuer,aa.file_owner,fa.directory_owner)))
        s=_slot(b,"SOURCE_OBSERVED")
        _need(a.witness is s.origin and a.append_id not in (s.permit.capture_id,aa.approval_id,aa.source_id,
              fa.approval_id,fa.session_id,d.approval_id,d.generation,b.session_id,p,c))
        s.append=a
        path,boundary,ids,_=_append_current(s,a)
        rows=_row_plan(s,a,boundary)
        _need(pm._file_pin(path,b.identity)==s.permit.memory_sha256)
        _append_current(s,a)
        _final_physical(s,path)
        # Hard per-file cap and exact owned semantic directory verified before
        # opening writer; temp store is memory, no alternate DB/sidecar.
        _need(resource.getrlimit(resource.RLIMIT_FSIZE)==(LIMIT,LIMIT))
        until=time.monotonic_ns()+5_000_000_000
        opening=True
        db,gate=_connect(path,True)
        _need(gate.denied==0)
        db.set_progress_handler(lambda: int(time.monotonic_ns()>=until or d.stop_latch.is_set()),1000)
        gate.phase="begin";s.begin_attempted=True;db.execute("BEGIN IMMEDIATE");started=True;s.begin_acknowledged=True;gate.phase="read"
        _catalog(db,path,True)
        _metadata(db,ids,d,s.permit.inventory,s.permit.metadata)
        pm._verified_selected(db,_facts(d,s.permit.inventory),boundary)
        _need(pm._file_pin(path,b.identity)==s.permit.memory_sha256)
        _append_current(s,a)
        for row in rows:
            _need(time.monotonic_ns()<until and not d.stop_latch.is_set())
            gate.phase="insert";attempted=True;s.insert_attempts+=1
            cur=db.execute("INSERT INTO chunks (id,space,source,scope,content,vector,ts) VALUES (?,?,?,?,?,?,?)",row)
            _need(cur.rowcount==1);s.insert_acknowledged+=1;gate.phase="read"
            _catalog(db,path,True);_physical(s,journal=True)
        _need(db.total_changes==len(rows))
        _metadata(db,ids,d,a.after_inventory,a.after_metadata)
        pm._verified_selected(db,_facts(d,a.after_inventory),boundary)
        _append_current(s,a,journal=True)
        _catalog(db,path,True)
        _final_physical(s,path,journal=True)
        _need(s.journal is not None and
              time.monotonic_ns()<until and _deadline(a.expires_ns)
              and pm._boundary_bound(boundary) and gate.denied==0)
        gate.phase="commit";s.commit_attempted=True;db.commit();s.commit_acknowledged=True
        _need(not db.in_transaction and time.monotonic_ns()<until)
        close_attempted=True;s.writer_close_attempted=True;db.close();s.writer_close_acknowledged=True;db=None
        _need(time.monotonic_ns()<until)
        _append_current(s,a)
        post=pm._file_pin(path,b.identity)
        _need(post!=s.permit.memory_sha256)
        _append_current(s,a)
        _need(pm._file_pin(path,b.identity)==post)
        _final_physical(s,path)
        _need(_deadline(a.expires_ns))
        s.commit=PostCommitWitness(a,post,path.stat().st_size)
        _finish(s,"COMMIT_ACKNOWLEDGED_READBACK_PENDING")
        return s.commit
    except Exception:
        phase="HOLD"
        if s is not None and (opening or attempted or started or db is not None):
            phase="UNCERTAIN"
            if db is not None and not close_attempted:
                # A verified precommit rollback is permitted only while
                # independent current proof remains positive, no commit attempted.
                rolled=False
                if not s.commit_attempted:
                    try:
                        path,boundary,ids,_=_append_current(s,a,journal=s.journal is not None)
                        _need(db.in_transaction)
                        db.set_progress_handler(None,0)
                        gate.phase="rollback";s.rollback_attempted=True;db.rollback()
                        _need(not db.in_transaction);s.rollback_acknowledged=True;rolled=True
                    except Exception:pass
                try:
                    close_attempted=True;s.writer_close_attempted=True;db.close();s.writer_close_acknowledged=True;db=None
                    if rolled:
                        _append_current(s,a)
                        _need(pm._file_pin(path,b.identity)==s.permit.memory_sha256)
                        _read_inventory(path,ids,d,s.permit.inventory,s.permit.metadata,boundary)
                        _append_current(s,a)
                        _need(pm._file_pin(path,b.identity)==s.permit.memory_sha256)
                        # Exact full prefile hash also proves raw parity;
                        # independent harness observes logical parity separately.
                        phase="HOLD_ROLLED_BACK"
                except Exception:pass
        elif s is not None and s.commit_attempted:phase="UNCERTAIN"
        _finish(s,phase)
        return Outcome(phase)

def readback_selected_source(b,owner,permit,p,c,revision,query,query_vector,k):
    s=None
    try:
        _shape(b,p,c,revision)
        _need(type(permit) is SelectedSourceReadPermit and permit.owner is owner
              and isinstance(owner,ReadOwner) and isinstance(permit.issuer,ReadIssuer)
              and isinstance(permit.parity_owner,ParityOwner) and type(permit.parity) is ParityWitness
              and _id(permit.read_id) and _deadline(permit.expires_ns) and type(k) is int and permit.k==k)
        q=pm._validate_permit(permit.inner,query,query_vector,k)
        aa,fa,d=_parts(b)
        _need(permit.inner.project_id==p and permit.inner.conversation_id==c and permit.inner.identity==b.identity)
        s=_slot(b,"COMMIT_ACKNOWLEDGED_READBACK_PENDING")
        a=s.append;s.read=permit
        roles=(owner,permit.issuer,permit.parity_owner,a.issuer,b.origin_owner,aa.issuer,aa.file_owner,fa.directory_owner)
        _need(len({id(v) for v in roles})==len(roles) and permit.commit is s.commit
              and permit.parity.commit is s.commit and permit.read_id not in (a.append_id,s.permit.capture_id,aa.source_id,
                   aa.approval_id,fa.approval_id,fa.session_id,d.approval_id,d.generation,b.session_id,p,c))
        inner=permit.inner;facts=_facts(d)
        _need(_id(inner.approval_id) and inner.approval_id not in (permit.read_id,a.append_id,s.permit.capture_id,
              aa.source_id,aa.approval_id,fa.approval_id,fa.session_id,d.approval_id,d.generation,b.session_id,p,c))
        _need((inner.root_sha256,inner.project_anchor_sha256,inner.project_ledger_sha256,inner.project_metadata_sha256)==
              (facts.root_sha256,facts.project_anchor_sha256,facts.project_ledger_sha256,facts.project_metadata_sha256)
              and inner.inventory==a.after_inventory and inner.memory_file_sha256==s.commit.memory_sha256
              and inner.inventory_sha256==a.after_inventory_sha256)
        _need(permit.digest==_sha(["selected-source-read-v1",permit.read_id,s.permit.capture_id,a.append_id,p,c,
                    revision,s.origin.packet.packet_sha256,s.commit.memory_sha256,a.after_metadata_sha256,inner.query_sha256,k]))
        def current():
            source._lane(d)
            _need(_deadline(permit.expires_ns))
            x=_fresh(s,permit.issuer,permit.issuer.approved_read,permit.issuer.observe_read,permit)
            _need(x.owner is owner and x.issuer is permit.issuer and x.commit is s.commit and x.inner is inner
                  and x.parity is permit.parity and x.parity_owner is permit.parity_owner)
            observed=owner.observe_read_owner()
            _need(type(observed) is SelectedSourceReadPermit and observed is not permit and observed==permit
                  and observed.inner is inner and observed.commit is s.commit and observed.owner is owner
                  and observed.issuer is permit.issuer and observed.parity is permit.parity
                  and observed.parity_owner is permit.parity_owner
                  and all(observed is not v for v in s.seen));s.seen.append(observed)
            parity=permit.parity_owner.observed_parity()
            _need(parity is permit.parity and all(pm._hex(x,64) for x in (
                parity.selected_before_sha256,parity.peer_before_sha256,parity.legacy_before_sha256))
                and (parity.selected_before_sha256,parity.peer_before_sha256,parity.legacy_before_sha256)==
                    (parity.selected_after_sha256,parity.peer_after_sha256,parity.legacy_after_sha256))
            result=_current(s,spent=True)
            _need(permit.issuer.approved_read() is permit and _deadline(permit.expires_ns)
                  and _physical(s)==result[0] and pm._boundary_bound(result[1]))
            tokens,root,base=_shape(b,p,c,revision,aa.source_id)
            _need(source._metadata_snapshot(d,tokens,root,base,fa)==s.physical)
            return result
        path,boundary,ids,_=current()
        pm._guard_record({"query":query,"sources":[{"source":e.source_id,"content_sha256":e.content_sha256} for e in inner.inventory]},boundary)
        current()
        _need(pm._file_pin(path,b.identity)==s.commit.memory_sha256)
        _final_physical(s,path)
        s.reader_attempted=True
        db,gate=_connect(path,False)
        with closing(db):
            gate.phase="begin";db.execute("BEGIN");gate.phase="read"
            _catalog(db,path,False);_metadata(db,ids,d,inner.inventory,a.after_metadata)
            hits=pm._selected(db,inner,q,k,boundary)
            _catalog(db,path,False);gate.phase="rollback";db.rollback()
            _need(not db.in_transaction and gate.denied==0)
        s.reader_close_acknowledged=True
        current()
        _need(pm._file_pin(path,b.identity)==s.commit.memory_sha256)
        pm._guard_record([asdict(h) for h in hits],boundary)
        current()
        _need(pm._file_pin(path,b.identity)==s.commit.memory_sha256 and pm._boundary_bound(boundary))
        _final_physical(s,path)
        _need(_deadline(permit.expires_ns))
        _finish(s,"VERIFIED_OBSERVATION")
        return ReadObservation(hits,aa.source_id,s.origin.packet.packet_sha256)
    except Exception:
        phase="UNCERTAIN" if s is not None else "HOLD"
        _finish(s,phase)
        return Outcome(phase)
