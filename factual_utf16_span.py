"""Detached literal span conversion; no grapheme or authority claim."""
from dataclasses import dataclass

MAX_BYTES = 16384

@dataclass(frozen=True, slots=True)
class Span:
    start: int
    end: int
    literal: str

@dataclass(frozen=True, slots=True)
class Hold:
    status: str = 'HOLD'


def convert_span(source, start, end, fragment):
    """Convert half-open UTF-16 code-unit offsets, without normalization."""
    if (type(source) is not str or type(fragment) is not str
            or type(start) is not int or type(end) is not int
            or not 0 <= start < end
            or not 0 < len(source) <= MAX_BYTES
            or not 0 < len(fragment) <= MAX_BYTES):
        return Hold()
    try:
        raw = source.encode('utf-16-le', errors='strict')
        selected = fragment.encode('utf-16-le', errors='strict')
        if (len(raw) > MAX_BYTES or len(selected) > MAX_BYTES
                or len(source.encode('utf-8')) > MAX_BYTES
                or len(fragment.encode('utf-8')) > MAX_BYTES
                or end > len(raw) // 2):
            return Hold()
        prefix = raw[:2*start].decode('utf-16-le', errors='strict')
        literal = raw[2*start:2*end].decode('utf-16-le', errors='strict')
        if literal != fragment:
            return Hold()
        return Span(len(prefix), len(prefix) + len(literal), literal)
    except UnicodeError:
        return Hold()
