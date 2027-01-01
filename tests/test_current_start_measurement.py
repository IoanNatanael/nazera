"""NZ653 actual disposable lock and read-only no-listener qualification."""
import json
import os
from pathlib import Path
import tempfile
import subprocess
import sys
import unittest
from unittest.mock import patch

from tools.operator_rehearsal import current_start_measurement as probe

ROOT = Path(__file__).resolve().parents[1]
HEADER = "  sl  local_address rem_address st tx_queue\n"


def observed():
    return {
        "uid": 1000, "euid": 1000, "namespace": "net:[200]",
        "status": "NoNewPrivs:\t1\nCapEff:\t0000000000000000\n",
        "devices": "Inter-| Receive | Transmit\nface | counters\nlo: " + "0 " * 16 + "\n",
        "ipv4_route": "Iface Destination Gateway\n",
        "ipv6_route": "00000000000000000000000000000000 00 "
                      "00000000000000000000000000000000 00 "
                      "00000000000000000000000000000000 ffffffff 00000001 00000000 00200200 lo\n",
        "ipv4_fib": "", "ipv6_addr": "",
        "tcp": HEADER, "tcp6": HEADER,
    }


class ReadOnlyParsingTests(unittest.TestCase):
    def test_port_snapshot_strict_numeric_both_families(self):
        self.assertTrue(probe.port_snapshot(HEADER, HEADER))
        row = "0: 0100007F:2245 00000000:0000 0A rest\n"
        self.assertFalse(probe.port_snapshot(HEADER + row, HEADER))
        v6 = "0: " + "0" * 32 + ":2245 " + "0" * 32 + ":0000 0A rest\n"
        self.assertFalse(probe.port_snapshot(HEADER, HEADER + v6))
        for bad in ("", "garbage\n", HEADER + "0: invalid:\n"):
            with self.assertRaises((ValueError, probe.Hold)):
                probe.port_snapshot(bad, HEADER)

    def test_namespace_reject_wrong_uid_same_namespace_caps_traffic_routes(self):
        baseline = observed()
        result = probe._namespace_eval(baseline, "net:[100]", 1000)
        self.assertEqual(result["namespace"], "ISOLATED_TRANSIENT_SNAPSHOT")
        self.assertEqual(result["loopback"], "HOLD_NO_CONFIGURED_LOOPBACK_ADDRESS_OBSERVED")
        for key, value in (
            ("uid", 0), ("euid", 0), ("namespace", "net:[100]"),
            ("status", "NoNewPrivs:\t0\nCapEff:\t0000000000000000\n"),
            ("status", "NoNewPrivs:\t1\nCapEff:\t0000000000000001\n"),
            ("devices", baseline["devices"] + "eth0: " + "0 " * 16),
            ("devices", baseline["devices"].replace("lo: 0", "lo: 1")),
            ("ipv4_route", "Iface Destination Gateway\neth0 00000000 0100000A\n"),
            ("ipv6_route", baseline["ipv6_route"].replace("00200200", "00000001")),
            ("tcp", HEADER + "0: 0100007F:2245 00000000:0000 0A rest\n"),
        ):
            with self.subTest(key=key):
                bad = dict(baseline, **{key: value})
                with self.assertRaises((ValueError, probe.Hold)):
                    probe._namespace_eval(bad, "net:[100]", 1000)

    def test_configured_loopback_not_functional_claim(self):
        obj = observed()
        obj["ipv4_fib"] = "127.0.0.1 /32 host LOCAL"
        result = probe._namespace_eval(obj, "net:[100]", 1000)
        self.assertEqual(result["loopback"], "ADDRESS_OBSERVED_FUNCTION_NOT_TESTED")
        self.assertEqual(result["lifetime"], "CHILD_EXITED_NOT_REUSABLE")

    def test_audit_denial(self):
        for event, args in (
            ("socket.__new__", ()), ("socket.bind", ()), ("socket.connect", ()),
            ("os.system", ()), ("urllib.Request", ()), ("import", ("credentials",)),
            ("import", ("app",)), ("import", ("storage_paths",)),
        ):
            with self.subTest(event=event), self.assertRaises(PermissionError):
                probe._deny_effects(event, args)


@unittest.skipUnless(os.name == "posix" and os.geteuid() != 0, "nonroot fixture")
class ActualHostTests(unittest.TestCase):
    def test_actual_lock_owner_and_cleanup(self):
        # Actual directories and second process flock attempts; never the
        # product profile. Independently ensure no leftover fresh root.
        before = set(Path("/tmp").glob("nazera-nz653-*"))
        result = probe.profile_observation()
        self.assertEqual(result["locks"], "TWO_LOCKS_HELD_COMPETING_PROCESS_REFUSED")
        self.assertEqual(result["cleanup"], "VERIFIED_REMOVED")
        self.assertEqual(set(Path("/tmp").glob("nazera-nz653-*")), before)

    def test_actual_namespace_if_supported_still_never_operational(self):
        result = probe.namespace_observation()
        if result["namespace"] == "ISOLATED_TRANSIENT_SNAPSHOT":
            self.assertEqual(result["lifetime"], "CHILD_EXITED_NOT_REUSABLE")
            self.assertEqual(result["port"], "8773_EMPTY_NAMESPACE_SNAPSHOT")
            self.assertIn(result["loopback"], ("HOLD_NO_CONFIGURED_LOOPBACK_ADDRESS_OBSERVED",
                                               "ADDRESS_OBSERVED_FUNCTION_NOT_TESTED"))
        else:
            self.assertTrue(result["namespace"].startswith("HOLD_"))
            self.assertEqual(result["egress"], "NOT_PROVEN")

    def test_invalid_source_stops_before_profile_or_namespace(self):
        with tempfile.TemporaryDirectory(prefix="nz653-test-") as name:
            folder = Path(name)
            source = folder / "source"
            source.mkdir()
            manifest = folder / "manifest.json"
            manifest.write_text("{}")
            with patch.object(probe, "_requirements", return_value=True), \
                 patch.object(probe, "profile_observation", side_effect=AssertionError("profile")) as profile, \
                 patch.object(probe, "namespace_observation", side_effect=AssertionError("namespace")) as ns:
                result = probe.measure(str(source), str(manifest))
            self.assertEqual(result["source"], "HOLD_EXACT_PACKAGE_BYTES")
            self.assertEqual(result["status"], "HOLD_CURRENT_START")
            self.assertFalse(result["operational_authority"])
            profile.assert_not_called()
            ns.assert_not_called()

    def test_no_live_authority_even_if_every_snapshot_positive(self):
        # The production guard intentionally refuses any already-imported
        # product runtime. Isolate this oracle from unrelated test modules
        # without modifying the forbidden import set or production decision.
        body = """
import json, sys
from unittest.mock import patch
sys.path.insert(0, sys.argv[1])
from tools.operator_rehearsal import current_start_measurement as probe
header = "  sl  local_address rem_address st tx_queue\\n"
with patch.object(probe, "_requirements", return_value=True), \
     patch.object(probe, "source_observation", return_value="MATCH_PINNED_773_FILES"), \
     patch.object(probe, "read_proc", return_value=header), \
     patch.object(probe, "profile_observation", return_value={"cleanup":"VERIFIED_REMOVED"}), \
     patch.object(probe, "namespace_observation", return_value={
         "namespace": "ISOLATED_TRANSIENT_SNAPSHOT",
         "loopback": "ADDRESS_OBSERVED_FUNCTION_NOT_TESTED"}):
    result = probe.measure("/unused", "/unused-manifest")
print(json.dumps(result))
"""
        child = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", body, str(ROOT)],
                               cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True,
                               text=True, timeout=10,
                               env={"LC_ALL": "C", "PATH": os.defpath})
        self.assertEqual(child.returncode, 0, child.stderr)
        result = json.loads(child.stdout)
        self.assertEqual(result["status"], "HOLD_CURRENT_START")
        self.assertEqual(result["listener"], "NOT_CREATED")
        self.assertEqual(result["consent"], "NO_LIVE_START_CONSENT")
        self.assertEqual(result["expiry"], "NO_LIVE_SESSION_ISSUED")
        self.assertFalse(result["operational_authority"])


if __name__ == "__main__":
    unittest.main()
