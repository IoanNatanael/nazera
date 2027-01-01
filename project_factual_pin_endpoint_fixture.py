"""Selected explicit note pin: socketless, disposable fixture endpoint only.

Trusted fixture owner injects a retained NZ647 successful receipt result and
an exclusive factual SQLite connection. Never reconstruct receipts from
history or accept them from UI. The UI can receive only the individual
receipted source, and submit the exact bounded selection payload; an
independent operator-consent producer binds that selection to the source
and timestamp. The caller serializes control, selection and both stores
for each invocation. Python object identity is cooperative, not physical
authentication. A STOP or failure after a possible commit is UNCERTAIN,
not rollback or retry authority. No default binding, handler or listener.
"""
from dataclasses import dataclass, field
import sqlite3
import threading

import factual_pin_fixture as pin
import factual_store_fixture as facts
from factual_note_source_fixture import (
    AppendReceipt, HistorySnapshot, NoteAuthority, resolve_note_source,
)
from factual_record_codec import FactualRecord, encode
import project_factual_append_receipt_fixture as appended


@dataclass(frozen=True, slots=True)
class PinBinding:
    receipt_binding: appended.ReceiptBinding
    retained: appended.ReceiptResult = field(repr=False)
    connection: sqlite3.Connection = field(repr=False)


@dataclass(frozen=True, slots=True)
class PinIntent:
    binding: PinBinding = field(repr=False)
    consent: pin.PinConsent = field(repr=False)
    _lock: object = field(default_factory=threading.Lock, init=False, repr=False, compare=False)
    _used: threading.Event = field(default_factory=threading.Event, init=False, repr=False, compare=False)

    def _take(self):
        with self._lock:
            if self._used.is_set():
                return False
            self._used.set()
            return True


@dataclass(frozen=True, slots=True)
class SelectionAuthority:
    binding: PinBinding
    owner: object
    connection: sqlite3.Connection
    project: str
    conversation: str
    intent: PinIntent | None = field(repr=False)
    enabled: bool
    stop: bool


def _result(status):
    return {'status': status, 'operational_authority': False}


def _store(binding):
    if (type(binding) is not PinBinding
            or type(binding.retained) is not appended.ReceiptResult
            or binding.retained.status != 'RECEIPT_READY'
            or binding.retained.operational_authority is not False
            or type(binding.retained.receipt) is not AppendReceipt
            or type(binding.receipt_binding) is not appended.ReceiptBinding
            or binding.retained.receipt.owner is not binding.receipt_binding.read
            or not pin._fixture_schema(binding.connection)):
        raise ValueError('HOLD')
    return appended._store(binding.receipt_binding)


def bind_fixture(receipt_binding, retained, connection):
    """Trusted in-process injection of existing objects, never open a path."""
    binding = PinBinding(receipt_binding, retained, connection)
    _store(binding)
    return binding


def _check(binding, intent, observe):
    state = observe()
    receipt = binding.retained.receipt
    conv = receipt.appended_conversation
    if (type(state) is not SelectionAuthority or state.binding is not binding
            or state.owner is not binding.receipt_binding.read
            or state.connection is not binding.connection or state.intent is not intent
            or not pin._identifier(state.project) or not pin._identifier(state.conversation)
            or (state.project, state.conversation) != (conv.project_id, conv.id)
            or state.enabled is not True or state.stop is not False):
        raise ValueError('HOLD')
    return _store(binding), state


def _snapshot(binding, intent, observe):
    store, state = _check(binding, intent, observe)
    # Exact protected store ownership before root check, without serializing
    # full history into HTTP/JSON or disclosing draft or any foreign record.
    with store._transaction():
        summary = store._owned(state.project, state.conversation)
        store._scope(state.project)
        messages = store._messages(state.project, state.conversation)
        result = HistorySnapshot(summary, tuple(messages))
    _check(binding, intent, observe)
    return result


def _source(binding, intent, observe):
    receipt = binding.retained.receipt
    snapshots = []

    def observe_note():
        current = _snapshot(binding, intent, observe)
        snapshots.append(current)
        return NoteAuthority(binding.receipt_binding.read, current.conversation.project_id,
                             current.conversation.id, current, receipt, True, False, True)

    resolved = resolve_note_source(receipt, observe_note)
    if (resolved.status != 'SOURCE_READY' or resolved.operational_authority is not False
            or type(resolved.source) is not pin.CurrentSource or len(snapshots) != 2
            or snapshots[0] != snapshots[1]):
        raise ValueError('HOLD')
    return resolved.source, snapshots[0]


def selected_source(binding, observe):
    """Return one verified receipted source for UI selection, not pin consent."""
    try:
        _store(binding)
        source, _ = _source(binding, None, observe)
        return {**_result('SOURCE_READY'), 'source': {
            'project': source.project, 'conversation': source.conversation,
            'message': source.message, 'revision': source.revision,
            'role': source.role, 'text': source.text}}
    except Exception:
        return _result('HOLD')


def _row(connection, request):
    if not pin._fixture_schema(connection):
        raise ValueError('HOLD')
    scope = 'project:' + request.project
    key = facts.scope_key(scope)
    cursor = connection.execute(
        'SELECT id,source,content,vector,ts FROM chunks WHERE id=? AND space=? AND scope=?',
        (facts.identity(key, request.message), facts.SPACE, key))
    try:
        row = cursor.fetchone()
        if cursor.fetchone() is not None:
            raise ValueError('HOLD')
    finally:
        cursor.close()
    return None if row is None else facts.unpack(row, scope, key)


def selected_pin(binding, payload, intent, observe):
    """Exactly one consent claim and store attempt; fixed public result only."""
    attempted = False
    try:
        request = pin.parse_ui_request(payload)
        if (request is None or type(intent) is not PinIntent or intent.binding is not binding
                or type(intent.consent) is not pin.PinConsent
                or not pin._valid_request(intent.consent.request)
                or intent.consent.request != request or intent.consent.confirmed is not True
                or not pin._uint(intent.consent.timestamp)
                or not intent._take()):
            return _result('HOLD')
        _store(binding)
        source, snapshot = _source(binding, intent, observe)
        consent = intent.consent
        if not pin._valid_source(source, request) or not pin._valid_source(consent.source, request) or source != consent.source:
            return _result('HOLD')
        # Construct only the same exact record the existing pin adapter is
        # allowed to store; the existing adapter verifies literal UTF-16 span
        # and whole-source secret filters before any write.
        expected = FactualRecord(request.message, request.revision, 'project:'+request.project,
                                  'pin', request.fragment, 'USER_REPORTED', 10,
                                  consent.timestamp, None, 'active')
        encode(expected)
        before = _row(binding.connection, request)

        def observe_pin():
            fresh, current = _source(binding, intent, observe)
            if fresh != source or current != snapshot:
                raise ValueError('HOLD')
            return pin.FixtureAuthority(binding.connection, request.project, request.conversation,
                                        fresh, consent, True, False)

        observe_pin()
        attempted = True
        result = pin.pin_from_ui(binding.connection, payload, observe_pin)
        # Revalidate actual protected history, same authority, and exact
        # factual row. No claim of rollback on a post-commit STOP/read error.
        observe_pin()
        after = _row(binding.connection, request)
        observe_pin()
        if type(result) is not pin.PinResult or result.operational_authority is not False:
            return _result('UNCERTAIN')
        if result.status == 'STORED' and after == expected and before != after:
            return _result('STORED')
        if result.status == 'UNCHANGED' and before == after == expected:
            return _result('UNCHANGED')
        if result.status == 'HOLD' and before == after:
            return _result('HOLD')
        return _result('UNCERTAIN')
    except Exception:
        return _result('UNCERTAIN' if attempted else 'HOLD')
