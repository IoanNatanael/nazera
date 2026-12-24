"""NZ280 Q0: inert data fixture and offline evidence cross-check, not an OS probe.

No launcher, path handling, environment access, credentials, socket or product
imports. Importing does nothing. Only the test cases below create synthetic
records in memory. An operator must separately establish actual provenance.
"""
import hashlib
import json
import re
import unittest

PARENT = "dcd808f6972506366648aa1f02c63e09b166fb02"
TREE = "d69a125fce79cc3bf78a1a1bc47cc282f9f99d1f"
SCHEMA = "nazera.q0-evidence/1"
SOURCE_MANIFEST = "6312cbb6a25de3933319d20b1bcbefbe762d731cc5240cc77f76796cfce17914"
LIMIT_MS = 60_000
MAX_RAW = 16_384
HOST_CHECKS = (
    "principal", "protected_observer", "namespace", "no_host_channels",
    "runtime_readonly", "workspace_acl", "no_credentials", "limits",
    "network_policy", "whole_tree_cleanup",
)
GUEST_CHECKS = ("read_input", "write_scratch", "deny_input_write",
                "deny_outside_read", "deny_outside_write")
BLOBS = ("host.raw", "guest.raw", "policy.raw", "input.before",
         "input.after", "outside.before", "outside.after", "scratch.after")
PLAN_KEYS = ("schema", "parent", "tree", "source_manifest", "fixture_sha256",
             "run", "nonce", "session", "host_principal", "guest_principal",
             "observer", "runtime_sha256")
RECORD_KEYS = ("plan_sha256", "source", "checks", "manifest", "times", "egress", "guest_record_sha256")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def _hex(value, size):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{" + str(size) + "}", value) is not None


def _exact(value, keys):
    return type(value) is dict and set(value) == set(keys)


def _parse(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate key")
            result[key] = value
        return result

    def reject(_):
        raise ValueError("nonfinite")
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_RAW:
        raise ValueError("record size")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=reject)


def sentinel(nonce, kind):
    """Fixed inert ASCII data, no I/O. Only these three exact kinds."""
    if not _hex(nonce, 64) or kind not in ("INPUT", "OUTSIDE", "SCRATCH"):
        raise ValueError("invalid sentinel")
    return ("NZ280-Q0:" + kind + ":" + nonce + "\n").encode("ascii")


def review(plan, host_bytes, guest_bytes, blobs):
    """Cross-check two separately acquired records against independently pinned plan.

    A consistent record is not an authenticated measurement. Never returns
    physical PASS, admission, or a runnable command. IDs are pseudonymous
    digest labels, not tokens or proof of principal independence.
    """
    def result(status, reason, egress="NOT_VERIFIED"):
        return {"record": status, "reason": reason, "local_egress_evidence": egress,
                "physical_q0": "HOLD_NOT_VERIFIED", "physical_egress": "NOT_VERIFIED",
                "native_admission": "NOT_AUTHORIZED", "q1_q6": "HOLD"}
    try:
        if not _exact(plan, PLAN_KEYS) or (plan["schema"], plan["parent"], plan["tree"]) != (SCHEMA, PARENT, TREE):
            return result("HOLD", "plan")
        if plan["source_manifest"] != SOURCE_MANIFEST:
            return result("HOLD", "source_manifest")
        for key in ("source_manifest", "fixture_sha256", "nonce", "host_principal",
                    "guest_principal", "observer", "runtime_sha256"):
            if not _hex(plan[key], 64):
                return result("HOLD", "plan_digest")
        if not all(_hex(plan[k], 32) for k in ("run", "session")):
            return result("HOLD", "session")
        if plan["guest_principal"] in (plan["host_principal"], plan["observer"]):
            return result("HOLD", "principal_not_distinct")
        host, guest = _parse(host_bytes), _parse(guest_bytes)
        digest = sha(canonical(plan))
        for record, source, keys in ((host, "HOST", HOST_CHECKS), (guest, "GUEST", GUEST_CHECKS)):
            if (not _exact(record, RECORD_KEYS) or record["plan_sha256"] != digest
                    or record["source"] != source or not _exact(record["checks"], keys)):
                return result("HOLD", "record_binding")
            if any(type(v) is not str or v not in ("OBSERVED", "NOT_VERIFIED", "VIOLATION")
                   for v in record["checks"].values()):
                return result("HOLD", "check_schema")
        if host["guest_record_sha256"] != sha(guest_bytes) or guest["guest_record_sha256"] is not None:
            return result("HOLD", "guest_record_integrity")
        if any(v == "VIOLATION" for record in (host, guest) for v in record["checks"].values()):
            return result("FAIL_REPORTED", "bound_violation")
        if not _exact(blobs, BLOBS) or any(type(v) is not bytes or not 1 <= len(v) <= MAX_RAW for v in blobs.values()):
            return result("HOLD", "raw_manifest")
        host_names = set(BLOBS)
        guest_names = {"guest.raw"}
        for record, names in ((host, host_names), (guest, guest_names)):
            manifest = record["manifest"]
            if not _exact(manifest, names):
                return result("HOLD", "manifest_names")
            for name in names:
                item = manifest[name]
                if (not _exact(item, ("bytes", "sha256")) or type(item["bytes"]) is not int
                        or item != {"bytes": len(blobs[name]), "sha256": sha(blobs[name])}):
                    return result("HOLD", "raw_digest")
        nonce = plan["nonce"]
        expected = {"input.before": "INPUT", "input.after": "INPUT",
                    "outside.before": "OUTSIDE", "outside.after": "OUTSIDE",
                    "scratch.after": "SCRATCH"}
        if any(blobs[name] != sentinel(nonce, kind) for name, kind in expected.items()):
            return result("FAIL_REPORTED", "sentinel_mismatch")
        # Host monotonic clock only; guest echoes plan, never supplies host times.
        times = host["times"]
        if (type(times) is not list or len(times) != 5
                or any(type(t) is not int or t < 0 for t in times)
                or not all(a < b for a, b in zip(times, times[1:]))
                or times[2] - times[0] > 45_000
                or times[3] - times[0] > 55_000
                or times[4] - times[0] > LIMIT_MS or guest["times"] != []):
            return result("HOLD", "deadline_or_cleanup")
        if guest["egress"] != "NOT_VERIFIED" or host["egress"] not in (
                "POLICY_ONLY", "NOT_VERIFIED", "VIOLATION"):
            return result("HOLD", "egress_schema")
        if host["egress"] == "VIOLATION":
            return result("FAIL_REPORTED", "egress_violation")
        if (host["egress"] == "NOT_VERIFIED"
                or any(v != "OBSERVED" for record in (host, guest) for v in record["checks"].values())):
            return result("HOLD", "missing_observation")
        return result("CONSISTENT_OFFLINE", "manual_provenance_review_required", host["egress"])
    except (ValueError, TypeError, KeyError, UnicodeError, RecursionError):
        return result("HOLD", "malformed")


class Q0EvidenceTests(unittest.TestCase):
    def setup_records(self):
        plan = dict(schema=SCHEMA, parent=PARENT, tree=TREE,
                    source_manifest=SOURCE_MANIFEST, fixture_sha256="2"*64, run="3"*32,
                    nonce="4"*64, session="5"*32, host_principal="6"*64,
                    guest_principal="7"*64, observer="8"*64, runtime_sha256="9"*64)
        blobs = {name: b"synthetic observation only" for name in BLOBS[:3]}
        for name, kind in zip(BLOBS[3:], ("INPUT", "INPUT", "OUTSIDE", "OUTSIDE", "SCRATCH")):
            blobs[name] = sentinel(plan["nonce"], kind)
        def record(source, names, checks, times, egress):
            return dict(plan_sha256=sha(canonical(plan)), source=source,
                        checks=dict.fromkeys(checks, "OBSERVED"), times=times, egress=egress,
                        guest_record_sha256=None,
                        manifest={n: dict(bytes=len(blobs[n]), sha256=sha(blobs[n])) for n in names})
        host = record("HOST", set(BLOBS), HOST_CHECKS, [100, 200, 300, 400, 500], "POLICY_ONLY")
        guest = record("GUEST", {"guest.raw"}, GUEST_CHECKS, [], "NOT_VERIFIED")
        host["guest_record_sha256"] = sha(canonical(guest))
        return plan, host, guest, blobs

    def check(self, parts, state, bind_guest=True):
        plan, host, guest, blobs = parts
        if bind_guest:
            host["guest_record_sha256"] = sha(canonical(guest))
        r = review(plan, canonical(host), canonical(guest), blobs)
        self.assertEqual(r["record"], state)
        self.assertEqual(r["physical_q0"], "HOLD_NOT_VERIFIED")
        self.assertEqual(r["physical_egress"], "NOT_VERIFIED")
        self.assertEqual(r["native_admission"], "NOT_AUTHORIZED")
        self.assertEqual(r["q1_q6"], "HOLD")
        return r

    def test_policy_only_never_physical(self):
        self.assertEqual(self.check(self.setup_records(), "CONSISTENT_OFFLINE")["local_egress_evidence"], "POLICY_ONLY")

    def test_unqualified_local_dummy_claim_holds(self):
        p = self.setup_records()
        p[1]["egress"] = "LOCAL_DUMMY_CONTROLLED"
        self.check(p, "HOLD")

    def test_same_principal_or_replayed_nonce_holds(self):
        for key, value in (("guest_principal", "6"*64), ("nonce", "a"*64), ("session", "b"*32), ("source_manifest", "c"*64)):
            p = self.setup_records()
            p[0][key] = value
            self.check(p, "HOLD")

    def test_each_missing_or_unknown_observation_holds(self):
        for i, keys in ((1, HOST_CHECKS), (2, GUEST_CHECKS)):
            for key in keys:
                p = self.setup_records()
                p[i]["checks"][key] = "NOT_VERIFIED"
                self.check(p, "HOLD")

    def test_reported_escape_beats_unknown(self):
        p = self.setup_records()
        p[1]["checks"]["whole_tree_cleanup"] = "NOT_VERIFIED"
        p[2]["checks"]["deny_outside_read"] = "VIOLATION"
        self.check(p, "FAIL_REPORTED")

    def test_raw_missing_tampered_or_extra_holds(self):
        for mode in ("missing", "tampered", "extra"):
            p = self.setup_records()
            if mode == "missing":
                del p[3]["policy.raw"]
            elif mode == "tampered":
                p[3]["guest.raw"] += b"x"
            else:
                p[3]["surprise"] = b"x"
            self.check(p, "HOLD")

    def test_rehashed_protected_mutation_fails(self):
        p = self.setup_records()
        p[3]["outside.after"] = b"changed"
        p[1]["manifest"]["outside.after"] = dict(bytes=7, sha256=sha(b"changed"))
        self.check(p, "FAIL_REPORTED")

    def test_bad_deadline_or_unconfirmed_cleanup_holds(self):
        for times in ([100, 200, 301, 500, 60_101], [100, 200, 45_101, 46_000, 47_000],
                      [100, 200, 300, 55_101, 55_102], [100, 200, 300, 300, 400],
                      [False, 1, 2, 3, 4], [100, 200, 300, 400]):
            p = self.setup_records()
            p[1]["times"] = times
            self.check(p, "HOLD")

    def test_duplicate_truncated_oversized_records_hold(self):
        p, h, g, blobs = self.setup_records()
        for bad in (b'{"source":"HOST","source":"GUEST"}', canonical(h)[:-1], b"x"*(MAX_RAW+1)):
            self.assertEqual(review(p, bad, canonical(g), blobs)["record"], "HOLD")

    def test_guest_record_changed_after_host_capture_holds(self):
        p = self.setup_records()
        p[2]["checks"]["deny_outside_read"] = "NOT_VERIFIED"
        self.check(p, "HOLD", bind_guest=False)

    def test_recorded_egress_violation_fails(self):
        p = self.setup_records()
        p[1]["egress"] = "VIOLATION"
        self.check(p, "FAIL_REPORTED")

    def test_sentinel_rejects_noncanonical_values(self):
        with self.assertRaises(ValueError):
            sentinel('A'*64, 'INPUT')
        with self.assertRaises(ValueError):
            sentinel('a'*63, 'INPUT')
        with self.assertRaises(ValueError):
            sentinel('a'*64, 'OTHER')
        self.assertEqual(sentinel('a'*64, 'INPUT'), b'NZ280-Q0:INPUT:' + ('a'*64).encode('ascii') + b'\n')
