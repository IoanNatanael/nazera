"""Dedicated disposable proof-reuse SQLite fixture; never a production DB.

Existing factual V1/V2 and project memory schemas are unchanged. Only a
trusted, independently observed fixture authority may submit immutable,
nonsecret alias-only evidence and explicit invalidation events. The caller
owns an exclusive idle connection, serializes control/state changes and
provisions this exact schema externally. No network, billing/credential
access, provider verification, operational authority or physical security.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict, field
import json
import re
import sqlite3

from factual_record_codec import _SECRET
from memory_proof_reuse import Proof, Decision, decide

VERSION = 'proof_reuse_store_fixture_v1'
SCHEMA = ('CREATE TABLE proof_events (event_id TEXT PRIMARY KEY NOT NULL, '
          'account TEXT NOT NULL, project TEXT NOT NULL, proposition TEXT NOT NULL, '
          'source TEXT NOT NULL, canonical TEXT NOT NULL)')
MAX_EVENTS = 256
MAX_EVENT_BYTES = 2048
MAX_TIME = 2**53-1
VERIFIED = 'INDEPENDENTLY_OBSERVED_FIXTURE'


@dataclass(frozen=True, slots=True)
class Evidence:
    event_id: str
    account: str
    project: str
    proposition: str
    source: str
    checked: int
    expiry: int
    result: str
    provenance: str


@dataclass(frozen=True, slots=True)
class Invalidation:
    event_id: str
    account: str
    project: str
    proposition: str
    source: str
    checked: int
    target_evidence_id: str
    provenance: str


@dataclass(frozen=True, slots=True)
class Approval:
    version: str
    approval_id: str
    connection: sqlite3.Connection = field(repr=False)
    account: str
    project: str
    proposition: str
    action: str
    event: Evidence | Invalidation | None = field(repr=False)
    now: int
    enabled: bool
    stop: bool
    confirmed: bool


class FixtureAuthority(ABC):
    """Independent cooperating fixture owner; never a model or request caller."""

    @abstractmethod
    def approved(self) -> Approval: ...

    @abstractmethod
    def observe(self) -> Approval: ...

    @abstractmethod
    def claim(self, approval: Approval) -> bool:
        """Consume this exact unique approval once, including HOLD."""


@dataclass(frozen=True, slots=True)
class WriteResult:
    status: str
    operational_authority: bool = False
    billing_inference: bool = False


@dataclass(frozen=True, slots=True)
class EvidenceMetadata:
    evidence_id: str
    source: str
    checked: int
    expiry: int
    provenance: str


@dataclass(frozen=True, slots=True)
class ReuseProjection:
    state: str
    reason: str
    independent_count: int = 0
    evidence: tuple = ()
    operational_authority: bool = False
    billing_inference: bool = False


HOLD = WriteResult('HOLD')
UNCERTAIN = WriteResult('UNCERTAIN')


def _need(condition):
    if not condition:
        raise ValueError('HOLD')


def _alias(value):
    return (type(value) is str and re.fullmatch('[a-z0-9][a-z0-9_-]{0,63}',value) is not None
            and not _SECRET.search(value))


def _time(value):
    return type(value) is int and 0 <= value <= MAX_TIME


def _scope(event):
    return event.account,event.project,event.proposition


def _event(event):
    _need(type(event) in (Evidence,Invalidation)
          and all(_alias(v) for v in (event.event_id,event.account,event.project,event.proposition,event.source))
          and _time(event.checked) and type(event.provenance) is str and event.provenance == VERIFIED)
    if type(event) is Evidence:
        _need(_time(event.expiry) and event.checked < event.expiry and type(event.result) is str
              and event.result in ('CONFIRMED','CONTRADICTED','UNKNOWN'))
    else:
        _need(_alias(event.target_evidence_id) and event.event_id != event.target_evidence_id)
    return event


def _encode(event):
    _event(event)
    raw = json.dumps({'type':'EVIDENCE' if type(event) is Evidence else 'INVALIDATION',**asdict(event)},
                     ensure_ascii=True,sort_keys=True,separators=(',',':'),allow_nan=False)
    _need(0 < len(raw) <= MAX_EVENT_BYTES)
    return raw


def _pairs(pairs):
    result={}
    for k,v in pairs:
        _need(k not in result)
        result[k]=v
    return result


def _decode(raw):
    _need(type(raw) is str and 0 < len(raw) <= MAX_EVENT_BYTES and raw.isascii())
    obj=json.loads(raw,object_pairs_hook=_pairs)
    kind=obj.pop('type')
    cls=Evidence if kind=='EVIDENCE' else Invalidation if kind=='INVALIDATION' else None
    _need(cls is not None and set(obj)==set(cls.__dataclass_fields__))
    event=cls(**obj)
    _need(_encode(event)==raw)
    return event


def _query(conn,sql,args=()):
    cursor=conn.execute(sql,args)
    try:
        return cursor.fetchall()
    finally:
        cursor.close()


def _schema(conn,write):
    _need(type(conn) is sqlite3.Connection and not conn.in_transaction
          and conn.row_factory is None and conn.text_factory is str)
    databases=_query(conn,'PRAGMA database_list')
    _need(all(r[1] in ('main','temp') for r in databases)
          and sum(r[1]=='main' for r in databases)==1)
    _need(_query(conn,'PRAGMA query_only')==[(0 if write else 1,)]
          and _query(conn,'PRAGMA encoding')==[('UTF-8',)])
    journal=_query(conn,'PRAGMA main.journal_mode')
    _need(journal==[('delete',)] or (journal==[('memory',)] and
          any(r[1]=='main' and r[2]=='' for r in databases)))
    _need(not _query(conn,'SELECT 1 FROM temp.sqlite_schema LIMIT 1'))
    _need(_query(conn,"SELECT type,name,tbl_name,CASE WHEN sql IS NULL OR "
                "length(CAST(sql AS BLOB))<=8192 THEN sql ELSE '__oversize__' END "
                "FROM main.sqlite_schema ORDER BY name COLLATE BINARY LIMIT 3")==[
                    ('table','proof_events','proof_events',SCHEMA),
                    ('index','sqlite_autoindex_proof_events_1','proof_events',None)])


def _count(conn):
    count,=_query(conn,'SELECT COUNT(*) FROM main.proof_events')
    _need(type(count[0]) is int and 0 <= count[0] <= MAX_EVENTS)
    return count[0]


def _row(row):
    _need(type(row) is tuple and len(row)==6)
    event=_decode(row[5])
    _need(row[:5]==(event.event_id,event.account,event.project,event.proposition,event.source))
    return event


def _selected(conn,scope):
    rows=_query(conn,"SELECT CASE WHEN typeof(event_id)='text' AND length(CAST(event_id AS BLOB))<=64 THEN event_id END,"
                     "account,project,proposition,CASE WHEN typeof(source)='text' AND length(CAST(source AS BLOB))<=64 THEN source END,"
                     'CASE WHEN typeof(canonical)=\'text\' AND length(CAST(canonical AS BLOB))<=? '
                     'THEN canonical END FROM main.proof_events '
                     'WHERE account=? AND project=? AND proposition=? '
                     'ORDER BY event_id COLLATE BINARY LIMIT ?',
                (MAX_EVENT_BYTES,*scope,MAX_EVENTS+1))
    _need(len(rows)<=MAX_EVENTS)
    events=tuple(_row(r) for r in rows)
    _need(all(_scope(e)==scope for e in events)
          and len({e.event_id for e in events})==len(events)
          and len({e.source for e in events})==len(events))
    by_id={e.event_id:e for e in events}
    for e in events:
        if type(e) is Invalidation:
            target=by_id.get(e.target_evidence_id)
            _need(type(target) is Evidence and target.checked <= e.checked)
    return events


def _shape(a,conn,scope,action,event,now,enabled,stop):
    _need(type(a) is Approval and type(a.version) is str and a.version==VERSION
          and _alias(a.approval_id) and type(conn) is sqlite3.Connection and a.connection is conn
          and type(scope) is tuple and len(scope)==3 and all(_alias(v) for v in scope)
          and all(_alias(v) for v in _scope(a)) and _scope(a)==scope
          and type(a.action) is str and a.action==action
          and _time(now) and _time(a.now) and a.now==now
          and enabled is True and a.enabled is True and stop is False and a.stop is False
          and a.confirmed is True)
    if action=='REUSE':
        _need(event is None and a.event is None)
    else:
        cls=Evidence if action=='RECORD' else Invalidation if action=='INVALIDATE' else None
        _need(cls is not None and type(event) is cls and type(a.event) is cls
              and _event(event)==_event(a.event) and _scope(event)==scope
              and event.checked<=now and a.approval_id!=event.event_id)


def _current(issuer,a,*args):
    _need(isinstance(issuer,FixtureAuthority) and issuer.approved() is a)
    _shape(a,*args)
    current=issuer.observe()
    _shape(current,*args)
    _need(current is not a and current==a and issuer.approved() is a)
    _schema(args[0],args[2]!='REUSE')


def append_event(issuer,approval,connection,event,*,account,project,proposition,now,enabled,stop):
    """Claim once, append exact immutable observation, prove selected readback."""
    attempted=False
    try:
        action='RECORD' if type(event) is Evidence else 'INVALIDATE'
        scope=(account,project,proposition)
        args=(connection,scope,action,event,now,enabled,stop)
        _current(issuer,approval,*args)
        _need(issuer.claim(approval) is True)
        _current(issuer,approval,*args)
        count=_count(connection)
        before=_selected(connection,scope)
        count_before=count
        # Globally unique event aliases cannot be retargeted to another scope.
        # Only metadata needed for collision checking; no foreign literal.
        collision=_query(connection,"SELECT CASE WHEN typeof(account)='text' AND length(CAST(account AS BLOB))<=64 THEN account END,"
                         "CASE WHEN typeof(project)='text' AND length(CAST(project AS BLOB))<=64 THEN project END,"
                         "CASE WHEN typeof(proposition)='text' AND length(CAST(proposition AS BLOB))<=64 THEN proposition END "
                         "FROM main.proof_events WHERE event_id=?",(event.event_id,))
        if collision:
            _need(collision==[scope] and event in before)
            _current(issuer,approval,*args)
            _need(_selected(connection,scope)==before and _count(connection)==count)
            return WriteResult('UNCHANGED')
        _need(count<MAX_EVENTS and all(e.source!=event.source for e in before))
        if type(event) is Invalidation:
            _need(any(type(e) is Evidence and e.event_id==event.target_evidence_id
                      and e.checked<=event.checked for e in before))
        _current(issuer,approval,*args)
        _need(_selected(connection,scope)==before and _count(connection)==count_before)
        canonical=_encode(event)
        attempted=True
        connection.execute('BEGIN IMMEDIATE')
        try:
            connection.execute('INSERT INTO main.proof_events VALUES (?,?,?,?,?,?)',
                               (event.event_id,*scope,event.source,canonical))
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        _current(issuer,approval,*args)
        expected=tuple(sorted((*before,event),key=lambda e:e.event_id))
        _need(_selected(connection,scope)==expected and _count(connection)==count_before+1)
        return WriteResult('STORED')
    except Exception:
        return UNCERTAIN if attempted else HOLD


def _recheck(reason):
    return ReuseProjection('REVERIFY_SPECIFIC',reason)


def _decide(events,scope,now):
    if not events:
        return _recheck('MISSING_OR_INVALID_EVIDENCE')
    if any(e.checked>now for e in events):
        return _recheck('EXPIRED_OR_FUTURE_PROOF')
    # Preserve all historical contradictions and invalidations. Only a new
    # pair of independent confirmations checked strictly after the latest
    # blocker can requalify this exact proposition; no in-place overwrite.
    blockers=[e for e in events if type(e) is Invalidation or
              (type(e) is Evidence and e.result!='CONFIRMED')]
    barrier=max((e.checked for e in blockers),default=-1)
    current=tuple(e for e in events if type(e) is Evidence and e.result=='CONFIRMED'
                  and e.checked>barrier and e.checked<=now<e.expiry)
    if len(current)<2:
        if blockers:
            return _recheck('CONFLICT_OR_INVALIDATION' if any(type(e) is Invalidation or e.result=='CONTRADICTED'
                                                          for e in blockers) else 'UNVERIFIED_PROOF')
        if any(type(e) is Evidence and e.expiry<=now for e in events):
            return _recheck('EXPIRED_OR_FUTURE_PROOF')
        return _recheck('INSUFFICIENT_INDEPENDENT_EVIDENCE')
    # Reuse the original pure policy for the currently qualifying cohort.
    # Old expired observations remain history and do not poison a fresh pair.
    proofs=tuple(Proof(*scope,e.event_id,e.checked,e.expiry,e.result,True,False,False) for e in current)
    decision=decide(*scope,proofs,now=now,stop=False,enabled=True)
    _need(type(decision) is Decision and decision.state=='REUSE_FACT'
          and decision.operational_authority is False and decision.billing_inference is False
          and decision.independent_count==len(current))
    # Two newest exact witnesses suffice for a bounded context projection.
    # independent_count still represents the complete qualifying cohort.
    witnesses=sorted(current,key=lambda e:(-e.checked,e.event_id))[:2]
    metadata=tuple(EvidenceMetadata(e.event_id,e.source,e.checked,e.expiry,e.provenance)
                   for e in witnesses)
    return ReuseProjection(decision.state,decision.reason,decision.independent_count,metadata)


def reuse(issuer,approval,connection,*,account,project,proposition,now,enabled,stop):
    """Read selected proof metadata after restart; never infer billing/authority."""
    if stop is not False or enabled is not True:
        return _recheck('STOP_OR_OFF')
    try:
        scope=(account,project,proposition)
        args=(connection,scope,'REUSE',None,now,enabled,stop)
        _current(issuer,approval,*args)
        _need(issuer.claim(approval) is True)
        _current(issuer,approval,*args)
        count=_count(connection)
        first=_selected(connection,scope)
        result=_decide(first,scope,now)
        _current(issuer,approval,*args)
        final=_selected(connection,scope)
        _need(first==final and count==_count(connection) and result==_decide(final,scope,now))
        return result
    except Exception:
        return _recheck('INVALID_APPROVAL_OR_STORE')
