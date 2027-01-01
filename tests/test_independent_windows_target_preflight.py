"""NZ718 source parity and target-measurement seam; no claimed native Win32 proof."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.operator_rehearsal import independent_windows_target_preflight as current
from tools.operator_rehearsal import current_windows_target_preflight as legacy
from tools.operator_rehearsal import current_install_preflight as check

COMMIT="1"*40
TREE="2"*40
ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"tools/operator_rehearsal/independent_windows_target_preflight.py"


class IndependentPreflightTests(unittest.TestCase):
    def setUp(self):
        parent=Path(self.enterContext(tempfile.TemporaryDirectory(prefix="nz718-"))).resolve()
        self.source=parent/"source";self.source.mkdir()
        self.file=self.source/"leaf.txt";self.file.write_bytes(b"synthetic\n")
        self.manifest=parent/"manifest.json"
        self.meta={"version":1,"commit":COMMIT,"tree":TREE,"files":[
            {"path":"leaf.txt","size":10,"sha256":hashlib.sha256(b"synthetic\n").hexdigest()}]}
        self.digest=self.write_manifest()
        self.enterContext(patch.object(legacy,"_runtime_ok",return_value=True))
        self.enterContext(patch.object(legacy,"_windows",return_value=False))

    def write_manifest(self):
        raw=json.dumps(self.meta,separators=(",",":")).encode()
        self.manifest.write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    def measure(self,commit=COMMIT,tree=TREE,digest=None,source=None,manifest=None):
        return current.measure(str(source or self.source),str(manifest or self.manifest),
                               commit,tree,self.digest if digest is None else digest)

    def assert_hold(self,result):
        self.assertEqual(result["status"],"HOLD_CURRENT_START")
        self.assertEqual(result["rc3"],"HOLD_NO_LIVE_QUALIFICATION")
        self.assertFalse(result["operational_authority"])
        self.assertEqual(result["startup"],"NOT_STARTED")
        self.assertEqual(result["listener"],"NOT_CREATED")

    def test_exact_verified_native_ports_and_historical_pin_unchanged(self):
        self.assertTrue(current._local_parity())
        self.assertIs(current._verified_ports()[0],legacy)
        self.assertEqual((legacy.PIN,legacy.TREE,legacy.MANIFEST_SHA256,legacy.COUNT),current.LEGACY_ID)

    def test_actual_synthetic_manifest_and_inventory_match_non_windows(self):
        with patch.object(legacy,"_native_observations",side_effect=AssertionError("native")) as native:
            r=self.measure()
        native.assert_not_called();self.assert_hold(r)
        self.assertEqual((r["source"],r["source_files"]),("MATCH_INDEPENDENT_PINNED_SOURCE",1))
        self.assertEqual(r["windows_target"],"NOT_RUN_WINDOWS_NATIVE_TARGET_REQUIRED")
        self.assertEqual(self.file.read_bytes(),b"synthetic\n")

    def test_independent_pins_required_before_verifier_or_source(self):
        for bad in ("", "0"*40, "A"*40, "private path"):
            with patch.object(current,"_verified_ports",side_effect=AssertionError("verifier")) as ports:
                r=self.measure(commit=bad)
            ports.assert_not_called();self.assert_hold(r)
            self.assertEqual(r["source"],"HOLD_INDEPENDENT_PINS_REQUIRED")
            self.assertNotIn("source_commit",r)

    def test_hash_and_commit_tree_mismatch_before_scanning(self):
        with patch.object(check,"inspect_distribution",side_effect=AssertionError("source scan")) as scan:
            r=self.measure(digest="3"*64)
            self.assertEqual(r["source"],"HOLD_MANIFEST_SHA256_MISMATCH")
            for pins in ({"tree":"4"*40},{"commit":"5"*40}):
                r=self.measure(**pins)
                self.assertEqual(r["source"],"HOLD_INDEPENDENT_COMMIT_TREE_MISMATCH")
            scan.assert_not_called()

    def test_wrong_bytes_missing_extra_and_case_alias_refused(self):
        self.file.write_bytes(b"synthetic!")
        self.assertEqual(self.measure()["source"],"HOLD_EXACT_PACKAGE_BYTES_OR_INVENTORY")
        self.file.unlink()
        self.assertEqual(self.measure()["source"],"HOLD_EXACT_PACKAGE_BYTES_OR_INVENTORY")
        self.file.write_bytes(b"synthetic\n")
        extra=self.source/"extra.txt";extra.write_bytes(b"x")
        self.assertEqual(self.measure()["source"],"HOLD_EXACT_PACKAGE_BYTES_OR_INVENTORY")
        extra.unlink()
        self.meta["files"].append(dict(self.meta["files"][0],path="LEAF.TXT"))
        self.assertEqual(self.measure(digest=self.write_manifest())["source"],"HOLD_EXACT_PACKAGE_BYTES_OR_INVENTORY")

    def test_symlink_hardlink_and_reparse_refusal(self):
        outside=self.source.parent/"outside.txt";outside.write_bytes(b"synthetic\n")
        self.file.unlink()
        if os.name=="posix":
            self.file.symlink_to(outside)
            self.assertEqual(self.measure()["source"],"HOLD_EXACT_PACKAGE_BYTES_OR_INVENTORY")
            self.file.unlink();os.link(outside,self.file)
            self.assertEqual(self.measure()["source"],"HOLD_EXACT_PACKAGE_BYTES_OR_INVENTORY")
            self.file.unlink()
        self.file.write_bytes(b"synthetic\n")
        # Inject only the reparse classification for the exact existing leaf;
        # no native Windows run or favorable replacement of source verification.
        original=check._ordinary; inode=self.file.stat().st_ino
        with patch.object(check,"_ordinary",side_effect=lambda st: original(st) and st.st_ino!=inode):
            self.assertEqual(self.measure()["source"],"HOLD_EXACT_PACKAGE_BYTES_OR_INVENTORY")

    def test_separate_verifier_and_external_manifest_required(self):
        with patch.object(check,"inspect_distribution",side_effect=AssertionError("source scan")) as scan:
            r=self.measure(source=ROOT)
            self.assertEqual(r["source"],"HOLD_SEPARATE_VERIFIER_AND_SOURCE_REQUIRED")
            r=self.measure(manifest=self.file)
            self.assertEqual(r["source"],"HOLD_EXACT_PACKAGE_BYTES_OR_INVENTORY")
            scan.assert_not_called()

    def test_local_verifier_drift_and_runtime_gate_before_source(self):
        with patch.object(current,"_local_parity",return_value=False), \
             patch.object(current,"_source",side_effect=AssertionError("source")) as source:
            self.assertEqual(self.measure()["verifier"],"HOLD_LOCAL_SOURCE_OR_CACHE_DRIFT")
            source.assert_not_called()
        with patch.object(legacy,"_runtime_ok",return_value=False), \
             patch.object(current,"_source",side_effect=AssertionError("source")) as source:
            self.assertTrue(self.measure()["runtime"].startswith("HOLD_"));source.assert_not_called()

    def test_native_paths_excluded_and_success_still_hold_with_recheck(self):
        with patch.object(legacy,"_windows",return_value=True), \
             patch.object(legacy,"_source_paths_safe",return_value=False), \
             patch.object(current,"_source",side_effect=AssertionError("source")) as source:
            self.assertEqual(self.measure()["source"],"HOLD_SOURCE_PATH_OVERLAPS_OR_CANNOT_EXCLUDE_REAL_PROFILE")
            source.assert_not_called()
        ready={"token_elevation":"CURRENT_PROCESS_NOT_ELEVATED","interactive_console":"ACTUAL_CONSOLE_HANDLES_MATCH",
               "source_handle_dacl":"SOURCE_DACL_NOT_EXACT_PRIVATE_PROFILE_NOT_MEASURED",
               "port":"TCP_8773_NOT_PRESENT_NUMERIC_SNAPSHOT"}
        with patch.object(legacy,"_windows",return_value=True), \
             patch.object(legacy,"_source_paths_safe",return_value=True), \
             patch.object(legacy,"_native_observations",return_value=ready), \
             patch.object(current,"_source",wraps=current._source) as source:
            r=self.measure();self.assertEqual(source.call_count,2)
        self.assert_hold(r);self.assertEqual(r["windows_target"],ready)
        self.assertTrue(r["next"].startswith("SEPARATE_APPROVAL"))
        def drift(_):self.file.write_bytes(b"synthetic!");return ready
        with patch.object(legacy,"_windows",return_value=True), \
             patch.object(legacy,"_source_paths_safe",return_value=True), \
             patch.object(legacy,"_native_observations",side_effect=drift):
            r=self.measure()
        self.assert_hold(r);self.assertEqual(r["source"],"HOLD_SOURCE_CHANGED_DURING_NATIVE_OBSERVATION")
        self.assertIsNone(r["source_files"])

    def test_audit_windows_commandline_shape_only_and_no_linux_child(self):
        root=r"C:\Windows";cwd=r"C:\WINDOWS\System32";exe=cwd+r"\netstat.exe"
        values=(None,subprocess.list2cmdline([exe,"-an"]),cwd,{"SystemRoot":root})
        with self.assertRaises(PermissionError):current._audit(legacy,"subprocess.Popen",values)
        with patch.object(legacy,"_windows",return_value=True):
            current._audit(legacy,"subprocess.Popen",values)
            for bad in ((None,subprocess.list2cmdline([exe,"-a"]),cwd,{"SystemRoot":root}),
                        (None,subprocess.list2cmdline([exe,"-an"]),r"C:\else",{"SystemRoot":root}),
                        (None,subprocess.list2cmdline([exe,"-an"]),cwd,{"SystemRoot":root,"OTHER":"x"})):
                with self.assertRaises(PermissionError):current._audit(legacy,"subprocess.Popen",bad)
        with self.assertRaises(PermissionError):current._audit(legacy,"socket.connect",())

    @unittest.skipUnless(os.name=="posix","actual Linux CLI; no native Windows probe in test")
    def test_cli_requires_explicit_pins_and_preserves_rc3_hold(self):
        args=[sys.executable,"-I","-S","-B",str(SCRIPT),"--distribution",str(self.source),
              "--manifest",str(self.manifest)]
        bad=subprocess.run(args,env={"PATH":os.defpath},capture_output=True,timeout=10)
        self.assertEqual(bad.returncode,2)
        good=subprocess.run(args+["--commit",COMMIT,"--tree",TREE,"--manifest-sha256",self.digest],
                            env={"PATH":os.defpath},capture_output=True,timeout=10)
        self.assertEqual(good.returncode,3);r=json.loads(good.stdout)
        self.assert_hold(r);self.assertEqual(r["source"],"MATCH_INDEPENDENT_PINNED_SOURCE")
        self.assertNotIn(str(self.source),good.stdout.decode())


if __name__=="__main__":unittest.main()
