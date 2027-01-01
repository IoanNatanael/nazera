"""Detached, project-only factual backup export from an exclusive fixture.

Export is two explicit independently approved phases. Preview exposes only
bounded counts, digest, byte length; confirmation returns the exact canonical
bytes after fresh selected-scope, store, digest and authority parity checks.
No path, network, live credential lookup, pending literal, write or restore.
The cooperating owner serializes selection and DB access; this is NOT native
authentication or protection against a hostile concurrent database writer.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from hashlib import sha256
import json
import re
import sqlite3
import threading

from export_guard import contains_secret
from factual_catalog_v2_fixture import inspect_catalog_v2, CatalogV2Result
from factual_record_codec import MAX_RECORD, FactualRecord, encode
from factual_store_fixture import gate, unpack, SPACE

VERSION = 'factual_memory_export_fixture_v1'
MAX_ROWS = 512
MAX_BYTES = 256 * 1024
FIXED_NAME = 'factual-memory.json'


@dataclass(frozen=True, slots=True)
class Selection:
    connection: sqlite3.Connection = field(repr=False)
    registered_projects: tuple
    project: str
    generation: int
    session: str = field(repr=False)
    enabled: bool
    stop: bool
    synthetic_guard_values: tuple = field(repr=False)


class Claim:
    def __init__(self):
        self.lock=threading.Lock()
        self.used=False
        self.issued=None
        self.export_used=False

    def take(self):
        with self.lock:
            if self.used: return False
            self.used=True
            return True

    def issue(self, value):
        with self.lock:
            if not self.used or self.issued is not None: return False
            self.issued=value
            return True

    def take_export(self, value):
        with self.lock:
            if self.issued is not value or self.export_used: return False
            self.export_used=True
            return True


@dataclass(frozen=True, slots=True)
class PreviewPermit:
    identifier: str
    selection: Selection = field(repr=False)
    approved: bool
    _claim: Claim = field(default_factory=Claim, init=False, repr=False, compare=False)


@dataclass(frozen=True, slots=True)
class ExportPreview:
    version: str
    status: str
    preview_id: str
    scope: str
    active: int
    tombstones: int
    size: int
    sha256: str
    filename: str = FIXED_NAME
    operational_authority: bool = False


@dataclass(frozen=True, slots=True)
class ExportPermit:
    identifier: str
    original: PreviewPermit = field(repr=False)
    preview: ExportPreview
    confirmed: bool
    _claim: Claim = field(default_factory=Claim, init=False, repr=False, compare=False)


class ExportFixtureOwner(ABC):
    """Independent cooperating fixture owner; never caller/model input."""
    @abstractmethod
    def observe_selection(self) -> Selection: ...
    @abstractmethod
    def approved_preview(self) -> PreviewPermit: ...
    @abstractmethod
    def approved_export(self) -> ExportPermit: ...


@dataclass(frozen=True, slots=True)
class ExportResult:
    status: str
    raw: bytes = field(default=b'',repr=False)
    filename: str | None = None
    sha256: str | None = None
    operational_authority: bool = False


HOLD = ExportResult('HOLD')


def _need(value):
    if not value:
        raise ValueError('HOLD')


def _hex(value, size):
    return type(value) is str and re.fullmatch('[a-f0-9]{%d}'%size,value) is not None


def _shape(s):
    _need(type(s) is Selection and type(s.connection) is sqlite3.Connection
          and type(s.registered_projects) is tuple and 1<=len(s.registered_projects)<=256
          and all(_hex(p,32) for p in s.registered_projects)
          and len(set(s.registered_projects))==len(s.registered_projects)
          and _hex(s.project,32) and s.project in s.registered_projects
          and type(s.generation) is int and 0<=s.generation<=2**53-1
          and _hex(s.session,32) and s.enabled is True and s.stop is False
          and type(s.synthetic_guard_values) is tuple and len(s.synthetic_guard_values)<=32
          and all(type(v) is str and 0<len(v.encode('utf-8','strict'))<=512
                  for v in s.synthetic_guard_values))


def _authorized(owner, permit, approval=None):
    _need(isinstance(owner,ExportFixtureOwner) and type(permit) is PreviewPermit
          and _hex(permit.identifier,32) and permit.approved is True
          and owner.approved_preview() is permit)
    if approval is not None:
        _need(type(approval) is ExportPermit and _hex(approval.identifier,32)
              and approval.identifier!=permit.identifier and approval.original is permit
              and approval.confirmed is True and owner.approved_export() is approval)


def _current(owner, permit, approval=None):
    _authorized(owner,permit,approval)
    _shape(permit.selection)
    now=owner.observe_selection()
    _shape(now)
    _need(now is not permit.selection and now==permit.selection
          and now.connection is permit.selection.connection
          and owner.approved_preview() is permit)
    _authorized(owner,permit,approval)


def _catalog(s):
    result=inspect_catalog_v2(s.connection,s.registered_projects,enabled=s.enabled,stop=s.stop)
    _need(type(result) is CatalogV2Result and result.status=='READY_METADATA_ONLY'
          and result.operational_authority is False)
    return result


def _read(s):
    conn=s.connection
    catalog=_catalog(s)
    scope='project:'+s.project
    key=gate(conn,scope,s.enabled,s.stop)
    cursor=conn.execute('''SELECT
      CASE WHEN typeof(id)='text' AND length(CAST(id AS BLOB))=64 THEN id END,
      CASE WHEN typeof(source)='text' AND length(CAST(source AS BLOB))=32 THEN source END,
      CASE WHEN typeof(content)='text' AND length(CAST(content AS BLOB))<=?
      THEN content END, CASE WHEN vector IS NULL THEN NULL ELSE 'INVALID' END,ts FROM main.chunks
      WHERE space=? AND scope=? ORDER BY source COLLATE BINARY,id COLLATE BINARY LIMIT ?''',
      (MAX_RECORD,SPACE,key,MAX_ROWS+1))
    try:
        rows=cursor.fetchall()
    finally:
        cursor.close()
    _need(len(rows)<=MAX_ROWS)
    records=[];seen=set();active=deleted=0;total=0
    for row in rows:
        rec=unpack(row,scope,key)
        _need(type(rec) is FactualRecord and rec.scope==scope
              and rec.status in ('active','deleted') and rec.provenance=='USER_REPORTED'
              and rec.source_message_id not in seen)
        canonical=encode(rec)
        total+=len(canonical)
        _need(total<=MAX_BYTES)
        seen.add(rec.source_message_id)
        active+=rec.status=='active'
        deleted+=rec.status=='deleted'
        records.append(json.loads(canonical))
    raw=json.dumps({'version':VERSION,'scope':scope,'records':records},
        ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')
    _need(len(raw)<=MAX_BYTES and _catalog(s)==catalog
          and not contains_secret(raw,set(s.synthetic_guard_values)|{
              'SENSITIVE_FIXTURE_SENTINEL','SYNTHETIC_KNOWN_SECRET'}))
    return raw,active,deleted


def _summary(permit, raw, active, deleted):
    return ExportPreview(VERSION,'EXPORT_CONFIRMATION_REQUIRED',permit.identifier,
                         'project:'+permit.selection.project,active,deleted,
                         len(raw),sha256(raw).hexdigest())


def prepare_export(owner, permit):
    try:
        _authorized(owner,permit)
        _need(permit._claim.take())
        _current(owner,permit)
        raw,a,d=_read(permit.selection)
        _current(owner,permit)
        # The final owner callback can retire/correct a selected record while
        # selection metadata stays identical. Require fresh canonical parity
        # after all callbacks before even publishing the preview summary.
        _need(_read(permit.selection)==(raw,a,d))
        result=_summary(permit,raw,a,d)
        _need(permit._claim.issue(result))
        return result
    except Exception:
        return HOLD


def confirm_export(owner, approval):
    try:
        _need(type(approval) is ExportPermit)
        permit=approval.original
        _authorized(owner,permit,approval)
        _need(approval._claim.take() and type(approval.preview) is ExportPreview
              and permit._claim.take_export(approval.preview))
        _current(owner,permit,approval)
        raw,a,d=_read(permit.selection)
        _need(_summary(permit,raw,a,d)==approval.preview)
        _current(owner,permit,approval)
        # Exact second read, not cached bytes or a count-only check.
        current,c,d2=_read(permit.selection)
        _need((raw,a,d)==(current,c,d2))
        _current(owner,permit,approval)
        # Never release cached bytes after a callback-induced correction or
        # logical deletion. No further owner callbacks follow this read.
        _need(_read(permit.selection)==(raw,a,d))
        return ExportResult('EXPORTED_BYTES',raw,FIXED_NAME,sha256(raw).hexdigest())
    except Exception:
        return HOLD
