"""NZ794 v2 independent current-source and Windows read-only target preflight.

Explicit trusted commit/tree/manifest digest; no HEAD, auto-repin, package
imports, startup, native activation, settings, profile, or authority changes.
Keep this verifier and its historical dependencies in a separate trusted tree.
"""
import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path, PureWindowsPath
import re
import stat
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
# These are verifier implementation pins, not approval of any product package.
# NZ656 retains its seven independently reviewed historical dependency pins.
LOCAL_FILES = {
    "tools/operator_rehearsal/current_install_preflight_v2.py":
        "064afed398b480390dd3ca2f0441770c837b1ba5fe9e69d194b5dd6eeede163e",
    "tools/operator_rehearsal/current_windows_target_preflight.py":
        "03a45c350257a29d8db6f46ca92b6acf622d3a30ede766e0fef9ca2af7bfdf40",
    "tools/operator_rehearsal/current_windows_preflight_nz695.py":
        "3b122e209c4cc85ad6b88a9d44487771ae7e0cdcee8529fb0b138406fd222a1b",
    "tools/operator_rehearsal/current_install_preflight.py":
        "ff2ddb8acea8b29130bc8f9be205e02bd5f5992f3f0ece03f8d1d425ad52a1f8",
}
LEGACY_ID = ("b691e04f6e85c9a7f70d074e597740ed6cf921f6",
             "7fd852111878bf3f36960221820f644ee8e33ec8",
             "a0979cc466dd221d8787a39ce10f0ccc60f5cdffad3a315d80652fc37dc8871a", 782)


def _hex(value, width):
    return (type(value) is str and re.fullmatch(r"[0-9a-f]{%d}" % width, value) is not None
            and value != "0" * width)


def _identity(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size, st.st_mtime_ns,
            st.st_ctime_ns, getattr(st, "st_file_attributes", 0))


def _ordinary(st):
    return not (getattr(st, "st_file_attributes", 0)
                & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))


def _local_parity():
    try:
        for name, digest in LOCAL_FILES.items():
            path = ROOT / name
            for parent in path.parents:
                info = parent.lstat()
                if not stat.S_ISDIR(info.st_mode) or not _ordinary(info):
                    return False
            before = path.lstat()
            if not (path.resolve() == path and stat.S_ISREG(before.st_mode)
                    and _ordinary(before) and before.st_nlink == 1
                    and 0 < before.st_size <= 1024 * 1024
                    and not (path.parent / "__pycache__").exists()):
                return False
            with path.open("rb") as file:
                raw = file.read(before.st_size + 1)
            if not (_identity(path.lstat()) == _identity(before) and len(raw) == before.st_size
                    and hmac.compare_digest(hashlib.sha256(raw).hexdigest(), digest)):
                return False
        return True
    except Exception:
        return False


def _verified_ports():
    if not _local_parity():
        raise ValueError("HOLD_VERIFIER_PARITY")
    if not sys.path or sys.path[0] != str(ROOT):
        sys.path.insert(0, str(ROOT))
    from tools.operator_rehearsal import current_windows_target_preflight as legacy
    from tools.operator_rehearsal import current_windows_preflight_nz695 as presentation
    from tools.operator_rehearsal import current_install_preflight_v2 as check
    for module, name in ((legacy, "current_windows_target_preflight"),
                         (presentation, "current_windows_preflight_nz695"),
                         (check, "current_install_preflight_v2")):
        if Path(module.__file__).resolve() != ROOT / ("tools/operator_rehearsal/" + name + ".py"):
            raise ValueError("HOLD_VERIFIER_LOCATION")
    if ((legacy.PIN, legacy.TREE, legacy.MANIFEST_SHA256, legacy.COUNT) != LEGACY_ID
            or not legacy._local_parity()):
        raise ValueError("HOLD_LEGACY_PARITY")
    return legacy, presentation, check


def _overlaps(a, b):
    x, y = tuple(p.casefold() for p in a.parts), tuple(p.casefold() for p in b.parts)
    return x[:len(y)] == y or y[:len(x)] == x


def _source(check, directory, manifest, commit, tree, digest):
    # First bind external metadata, before inspecting any candidate inventory.
    # NZ613 subsequently revalidates the bytes and complete inventory, including
    # all path ancestry/reparse, link, duplicate and case-collision refusals.
    try:
        root, external = check._local_absolute(directory), check._local_absolute(manifest)
        check._outside(root, external)
        if _overlaps(root, ROOT) or _overlaps(external, ROOT):
            return "HOLD_SEPARATE_VERIFIER_AND_SOURCE_REQUIRED", None
        check._parents(external)
        observed, raw = check._read(external, check.MAX_MANIFEST, keep=True)
        if not hmac.compare_digest(observed, digest):
            return "HOLD_MANIFEST_SHA256_MISMATCH", None
        files, _ = check._manifest(raw)
        meta = json.loads(raw)
        if (meta["commit"], meta["tree"]) != (commit, tree):
            return "HOLD_INDEPENDENT_COMMIT_TREE_MISMATCH", None
        if not check.inspect_distribution(directory, manifest, digest):
            return "HOLD_EXACT_PACKAGE_BYTES_OR_INVENTORY", None
        return "MATCH_INDEPENDENT_PINNED_SOURCE", len(files)
    except Exception:
        return "HOLD_EXACT_PACKAGE_BYTES_OR_INVENTORY", None


def _audit(legacy, event, args):
    legacy._deny_effects(event, args)
    # NZ656's only native child is exact numeric netstat, after its Win32
    # SystemDirectory observation. No subprocess at all on other platforms.
    if event == "subprocess.Popen":
        exe, command, cwd, env = args
        # CPython Windows emits a *command line string* and executable=None
        # for the legacy subprocess.run([...]) call, not the original list.
        try:
            system = PureWindowsPath(env["SystemRoot"]) / "System32"
            executable = str(PureWindowsPath(cwd) / "netstat.exe")
            allowed = (legacy._windows() and type(env) is dict and set(env) == {"SystemRoot"}
                       and system.is_absolute() and not system.drive.startswith("\\\\")
                       and type(cwd) is str and PureWindowsPath(cwd) == system
                       and (exe is None or exe == executable)
                       and command == subprocess.list2cmdline([executable, "-an"]))
        except Exception:
            allowed = False
        if not allowed:
            raise PermissionError("read-only numeric target preflight")


# Operator guidance only; these labels never participate in a proof decision.
_VERIFIER_NEXT = "USE_NEW_EXACT_SEPARATE_VERIFIER_COPY_WITHOUT_CACHE_NO_OVERWRITE"
_SOURCE_NEXT = {
    "HOLD_SEPARATE_VERIFIER_AND_SOURCE_REQUIRED": "KEEP_VERIFIER_SOURCE_AND_EXTERNAL_MANIFEST_SEPARATE",
    "HOLD_MANIFEST_SHA256_MISMATCH": "REOBTAIN_EXACT_EXTERNAL_MANIFEST_COMPARE_INDEPENDENT_SHA256_DO_NOT_REPIN",
    "HOLD_INDEPENDENT_COMMIT_TREE_MISMATCH": "REOBTAIN_SOURCE_FOR_INDEPENDENT_COMMIT_AND_TREE_DO_NOT_REPIN",
    "HOLD_EXACT_PACKAGE_BYTES_OR_INVENTORY": "VERIFY_PATHS_REEXTRACT_EXACT_TRUSTED_SOURCE_IN_NEW_DIRECTORY_NO_OVERWRITE",
}


def _runtime_next(legacy):
    # The unchanged NZ656 _runtime_ok() is the sole prerequisite check.
    # Diagnose its refusal without printing environment values, module names,
    # paths or suggesting a change to the actual product/profile.
    if legacy.NO_IMPORT & set(sys.modules):
        return "HOLD_UNEXPECTED_PRODUCT_RUNTIME_IMPORT_USE_CLEAN_VERIFY_PROCESS"
    if "RSA_DATA" in os.environ:
        return "RUN_SEPARATE_VERIFY_PROCESS_WITHOUT_RSA_DATA_DO_NOT_MODIFY_PROFILE"
    if os.environ.get("NAZERA_SESSION_POLICY", "restricted").strip().lower() != "restricted":
        return "RUN_VERIFY_PROCESS_WITH_RESTRICTED_POLICY_NO_PRODUCT_SETTING_CHANGE"
    if sys.implementation.name != "cpython" or not (3, 12) <= sys.version_info[:2] <= (3, 14):
        return "USE_PREINSTALLED_TRUSTED_CPYTHON_3_12_TO_3_14_NO_INSTALL"
    if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
        return "RUN_EXISTING_CPYTHON_WITH_I_S_B_FLAGS"
    return "HOLD_RECHECK_VERIFY_RUNTIME_PREREQUISITES"


def _report():
    return {"status": "HOLD_CURRENT_START", "rc3": "HOLD_NO_LIVE_QUALIFICATION",
            "operational_authority": False, "source_signature": "NOT_VERIFIED",
            "source": "NOT_MEASURED", "source_files": None, "windows_target": "NOT_RUN",
            "startup": "NOT_STARTED", "listener": "NOT_CREATED",
            "profile_access": "NO_REAL_OR_FRESH_PRODUCT_PROFILE_ACCESSED",
            "stop": "LIVE_STOP_MARKER_LEDGER_NOT_MEASURED",
            "consent": "NO_LIVE_START_CONSENT", "expiry": "NO_LIVE_SESSION_ISSUED",
            "next": "PROVIDE_EXPLICIT_TRUSTED_COMMIT_TREE_AND_MANIFEST_SHA256"}


def measure(directory, manifest, commit, tree, digest):
    report = _report()
    if not (_hex(commit, 40) and _hex(tree, 40) and _hex(digest, 64)):
        return {**report, "source": "HOLD_INDEPENDENT_PINS_REQUIRED"}
    report.update(source_commit=commit, source_tree=tree, source_manifest_sha256=digest)
    try:
        legacy, presentation, check = _verified_ports()
    except Exception:
        return {**report, "verifier": "HOLD_LOCAL_SOURCE_OR_CACHE_DRIFT", "next": _VERIFIER_NEXT}
    if not legacy._runtime_ok():
        return {**report, "runtime": "HOLD_REQUIRE_CPYTHON_3_12_TO_3_14_ISOLATED_FLAGS_NO_PROFILE_OVERRIDE_RESTRICTED",
                "next": _runtime_next(legacy)}
    report.update(runtime="CPYTHON_RANGE_FLAGS_RESTRICTED_ENV_MATCH_NO_ARM",
                  verifier="EXACT_NZ656_NZ695_NZ613_NZ794_V2_VERIFIER_BYTES_MATCH")
    if legacy._windows() and not legacy._source_paths_safe(directory, manifest):
        return {**report, "source": "HOLD_SOURCE_PATH_OVERLAPS_OR_CANNOT_EXCLUDE_REAL_PROFILE",
                "next": "USE_SEPARATE_LOCAL_SOURCE_PACKAGE_AND_MANIFEST_OUTSIDE_PROFILE"}
    report["source"], report["source_files"] = _source(check, directory, manifest, commit, tree, digest)
    if report["source"] != "MATCH_INDEPENDENT_PINNED_SOURCE":
        return {**report, "next": _SOURCE_NEXT.get(report["source"], "HOLD_RECHECK_EXACT_SOURCE_AND_INDEPENDENT_PINS")}
    if not legacy._windows():
        report.update(windows_target="NOT_RUN_WINDOWS_NATIVE_TARGET_REQUIRED",
                      next="RUN_SAME_READ_ONLY_COMMAND_IN_NON_ELEVATED_WINDOWS_CMD")
    else:
        try:
            report["windows_target"] = legacy._native_observations(directory)
        except Exception:
            report["windows_target"] = "HOLD_WINDOWS_NATIVE_OBSERVATION_REFUSED"
        report["next"] = presentation._next_native(report["windows_target"])
        if _source(check, directory, manifest, commit, tree, digest) != (report["source"], report["source_files"]):
            report.update(source="HOLD_SOURCE_CHANGED_DURING_NATIVE_OBSERVATION", source_files=None,
                          next="HOLD_REVERIFY_EXACT_SOURCE_BEFORE_ANY_NATIVE_STEP")
    if legacy.NO_IMPORT & set(sys.modules):
        report.update(status="HOLD_UNEXPECTED_RUNTIME_IMPORT", next="HOLD_UNEXPECTED_PRODUCT_RUNTIME_IMPORT")
    if not _local_parity() or not legacy._local_parity():
        report.update(verifier="HOLD_LOCAL_SOURCE_OR_CACHE_DRIFT", next=_VERIFIER_NEXT)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--distribution", required=True, help="absolute separate exact staged source")
    parser.add_argument("--manifest", required=True, help="absolute external source manifest")
    parser.add_argument("--commit", required=True, help="independently trusted exact Git commit")
    parser.add_argument("--tree", required=True, help="independently trusted exact Git tree")
    parser.add_argument("--manifest-sha256", required=True, help="independently trusted exact manifest SHA-256")
    args = parser.parse_args(argv)
    try:
        legacy, _, _ = _verified_ports()
    except Exception:
        result = {**_report(), "verifier": "HOLD_LOCAL_SOURCE_OR_CACHE_DRIFT", "next": _VERIFIER_NEXT}
    else:
        sys.addaudithook(lambda event, values: _audit(legacy, event, values))
        result = measure(args.distribution, args.manifest, args.commit, args.tree, args.manifest_sha256)
    print(json.dumps(result, sort_keys=True))
    return 3


if __name__ == "__main__":
    raise SystemExit(main())
