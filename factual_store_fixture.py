"""Disposable caller-owned SQLite fixture only; no live profile or authority.

Caller supplies an exclusive, idle connection with the existing chunks schema.
Logical deletion is not forensic erasure. No embeddings or legacy fallback.
"""
import hashlib
import re
import sqlite3
from factual_record_codec import encode, decode

SPACE = 'fixture:factual:v1'
PREFIX = 'project:v1:factual:'


class StoreHold(ValueError):
    pass


def need(ok):
    if not ok:
        raise StoreHold('HOLD_FACTUAL_STORE')


def scope_key(scope):
    need(type(scope) is str)
    if scope == 'personal':
        return PREFIX + scope
    need(re.fullmatch(r'project:[0-9a-f]{32}', scope) is not None)
    return PREFIX + scope[8:]


def gate(conn, scope, enabled, stop):
    need(enabled is True and stop is False)
    need(type(conn) is sqlite3.Connection and not conn.in_transaction)
    return scope_key(scope)


def identity(scope, source):
    return hashlib.sha256((scope + '\0' + source).encode('ascii')).hexdigest()


def unpack(row, scope, key):
    ident, source, content, vector, ts = row
    need(type(content) is str and vector is None)
    record = decode(content.encode('utf-8'))
    need(record.scope == scope and source == record.source_message_id
         and ident == identity(key, source) and ts == record.timestamp)
    return record


def put(conn, record, *, scope, enabled, stop):
    key = gate(conn, scope, enabled, stop)
    raw = encode(record).decode('utf-8')
    need(record.scope == scope and record.provenance == 'USER_REPORTED'
         and record.status in ('active', 'deleted'))
    ident = identity(key, record.source_message_id)
    conn.execute('BEGIN IMMEDIATE')
    try:
        row = conn.execute('SELECT id,source,content,vector,ts FROM chunks '
                           'WHERE id=? AND space=? AND scope=?',
                           (ident, SPACE, key)).fetchone()
        if row is not None:
            old = unpack(row, scope, key)
            if encode(old).decode('utf-8') == raw:
                conn.rollback()
                return 'UNCHANGED'
            need(old.status != 'deleted' and record.revision > old.revision
                 and record.timestamp >= old.timestamp)
            conn.execute('UPDATE chunks SET content=?,vector=NULL,ts=? '
                         'WHERE id=? AND space=? AND scope=?',
                         (raw, record.timestamp, ident, SPACE, key))
        else:
            conn.execute('INSERT INTO chunks (id,space,source,scope,content,vector,ts) '
                         'VALUES (?,?,?,?,?,NULL,?)',
                         (ident, SPACE, record.source_message_id, key, raw, record.timestamp))
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    return 'STORED'


def read(conn, *, scope, enabled, stop, now, limit=5):
    key = gate(conn, scope, enabled, stop)
    need(type(now) is int and 0 <= now <= 2**53-1)
    need(type(limit) is int and 1 <= limit <= 5)
    # Validate every scoped row before returning any result. No vector search.
    result = []
    for row in conn.execute('SELECT id,source,content,vector,ts FROM chunks '
                            'WHERE space=? AND scope=? ORDER BY ts DESC,id ASC',
                            (SPACE, key)):
        record = unpack(row, scope, key)
        if (record.status == 'active' and record.provenance == 'USER_REPORTED'
                and record.timestamp <= now and (record.expiry is None or now < record.expiry)
                and len(result) < limit):
            result.append(record)
    return tuple(result)
