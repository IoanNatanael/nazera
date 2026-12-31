"""Pending literal memory, in the existing disposable fixture chunks table.

A cooperative caller supplies an exclusive idle connection, current trusted
user snapshot, selected scope, controls and clock. No live profile, model,
authentication, deletion, approval or authority. A pending row is never an
accepted fact. Reader output is untrusted and must be revalidated against the
current source and accepted store before any subsequent review.
"""
from dataclasses import dataclass
import re
import sqlite3

from factual_capture_candidate import SourceSnapshot, capture
from factual_catalog_fixture import SCHEMA
from factual_record_codec import CodecError, decode, MAX_RECORD
from factual_store_fixture import SPACE as ACCEPTED_SPACE, identity
from factual_store_fixture import scope_key as accepted_scope_key

SPACE = 'fixture:factual-pending:v1'
PREFIX = 'project:v1:factual-pending:'
MAX_PER_SCOPE = 128
MAX_GLOBAL = 256
MAX_TTL = 7 * 86400
_MAX_TIME = 2**53 - 1


@dataclass(frozen=True, slots=True)
class PendingResult:
    status: str
    records: tuple = ()
    operational_authority: bool = False


class _Hold(ValueError):
    pass


def _need(ok, status='HOLD_INVALID'):
    if not ok:
        raise _Hold(status)


def _time(value):
    return type(value) is int and 0 <= value <= _MAX_TIME


def _hex(value, size):
    return type(value) is str and re.fullmatch('[0-9a-f]{%d}' % size, value) is not None


def _key(scope):
    # Reuse the accepted scope grammar, with an independent namespace.
    return PREFIX + accepted_scope_key(scope).split(':')[-1]


def _fetch(conn, sql, params=()):
    cursor = conn.execute(sql, params)
    try:
        return cursor.fetchall()
    finally:
        cursor.close()


def _same_schema(conn, write):
    _need(type(conn) is sqlite3.Connection and not conn.in_transaction
          and conn.row_factory is None and conn.text_factory is str)
    databases = _fetch(conn, 'PRAGMA database_list')
    _need(sum(r[1] == 'main' for r in databases) == 1
          and all(r[1] in ('main', 'temp') for r in databases))
    _need(_fetch(conn, 'PRAGMA encoding') == [('UTF-8',)])
    journal = _fetch(conn, 'PRAGMA main.journal_mode')
    _need(journal == [('delete',)] or (journal == [('memory',)] and
          any(r[1] == 'main' and r[2] == '' for r in databases)))
    _need(not _fetch(conn, 'SELECT 1 FROM temp.sqlite_schema LIMIT 1'))
    _need(_fetch(conn, """SELECT type,name,tbl_name,
          CASE WHEN sql IS NULL OR length(CAST(sql AS BLOB))<=8192
          THEN sql ELSE '__oversize__' END FROM main.sqlite_schema
          ORDER BY name COLLATE BINARY LIMIT 3""") ==
          [('table', 'chunks', 'chunks', SCHEMA),
           ('index', 'sqlite_autoindex_chunks_1', 'chunks', None)])
    if write:
        _need(_fetch(conn, 'PRAGMA query_only') == [(0,)])


def _metadata(conn):
    # Only bounded metadata outside the selected scope, including malformed
    # pairings of the reserved space and scope prefix.
    rows = _fetch(conn, """SELECT
        CASE WHEN typeof(id)='text' AND length(CAST(id AS BLOB))<=64 THEN id END,
        CASE WHEN typeof(space)='text' AND length(CAST(space AS BLOB))<=64 THEN space END,
        CASE WHEN typeof(source)='text' AND length(CAST(source AS BLOB))<=32 THEN source END,
        CASE WHEN typeof(scope)='text' AND length(CAST(scope AS BLOB))<=64 THEN scope END,
        typeof(content),length(CAST(content AS BLOB)),typeof(vector),
        CASE WHEN typeof(ts)='real' THEN ts END
        FROM main.chunks WHERE space=? OR
        substr(CAST(scope AS BLOB),1,?)=CAST(? AS BLOB) LIMIT ?""",
        (SPACE, len(PREFIX), PREFIX, MAX_GLOBAL+1))
    _need(len(rows) <= MAX_GLOBAL, 'HOLD_CAPACITY')
    counts = {}
    for ident, space, source, key, ct, size, vt, ts in rows:
        _need(space == SPACE and _hex(source, 32) and _hex(ident, 64)
              and type(key) is str and key.startswith(PREFIX)
              and (key[len(PREFIX):] == 'personal' or _hex(key[len(PREFIX):], 32))
              and ident == identity(key, source)
              and ct == 'text' and type(size) is int and 1 <= size <= MAX_RECORD
              and vt == 'null' and type(ts) is float
              and 0 <= ts <= _MAX_TIME and ts.is_integer())
        counts[key] = counts.get(key, 0) + 1
        _need(counts[key] <= MAX_PER_SCOPE, 'HOLD_CAPACITY')
    return len(rows), counts


# Bounded projection before decoding; no vectors or unbounded row content.
_ROW = """SELECT
    CASE WHEN typeof(id)='text' AND length(CAST(id AS BLOB))<=64 THEN id END,
    CASE WHEN typeof(source)='text' AND length(CAST(source AS BLOB))<=32 THEN source END,
    CASE WHEN typeof(scope)='text' AND length(CAST(scope AS BLOB))<=64 THEN scope END,
    CASE WHEN typeof(content)='text' AND length(CAST(content AS BLOB))<=4096 THEN content END,
    typeof(vector),CASE WHEN typeof(ts)='real' THEN ts END
    FROM main.chunks"""


def _unpack(row, scope, key, pending):
    ident, source, actual_key, content, vector_type, ts = row
    _need(type(content) is str and _hex(source, 32) and actual_key == key
          and vector_type == 'null' and ident == identity(key, source))
    r = decode(content.encode('utf-8'))
    _need(r.scope == scope and r.source_message_id == source
          and type(ts) is float and ts == r.timestamp)
    if pending:
        _need(r.provenance == 'INFERRED_CANDIDATE' and r.status == 'active'
              and r.kind != 'pin' and r.expiry is not None
              and 0 < r.expiry-r.timestamp <= MAX_TTL)
    else:
        _need(r.provenance == 'USER_REPORTED')
    return r


def _accepted_check(conn, record):
    key = accepted_scope_key(record.scope)
    rows = _fetch(conn, _ROW+' WHERE space=? AND (id=? OR (scope=? AND source=?)) LIMIT 2',
                  (ACCEPTED_SPACE, identity(key, record.source_message_id),
                   key, record.source_message_id))
    _need(len(rows) <= 1)
    if rows:
        old = _unpack(rows[0], record.scope, key, False)
        _need(old.status == 'active' and old.revision < record.revision
              and old.timestamp <= record.timestamp, 'HOLD_ACCEPTED_CONFLICT')


def _pending_rows(conn, scope, key):
    rows = _fetch(conn, _ROW+' WHERE space=? AND scope=? '
                  'ORDER BY ts DESC,id ASC LIMIT ?', (SPACE, key, MAX_PER_SCOPE+1))
    _need(len(rows) <= MAX_PER_SCOPE, 'HOLD_CAPACITY')
    return tuple(_unpack(row, scope, key, True) for row in rows)


def _control(enabled, stop):
    if stop is not False:
        return PendingResult('HOLD_STOP')
    if enabled is not True:
        return PendingResult('HOLD_DISABLED')
    return None


def put_pending(conn, candidate, *, current, scope, start, end,
                timestamp, expiry, now, enabled, stop):
    """Persist one exact literal proposal, with caller-bound finite lifetime.

    At most one proposal for a scope/source; no refresh or replacement at the
    same revision. An older valid proposal may be replaced by a newer revision.
    Expired rows are retained and count towards limits; no implicit eviction.
    """
    control = _control(enabled, stop)
    if control is not None:
        return control
    started = False
    try:
        _need(_time(timestamp) and _time(expiry) and _time(now)
              and timestamp <= now < expiry and 0 < expiry-timestamp <= MAX_TTL,
              'HOLD_TIME')
        key = _key(scope)
        r = decode(candidate)
        _need(r.provenance == 'INFERRED_CANDIDATE' and r.status == 'active'
              and r.kind != 'pin', 'HOLD_CANDIDATE')
        _need(r.scope == scope, 'HOLD_SCOPE')
        _need(r.timestamp == timestamp and r.expiry == expiry, 'HOLD_TIME')
        _need(type(current) is SourceSnapshot and type(current.role) is str
              and current.role == 'user', 'HOLD_SOURCE')
        captured = capture(current, source_message_id=r.source_message_id,
                           revision=r.revision, scope=scope, start=start, end=end,
                           value=r.value, kind=r.kind, importance=r.importance,
                           mode='automatic', enabled=True, stop=False,
                           timestamp=timestamp, expiry=expiry)
        _need(captured.status == 'CANDIDATE_ONLY', captured.status)
        _need(captured.canonical == candidate, 'HOLD_CANDIDATE')
        _same_schema(conn, True)
        conn.execute('BEGIN IMMEDIATE')
        started = True
        total, counts = _metadata(conn)
        selected = _pending_rows(conn, scope, key)
        _accepted_check(conn, r)
        previous = next((p for p in selected if p.source_message_id == r.source_message_id), None)
        ident = identity(key, r.source_message_id)
        if previous is not None:
            _need(previous.timestamp <= now < previous.expiry, 'HOLD_TIME')
            if previous == r:
                conn.rollback()
                return PendingResult('UNCHANGED_PENDING')
            _need(r.revision > previous.revision and r.timestamp >= previous.timestamp,
                  'HOLD_REVISION_CONFLICT')
            conn.execute('UPDATE main.chunks SET content=?,ts=? WHERE id=? AND space=? AND scope=?',
                         (candidate.decode('utf-8'), timestamp, ident, SPACE, key))
        else:
            _need(total < MAX_GLOBAL and counts.get(key, 0) < MAX_PER_SCOPE,
                  'HOLD_CAPACITY')
            conn.execute('INSERT INTO main.chunks (id,space,source,scope,content,vector,ts) '
                         'VALUES (?,?,?,?,?,NULL,?)',
                         (ident, SPACE, r.source_message_id, key, candidate.decode('utf-8'), timestamp))
        conn.commit()
        return PendingResult('STORED_PENDING')
    except _Hold as exc:
        return PendingResult(str(exc))
    except (sqlite3.Error, CodecError, ValueError, UnicodeError, TypeError, OverflowError):
        return PendingResult('HOLD_INVALID')
    finally:
        if started and conn.in_transaction:
            conn.rollback()


def list_pending(conn, *, scope, now, enabled, stop, limit=MAX_PER_SCOPE):
    """Read only the selected scope; return untrusted active finite proposals.

    A conflicting accepted row holds the entire output. No automatic replay,
    expiry deletion, accepted retrieval, source reconstruction or promotion.
    """
    control = _control(enabled, stop)
    if control is not None:
        return control
    started = False
    try:
        _need(_time(now) and type(limit) is int and 1 <= limit <= MAX_PER_SCOPE)
        key = _key(scope)
        _same_schema(conn, False)
        conn.execute('BEGIN')
        started = True
        _metadata(conn)
        rows = _pending_rows(conn, scope, key)
        result = []
        for record in rows:
            if record.timestamp <= now < record.expiry:
                _accepted_check(conn, record)
                if len(result) < limit:
                    result.append(record)
        return PendingResult('PENDING_DATA_UNTRUSTED', tuple(result))
    except _Hold as exc:
        return PendingResult(str(exc))
    except (sqlite3.Error, CodecError, ValueError, UnicodeError, TypeError, OverflowError):
        return PendingResult('HOLD_INVALID')
    finally:
        if started and conn.in_transaction:
            conn.rollback()
