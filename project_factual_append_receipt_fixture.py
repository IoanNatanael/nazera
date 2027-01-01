"""One-shot explicit user-note receipt from actual protected fixture append.

This is a trusted in-process coordinator, NOT a Handler, new route or public
API. Only an independently injected protected append/read pair and a trusted
operator-intent producer may call it. Receipt contains internal scoped history;
never serialize or expose it to UI, models, network or ordinary app. The caller
must preserve the receipt rather than reconstruct it from older history.
The caller serializes selection/control changes during this operation. Existing
fixture owner/pin/STOP checks and append CAS are reused; this adds no native or
operational authority, no durable receipt registry and no automatic retry.
"""
from dataclasses import dataclass, field
from hashlib import sha256
import json
import threading

from factual_note_source_fixture import (AppendReceipt, NoteAuthority,
                                        resolve_note_source, snapshot_from_projection)
from http_routes import Route, parse
import project_fixture_append_note_http as append
import project_read_only_http as read
from project_scope import ConversationSummary, _text


@dataclass(frozen=True, slots=True)
class ReceiptBinding:
    read: read._FixtureReadBinding
    append: append._FixtureAppendBinding


@dataclass(frozen=True, slots=True)
class UserNoteIntent:
    route: Route
    raw: bytes = field(repr=False)
    operation: str
    confirmed: bool
    _lock: object = field(default_factory=threading.Lock, init=False, repr=False, compare=False)
    _used: threading.Event = field(default_factory=threading.Event, init=False, repr=False, compare=False)

    def _take(self):
        # Shared intent identity cannot be reused even through a second binding.
        # Trusted caller must not manufacture a duplicate consent after HOLD.
        with self._lock:
            if self._used.is_set():
                return False
            self._used.set()
            return True


@dataclass(frozen=True, slots=True)
class AppendAuthority:
    binding: ReceiptBinding
    owner: object
    intent: UserNoteIntent
    project: str
    conversation: str
    enabled: bool
    stop: bool
    confirmed: bool


@dataclass(frozen=True, slots=True)
class ReceiptResult:
    status: str
    receipt: AppendReceipt | None = field(default=None, repr=False)
    operational_authority: bool = False
    # Actual public-shaped metadata ACK, retained only for an exact verified
    # append. It is not the receipt/history and cannot authorize capture.
    _acknowledgement: bytes | None = field(default=None, repr=False, compare=False)


HOLD = ReceiptResult('HOLD')
UNCERTAIN = ReceiptResult('UNCERTAIN')


def _store(binding):
    if type(binding) is not ReceiptBinding:
        raise ValueError('HOLD')
    return append._store(binding.append, binding.read)


def bind_fixture(read_binding, append_binding):
    """Independent trusted fixture injection; never provision or open a store."""
    binding = ReceiptBinding(read_binding, append_binding)
    _store(binding)
    return binding


def _route(route):
    return (type(route) is Route and type(route.path) is str and type(route.parts) is tuple
            and all(type(p) is str for p in route.parts) and route.private is True
            and len(route.parts) == 6 and route.parts[:2] == ('api', 'projects')
            and route.parts[3] == 'conversations' and route.parts[5] == 'messages'
            and route == parse('POST', route.path))


def _json(raw, limit):
    if type(raw) is not bytes or not 1 <= len(raw) <= limit:
        raise ValueError('HOLD')
    return json.loads(raw.decode('utf-8', 'strict'), object_pairs_hook=append._unique,
                      parse_constant=append._reject_constant)


def _keys(obj, keys):
    return type(obj) is dict and set(obj) == set(keys)


def _initial(route, raw, intent):
    if (not _route(route) or type(intent) is not UserNoteIntent or not _route(intent.route)
            or intent.route != route or type(raw) is not bytes or type(intent.raw) is not bytes
            or len(raw) > append.MAX_BODY_BYTES or intent.raw != raw
            or type(intent.operation) is not str or intent.operation != 'EXPLICIT_LOCAL_USER_NOTE'
            or intent.confirmed is not True):
        raise ValueError('HOLD')
    obj = _json(raw, append.MAX_BODY_BYTES)
    if not _keys(obj, ('expected_revision', 'text')):
        raise ValueError('HOLD')
    expected, note = obj['expected_revision'], obj['text']
    if type(expected) is not int or not 0 <= expected < 2**53-1:
        raise ValueError('HOLD')
    _text(note, nonblank=True)
    return expected, note


def _check(binding, intent, p, c, observe):
    state = observe()
    if (type(state) is not AppendAuthority or state.binding is not binding
            or state.owner is not binding.read or state.intent is not intent
            or type(state.project) is not str or type(state.conversation) is not str
            or (state.project, state.conversation) != (p, c)
            or state.enabled is not True or state.stop is not False or state.confirmed is not True):
        raise ValueError('HOLD')
    return _store(binding)


def _snapshot(binding, intent, p, c, observe):
    _check(binding, intent, p, c, observe)
    route = parse('GET', '/api/projects/'+p+'/conversations/'+c)
    status, raw = read.fixture_get(route, binding.read)
    if type(status) is not int or status != 200:
        raise ValueError('HOLD')
    snapshot = snapshot_from_projection(_json(raw, read.MAX_RESPONSE_BYTES))
    if snapshot is None or (snapshot.conversation.project_id, snapshot.conversation.id) != (p,c):
        raise ValueError('HOLD')
    _check(binding, intent, p, c, observe)
    return snapshot


def append_with_receipt(route, raw, binding, intent, observe):
    """Run at most one protected append; after an ambiguous attempt, never retry.

    HOLD means no proven receipt (including checked pre-write refusals); an
    UNCERTAIN result means append may already have committed. Neither permits
    reuse of the claimed intent. Only this in-process trusted caller receives
    successful receipt material. Later pinning requires separate pin consent.
    """
    attempted = False
    try:
        expected, note = _initial(route, raw, intent)
        if not intent._take():
            return HOLD
        p, c = route.parts[2], route.parts[4]
        before = _snapshot(binding, intent, p, c, observe)
        if before.conversation.revision != expected:
            return HOLD
        _check(binding, intent, p, c, observe)
        attempted = True
        status, response = append.fixture_append(route, binding.append, binding.read, raw)
        ack = _json(response, read.MAX_RESPONSE_BYTES)
        if type(status) is not int or status != 201:
            known = {400:'INVALID', 404:'NOT_FOUND', 409:'CONFLICT', 413:'LIMIT'}
            return HOLD if type(status) is int and status in known and ack == {'error':known[status]} else UNCERTAIN
        if (not _keys(ack, ('conversation','message'))
                or not _keys(ack['conversation'], ('id','project_id','name','revision'))
                or not _keys(ack['message'], ('seq',))
                or type(ack['message']['seq']) is not int
                or type(ack['conversation']['revision']) is not int):
            return UNCERTAIN
        after = _snapshot(binding, intent, p, c, observe)
        summary = ConversationSummary(**ack['conversation'])
        receipt = AppendReceipt(binding.read, 'EXPLICIT_LOCAL_USER_NOTE', True, note,
                                sha256(note.encode('utf-8')).hexdigest(), expected, status,
                                summary, ack['message']['seq'], before, after)

        def observe_note():
            current = _snapshot(binding, intent, p, c, observe)
            if current != after:
                raise ValueError('HOLD')
            # This confirmation is the explicit note append consent only.
            return NoteAuthority(binding.read, p, c, current, receipt, True, False, True)

        result = resolve_note_source(receipt, observe_note)
        if result.status != 'SOURCE_READY' or result.operational_authority is not False:
            return UNCERTAIN
        _check(binding, intent, p, c, observe)
        # Retain exact original bytes; never regenerate or reappend to obtain
        # an ACK. Noncanonical equivalent JSON preserves legacy receipt behavior
        # but cannot enter the new exact ACK port.
        acknowledgement=response if response==read._encoded(ack) else None
        return ReceiptResult('RECEIPT_READY', receipt, _acknowledgement=acknowledgement)
    except Exception:
        return UNCERTAIN if attempted else HOLD
