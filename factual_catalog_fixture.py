"""Read-only metadata inspection of a cooperative, exclusive disposable fixture.
Memory journal is accepted only for an in-memory main database. No authority.
"""
from dataclasses import dataclass
import re
import sqlite3
from factual_catalog_row import classify_row, RowKind

SCHEMA = 'CREATE TABLE chunks (id TEXT, space TEXT, source TEXT, scope TEXT, content TEXT, vector TEXT, ts REAL, PRIMARY KEY(id,space))'
SELECT = '''SELECT
 CASE WHEN typeof(id)='text' AND length(CAST(id AS BLOB))<=64 THEN id END,
 CASE WHEN typeof(space)='text' AND length(CAST(space AS BLOB))<=256 THEN space END,
 CASE WHEN typeof(source)='text' AND length(CAST(source AS BLOB))<=500 THEN source END,
 CASE WHEN typeof(scope)='text' AND length(CAST(scope AS BLOB))<=64 THEN scope END,
 typeof(content),length(CAST(content AS BLOB)),
 typeof(vector),length(CAST(vector AS BLOB)),ts
 FROM main.chunks ORDER BY scope COLLATE BINARY,space COLLATE BINARY,id COLLATE BINARY LIMIT 769'''

@dataclass(frozen=True, slots=True)
class CatalogResult:
    status: str
    legacy: int = 0
    project_vector: int = 0
    factual: int = 0
    operational_authority: bool = False

HOLD = CatalogResult('HOLD')


def inspect_catalog(connection, registered_projects, *, enabled, stop):
    if enabled is not True or stop is not False:
        return HOLD
    if (type(connection) is not sqlite3.Connection or
            type(registered_projects) is not tuple or len(registered_projects)>256 or
            not all(type(p) is str and re.fullmatch('[0-9a-f]{32}', p) for p in registered_projects) or
            len(set(registered_projects)) != len(registered_projects)):
        return HOLD
    try:
        if connection.in_transaction or connection.row_factory is not None or connection.text_factory is not str:
            return HOLD
        def query(sql):
            with_cursor = connection.execute(sql)
            try:
                return with_cursor.fetchall()
            finally:
                with_cursor.close()
        databases = query('PRAGMA database_list')
        if (not databases or any(r[1] not in ('main','temp') for r in databases)
                or sum(r[1]=='main' for r in databases)!=1):
            return HOLD
        if query('PRAGMA query_only') != [(1,)] or query('PRAGMA encoding') != [('UTF-8',)]:
            return HOLD
        journal = query('PRAGMA main.journal_mode')
        if journal != [('delete',)] and not (journal == [('memory',)] and any(r[1]=='main' and r[2]=='' for r in databases)):
            return HOLD
        if query('SELECT 1 FROM temp.sqlite_schema LIMIT 1'):
            return HOLD
        if query('SELECT type,name,tbl_name,CASE WHEN sql IS NULL OR length(CAST(sql AS BLOB))<=8192 THEN sql ELSE \'__oversize__\' END FROM main.sqlite_schema ORDER BY name COLLATE BINARY LIMIT 3') != [
            ('table','chunks','chunks',SCHEMA), ('index','sqlite_autoindex_chunks_1','chunks',None)]:
            return HOLD
        counts = {RowKind.LEGACY:0, RowKind.PROJECT_VECTOR:0, RowKind.FACTUAL:0}
        projects = {}
        rows = query(SELECT)
        if len(rows)>768:
            return HOLD
        for row in rows:
            kind = classify_row(row, registered_projects)
            if kind not in counts:
                return HOLD
            counts[kind] += 1
            if kind is RowKind.PROJECT_VECTOR:
                n, size = projects.get(row[3], (0,0))
                n, size = n+1, size+row[5]
                if n>128 or size>512*1024:
                    return HOLD
                projects[row[3]] = n,size
            if counts[RowKind.LEGACY]+counts[RowKind.PROJECT_VECTOR]>256 or counts[RowKind.FACTUAL]>512:
                return HOLD
        return CatalogResult('READY_METADATA_ONLY', counts[RowKind.LEGACY], counts[RowKind.PROJECT_VECTOR], counts[RowKind.FACTUAL])
    except (sqlite3.Error, ValueError, TypeError, OverflowError):
        return HOLD
