"""Actual POSIX refusal and test-harness effect fence, no simulated native success."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from tools.operator_rehearsal import observe_native_fixture_v2 as harness

SCRIPT = Path(harness.__file__).resolve()


class HarnessTests(unittest.TestCase):
    def invoke(self, *args):
        return subprocess.run([sys.executable, "-I", "-S", "-B", str(SCRIPT), *args],
                              env={"PATH": os.defpath}, capture_output=True, timeout=10)

    def test_default_off_without_any_fixture(self):
        p = self.invoke()
        self.assertEqual(p.returncode, 3)
        r = json.loads(p.stdout)
        self.assertEqual((r["fixture"],r["windows_native"],r["startup"]),("OFF","NOT_RUN","NOT_STARTED"))
        self.assertFalse(r["operational_authority"] or r["native_start_authorized"])

    @unittest.skipUnless(os.name == "posix", "actual non-Windows refusal")
    def test_explicit_flag_on_linux_refuses_without_fixture(self):
        p = self.invoke(harness.FLAG)
        self.assertEqual(p.returncode, 3)
        r = json.loads(p.stdout)
        self.assertEqual(r["fixture"],"HOLD_REQUIRE_FRESH_RESTRICTED_ISOLATED_WINDOWS_PROCESS")
        self.assertEqual(r["windows_native"],"NOT_RUN")
        self.assertFalse(r["operational_authority"] or r["native_start_authorized"])

    def test_direct_imported_calls_refuse_before_runtime_or_audit(self):
        before = set(sys.modules)
        with patch.object(harness, "_runtime_ready", side_effect=AssertionError("runtime reached")) as runtime, \
             patch.object(harness.sys, "addaudithook", side_effect=AssertionError("audit reached")) as audit:
            with self.assertRaisesRegex(harness._InvocationHold, "^HOLD_REQUIRE_STANDALONE_FIXTURE_PROCESS$"):
                harness._native_fixture_run()
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(harness.main([harness.FLAG]), 3)
            report = json.loads(out.getvalue())
            self.assertEqual(report["fixture"], "HOLD_REQUIRE_STANDALONE_FIXTURE_PROCESS")
            self.assertEqual(report["windows_native"], "NOT_RUN")
            runtime.assert_not_called(); audit.assert_not_called()
        self.assertFalse(harness._run_once._spent)
        self.assertFalse(hasattr(harness, "_selected_fixture"))
        self.assertFalse({"storage_paths","profile_guard","execution_authority"} & (set(sys.modules)-before))

    def test_actual_invocation_guard_consumes_even_refused_attempt(self):
        # Pure denied-path regression: deliberately emulate only module name,
        # force actual runtime admission false, never emulate Windows success.
        one = harness._OneUse()
        with patch.object(harness, "__name__", "__main__"), \
             patch.object(harness, "_run_once", one), \
             patch.object(harness, "_runtime_ready", return_value=False) as runtime, \
             patch.object(harness.sys, "addaudithook", side_effect=AssertionError("audit reached")) as audit:
            with self.assertRaisesRegex(harness._InvocationHold, "^HOLD_REQUIRE_FRESH_RESTRICTED_ISOLATED_WINDOWS_PROCESS$"):
                harness._native_fixture_run()
            with self.assertRaisesRegex(harness._InvocationHold, "^HOLD_FIXTURE_INVOCATION_ALREADY_ATTEMPTED$"):
                harness._native_fixture_run()
            runtime.assert_called_once_with();audit.assert_not_called()

    def test_no_path_input_and_no_effects(self):
        p = self.invoke("--profile", "synthetic")
        self.assertEqual(p.returncode, 2)
        for event in ("socket.__new__", "socket.bind", "socket.connect", "subprocess.Popen",
                      "os.system", "os.startfile", "os.exec", "urllib.Request"):
            with self.assertRaises(PermissionError):harness._deny_effects(event, ())
        harness._deny_effects("ctypes.dlopen", ())
