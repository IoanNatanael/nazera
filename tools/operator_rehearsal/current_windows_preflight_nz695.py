"""NZ695 exact 887-file Windows read-only target verifier.

Versioned wrapper around unchanged NZ656 native observations and NZ613
inventory verifier. No historical pin substitution, app import, profile,
listener, browser, provider, network request, or startup authorization.
"""
import argparse
import hashlib
import json
from pathlib import Path
import stat
import sys

PIN = "75ac309f53a69908c18d38d58687d376f6ddc1a7"
TREE = "73fce1a83fed0ac1eece6056330a6d28ef8686a3"
MANIFEST_SHA256 = "e43123921cd894b9a7cfd2f4938b260946a4cbf636243e535984a58f8bbb08da"
COUNT = 887
ROOT = Path(__file__).resolve().parents[2]
# Existing NZ656 checks its seven original dependencies independently. This
# wrapper additionally binds the exact verifier bytes and current R2 seams.
LOCAL_PINS = {
    "tools/operator_rehearsal/current_windows_target_preflight.py":
        "03a45c350257a29d8db6f46ca92b6acf622d3a30ede766e0fef9ca2af7bfdf40",
    "project_file_import_r2_admission.py":
        "9a8d17e7253e45d7e5fa33cba3cebc3c21723cc372ea52323d95f7d4da2d1381",
    "project_file_import_r2_dispatch_fence.py":
        "810cbca84c2c6c5f17d1c788967fc519d62a6d51bfd547583baf954cae3008ee",
}
LEGACY_PIN = "b691e04f6e85c9a7f70d074e597740ed6cf921f6"
LEGACY_TREE = "7fd852111878bf3f36960221820f644ee8e33ec8"
LEGACY_MANIFEST = "a0979cc466dd221d8787a39ce10f0ccc60f5cdffad3a315d80652fc37dc8871a"


class Hold(ValueError):
    pass


def need(ok):
    if not ok:
        raise Hold("HOLD_CURRENT_WINDOWS_PREFLIGHT")


def _identity(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size, st.st_mtime_ns,
            st.st_ctime_ns, getattr(st, "st_file_attributes", 0))


def _wrapper_parity():
    try:
        for name, digest in LOCAL_PINS.items():
            path = ROOT / name
            before = path.lstat()
            need(path.resolve() == path and stat.S_ISREG(before.st_mode)
                 and before.st_nlink == 1 and 0 < before.st_size <= 1024*1024
                 and not (getattr(before, "st_file_attributes", 0)
                          & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))
                 and not (path.parent / "__pycache__").exists())
            with path.open("rb") as file:
                raw = file.read(before.st_size + 1)
            need(_identity(path.lstat()) == _identity(before) and len(raw) == before.st_size
                 and hashlib.sha256(raw).hexdigest() == digest)
        return True
    except Exception:
        return False


def _verified_legacy():
    # The current package path is never used for imports. Keep historical
    # constants untouched; call its actual native *measurement* methods only.
    need(_wrapper_parity())
    if not sys.path or sys.path[0] != str(ROOT):
        sys.path.insert(0, str(ROOT))
    from tools.operator_rehearsal import current_windows_target_preflight as legacy
    need(Path(legacy.__file__).resolve() == ROOT / "tools/operator_rehearsal/current_windows_target_preflight.py")
    need((legacy.PIN, legacy.TREE, legacy.MANIFEST_SHA256, legacy.COUNT) ==
         (LEGACY_PIN, LEGACY_TREE, LEGACY_MANIFEST, 782))
    need(legacy._local_parity())
    return legacy


def _source(directory, manifest):
    from tools.operator_rehearsal import current_install_preflight as check
    if Path(check.__file__).resolve() != ROOT / "tools/operator_rehearsal/current_install_preflight.py":
        return "HOLD_UNEXPECTED_VERIFIER_LOCATION"
    if not check.inspect_distribution(directory, manifest, MANIFEST_SHA256):
        return "HOLD_EXACT_PACKAGE_BYTES"
    try:
        digest, raw = check._read(Path(manifest), check.MAX_MANIFEST, keep=True)
        data = json.loads(raw)
        need(digest == MANIFEST_SHA256 and data["commit"] == PIN
             and data["tree"] == TREE and len(data["files"]) == COUNT)
        return "MATCH_PINNED_887_FILES"
    except Exception:
        return "HOLD_MANIFEST_METADATA"


def _report():
    return {
        "status": "HOLD_CURRENT_START",
        "operational_authority": False,
        "source_commit": PIN, "source_tree": TREE, "source_manifest_sha256": MANIFEST_SHA256,
        "source_signature": "NOT_VERIFIED",
        "r2_lifecycle": "TYPED_PREBIND_AND_SOCKETLESS_DISPATCH_ONLY_NATIVE_R2_HOLD",
        "startup": "NOT_STARTED", "listener": "NOT_CREATED",
        "profile_access": "NO_REAL_OR_FRESH_PRODUCT_PROFILE_ACCESSED",
        "stop": "LIVE_STOP_MARKER_LEDGER_NOT_MEASURED",
        "expiry": "NO_LIVE_SESSION_ISSUED", "consent": "NO_LIVE_START_CONSENT",
        "next": "QUALIFY_WINDOWS_NATIVE_TARGET_READ_ONLY_THEN_SEPARATELY_APPROVE_FRESH_PROFILE_AND_NO_EGRESS_LIFECYCLE",
    }


def _next_native(target):
    # These are concrete read-only blockers, never a request to enable or
    # reconfigure a protected runtime or terminate an existing process.
    if type(target) is not dict:
        return "HOLD_NATIVE_MEASUREMENT_UNAVAILABLE"
    if target.get("token_elevation") != "CURRENT_PROCESS_NOT_ELEVATED":
        return "RUN_IN_NON_ELEVATED_WINDOWS_CMD_AND_VERIFY_TOKEN"
    if target.get("interactive_console") != "ACTUAL_CONSOLE_HANDLES_MATCH":
        return "RUN_IN_REAL_INTERACTIVE_WINDOWS_CMD"
    if target.get("source_handle_dacl") not in (
            "EXACT_OWNER_PRIVATE_DACL_ON_SOURCE_ONLY",
            "SOURCE_DACL_NOT_EXACT_PRIVATE_PROFILE_NOT_MEASURED"):
        return "HOLD_SOURCE_DIRECTORY_READ_HANDLE_OR_DACL_OBSERVATION"
    if target.get("port") == "HOLD_TCP_8773_OCCUPIED":
        return "HOLD_TCP_8773_OCCUPIED_NO_AUTOMATIC_TERMINATION"
    if target.get("port") != "TCP_8773_NOT_PRESENT_NUMERIC_SNAPSHOT":
        return "HOLD_TCP_PORT_SNAPSHOT_UNAVAILABLE"
    return "SEPARATE_APPROVAL_FOR_FRESH_PRIVATE_PROFILE_ISOLATION_LOOPBACK_BROWSER_AND_STOP_LIFECYCLE"


def measure(directory, manifest):
    report = _report()
    try:
        legacy = _verified_legacy()
    except Exception:
        return {**report, "verifier": "HOLD_LOCAL_SOURCE_OR_CACHE_DRIFT"}
    if not legacy._runtime_ok():
        return {**report, "runtime": "HOLD_REQUIRE_CPYTHON_3_12_TO_3_14_ISOLATED_FLAGS_NO_PROFILE_OVERRIDE_RESTRICTED"}
    report["runtime"] = "CPYTHON_RANGE_FLAGS_RESTRICTED_ENV_MATCH_NO_ARM"
    report["verifier"] = "NZ656_SEVEN_DEPENDENCIES_AND_THREE_CURRENT_SEAMS_MATCH"
    if legacy._windows() and not legacy._source_paths_safe(directory, manifest):
        return {**report, "source": "HOLD_SOURCE_PATH_OVERLAPS_OR_CANNOT_EXCLUDE_REAL_PROFILE",
                "next": "USE_SEPARATE_LOCAL_SOURCE_PACKAGE_AND_MANIFEST_OUTSIDE_PROFILE"}
    report["source"] = _source(directory, manifest)
    if report["source"] != "MATCH_PINNED_887_FILES":
        return {**report, "next": "PROVIDE_EXACT_PINNED_887_FILE_SOURCE_AND_MANIFEST"}
    if not legacy._windows():
        return {**report, "windows_target": "NOT_RUN_WINDOWS_NATIVE_TARGET_REQUIRED",
                "next": "RUN_SAME_READ_ONLY_COMMAND_IN_NON_ELEVATED_WINDOWS_CMD"}
    try:
        report["windows_target"] = legacy._native_observations(directory)
    except Exception:
        report["windows_target"] = "HOLD_WINDOWS_NATIVE_OBSERVATION_REFUSED"
    report["next"] = _next_native(report["windows_target"])
    if legacy.NO_IMPORT & set(sys.modules):
        report["status"] = "HOLD_UNEXPECTED_RUNTIME_IMPORT"
        report["next"] = "HOLD_UNEXPECTED_PRODUCT_RUNTIME_IMPORT"
    if _source(directory, manifest) != "MATCH_PINNED_887_FILES":
        report["source"] = "HOLD_SOURCE_CHANGED_DURING_NATIVE_OBSERVATION"
        report["next"] = "HOLD_REVERIFY_EXACT_SOURCE_BEFORE_ANY_NATIVE_STEP"
    if not _wrapper_parity() or not legacy._local_parity():
        report["verifier"] = "HOLD_LOCAL_SOURCE_OR_CACHE_DRIFT"
        report["next"] = "HOLD_REVERIFY_EXACT_LOCAL_VERIFIER"
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--distribution", required=True, help="absolute exact staged 887-file source")
    parser.add_argument("--manifest", required=True, help="absolute external pinned manifest")
    args = parser.parse_args(argv)
    try:
        legacy = _verified_legacy()
    except Exception:
        result = {**_report(), "verifier": "HOLD_LOCAL_SOURCE_OR_CACHE_DRIFT"}
    else:
        sys.addaudithook(legacy._deny_effects)
        result = measure(args.distribution, args.manifest)
    print(json.dumps(result, sort_keys=True))
    return 3


if __name__ == "__main__":
    raise SystemExit(main())
