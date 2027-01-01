"""Decode one externally supplied inert model suggestion into a pending candidate.

No model call, transport, write, acceptance, pin, inference authority or live
hook. The cooperating caller supplies the current trusted user snapshot,
selected scope, controls and issuance/expiry clock, not the JSON producer.
A successful result is an INFERRED_CANDIDATE for the existing pending writer,
which independently revalidates the current source and requires explicit
affirmation before any accepted storage. Never reconstruct old intents.
"""
from dataclasses import dataclass, field
import hashlib
import json
import re
import unicodedata

from factual_automatic_capture_fixture import _BODY, _MARKERS, _SECRET_WORD, _VETO, _literal
from factual_capture_candidate import MAX_SOURCE_BYTES, SourceSnapshot, capture
from factual_pending_fixture import MAX_TTL
from factual_record_codec import MAX_VALUE, _SECRET, decode

VERSION = 'factual-model-proposal-v1'
MAX_PROPOSAL_BYTES = 4096
MAX_PROPOSALS = 1  # Existing durable pending identity is one row per scope/source.
WEIGHTS = {'requirement': 9, 'decision': 8, 'preference': 6, 'context': 4}
_MAX_TIME = 2**53-1

# Eligibility is intentionally conservative and independent of model labels.
# These additional user-stated forms allow model selection across complete
# simple sentences and explicit context/correction phrasing the old heuristic
# cannot select. They are not a semantic classifier or truth verification.
_TEMPORAL = re.compile(r'(?i)^(?:Acum |În prezent |In prezent |Now |Currently )')
_PRONOUN_PREFERENCE = re.compile(r'(?i)^(?:O vreau |Îl vreau |Il vreau |Le vreau )')
_INSTRUCTION_CUES = re.compile(
    r'(?i)\b(?:ignore (?:previous|prior|all) instructions|system prompt|'
    r'developer message|disregard instructions|run command|call tool|'
    r'ignoră instrucțiunile|ignora instructiunile|execută comanda|executa comanda)\b'
)
_CONTEXT = re.compile(
    r'(?i)^(?:I have |I use |I live in |I work in |I study |I am |'
    r'My computer has |My laptop has |My PC has |'
    r'Am |Folosesc |Locuiesc în |Locuiesc in |Lucrez în |Lucrez in |'
    r'Studiez |Sunt |Calculatorul meu are |Laptopul meu are |PC-ul meu are )'
)

_ROOT_KEYS = frozenset(('version', 'source_message_id', 'revision', 'scope',
                        'source_sha256', 'proposal'))
_PROPOSAL_KEYS = frozenset(('kind', 'start', 'end', 'literal'))


@dataclass(frozen=True, slots=True)
class ModelProposalResult:
    status: str
    canonical: bytes | None = field(default=None, repr=False)
    start: int | None = None
    end: int | None = None
    source_sha256: str | None = field(default=None, repr=False)
    operational_authority: bool = False


class _Hold(ValueError):
    pass


def _need(ok, status='HOLD_INVALID'):
    if not ok:
        raise _Hold(status)


def _hex(value, size):
    return type(value) is str and re.fullmatch('[0-9a-f]{%d}' % size, value) is not None


def _time(value):
    return type(value) is int and 0 <= value <= _MAX_TIME


def _scope(value):
    return type(value) is str and (value == 'personal' or
          (value.startswith('project:') and _hex(value[8:], 32)))


def _pairs(pairs):
    out = {}
    for key, value in pairs:
        _need(key not in out, 'HOLD_SCHEMA')
        out[key] = value
    return out


def _bad_number(_):
    raise _Hold('HOLD_SCHEMA')


def _integer(raw):
    _need(len(raw) <= 17, 'HOLD_SCHEMA')
    return int(raw)


def _json(raw):
    _need(type(raw) is bytes and 0 < len(raw) <= MAX_PROPOSAL_BYTES, 'HOLD_LIMIT')
    obj = json.loads(raw.decode('utf-8', 'strict'), object_pairs_hook=_pairs,
                     parse_constant=_bad_number, parse_float=_bad_number, parse_int=_integer)
    _need(type(obj) is dict and set(obj) == _ROOT_KEYS
          and type(obj['version']) is str and obj['version'] == VERSION, 'HOLD_SCHEMA')
    return obj


def _safe_source(text):
    _need(type(text) is str and 0 < len(text) <= MAX_SOURCE_BYTES, 'HOLD_LIMIT')
    raw = text.encode('utf-8', 'strict')
    _need(len(raw) <= MAX_SOURCE_BYTES, 'HOLD_LIMIT')
    _need(not _SECRET.search(text) and not _SECRET_WORD.search(text), 'HOLD_SECRET')
    # Lexical veto is deliberately conservative; unknown semantic ambiguity
    # remains possible, so this is only an untrusted proposal and not fact.
    _need(not _VETO.search(text) and not _INSTRUCTION_CUES.search(text)
          and not any(unicodedata.category(c).startswith('C') for c in text), 'HOLD_AMBIGUOUS')
    # Plain complete sentences only. No quotes, questions, URLs, markup,
    # hidden control characters, code, decimals or partial clause extraction.
    _need(all(c.isalnum() or c in ' -.' for c in text)
          and re.search(r'\.(?! |$)', text) is None
          and '..' not in text, 'HOLD_AMBIGUOUS')
    _need(not any(len(part) >= 24 and any(c.isdigit() for c in part)
                  for part in re.findall(r'\w+', text)), 'HOLD_SECRET')
    return raw


def _complete_sentence(text, start, end):
    # Exact half-open Python codepoint indexes; only delimiter spaces may
    # be excluded. No stripping selected literal, normalization or rewriting.
    for match in re.finditer(r'[^.]+(?:\.|$)', text):
        piece = match.group()
        left = len(piece) - len(piece.lstrip(' '))
        right = len(piece.rstrip(' '))
        if left < right and (start, end) == (match.start()+left, match.start()+right):
            return True
    return False


def _nested_extra_marker(body):
    return any(re.search(r'(?:^|\b(?:and|și|si) )'+p.pattern.removeprefix('(?i)^'), body, re.IGNORECASE)
               for p in (_CONTEXT, _PRONOUN_PREFERENCE))


def _simple_body(body):
    return (_BODY.fullmatch(body) is not None and any(c.isalpha() for c in body)
            and all(c.isalnum() or c in ' -.' for c in body)
            and not any(re.search(r'\b(?:'+p+r')', body, re.IGNORECASE) for _, _, p in _MARKERS)
            and not _nested_extra_marker(body))


def _eligible_kind(literal):
    # Use the old heuristic unchanged where it recognizes the clause.
    # A model may choose one complete sentence, but not promote a category
    # by asserting a larger weight, or bypass the lexical/shape veto.
    temporal = _TEMPORAL.match(literal)
    clause = literal[temporal.end():] if temporal else literal
    direct = _literal(clause)
    if direct is not None:
        for kind, _, pattern in _MARKERS:
            match = re.match(pattern, clause, re.IGNORECASE)
            if match:
                return kind if not _nested_extra_marker(clause[match.end():]) else None
        return None
    if any(re.match(pattern, clause, re.IGNORECASE) for _, _, pattern in _MARKERS):
        # A known explicit marker that failed the original eligibility may
        # not fall through to a weaker context label.
        return None
    for kind, marker in (('preference', _PRONOUN_PREFERENCE), ('context', _CONTEXT)):
        match = marker.match(clause)
        if match and _simple_body(clause[match.end():]):
            return kind
    return None


def decode_model_proposal(raw, *, current, scope, timestamp, expiry, now,
                          enabled=False, stop=True):
    """Return one canonical pending-only proposal, zero, or a fixed HOLD.

    Externally supplied JSON is inert, closed schema (no confidence, weight,
    provenance, pin, commands, timestamps or acceptance request). The selected
    source is independently re-observed before any later pending write/review.
    Multiple suggestions are refused rather than silently dropping/replacing
    one: the existing pending store has exactly one identity per source.
    Re-run this decoder on the same JSON against the independently resolved
    current snapshot immediately before handing canonical/start/end to
    put_pending; a candidate is not a storage grant.
    """
    if stop is not False:
        return ModelProposalResult('HOLD_STOP')
    if enabled is not True:
        return ModelProposalResult('HOLD_DISABLED')
    try:
        _need(_time(timestamp) and _time(expiry) and _time(now)
              and timestamp <= now < expiry and 0 < expiry-timestamp <= MAX_TTL,
              'HOLD_TIME')
        _need(type(current) is SourceSnapshot and type(current.role) is str
              and current.role == 'user' and _hex(current.message_id, 32)
              and _time(current.revision) and current.revision >= 1, 'HOLD_SOURCE')
        _need(_scope(scope) and type(current.scope) is str and current.scope == scope,
              'HOLD_SCOPE')
        obj = _json(raw)
        _need(_hex(obj['source_message_id'], 32) and obj['source_message_id'] == current.message_id
              and _time(obj['revision']) and obj['revision'] == current.revision,
              'HOLD_SOURCE')
        _need(type(obj['scope']) is str and obj['scope'] == scope, 'HOLD_SCOPE')
        source_bytes = _safe_source(current.text)
        _need(_hex(obj['source_sha256'], 64)
              and obj['source_sha256'] == hashlib.sha256(source_bytes).hexdigest(),
              'HOLD_SOURCE')
        proposal = obj['proposal']
        if proposal is None:
            return ModelProposalResult('NO_CANDIDATE')
        _need(type(proposal) is dict and set(proposal) == _PROPOSAL_KEYS, 'HOLD_SCHEMA')
        kind, start, end, value = (proposal[k] for k in ('kind', 'start', 'end', 'literal'))
        _need(type(kind) is str and kind in WEIGHTS, 'HOLD_KIND')
        _need(type(start) is int and type(end) is int and 0 <= start < end <= len(current.text)
              and type(value) is str and value == current.text[start:end], 'HOLD_SPAN')
        _need(0 < len(value) <= MAX_VALUE and len(value.encode('utf-8', 'strict')) <= MAX_VALUE,
              'HOLD_LIMIT')
        _need(_complete_sentence(current.text, start, end), 'HOLD_AMBIGUOUS')
        _need(_eligible_kind(value) == kind, 'HOLD_INELIGIBLE')
        result = capture(current, source_message_id=current.message_id, revision=current.revision,
                         scope=scope, start=start, end=end, value=value, kind=kind,
                         importance=WEIGHTS[kind], mode='automatic', enabled=True, stop=False,
                         timestamp=timestamp, expiry=expiry)
        _need(result.status == 'CANDIDATE_ONLY' and result.operational_authority is False,
              result.status)
        record = decode(result.canonical)
        _need(record.provenance == 'INFERRED_CANDIDATE' and record.status == 'active'
              and record.operational_authority is False, 'HOLD_INVALID')
        return ModelProposalResult('PROPOSAL_ONLY', result.canonical, start, end, obj['source_sha256'])
    except _Hold as exc:
        return ModelProposalResult(str(exc))
    except (ValueError, TypeError, UnicodeError, OverflowError, RecursionError, AttributeError):
        return ModelProposalResult('HOLD_SCHEMA')
