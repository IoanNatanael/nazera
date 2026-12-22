"""NZ-015 deterministic unit tests; no real processes, files, network or OS APIs."""
import copy
import hashlib
import json
import unittest

from tools.external_boundary_contract import BASE_COMMIT, BASE_TREE, SCHEMA, validate


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")


class BoundaryContractTests(unittest.TestCase):
    def setUp(self):
        self.expected = dict(run_id="run-001", controller_id="outer-001", fixture_id="fixture-001",
                             fixture_sha256="a"*64, command_sha256="b"*64,
                             base_commit=BASE_COMMIT, base_tree=BASE_TREE, limit_ms=1000,
                             case_ids=["case_a", "case_b"])
        self.receipt = {k: v for k, v in self.expected.items() if k not in ("case_ids", "limit_ms")}
        self.receipt.update(schema=SCHEMA, mode="SYNTHETIC",
                            deadline=dict(scope="FULL_FIXTURE_LIFETIME", independent=True,
                                          armed_ms=100, launch_ms=101, exit_ms=500,
                                          teardown_ms=600, deadline_ms=1100,
                                          outcome="COMPLETED", forced_termination=False))
        self.tree = dict(run_id="run-001", controller_id="outer-001", fixture_id="fixture-001",
                         source="INDEPENDENT_OS_ACCOUNTING", contained_before_launch=True,
                         whole_tree_accounted=True, root_exited=True,
                         descendants_remaining=0, checked_ms=601)
        self.fixture = dict(run_id="run-001", fixture_id="fixture-001",
                            fixture_sha256="a"*64, command_sha256="b"*64, exit_code=0,
                            cases={"case_a": "PASS", "case_b": "PASS"})
        self.artifacts = {"fixture-result.json": encode(self.fixture),
                          "controller.log": b"synthetic controller event",
                          "tree-accounting.json": encode(self.tree)}
        self.seal()

    def seal(self):
        self.receipt["manifest"] = {name: {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
                                    for name, raw in self.artifacts.items()}

    def result(self):
        return validate(self.expected, encode(self.receipt), self.artifacts)

    def hold(self, check):
        result = self.result()
        self.assertEqual(result["verdict"], "HOLD")
        self.assertEqual(result["checks"][check], "HOLD")
        self.assertEqual(result["physical_boundary"], "HOLD_EXTERNAL_BOUNDARY")

    def change_tree(self, key, value):
        self.tree[key] = value
        self.artifacts["tree-accounting.json"] = encode(self.tree)
        self.seal()

    def change_result(self, key, value):
        self.fixture[key] = value
        self.artifacts["fixture-result.json"] = encode(self.fixture)
        self.seal()

    def test_complete_synthetic(self):
        result = self.result()
        self.assertEqual(result["verdict"], "PASS_SYNTHETIC")
        self.assertTrue(all(x == "PASS" for x in result["checks"].values()))
        self.assertEqual(result["physical_boundary"], "HOLD_EXTERNAL_BOUNDARY")
        self.assertEqual(result["native_admission"], "NOT_AUTHORIZED")
        self.assertEqual(result["native_qualification"], "NOT_RUN")

    def test_boundaries_exact_deadline(self):
        self.receipt["deadline"]["teardown_ms"] = 1100
        self.change_tree("checked_ms", 1100)
        self.assertEqual(self.result()["verdict"], "PASS_SYNTHETIC")

    def test_wrong_base_or_tree(self):
        for key in ("base_commit", "base_tree"):
            with self.subTest(key=key):
                original = self.receipt[key]
                self.receipt[key] = "0"*40
                self.hold("binding")
                self.receipt[key] = original

    def test_stale_run(self):
        self.receipt["run_id"] = "other"
        self.hold("binding")

    def test_same_controller_and_fixture(self):
        self.expected["controller_id"] = self.expected["fixture_id"]
        self.receipt["controller_id"] = self.expected["fixture_id"]
        self.hold("binding")

    def test_wrong_mode(self):
        self.receipt["mode"] = "NATIVE"
        self.hold("binding")

    def test_all_receipt_fields_required(self):
        original = copy.deepcopy(self.receipt)
        for key in original:
            with self.subTest(key=key):
                self.receipt = copy.deepcopy(original)
                del self.receipt[key]
                self.hold("binding")

    def test_all_deadline_fields_required(self):
        original = copy.deepcopy(self.receipt["deadline"])
        for key in original:
            with self.subTest(key=key):
                self.receipt["deadline"] = copy.deepcopy(original)
                del self.receipt["deadline"][key]
                self.hold("deadline")

    def test_internal_only_deadline(self):
        self.receipt["deadline"]["independent"] = False
        self.hold("deadline")

    def test_armed_after_start(self):
        self.receipt["deadline"]["launch_ms"] = 100
        self.hold("deadline")

    def test_deadline_extended(self):
        self.receipt["deadline"]["deadline_ms"] += 1
        self.hold("deadline")

    def test_teardown_over_deadline(self):
        self.receipt["deadline"]["teardown_ms"] = 1101
        self.hold("deadline")

    def test_timeout_even_when_tree_reaped(self):
        self.receipt["deadline"]["outcome"] = "TIMEOUT"
        self.receipt["deadline"]["forced_termination"] = True
        self.hold("deadline")
        self.assertEqual(self.result()["checks"]["termination"], "PASS")

    def test_bool_timestamp_denied(self):
        self.receipt["deadline"]["launch_ms"] = True
        self.hold("deadline")

    def test_positive_accounting_required(self):
        for key, value in [("whole_tree_accounted", False), ("root_exited", False),
                           ("contained_before_launch", False), ("descendants_remaining", 1),
                           ("descendants_remaining", False), ("source", "DIRECT_CHILD_POLL")]:
            with self.subTest(key=key, value=value):
                original = self.tree[key]
                self.change_tree(key, value)
                self.hold("termination")
                self.change_tree(key, original)

    def test_tree_check_before_teardown(self):
        self.change_tree("checked_ms", 599)
        self.hold("termination")

    def test_tree_check_after_deadline(self):
        self.change_tree("checked_ms", 1101)
        self.hold("deadline")
        self.assertEqual(self.result()["checks"]["termination"], "PASS")

    def test_tree_wrong_run(self):
        self.change_tree("run_id", "old-run")
        self.hold("termination")

    def test_missing_tree_field(self):
        del self.tree["descendants_remaining"]
        self.artifacts["tree-accounting.json"] = encode(self.tree)
        self.seal()
        self.hold("termination")

    def test_missing_artifact(self):
        del self.artifacts["controller.log"]
        self.hold("integrity")

    def test_tampering(self):
        self.artifacts["controller.log"] = b"changed"
        self.hold("integrity")

    def test_wrong_manifest_size(self):
        self.receipt["manifest"]["controller.log"]["bytes"] = 1
        self.hold("integrity")

    def test_empty_log(self):
        self.artifacts["controller.log"] = b""
        self.seal()
        self.hold("integrity")

    def test_extra_artifact(self):
        self.artifacts["extra"] = b"unexpected"
        self.seal()
        self.hold("integrity")

    def test_missing_or_failed_case(self):
        for cases in ({"case_a": "PASS"}, {"case_a": "PASS", "case_b": "FAIL"},
                      {"case_a": "PASS", "case_b": "SKIP"}, {"case_a": "PASS", "case_b": "NOT_RUN"}):
            self.change_result("cases", cases)
            self.hold("fixture")

    def test_fixture_wrong_run_or_command(self):
        self.change_result("run_id", "other-run")
        self.hold("fixture")
        self.change_result("run_id", "run-001")
        self.change_result("command_sha256", "c"*64)
        self.hold("fixture")

    def test_nonzero_exit(self):
        self.change_result("exit_code", 1)
        self.hold("fixture")

    def test_duplicate_keys_denied(self):
        raw = encode(self.receipt)[:-1] + b',"mode":"SYNTHETIC"}'
        self.assertEqual(validate(self.expected, raw, self.artifacts)["verdict"], "HOLD")

    def test_invalid_receipt(self):
        for raw in (b"", b"[]", b"not-json", b'{"a":NaN}', b"x"*(1024*1024+1)):
            with self.subTest(size=len(raw)):
                self.assertEqual(validate(self.expected, raw, self.artifacts)["verdict"], "HOLD")


if __name__ == "__main__":
    unittest.main()
