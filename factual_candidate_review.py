"""Pure factual candidate review; no database, clock, model or authority.

The caller, not the extractor, owns the *current* source, selected scope,
existing record (or an observed absence), controls, time and user affirmation.
The affirmation is a trusted fixture input from an explicit operator review,
not an authentication token, a model-produced object or an external proof.
"""
from dataclasses import dataclass, replace
import hashlib

from factual_capture_candidate import SourceSnapshot, capture
from factual_record_codec import FactualRecord, CodecError, decode, encode

_MAX_TIME = 2**53 - 1


@dataclass(frozen=True, slots=True)
class LiteralApproval:
    """Affirmation that this literal is a USER_REPORTED fact of this kind.

    The canonical candidate digest binds ID, revision, scope, value, kind,
    weight, timestamps and status. The source digest and span additionally
    bind the complete source text and exact selected occurrence. All fields
    must come from the trusted review path, never from a model proposal alone.
    """

    candidate_sha256: str
    source_sha256: str
    start: int
    end: int
    approved_at: int
    valid_until: int


@dataclass(frozen=True, slots=True)
class ReviewResult:
    status: str
    canonical: bytes | None = None

    @property
    def operational_authority(self):
        return False


def _time(value):
    return type(value) is int and 0 <= value <= _MAX_TIME


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def review(candidate, *, current, scope, start, end, stored, approval,
           now, enabled, stop):
    """Review one automatic candidate against trusted current observations.

    Returns canonical USER_REPORTED data only after explicit, fresh, exact
    affirmation. A matching existing record returns status only. The caller
    must obtain source/store/approval atomically or revalidate before a later
    write; this detached helper neither writes nor grants permission to do so.

    Exact source membership proves that text was present, not that it was
    affirmed as fact (e.g. quotes, negation, hypothetical statements). Neither
    confidence nor independent external proof can establish USER_REPORTED.
    The existing codec expressly rejects INDEPENDENTLY_VERIFIED records.
    """
    if stop is not False:
        return ReviewResult('HOLD_STOP')
    if enabled is not True:
        return ReviewResult('HOLD_DISABLED')
    if not _time(now):
        return ReviewResult('HOLD_INVALID')
    try:
        record = decode(candidate)
        if record.status != 'active' or record.provenance != 'INFERRED_CANDIDATE':
            return ReviewResult('HOLD_CANDIDATE')
        if record.kind == 'pin':
            return ReviewResult('HOLD_CANDIDATE')
        if type(scope) is not str or record.scope != scope:
            return ReviewResult('HOLD_SCOPE')
        if (type(current) is not SourceSnapshot or type(current.role) is not str
                or current.role != 'user'):
            return ReviewResult('HOLD_SOURCE')
        # Reproduce the actual capture contract, including source limits,
        # exact code-point span and policy weights from the existing codec.
        captured = capture(
            current, source_message_id=record.source_message_id,
            revision=record.revision, scope=scope, start=start, end=end,
            value=record.value, kind=record.kind, importance=record.importance,
            mode='automatic', enabled=True, stop=False,
            timestamp=record.timestamp, expiry=record.expiry,
        )
        if captured.status != 'CANDIDATE_ONLY':
            return ReviewResult(captured.status)
        if captured.canonical != candidate:
            return ReviewResult('HOLD_CANDIDATE')
        if record.timestamp > now or (record.expiry is not None and record.expiry <= now):
            return ReviewResult('HOLD_TIME')

        promoted = replace(record, provenance='USER_REPORTED')
        raw = encode(promoted)
        if stored is not None:
            # Required trusted caller observation: never infer absence from a
            # read failure or filtered query. Reject ambiguity rather than
            # replace a tombstone, competing same revision or stale record.
            encode(stored)
            if (stored.scope != scope
                    or stored.source_message_id != record.source_message_id):
                return ReviewResult('HOLD_STORE_SCOPE')
            if (stored.status != 'active' or stored.provenance != 'USER_REPORTED'
                    or stored.timestamp > now
                    or (stored.expiry is not None and stored.expiry <= now)):
                return ReviewResult('HOLD_STORE_STATE')
            if stored == promoted:
                return ReviewResult('ALREADY_RECORDED')
            if stored.revision >= record.revision or stored.timestamp > record.timestamp:
                return ReviewResult('HOLD_STORE_CONFLICT')

        if approval is None:
            return ReviewResult('HOLD_AFFIRMATION_REQUIRED')
        if (type(approval) is not LiteralApproval
                or type(approval.candidate_sha256) is not str
                or type(approval.source_sha256) is not str
                or type(approval.start) is not int or type(approval.end) is not int
                or not _time(approval.approved_at) or not _time(approval.valid_until)
                or not record.timestamp <= approval.approved_at <= now < approval.valid_until):
            return ReviewResult('HOLD_APPROVAL')
        if (approval.candidate_sha256 != _sha(candidate)
                or approval.source_sha256 != _sha(current.text.encode('utf-8'))
                or (approval.start, approval.end) != (start, end)):
            return ReviewResult('HOLD_APPROVAL')
        return ReviewResult('REVIEWED_USER_REPORTED', raw)
    except (CodecError, ValueError, UnicodeError, TypeError, AttributeError,
            OverflowError, RecursionError):
        return ReviewResult('HOLD_INVALID')
