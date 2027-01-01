"""NZ656 Windows ABI boundary logic, not Windows-native qualification."""
from contextlib import contextmanager
import ctypes
import os
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch

from tools.operator_rehearsal import current_windows_target_preflight as check


class WindowsLogicTests(unittest.TestCase):
    def test_exact_pins_and_platform_refusal(self):
        self.assertTrue(check._local_parity())
        self.assertEqual(len(check.LOCAL_PINS), 7)
        with patch.object(check, "_runtime_ok", return_value=True), \
             patch.object(check, "_source", return_value="MATCH_PINNED_782_FILES"), \
             patch.object(check, "_windows", return_value=False), \
             patch.object(check, "_native_observations", side_effect=AssertionError("native")) as native:
            result = check.measure("/unused", "/unused-manifest")
        native.assert_not_called()
        self.assertEqual(result["status"], "HOLD_CURRENT_START")
        self.assertEqual(result["windows_target"], "NOT_RUN_WINDOWS_NATIVE_TARGET_REQUIRED")
        self.assertFalse(result["operational_authority"])

    def test_invalid_source_stops_before_native_observations(self):
        with tempfile.TemporaryDirectory(prefix="nz656-") as name:
            parent = Path(name)
            source, manifest = parent / "source", parent / "manifest.json"
            source.mkdir()
            manifest.write_bytes(b"{}")
            with patch.object(check, "_runtime_ok", return_value=True), \
                 patch.object(check, "_windows", return_value=True), \
             patch.object(check, "_source_paths_safe", return_value=True), \
                 patch.object(check, "_native_observations", side_effect=AssertionError("native")) as native:
                result = check.measure(str(source), str(manifest))
            native.assert_not_called()
            self.assertEqual(result["source"], "HOLD_EXACT_PACKAGE_BYTES")
            self.assertEqual(result["status"], "HOLD_CURRENT_START")

    def test_paths_exclude_real_windows_profiles_lexically(self):
        with patch.dict(os.environ, {"LOCALAPPDATA": r"C:\Users\Synthetic\AppData\Local"}):
            self.assertTrue(check._source_paths_safe(r"C:\SyntheticSource", r"C:\Manifest\source.json"))
            for directory, manifest in (
                (r"C:\Users\Synthetic\AppData\Local\NAZERA", r"C:\Manifest\source.json"),
                (r"c:\users\synthetic\appdata\local\researchstudioai\child", r"C:\Manifest\source.json"),
                (r"C:\Users\Synthetic\AppData", r"C:\Manifest\source.json"),
                (r"C:\SyntheticSource", r"C:\Users\Synthetic\AppData\Local\NAZERA\manifest.json"),
            ):
                self.assertFalse(check._source_paths_safe(directory, manifest))

    def test_fake_token_elevation_abi_reads_only(self):
        calls = []
        def verify(handle, info, value, size, returned):
            self.assertEqual((handle, info, size), (-4, 20, ctypes.sizeof(ctypes.c_uint32)))
            ctypes.cast(returned, ctypes.POINTER(ctypes.c_uint32))[0] = size
            ctypes.cast(value, ctypes.POINTER(ctypes.c_uint32))[0] = calls[-1]
            return True
        native = types.SimpleNamespace(DWORD=ctypes.c_uint32, c=ctypes, token_info=verify,
                                       checked=lambda ok: self.assertTrue(ok))
        for value in (0, 1, 2):
            calls.append(value)
            if value == 2:
                with self.assertRaises(check.Hold):
                    check._elevation(native)
            else:
                self.assertEqual(check._elevation(native), bool(value))

    def test_elevated_short_circuits_every_remaining_native_operation(self):
        fake = types.ModuleType("tools.restricted_demo.native")
        with patch.dict("sys.modules", {"tools.restricted_demo.native": fake}), \
             patch.object(check, "_elevation", return_value=True), \
             patch.object(check, "_console", side_effect=AssertionError("console")) as console, \
             patch.object(check, "_source_directory", side_effect=AssertionError("directory")) as source, \
             patch.object(check, "_port_snapshot", side_effect=AssertionError("port")) as port:
            result = check._native_observations("/unused")
        self.assertEqual(result["token_elevation"], "HOLD_ELEVATED_PROCESS")
        console.assert_not_called()
        source.assert_not_called()
        port.assert_not_called()

    def test_source_handle_inspects_only_exact_source_directory(self):
        with tempfile.TemporaryDirectory(prefix="nz656-") as temp:
            path = Path(temp).resolve()
            before = list(path.iterdir())
            calls = []
            sentinel = object()
            @contextmanager
            def handle(actual):
                self.assertEqual(actual, path)
                calls.append("open")
                try:
                    yield sentinel
                finally:
                    calls.append("close")
            def private(held):
                self.assertIs(held, sentinel)
                calls.append("read")
                return False
            fake = types.SimpleNamespace(locked=handle, private=private)
            result = check._source_directory(fake, str(path))
            self.assertEqual(result, "SOURCE_DACL_NOT_EXACT_PRIVATE_PROFILE_NOT_MEASURED")
            self.assertEqual(list(path.iterdir()), before)
            self.assertEqual(calls, ["open", "read", "close"])

    def test_port_parser_reused_without_historical_launch(self):
        fake = object()
        observations = (
            (b"TCP 127.0.0.1:8000 0.0.0.0:0 LISTENING\r\n",
             "TCP_8773_NOT_PRESENT_NUMERIC_SNAPSHOT"),
            (b"TCP [::]:8773 [::]:0 LISTENING\r\n", "HOLD_TCP_8773_OCCUPIED"),
            (b"TCP 127.0.0.1:invalid 0.0.0.0:0 LISTENING\r\n", "HOLD_TCP_TABLE_UNREADABLE"),
            (b"TCP 127.0.0.1:99999 0.0.0.0:0 LISTENING\r\n", "HOLD_TCP_TABLE_UNREADABLE"),
            (b"TCP hostname:8000 0.0.0.0:0 LISTENING\r\n", "HOLD_TCP_TABLE_UNREADABLE"),
            (b"TCP [fe80::1%12]:8000 [::]:0 LISTENING\r\n", "TCP_8773_NOT_PRESENT_NUMERIC_SNAPSHOT"),
        )
        for raw, expected in observations:
            with self.subTest(raw=raw), \
                 patch.object(check, "_system_directory", return_value=(Path("/system"), Path("/system/System32"))), \
                 patch.object(check, "_fixed_netstat", return_value=raw):
                self.assertEqual(check._port_snapshot(fake), expected)

    def test_fake_complete_windows_observations_still_not_authority(self):
        fake = types.ModuleType("tools.restricted_demo.native")
        with patch.dict("sys.modules", {"tools.restricted_demo.native": fake}), \
             patch.object(check, "_runtime_ok", return_value=True), \
             patch.object(check, "_source", return_value="MATCH_PINNED_782_FILES"), \
             patch.object(check, "_windows", return_value=True), \
             patch.object(check, "_source_paths_safe", return_value=True), \
             patch.object(check, "_elevation", return_value=False), \
             patch.object(check, "_console", return_value=True), \
             patch.object(check, "_source_directory", return_value="EXACT_OWNER_PRIVATE_DACL_ON_SOURCE_ONLY"), \
             patch.object(check, "_port_snapshot", return_value="TCP_8773_NOT_PRESENT_NUMERIC_SNAPSHOT"):
            result = check.measure("/unused", "/unused-manifest")
        self.assertFalse(result["operational_authority"])
        self.assertTrue(result["status"].startswith("HOLD_"))
        target = result["windows_target"]
        self.assertEqual(target["interactive_console"], "ACTUAL_CONSOLE_HANDLES_MATCH")
        self.assertEqual(target["fresh_profile_dacl_owner_lock"], "NOT_CREATED_NOT_MEASURED")
        self.assertEqual(target["egress_and_loopback"], "NOT_PROVEN")
        self.assertEqual(result["listener"], "NOT_CREATED")

    def test_native_observation_source_drift_never_matches(self):
        with patch.object(check, "_runtime_ok", return_value=True), \
             patch.object(check, "_source", side_effect=["MATCH_PINNED_782_FILES", "HOLD_EXACT_PACKAGE_BYTES"]), \
             patch.object(check, "_windows", return_value=True), \
             patch.object(check, "_source_paths_safe", return_value=True), \
             patch.object(check, "_native_observations", return_value={"port": "snapshot"}):
            result = check.measure("/unused", "/unused-manifest")
        self.assertEqual(result["source"], "HOLD_SOURCE_CHANGED_DURING_NATIVE_OBSERVATION")
        self.assertFalse(result["operational_authority"])

    def test_audit_denial_no_runtime_import_or_socket(self):
        for event, args in (
            ("socket.__new__", ()), ("socket.bind", ()), ("socket.connect", ()),
            ("os.system", ()), ("urllib.Request", ()), ("import", ("credentials",)),
            ("import", ("app",)), ("import", ("storage_paths",)),
            ("import", ("project_file_import_rehearsal",)),
        ):
            with self.subTest(event=event), self.assertRaises(PermissionError):
                check._deny_effects(event, args)


if __name__ == "__main__":
    unittest.main()
