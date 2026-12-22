"""NZ-015 pure synthetic evidence contract; no OS controller or admission API."""

import hashlib
import json
import re

SCHEMA = "nazera.outer-boundary/1"
BASE_COMMIT = "8c3ff4aa1ddfb8f73ca6b10015670cd930f0924b"
BASE_TREE = "109cf4bfc5f7541f7c1a1e9a395d33ef3273edc5"
MAX_BYTES = 1024 * 1024
MAX_LIMIT_MS = 24 * 60 * 60 * 1000
MAX_TIME_MS = (1 << 63) - 1
ARTIFACTS = frozenset({"fixture-result.json", "controller.log", "tree-accounting.json"})
BINDING = frozenset({"run_id", "controller_id", "fixture_id", "fixture_sha256",
                     "command_sha256", "base_commit", "base_tree"})
CHECKS = ("binding", "deadline", "termination", "integrity", "fixture")


def _keys(obj, keys):
    return type(obj) is dict and obj.keys() == keys


def _integer(value, low=0, high=MAX_TIME_MS):
    return type(value) is int and low <= value <= high


def _digest(value):
    return type(value) is str and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def _identifier(value):
    return type(value) is str and re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", value) is not None


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def _parse(raw):
    """Only bounded UTF-8 JSON objects; reject duplicates and non-JSON numbers."""
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_BYTES:
        return None

    def reject(_value):
        raise ValueError("nonfinite JSON value")

    try:
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs,
                         parse_constant=reject)
    except (ValueError, UnicodeError, RecursionError, OverflowError):
        return None
    return obj if type(obj) is dict else None


def _expected_valid(expected):
    if not _keys(expected, BINDING | {"limit_ms", "case_ids"}):
        return False
    ids = expected["case_ids"]
    return (
        expected["base_commit"] == BASE_COMMIT
        and expected["base_tree"] == BASE_TREE
        and all(_identifier(expected[k]) for k in ("run_id", "controller_id", "fixture_id"))
        and expected["controller_id"] != expected["fixture_id"]
        and all(_digest(expected[k]) for k in ("fixture_sha256", "command_sha256"))
        and _integer(expected["limit_ms"], 1, MAX_LIMIT_MS)
        and type(ids) is list and 1 <= len(ids) <= 128
        and all(_identifier(x) for x in ids) and len(ids) == len(set(ids))
    )


def _deadline_valid(d, expected):
    keys = {"scope", "armed_ms", "launch_ms", "exit_ms", "teardown_ms",
            "deadline_ms", "outcome", "forced_termination", "independent"}
    if not _keys(d, keys) or not all(_integer(d[k]) for k in
            ("armed_ms", "launch_ms", "exit_ms", "teardown_ms", "deadline_ms")):
        return False
    return (
        d["scope"] == "FULL_FIXTURE_LIFETIME"
        and d["independent"] is True
        and d["deadline_ms"] - d["armed_ms"] == expected["limit_ms"]
        and d["armed_ms"] < d["launch_ms"] <= d["exit_ms"]
        <= d["teardown_ms"] <= d["deadline_ms"]
        and d["outcome"] == "COMPLETED" and d["forced_termination"] is False
    )


def _manifest_valid(manifest, artifacts):
    if not _keys(manifest, ARTIFACTS) or not _keys(artifacts, ARTIFACTS):
        return False
    for name in sorted(ARTIFACTS):
        raw, row = artifacts[name], manifest[name]
        if (type(raw) is not bytes or not 1 <= len(raw) <= MAX_BYTES
                or not _keys(row, {"bytes", "sha256"})
                or not _integer(row["bytes"], 1, MAX_BYTES)
                or row["bytes"] != len(raw) or not _digest(row["sha256"])
                or hashlib.sha256(raw).hexdigest() != row["sha256"]):
            return False
    return True


def _matches(obj, expected, fields):
    return all(obj.get(k) == expected[k] for k in fields)


def _tree_valid(tree, expected, deadline):
    keys = {"run_id", "controller_id", "fixture_id", "source",
            "contained_before_launch", "whole_tree_accounted", "root_exited",
            "descendants_remaining", "checked_ms"}
    return (
        _keys(tree, keys) and _matches(tree, expected, ("run_id", "controller_id", "fixture_id"))
        and tree["source"] == "INDEPENDENT_OS_ACCOUNTING"
        and tree["contained_before_launch"] is True
        and tree["whole_tree_accounted"] is True and tree["root_exited"] is True
        and _integer(tree["descendants_remaining"], 0, 0)
        and _integer(tree["checked_ms"])
        and type(deadline) is dict and _integer(deadline.get("teardown_ms"))
        and deadline["teardown_ms"] <= tree["checked_ms"]
    )


def _fixture_valid(fixture, expected):
    keys = {"run_id", "fixture_id", "fixture_sha256", "command_sha256",
            "exit_code", "cases"}
    return (
        _keys(fixture, keys)
        and _matches(fixture, expected, ("run_id", "fixture_id", "fixture_sha256", "command_sha256"))
        and _integer(fixture["exit_code"], 0, 0)
        and _keys(fixture["cases"], set(expected["case_ids"]))
        and all(outcome == "PASS" for outcome in fixture["cases"].values())
    )


def validate(expected, receipt_bytes, artifacts):
    """Validate synthetic evidence only, from separate trusted expected metadata.

    The caller must independently authenticate both controller and receipt in a
    future integration. This function checks consistency, not OS truth, signatures,
    permissions or actual containment. It cannot grant operational acceptance.
    """
    checks = dict.fromkeys(CHECKS, "HOLD")
    receipt = _parse(receipt_bytes)
    if _expected_valid(expected) and _keys(receipt, BINDING | {"schema", "mode", "deadline", "manifest"}):
        if (receipt["schema"] == SCHEMA and receipt["mode"] == "SYNTHETIC"
                and _matches(receipt, expected, BINDING)):
            checks["binding"] = "PASS"
            deadline = receipt["deadline"]
            if _deadline_valid(deadline, expected):
                checks["deadline"] = "PASS"
            if _manifest_valid(receipt["manifest"], artifacts):
                checks["integrity"] = "PASS"
                tree = _parse(artifacts["tree-accounting.json"])
                if _tree_valid(tree, expected, deadline):
                    checks["termination"] = "PASS"
                    # Accounting can prove positive termination despite a missed
                    # deadline; the overall contract must still stay HOLD.
                    if checks["deadline"] == "PASS" and tree["checked_ms"] > deadline["deadline_ms"]:
                        checks["deadline"] = "HOLD"
                if _fixture_valid(_parse(artifacts["fixture-result.json"]), expected):
                    checks["fixture"] = "PASS"
    all_pass = all(v == "PASS" for v in checks.values())
    return {
        "schema": SCHEMA,
        "verdict": "PASS_SYNTHETIC" if all_pass else "HOLD",
        "checks": checks,
        "physical_boundary": "HOLD_EXTERNAL_BOUNDARY",
        "native_admission": "NOT_AUTHORIZED",
        "native_qualification": "NOT_RUN",
    }
