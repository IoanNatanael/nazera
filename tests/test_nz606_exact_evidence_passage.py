"""Synthetic offline tests; no external source or authority."""
from dataclasses import replace
from hashlib import sha256
import importlib.util
from pathlib import Path
import sys
import unittest

PATH = (Path(__file__).resolve().parents[1] / "docs" / "examples"
        / "nz606-exact-evidence-passage" / "verify_passage.py")
SPEC = importlib.util.spec_from_file_location("nz606_verify_passage", PATH)
assert SPEC is not None and SPEC.loader is not None
M = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = M
SPEC.loader.exec_module(M)


class PassageTests(unittest.TestCase):
    def setUp(self):
        self.project = "a" * 32
        self.source = "b" * 32
        self.quote = "Nu depășește 15 W.".encode("utf-8")
        self.raw = b"Prefix: " + self.quote + b" Suffix."
        self.start = 8
        self.end = self.start + len(self.quote)
        self.stamp = self.pin(self.raw)

    def pin(self, raw):
        return M.SourceStamp(self.project, self.source,
                             sha256(raw).hexdigest(), len(raw))

    def check(self, **changes):
        args = dict(stamp=self.stamp, observed_project_id=self.project,
                    observed_source_id=self.source, raw=self.raw,
                    quote=self.quote, start=self.start, end=self.end)
        args.update(changes)
        result = M.verify_passage(**args)
        self.assertFalse(result.operational_authority)
        self.assertEqual(result.source_authenticity, "NOT_VERIFIED")
        self.assertEqual(result.factual_support, "NOT_VERIFIED")
        return result

    def hold(self, reason, **changes):
        result = self.check(**changes)
        self.assertEqual(result.verdict, M.Verdict.HOLD)
        self.assertEqual(result.reason, reason)

    def test_exact_and_deterministic(self):
        result = self.check()
        self.assertEqual(result.verdict, M.Verdict.MATCH_LITERAL_BYTES)
        self.assertEqual(result.reason, M.Reason.NONE)
        self.assertEqual(result, self.check())

    def test_wrong_identity(self):
        for field in ("observed_project_id", "observed_source_id"):
            with self.subTest(field=field):
                self.hold(M.Reason.IDENTITY, **{field: "c" * 32})

    def test_same_size_tamper(self):
        self.hold(M.Reason.DIGEST, raw=self.raw.replace(b"15", b"16"))

    def test_literal_changes(self):
        for quote in (self.quote.replace(b"15", b"16"),
                      self.quote.replace(b"Nu", b"Da"),
                      self.quote.replace(b"Nu", b"nu"),
                      self.quote.replace(b"W.", b"W!"),
                      self.quote.replace(b"15 W", b"W 15")):
            with self.subTest(quote=quote):
                self.hold(M.Reason.LITERAL, quote=quote)

    def test_no_fallback_to_other_offset(self):
        raw = self.quote + b" " + b"x" * len(self.quote)
        self.hold(M.Reason.LITERAL, raw=raw, stamp=self.pin(raw),
                  start=len(self.quote) + 1, end=len(raw))

    def test_bad_ranges(self):
        for start, end in ((-1, self.end), (self.start, self.start),
                           (self.end, self.start), (0, len(self.raw) + 1),
                           (self.start, self.end - 1)):
            with self.subTest(start=start, end=end):
                self.hold(M.Reason.RANGE, start=start, end=end)

    def test_truncated_source(self):
        self.hold(M.Reason.SIZE, raw=self.raw[:-1])

    def test_utf8_and_boundaries(self):
        raw = b"\xff"
        self.hold(M.Reason.UTF8, raw=raw, stamp=self.pin(raw),
                  quote=b"x", start=0, end=1)
        self.hold(M.Reason.UTF8, quote=b"\xff")
        raw = "éx".encode("utf-8")
        for start, end in ((1, 2), (0, 1)):
            self.hold(M.Reason.RANGE, raw=raw, stamp=self.pin(raw),
                      quote=b"x", start=start, end=end)

    def test_types(self):
        for changes in (dict(stamp={}), dict(raw=bytearray(self.raw)),
                        dict(quote=memoryview(self.quote)),
                        dict(start=True), dict(end=False), dict(start=8.0)):
            self.hold(M.Reason.TYPE, **changes)

    def test_malformed_stamp(self):
        for changes in (dict(project_id="A" * 32), dict(source_id="b"),
                        dict(sha256_hex="g" * 64), dict(byte_count=True),
                        dict(byte_count=0), dict(byte_count=65537)):
            self.hold(M.Reason.STAMP, stamp=replace(self.stamp, **changes))
        self.hold(M.Reason.IDENTITY, observed_source_id=123)

    def test_size_limits(self):
        self.hold(M.Reason.SIZE, raw=b"x" * 65537)
        self.hold(M.Reason.SIZE, quote=b"x" * 4097)
        self.hold(M.Reason.SIZE, quote=b"")
        self.hold(M.Reason.SIZE, raw=b"")
        raw = b"x" * 65536
        result = self.check(raw=raw, stamp=self.pin(raw),
                            quote=raw[-4096:], start=61440, end=65536)
        self.assertEqual(result.verdict, M.Verdict.MATCH_LITERAL_BYTES)

    def test_ellipsis_literal_only(self):
        raw = b"A...B"
        result = self.check(raw=raw, stamp=self.pin(raw), quote=raw,
                            start=0, end=5)
        self.assertEqual(result.verdict, M.Verdict.MATCH_LITERAL_BYTES)
        raw = b"AxyzB"
        self.hold(M.Reason.LITERAL, raw=raw, stamp=self.pin(raw),
                  quote=b"A...B", start=0, end=5)

    def test_no_content_echo(self):
        result = self.check(quote=b"PRIVATE_SYNTHETIC_MARKER")
        self.assertNotIn("PRIVATE_SYNTHETIC_MARKER", repr(result))


if __name__ == "__main__":
    unittest.main()
