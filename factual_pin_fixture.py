"""Detached UI selection-to-store rehearsal, not a live authorization port.

The caller owns an exclusive, idle, disposable SQLite fixture. Its trusted
observer must resolve the currently selected project/conversation and the
current uniquely identified user message from authoritative fixture data, not
from the UI request. It must bind explicit consent to the exact UI selection
and full source snapshot, using the original consent timestamp on retries.

The trusted caller serializes source/control changes and DB access for this
whole call. Reobservation reduces stale-state errors but cannot fence STOP or
other concurrent external side effects within the existing committing put().
No OS/profile authentication, grapheme verifier, HTTP or operational authority.
The consent producer must only approve genuine validated UI selections.
"""
from dataclasses import dataclass
import re
import sqlite3

from factual_capture_candidate import SourceSnapshot, capture
from factual_catalog_fixture import SCHEMA
from factual_record_codec import CodecError, decode
from factual_store_fixture import StoreHold, put
from factual_utf16_span import Span, convert_span


@dataclass(frozen=True, slots=True)
class PinRequest:
    project: str
    conversation: str
    message: str
    revision: int
    start: int
    end: int
    fragment: str


@dataclass(frozen=True, slots=True)
class CurrentSource:
    project: str
    conversation: str
    message: str
    revision: int
    role: str
    text: str


@dataclass(frozen=True, slots=True)
class PinConsent:
    request: PinRequest
    source: CurrentSource
    timestamp: int
    confirmed: bool


@dataclass(frozen=True, slots=True)
class FixtureAuthority:
    connection: sqlite3.Connection
    project: str
    conversation: str
    source: CurrentSource | None
    consent: PinConsent | None
    enabled: bool
    stop: bool


@dataclass(frozen=True, slots=True)
class PinResult:
    status: str
    operational_authority: bool = False


HOLD = PinResult('HOLD')


def _identifier(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{32}', value) is not None


def _uint(value, minimum=0):
    return type(value) is int and minimum <= value <= 2**53-1


def _valid_request(request):
    return (type(request) is PinRequest
            and all(_identifier(v) for v in (request.project, request.conversation, request.message))
            and _uint(request.revision, 1) and _uint(request.start) and _uint(request.end)
            and 0 < request.end-request.start <= 4096
            and type(request.fragment) is str and 0 < len(request.fragment) <= 4096
            and bool(request.fragment.strip()))


def parse_ui_request(payload):
    """Strictly parse the exact selectMemoryPin result, never grant consent."""
    keys = set(PinRequest.__dataclass_fields__) | {'status', 'operational_authority'}
    if (type(payload) is not dict or len(payload) != len(keys)
            or any(type(k) is not str for k in payload) or set(payload) != keys
            or type(payload['status']) is not str or payload['status'] != 'PIN_CONFIRMATION_REQUIRED'
            or payload['operational_authority'] is not False):
        return None
    request = PinRequest(**{k: payload[k] for k in PinRequest.__dataclass_fields__})
    return request if _valid_request(request) else None


def _valid_source(source, request):
    return (type(source) is CurrentSource
            and all(_identifier(v) for v in (source.project, source.conversation, source.message))
            and (source.project, source.conversation, source.message) ==
                (request.project, request.conversation, request.message)
            and _uint(source.revision, 1) and source.revision == request.revision
            and type(source.role) is str and source.role == 'user'
            and type(source.text) is str and 0 < len(source.text) <= 16384)


def _authorized(state, request, connection):
    if (type(state) is not FixtureAuthority or state.connection is not connection
            or state.enabled is not True or state.stop is not False
            or not _identifier(state.project) or not _identifier(state.conversation)
            or (state.project, state.conversation) != (request.project, request.conversation)
            or not _valid_source(state.source, request)):
        return False
    consent = state.consent
    return (type(consent) is PinConsent and consent.confirmed is True
            and _uint(consent.timestamp)
            and _valid_request(consent.request) and consent.request == request
            and _valid_source(consent.source, request) and consent.source == state.source)


def _fixture_schema(connection):
    """Reject noncanonical or shadowed fixtures before the existing store call."""
    if (type(connection) is not sqlite3.Connection or connection.in_transaction
            or connection.row_factory is not None or connection.text_factory is not str):
        return False

    def query(sql):
        cursor = connection.execute(sql)
        try:
            return cursor.fetchall()
        finally:
            cursor.close()

    databases = query('PRAGMA database_list')
    if (not databases or any(r[1] not in ('main', 'temp') for r in databases)
            or sum(r[1] == 'main' for r in databases) != 1):
        return False
    if query('PRAGMA query_only') != [(0,)] or query('PRAGMA encoding') != [('UTF-8',)]:
        return False
    journal = query('PRAGMA main.journal_mode')
    if journal != [('delete',)] and not (journal == [('memory',)] and any(
            r[1] == 'main' and r[2] == '' for r in databases)):
        return False
    if query('SELECT 1 FROM temp.sqlite_schema LIMIT 1'):
        return False
    return query("SELECT type,name,tbl_name,CASE WHEN sql IS NULL OR "
                 "length(CAST(sql AS BLOB))<=8192 THEN sql ELSE '__oversize__' END "
                 'FROM main.sqlite_schema ORDER BY name COLLATE BINARY LIMIT 3') == [
                    ('table', 'chunks', 'chunks', SCHEMA),
                    ('index', 'sqlite_autoindex_chunks_1', 'chunks', None)]


def pin_from_ui(connection, payload, observe):
    """Persist a single explicitly confirmed user pin in a cooperative fixture.

    The no-argument trusted observer returns a fresh immutable authority state.
    Only fixed statuses are returned; store's revision/tombstone semantics are
    preserved. Identical request + source + timestamp retries may be UNCHANGED,
    never duplicate rows. Revision zero is unsupported by the factual codec.
    The store's project-scoped source ID key requires the trusted resolver to
    guarantee immutable message ownership across conversations and revisions.
    """
    try:
        request = parse_ui_request(payload)
        if request is None or type(connection) is not sqlite3.Connection:
            return HOLD
        state = observe()
        if not _authorized(state, request, connection) or not _fixture_schema(connection):
            return HOLD
        scope = 'project:' + request.project
        source = state.source
        span = convert_span(source.text, request.start, request.end, request.fragment)
        if type(span) is not Span:
            return HOLD
        candidate = capture(SourceSnapshot(source.message, source.revision, scope, source.role, source.text),
                            source_message_id=request.message, revision=request.revision,
                            scope=scope, start=span.start, end=span.end, value=span.literal,
                            mode='operator_pin', kind='pin', importance=10,
                            enabled=state.enabled, stop=state.stop, timestamp=state.consent.timestamp)
        if candidate.status != 'CANDIDATE_ONLY' or candidate.operational_authority is not False:
            return HOLD
        record = decode(candidate.canonical)
        if (record.provenance, record.status, record.kind, record.importance) != ('USER_REPORTED', 'active', 'pin', 10):
            return HOLD
        # Re-observe the whole authority, consent, exact source and fixture
        # identity before delegating the existing transactional store operation.
        current = observe()
        if not _authorized(current, request, connection) or current != state or not _fixture_schema(connection):
            return HOLD
        status = put(connection, record, scope=scope, enabled=current.enabled, stop=current.stop)
        return PinResult(status) if status in ('STORED', 'UNCHANGED') else HOLD
    except (CodecError, StoreHold, sqlite3.Error, UnicodeError, ValueError, TypeError, AttributeError, OverflowError):
        return HOLD
    except Exception:
        # Trusted fixture observer failure must also refuse without exposing data.
        return HOLD
