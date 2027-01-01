"""One newly receipted local user note -> at most one pending literal candidate.

Detached fixture only. Trusted coordinator creates ONE intent at append receipt
handoff, with explicit capture opt-in, current selection and trusted clock. It
must not mint replacement intents or replay historical receipts. No inference,
model, transcript scanning, accept/pin, live listener or operational authority.
The coordinator serializes both stores, selection and STOP for the operation;
object identity and repeated observations are not physical authentication or
an atomic fence against asynchronous STOP across stores.
"""
from dataclasses import dataclass, field
import re
import sqlite3
import threading
import unicodedata

from factual_capture_candidate import SourceSnapshot, capture
from factual_note_source_fixture import (
    AppendReceipt, HistorySnapshot, NoteAuthority, resolve_note_source,
)
from factual_pending_fixture import (
    MAX_PER_SCOPE, MAX_TTL, PendingResult, list_pending, put_pending,
)
from factual_pin_fixture import CurrentSource, _fixture_schema
from factual_record_codec import MAX_VALUE, _SECRET, decode
import project_factual_append_receipt_fixture as appended

LEASE_SECONDS = 60
TTL_SECONDS = MAX_TTL
_MAX_TIME = 2**53-1

# Small opt-in grammar, independent of language detection. Retain the complete
# literal clause (including its marker), never summarize, translate or classify
# bare descriptions. No fallback to "context" or whole multi-sentence messages.
_MARKERS = (
    ('requirement', 9, r'I require |I need |My requirement is |Am nevoie de |Cerința mea este |Cerinta mea este |Trebuie să |Trebuie sa '),
    ('decision', 8, r'I decided |I have decided |My decision is |Am decis |Am hotărât |Am hotarat |Decizia mea este '),
    ('preference', 6, r'I prefer |I want |My preference is |Prefer |Vreau |Preferința mea este |Preferinta mea este '),
)
# No arbitrary quote/delimiter, negation, hypothetical, reported speech,
# obvious alternate or second independent clause. Conservative lexical veto,
# not a semantic classifier; unknown cues can still escape it.
_VETO = re.compile(
    r"(?i)\b(?:not|no|never|neither|nor|unless|if|maybe|perhaps|probably|"
    r"might|could|would|should|or|but|however|although|example|suppose|"
    r"said|says|quoted|according|fictional|hypothetical|actually|"
    r"nu|nici|fără|fara|dacă|daca|poate|probabil|sau|ori|dar|însă|insa|"
    r"totuși|totusi|deși|desi|exemplu|presupun|ipotetic|așa-zis|asa-zis|"
    r"zice|spune|spus|citat|citată|conform|fictiv|eventual)\b"
)
_SECRET_WORD = re.compile(
    r"(?i)\b(?:password|passwd|passphrase|secret|secrets|token|tokens|"
    r"api[ _-]?key|credential[s]?|private[ _-]?key|pin[ _-]?code|"
    r"parolă|parola|parole|cod[ _-]?pin|cheie[ _-]?api|"
    r"cheie[ _-]?privată|cheie[ _-]?privata|credențiale|credentiale)\b"
)
# Single simple declarative sentence; hyphenated words allowed but no URLs,
# decimal segmentation, quotes, colon/semicolon, bullets, markup or symbols.
# A final period is optional; punctuation is preserved exactly.
_BODY = re.compile(r"[\w]+(?:[ -][\w]+)*(?:\.)?", re.UNICODE)


@dataclass(frozen=True, slots=True)
class AutomaticBinding:
    receipt_binding: appended.ReceiptBinding = field(repr=False)
    retained: appended.ReceiptResult = field(repr=False)
    connection: sqlite3.Connection = field(repr=False)


@dataclass(frozen=True, slots=True)
class AutomaticIntent:
    binding: AutomaticBinding = field(repr=False)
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
class AutomaticAuthority:
    binding: AutomaticBinding = field(repr=False)
    owner: object = field(repr=False)
    connection: sqlite3.Connection = field(repr=False)
    project: str
    conversation: str
    intent: AutomaticIntent = field(repr=False)
    opted_in: bool
    stop: bool
    now: int


@dataclass(frozen=True, slots=True)
class AutomaticResult:
    status: str
    operational_authority: bool = False


def _time(value):
    return type(value) is int and 0 <= value <= _MAX_TIME


def _literal(text):
    """Fixed single-clause grammar; exact Unicode span or no candidate.

    The body excludes punctuation except one optional final period. Conjunction
    'and/și' is permitted for compound details, but not a second capture marker.
    No normalization, casefolded replacement, substring trimming or inference.
    """
    if (type(text) is not str or not 1 <= len(text) <= MAX_VALUE
            or len(text.encode('utf-8', 'strict')) > MAX_VALUE
            or _SECRET.search(text) or _SECRET_WORD.search(text)
            or _VETO.search(text) or any(unicodedata.category(c).startswith('C') for c in text)):
        return None
    for kind, weight, pattern in _MARKERS:
        marker = re.match(pattern, text, re.IGNORECASE)
        if marker is None:
            continue
        body = text[marker.end():]
        if not _BODY.fullmatch(body) or not any(c.isalpha() for c in body):
            return None
        if any(c == '_' or not (c.isalnum() or c in ' -.') for c in body):
            return None
        if any(re.search(r'\b(?:'+p+r')', body, re.IGNORECASE) for _, _, p in _MARKERS):
            return None
        # Long opaque alphanumerics may be an unlabelled credential; reject.
        if any(len(part) >= 24 and any(c.isdigit() for c in part)
               for part in re.findall(r'\w+', body)):
            return None
        return kind, weight
    return None


def _store(binding):
    if (type(binding) is not AutomaticBinding
            or type(binding.retained) is not appended.ReceiptResult
            or binding.retained.status != 'RECEIPT_READY'
            or binding.retained.operational_authority is not False
            or type(binding.retained.receipt) is not AppendReceipt
            or type(binding.receipt_binding) is not appended.ReceiptBinding
            or binding.retained.receipt.owner is not binding.receipt_binding.read
            or not _fixture_schema(binding.connection)):
        raise ValueError('HOLD')
    return appended._store(binding.receipt_binding)


def bind_fixture(receipt_binding, retained, connection):
    binding = AutomaticBinding(receipt_binding, retained, connection)
    _store(binding)
    return binding


def _check(binding, intent, observe):
    state = observe()
    conv = binding.retained.receipt.appended_conversation
    if (type(state) is not AutomaticAuthority or state.binding is not binding
            or state.owner is not binding.receipt_binding.read
            or state.connection is not binding.connection or state.intent is not intent
            or type(state.project) is not str or type(state.conversation) is not str
            or (state.project, state.conversation) != (conv.project_id, conv.id)
            or state.opted_in is not True or state.stop is not False
            or not _time(state.now) or not intent.issued_at <= state.now < intent.issued_at+LEASE_SECONDS):
        raise ValueError('HOLD')
    return _store(binding), state


def _source(binding, intent, observe):
    receipt = binding.retained.receipt
    times = []

    def observe_note():
        store, state = _check(binding, intent, observe)
        with store._transaction():
            summary = store._owned(state.project, state.conversation)
            store._scope(state.project)
            current = HistorySnapshot(summary, tuple(store._messages(state.project, state.conversation)))
        # Automatic capture is restricted to *newly* appended source: stricter
        # than explicit pins, which may examine older verified user notes.
        if current != receipt.after:
            raise ValueError('HOLD')
        _, fresh = _check(binding, intent, observe)
        if fresh.now < state.now:
            raise ValueError('HOLD')
        times.extend((state.now, fresh.now))
        return NoteAuthority(state.owner, state.project, state.conversation,
                             current, receipt, True, False, True)

    result = resolve_note_source(receipt, observe_note)
    if (result.status != 'SOURCE_READY' or result.operational_authority is not False
            or type(result.source) is not CurrentSource or len(times) != 4
            or times != sorted(times)):
        raise ValueError('HOLD')
    return result.source, times[-1]


def automatic_capture(binding, intent, observe):
    """One exact proposal; no candidate content returned to caller/UI.

    Existing pending writer enforces canonical record, revision, caps, TTL and
    accepted conflicts. Only a fixed status escapes. Attempted commit with
    mismatched/missing readback or STOP is UNCERTAIN; never automatically retry.
    """
    attempted = False
    try:
        if (type(intent) is not AutomaticIntent or intent.binding is not binding
                or intent.opted_in is not True or not _time(intent.issued_at)
                or intent.issued_at > _MAX_TIME-TTL_SECONDS or not intent._take()):
            return AutomaticResult('HOLD')
        _store(binding)
        source, now = _source(binding, intent, observe)
        literal = _literal(source.text)
        if literal is None:
            return AutomaticResult('NO_CANDIDATE')
        kind, weight = literal
        scope = 'project:'+source.project
        snapshot = SourceSnapshot(source.message, source.revision, scope, source.role, source.text)
        expiry = intent.issued_at + TTL_SECONDS
        result = capture(snapshot, source_message_id=source.message, revision=source.revision,
                         scope=scope, start=0, end=len(source.text), value=source.text,
                         kind=kind, importance=weight, mode='automatic', enabled=True,
                         stop=False, timestamp=intent.issued_at, expiry=expiry)
        if result.status != 'CANDIDATE_ONLY' or result.operational_authority is not False:
            return AutomaticResult('HOLD')
        expected = decode(result.canonical)

        def rows(at):
            listed = list_pending(binding.connection, scope=scope, now=at, enabled=True,
                                  stop=False, limit=MAX_PER_SCOPE)
            if (type(listed) is not PendingResult or listed.status != 'PENDING_DATA_UNTRUSTED'
                    or listed.operational_authority is not False):
                raise ValueError('HOLD')
            return listed.records

        before = rows(now)
        if any(r.source_message_id == source.message for r in before):
            return AutomaticResult('HOLD_REPLAY')
        fresh, latest = _source(binding, intent, observe)
        if fresh != source or latest < now:
            return AutomaticResult('HOLD')
        attempted = True
        outcome = put_pending(binding.connection, result.canonical, current=snapshot,
                              scope=scope, start=0, end=len(source.text),
                              timestamp=intent.issued_at, expiry=expiry, now=latest,
                              enabled=True, stop=False)
        fresh, after_time = _source(binding, intent, observe)
        if fresh != source or after_time < latest:
            return AutomaticResult('UNCERTAIN')
        after = rows(after_time)
        if type(outcome) is not PendingResult or outcome.operational_authority is not False:
            return AutomaticResult('UNCERTAIN')
        # Other proposals may naturally expire between observations; require
        # identical remaining entries and precisely one newly visible record.
        surviving = tuple(r for r in before if r.expiry > after_time)
        if outcome.status == 'STORED_PENDING' and expected in after and tuple(
                r for r in after if r != expected) == surviving:
            return AutomaticResult('STORED_PENDING')
        if outcome.status.startswith('HOLD_') and after == surviving:
            return AutomaticResult(outcome.status)
        return AutomaticResult('UNCERTAIN')
    except Exception:
        return AutomaticResult('UNCERTAIN' if attempted else 'HOLD')
