"""Detached factual ranking. Results are untrusted data, never authority."""
from dataclasses import dataclass
import math
import re
import unicodedata
from factual_record_codec import FactualRecord, encode, CodecError

MAX_ROWS = 512
MAX_HITS = 5
MAX_BYTES = 2048
MAX_DIM = 256

@dataclass(frozen=True, slots=True)
class Candidate:
    record: FactualRecord
    vector: tuple | None = None

@dataclass(frozen=True, slots=True)
class RetrievalResult:
    status: str
    records: tuple = ()
    @property
    def operational_authority(self):
        return False


def _need(ok):
    if not ok:
        raise ValueError('HOLD_INVALID')


def _tokens(text):
    return set(re.findall(r'[^\W_]+', unicodedata.normalize('NFC', text.casefold())))


def _vector(v):
    _need(type(v) is tuple and 1 <= len(v) <= MAX_DIM)
    _need(all(type(x) in (int, float) and abs(x) <= 1e100 and math.isfinite(x) for x in v))
    norm = math.hypot(*v)
    _need(norm > 0)
    return tuple(x / norm for x in v)


def retrieve(candidates, *, scope, now, enabled, stop, query, query_vector=None):
    """Require lexical overlap; cosine only reranks relevant eligible rows.

    Byte budget includes the complete canonical encoded records, not just values.
    Caller owns the immutable snapshot and supplies current controls/time.
    """
    if stop is not False:
        return RetrievalResult('HOLD_STOP')
    if enabled is not True:
        return RetrievalResult('HOLD_DISABLED')
    try:
        _need(type(scope) is str and (scope == 'personal' or re.fullmatch(r'project:[0-9a-f]{32}', scope)))
        _need(type(now) is int and 0 <= now <= 2**53-1)
        _need(type(query) is str and 0 < len(query) <= MAX_BYTES and len(query.encode('utf-8')) <= MAX_BYTES)
        tokens = _tokens(query)
        _need(bool(tokens))
        _need(type(candidates) is tuple and len(candidates) <= MAX_ROWS)
        q = None if query_vector is None else _vector(query_vector)
        ranked = []
        seen = set()
        for candidate in candidates:
            _need(type(candidate) is Candidate and type(candidate.record) is FactualRecord)
            r = candidate.record
            if r.scope != scope:
                continue
            raw = encode(r)
            key = (r.source_message_id, r.revision)
            # A scoped snapshot must contain exactly one current row per source,
            # including tombstones. Never rank contradictory revisions.
            _need(r.source_message_id not in seen)
            seen.add(r.source_message_id)
            if (r.status != 'active' or r.provenance != 'USER_REPORTED' or r.timestamp > now
                    or (r.expiry is not None and r.expiry <= now)):
                continue
            overlap = len(tokens & _tokens(r.value))
            if not overlap:
                continue
            cosine = 0.0
            if candidate.vector is not None:
                v = _vector(candidate.vector)
                if q is not None:
                    _need(len(v) == len(q))
                    cosine = max(-1.0, min(1.0, math.fsum(a*b for a,b in zip(q,v))))
            freshness = 1 / (1 + (now-r.timestamp)/86400)
            score = 4*overlap/len(tokens) + cosine + r.importance/10 + freshness
            ranked.append((-score, key, raw, r))
        ranked.sort(key=lambda item: (item[0], item[1]))
        hits = []
        used = 0
        for _, _, raw, r in ranked:
            if len(hits) == MAX_HITS:
                break
            if used + len(raw) <= MAX_BYTES:
                hits.append(r)
                used += len(raw)
        return RetrievalResult('DATA_UNTRUSTED', tuple(hits))
    except (ValueError, TypeError, OverflowError, UnicodeError, CodecError):
        return RetrievalResult('HOLD_INVALID')
