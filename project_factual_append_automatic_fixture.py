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


def _append_receipt(route, raw, append_binding, append_intent, observe_append):
    try:
        # No external receipt argument or fallback. Existing append coordinator
        # validates exact request, owner, current selection, CAS and STOP;
        # claims the original one-use append intent before attempting effects.
        result = appended.append_with_receipt(route,raw,append_binding,append_intent,observe_append)
        if type(result) is not appended.ReceiptResult or result.operational_authority is not False:
            return None, UNCERTAIN
        if result.status == 'HOLD' and result.receipt is None:
            return None, HOLD
        if result.status != 'RECEIPT_READY' or type(result.receipt) is not AppendReceipt:
            return None, UNCERTAIN
        return result, None
    except Exception:
        return None, UNCERTAIN


def append_then_capture(route, raw, append_binding, append_intent, observe_append,
                        *, capture_consent=None, observe_capture=None):
    """Fixed status pair only; exact append can succeed independently of memory.

    OFF/absent memory consent does not touch the memory database. An expired,
    changed, malformed or unconfirmed memory selection is HOLD_CAPTURE after
    a verified append. Capture uncertainty reports possible pending commit,
    never a second append or a retry recommendation.
    """
    result, refused = _append_receipt(route,raw,append_binding,append_intent,observe_append)
    if refused is not None:
        return refused
    return _capture_verified_append(result,append_binding,append_intent,capture_consent,observe_capture)


def _capture_verified_append(result, append_binding, append_intent, capture_consent, observe_capture):
    # Private continuation only: both public entry points obtain the result
    # directly from the same one-shot append coordinator; no historical input.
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


HOST_ACK_VERSION = 'protected_append_capture_ack_v1'


@dataclass(frozen=True, slots=True)
class HostAppendResult:
    append_status: str
    candidate_status: str
    ack_status: str = 'HOLD_ACK'
    http_status: int | None = None
    acknowledgement: bytes | None = field(default=None, repr=False)
    version: str = HOST_ACK_VERSION
    operational_authority: bool = False


def _current_ack(result, binding, intent, observe):
    """Fresh selected metadata fence, not ACK reconstruction or another append."""
    receipt=result.receipt
    ack=result._acknowledgement
    if type(ack) is not bytes:
        raise ValueError('HOLD')
    p,c=receipt.appended_conversation.project_id,receipt.appended_conversation.id
    store=appended._check(binding,intent,p,c,observe)
    # No transcript/draft read. The original verified bytes are held until
    # current exact revision and scope are positively checked in the same
    # protected store, then the existing pin/STOP gate rechecked.
    with store._transaction():
        summary=store._owned(p,c)
        store._scope(p)
        if summary!=receipt.appended_conversation:
            raise ValueError('HOLD')
    if appended._check(binding,intent,p,c,observe) is not store:
        raise ValueError('HOLD')
    # A selected-owner callback can itself advance the conversation after
    # the first read. Final root verification can also change the selection.
    # Check that selection before the last exact summary read in the protected
    # transaction; a reentrant observer must fail closed rather than mutate.
    # No selected-owner callback follows this read. The fixture owner must
    # still serialize selection/control and both stores; no atomic HTTP fence.
    with store._transaction():
        # Preserve composite membership before any project root access.
        if store._owned(p,c)!=receipt.appended_conversation:
            raise ValueError('HOLD')
        store._scope(p)
        if appended._check(binding,intent,p,c,observe) is not store:
            raise ValueError('HOLD')
        if store._owned(p,c)!=receipt.appended_conversation:
            raise ValueError('HOLD')
    if appended._store(binding) is not store:
        raise ValueError('HOLD')
    return ack


def append_then_capture_host_v1(route, raw, append_binding, append_intent, observe_append,
                                *, capture_consent=None, observe_capture=None):
    """Trusted in-process host result port, no HTTP route or default hook.

    Preserve the existing exact 201 metadata ACK only from this verified
    append; return independent append/capture statuses. Missing/noncanonical
    ACK, stale selected revision, STOP, owner loss or uncertain capture
    withholds ACK without rewriting an already verified append disposition.
    Never retry, reconstruct a prior receipt, return literal/history, or
    accept a memory proposal. No memory access without explicit opt-in.
    A future route still needs its own final pairing/export fence and exact
    refusal mapping; this port supplies no HTTP response on HOLD/UNCERTAIN.
    """
    result,refused=_append_receipt(route,raw,append_binding,append_intent,observe_append)
    if refused is not None:
        return HostAppendResult(refused.append_status,refused.candidate_status)
    if type(result._acknowledgement) is not bytes:
        return HostAppendResult('APPENDED_VERIFIED','NOT_ATTEMPTED')
    observed_stop=False
    def observe_host_capture():
        nonlocal observed_stop
        state=observe_capture()
        # A negative STOP observation must not be hidden by the fixed
        # HOLD_CAPTURE result or a later inconsistent cleared observation.
        if type(state) is CaptureSelection and state.stop is not False:
            observed_stop=True
        return state
    observer=observe_host_capture if callable(observe_capture) else observe_capture
    outcome=_capture_verified_append(result,append_binding,append_intent,capture_consent,observer)
    if observed_stop or outcome.candidate_status=='UNCERTAIN_CAPTURE':
        return HostAppendResult(outcome.append_status,outcome.candidate_status)
    try:
        ack=_current_ack(result,append_binding,append_intent,observe_append)
        return HostAppendResult(outcome.append_status,outcome.candidate_status,'ACK_READY',201,ack)
    except Exception:
        return HostAppendResult(outcome.append_status,outcome.candidate_status)


# Explicit, separate proposal lane. Existing heuristic append_then_capture
# remains unchanged; a malformed model proposal never falls back to it.
MODEL_PROPOSAL_MODE = 'MODEL_PROPOSAL_V1'


@dataclass(frozen=True, slots=True)
class ModelCaptureConsent:
    capture: CaptureConsent = field(repr=False)
    proposal_sha256: str = field(repr=False)
    approved: bool = False
    mode: str = MODEL_PROPOSAL_MODE


@dataclass(frozen=True, slots=True)
class ModelCaptureSelection:
    consent: ModelCaptureConsent = field(repr=False)
    owner: object = field(repr=False)
    connection: sqlite3.Connection = field(repr=False)
    project: str
    conversation: str
    proposal_sha256: str = field(repr=False)
    opted_in: bool = False
    stop: bool = True
    now: int = 0


def _proposal_hash(raw, digest):
    import hashlib
    import re
    from factual_model_proposal_fixture import MAX_PROPOSAL_BYTES
    return (type(raw) is bytes and 0 < len(raw) <= MAX_PROPOSAL_BYTES
            and type(digest) is str and re.fullmatch('[0-9a-f]{64}', digest) is not None
            and hashlib.sha256(raw).hexdigest() == digest)


def _observe_model_capture(consent, observe, bound, intent):
    state = observe()
    if (type(state) is not ModelCaptureSelection or state.consent is not consent
            or type(state.proposal_sha256) is not str
            or state.proposal_sha256 != consent.proposal_sha256
            or consent.approved is not True or type(consent.mode) is not str
            or consent.mode != MODEL_PROPOSAL_MODE):
        raise ValueError('HOLD')
    # Reuse the exact existing owner/connection/scope/lease/STOP gate.
    base = consent.capture
    return _observe_capture(base, lambda: CaptureSelection(
        base, state.owner, state.connection, state.project, state.conversation,
        state.opted_in, state.stop, state.now), bound, intent)


def _capture_model_proposal(binding, intent, consent, observe_model, proposal_raw):
    """Explicit model proposal -> existing one-row pending writer, never accept.

    Caller owns both stores and serializes source/selection/control. Once the
    pending writer was attempted, missing/mismatched readback or STOP returns
    UNCERTAIN, never an automatic retry. No provider or model invocation.
    """
    from factual_model_proposal_fixture import ModelProposalResult, decode_model_proposal
    attempted = False
    try:
        # Even this private path requires the exact separately approved model
        # mode; a heuristic AutomaticAuthority observer is not sufficient.
        if (type(consent) is not ModelCaptureConsent or type(consent.capture) is not CaptureConsent
                or consent.approved is not True or type(consent.mode) is not str
                or consent.mode != MODEL_PROPOSAL_MODE or not callable(observe_model)
                or type(binding) is not automatic.AutomaticBinding
                or consent.capture.append_binding is not binding.receipt_binding
                or consent.capture.connection is not binding.connection
                or consent.capture.opted_in is not True or not consent.capture._used.is_set()
                or type(intent) is not automatic.AutomaticIntent or intent.binding is not binding
                or intent.opted_in is not True or not automatic._time(intent.issued_at)
                or intent.issued_at != consent.capture.issued_at
                or intent.issued_at > automatic._MAX_TIME-automatic.TTL_SECONDS
                or not intent._take() or not _proposal_hash(proposal_raw, consent.proposal_sha256)):
            return automatic.AutomaticResult('HOLD')
        proposal_sha256 = consent.proposal_sha256

        def observe():
            return _observe_model_capture(consent, observe_model, binding, intent)

        automatic._store(binding)
        source, now = automatic._source(binding, intent, observe)
        scope = 'project:'+source.project
        expiry = intent.issued_at + automatic.TTL_SECONDS

        def decode_current(current, at):
            # All values except raw inert suggestion come from the verified
            # protected source and the already consumed independent opt-in.
            if not _proposal_hash(proposal_raw, proposal_sha256):
                raise ValueError('HOLD')
            snapshot = automatic.SourceSnapshot(current.message, current.revision,
                                                'project:'+current.project, current.role, current.text)
            result = decode_model_proposal(
                proposal_raw, current=snapshot, scope=scope, timestamp=intent.issued_at,
                expiry=expiry, now=at, enabled=True, stop=False)
            if type(result) is not ModelProposalResult or result.operational_authority is not False:
                raise ValueError('HOLD')
            return snapshot, result

        snapshot, proposal = decode_current(source, now)
        if proposal.status == 'NO_CANDIDATE':
            return automatic.AutomaticResult('NO_CANDIDATE')
        if proposal.status != 'PROPOSAL_ONLY' or proposal.canonical is None:
            return automatic.AutomaticResult('HOLD')
        expected = automatic.decode(proposal.canonical)

        def rows(at):
            listed = automatic.list_pending(binding.connection, scope=scope, now=at,
                                            enabled=True, stop=False, limit=automatic.MAX_PER_SCOPE)
            if (type(listed) is not automatic.PendingResult
                    or listed.status != 'PENDING_DATA_UNTRUSTED'
                    or listed.operational_authority is not False):
                raise ValueError('HOLD')
            return listed.records

        before = rows(now)
        if any(r.source_message_id == source.message for r in before):
            return automatic.AutomaticResult('HOLD_REPLAY')
        fresh, latest = automatic._source(binding, intent, observe)
        if fresh != source or latest < now:
            return automatic.AutomaticResult('HOLD')
        # Re-decode the same independently digested raw bytes against the
        # independently reacquired whole source at the writer boundary.
        current, confirmed = decode_current(fresh, latest)
        if confirmed != proposal or current != snapshot:
            return automatic.AutomaticResult('HOLD')
        # Decode is pure but may take time. Re-observe STOP/selection/source
        # after decoding, before the existing pending writer is attempted.
        final_source, final_time = automatic._source(binding, intent, observe)
        if final_source != fresh or final_time < latest:
            return automatic.AutomaticResult('HOLD')
        attempted = True
        outcome = automatic.put_pending(
            binding.connection, confirmed.canonical, current=current, scope=scope,
            start=confirmed.start, end=confirmed.end, timestamp=intent.issued_at,
            expiry=expiry, now=final_time, enabled=True, stop=False)
        after_source, after_time = automatic._source(binding, intent, observe)
        if after_source != source or after_time < final_time:
            return automatic.AutomaticResult('UNCERTAIN')
        after = rows(after_time)
        if type(outcome) is not automatic.PendingResult or outcome.operational_authority is not False:
            return automatic.AutomaticResult('UNCERTAIN')
        surviving = tuple(r for r in before if r.expiry > after_time)
        if (outcome.status == 'STORED_PENDING' and expected in after
                and tuple(r for r in after if r != expected) == surviving):
            return automatic.AutomaticResult('STORED_PENDING')
        if (type(outcome.status) is str and outcome.status.startswith('HOLD_')
                and after == surviving):
            return automatic.AutomaticResult('HOLD')
        return automatic.AutomaticResult('UNCERTAIN')
    except Exception:
        return automatic.AutomaticResult('UNCERTAIN' if attempted else 'HOLD')


def append_then_model_capture(route, raw, append_binding, append_intent, observe_append,
                              *, model_consent=None, proposal_raw=None, observe_model=None):
    """Explicit model-suggestion alternative to the existing heuristic lane.

    The caller provides inert JSON already obtained elsewhere and a distinct
    approved digest-bound opt-in. The existing protected read-binding, pin and
    lease-owner identity are the fixture session boundary; no new browser or
    runtime authentication grant is introduced. The suggestion may name an anticipated
    message ID, but only the actual protected append receipt/current readback
    establishes source identity; no historical receipt is accepted or returned.
    No model callable, live hook or fallback to heuristic capture. A verified
    append survives optional memory refusal/uncertainty without reappend.
    A future asynchronous Director proposal produced only after append needs
    its own epoch-bound retained receipt/consent contract; this fixture does
    not expose receipts or authorize reuse of any historical note.
    """
    try:
        result = appended.append_with_receipt(route, raw, append_binding, append_intent, observe_append)
        if type(result) is not appended.ReceiptResult or result.operational_authority is not False:
            return UNCERTAIN
        if result.status == 'HOLD' and result.receipt is None:
            return HOLD
        if result.status != 'RECEIPT_READY' or type(result.receipt) is not AppendReceipt:
            return UNCERTAIN
    except Exception:
        return UNCERTAIN

    attempted = False
    try:
        if model_consent is None:
            return PipelineResult('APPENDED_VERIFIED', 'DISABLED')
        if (type(model_consent) is not ModelCaptureConsent
                or not _valid_consent(model_consent.capture, append_binding, append_intent, result.receipt)
                or not model_consent.capture._take()):
            return PipelineResult('APPENDED_VERIFIED', 'HOLD_CAPTURE')
        base = model_consent.capture
        if base.opted_in is False:
            return PipelineResult('APPENDED_VERIFIED', 'DISABLED')
        if (model_consent.approved is not True or type(model_consent.mode) is not str
                or model_consent.mode != MODEL_PROPOSAL_MODE
                or not _proposal_hash(proposal_raw, model_consent.proposal_sha256)
                or not callable(observe_model)):
            return PipelineResult('APPENDED_VERIFIED', 'HOLD_CAPTURE')
        bound = automatic.bind_fixture(append_binding, result, base.connection)
        intent = automatic.AutomaticIntent(bound, base.issued_at, True)

        def observe():
            return _observe_model_capture(model_consent, observe_model, bound, intent)

        observe()
        attempted = True
        outcome = _capture_model_proposal(bound, intent, model_consent, observe_model,
                                          proposal_raw)
        if type(outcome) is not automatic.AutomaticResult or outcome.operational_authority is not False:
            return PipelineResult('APPENDED_VERIFIED', 'UNCERTAIN_CAPTURE')
        if outcome.status in ('STORED_PENDING', 'NO_CANDIDATE'):
            return PipelineResult('APPENDED_VERIFIED', outcome.status)
        if outcome.status in ('HOLD', 'HOLD_REPLAY'):
            return PipelineResult('APPENDED_VERIFIED', 'HOLD_CAPTURE')
        return PipelineResult('APPENDED_VERIFIED', 'UNCERTAIN_CAPTURE')
    except Exception:
        return PipelineResult('APPENDED_VERIFIED', 'UNCERTAIN_CAPTURE' if attempted else 'HOLD_CAPTURE')
