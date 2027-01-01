"""One protected local user-note append, then optional automatic memory capture.

Trusted in-process coordinator only; not a new HTTP route, public input port,
live app, default hook or model action. Independent append and memory opt-in
authorities are supplied by the cooperating fixture owner. The caller must
serialize selection, STOP, clock and both stores, and mint each consent only
once. Append keeps its own CAS and one-use intent. The successful typed
receipt never leaves this operation; historical receipts are not accepted.

Project history and pending SQLite are separate transactions. A verified
append is never rolled back, repeated or described as failed merely because
optional capture was refused or uncertain. No cross-store atomicity, automatic
retry, accepted-fact mutation or operational authority.
"""
from dataclasses import dataclass, field
import sqlite3
import threading

import factual_automatic_capture_fixture as automatic
import project_factual_append_receipt_fixture as appended
from factual_note_source_fixture import AppendReceipt


@dataclass(frozen=True, slots=True)
class CaptureConsent:
    append_binding: appended.ReceiptBinding = field(repr=False)
    append_intent: appended.UserNoteIntent = field(repr=False)
    connection: sqlite3.Connection = field(repr=False)
    project: str
    conversation: str
    issued_at: int
    opted_in: bool
    _lock: object = field(default_factory=threading.Lock, init=False, repr=False, compare=False)
    _used: threading.Event = field(default_factory=threading.Event, init=False, repr=False, compare=False)

    def _take(self):
        with self._lock:
            if self._used.is_set():
                return False
            self._used.set()
            return True


@dataclass(frozen=True, slots=True)
class CaptureSelection:
    consent: CaptureConsent = field(repr=False)
    owner: object = field(repr=False)
    connection: sqlite3.Connection = field(repr=False)
    project: str
    conversation: str
    opted_in: bool
    stop: bool
    now: int


@dataclass(frozen=True, slots=True)
class PipelineResult:
    append_status: str
    candidate_status: str
    operational_authority: bool = False


HOLD = PipelineResult('HOLD_APPEND', 'NOT_ATTEMPTED')
UNCERTAIN = PipelineResult('UNCERTAIN_APPEND', 'NOT_ATTEMPTED')


def _valid_consent(consent, binding, append_intent, receipt):
    conversation = receipt.appended_conversation
    return (type(consent) is CaptureConsent and consent.append_binding is binding
            and consent.append_intent is append_intent
            and type(consent.connection) is sqlite3.Connection
            and type(consent.project) is str and type(consent.conversation) is str
            and (consent.project, consent.conversation) ==
                (conversation.project_id, conversation.id)
            and type(consent.opted_in) is bool
            and type(consent.issued_at) is int
            and 0 <= consent.issued_at <= 2**53-1-automatic.TTL_SECONDS)


def _observe_capture(consent, observe, bound, intent):
    state = observe()
    if (type(state) is not CaptureSelection or state.consent is not consent
            or state.owner is not consent.append_binding.read
            or state.connection is not consent.connection
            or type(state.project) is not str or type(state.conversation) is not str
            or (state.project,state.conversation) != (consent.project,consent.conversation)
            or state.opted_in is not True or state.stop is not False
            or type(state.now) is not int
            or not consent.issued_at <= state.now < consent.issued_at+automatic.LEASE_SECONDS):
        raise ValueError('HOLD')
    return automatic.AutomaticAuthority(bound,state.owner,state.connection,state.project,
                                        state.conversation,intent,True,False,state.now)


def append_then_capture(route, raw, append_binding, append_intent, observe_append,
                        *, capture_consent=None, observe_capture=None):
    """Fixed status pair only; exact append can succeed independently of memory.

    OFF/absent memory consent does not touch the memory database. An expired,
    changed, malformed or unconfirmed memory selection is HOLD_CAPTURE after
    a verified append. Capture uncertainty reports possible pending commit,
    never a second append or a retry recommendation.
    """
    try:
        # No external receipt argument or fallback. Existing append coordinator
        # validates exact request, owner, current selection, CAS and STOP;
        # claims the original one-use append intent before attempting effects.
        result = appended.append_with_receipt(route,raw,append_binding,append_intent,observe_append)
        if type(result) is not appended.ReceiptResult or result.operational_authority is not False:
            return UNCERTAIN
        if result.status == 'HOLD' and result.receipt is None:
            return HOLD
        if result.status != 'RECEIPT_READY' or type(result.receipt) is not AppendReceipt:
            return UNCERTAIN
    except Exception:
        return UNCERTAIN

    # At this boundary actual append receipt already proves exact scoped
    # readback. Later capture refusal must never degrade that result.
    attempted = False
    try:
        if capture_consent is None:
            return PipelineResult('APPENDED_VERIFIED','DISABLED')
        if (not _valid_consent(capture_consent,append_binding,append_intent,result.receipt)
                or not capture_consent._take()):
            return PipelineResult('APPENDED_VERIFIED','HOLD_CAPTURE')
        if capture_consent.opted_in is False:
            return PipelineResult('APPENDED_VERIFIED','DISABLED')
        if not callable(observe_capture):
            return PipelineResult('APPENDED_VERIFIED','HOLD_CAPTURE')
        # Separate consent already claimed; create exactly one auto intent only
        # at actual receipt handoff, never from historical conversation rows.
        bound = automatic.bind_fixture(append_binding,result,capture_consent.connection)
        intent = automatic.AutomaticIntent(bound,capture_consent.issued_at,True)

        def observe():
            return _observe_capture(capture_consent,observe_capture,bound,intent)

        observe()
        attempted = True
        capture = automatic.automatic_capture(bound,intent,observe)
        if type(capture) is not automatic.AutomaticResult or capture.operational_authority is not False:
            return PipelineResult('APPENDED_VERIFIED','UNCERTAIN_CAPTURE')
        if capture.status in ('STORED_PENDING','NO_CANDIDATE'):
            return PipelineResult('APPENDED_VERIFIED',capture.status)
        if capture.status in ('HOLD','HOLD_REPLAY','HOLD_STOP','HOLD_DISABLED','HOLD_TIME',
                              'HOLD_SCOPE','HOLD_SOURCE','HOLD_SPAN','HOLD_MODE',
                              'HOLD_LIMIT','HOLD_SECRET','HOLD_INVALID','HOLD_CANDIDATE',
                              'HOLD_ACCEPTED_CONFLICT','HOLD_REVISION_CONFLICT','HOLD_CAPACITY'):
            return PipelineResult('APPENDED_VERIFIED','HOLD_CAPTURE')
        return PipelineResult('APPENDED_VERIFIED','UNCERTAIN_CAPTURE')
    except Exception:
        return PipelineResult('APPENDED_VERIFIED','UNCERTAIN_CAPTURE' if attempted else 'HOLD_CAPTURE')
