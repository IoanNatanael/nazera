"""Detached, fixed-example Decisions API protocol exercise. No transport exists."""
from dataclasses import dataclass, field
from enum import Enum
from fractions import Fraction
from hashlib import sha256
import json
import re


class Example(Enum):
    SOFTWARE = "Write a small offline CSV validator with unit tests."
    ENGINEERING = "Calculate standard atmosphere density at three assumed altitudes."
    RESEARCH = "Organize two public article metadata records into a bibliography."
    UNSUPPORTED = "Choose a favorite color."
    AMBIGUOUS = "Build a calculator and survey papers, with no primary deliverable."


class Category(Enum):
    SOFTWARE = "SOFTWARE"
    ENGINEERING = "ENGINEERING"
    RESEARCH = "RESEARCH"


class Difficulty(Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


@dataclass(frozen=True, slots=True)
class FixtureApproval:
    """Independent synthetic fixture pins, not an execution or export grant."""
    scope: str
    example: Example
    request_sha256: str
    response: bytes = field(repr=False)
    response_sha256: str
    input_upper: int


@dataclass(frozen=True, slots=True)
class Recommendation:
    category: Category
    difficulty: Difficulty
    fixture_input_tokens: int
    status: str = field(default="SYNTHETIC_RECOMMENDATION", init=False)
    synthetic: bool = field(default=True, init=False)
    operational_authority: bool = field(default=False, init=False)
    actual_eligibility: str = field(default="UNKNOWN", init=False)
    actual_usage: str = field(default="UNKNOWN", init=False)


@dataclass(frozen=True, slots=True)
class Hold:
    reason: str
    status: str = field(default="HOLD", init=False)
    synthetic: bool = field(default=True, init=False)
    operational_authority: bool = field(default=False, init=False)
    actual_eligibility: str = field(default="UNKNOWN", init=False)
    actual_usage: str = field(default="UNKNOWN", init=False)


SCOPE = "DECISION2_FIXED_SYNTHETIC_V1"
MAX_REQUEST_BYTES = 2048
MAX_RESPONSE_BYTES = 4096
MAX_INPUT_TOKENS = 4096
_OPTIONS = (
    ("SOFTWARE", "Software implementation or testing is the primary deliverable."),
    ("ENGINEERING", "An engineering calculation or design is the primary deliverable."),
    ("RESEARCH", "A literature or evidence synthesis is the primary deliverable."),
    ("OTHER", "No single supported primary deliverable."),
)
_LEVELS = (
    "One bounded routine task with clear inputs.",
    "Several related steps and explicit verification.",
    "Multiple uncertain dependencies or specialized validation.",
)
# Exact rational comparisons, not provider-calibrated thresholds.
_SUM_TOL = Fraction(1, 100)
_CONF_TOL = Fraction(1, 100)
_SCORE_TOL = Fraction(2, 100)
_SCOPE_MIN = Fraction(90, 100)
_CATEGORY_MIN = Fraction(85, 100)
_DIFFICULTY_MIN = Fraction(70, 100)
_MARGIN_MIN = Fraction(15, 100)


def build_request(example=None, *, fixture_enabled=False):
    """Return canonical REST body bytes only for built-in examples; otherwise None."""
    if fixture_enabled is not True or type(example) is not Example:
        return None
    body = {
        "model": "gemini-decision-2",
        "input": example.value,
        "questions": {
            "scope": {
                "type": "noul",
                "instructions": "Does this example have exactly one supported primary goal?",
                "criteria": {
                    "true_description": "One primary software, engineering or research deliverable.",
                    "false_description": "Unsupported, unclear or competing primary goals.",
                },
            },
            "category": {
                "type": "choice",
                "instructions": "Which broad category describes the primary deliverable?",
                "criteria": dict(_OPTIONS),
            },
            "difficulty": {
                "type": "score",
                "instructions": "Rate the likely complexity of the described task.",
                "criteria": list(_LEVELS),
            },
        },
    }
    raw = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                     allow_nan=False).encode("utf-8")
    return raw if len(raw) <= MAX_REQUEST_BYTES else None


class _Invalid(ValueError):
    pass


def _require(ok):
    if not ok:
        raise _Invalid()


def _fields(value, *keys):
    _require(type(value) is dict and set(value) == set(keys))


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        _require(key not in result)
        result[key] = value
    return result


def _integer(raw):
    _require(len(raw) <= 10)
    return int(raw)


def _fraction(raw):
    # Bound exact numeric work, including scientific notation. No float rounding
    # or underflow can convert an out-of-range number into a valid probability.
    _require(len(raw) <= 32)
    parts = re.split("[eE]", raw)
    _require(len(parts) == 1 or abs(int(parts[1])) <= 18)
    return Fraction(raw)


def _constant(_raw):
    raise _Invalid()


def _json(raw):
    _require(type(raw) is bytes and 0 < len(raw) <= MAX_RESPONSE_BYTES)
    # Pre-parse nesting guard, ignoring bracket characters inside JSON strings.
    depth = 0
    quoted = escaped = False
    for char in raw:
        if quoted:
            if escaped:
                escaped = False
            elif char == 92:
                escaped = True
            elif char == 34:
                quoted = False
        elif char == 34:
            quoted = True
        elif char in (91, 123):
            depth += 1
            _require(depth <= 8)
        elif char in (93, 125):
            depth -= 1
            _require(depth >= 0)
    _require(depth == 0 and not quoted)
    return json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=_pairs,
                      parse_int=_integer, parse_float=_fraction, parse_constant=_constant)


def _number(value, upper=1):
    _require(type(value) in (int, Fraction) and 0 <= value <= upper)
    return Fraction(value)


def _distribution(value, keys):
    _fields(value, *keys)
    probs = {key: _number(value[key]) for key in keys}
    _require(abs(sum(probs.values()) - 1) <= _SUM_TOL)
    # ASCII option IDs use the API's UTF-8 lexical order.
    ranked = sorted(probs, key=lambda key: (-probs[key], key.encode("utf-8")))
    return probs, ranked[0], probs[ranked[0]] - probs[ranked[1]]


def _usage(value, upper):
    _fields(value, "total_input_tokens", "input_tokens_by_modality",
            "total_output_tokens", "total_tokens")
    tokens = value["total_input_tokens"]
    _require(type(tokens) is int and 0 < tokens <= upper)
    _require(type(value["total_output_tokens"]) is int and value["total_output_tokens"] == 0)
    _require(type(value["total_tokens"]) is int and value["total_tokens"] == tokens)
    modalities = value["input_tokens_by_modality"]
    _require(type(modalities) is list and len(modalities) == 1)
    item = modalities[0]
    _fields(item, "modality", "tokens")
    _require(item["modality"] == "text" and type(item["tokens"]) is int
             and item["tokens"] == tokens)
    return tokens


def _parse(raw, upper):
    root = _json(raw)
    _fields(root, "answers", "usage")
    answers = root["answers"]
    _fields(answers, "scope", "category", "difficulty")
    scope = answers["scope"]
    _fields(scope, "type", "noul", "confidence")
    _require(scope["type"] == "noul")
    yes = _number(scope["noul"])
    scope_conf = _number(scope["confidence"])
    _require(abs(scope_conf - max(yes, 1 - yes)) <= _CONF_TOL)

    choice = answers["category"]
    _fields(choice, "type", "choice", "probabilities", "confidence")
    _require(choice["type"] == "choice")
    probs, top, margin = _distribution(choice["probabilities"], tuple(k for k, _ in _OPTIONS))
    confidence = _number(choice["confidence"])
    _require(choice["choice"] == top and abs(confidence - probs[top]) <= _CONF_TOL)

    score = answers["difficulty"]
    _fields(score, "type", "score", "legend", "probabilities", "confidence")
    _require(score["type"] == "score")
    levels = tuple(str(i) for i in range(len(_LEVELS)))
    expected_legend = dict(zip(levels, _LEVELS))
    _require(type(score["legend"]) is dict and score["legend"] == expected_legend)
    score_probs, level, level_margin = _distribution(score["probabilities"], levels)
    expected_score = sum(int(key) * p for key, p in score_probs.items())
    _require(abs(_number(score["score"], 2) - expected_score) <= _SCORE_TOL)
    # Decision 2 score confidence is spread-aware; no public formula to recompute.
    score_conf = _number(score["confidence"])
    tokens = _usage(root["usage"], upper)
    return (yes, scope_conf, top, probs[top], confidence, margin, level,
            score_probs[level], score_conf, level_margin, tokens)


def _digest(pin):
    return type(pin) is str and re.fullmatch("[0-9a-f]{64}", pin) is not None


def advise(example=None, approval=None, *, fixture_enabled=False):
    """Validate one independently pinned synthetic response; no live enable path."""
    if fixture_enabled is not True:
        return Hold("DISABLED")
    if type(example) is not Example or type(approval) is not FixtureApproval:
        return Hold("FIXTURE_REQUIRED")
    try:
        _require(type(approval.scope) is str and approval.scope == SCOPE
                 and approval.example is example)
        _require(type(approval.input_upper) is int and 0 < approval.input_upper <= MAX_INPUT_TOKENS)
        _require(_digest(approval.request_sha256) and _digest(approval.response_sha256))
        _require(type(approval.response) is bytes and 0 < len(approval.response) <= MAX_RESPONSE_BYTES)
        request = build_request(example, fixture_enabled=True)
        _require(request is not None and sha256(request).hexdigest() == approval.request_sha256)
        _require(sha256(approval.response).hexdigest() == approval.response_sha256)
        yes, sc, top, p, conf, margin, level, lp, lc, lm, tokens = _parse(
            approval.response, approval.input_upper)
    except (ValueError, TypeError, RecursionError, OverflowError, ArithmeticError):
        return Hold("INVALID_FIXTURE")
    if example in (Example.UNSUPPORTED, Example.AMBIGUOUS) or top == "OTHER" or yes < _SCOPE_MIN:
        return Hold("OUT_OF_SCOPE")
    if (sc < _SCOPE_MIN or min(p, conf) < _CATEGORY_MIN or margin < _MARGIN_MIN
            or min(lp, lc) < _DIFFICULTY_MIN or lm < _MARGIN_MIN):
        return Hold("AMBIGUOUS")
    if example.name != top:
        return Hold("CATEGORY_MISMATCH")
    return Recommendation(Category(top), tuple(Difficulty)[int(level)], tokens)
