"""Detached factual record codec. No inference, verification or authority."""
from dataclasses import dataclass, asdict
import json
import re

MAX_RECORD = 4096
MAX_VALUE = 1024
KINDS = {'pin': (10,), 'requirement': (9,), 'decision': (8,),
         'preference': (6,), 'context': (4, 5)}
PROVENANCE = ('USER_REPORTED', 'INDEPENDENTLY_VERIFIED', 'INFERRED_CANDIDATE')
STATUSES = ('active', 'superseded', 'conflicted', 'deleted')
_SECRET = re.compile(r'(?i)(?:synthetic_known_secret|sensitive_fixture_sentinel|'
                     r'\b(?:password|passwd|secret|api[_ -]?key|token|credential)\s*[:=]|'
                     r'\bbearer\s+\S+|-----BEGIN [A-Z ]*PRIVATE KEY-----|'
                     r'\b(?:sk-|ghp_|github_pat_|AKIA)[A-Za-z0-9_-]{8,})')

class CodecError(ValueError):
    """Fixed safe diagnostic; never includes input."""

@dataclass(frozen=True, slots=True)
class FactualRecord:
    source_message_id: str
    revision: int
    scope: str
    kind: str
    value: str
    provenance: str
    importance: int
    timestamp: int
    expiry: int | None
    status: str

    @property
    def operational_authority(self):
        return False


def _need(condition):
    if not condition:
        raise CodecError('HOLD_INVALID_RECORD')


def _hex(value):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{32}', value) is not None


def _uint(value, minimum=0):
    return type(value) is int and minimum <= value <= 2**53 - 1


def _validate(r):
    _need(type(r) is FactualRecord)
    _need(_hex(r.source_message_id) and _uint(r.revision, 1))
    _need(type(r.scope) is str and (r.scope == 'personal' or
          (r.scope.startswith('project:') and _hex(r.scope[8:]))))
    _need(type(r.kind) is str and r.kind in KINDS and
          type(r.importance) is int and r.importance in KINDS[r.kind])
    _need(type(r.provenance) is str and r.provenance in PROVENANCE)
    # This codec has no independent evidence port. Never accept a verified claim.
    if r.provenance == 'INDEPENDENTLY_VERIFIED':
        raise CodecError('HOLD_VERIFICATION_UNAVAILABLE')
    _need(type(r.status) is str and r.status in STATUSES)
    _need(_uint(r.timestamp) and (r.expiry is None or
          (_uint(r.expiry) and r.expiry > r.timestamp)))
    _need(type(r.value) is str and len(r.value) <= MAX_VALUE)
    try:
        size = len(r.value.encode('utf-8', 'strict'))
    except UnicodeError:
        raise CodecError('HOLD_INVALID_RECORD') from None
    if _SECRET.search(r.value):
        raise CodecError('HOLD_SECRET')
    # Deleted records carry no literal content; this is not a deletion engine.
    _need((r.status == 'deleted' and r.value == '') or
          (r.status != 'deleted' and bool(r.value.strip()) and 1 <= size <= MAX_VALUE))
    _need(not any(ord(c) < 32 or ord(c) == 127 for c in r.value))


def encode(record):
    _validate(record)
    raw = json.dumps(asdict(record), ensure_ascii=False, sort_keys=True,
                     separators=(',', ':'), allow_nan=False).encode('utf-8')
    _need(len(raw) <= MAX_RECORD)
    return raw


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        _need(key not in result)
        result[key] = value
    return result


def _constant(_):
    raise CodecError('HOLD_INVALID_RECORD')


def decode(raw):
    _need(type(raw) is bytes and 1 <= len(raw) <= MAX_RECORD)
    try:
        obj = json.loads(raw.decode('utf-8', 'strict'), object_pairs_hook=_pairs,
                         parse_constant=_constant)
        _need(type(obj) is dict and set(obj) == set(FactualRecord.__dataclass_fields__))
        record = FactualRecord(**obj)
        _need(encode(record) == raw)
        return record
    except CodecError:
        raise
    except (ValueError, TypeError, RecursionError, OverflowError):
        raise CodecError('HOLD_INVALID_RECORD') from None
