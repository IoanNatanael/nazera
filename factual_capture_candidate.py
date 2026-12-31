"""Detached literal capture; trusted caller supplies the current snapshot.
No extraction, persistence, authentication or operational authority.
Offsets are half-open Python Unicode code-point indices, not UTF-16.
"""
from dataclasses import dataclass
import re
from factual_record_codec import FactualRecord, encode, CodecError, _SECRET

MAX_SOURCE_BYTES = 16384

@dataclass(frozen=True, slots=True)
class SourceSnapshot:
    message_id: str
    revision: int
    scope: str
    role: str
    text: str

@dataclass(frozen=True, slots=True)
class CaptureResult:
    status: str
    canonical: bytes | None = None
    operational_authority: bool = False


def capture(current, *, source_message_id, revision, scope, start, end,
            value, kind, importance, mode, enabled, stop, timestamp, expiry=None):
    """Return canonical candidate or fixed HOLD, never input in diagnostics.

    Current snapshot and explicit operator mode are trusted fixture inputs,
    not authentication. A correction requires a new current revision.
    """
    if stop is not False:
        return CaptureResult('HOLD_STOP')
    if enabled is not True:
        return CaptureResult('HOLD_DISABLED')
    try:
        if type(current) is not SourceSnapshot or current.role != 'user' or type(current.role) is not str:
            return CaptureResult('HOLD_SOURCE')
        if (type(source_message_id) is not str or type(current.message_id) is not str
                or re.fullmatch('[0-9a-f]{32}', source_message_id) is None
                or current.message_id != source_message_id
                or type(revision) is not int or type(current.revision) is not int
                or not 1 <= revision <= 2**53-1 or current.revision != revision):
            return CaptureResult('HOLD_SOURCE')
        if (type(scope) is not str or type(current.scope) is not str
                or current.scope != scope or not (scope == 'personal' or
                re.fullmatch('project:[0-9a-f]{32}', scope))):
            return CaptureResult('HOLD_SCOPE')
        text = current.text
        if (type(text) is not str or not 1 <= len(text) <= MAX_SOURCE_BYTES
                or len(text.encode('utf-8', 'strict')) > MAX_SOURCE_BYTES):
            return CaptureResult('HOLD_LIMIT')
        # Reject marked/secret-like material anywhere in the source snapshot.
        if _SECRET.search(text):
            return CaptureResult('HOLD_SECRET')
        if (type(start) is not int or type(end) is not int
                or not 0 <= start < end <= len(text) or type(value) is not str
                or value != text[start:end]):
            return CaptureResult('HOLD_SPAN')
        if type(mode) is not str or type(kind) is not str or type(importance) is not int:
            return CaptureResult('HOLD_MODE')
        if mode == 'operator_pin' and kind == 'pin' and importance == 10:
            provenance = 'USER_REPORTED'
        elif mode == 'automatic' and kind != 'pin':
            provenance = 'INFERRED_CANDIDATE'
        else:
            return CaptureResult('HOLD_MODE')
        record = FactualRecord(source_message_id, revision, scope, kind, value,
                               provenance, importance, timestamp, expiry, 'active')
        return CaptureResult('CANDIDATE_ONLY', encode(record))
    except (CodecError, UnicodeError, AttributeError, TypeError, ValueError, OverflowError):
        return CaptureResult('HOLD_INVALID')
