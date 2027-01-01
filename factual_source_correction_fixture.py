"""Explicit cross-message factual correction in a disposable chunks fixture.

No semantic conflict detection, model authority, live profile, source mutation
or implicit memory change. A cooperating owner supplies an independently
approved exact old/new selection and current user snapshot, and serializes
selection, time, source and control changes with this transaction. One permit
object is spent before mutation; a committed old tombstone prevents replay
after restart. Uncommitted permit spend is in-process, not a durable approval
ledger: never reconstruct or automatically replay old approvals after restart.
Logical tombstoning preserves the old source identity, not its literal in the
factual store; it is not forensic erasure or an edit of the source history.
No partial attribute merge or new historical relationship field is inferred.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, replace
import hashlib
import sqlite3
import threading

from factual_candidate_review import LiteralApproval, review
from factual_capture_candidate import MAX_SOURCE_BYTES, SourceSnapshot, capture
from factual_pending_fixture import (
    SPACE as PENDING_SPACE, PREFIX as PENDING_PREFIX, _Hold, _ROW, _fetch,
    _hex, _key, _metadata, _need, _same_schema, _time, _unpack,
)
from factual_pending_review_fixture import _change_one
from factual_record_codec import CodecError, decode, encode
from factual_store_fixture import SPACE as ACCEPTED_SPACE, identity, scope_key

_MAX_ACCEPTED = 512
_MAX_REVISION = 2**53 - 1


@dataclass(frozen=True, slots=True)
class CorrectionSelection:
    scope: str
    old_source_id: str
    old_revision: int
    old_sha256: str
    new_source_id: str
    new_revision: int
    new_sha256: str
    new_state: str  # 'pending' or 'accepted'; digests bind exact stored records.


@dataclass(frozen=True, slots=True)
class CorrectionState:
    connection: sqlite3.Connection = field(repr=False)
    scope: str
    registered_projects: tuple
    generation: int
    session: str = field(repr=False)
    current: SourceSnapshot = field(repr=False)
    now: int
    enabled: bool = False
    stop: bool = True


class _Once:
    def __init__(self):
        self.lock = threading.Lock()
        self.spent = False

    def take(self):
        with self.lock:
            if self.spent:
                return False
            self.spent = True
            return True


@dataclass(frozen=True, slots=True)
class CorrectionPermit:
    identifier: str
    state: CorrectionState = field(repr=False)
    selection: CorrectionSelection
    source_sha256: str
    start: int
    end: int
    approved_at: int
    valid_until: int
    confirmed: bool = False
    _once: _Once = field(default_factory=_Once, init=False, repr=False, compare=False)


class CorrectionOwner(ABC):
    """Trusted fixture owner only; never inferred from model/HTTP input."""

    @abstractmethod
    def observe_correction(self) -> CorrectionState: ...

    @abstractmethod
    def approved_correction(self) -> CorrectionPermit: ...


@dataclass(frozen=True, slots=True)
class CorrectionResult:
    status: str
    operational_authority: bool = False


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _selection(s):
    _need(type(s) is CorrectionSelection and type(s.scope) is str
          and _hex(s.old_source_id, 32) and _hex(s.new_source_id, 32)
          and s.old_source_id != s.new_source_id
          and _time(s.old_revision) and 1 <= s.old_revision < _MAX_REVISION
          and _time(s.new_revision) and s.new_revision >= 1
          and _hex(s.old_sha256, 64) and _hex(s.new_sha256, 64)
          and type(s.new_state) is str and s.new_state in ('pending', 'accepted'),
          'HOLD_SELECTION')


def _observe(owner, permit):
    try:
        s = owner.observe_correction()
        approved = owner.approved_correction()
    except Exception:
        raise _Hold('HOLD_OBSERVATION') from None
    _need(type(s) is CorrectionState, 'HOLD_OBSERVATION')
    _need(s.stop is False, 'HOLD_STOP')
    _need(s.enabled is True, 'HOLD_DISABLED')
    _need(type(s.connection) is sqlite3.Connection and type(s.scope) is str
          and type(s.registered_projects) is tuple and len(s.registered_projects) <= 256
          and all(_hex(p, 32) for p in s.registered_projects)
          and len(set(s.registered_projects)) == len(s.registered_projects)
          and _time(s.generation) and _hex(s.session, 32) and _time(s.now)
          and type(s.current) is SourceSnapshot and type(s.current.role) is str
          and s.current.role == 'user', 'HOLD_OBSERVATION')
    _need(_hex(s.current.message_id, 32) and _time(s.current.revision)
          and s.current.revision >= 1 and type(s.current.scope) is str
          and type(s.current.text) is str and 0 < len(s.current.text) <= MAX_SOURCE_BYTES,
          'HOLD_SOURCE')
    _need(approved is permit and type(permit.state) is CorrectionState
          and s.connection is permit.state.connection and s == permit.state,
          'HOLD_APPROVAL_CHANGED')
    _need(permit.selection.scope == s.scope
          and (s.scope == 'personal' or s.scope.startswith('project:')
               and s.scope[8:] in s.registered_projects), 'HOLD_SCOPE')
    _need(_time(permit.approved_at) and _time(permit.valid_until)
          and permit.approved_at <= s.now < permit.valid_until
          and _hex(permit.source_sha256, 64)
          and type(permit.start) is int and type(permit.end) is int
          and permit.confirmed is True, 'HOLD_APPROVAL')
    return s


def _find(conn, scope, source, pending):
    key = _key(scope) if pending else scope_key(scope)
    space = PENDING_SPACE if pending else ACCEPTED_SPACE
    rows = _fetch(conn, _ROW+' WHERE space=? AND (id=? OR (scope=? AND source=?)) LIMIT 2',
                  (space, identity(key, source), key, source))
    _need(len(rows) <= 1, 'HOLD_STORE_CONFLICT')
    return _unpack(rows[0], scope, key, pending) if rows else None


def _active(record, now):
    return (record is not None and record.status == 'active'
            and record.timestamp <= now and (record.expiry is None or now < record.expiry))


def _selected(record, revision, digest):
    return record is not None and record.revision == revision and _sha(encode(record)) == digest


def _current_replacement(state, permit, new):
    # Both pending and already accepted modes bind the exact literal and the
    # whole current user snapshot; a quote/hypothetical is not inferred true.
    # The explicit correction permit is the trusted user's affirmation.
    current = state.current
    _need(type(current.text) is str and 0 < len(current.text) <= MAX_SOURCE_BYTES,
          'HOLD_SOURCE')
    source_bytes = current.text.encode('utf-8')
    _need(len(source_bytes) <= MAX_SOURCE_BYTES and _sha(source_bytes) == permit.source_sha256
          and new.timestamp <= permit.approved_at, 'HOLD_APPROVAL')
    raw = encode(new)
    if permit.selection.new_state == 'pending':
        approval = LiteralApproval(permit.selection.new_sha256, permit.source_sha256,
                                   permit.start, permit.end, permit.approved_at,
                                   permit.valid_until)
        result = review(raw, current=current, scope=state.scope, start=permit.start,
                        end=permit.end, stored=None, approval=approval, now=state.now,
                        enabled=state.enabled, stop=state.stop)
        _need(result.status == 'REVIEWED_USER_REPORTED', result.status)
        promoted = replace(new, provenance='USER_REPORTED')
        _need(result.canonical == encode(promoted), 'HOLD_STORE_CONFLICT')
        return promoted
    mode = 'operator_pin' if new.kind == 'pin' else 'automatic'
    result = capture(current, source_message_id=new.source_message_id, revision=new.revision,
                     scope=state.scope, start=permit.start, end=permit.end, value=new.value,
                     kind=new.kind, importance=new.importance, mode=mode,
                     enabled=state.enabled, stop=state.stop, timestamp=new.timestamp, expiry=new.expiry)
    _need(result.status == 'CANDIDATE_ONLY', result.status)
    captured = decode(result.canonical)
    _need(replace(captured, provenance='USER_REPORTED') == new, 'HOLD_STORE_CONFLICT')
    return new


def _abort(conn, started, spent, reason, committed):
    if committed:
        return CorrectionResult('UNCERTAIN')
    if started:
        try:
            if conn.in_transaction:
                conn.rollback()
                if conn.in_transaction:
                    return CorrectionResult('UNCERTAIN')
            elif spent:
                # A failed COMMIT may already have crossed the transaction
                # boundary. Never guess or replay the consumed approval.
                return CorrectionResult('UNCERTAIN')
        except Exception:
            return CorrectionResult('UNCERTAIN')
    if spent:
        return CorrectionResult('ROLLED_BACK_STOP' if reason == 'HOLD_STOP' else 'ROLLED_BACK')
    return CorrectionResult(reason)


def correct_source(owner, permit):
    """Retire exactly one old active fact in favor of a distinct explicit note.

    Pending mode: old accepted -> logical tombstone, insert one newly affirmed
    fact, retire exactly that pending proposal, all in one transaction. Already
    accepted mode: retain exact newer accepted bytes and tombstone old only.
    No implicit deletion of other pending proposals, accepted facts or sources.
    The existing accepted store's tombstone revision increment is an internal
    record lifecycle transition, not a claim that the old user message changed.
    """
    conn = None
    started = spent = committed = False
    try:
        _need(isinstance(owner, CorrectionOwner) and type(permit) is CorrectionPermit
              and _hex(permit.identifier, 32) and type(permit._once) is _Once,
              'HOLD_APPROVAL')
        _selection(permit.selection)
        s = _observe(owner, permit)
        conn = s.connection
        key = scope_key(s.scope)
        pending_key = _key(s.scope)
        selection = permit.selection
        _same_schema(conn, True)
        conn.execute('BEGIN IMMEDIATE')
        started = True
        _, counts = _metadata(conn)
        allowed = {PENDING_PREFIX+'personal'} | {PENDING_PREFIX+p for p in s.registered_projects}
        _need(set(counts) <= allowed, 'HOLD_SCOPE')
        old = _find(conn, s.scope, selection.old_source_id, False)
        _need(_selected(old, selection.old_revision, selection.old_sha256)
              and _active(old, s.now), 'HOLD_OLD_SELECTION')
        _need(_find(conn, s.scope, selection.old_source_id, True) is None,
              'HOLD_OLD_PENDING_CONFLICT')
        pending = selection.new_state == 'pending'
        new = _find(conn, s.scope, selection.new_source_id, pending)
        _need(_selected(new, selection.new_revision, selection.new_sha256)
              and _active(new, s.now) and new.timestamp >= old.timestamp, 'HOLD_NEW_SELECTION')
        _need(_find(conn, s.scope, selection.new_source_id, not pending) is None,
              'HOLD_NEW_STORE_CONFLICT')
        promoted = _current_replacement(s, permit, new)
        tombstone = replace(old, revision=old.revision+1, value='', status='deleted',
                            timestamp=s.now, expiry=None)
        tomb = encode(tombstone).decode('utf-8')
        raw = encode(promoted).decode('utf-8')
        count = len(_fetch(conn, 'SELECT 1 FROM main.chunks WHERE space=? LIMIT ?',
                           (ACCEPTED_SPACE, _MAX_ACCEPTED+1)))
        _need(count <= _MAX_ACCEPTED and (not pending or count < _MAX_ACCEPTED),
              'HOLD_ACCEPTED_CAPACITY')
        _observe(owner, permit)
        _need(permit._once.take(), 'HOLD_APPROVAL_SPENT')
        spent = True
        _observe(owner, permit)
        _change_one(conn, 'UPDATE main.chunks SET content=?,vector=NULL,ts=? '
                    'WHERE id=? AND space=? AND scope=? AND source=? '
                    'AND content=? AND vector IS NULL AND ts=?',
                    (tomb, s.now, identity(key, old.source_message_id), ACCEPTED_SPACE,
                     key, old.source_message_id, encode(old).decode('utf-8'), old.timestamp))
        _observe(owner, permit)
        if pending:
            _change_one(conn, 'INSERT INTO main.chunks (id,space,source,scope,content,vector,ts) '
                        'VALUES (?,?,?,?,?,NULL,?)',
                        (identity(key, promoted.source_message_id), ACCEPTED_SPACE,
                         promoted.source_message_id, key, raw, promoted.timestamp))
            _observe(owner, permit)
            _change_one(conn, 'DELETE FROM main.chunks WHERE id=? AND space=? AND scope=? '
                        'AND source=? AND content=? AND vector IS NULL AND ts=?',
                        (identity(pending_key, new.source_message_id), PENDING_SPACE,
                         pending_key, new.source_message_id, encode(new).decode('utf-8'), new.timestamp))
        _observe(owner, permit)
        conn.commit()
        committed = True
        # Loss of authority observation after durable commit is uncertain;
        # caller must inspect current state rather than retry.
        _observe(owner, permit)
        return CorrectionResult('CORRECTED_AND_RETIRED' if pending else 'CORRECTED_ACCEPTED')
    except _Hold as exc:
        return _abort(conn, started, spent, str(exc), committed)
    except (sqlite3.Error, CodecError, ValueError, UnicodeError, TypeError, OverflowError,
            AttributeError, RecursionError):
        return _abort(conn, started, spent, 'HOLD_INVALID', committed)
    except Exception:
        return _abort(conn, started, spent, 'HOLD_INVALID', committed)
    except BaseException:
        _abort(conn, started, spent, 'HOLD_INVALID', committed)
        raise
