"""Read-only bounded ranking over the caller-owned disposable factual store."""
import sqlite3
from factual_store_fixture import gate, unpack, SPACE
from factual_retrieval import Candidate, retrieve, RetrievalResult, MAX_ROWS


def query(conn, *, scope, enabled, stop, now, query):
    if stop is not False:
        return RetrievalResult('HOLD_STOP')
    if enabled is not True:
        return RetrievalResult('HOLD_DISABLED')
    try:
        key = gate(conn, scope, enabled, stop)
        rows = conn.execute(
            'SELECT id,source,content,vector,ts FROM chunks '
            'WHERE space=? AND scope=? LIMIT ?', (SPACE, key, MAX_ROWS + 1)
        ).fetchall()
        if len(rows) > MAX_ROWS:
            return RetrievalResult('HOLD_CAPACITY')
        candidates = tuple(Candidate(unpack(row, scope, key)) for row in rows)
        if any(c.record.provenance != 'USER_REPORTED' or
               c.record.status not in ('active', 'deleted') for c in candidates):
            return RetrievalResult('HOLD_INVALID')
        return retrieve(candidates, scope=scope, now=now, enabled=enabled,
                        stop=stop, query=query)
    except (sqlite3.Error, ValueError, TypeError, OverflowError, UnicodeError):
        return RetrievalResult('HOLD_INVALID')
