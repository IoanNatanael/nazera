"""Current exact package wrapper; no Windows-native claim from mocks."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.operator_rehearsal import current_windows_preflight_nz695 as current
from tools.operator_rehearsal import current_windows_target_preflight as legacy

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"tools/operator_rehearsal/current_windows_preflight_nz695.py"

READY_OBSERVATIONS={
    "token_elevation":"CURRENT_PROCESS_NOT_ELEVATED",
    "interactive_console":"ACTUAL_CONSOLE_HANDLES_MATCH",
    "source_handle_dacl":"SOURCE_DACL_NOT_EXACT_PRIVATE_PROFILE_NOT_MEASURED",
    "port":"TCP_8773_NOT_PRESENT_NUMERIC_SNAPSHOT",
    "fresh_profile_dacl_owner_lock":"NOT_CREATED_NOT_MEASURED",
    "egress_and_loopback":"NOT_PROVEN",
    "clean_browser":"NOT_STARTED_NOT_MEASURED",
}


class CurrentWrapperTests(unittest.TestCase):
    def test_exact_current_and_historical_verifier_pins_distinct(self):
        self.assertTrue(current._wrapper_parity())
        self.assertIs(current._verified_legacy(),legacy)
        self.assertEqual((legacy.PIN,legacy.TREE,legacy.MANIFEST_SHA256,legacy.COUNT),
                         (current.LEGACY_PIN,current.LEGACY_TREE,current.LEGACY_MANIFEST,782))
        self.assertNotEqual(current.PIN,legacy.PIN)
        self.assertEqual(current.COUNT,887)
        self.assertEqual(current.PIN,"75ac309f53a69908c18d38d58687d376f6ddc1a7")

    def test_local_source_drift_refuses_before_source_or_native(self):
        with patch.object(current,"_wrapper_parity",return_value=False), \
             patch.object(current,"_source",side_effect=AssertionError("source")) as source, \
             patch.object(legacy,"_native_observations",side_effect=AssertionError("native")) as native:
            result=current.measure("/unused","/manifest")
        self.assertEqual(result["verifier"],"HOLD_LOCAL_SOURCE_OR_CACHE_DRIFT")
        source.assert_not_called();native.assert_not_called()

    def test_runtime_prerequisites_reused(self):
        with patch.object(legacy,"_runtime_ok",return_value=False), \
             patch.object(current,"_source",side_effect=AssertionError("source")) as source:
            result=current.measure("/unused","/manifest")
        self.assertTrue(result["runtime"].startswith("HOLD_"))
        source.assert_not_called()
        self.assertFalse(result["operational_authority"])

    def test_linux_match_does_not_call_windows(self):
        with patch.object(legacy,"_runtime_ok",return_value=True), \
             patch.object(legacy,"_windows",return_value=False), \
             patch.object(current,"_source",return_value="MATCH_PINNED_887_FILES"), \
             patch.object(legacy,"_native_observations",side_effect=AssertionError("native")) as native:
            result=current.measure("/unused","/manifest")
        self.assertEqual(result["source"],"MATCH_PINNED_887_FILES")
        self.assertEqual(result["windows_target"],"NOT_RUN_WINDOWS_NATIVE_TARGET_REQUIRED")
        self.assertEqual(result["status"],"HOLD_CURRENT_START")
        native.assert_not_called()

    def test_bad_manifest_or_legacy_manifest_not_accepted(self):
        with tempfile.TemporaryDirectory(prefix="nz695-test-") as name:
            folder=Path(name);source=folder/"source";source.mkdir()
            manifest=folder/"manifest.json";manifest.write_text("{}")
            with patch.object(legacy,"_runtime_ok",return_value=True), \
                 patch.object(legacy,"_windows",return_value=False), \
                 patch.object(legacy,"_native_observations",side_effect=AssertionError("native")) as native:
                result=current.measure(str(source),str(manifest))
            native.assert_not_called()
            self.assertEqual(result["source"],"HOLD_EXACT_PACKAGE_BYTES")

    def test_windows_profile_path_exclusion_before_current_source(self):
        with patch.object(legacy,"_runtime_ok",return_value=True), \
             patch.object(legacy,"_windows",return_value=True), \
             patch.object(legacy,"_source_paths_safe",return_value=False), \
             patch.object(current,"_source",side_effect=AssertionError("source")) as source, \
             patch.object(legacy,"_native_observations",side_effect=AssertionError("native")) as native:
            result=current.measure("C:/profile","C:/manifest")
        source.assert_not_called();native.assert_not_called()
        self.assertEqual(result["source"],"HOLD_SOURCE_PATH_OVERLAPS_OR_CANNOT_EXCLUDE_REAL_PROFILE")

    def test_complete_native_observations_still_hold_and_recheck(self):
        with patch.object(legacy,"_runtime_ok",return_value=True), \
             patch.object(legacy,"_windows",return_value=True), \
             patch.object(legacy,"_source_paths_safe",return_value=True), \
             patch.object(current,"_source",return_value="MATCH_PINNED_887_FILES") as source, \
             patch.object(legacy,"_native_observations",return_value=READY_OBSERVATIONS) as native:
            result=current.measure("C:/source","C:/manifest")
        native.assert_called_once_with("C:/source")
        self.assertEqual(source.call_count,2)
        self.assertTrue(result["status"].startswith("HOLD_"))
        self.assertEqual(result["listener"],"NOT_CREATED")
        self.assertEqual(result["windows_target"]["fresh_profile_dacl_owner_lock"],"NOT_CREATED_NOT_MEASURED")
        self.assertFalse(result["operational_authority"])

    def test_source_drift_during_native_returns_hold(self):
        with patch.object(legacy,"_runtime_ok",return_value=True), \
             patch.object(legacy,"_windows",return_value=True), \
             patch.object(legacy,"_source_paths_safe",return_value=True), \
             patch.object(current,"_source",side_effect=["MATCH_PINNED_887_FILES","HOLD_EXACT_PACKAGE_BYTES"]), \
             patch.object(legacy,"_native_observations",return_value=READY_OBSERVATIONS):
            result=current.measure("C:/source","C:/manifest")
        self.assertEqual(result["source"],"HOLD_SOURCE_CHANGED_DURING_NATIVE_OBSERVATION")
        self.assertFalse(result["operational_authority"])

    def test_next_action_is_precise_and_non_operational(self):
        cases=[
            ({"token_elevation":"HOLD_ELEVATED_PROCESS"},"RUN_IN_NON_ELEVATED_WINDOWS_CMD_AND_VERIFY_TOKEN"),
            ({"interactive_console":"HOLD_INTERACTIVE_CONSOLE_REQUIRED"},"RUN_IN_REAL_INTERACTIVE_WINDOWS_CMD"),
            ({"source_handle_dacl":"HOLD_SOURCE_DIRECTORY_HANDLE_OR_DACL_UNAVAILABLE"},"HOLD_SOURCE_DIRECTORY_READ_HANDLE_OR_DACL_OBSERVATION"),
            ({"port":"HOLD_TCP_8773_OCCUPIED"},"HOLD_TCP_8773_OCCUPIED_NO_AUTOMATIC_TERMINATION"),
            ({"port":"HOLD_NUMERIC_TCP_SNAPSHOT_UNAVAILABLE"},"HOLD_TCP_PORT_SNAPSHOT_UNAVAILABLE"),
            ({},"SEPARATE_APPROVAL_FOR_FRESH_PRIVATE_PROFILE_ISOLATION_LOOPBACK_BROWSER_AND_STOP_LIFECYCLE"),
        ]
        for change,expected in cases:
            self.assertEqual(current._next_native(dict(READY_OBSERVATIONS,**change)),expected)

    def test_actual_exact_package_cli_if_supplied(self):
        source=os.environ.get("NZ695_SOURCE");manifest=os.environ.get("NZ695_MANIFEST")
        if not source or not manifest:
            self.skipTest("explicit verified local package not supplied")
        result=subprocess.run([sys.executable,"-I","-S","-B",str(SCRIPT),
                               "--distribution",source,"--manifest",manifest],
                              cwd=ROOT,env={"PATH":os.defpath},stdin=subprocess.DEVNULL,
                              capture_output=True,text=True,timeout=20)
        self.assertEqual(result.returncode,3)
        data=json.loads(result.stdout)
        self.assertEqual(data["source"],"MATCH_PINNED_887_FILES")
        self.assertEqual(data["windows_target"],"NOT_RUN_WINDOWS_NATIVE_TARGET_REQUIRED")
        self.assertFalse(data["operational_authority"])


if __name__=="__main__":
    unittest.main()
