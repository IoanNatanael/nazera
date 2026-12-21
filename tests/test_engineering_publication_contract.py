"""Offline contract checks: isolated directories, no providers or simulator runs."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import engineering_execution as execution
import safe_artifacts


class EngineeringPublicationContract(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.scratch = root / "scratch"
        self.output = root / "output"
        self.scratch.mkdir()
        self.output.mkdir()
        self.source = self.scratch / "case" / "result.txt"
        self.source.parent.mkdir()
        self.source.write_bytes(b"synthetic result\n")
        # No credential registry: these tests isolate filesystem publication.
        scanner = patch("export_guard.checked_bytes", side_effect=lambda raw: raw)
        scanner.start()
        self.addCleanup(scanner.stop)

    def test_published_bytes_and_receipt_match(self):
        raw = self.source.read_bytes()
        manifest = execution.publish([self.source], self.scratch, self.output)
        self.assertEqual(len(manifest), 1)
        self.assertEqual(manifest[0], {
            "path": "artifacts/case/result.txt",
            "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
        })
        self.assertEqual((self.output / manifest[0]["path"]).read_bytes(), raw)

    def test_common_source_reader_verifies_digest(self):
        raw = self.source.read_bytes()
        self.assertEqual(safe_artifacts.read_snapshot(
            self.scratch, "case/result.txt", 1024,
            digest=hashlib.sha256(raw).hexdigest(), size=len(raw),
        ), raw)

    def test_reader_refusal_has_no_publication(self):
        with patch("safe_artifacts.open_source", side_effect=ValueError("source rejected")):
            with self.assertRaises(execution.runtime.EngineeringFailure) as error:
                execution.publish([self.source], self.scratch, self.output)
        self.assertEqual(error.exception.code, "output")
        self.assertFalse((self.output / "artifacts").exists())

    def test_size_limit_has_no_publication(self):
        with patch.object(execution, "MAX_ARTIFACT", 4):
            with self.assertRaises(execution.runtime.EngineeringFailure) as error:
                execution.publish([self.source], self.scratch, self.output)
        self.assertEqual(error.exception.code, "resource")
        self.assertFalse((self.output / "artifacts").exists())
