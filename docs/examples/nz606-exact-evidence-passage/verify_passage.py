"""Offline literal passage integrity; a caller pin is not authority or consent.

No source authenticity, factual support, live release or STOP claim.
"""
from dataclasses import dataclass
from enum import StrEnum
from hashlib import sha256
import re

MAX_SOURCE = 65536
MAX_QUOTE = 4096


class Verdict(StrEnum):
    MATCH_LITERAL_BYTES = "MATCH_LITERAL_BYTES"
    HOLD = "HOLD"


class Reason(StrEnum):
    NONE = "NONE"
    TYPE = "TYPE"
    STAMP = "STAMP"
    IDENTITY = "IDENTITY"
    SIZE = "SIZE"
    DIGEST = "DIGEST"
    UTF8 = "UTF8"
    RANGE = "RANGE"
    LITERAL = "LITERAL"


@dataclass(frozen=True, slots=True)
class SourceStamp:
    project_id: str
    source_id: str
    sha256_hex: str
    byte_count: int


@dataclass(frozen=True, slots=True)
class PassageResult:
    verdict: Verdict
    reason: Reason
    source_authenticity: str = "NOT_VERIFIED"
    factual_support: str = "NOT_VERIFIED"
    operational_authority: bool = False


def _hex(value: object, length: int) -> bool:
    return (type(value) is str and len(value) == length
            and re.fullmatch(r"[0-9a-f]+", value) is not None)


def _hold(reason: Reason) -> PassageResult:
    return PassageResult(Verdict.HOLD, reason)


def verify_passage(stamp: SourceStamp, observed_project_id: str,
                   observed_source_id: str, raw: bytes, quote: bytes,
                   start: int, end: int) -> PassageResult:
    """Verify one exact half-open byte range against a caller-supplied pin."""
    if (type(stamp) is not SourceStamp or type(raw) is not bytes
            or type(quote) is not bytes or type(start) is not int
            or type(end) is not int):
        return _hold(Reason.TYPE)
    if (not _hex(stamp.project_id, 32) or not _hex(stamp.source_id, 32)
            or not _hex(stamp.sha256_hex, 64)
            or type(stamp.byte_count) is not int
            or not 1 <= stamp.byte_count <= MAX_SOURCE):
        return _hold(Reason.STAMP)
    if (not _hex(observed_project_id, 32)
            or not _hex(observed_source_id, 32)
            or observed_project_id != stamp.project_id
            or observed_source_id != stamp.source_id):
        return _hold(Reason.IDENTITY)
    if (not 1 <= len(raw) <= MAX_SOURCE
            or not 1 <= len(quote) <= MAX_QUOTE
            or len(raw) != stamp.byte_count):
        return _hold(Reason.SIZE)
    if sha256(raw).hexdigest() != stamp.sha256_hex:
        return _hold(Reason.DIGEST)
    try:
        raw.decode("utf-8", errors="strict")
        quote.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        return _hold(Reason.UTF8)
    if not 0 <= start < end <= len(raw) or end - start != len(quote):
        return _hold(Reason.RANGE)
    # A boundary inside a UTF-8 code point begins with a continuation byte.
    if ((raw[start] & 0xC0) == 0x80
            or (end < len(raw) and (raw[end] & 0xC0) == 0x80)):
        return _hold(Reason.RANGE)
    if raw[start:end] != quote:
        return _hold(Reason.LITERAL)
    return PassageResult(Verdict.MATCH_LITERAL_BYTES, Reason.NONE)
