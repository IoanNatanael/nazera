"""NZ597 offline research evidence integrity tests."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

EXAMPLE = (
    ROOT
    / "docs"
    / "examples"
    / "nz532-g3-plc-reference"
)

MODULE_PATH = EXAMPLE / "verify_evidence.py"

SPEC = importlib.util.spec_from_file_location(
    "nz597_verify_evidence",
    MODULE_PATH,
)

if SPEC is None or SPEC.loader is None:
    raise RuntimeError("NZ597 checker module unavailable")

checker = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = checker
SPEC.loader.exec_module(checker)

verify_evidence = checker.verify_evidence
Verdict = checker.Verdict
Reason = checker.Reason


REPORT_BLOB = "c1180b990e949bdd1693dc75c3500c965d2f3065"
SOURCES_BLOB = "5ed71212b318d2f1d1928241a84cff2f3733a312"

E18_URL = (
    "https://www.itu.int/epublications/publication/"
    "itu-t-g-9903-2017-amd-2-2023-03"
)


def git_blob_sha(data: bytes) -> str:
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


def encode_sources(records: object) -> bytes:
    return json.dumps(
        records,
        ensure_ascii=True,
        separators=(",", ":"),
    ).encode("utf-8")


def synthetic_sources() -> list[dict]:
    kinds = (
        "STANDARD_STATUS",
        "STANDARD_SUMMARY",
        "STANDARD_REQUIREMENT",
        "ALLIANCE_STATEMENT",
    )

    return [
        {
            "id": f"E{number:02d}",
            "source_identity": f"Synthetic source {number}",
            "title": f"Synthetic title {number}",
            "publisher": "Synthetic publisher",
            "date": "2023-03-01",
            "version": "Synthetic version",
            "url": f"https://example.invalid/e{number:02d}",
            "locator": "Synthetic locator",
            "accessed_utc": "2026-12-30",
            "support": "Synthetic metadata only",
            "claim_kind": kinds[(number - 1) % len(kinds)],
        }
        for number in range(1, 19)
    ]


def synthetic_report(records: list[dict]) -> bytes:
    return "\n".join(
        f"[{record['id']}]({record['url']})"
        for record in records
    ).encode("utf-8")


class FrozenEvidenceTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        report_path = EXAMPLE / "report.md"
        sources_path = EXAMPLE / "sources.json"

        if not report_path.is_file() or not sources_path.is_file():
            raise unittest.SkipTest(
                "Exact frozen NZ532 fixture unavailable"
            )

        cls.report = report_path.read_bytes()
        cls.sources = sources_path.read_bytes()

    def assert_frozen_fixture(self):
        self.assertEqual(len(self.report), 14_145)
        self.assertEqual(len(self.sources), 13_060)

        self.assertEqual(
            git_blob_sha(self.report),
            REPORT_BLOB,
        )
        self.assertEqual(
            git_blob_sha(self.sources),
            SOURCES_BLOB,
        )

    def test_exact_frozen_sample_is_incomplete(self):
        self.assert_frozen_fixture()

        result = verify_evidence(self.report, self.sources)

        self.assertEqual(result.verdict, Verdict.INCOMPLETE)
        self.assertEqual(result.reason, Reason.MISSING_CITATIONS)
        self.assertEqual(result.registered_count, 18)
        self.assertEqual(result.referenced_count, 17)
        self.assertGreaterEqual(result.citation_count, 17)
        self.assertEqual(result.missing_ids, ("E18",))

        self.assertEqual(
            result.source_authenticity,
            "NOT_VERIFIED",
        )
        self.assertEqual(
            result.factual_support,
            "NOT_VERIFIED",
        )
        self.assertEqual(
            result.experiment_status,
            "PLANNED NOT_RUN",
        )

    def test_in_memory_e18_correction_passes(self):
        self.assert_frozen_fixture()

        records = json.loads(self.sources)
        registry = {
            record["id"]: record["url"]
            for record in records
        }

        self.assertEqual(registry["E18"], E18_URL)

        corrected = (
            self.report
            + f"\n[E18]({registry['E18']})\n".encode("utf-8")
        )

        original_result = verify_evidence(
            self.report,
            self.sources,
        )

        result = verify_evidence(corrected, self.sources)

        self.assertEqual(result.verdict, Verdict.PASS)
        self.assertEqual(result.reason, Reason.NONE)
        self.assertEqual(result.registered_count, 18)
        self.assertEqual(result.referenced_count, 18)
        self.assertEqual(result.missing_ids, ())
        self.assertEqual(
            result.citation_count,
            original_result.citation_count + 1,
        )

        # The original bytes remain unchanged.
        self.assert_frozen_fixture()


class SyntheticEvidenceTests(unittest.TestCase):

    def setUp(self):
        self.records = synthetic_sources()
        self.sources = encode_sources(self.records)
        self.report = synthetic_report(self.records)

    def assert_invalid(self, report, sources, reason):
        result = verify_evidence(report, sources)

        self.assertEqual(result.verdict, Verdict.INVALID)
        self.assertEqual(result.reason, reason)
        self.assertEqual(result.registered_count, 0)
        self.assertEqual(result.referenced_count, 0)
        self.assertEqual(result.citation_count, 0)
        self.assertEqual(result.missing_ids, ())
        self.assertEqual(
            result.source_authenticity,
            "NOT_VERIFIED",
        )
        self.assertEqual(
            result.experiment_status,
            "PLANNED NOT_RUN",
        )

    def test_complete_registry_and_report(self):
        result = verify_evidence(self.report, self.sources)

        self.assertEqual(result.verdict, Verdict.PASS)
        self.assertEqual(result.reason, Reason.NONE)
        self.assertEqual(result.registered_count, 18)
        self.assertEqual(result.referenced_count, 18)
        self.assertEqual(result.citation_count, 18)
        self.assertEqual(result.missing_ids, ())

    def test_missing_citations(self):
        report = synthetic_report(self.records[:16])
        result = verify_evidence(report, self.sources)

        self.assertEqual(result.verdict, Verdict.INCOMPLETE)
        self.assertEqual(result.registered_count, 18)
        self.assertEqual(result.referenced_count, 16)
        self.assertEqual(result.missing_ids, ("E17", "E18"))

    def test_missing_registered_id(self):
        sources = encode_sources(self.records[:-1])

        self.assert_invalid(
            self.report,
            sources,
            Reason.MISSING_REGISTERED_IDS,
        )

    def test_duplicate_registered_id(self):
        self.records[-1]["id"] = "E01"

        self.assert_invalid(
            self.report,
            encode_sources(self.records),
            Reason.DUPLICATE_EVIDENCE_ID,
        )

    def test_invalid_registered_id(self):
        self.records[-1]["id"] = "E19"

        self.assert_invalid(
            self.report,
            encode_sources(self.records),
            Reason.INVALID_EVIDENCE_ID,
        )

    def test_duplicate_json_object_key(self):
        sources = self.sources.replace(
            b'"id":"E01"',
            b'"id":"E01","id":"E01"',
            1,
        )

        self.assert_invalid(
            self.report,
            sources,
            Reason.DUPLICATE_JSON_KEY,
        )

    def test_orphan_citation(self):
        report = (
            self.report
            + b"\n[E19](https://example.invalid/e19)"
        )

        self.assert_invalid(
            report,
            self.sources,
            Reason.ORPHAN_CITATION,
        )

    def test_url_mismatch(self):
        report = self.report.replace(
            b"[E01](https://example.invalid/e01)",
            b"[E01](https://example.invalid/e02)",
            1,
        )

        self.assert_invalid(
            report,
            self.sources,
            Reason.URL_MISMATCH,
        )

    def test_conflicting_repeat_rejected(self):
        report = (
            self.report
            + b"\n[E01](https://example.invalid/other)"
        )

        self.assert_invalid(
            report,
            self.sources,
            Reason.URL_MISMATCH,
        )

    def test_exact_repeated_citations_allowed(self):
        report = (
            self.report
            + b"\n[E01](https://example.invalid/e01)"
            + b"\n[E01](https://example.invalid/e01)"
        )

        result = verify_evidence(report, self.sources)

        self.assertEqual(result.verdict, Verdict.PASS)
        self.assertEqual(result.referenced_count, 18)
        self.assertEqual(result.citation_count, 20)

    def test_unlabeled_links_and_catalog_notes_ignored(self):
        report = (
            synthetic_report(self.records[:-1])
            + b"\n[Descriptive link]"
            + b"(https://example.invalid/e18)"
            + b"\nE18 catalog note"
        )

        result = verify_evidence(report, self.sources)

        self.assertEqual(result.verdict, Verdict.INCOMPLETE)
        self.assertEqual(result.referenced_count, 17)
        self.assertEqual(result.missing_ids, ("E18",))

    def test_malformed_explicit_citations(self):
        malformed = (
            b"[E1](https://example.invalid/e01)",
            b"[E001](https://example.invalid/e01)",
            b"[E01]",
            b"[E01] (https://example.invalid/e01)",
            b"[E01](https://example.invalid/e01",
            b"[E01]()",
            b"[E01](https://example.invalid/e01 extra)",
            b"[E01(https://example.invalid/e01)",
        )

        for citation in malformed:
            with self.subTest(citation=citation):
                self.assert_invalid(
                    self.report + b"\n" + citation,
                    self.sources,
                    Reason.MALFORMED_CITATION,
                )

    def test_balanced_url_parentheses(self):
        self.records[0]["url"] = (
            "https://example.invalid/document(a)"
        )

        result = verify_evidence(
            synthetic_report(self.records),
            encode_sources(self.records),
        )

        self.assertEqual(result.verdict, Verdict.PASS)

    def test_malformed_json(self):
        for sources in (
            b"[",
            b"[{}",
            b"[] trailing",
            b"[NaN]",
            b"[Infinity]",
            b"[-Infinity]",
            b"[" * 2_000 + b"]" * 2_000,
        ):
            with self.subTest(sources_length=len(sources)):
                self.assert_invalid(
                    self.report,
                    sources,
                    Reason.INVALID_JSON,
                )

    def test_json_depth_counts_only_structural_tokens(self):
        self.records[0]["support"] = '[' * 128 + '"\\' + ']' * 128
        result = verify_evidence(
            self.report,
            encode_sources(self.records),
        )
        self.assertEqual(result.verdict, Verdict.PASS)

    def test_invalid_json_root(self):
        for sources in (b"{}", b"null", b"true", b"123"):
            with self.subTest(sources=sources):
                self.assert_invalid(
                    self.report,
                    sources,
                    Reason.INVALID_ROOT,
                )

    def test_invalid_record_type(self):
        self.records[0] = "not an object"

        self.assert_invalid(
            self.report,
            encode_sources(self.records),
            Reason.INVALID_RECORD,
        )

    def test_missing_and_extra_fields(self):
        for operation in ("missing", "extra"):
            records = synthetic_sources()

            if operation == "missing":
                del records[0]["support"]
            else:
                records[0]["unexpected"] = "extra"

            with self.subTest(operation=operation):
                self.assert_invalid(
                    self.report,
                    encode_sources(records),
                    Reason.INVALID_FIELDS,
                )

    def test_mixed_field_types(self):
        invalid_values = (
            ("id", 1),
            ("title", True),
            ("publisher", None),
            ("version", []),
            ("locator", {}),
            ("support", 3.5),
            ("source_identity", ""),
            ("title", "   "),
            ("url", False),
            ("accessed_utc", None),
            ("claim_kind", 1),
        )

        for field, value in invalid_values:
            records = synthetic_sources()
            records[0][field] = value

            with self.subTest(field=field, value=value):
                self.assert_invalid(
                    self.report,
                    encode_sources(records),
                    Reason.INVALID_FIELD_VALUE,
                )

    def test_nullable_publication_date(self):
        self.records[0]["date"] = None

        result = verify_evidence(
            self.report,
            encode_sources(self.records),
        )

        self.assertEqual(result.verdict, Verdict.PASS)

    def test_invalid_iso_dates(self):
        for field, value in (
            ("date", "2023-02-29"),
            ("date", "2023-3-01"),
            ("date", 20230301),
            ("date", True),
            ("date", ""),
            ("accessed_utc", "2026-13-01"),
            ("accessed_utc", "2026-12-30T00:00:00Z"),
            ("accessed_utc", "20261230"),
        ):
            records = synthetic_sources()
            records[0][field] = value

            with self.subTest(field=field, value=value):
                self.assert_invalid(
                    self.report,
                    encode_sources(records),
                    Reason.INVALID_DATE,
                )

    def test_invalid_claim_kind(self):
        self.records[0]["claim_kind"] = "EXPERIMENTAL_RESULT"

        self.assert_invalid(
            self.report,
            encode_sources(self.records),
            Reason.INVALID_CLAIM_KIND,
        )

    def test_invalid_utf8(self):
        self.assert_invalid(
            b"\xff",
            self.sources,
            Reason.INVALID_UTF8,
        )

        self.assert_invalid(
            self.report,
            b"\xff",
            Reason.INVALID_UTF8,
        )

    def test_escaped_lone_surrogate(self):
        self.records[0]["title"] = "\ud800"

        self.assert_invalid(
            self.report,
            encode_sources(self.records),
            Reason.INVALID_FIELD_VALUE,
        )

    def test_exact_bytes_required(self):
        for report, sources in (
            ("text", self.sources),
            (bytearray(self.report), self.sources),
            (memoryview(self.report), self.sources),
            (self.report, True),
            (self.report, bytearray(self.sources)),
        ):
            with self.subTest(
                report_type=type(report),
                sources_type=type(sources),
            ):
                self.assert_invalid(
                    report,
                    sources,
                    Reason.INPUT_TYPE,
                )

    def test_input_size_limits(self):
        for report, sources in (
            (b"", self.sources),
            (self.report, b""),
            (
                b"x" * (checker.MAX_REPORT_BYTES + 1),
                self.sources,
            ),
            (
                self.report,
                b"x" * (checker.MAX_SOURCES_BYTES + 1),
            ),
        ):
            with self.subTest(
                report_size=len(report),
                sources_size=len(sources),
            ):
                self.assert_invalid(
                    report,
                    sources,
                    Reason.INPUT_SIZE,
                )

    def test_excessive_field_size(self):
        self.records[0]["support"] = (
            "x" * (checker.MAX_FIELD_CHARS + 1)
        )

        self.assert_invalid(
            self.report,
            encode_sources(self.records),
            Reason.INVALID_FIELD_VALUE,
        )

    def test_excessive_url_size(self):
        self.records[0]["url"] = (
            "https://example.invalid/"
            + "x" * checker.MAX_URL_CHARS
        )

        self.assert_invalid(
            self.report,
            encode_sources(self.records),
            Reason.INVALID_FIELD_VALUE,
        )

    def test_excessive_citation_url(self):
        report = (
            b"[E01]("
            + b"x" * (checker.MAX_URL_CHARS + 1)
            + b")"
        )

        self.assert_invalid(
            report,
            self.sources,
            Reason.MALFORMED_CITATION,
        )

    def test_citation_count_limit(self):
        self.records[0]["url"] = "https://x.invalid"

        sources = encode_sources(self.records)

        citation = b"[E01](https://x.invalid)\n"

        report = citation * (checker.MAX_CITATIONS + 1)

        self.assertLessEqual(
            len(report),
            checker.MAX_REPORT_BYTES,
        )

        self.assert_invalid(
            report,
            sources,
            Reason.CITATION_LIMIT,
        )

    def test_deterministic_result(self):
        first = verify_evidence(self.report, self.sources)
        second = verify_evidence(self.report, self.sources)

        self.assertEqual(first, second)

    def test_invalid_result_does_not_echo_input(self):
        marker = "SYNTHETIC_PRIVATE_MARKER"

        report = (
            f"[E01](https://example.invalid/{marker})"
        ).encode("utf-8")

        result = verify_evidence(report, self.sources)

        self.assertEqual(result.verdict, Verdict.INVALID)
        self.assertNotIn(marker, repr(result))


if __name__ == "__main__":
    unittest.main()