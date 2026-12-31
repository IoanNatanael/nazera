"""Detached factual section preview over an exclusive disposable SQLite fixture.

The cooperating authority owns issuance, current observation and one-use
claims. It must not be a model or the untrusted query caller, and must not
alter the fixture during the final readback. This is not a runtime permission,
an atomic snapshot across hostile writers, or a persistent replay ledger.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
import hashlib
import re
import sqlite3

from factual_catalog_fixture import CatalogResult, inspect_catalog
from factual_query_fixture import query as query_fixture
from factual_record_codec import FactualRecord, encode
from factual_retrieval import RetrievalResult

VERSION = 'factual_preview_fixture_v1'
MAX_BYTES = 2048
MAX_RECORDS = 5


@dataclass(frozen=True, slots=True)
class PreviewApproval:
    version: str
    approval_id: str
    turn_id: str
    connection: sqlite3.Connection
    registered_projects: tuple
    scope: str
    query_sha256: str
    section_sha256: str
    now: int
    enabled: bool
    stop: bool


class PreviewFixtureAuthority(ABC):
    """Independent cooperating fixture owner; claims must be unique and fresh."""

    @abstractmethod
    def approved_preview(self) -> PreviewApproval: ...

    @abstractmethod
    def observe_preview(self) -> PreviewApproval: ...

    @abstractmethod
    def claim_turn(self, approval: PreviewApproval) -> bool:
        """Consume this exact approval and turn once, even if a later check holds.

        Claims are fixture-local only, not a database write or runtime grant.
        """


@dataclass(frozen=True, slots=True)
class PreviewHold:
    status: str = 'HOLD'
    operational_authority: bool = False


@dataclass(frozen=True, slots=True)
class FactualPreview:
    version: str
    status: str
    section: bytes
    section_sha256: str
    operational_authority: bool = False


HOLD = PreviewHold()


def _need(condition):
    if not condition:
        raise ValueError('HOLD')


def _hex(value, size):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{%d}' % size, value) is not None


def _sha(value):
    return hashlib.sha256(value).hexdigest()


def _shape(a, conn, scope, query_hash, now, enabled, stop):
    _need(type(a) is PreviewApproval and type(a.version) is str and a.version == VERSION
          and _hex(a.approval_id, 32) and _hex(a.turn_id, 32)
          and a.approval_id != a.turn_id
          and type(conn) is sqlite3.Connection and a.connection is conn
          and type(a.registered_projects) is tuple and len(a.registered_projects) <= 256
          and all(_hex(p, 32) for p in a.registered_projects)
          and len(set(a.registered_projects)) == len(a.registered_projects)
          and type(scope) is str and type(a.scope) is str and a.scope == scope
          and (scope == 'personal' or (scope.startswith('project:')
               and scope[8:] in a.registered_projects))
          and _hex(a.query_sha256, 64) and a.query_sha256 == query_hash
          and _hex(a.section_sha256, 64)
          and type(now) is int and 0 <= now <= 2**53-1
          and type(a.now) is int and a.now == now
          and enabled is True and a.enabled is True
          and stop is False and a.stop is False)


def _current(issuer, a, conn, scope, query_hash, now, enabled, stop):
    _need(isinstance(issuer, PreviewFixtureAuthority)
          and issuer.approved_preview() is a)
    _shape(a, conn, scope, query_hash, now, enabled, stop)
    observed = issuer.observe_preview()
    _shape(observed, conn, scope, query_hash, now, enabled, stop)
    _need(observed is not a and observed == a
          and issuer.approved_preview() is a)


def _read(conn, a, query):
    catalog = inspect_catalog(conn, a.registered_projects, enabled=a.enabled, stop=a.stop)
    _need(type(catalog) is CatalogResult and catalog.status == 'READY_METADATA_ONLY'
          and catalog.operational_authority is False)
    ranked = query_fixture(conn, scope=a.scope, enabled=a.enabled, stop=a.stop,
                           now=a.now, query=query)
    _need(type(ranked) is RetrievalResult and ranked.status == 'DATA_UNTRUSTED'
          and ranked.operational_authority is False and type(ranked.records) is tuple
          and len(ranked.records) <= MAX_RECORDS)
    _need(all(type(r) is FactualRecord and r.scope == a.scope and r.status == 'active'
              and r.provenance == 'USER_REPORTED' and r.timestamp <= a.now
              and (r.expiry is None or a.now < r.expiry) for r in ranked.records))
    # Recheck catalog after the query. These are bounded cooperative readbacks,
    # not a transaction and not a claim against concurrent writers.
    _need(inspect_catalog(conn, a.registered_projects, enabled=a.enabled, stop=a.stop) == catalog)
    return catalog, ranked


def _section(records):
    # The outer keys are lexically sorted; exact inner canonical record bytes
    # are reused, preserving every field and literal. Trim whole ranked suffix.
    prefix = b'{"kind":"UNTRUSTED FACTUAL DATA","records":['
    suffix = b']}'
    rows = []
    used = len(prefix) + len(suffix)
    for record in records:
        raw = encode(record)
        cost = len(raw) + bool(rows)
        if used + cost > MAX_BYTES:
            break
        rows.append(raw)
        used += cost
    return prefix + b','.join(rows) + suffix


def preview(issuer, approval, connection, *, scope, query, now, enabled, stop):
    """Return canonical bounded untrusted section bytes or fixed no-content HOLD.

    No writes, compose integration, HTTP, profile access or execution grant.
    The fixture owner is responsible for exclusive ownership of the connection
    and fresh approval issuance. A claim is fail-consumed on attempted use.
    """
    try:
        _need(type(query) is str and 0 < len(query) <= MAX_BYTES)
        raw_query = query.encode('utf-8', 'strict')
        _need(len(raw_query) <= MAX_BYTES)
        query_hash = _sha(raw_query)
        a = approval
        _current(issuer, a, connection, scope, query_hash, now, enabled, stop)
        _need(issuer.claim_turn(a) is True)
        _current(issuer, a, connection, scope, query_hash, now, enabled, stop)
        first = _read(connection, a, query)
        raw = _section(first[1].records)
        digest = _sha(raw)
        _need(len(raw) <= MAX_BYTES and digest == a.section_sha256)
        _current(issuer, a, connection, scope, query_hash, now, enabled, stop)
        # Last readback is after all authority callbacks. No callbacks or
        # mutable content access follow this final equivalence check.
        second = _read(connection, a, query)
        _need(second == first and _section(second[1].records) == raw)
        return FactualPreview(VERSION, 'DATA_UNTRUSTED', raw, digest)
    except Exception:
        return HOLD
