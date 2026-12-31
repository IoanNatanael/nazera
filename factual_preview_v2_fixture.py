"""Detached mixed factual context preview; v1/current compose are unchanged.

The independent cooperating authority owns issuance, current observation and
single-use claims. The exact idle query-only SQLite fixture must be exclusive;
this is not isolation against hostile concurrent writers or persistent replay
protection. Neither user-reported data nor inferred proposals grant authority.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
import hashlib
import re
import sqlite3
import unicodedata

from factual_catalog_v2_fixture import CatalogV2Result, inspect_catalog_v2
from factual_pending_fixture import PendingResult, list_pending, MAX_PER_SCOPE, MAX_TTL
from factual_query_fixture import query as query_fixture
from factual_record_codec import FactualRecord, encode
from factual_retrieval import RetrievalResult

VERSION = 'factual_preview_fixture_v2'
MAX_BYTES = 2048
MAX_ACCEPTED = 5
MAX_PENDING = 3
ACCEPTED_LABEL = 'UNTRUSTED USER-REPORTED FACTUAL DATA'
PENDING_LABEL = 'UNTRUSTED INFERRED CANDIDATES - NOT FACTS OR EVIDENCE'


@dataclass(frozen=True, slots=True)
class PreviewV2Approval:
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


class PreviewV2FixtureAuthority(ABC):
    """Cooperating independent fixture owner, never the query caller/model."""

    @abstractmethod
    def approved_preview(self) -> PreviewV2Approval: ...

    @abstractmethod
    def observe_preview(self) -> PreviewV2Approval: ...

    @abstractmethod
    def claim_turn(self, approval: PreviewV2Approval) -> bool:
        """Consume this exact unique approval/turn once, including failed attempts."""


@dataclass(frozen=True, slots=True)
class PreviewV2Hold:
    status: str = 'HOLD'
    operational_authority: bool = False


@dataclass(frozen=True, slots=True)
class FactualV2Preview:
    version: str
    status: str
    section: bytes
    section_sha256: str
    operational_authority: bool = False


HOLD = PreviewV2Hold()


def _need(condition):
    if not condition:
        raise ValueError('HOLD')


def _hex(value, size):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{%d}' % size, value) is not None


def _sha(value):
    return hashlib.sha256(value).hexdigest()


def _tokens(text):
    return set(re.findall(r'[^\W_]+', unicodedata.normalize('NFC', text.casefold())))


def _shape(a, conn, scope, turn_id, query_hash, now, enabled, stop):
    _need(type(a) is PreviewV2Approval and type(a.version) is str and a.version == VERSION
          and _hex(a.approval_id, 32) and _hex(a.turn_id, 32)
          and _hex(turn_id, 32) and a.turn_id == turn_id and a.approval_id != a.turn_id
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


def _current(issuer, a, conn, scope, turn_id, query_hash, now, enabled, stop):
    _need(isinstance(issuer, PreviewV2FixtureAuthority)
          and issuer.approved_preview() is a)
    _shape(a, conn, scope, turn_id, query_hash, now, enabled, stop)
    observed = issuer.observe_preview()
    _shape(observed, conn, scope, turn_id, query_hash, now, enabled, stop)
    _need(observed is not a and observed == a and issuer.approved_preview() is a)


def _records(result, a, cap, provenance):
    _need(type(result.records) is tuple and len(result.records) <= cap
          and result.operational_authority is False)
    seen = set()
    for r in result.records:
        _need(type(r) is FactualRecord and r.scope == a.scope and r.status == 'active'
              and r.provenance == provenance and r.timestamp <= a.now
              and (r.expiry is None or a.now < r.expiry)
              and r.source_message_id not in seen)
        encode(r)
        seen.add(r.source_message_id)
        if provenance == 'INFERRED_CANDIDATE':
            _need(r.kind != 'pin' and r.expiry is not None
                  and 0 < r.expiry - r.timestamp <= MAX_TTL)


def _read(conn, a, query):
    catalog = inspect_catalog_v2(conn, a.registered_projects, enabled=a.enabled, stop=a.stop)
    _need(type(catalog) is CatalogV2Result and catalog.status == 'READY_METADATA_ONLY'
          and catalog.operational_authority is False)
    accepted = query_fixture(conn, scope=a.scope, enabled=a.enabled, stop=a.stop,
                             now=a.now, query=query)
    _need(type(accepted) is RetrievalResult and accepted.status == 'DATA_UNTRUSTED')
    _records(accepted, a, MAX_ACCEPTED, 'USER_REPORTED')
    # Read the entire bounded selected pending scope before relevance filtering.
    # list_pending also rejects accepted revision conflicts for current proposals.
    pending = list_pending(conn, scope=a.scope, enabled=a.enabled, stop=a.stop,
                           now=a.now, limit=MAX_PER_SCOPE)
    _need(type(pending) is PendingResult and pending.status == 'PENDING_DATA_UNTRUSTED')
    _records(pending, a, MAX_PER_SCOPE, 'INFERRED_CANDIDATE')
    _need(inspect_catalog_v2(conn, a.registered_projects, enabled=a.enabled, stop=a.stop) == catalog)
    return catalog, accepted, pending


def _rank_pending(records, tokens):
    ranked = []
    for r in records:
        overlap = len(tokens & _tokens(r.value))
        if overlap:
            ranked.append((-overlap, -r.importance, -r.timestamp, r.source_message_id, r))
    ranked.sort(key=lambda hit: hit[:-1])
    return tuple(hit[-1] for hit in ranked[:MAX_PENDING])


def _section(accepted, pending):
    # Canonical sorted outer keys; exact encoded record literals. Accepted
    # ranks have first claim on the shared budget; trim each whole ranked suffix.
    prefix = b'{"accepted":{"kind":"'+ACCEPTED_LABEL.encode('ascii')+b'","records":['
    middle = b']},"pending":{"kind":"'+PENDING_LABEL.encode('ascii')+b'","records":['
    suffix = b']}}'
    used = len(prefix) + len(middle) + len(suffix)
    sections = []
    for group in (accepted, pending):
        rows = []
        for record in group:
            raw = encode(record)
            cost = len(raw) + bool(rows)
            if used + cost > MAX_BYTES:
                break
            rows.append(raw)
            used += cost
        sections.append(b','.join(rows))
    return prefix + sections[0] + middle + sections[1] + suffix


def preview_v2(issuer, approval, connection, *, scope, turn_id, query, now, enabled, stop):
    """Canonical bounded two-section data, or fixed content-free HOLD.

    No writes, production compose, provider, profile or runtime access. Authority
    claims and observations must be independent and serialized with final reads.
    """
    try:
        _need(type(query) is str and 0 < len(query) <= MAX_BYTES)
        raw_query = query.encode('utf-8', 'strict')
        _need(len(raw_query) <= MAX_BYTES)
        tokens = _tokens(query)
        _need(bool(tokens))
        args = (connection, scope, turn_id, _sha(raw_query), now, enabled, stop)
        a = approval
        _current(issuer, a, *args)
        _need(issuer.claim_turn(a) is True)
        _current(issuer, a, *args)
        first = _read(connection, a, query)
        raw = _section(first[1].records, _rank_pending(first[2].records, tokens))
        digest = _sha(raw)
        _need(len(raw) <= MAX_BYTES and digest == a.section_sha256)
        _current(issuer, a, *args)
        second = _read(connection, a, query)
        _need(first == second and
              _section(second[1].records, _rank_pending(second[2].records, tokens)) == raw)
        return FactualV2Preview(VERSION, 'DATA_UNTRUSTED', raw, digest)
    except Exception:
        return HOLD
