"""Versioned, detached semantic retrieval for accepted factual records.

The independently supplied fixture embeddings are advisory numbers, not
evidence of model execution or semantic correctness. The trusted cooperating
authority issues them together with the exact current selected query and
one-use approval. V1 factual rows remain NULL-vector; no writes, inference,
legacy/project-vector/pending literal retrieval or live compose. The caller
owns an exclusive idle query-only SQLite fixture and serializes authority and
database changes for this invocation. Not a physical authentication boundary.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from hashlib import sha256
import math
import re
import sqlite3

from factual_catalog_v2_fixture import CatalogV2Result, inspect_catalog_v2
from factual_record_codec import FactualRecord, encode
from factual_retrieval import MAX_ROWS, MAX_HITS, MAX_BYTES
from factual_store_fixture import gate, unpack, SPACE

VERSION = 'factual_semantic_query_fixture_v1'
MAX_DIM = 1024
MAX_COORDINATES = 131072  # Aggregate query plus all notes; no unbounded vector batch.
MIN_COSINE = 0.85


@dataclass(frozen=True, slots=True)
class VectorSpace:
    space_id: str
    model_id: str
    model_sha256: str
    dimension: int


@dataclass(frozen=True, slots=True)
class QueryEmbedding:
    scope: str
    query_sha256: str
    space: VectorSpace
    vector: tuple = field(repr=False)


@dataclass(frozen=True, slots=True)
class NoteEmbedding:
    scope: str
    source_message_id: str
    revision: int
    record_sha256: str
    space: VectorSpace
    vector: tuple = field(repr=False)


@dataclass(frozen=True, slots=True)
class SemanticApproval:
    version: str
    approval_id: str
    turn_id: str
    connection: sqlite3.Connection = field(repr=False)
    registered_projects: tuple
    scope: str
    query_sha256: str
    now: int
    enabled: bool
    stop: bool
    query_embedding: QueryEmbedding = field(repr=False)
    note_embeddings: tuple = field(repr=False)


class SemanticFixtureAuthority(ABC):
    """Trusted independent fixture owner, never the request caller/model."""

    @abstractmethod
    def approved_search(self) -> SemanticApproval: ...

    @abstractmethod
    def observe_search(self) -> SemanticApproval: ...

    @abstractmethod
    def claim_turn(self, approval: SemanticApproval) -> bool:
        """Consume this exact unique approval/turn once, including HOLD."""


@dataclass(frozen=True, slots=True)
class SemanticHit:
    record: FactualRecord
    cosine: float


@dataclass(frozen=True, slots=True)
class SemanticResult:
    version: str
    status: str
    hits: tuple = ()
    operational_authority: bool = False


HOLD = SemanticResult(VERSION, 'HOLD')


def _need(condition):
    if not condition:
        raise ValueError('HOLD')


def _sha(raw):
    return sha256(raw).hexdigest()


def _hex(value, size):
    return type(value) is str and re.fullmatch('[0-9a-f]{%d}' % size, value) is not None


def _uint(value, minimum=0):
    return type(value) is int and minimum <= value <= 2**53-1


def _label(value):
    return type(value) is str and re.fullmatch('[a-z0-9][a-z0-9._:/-]{0,127}', value) is not None


def _space(space):
    return (type(space) is VectorSpace and _label(space.space_id) and _label(space.model_id)
            and _hex(space.model_sha256, 64) and type(space.dimension) is int
            and 1 <= space.dimension <= MAX_DIM)


def _unit(vector, dimension):
    _need(type(vector) is tuple and len(vector) == dimension)
    _need(all(type(x) in (int, float) and abs(x) <= 1e100 and math.isfinite(x) for x in vector))
    norm = math.hypot(*vector)
    _need(norm > 0 and math.isfinite(norm))
    return tuple(x/norm for x in vector)


def _shape(a, conn, scope, turn_id, digest, now, enabled, stop):
    _need(type(a) is SemanticApproval and type(a.version) is str and a.version == VERSION
          and _hex(a.approval_id, 32) and _hex(a.turn_id, 32) and _hex(turn_id, 32)
          and a.turn_id == turn_id and a.approval_id != a.turn_id
          and type(conn) is sqlite3.Connection and a.connection is conn
          and type(a.registered_projects) is tuple and len(a.registered_projects) <= 256
          and all(_hex(p, 32) for p in a.registered_projects)
          and len(set(a.registered_projects)) == len(a.registered_projects)
          and type(scope) is str and type(a.scope) is str and a.scope == scope
          and (scope == 'personal' or (scope.startswith('project:')
               and scope[8:] in a.registered_projects))
          and _hex(a.query_sha256, 64) and a.query_sha256 == digest
          and _uint(now) and _uint(a.now) and a.now == now
          and enabled is True and a.enabled is True and stop is False and a.stop is False)
    q = a.query_embedding
    _need(type(q) is QueryEmbedding and type(q.scope) is str and q.scope == scope
          and _hex(q.query_sha256, 64) and q.query_sha256 == digest and _space(q.space))
    _unit(q.vector, q.space.dimension)
    _need(type(a.note_embeddings) is tuple and len(a.note_embeddings) <= MAX_ROWS
          and (1 + len(a.note_embeddings))*q.space.dimension <= MAX_COORDINATES)
    seen = set()
    for note in a.note_embeddings:
        _need(type(note) is NoteEmbedding and type(note.scope) is str and note.scope == scope
              and _hex(note.source_message_id, 32) and note.source_message_id not in seen
              and _uint(note.revision, 1) and _hex(note.record_sha256, 64)
              and _space(note.space) and note.space == q.space)
        _unit(note.vector, q.space.dimension)
        seen.add(note.source_message_id)


def _current(issuer, a, *args):
    _need(isinstance(issuer, SemanticFixtureAuthority) and issuer.approved_search() is a)
    _shape(a, *args)
    current = issuer.observe_search()
    _shape(current, *args)
    _need(current is not a and current == a and issuer.approved_search() is a)


def _read(conn, a):
    # Existing protected catalog validates fixture ownership/shape, read-only
    # state, registered scopes, row caps and NULL accepted vector invariants.
    # Existing factual gate and unpack validate every selected accepted row.
    catalog = inspect_catalog_v2(conn, a.registered_projects, enabled=a.enabled, stop=a.stop)
    _need(type(catalog) is CatalogV2Result and catalog.status == 'READY_METADATA_ONLY'
          and catalog.operational_authority is False)
    key = gate(conn, a.scope, a.enabled, a.stop)
    cursor = conn.execute('SELECT id,source,content,vector,ts FROM main.chunks '
                          'WHERE space=? AND scope=? ORDER BY id COLLATE BINARY LIMIT ?',
                          (SPACE, key, MAX_ROWS+1))
    try:
        rows = cursor.fetchall()
    finally:
        cursor.close()
    _need(len(rows) <= MAX_ROWS)
    records = tuple(unpack(row, a.scope, key) for row in rows)
    _need(all(type(r) is FactualRecord and r.provenance == 'USER_REPORTED'
              and r.status in ('active','deleted') for r in records)
          and len({r.source_message_id for r in records}) == len(records))
    _need(inspect_catalog_v2(conn, a.registered_projects, enabled=a.enabled, stop=a.stop) == catalog)
    return catalog, records


def _rank(records, a):
    eligible = {r.source_message_id:r for r in records
                if r.status == 'active' and r.timestamp <= a.now
                and (r.expiry is None or a.now < r.expiry)}
    q = _unit(a.query_embedding.vector, a.query_embedding.space.dimension)
    ranked = []
    for note in a.note_embeddings:
        record = eligible.get(note.source_message_id)
        # Discard the whole result on stale/ineligible supplied embeddings.
        # Missing embeddings are allowed and never trigger a lexical fallback.
        _need(record is not None and record.revision == note.revision)
        raw = encode(record)
        _need(_sha(raw) == note.record_sha256)
        v = _unit(note.vector, note.space.dimension)
        cosine = max(-1.0, min(1.0, math.fsum(x*y for x,y in zip(q, v))))
        if cosine >= MIN_COSINE:
            ranked.append((-cosine, -record.importance, -record.timestamp,
                           record.source_message_id, raw, SemanticHit(record, cosine)))
    ranked.sort(key=lambda hit: hit[:4])
    hits = []
    used = 0
    for *_, raw, hit in ranked:
        if len(hits) == MAX_HITS or used + len(raw) > MAX_BYTES:
            break
        hits.append(hit)
        used += len(raw)
    return tuple(hits)


def semantic_query(issuer, approval, connection, *, scope, turn_id, query, now, enabled, stop):
    """Return bounded untrusted semantic hits or fixed content-free HOLD.

    Exact full approved query UTF-8 digest; no automatic embedding operation.
    Nonlexical hits must pass the fixed cosine threshold in the same versioned
    space/model digest/dimension, with a matching current canonical record.
    Both authoritative control and selected source records are re-observed,
    after claiming the approval exactly once and before returning.
    """
    try:
        _need(type(query) is str and 0 < len(query) <= MAX_BYTES and bool(query.strip()))
        raw = query.encode('utf-8', 'strict')
        _need(len(raw) <= MAX_BYTES)
        a = approval
        args = (connection, scope, turn_id, _sha(raw), now, enabled, stop)
        _current(issuer, a, *args)
        _need(issuer.claim_turn(a) is True)
        _current(issuer, a, *args)
        first = _read(connection, a)
        hits = _rank(first[1], a)
        _current(issuer, a, *args)
        second = _read(connection, a)
        _need(first == second and hits == _rank(second[1], a))
        _current(issuer, a, *args)
        # Authority observation itself can change the cooperative fixture.
        # Final parity validates the actual store after the last callback.
        final = _read(connection, a)
        _need(final == second and hits == _rank(final[1], a))
        return SemanticResult(VERSION, 'DATA_UNTRUSTED', hits)
    except Exception:
        return HOLD
