"""Atomically review one durable proposal in a disposable chunks fixture.

The caller supplies a trusted current immutable user snapshot, selected scope,
exact selection identity/revision/digest, controls, time and (if needed)
trusted explicit LiteralApproval. These are not authentication. A caller must
serialize source/consent/control changes with this transaction. No model,
live profile, transport, permission grant or forensic erasure.
"""
from dataclasses import dataclass, replace
import hashlib
import sqlite3

from factual_candidate_review import review
from factual_pending_fixture import (
    SPACE as PENDING_SPACE, _Hold, _ROW, _control, _fetch, _hex, _key,
    _metadata, _need, _same_schema, _time, _unpack,
)
from factual_record_codec import CodecError, decode, encode
from factual_store_fixture import SPACE as ACCEPTED_SPACE, identity, scope_key

_MAX_ACCEPTED = 512  # Existing v1 catalog's accepted-row cap.


@dataclass(frozen=True, slots=True)
class TransitionResult:
    status: str
    operational_authority: bool = False


def _change_one(conn, sql, args):
    cursor = conn.execute(sql, args)
    try:
        _need(cursor.rowcount == 1, 'HOLD_WRITE_CONFLICT')
    finally:
        cursor.close()


def accept_pending(conn, *, scope, pending_id, revision, candidate_sha256,
                   current, start, end, approval, now, enabled, stop):
    """Review, write accepted canonical data, and retire exact pending row.

    Both mutations share one BEGIN IMMEDIATE/commit. The existing accepted
    put() owns a separate transaction, so it cannot be called here; the same
    scope/identity, codec, USER_REPORTED and monotonic revision/timestamp
    rules are applied inline, plus stricter pending review and capacity checks.
    Exact committed equality permits cleanup without another affirmation;
    absent pending selection after success is HOLD, not a second write.
    """
    control = _control(enabled, stop)
    if control is not None:
        return TransitionResult(control.status)
    started = False
    try:
        _need(_time(now) and _time(revision) and revision >= 1
              and _hex(pending_id, 64) and _hex(candidate_sha256, 64))
        key = _key(scope)
        accepted_key = scope_key(scope)
        _same_schema(conn, True)
        conn.execute('BEGIN IMMEDIATE')
        started = True
        _metadata(conn)
        rows = _fetch(conn, _ROW+' WHERE space=? AND id=? AND scope=? LIMIT 2',
                      (PENDING_SPACE, pending_id, key))
        _need(len(rows) == 1, 'HOLD_PENDING_UNAVAILABLE')
        pending = _unpack(rows[0], scope, key, True)
        candidate = encode(pending)
        _need(pending.revision == revision and
              hashlib.sha256(candidate).hexdigest() == candidate_sha256,
              'HOLD_PENDING_SELECTION')
        accepted_id = identity(accepted_key, pending.source_message_id)
        # Match either canonical identity or the same scope/source, so an
        # inconsistent duplicate or malformed identity is never "absence".
        accepted_rows = _fetch(
            conn, _ROW+' WHERE space=? AND (id=? OR (scope=? AND source=?)) LIMIT 2',
            (ACCEPTED_SPACE, accepted_id, accepted_key, pending.source_message_id))
        _need(len(accepted_rows) <= 1, 'HOLD_STORE_CONFLICT')
        stored = _unpack(accepted_rows[0], scope, accepted_key, False) if accepted_rows else None
        result = review(candidate, current=current, scope=scope, start=start, end=end,
                        stored=stored, approval=approval, now=now,
                        enabled=enabled, stop=stop)
        if result.status not in ('REVIEWED_USER_REPORTED', 'ALREADY_RECORDED'):
            return TransitionResult(result.status)
        promoted = replace(pending, provenance='USER_REPORTED')
        raw = encode(promoted)
        if result.status == 'ALREADY_RECORDED':
            _need(stored == promoted and result.canonical is None, 'HOLD_STORE_CONFLICT')
        else:
            _need(result.canonical == raw and decode(result.canonical) == promoted
                  and promoted.status == 'active' and promoted.scope == scope)
            count = len(_fetch(conn, 'SELECT 1 FROM main.chunks WHERE space=? LIMIT ?',
                               (ACCEPTED_SPACE, _MAX_ACCEPTED+1)))
            _need(count <= _MAX_ACCEPTED, 'HOLD_ACCEPTED_CAPACITY')
            if stored is None:
                _need(count < _MAX_ACCEPTED, 'HOLD_ACCEPTED_CAPACITY')
                _change_one(conn, 'INSERT INTO main.chunks '
                            '(id,space,source,scope,content,vector,ts) VALUES (?,?,?,?,?,NULL,?)',
                            (accepted_id, ACCEPTED_SPACE, promoted.source_message_id,
                             accepted_key, raw.decode('utf-8'), promoted.timestamp))
            else:
                _need(stored.status == 'active' and stored.provenance == 'USER_REPORTED'
                      and promoted.revision > stored.revision
                      and promoted.timestamp >= stored.timestamp, 'HOLD_STORE_CONFLICT')
                _change_one(conn, 'UPDATE main.chunks SET content=?,vector=NULL,ts=? '
                            'WHERE id=? AND space=? AND scope=? AND source=? '
                            'AND content=? AND vector IS NULL AND ts=?',
                            (raw.decode('utf-8'), promoted.timestamp, accepted_id,
                             ACCEPTED_SPACE, accepted_key, promoted.source_message_id,
                             encode(stored).decode('utf-8'), stored.timestamp))
        # Logical retirement of this exact proposal only; never erase other
        # scopes, sources, revisions, accepted rows or the full source transcript.
        _change_one(conn, 'DELETE FROM main.chunks WHERE id=? AND space=? AND scope=? '
                    'AND source=? AND content=? AND vector IS NULL AND ts=?',
                    (pending_id, PENDING_SPACE, key, pending.source_message_id,
                     candidate.decode('utf-8'), pending.timestamp))
        conn.commit()
        return TransitionResult('RETIRED_ALREADY_RECORDED' if result.status == 'ALREADY_RECORDED'
                                else 'ACCEPTED_AND_RETIRED')
    except _Hold as exc:
        return TransitionResult(str(exc))
    except (sqlite3.Error, CodecError, ValueError, UnicodeError, TypeError, OverflowError):
        return TransitionResult('HOLD_INVALID')
    finally:
        if started and conn.in_transaction:
            conn.rollback()
