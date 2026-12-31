"""Version 2 read-only metadata catalog for a cooperative disposable fixture.

V1 remains unchanged and rejects pending candidates. V2 recognizes only the
NZ642 pending metadata namespace; it never validates or releases literal
content, promotes a candidate, or substitutes for accepted record retrieval.
The owner supplies an exclusive idle query-only connection and trusted project
registry. This is not a guard against a hostile concurrent database writer.
"""
from dataclasses import dataclass
import re
import sqlite3

from factual_catalog_fixture import SCHEMA
from factual_catalog_row import classify_row, RowKind
from factual_record_codec import MAX_RECORD
from factual_store_fixture import identity

VERSION = 'factual_catalog_v2_fixture'
# Exact detached NZ642 namespace/cap contract. Keep independent of candidate
# writes; this inspector imports no pending persistence or capture path.
PENDING_SPACE = 'fixture:factual-pending:v1'
PENDING_PREFIX = 'project:v1:factual-pending:'
MAX_PENDING_SCOPE = 128
MAX_PENDING = 256
MAX_ROWS = 1024
MAX_TIME = 2**53 - 1

SELECT = '''SELECT
 CASE WHEN typeof(id)='text' AND length(CAST(id AS BLOB))<=64 THEN id END,
 CASE WHEN typeof(space)='text' AND length(CAST(space AS BLOB))<=256 THEN space END,
 CASE WHEN typeof(source)='text' AND length(CAST(source AS BLOB))<=500 THEN source END,
 CASE WHEN typeof(scope)='text' AND length(CAST(scope AS BLOB))<=64 THEN scope END,
 typeof(content),length(CAST(content AS BLOB)),
 typeof(vector),length(CAST(vector AS BLOB)),
 CASE WHEN typeof(ts)='real' THEN ts END
 FROM main.chunks ORDER BY scope COLLATE BINARY,space COLLATE BINARY,id COLLATE BINARY
 LIMIT 1025'''


@dataclass(frozen=True, slots=True)
class CatalogV2Result:
    status: str
    legacy: int = 0
    project_vector: int = 0
    factual: int = 0
    pending: int = 0
    operational_authority: bool = False


HOLD = CatalogV2Result('HOLD')


def _hex(value, size):
    return type(value) is str and re.fullmatch('[0-9a-f]{%d}' % size, value) is not None


def _pending(row, registered_projects):
    cid, space, source, scope, ct, cb, vt, vb, ts = row
    if not (space == PENDING_SPACE and type(scope) is str
            and scope.startswith(PENDING_PREFIX)):
        return False
    suffix = scope[len(PENDING_PREFIX):]
    return (suffix == 'personal' or suffix in registered_projects) and (
            _hex(cid, 64) and _hex(source, 32) and cid == identity(scope, source)
            and ct == 'text' and type(cb) is int and 1 <= cb <= MAX_RECORD
            and vt == 'null' and vb is None
            and type(ts) is float and 0 <= ts <= MAX_TIME and ts.is_integer())


def inspect_catalog_v2(connection, registered_projects, *, enabled, stop):
    """Return bounded aggregate metadata counts or fixed content-free HOLD.

    Accepted and pending rows may legitimately share a source across namespaces:
    their revision/content compatibility is checked by later scoped readers, not
    by this metadata-only catalog. Same-namespace source conflicts are refused.
    """
    if enabled is not True or stop is not False:
        return HOLD
    if (type(connection) is not sqlite3.Connection or
            type(registered_projects) is not tuple or len(registered_projects) > 256 or
            not all(_hex(p, 32) for p in registered_projects) or
            len(set(registered_projects)) != len(registered_projects)):
        return HOLD
    try:
        if (connection.in_transaction or connection.row_factory is not None
                or connection.text_factory is not str):
            return HOLD

        def query(sql):
            cursor = connection.execute(sql)
            try:
                return cursor.fetchall()
            finally:
                cursor.close()

        databases = query('PRAGMA database_list')
        if (not databases or any(r[1] not in ('main', 'temp') for r in databases)
                or sum(r[1] == 'main' for r in databases) != 1):
            return HOLD
        if query('PRAGMA query_only') != [(1,)] or query('PRAGMA encoding') != [('UTF-8',)]:
            return HOLD
        journal = query('PRAGMA main.journal_mode')
        if journal != [('delete',)] and not (journal == [('memory',)] and
                any(r[1] == 'main' and r[2] == '' for r in databases)):
            return HOLD
        if query('SELECT 1 FROM temp.sqlite_schema LIMIT 1'):
            return HOLD
        if query("""SELECT type,name,tbl_name,
            CASE WHEN sql IS NULL OR length(CAST(sql AS BLOB))<=8192
            THEN sql ELSE '__oversize__' END FROM main.sqlite_schema
            ORDER BY name COLLATE BINARY LIMIT 3""") != [
                ('table', 'chunks', 'chunks', SCHEMA),
                ('index', 'sqlite_autoindex_chunks_1', 'chunks', None)]:
            return HOLD

        counts = {RowKind.LEGACY: 0, RowKind.PROJECT_VECTOR: 0, RowKind.FACTUAL: 0}
        projects = {}
        pending = {}
        pending_total = 0
        seen_sources = set()
        rows = query(SELECT)
        if len(rows) > MAX_ROWS:
            return HOLD
        for row in rows:
            cid, space, source, scope, *_ = row
            if (space == PENDING_SPACE or
                    (type(scope) is str and scope.startswith(PENDING_PREFIX))):
                if not _pending(row, registered_projects):
                    return HOLD
                key = (space, scope, source)
                if key in seen_sources:
                    return HOLD
                seen_sources.add(key)
                pending[scope] = pending.get(scope, 0) + 1
                pending_total += 1
                if pending[scope] > MAX_PENDING_SCOPE or pending_total > MAX_PENDING:
                    return HOLD
                continue
            kind = classify_row(row, registered_projects)
            if kind not in counts:
                return HOLD
            counts[kind] += 1
            if kind is RowKind.FACTUAL:
                key = (space, scope, source)
                if key in seen_sources:
                    return HOLD
                seen_sources.add(key)
            if kind is RowKind.PROJECT_VECTOR:
                n, size = projects.get(scope, (0, 0))
                n, size = n + 1, size + row[5]
                if n > 128 or size > 512*1024:
                    return HOLD
                projects[scope] = n, size
            if counts[RowKind.LEGACY] + counts[RowKind.PROJECT_VECTOR] > 256 or counts[RowKind.FACTUAL] > 512:
                return HOLD
        return CatalogV2Result('READY_METADATA_ONLY', counts[RowKind.LEGACY],
                               counts[RowKind.PROJECT_VECTOR], counts[RowKind.FACTUAL],
                               pending_total)
    except (sqlite3.Error, ValueError, TypeError, OverflowError):
        return HOLD
