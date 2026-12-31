"""Conservative expiry-only maintenance for disposable pending memory.

An expired proposal is not itself proof that its source cannot be recaptured.
The existing writer checks its current trusted source and accepted rows, but
has no consumed-source ledger after a pending row is physically removed.
Retire only expired rows whose old revision is already blocked by a committed
accepted record. A cooperative newer-source observation by itself is not a
durable guarantee. An unreviewed source remains retained until a separate durable
replay guard exists. No implicit eviction, live profile, source mutation,
authority, or forensic erasure.
"""
from dataclasses import dataclass
import sqlite3

from factual_pending_fixture import (
    SPACE, PREFIX, _Hold, _ROW, _control, _fetch, _hex, _key,
    _metadata, _need, _pending_rows, _same_schema, _time, _unpack,
)
from factual_record_codec import CodecError, encode
from factual_store_fixture import SPACE as ACCEPTED_SPACE, identity, scope_key


@dataclass(frozen=True, slots=True)
class ExpiryResult:
    status: str
    retired: int = 0
    retained_expired: int = 0
    operational_authority: bool = False


def _registered(scope, projects):
    _need(type(projects) is tuple and len(projects) <= 256
          and all(_hex(p, 32) for p in projects) and len(set(projects)) == len(projects))
    key = _key(scope)
    permitted = {PREFIX+'personal'} | {PREFIX+p for p in projects}
    _need(key in permitted, 'HOLD_SCOPE')
    return key, permitted


def _accepted_blocks_replay(conn, record, now):
    key = scope_key(record.scope)
    rows = _fetch(conn, _ROW+' WHERE space=? AND (id=? OR (scope=? AND source=?)) LIMIT 2',
                  (ACCEPTED_SPACE, identity(key, record.source_message_id),
                   key, record.source_message_id))
    _need(len(rows) <= 1, 'HOLD_STORE_CONFLICT')
    if not rows:
        return False
    old = _unpack(rows[0], record.scope, key, False)
    _need(old.status in ('active', 'deleted') and old.timestamp <= now,
          'HOLD_STORE_CONFLICT')
    # Existing pending writer rejects any tombstone, and every active
    # accepted row at the same or newer revision, regardless of expiry.
    return old.status == 'deleted' or old.revision >= record.revision


def expire_pending(conn, *, scope, registered_projects, now, enabled, stop):
    """Retire only replay-blocked expired proposals in one atomic transaction.

    Without a durable accepted-row replay block, retain the expired proposal
    (still invisible to readers) rather than allow silent same-revision renewal.
    Returns aggregate counts only, never raw records or identifiers.
    """
    control = _control(enabled, stop)
    if control is not None:
        return ExpiryResult(control.status)
    started = False
    try:
        _need(_time(now), 'HOLD_TIME')
        key, permitted = _registered(scope, registered_projects)
        _same_schema(conn, True)
        conn.execute('BEGIN IMMEDIATE')
        started = True
        _, counts = _metadata(conn)
        _need(set(counts) <= permitted, 'HOLD_SCOPE')
        selected = _pending_rows(conn, scope, key)
        retire = []
        retained = 0
        # Validate all selected rows before issuing any deletion. A source
        # observation alone never stands in for durable replay protection.
        for record in selected:
            if record.expiry > now:
                continue
            if _accepted_blocks_replay(conn, record, now):
                retire.append(record)
            else:
                retained += 1
        for record in retire:
            raw = encode(record).decode('utf-8')
            cursor = conn.execute(
                'DELETE FROM main.chunks WHERE id=? AND space=? AND scope=? '
                'AND source=? AND content=? AND vector IS NULL AND ts=?',
                (identity(key, record.source_message_id), SPACE, key,
                 record.source_message_id, raw, record.timestamp))
            try:
                _need(cursor.rowcount == 1, 'HOLD_WRITE_CONFLICT')
            finally:
                cursor.close()
        if not retire:
            conn.rollback()
            return ExpiryResult('HOLD_REPLAY_GUARD' if retained else 'NO_EXPIRED', 0, retained)
        conn.commit()
        return ExpiryResult('EXPIRED_RETIRED_WITH_REPLAY_HOLD' if retained
                            else 'EXPIRED_RETIRED', len(retire), retained)
    except _Hold as exc:
        return ExpiryResult(str(exc))
    except (sqlite3.Error, CodecError, ValueError, UnicodeError, TypeError, OverflowError):
        return ExpiryResult('HOLD_INVALID')
    finally:
        if started and conn.in_transaction:
            conn.rollback()
