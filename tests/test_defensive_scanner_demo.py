"""NZ672 safe actual scanner projection; optional pinned local CLI oracle."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.operator_rehearsal import defensive_scanner_demo as demo

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/operator_rehearsal/defensive_scanner_demo.py"


def log(name):
    size = len(demo.CASES[name])
    last = "WRN leaks found: 1" if name == "finding" else "INF no leaks found"
    return (f"2:00AM INF Overriding enabled rules: {demo.RULE}\n"
            f"2:00AM INF scanned ~{size} bytes ({size} bytes) in 1.2ms\n"
            f"2:00AM {last}\n").encode()


def record():
    return {"Author":"","Commit":"","Date":"","Description":"Harmless marker",
            "Email":"","EndColumn":38,"EndLine":1,"Entropy":1.0,
            "File":"/tmp/nz672-fixture/finding/fixture.txt","Fingerprint":"not-exported",
            "Match":"REDACTED","Message":"","RuleID":demo.RULE,"Secret":"REDACTED",
            "StartColumn":10,"StartLine":1,"SymlinkFile":"","Tags":[]}


class ProjectionTests(unittest.TestCase):
    def test_exact_clean_and_redacted_finding(self):
        clean = demo._parse_report(b"[]", 0, "clean", log("clean"))
        found = demo._parse_report(json.dumps([record()]).encode(), 23, "finding",
                                   log("finding"), source=Path(record()["File"]))
        self.assertEqual((clean["finding_count"], found["finding_count"]), (0, 1))
        self.assertEqual(found["rule_alias"], "R0001")
        self.assertNotIn("not-exported", json.dumps(found))
        self.assertNotIn("fixture.txt", json.dumps(found))
        self.assertNotIn("REDACTED", json.dumps(found))
        self.assertNotIn(demo.MARKER.decode(), json.dumps(found))

    def test_invalid_or_incomplete_scanner_evidence_refused(self):
        for raw, code, name, diagnostic in (
            (b"[]", 23, "finding", log("finding")),
            (b"[]", 0, "clean", log("clean").replace(b"33 bytes", b"1 bytes")),
            (b"[]", 0, "clean", log("clean") + b"WRN skipped file\n"),
            (json.dumps([dict(record(), Secret="not-redacted")]).encode(), 23, "finding", log("finding")),
            (json.dumps([dict(record(), Match=demo.MARKER.decode())]).encode(), 23, "finding", log("finding")),
            (json.dumps([dict(record(), Unexpected="extra")]).encode(), 23, "finding", log("finding")),
            (json.dumps([dict(record(), RuleID="other")]).encode(), 23, "finding", log("finding")),
            (json.dumps([record()]).encode(), 0, "finding", log("finding")),
            (b"["*demo.MAX_REPORT+b"]", 0, "clean", log("clean")),
            (b'[{"RuleID":"x","RuleID":"y"}]', 23, "finding", log("finding")),
        ):
            with self.subTest(name=name, code=code):
                with self.assertRaises((ValueError, RuntimeError, RecursionError)):
                    demo._parse_report(raw, code, name, diagnostic)

    def test_wrong_report_file_refused(self):
        with self.assertRaises(demo.Hold):
            demo._parse_report(json.dumps([record()]).encode(), 23, "finding", log("finding"),
                               source=Path("/another/fixture.txt"))

    def test_platform_hold_without_child(self):
        with patch.object(demo, "_runtime", return_value=False), \
             patch.object(demo, "_run_child", side_effect=AssertionError("child")) as child:
            result = demo.demo("/unused")
        child.assert_not_called()
        self.assertTrue(result["status"].startswith("HOLD_"))
        self.assertFalse(result["operational_authority"])


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "Linux nonroot")
class LocalTests(unittest.TestCase):
    def test_bad_binary_pin_does_not_invoke_scanner(self):
        with tempfile.TemporaryDirectory(prefix="nz672-test-", dir="/tmp") as name:
            root = Path(name)
            scanner = root/"not-scanner"
            scanner.write_bytes(b"not executable")
            work = root/"private"
            work.mkdir(mode=0o700)
            with patch.object(demo, "_runtime", return_value=True), \
                 patch.object(demo.tempfile, "mkdtemp", return_value=str(work)), \
                 patch.object(demo, "_run_child", side_effect=AssertionError("child")) as child:
                result = demo.demo(str(scanner))
            child.assert_not_called()
            self.assertTrue(result["status"].startswith("HOLD_"))
            self.assertEqual(list(work.iterdir()), [])
            self.assertFalse(result["operational_authority"])

    def test_unprepared_child_never_runs_scanner(self):
        with tempfile.TemporaryDirectory(prefix="nz672-", dir="/tmp") as name:
            with patch.object(demo, "_runtime", return_value=True), \
                 patch.object(demo.subprocess, "run", side_effect=AssertionError("scanner")) as scanner, \
                 redirect_stdout(io.StringIO()):
                result = demo.child(name, "net:[1]")
            self.assertEqual(result, 3)
            scanner.assert_not_called()

    def test_actual_pinned_scanner_in_transient_namespace(self):
        scanner = os.environ.get("NZ672_SCANNER")
        if not scanner:
            self.skipTest("explicit already-pinned local binary not supplied")
        result = subprocess.run([sys.executable,"-I","-S","-B",str(SCRIPT),"--scanner",scanner],
                                cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True,
                                text=True, timeout=30, env={"PATH":os.defpath})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        evidence = json.loads(result.stdout)
        self.assertEqual(evidence["status"], "PASS_ACTUAL_SYNTHETIC_SCANNER")
        self.assertEqual(evidence["namespace_before_after"], "ONLY_LOOPBACK_NO_EXTERNAL_ROUTE_ZERO_COUNTERS_SNAPSHOT")
        self.assertEqual([(x["case"],x["exit_code"],x["finding_count"]) for x in evidence["cases"]],
                         [("clean",0,0),("finding",23,1)])
        self.assertEqual(evidence["cleanup"], "PRIVATE_SYNTHETIC_FIXTURE_REMOVED")
        self.assertFalse(evidence["operational_authority"])
        self.assertNotIn(demo.MARKER.decode(), result.stdout)
        self.assertNotIn("fixture.txt", result.stdout)
        self.assertEqual(evidence["real_repository"], "NOT_ACCESSED")


if __name__ == "__main__":
    unittest.main()
