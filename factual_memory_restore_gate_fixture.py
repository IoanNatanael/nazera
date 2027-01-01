"""Read-only restore compatibility and conditional current-source copy.

The current factual store does not maintain an independent, durable latest
revision/tombstone checkpoint across all writers. A backup alone cannot prove
its freshness. While the independent original file-backed fixture is still
available, compare the backup to its exact current accepted inventory twice,
under separate trusted approval, and check a fresh empty disposable target.
Even a perfect match returns RESTORE_HOLD: no restoration or recovery claim.
No paths accepted, no arbitrary file opens, no network or live profile.
A separate explicitly approved copy writes only a fresh in-memory fixture.
The cooperating owner serializes fixture selection and connection access.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from hashlib import sha256
import json
import os
import stat
import sqlite3

import factual_memory_export_fixture as backup
from factual_catalog_v2_fixture import inspect_catalog_v2, CatalogV2Result
from factual_catalog_fixture import SCHEMA
from factual_record_codec import decode


@dataclass(frozen=True, slots=True)
class InventoryEntry:
    source: str
    revision: int
    status: str
    record_sha256: str


@dataclass(frozen=True, slots=True)
class CurrentInventory:
    project: str
    checkpoint_version: int
    export_sha256: str
    entries: tuple[InventoryEntry,...]
    source_file_identity: tuple=field(repr=False)
    operational_authority: bool=False


@dataclass(frozen=True, slots=True)
class GateSelection:
    source: backup.Selection = field(repr=False)
    target: sqlite3.Connection = field(repr=False)
    checkpoint_version: int


@dataclass(frozen=True, slots=True)
class CheckPermit:
    identifier: str
    selection: GateSelection = field(repr=False)
    witness: CurrentInventory
    approved_backup_sha256: str
    confirmed: bool
    _claim: backup.Claim = field(default_factory=backup.Claim,init=False,repr=False,compare=False)


class RestoreCheckOwner(ABC):
    """Independent cooperating fixture owner; witness never from backup."""
    @abstractmethod
    def approved_check(self) -> CheckPermit: ...
    @abstractmethod
    def observe_selection(self) -> GateSelection: ...
    @abstractmethod
    def observe_current_inventory(self) -> CurrentInventory: ...


@dataclass(frozen=True, slots=True)
class CheckResult:
    status: str
    active: int=0
    tombstones: int=0
    sha256: str|None=None
    operational_authority: bool=False


HOLD=CheckResult('HOLD')
MATCH='MATCHES_CURRENT_FIXTURE_RESTORE_HOLD'


def _need(value): backup._need(value)


def _uint(v): return type(v) is int and 1<=v<=2**53-1


def _unique(pairs):
    result={}
    for k,v in pairs:
        _need(k not in result)
        result[k]=v
    return result


def _canonical(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')


def _parse(raw,project):
    _need(type(raw) is bytes and 0<len(raw)<=backup.MAX_BYTES)
    obj=json.loads(raw.decode('utf-8','strict'),object_pairs_hook=_unique)
    _need(type(obj) is dict and set(obj)=={'version','scope','records'}
          and obj['version']==backup.VERSION and obj['scope']=='project:'+project
          and type(obj['records']) is list and len(obj['records'])<=backup.MAX_ROWS
          and _canonical(obj)==raw)
    entries=[];active=deleted=0;previous=''
    for item in obj['records']:
        encoded=_canonical(item)
        record=decode(encoded)
        _need(record.scope=='project:'+project and record.provenance=='USER_REPORTED'
              and record.status in ('active','deleted') and record.source_message_id>previous)
        previous=record.source_message_id
        entries.append(InventoryEntry(record.source_message_id,record.revision,
            record.status,sha256(encoded).hexdigest()))
        active+=record.status=='active'
        deleted+=record.status=='deleted'
    return tuple(entries),active,deleted


def _file_backed(conn):
    # No path is accepted from a request, opened, stat'ed or exported.
    # A nonempty SQLite main filename is only a cooperating fixture condition,
    # not proof of durable latest checkpoint or native file ownership.
    db=conn.execute('PRAGMA database_list').fetchall()
    main=[r for r in db if r[1]=='main']
    _need(len(main)==1 and all(r[1] in ('main','temp') for r in db))
    filename=main[0][2]
    _need(type(filename) is str and filename.startswith('/tmp/') and os.path.realpath(filename)==filename)
    st=os.lstat(filename)
    _need(stat.S_ISREG(st.st_mode) and st.st_nlink==1)
    return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)


def _fresh_target(conn,projects):
    _need(type(conn) is sqlite3.Connection and not conn.in_transaction)
    db=conn.execute('PRAGMA database_list').fetchall()
    _need(len([r for r in db if r[1]=='main' and r[2]==''])==1
          and all(r[1] in ('main','temp') for r in db))
    result=inspect_catalog_v2(conn,projects,enabled=True,stop=False)
    _need(result.status=='READY_METADATA_ONLY' and result.operational_authority is False
          and (result.legacy,result.project_vector,result.factual,result.pending)==(0,0,0,0))


def read_current_inventory(source,checkpoint_version):
    """Independent original-source observation; no backup argument or bytes."""
    backup._shape(source)
    _need(_uint(checkpoint_version))
    identity=_file_backed(source.connection)
    raw,a,d=backup._read(source)
    entries,aa,dd=_parse(raw,source.project)
    _need((a,d)==(aa,dd))
    _need(_file_backed(source.connection)==identity)
    return CurrentInventory(source.project,checkpoint_version,sha256(raw).hexdigest(),entries,identity)


def _authorized(owner,permit):
    _need(isinstance(owner,RestoreCheckOwner) and type(permit) is CheckPermit
          and backup._hex(permit.identifier,32) and permit.confirmed is True
          and backup._hex(permit.approved_backup_sha256,64)
          and owner.approved_check() is permit)


def _current(owner,permit,check_target=True):
    _authorized(owner,permit)
    s=permit.selection
    _need(type(s) is GateSelection and s.source.connection is not s.target
          and _uint(s.checkpoint_version))
    backup._shape(s.source)
    now=owner.observe_selection()
    _need(type(now) is GateSelection and now is not s and now==s
          and now.source.connection is s.source.connection and now.target is s.target)
    backup._shape(now.source)
    if check_target: _fresh_target(s.target,s.source.registered_projects)
    w=owner.observe_current_inventory()
    _need(type(w) is CurrentInventory and type(permit.witness) is CurrentInventory
          and w is not permit.witness and w==permit.witness
          and w.project==s.source.project and w.checkpoint_version==s.checkpoint_version
          and w.operational_authority is False
          and read_current_inventory(s.source,s.checkpoint_version)==w)
    _authorized(owner,permit)
    return w


def _pure_source(s,w,raw,a,d):
    _need(_file_backed(s.connection)==w.source_file_identity)
    _need(backup._read(s)==(raw,a,d))
    _need(_file_backed(s.connection)==w.source_file_identity)


def check_restore(owner,permit,raw):
    """Only compatibility with *currently observable* original; never restore."""
    try:
        _authorized(owner,permit)
        _need(permit._claim.take())
        w=_current(owner,permit)
        _need(type(raw) is bytes and 0<len(raw)<=backup.MAX_BYTES
              and sha256(raw).hexdigest()==permit.approved_backup_sha256==w.export_sha256)
        entries,a,d=_parse(raw,w.project)
        _need(entries==w.entries)
        # Re-read source independently as exact canonical bytes; no digest-only
        # trust, no backup-derived checkpoint, no target mutation.
        current,ca,cd=backup._read(permit.selection.source)
        _need(current==raw and (ca,cd)==(a,d) and _current(owner,permit)==w)
        # Final pure checks after every owner callback; callback-induced changes
        # cannot pass merely because an earlier inventory was exact.
        _pure_source(permit.selection.source,w,raw,a,d)
        _fresh_target(permit.selection.target,permit.selection.source.registered_projects)
        result=CheckResult(MATCH,a,d,w.export_sha256)
        _need(permit._claim.issue(result))
        return result
    except Exception:
        return HOLD


@dataclass(frozen=True, slots=True)
class ClonePermit:
    identifier: str
    original: CheckPermit=field(repr=False)
    check: CheckResult
    confirmed: bool
    _claim: backup.Claim=field(default_factory=backup.Claim,init=False,repr=False,compare=False)


class CurrentCloneOwner(RestoreCheckOwner):
    @abstractmethod
    def approved_clone(self) -> ClonePermit: ...


def _clone_authorized(owner,permit):
    _need(isinstance(owner,CurrentCloneOwner) and type(permit) is ClonePermit
          and backup._hex(permit.identifier,32) and permit.identifier!=permit.original.identifier
          and permit.confirmed is True and owner.approved_clone() is permit)
    _authorized(owner,permit.original)


def _records(raw):
    return tuple(decode(_canonical(item)) for item in json.loads(raw)['records'])


def _target_readback(db,scope,raw):
    from factual_store_fixture import unpack,scope_key,SPACE
    key=scope_key(scope)
    rows=db.execute('SELECT id,source,content,vector,ts FROM main.chunks ORDER BY source COLLATE BINARY,id COLLATE BINARY LIMIT ?',
                    (backup.MAX_ROWS+1,)).fetchall()
    records=tuple(unpack(row,scope,key) for row in rows)
    # Verify exact selected records and no extra namespace/row; unpack does
    # not receive space so independently inspect every row's namespace.
    _need(db.execute('SELECT DISTINCT space,scope FROM main.chunks').fetchall() in ([],[(SPACE,key)]))
    _need(records==_records(raw))


def _committed_target(db,projects,scope,raw,count):
    catalog=inspect_catalog_v2(db,projects,enabled=True,stop=False)
    _need(type(catalog) is CatalogV2Result and catalog.status=='READY_METADATA_ONLY'
          and catalog.operational_authority is False and catalog.factual==count
          and (catalog.legacy,catalog.project_vector,catalog.pending)==(0,0,0))
    _target_readback(db,scope,raw)


def _transaction_target_schema(db):
    # The catalog requires an idle query-only connection; before commit use
    # the same exact schema/namespace checks without changing the transaction.
    _need(db.in_transaction and db.row_factory is None and db.text_factory is str
          and db.execute('PRAGMA query_only').fetchone()==(0,))
    databases=db.execute('PRAGMA database_list').fetchall()
    _need(len([r for r in databases if r[1]=='main' and r[2]==''])==1
          and all(r[1] in ('main','temp') for r in databases)
          and db.execute('SELECT 1 FROM temp.sqlite_schema LIMIT 1').fetchone() is None
          and db.execute('SELECT type,name,tbl_name,sql FROM main.sqlite_schema ORDER BY name COLLATE BINARY LIMIT 3').fetchall()==[
              ('table','chunks','chunks',SCHEMA),('index','sqlite_autoindex_chunks_1','chunks',None)])


def clone_current_fixture(owner,permit,raw):
    """Atomic **copy** into fresh in-memory fixture, with original still present.

    Not a disaster restore: source must remain accessible and independently
    current before/after commit. No persistent target or production schema.
    Ambiguous commit/control/readback is UNCERTAIN; consumed approval never
    retried. Precommit failures roll back the entire batch.
    """
    from factual_store_fixture import scope_key,identity,SPACE
    from factual_record_codec import encode
    conn=None;opened=False;commit_attempted=False
    try:
        _clone_authorized(owner,permit)
        original=permit.original
        _need(permit._claim.take() and type(permit.check) is CheckResult
              and permit.check.status==MATCH and original._claim.take_export(permit.check))
        w=_current(owner,original)
        _need(type(raw) is bytes and 0<len(raw)<=backup.MAX_BYTES
              and sha256(raw).hexdigest()==original.approved_backup_sha256==w.export_sha256
              and permit.check.sha256==w.export_sha256)
        entries,a,d=_parse(raw,w.project)
        _need(entries==w.entries and (a,d)==(permit.check.active,permit.check.tombstones))
        current,ca,cd=backup._read(original.selection.source)
        _need((raw,a,d)==(current,ca,cd))
        _clone_authorized(owner,permit)
        _need(_current(owner,original)==w)
        _pure_source(original.selection.source,w,raw,a,d)
        _fresh_target(original.selection.target,original.selection.source.registered_projects)
        conn=original.selection.target
        scope='project:'+w.project;key=scope_key(scope)
        # Exact prechecked disposable target only; query_only is restored
        # on every exit. No file path or target profile is accepted.
        opened=True
        conn.execute('PRAGMA query_only=OFF')
        conn.execute('BEGIN IMMEDIATE')
        _need(conn.execute('SELECT COUNT(*) FROM main.chunks').fetchone()==(0,))
        for record in _records(raw):
            conn.execute('INSERT INTO main.chunks (id,space,source,scope,content,vector,ts) VALUES (?,?,?,?,?,NULL,?)',
                (identity(key,record.source_message_id),SPACE,record.source_message_id,key,
                 encode(record).decode('utf-8'),record.timestamp))
        _target_readback(conn,scope,raw)
        _clone_authorized(owner,permit)
        _need(_current(owner,original,check_target=False)==w)
        _pure_source(original.selection.source,w,raw,a,d)
        _transaction_target_schema(conn)
        _target_readback(conn,scope,raw)
        commit_attempted=True
        conn.commit()
        conn.execute('PRAGMA query_only=ON')
        # Exact query-only schema and row totals after commit.
        _committed_target(conn,original.selection.source.registered_projects,scope,raw,a+d)
        _clone_authorized(owner,permit)
        _need(_current(owner,original,check_target=False)==w)
        _pure_source(original.selection.source,w,raw,a,d)
        # Final pure check after every callback, no owner call after this.
        _committed_target(conn,original.selection.source.registered_projects,scope,raw,a+d)
        return CheckResult('CLONED_CURRENT_FIXTURE',a,d,w.export_sha256)
    except Exception:
        if opened:
            try:
                if conn.in_transaction:conn.rollback()
                conn.execute('PRAGMA query_only=ON')
                if not commit_attempted:
                    _fresh_target(conn,permit.original.selection.source.registered_projects)
            except Exception:
                return CheckResult('UNCERTAIN')
        return CheckResult('UNCERTAIN') if commit_attempted else HOLD
