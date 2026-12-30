"""Bounded offline integrity checker for the frozen NZ532 evidence schema.

Checks metadata and explicit citation consistency only.
Does not establish source authenticity, factual support, or empirical validity.
Python 3.12; standard library only.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date
from enum import StrEnum


MAX_REPORT_BYTES = 65_536
MAX_SOURCES_BYTES = 65_536
MAX_FIELD_CHARS = 8_192
MAX_URL_CHARS = 4_096
MAX_CITATIONS = 2_048

EXPECTED_IDS = frozenset(
    f"E{number:02d}" for number in range(1, 19)
)

EXPECTED_FIELDS = frozenset({
    "id",
    "source_identity",
    "title",
    "publisher",
    "date",
    "version",
    "url",
    "locator",
    "accessed_utc",
    "support",
    "claim_kind",
})

CLAIM_KINDS = frozenset({
    "STANDARD_STATUS",
    "STANDARD_SUMMARY",
    "STANDARD_REQUIREMENT",
    "ALLIANCE_STATEMENT",
})

ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")

# Detect evidence-like labels, including malformed numeric labels.
LABEL_START = re.compile(r"\[E(?=[0-9]|\s|\])")
EXACT_LABEL = re.compile(r"\[(E[0-9]{2})\]\(")


class Verdict(StrEnum):
    PASS = "PASS"
    INCOMPLETE = "INCOMPLETE"
    INVALID = "INVALID"


class Reason(StrEnum):
    NONE = "NONE"
    INPUT_TYPE = "INPUT_TYPE"
    INPUT_SIZE = "INPUT_SIZE"
    INVALID_UTF8 = "INVALID_UTF8"
    INVALID_JSON = "INVALID_JSON"
    DUPLICATE_JSON_KEY = "DUPLICATE_JSON_KEY"
    INVALID_ROOT = "INVALID_ROOT"
    INVALID_RECORD = "INVALID_RECORD"
    INVALID_FIELDS = "INVALID_FIELDS"
    INVALID_FIELD_VALUE = "INVALID_FIELD_VALUE"
    INVALID_DATE = "INVALID_DATE"
    INVALID_CLAIM_KIND = "INVALID_CLAIM_KIND"
    INVALID_EVIDENCE_ID = "INVALID_EVIDENCE_ID"
    DUPLICATE_EVIDENCE_ID = "DUPLICATE_EVIDENCE_ID"
    MISSING_REGISTERED_IDS = "MISSING_REGISTERED_IDS"
    MALFORMED_CITATION = "MALFORMED_CITATION"
    ORPHAN_CITATION = "ORPHAN_CITATION"
    URL_MISMATCH = "URL_MISMATCH"
    CITATION_LIMIT = "CITATION_LIMIT"
    MISSING_CITATIONS = "MISSING_CITATIONS"


@dataclass(frozen=True, slots=True)
class IntegrityResult:
    verdict: Verdict
    reason: Reason

    registered_count: int = 0
    referenced_count: int = 0
    citation_count: int = 0

    missing_ids: tuple[str, ...] = ()

    source_authenticity: str = "NOT_VERIFIED"
    factual_support: str = "NOT_VERIFIED"
    experiment_status: str = "PLANNED NOT_RUN"


class _Rejected(Exception):
    """Internal rejection carrying only a fixed reason code."""

    def __init__(self, reason: Reason) -> None:
        super().__init__(reason.value)
        self.reason = reason


def _unique_object(
    pairs: list[tuple[str, object]],
) -> dict[str, object]:
    result: dict[str, object] = {}

    for key, value in pairs:
        if key in result:
            raise _Rejected(Reason.DUPLICATE_JSON_KEY)

        result[key] = value

    return result


def _reject_json_constant(_: str) -> None:
    # Python's JSON decoder otherwise accepts NaN and Infinity.
    raise _Rejected(Reason.INVALID_JSON)


def _valid_date(value: object) -> bool:
    if type(value) is not str:
        return False

    if ISO_DATE.fullmatch(value) is None:
        return False

    try:
        date.fromisoformat(value)
    except ValueError:
        return False

    return True


def _valid_text(value: object) -> bool:
    if type(value) is not str:
        return False

    if not value.strip():
        return False

    if len(value) > MAX_FIELD_CHARS:
        return False

    # JSON escape sequences can introduce lone surrogate characters
    # even when the original input bytes are valid UTF-8.
    if any(0xD800 <= ord(char) <= 0xDFFF for char in value):
        return False

    return True


def _valid_url(value: str) -> bool:
    """Check bounded URL text without resolving or normalizing it."""

    if not value or len(value) > MAX_URL_CHARS:
        return False

    return not any(
        char.isspace()
        or ord(char) < 32
        or ord(char) == 127
        or char in "<>\\"
        for char in value
    )


def _check_json_depth(text: str) -> None:
    """Bound nesting independently of the JSON decoder's recursion limit."""
    depth = 0
    in_string = False
    escaped = False

    for char in text:
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char in "[{":
            depth += 1
            if depth > 16:
                raise _Rejected(Reason.INVALID_JSON)
        elif char in "]}":
            depth -= 1


def _parse_sources(text: str) -> dict[str, str]:
    _check_json_depth(text)
    try:
        records = json.loads(
            text,
            object_pairs_hook=_unique_object,
            parse_constant=_reject_json_constant,
        )
    except _Rejected:
        raise
    except (ValueError, RecursionError):
        raise _Rejected(Reason.INVALID_JSON) from None

    if type(records) is not list:
        raise _Rejected(Reason.INVALID_ROOT)

    if len(records) > len(EXPECTED_IDS):
        raise _Rejected(Reason.INVALID_ROOT)

    registry: dict[str, str] = {}

    for record in records:
        if type(record) is not dict:
            raise _Rejected(Reason.INVALID_RECORD)

        if record.keys() != EXPECTED_FIELDS:
            raise _Rejected(Reason.INVALID_FIELDS)

        for field in EXPECTED_FIELDS:
            if field == "date":
                continue

            if not _valid_text(record[field]):
                raise _Rejected(Reason.INVALID_FIELD_VALUE)

        if record["date"] is not None:
            if not _valid_date(record["date"]):
                raise _Rejected(Reason.INVALID_DATE)

        if not _valid_date(record["accessed_utc"]):
            raise _Rejected(Reason.INVALID_DATE)

        if record["claim_kind"] not in CLAIM_KINDS:
            raise _Rejected(Reason.INVALID_CLAIM_KIND)

        evidence_id = record["id"]

        if evidence_id not in EXPECTED_IDS:
            raise _Rejected(Reason.INVALID_EVIDENCE_ID)

        if evidence_id in registry:
            raise _Rejected(Reason.DUPLICATE_EVIDENCE_ID)

        url = record["url"]

        if not _valid_url(url):
            raise _Rejected(Reason.INVALID_FIELD_VALUE)

        registry[evidence_id] = url

    if registry.keys() != EXPECTED_IDS:
        raise _Rejected(Reason.MISSING_REGISTERED_IDS)

    return registry


def _read_citation_url(
    report: str,
    start: int,
) -> tuple[str, int]:
    """Read one bounded parenthesized citation destination.

    Balanced parentheses inside a URL are permitted.
    Whitespace, escaping and Markdown link titles are not supported.
    """

    depth = 1
    position = start

    while position < len(report):
        char = report[position]

        if char == ")":
            depth -= 1

            if depth == 0:
                url = report[start:position]

                if not _valid_url(url):
                    raise _Rejected(Reason.MALFORMED_CITATION)

                return url, position + 1

        elif char == "(":
            depth += 1

        if (
            char.isspace()
            or ord(char) < 32
            or ord(char) == 127
            or char in "<>\\"
        ):
            raise _Rejected(Reason.MALFORMED_CITATION)

        position += 1

        if position - start > MAX_URL_CHARS:
            raise _Rejected(Reason.MALFORMED_CITATION)

    raise _Rejected(Reason.MALFORMED_CITATION)


def _scan_citations(
    report: str,
    registry: dict[str, str],
) -> tuple[set[str], int]:
    referenced: set[str] = set()
    citation_count = 0
    position = 0

    while True:
        candidate = LABEL_START.search(report, position)

        if candidate is None:
            break

        label = EXACT_LABEL.match(report, candidate.start())

        if label is None:
            raise _Rejected(Reason.MALFORMED_CITATION)

        evidence_id = label.group(1)

        url, position = _read_citation_url(
            report,
            label.end(),
        )

        citation_count += 1

        if citation_count > MAX_CITATIONS:
            raise _Rejected(Reason.CITATION_LIMIT)

        if evidence_id not in registry:
            raise _Rejected(Reason.ORPHAN_CITATION)

        # Exact comparison: no normalization, decoding or URL access.
        if url != registry[evidence_id]:
            raise _Rejected(Reason.URL_MISMATCH)

        referenced.add(evidence_id)

    return referenced, citation_count


def verify_evidence(
    report_bytes: bytes,
    sources_bytes: bytes,
) -> IntegrityResult:
    """Check frozen evidence metadata and explicit E## citations.

    PASS:
        All 18 registered IDs have matching explicit citations.

    INCOMPLETE:
        Registry and encountered citations are valid, but one or more
        registered IDs lack explicit citations.

    INVALID:
        Input, schema, registry or citation integrity failed.

    Invalid results intentionally expose no partial counts or input text.
    """

    try:
        if (
            type(report_bytes) is not bytes
            or type(sources_bytes) is not bytes
        ):
            raise _Rejected(Reason.INPUT_TYPE)

        if (
            not report_bytes
            or not sources_bytes
            or len(report_bytes) > MAX_REPORT_BYTES
            or len(sources_bytes) > MAX_SOURCES_BYTES
        ):
            raise _Rejected(Reason.INPUT_SIZE)

        try:
            report = report_bytes.decode("utf-8", errors="strict")
            sources = sources_bytes.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            raise _Rejected(Reason.INVALID_UTF8) from None

        registry = _parse_sources(sources)

        referenced, citation_count = _scan_citations(
            report,
            registry,
        )

        missing = tuple(sorted(EXPECTED_IDS - referenced))

        return IntegrityResult(
            verdict=(
                Verdict.INCOMPLETE if missing else Verdict.PASS
            ),
            reason=(
                Reason.MISSING_CITATIONS if missing else Reason.NONE
            ),
            registered_count=len(registry),
            referenced_count=len(referenced),
            citation_count=citation_count,
            missing_ids=missing,
        )

    except _Rejected as error:
        return IntegrityResult(
            verdict=Verdict.INVALID,
            reason=error.reason,
        )