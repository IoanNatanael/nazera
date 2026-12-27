"""Offline Decision 2 advisory. Only literal catalog entries cross the boundary."""

from dataclasses import dataclass
from math import isclose


_SAMPLES = {
    "synthetic": ("Add 2 and 3.", "Explain how to add two fractions."),
    "public": ("What is a prime number?",),
}
_OPTIONS = ("calculate", "explain", "other")
_LEVELS = ("Routine", "Multi-step", "Advanced")
_IDS = ("0", "1", "2")


@dataclass(frozen=True)
class Advice:
    status: str
    intent: str | None = None
    difficulty: float | None = None


@dataclass(slots=True)
class MemoryTransport:
    """Single canned reply. No callback, serialization or external I/O."""

    response: object
    request: dict | None = None

    def exchange(self, request):
        if self.request is not None:
            raise ValueError
        self.request = request
        return self.response


def _request(text):
    return {
        "model": "gemini-decision-2",
        "input": text,
        "questions": {
            "intent": {
                "type": "choice",
                "instructions": "Classify the primary intent.",
                "criteria": {
                    "calculate": "Compute a result.",
                    "explain": "Explain a concept or method.",
                    "other": "Neither or unclear.",
                },
            },
            "difficulty": {
                "type": "score",
                "instructions": "Rate the task difficulty.",
                "criteria": list(_LEVELS),
            },
        },
    }


def _fields(value, keys):
    if (type(value) is not dict or len(value) != len(keys)
            or any(type(k) is not str or len(k) > 32 or k not in keys for k in value)):
        raise ValueError
    return value


def _string(value, allowed):
    if type(value) is not str or len(value) > 80 or value not in allowed:
        raise ValueError
    return value


def _number(value, upper=1):
    if type(value) not in (int, float) or not 0 <= value <= upper:
        raise ValueError
    return value


def _same(actual, expected):
    if not isclose(actual, expected, rel_tol=0, abs_tol=1e-9):
        raise ValueError


def _distribution(answer, ids):
    values = _fields(answer["probabilities"], ids)
    probs = [_number(values[key]) for key in ids]
    _same(sum(probs), 1)
    return probs, _number(answer["confidence"])


def _usage(value):
    usage = _fields(value, ("total_input_tokens", "input_tokens_by_modality",
                            "total_output_tokens", "total_tokens"))
    count = usage["total_input_tokens"]
    rows = usage["input_tokens_by_modality"]
    if type(rows) is not list or len(rows) != 1:
        raise ValueError
    row = _fields(rows[0], ("modality", "tokens"))
    _string(row["modality"], ("text",))
    output = usage["total_output_tokens"]
    if (any(type(n) is not int for n in (count, row["tokens"], output, usage["total_tokens"]))
            or not 1 <= count <= 4096 or output != 0
            or count != row["tokens"] or count != usage["total_tokens"]):
        raise ValueError


def _parse(reply):
    _fields(reply, ("answers", "usage"))
    _usage(reply["usage"])
    answers = _fields(reply["answers"], ("intent", "difficulty"))
    intent = _fields(answers["intent"], ("type", "choice", "probabilities", "confidence"))
    _string(intent["type"], ("choice",))
    winner = _string(intent["choice"], _OPTIONS)
    votes, confidence = _distribution(intent, _OPTIONS)
    if winner != _OPTIONS[votes.index(max(votes))]:  # IDs in UTF-8 sort order
        raise ValueError
    _same(confidence, max(votes))

    level = _fields(answers["difficulty"], ("type", "score", "legend",
                                            "probabilities", "confidence"))
    _string(level["type"], ("score",))
    legend = _fields(level["legend"], _IDS)
    for key, label in zip(_IDS, _LEVELS):
        _string(legend[key], (label,))
    weights, certainty = _distribution(level, _IDS)
    score = _number(level["score"], 2)
    _same(score, sum(i * p for i, p in enumerate(weights)))

    if (winner == "other" or min(confidence, certainty) < 0.7
            or max(weights) < 0.7 or votes.count(max(votes)) != 1):
        return Advice("abstain")
    return Advice("advisory", winner, float(score))


def advise(source, text, *, enabled=False, transport=None):
    if enabled is not True:
        return Advice("disabled")
    if type(transport) is not MemoryTransport:
        return Advice("no_transport")
    try:
        _string(source, _SAMPLES)
        _string(text, _SAMPLES[source])
    except ValueError:
        return Advice("unsupported")
    try:
        return _parse(transport.exchange(_request(text)))
    except (ValueError, AttributeError):
        return Advice("invalid")
