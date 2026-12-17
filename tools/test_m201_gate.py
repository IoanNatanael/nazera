"""M-201 isolated deterministic gate oracles. NOT_RUN; no product suite launch.

Usage under a separate mandate:
  python -I -S -B -m unittest tools/test_m201_gate.py -v

These tests only load the runner as a Python module, never invoke main/--child.
A test class deliberately substitutes capture/checkout and collects local
temporary evidence, with zero provider, Git/network or production test calls.
"""
import ast
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import types
import unittest
from unittest.mock import patch


RUNNER = Path(__file__).with_name("m135_offline_qualification.py")


def load_runner():
    spec = importlib.util.spec_from_file_location("_m201_offline_runner", RUNNER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SyntaxAndContract(unittest.TestCase):
    def test_exact_runner_parse_and_gate(self):
        source = RUNNER.read_text(encoding="utf-8")
        ast.parse(source, filename=str(RUNNER))
        self.assertNotIn("descendants_stopped=descendants_stopped,\\n", source)
        tree = ast.parse(source)
        methods = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
        parent = next(n for n in methods if n.name == "parent")
        gate = [n for n in ast.walk(parent)
                if isinstance(n, ast.If) and
                isinstance(n.test, ast.BoolOp) and
                isinstance(n.test.op, ast.Or) and
                all(name in ast.unparse(n.test) for name in
                    ("reason", "child_stopped", "descendants_stopped"))]
        self.assertEqual(len(gate), 1)
        module = load_runner()
        self.assertEqual(module.TIMEOUT, 420)
        self.assertEqual(module.MAX_OUTPUT, 1024 * 1024)
        self.assertEqual(sum(n for _, n in module.SUITES), 60)
        self.assertEqual([n for n, _ in module.SUITES], [
            "test_intelligence_classic_qualification", "test_intelligence",
            "test_benchmark_reliability", "test_secure_http",
            "test_secure_http_completeness"])
        self.assertEqual(module.SHA, "6cb03e5058ecbf7ba0b0525fa48db65e701cc33b")
        self.assertEqual(module.TREE, "15975771ed7a74781d8e5fa38c5b7d49a045db26")
        self.assertIn('proposed = "BLOCKED"', source)

    def test_linux_refusal_without_process_start(self):
        module = load_runner()
        with patch.object(module.os, "name", "posix"):
            with patch.object(module.subprocess, "Popen", side_effect=AssertionError("started")):
                with self.assertRaisesRegex(RuntimeError, "HOLD_INTER_SUITE_CONTAINMENT"):
                    module._contained_process(
                        ["synthetic-only"], Path(tempfile.gettempdir()),
                        Path(tempfile.gettempdir()))


class _FakePipe:
    def __init__(self, chunks=(b"",)):
        self.chunks = iter(chunks)
        self.closed = False

    def read1(self, _n):
        return next(self.chunks, b"")

    def close(self):
        self.closed = True


class _FakeProcess:
    returncode = 0

    def __init__(self, output=(b"",), poll_code=0):
        self.stdout = _FakePipe(output)
        self.poll_code = poll_code
        self.waited = False

    def poll(self):
        return self.poll_code

    def wait(self, timeout=None):
        self.waited = True
        self.poll_code = 0
        return 0


class _FakeJob:
    def __init__(self, count=0, fail=None):
        self.count, self.fail = count, fail
        self.calls = []

    def terminate(self):
        self.calls.append("terminate")
        if self.fail == "terminate":
            raise RuntimeError("synthetic termination error")

    def active(self):
        self.calls.append("active")
        if self.fail == "active":
            raise RuntimeError("synthetic active error")
        return self.count

    def close(self):
        self.calls.append("close")
        if self.fail == "close":
            raise RuntimeError("synthetic close error")


class CapturedJobLifecycle(unittest.TestCase):
    def check_capture(self, count=0, fail=None, output=(b"",)):
        module = load_runner()
        process = _FakeProcess(output)
        job = _FakeJob(count, fail)
        with patch.object(module, "_contained_process", return_value=(process, job)):
            payload = module.capture(
                ["synthetic-only"], Path(tempfile.gettempdir()),
                Path(tempfile.gettempdir()))
        self.assertEqual(job.calls, ["terminate", "active", "close"] if fail is None
                         else (["terminate", "close"] if fail == "terminate"
                               else ["terminate", "active", "close"]))
        self.assertTrue(process.stdout.closed)
        return payload, job

    def test_direct_exit_with_live_descendant_blocks(self):
        payload, job = self.check_capture(count=1)
        self.assertFalse(payload[4])
        self.assertEqual(payload[2], "DESCENDANT_TERMINATION_UNCONFIRMED")

    def test_job_accounting_zero_allows_local_gate(self):
        payload, _ = self.check_capture(count=0)
        self.assertEqual(payload[2], None)
        self.assertTrue(payload[3])
        self.assertTrue(payload[4])

    def test_missing_positive_confirmation_or_close_failure(self):
        for count, fail in ((1, None), (0, "active"), (0, "terminate"), (0, "close")):
            with self.subTest(count=count, fail=fail):
                payload, _ = self.check_capture(count=count, fail=fail)
                self.assertIsNotNone(payload[2])
                if fail == "close":
                    self.assertFalse(payload[4])


class ParentEvidenceGate(unittest.TestCase):
    def setUp(self):
        self.module = load_runner()
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.temp = self.stack.enter_context(tempfile.TemporaryDirectory(prefix="m201-fixture-"))
        self.home = Path(self.temp)
        self.src = self.home / "candidate"
        self.src.mkdir()
        (self.src / ".git").mkdir()
        self.git = self.home / "git.exe"
        self.git.write_bytes(b"synthetic executable not called")
        self.out = self.home / "evidence"
        self.stack.enter_context(patch.object(self.module, "separate"))
        self.stack.enter_context(patch.object(self.module, "trusted_metadata"))
        self.stack.enter_context(patch.object(self.module, "verify_checkout",
                        return_value={"sha": self.module.SHA, "tree": self.module.TREE, "entries": 210}))
        self.stack.enter_context(patch.object(self.module, "persist",
                        wraps=self.module.persist))
        self.checked = []

    def run_with(self, result):
        self.stack.enter_context(patch.object(self.module, "capture",
                                              side_effect=lambda *a: (self.checked.append("capture"), result)[1]))
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            status = self.module.parent(self.src, self.git, self.out, "M-201")
        return status, json.loads((self.out / "manifest.json").read_text(encoding="utf-8")), output.getvalue()

    def test_parent_rejects_missing_positive_confirmation_and_preserves_partial_logs(self):
        status, manifest, printed = self.run_with((b"partial synthetic output", 0, None, True, False))
        self.assertEqual(status, 2)
        self.assertEqual(len(self.checked), 1)
        self.assertEqual(manifest["suites"][0]["termination"], "UNCERTAIN")
        self.assertEqual(manifest["suites"][0]["descendants_stopped"], False)
        self.assertEqual(manifest["cleanup"], "PRESERVED_UNCERTAIN")
        self.assertEqual(manifest["status"], "BLOCKED")
        raw = (self.out / "test_intelligence_classic_qualification.private.log").read_bytes()
        self.assertEqual(raw, b"partial synthetic output")
        self.assertEqual(manifest["suites"][0]["raw_sha256"], hashlib.sha256(raw).hexdigest())
        review = (self.out / "test_intelligence_classic_qualification.review.log").read_bytes()
        self.assertEqual(manifest["suites"][0]["review_sha256"], hashlib.sha256(review).hexdigest())
        self.assertIn("STATUS: BLOCKED", printed)

    def test_parent_rejects_interrupt_and_keeps_raw_evidence(self):
        status, manifest, _ = self.run_with((b"timeout sentinel", 124, "TIMEOUT", False, False))
        self.assertEqual(status, 2)
        self.assertEqual(len(self.checked), 1)
        self.assertEqual(manifest["suites"][0]["reason"], "TIMEOUT")
        self.assertTrue((self.out / "test_intelligence_classic_qualification.private.log").exists())

    def test_parent_capture_exception_does_not_launch_next_suite(self):
        self.stack.enter_context(patch.object(self.module, "capture",
                                              side_effect=KeyboardInterrupt))
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            status = self.module.parent(self.src, self.git, self.out, "M-201")
        self.assertEqual(status, 2)
        manifest = json.loads((self.out / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(manifest["suites"]), 1)
        self.assertEqual(manifest["suites"][0]["termination"], "UNCERTAIN")
        self.assertEqual(manifest["status"], "BLOCKED")

    def test_parent_linux_stops_before_qualification_launch(self):
        self.stack.enter_context(patch.object(self.module, "capture",
                                              side_effect=RuntimeError("HOLD_INTER_SUITE_CONTAINMENT")))
        with contextlib.redirect_stdout(io.StringIO()):
            status = self.module.parent(self.src, self.git, self.out, "M-201")
        self.assertEqual(status, 2)
        manifest = json.loads((self.out / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(manifest["suites"]), 1)
        self.assertEqual(manifest["suites"][0]["state"], "INCOMPLETE")


if __name__ == "__main__":
    unittest.main()
