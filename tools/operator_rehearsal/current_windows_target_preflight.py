"""NZ656 read-only Windows target preflight of exact NZ653–655 package.

Run an independent source-only verifier against the previously pinned 782-file
distribution and manifest. No current/legacy profile lookup, creation, native
START arm, listener, browser launch, provider, or configuration. Windows native
observations are read-only and point-in-time; no result authorizes startup.
Historical R1/R2 and NZ390 launch pins remain unchanged.
"""
import argparse
import hashlib
import ipaddress
import json
import os
from pathlib import Path, PureWindowsPath
import stat
import subprocess
import sys

PIN = "b691e04f6e85c9a7f70d074e597740ed6cf921f6"
TREE = "7fd852111878bf3f36960221820f644ee8e33ec8"
MANIFEST_SHA256 = "a0979cc466dd221d8787a39ce10f0ccc60f5cdffad3a315d80652fc37dc8871a"
COUNT = 782
ROOT = Path(__file__).resolve().parents[2]
# Existing independently reviewed code from exact target, never imported from
# the supplied distribution. app and R1 paths are checked as data only.
LOCAL_PINS = {
    "tools/operator_rehearsal/current_install_preflight.py":
        "ff2ddb8acea8b29130bc8f9be205e02bd5f5992f3f0ece03f8d1d425ad52a1f8",
    "tools/restricted_demo/native.py":
        "377eab1b783604b01cedf6738cabb50effd858f1dafe8cf071fafdc5ddc589e4",
    "tools/restricted_demo/run_demo.py":
        "f453b9e37c091c293f067de7b49d8b5660fca44f233445e1cce123dd0dfd8866",
    "app.py":
        "f90d1a8612d24b05a98021ca008e2b29e5d8fe97d6f0d7e6d6ebc4daa510bc55",
    "project_file_import_rehearsal.py":
        "f0b5ae6501150737152f436ababbb2108c06003586a7ef3d7361d7fbd8161f93",
    "project_file_import_rehearsal_fixture.py":
        "7ed8eb0786a3d3c2468217de890159fc9c836362305c05eed9805472b3a170eb",
    "tools/operator_rehearsal/run_import.py":
        "9a7a3783c86d295437c1658cdbdb8d31a652840b8a26daf55776770524a14645",
}
NO_IMPORT = {"app", "engine", "autonomous_engine", "external_providers", "gemini_api",
             "credentials", "storage_paths", "profile_guard", "quotas",
             "project_file_import_rehearsal", "project_file_import_rehearsal_fixture",
             "project_native_transaction_owner"}
MAX_FILE = 1024 * 1024


class Hold(RuntimeError):
    pass


def need(condition):
    if not condition:
        raise Hold("WINDOWS_TARGET_HOLD")


def _identity(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size, st.st_mtime_ns,
            st.st_ctime_ns, getattr(st, "st_file_attributes", 0))


def _ordinary(st):
    return not (getattr(st, "st_file_attributes", 0)
                & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))


def _local_parity():
    try:
        for name, digest in LOCAL_PINS.items():
            path = ROOT / name
            before = path.lstat()
            need(path.resolve() == path and stat.S_ISREG(before.st_mode)
                 and _ordinary(before) and before.st_nlink == 1
                 and 0 < before.st_size <= MAX_FILE
                 and not (path.parent / "__pycache__").exists())
            with open(path, "rb") as file:
                raw = file.read(before.st_size + 1)
            need(_identity(path.lstat()) == _identity(before)
                 and len(raw) == before.st_size and hashlib.sha256(raw).hexdigest() == digest)
        return True
    except Exception:
        return False


def _source(directory, manifest):
    from tools.operator_rehearsal import current_install_preflight as check
    if not check.inspect_distribution(directory, manifest, MANIFEST_SHA256):
        return "HOLD_EXACT_PACKAGE_BYTES"
    try:
        digest, raw = check._read(Path(manifest), check.MAX_MANIFEST, keep=True)
        data = json.loads(raw)
        need(digest == MANIFEST_SHA256 and data["commit"] == PIN
             and data["tree"] == TREE and len(data["files"]) == COUNT)
        return "MATCH_PINNED_782_FILES"
    except Exception:
        return "HOLD_MANIFEST_METADATA"


def _runtime_ok():
    return (sys.implementation.name == "cpython" and (3, 12) <= sys.version_info[:2] <= (3, 14)
            and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
            and "RSA_DATA" not in os.environ
            and os.environ.get("NAZERA_SESSION_POLICY", "restricted").strip().lower() == "restricted"
            and not (NO_IMPORT & set(sys.modules)))


def _windows():
    return os.name == "nt" and sys.platform == "win32"


def _source_paths_safe(directory, manifest):
    # Lexical exclusions only; never resolve/read a real profile or inspect
    # what files it contains. The ordinary source verifier separately rejects
    # symlink/reparse/traversal in the selected source's actual ancestry.
    try:
        local = PureWindowsPath(os.environ["LOCALAPPDATA"])
        need(local.is_absolute() and ".." not in local.parts and not local.drive.startswith("\\"))
        excluded = (local / "NAZERA", local / "ResearchStudioAI")
        for value in (directory, manifest):
            path = PureWindowsPath(value)
            need(path.is_absolute() and ".." not in path.parts)
            need(not any(path == p or p in path.parents or path in p.parents for p in excluded))
        return True
    except Exception:
        return False


def _elevation(native):
    # Existing Win32 token_information primitive; TokenElevation (20) and
    # GetCurrentProcessToken pseudo-handle, no privilege adjustment or SID log.
    value, returned = native.DWORD(), native.DWORD()
    native.checked(native.token_info(-4, 20, native.c.byref(value),
                                     native.c.sizeof(value), native.c.byref(returned)))
    need(returned.value == native.c.sizeof(value) and value.value in (0, 1))
    return bool(value.value)


def _console(native):
    return (native.console_pair(sys.stdin, sys.stdout)
            and native.console_pair(sys.stdin, sys.stderr))


def _source_directory(native, directory):
    # The *source distribution*, not an actual profile or future staging
    # directory. Existing locked() opens READ_CONTROL | FILE_LIST_DIRECTORY
    # against an existing directory and closes its handle on exit.
    path = Path(directory)
    before = path.lstat()
    need(path.is_absolute() and path.resolve() == path and stat.S_ISDIR(before.st_mode)
         and _ordinary(before) and before.st_ino)
    with native.locked(path) as handle:
        need(_identity(path.lstat()) == _identity(before))
        exact = native.private(handle)
        need(type(exact) is bool and _identity(path.lstat()) == _identity(before))
    need(_identity(path.lstat()) == _identity(before))
    return ("EXACT_OWNER_PRIVATE_DACL_ON_SOURCE_ONLY" if exact
            else "SOURCE_DACL_NOT_EXACT_PRIVATE_PROFILE_NOT_MEASURED")


def _system_directory(native):
    # GetSystemDirectoryW anchors netstat.exe to the real OS system directory,
    # not PATH or a user-selected executable. SystemRoot is only checked
    # against that result and passed through to the fixed child environment.
    get_system = native.api(native.kernel, "GetSystemDirectoryW", native.DWORD,
                            native.LPWSTR, native.DWORD)
    buffer = native.c.create_unicode_buffer(32768)
    count = get_system(buffer, len(buffer))
    need(0 < count < len(buffer))
    system = Path(buffer.value)
    root = Path(os.environ["SystemRoot"])
    need(system.is_absolute() and root.is_absolute() and root.resolve() == root
         and system.resolve() == system and system == root / "System32"
         and not str(system).startswith("\\\\"))
    for directory in (root, system):
        info = directory.lstat()
        need(stat.S_ISDIR(info.st_mode) and _ordinary(info))
    return root, system


def _fixed_netstat(system_root, system_dir):
    executable = system_dir / "netstat.exe"
    before = executable.lstat()
    need(executable.resolve() == executable and stat.S_ISREG(before.st_mode)
         and _ordinary(before) and before.st_nlink >= 1)
    # Numeric TCP/UDP table only, never ping/connect/bind/name lookup.
    result = subprocess.run([str(executable), "-an"], cwd=system_dir,
                            env={"SystemRoot": str(system_root)}, stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=5, check=False)
    need(result.returncode == 0 and type(result.stdout) is bytes
         and len(result.stdout) <= MAX_FILE and _identity(executable.lstat()) == _identity(before))
    return result.stdout


def _numeric_local_rows(data):
    for line in data.splitlines():
        fields = line.split()
        if not fields or fields[0] != b"TCP":
            continue
        need(len(fields) >= 4)
        endpoint = fields[1].decode("ascii")
        address, separator, port = endpoint.rpartition(":")
        need(separator and port.isascii() and port.isdecimal() and 0 <= int(port) <= 65535)
        if address.startswith("[") and address.endswith("]"):
            candidate = address[1:-1]
            if "%" in candidate:
                candidate, scope = candidate.rsplit("%", 1)
                need(scope.isascii() and scope.isdecimal())
            need(ipaddress.ip_address(candidate).version == 6)
        else:
            need(ipaddress.ip_address(address).version == 4)


def _port_snapshot(native):
    # Reuse the exact historical numeric parser, *not* its launch/check path.
    from tools.restricted_demo import run_demo
    data = _fixed_netstat(*_system_directory(native))
    try:
        _numeric_local_rows(data)
        run_demo.port_check(data)
        return "TCP_8773_NOT_PRESENT_NUMERIC_SNAPSHOT"
    except run_demo.Hold as exc:
        if str(exc) == "TCP 8773 occupied":
            return "HOLD_TCP_8773_OCCUPIED"
        return "HOLD_TCP_TABLE_UNREADABLE"
    except (ValueError, Hold):
        return "HOLD_TCP_TABLE_UNREADABLE"


def _native_observations(directory):
    result = {
        "token_elevation": "NOT_MEASURED",
        "interactive_console": "NOT_MEASURED",
        "source_handle_dacl": "NOT_MEASURED",
        "port": "NOT_MEASURED",
        "fresh_profile_dacl_owner_lock": "NOT_CREATED_NOT_MEASURED",
        "egress_and_loopback": "NOT_PROVEN",
        "clean_browser": "NOT_STARTED_NOT_MEASURED",
    }
    # This import is native Windows only, after source and runtime gates.
    from tools.restricted_demo import native
    try:
        elevated = _elevation(native)
        if elevated:
            return {**result, "token_elevation": "HOLD_ELEVATED_PROCESS"}
        result["token_elevation"] = "CURRENT_PROCESS_NOT_ELEVATED"
    except Exception:
        return {**result, "token_elevation": "HOLD_TOKEN_ELEVATION_UNAVAILABLE"}
    try:
        result["interactive_console"] = ("ACTUAL_CONSOLE_HANDLES_MATCH" if _console(native)
                                         else "HOLD_INTERACTIVE_CONSOLE_REQUIRED")
    except Exception:
        result["interactive_console"] = "HOLD_CONSOLE_OBSERVATION_UNAVAILABLE"
    try:
        result["source_handle_dacl"] = _source_directory(native, directory)
    except Exception:
        result["source_handle_dacl"] = "HOLD_SOURCE_DIRECTORY_HANDLE_OR_DACL_UNAVAILABLE"
    try:
        result["port"] = _port_snapshot(native)
    except Exception:
        result["port"] = "HOLD_NUMERIC_TCP_SNAPSHOT_UNAVAILABLE"
    return result


def _deny_effects(event, args):
    if (event.startswith("socket.") or event in
            {"os.system", "os.exec", "os.spawn", "os.posix_spawn", "os.startfile",
             "webbrowser.open", "urllib.Request"}):
        raise PermissionError("read-only target preflight")
    if event == "import" and args and args[0].split(".", 1)[0] in NO_IMPORT:
        raise PermissionError("product runtime forbidden")


def measure(directory, manifest):
    report = {
        "status": "HOLD_CURRENT_START",
        "operational_authority": False,
        "source_commit": PIN, "source_tree": TREE, "source_manifest_sha256": MANIFEST_SHA256,
        "source_signature": "NOT_VERIFIED",
        "r2_lifecycle": "HISTORICAL_R1_SOCKETLESS_EXACT_SERVER_LIVE_R2_NOT_AUTHORIZED",
        "startup": "NOT_STARTED", "listener": "NOT_CREATED",
        "profile_access": "NO_REAL_OR_FRESH_PRODUCT_PROFILE_ACCESSED",
        "stop": "LIVE_STOP_MARKER_LEDGER_NOT_MEASURED",
        "expiry": "NO_LIVE_SESSION_ISSUED", "consent": "NO_LIVE_START_CONSENT",
        "next": "QUALIFY_WINDOWS_NATIVE_TARGET_READ_ONLY_THEN_SEPARATELY_APPROVE_FRESH_PROFILE_AND_NO_EGRESS_LIFECYCLE",
    }
    if not _runtime_ok():
        return {**report, "runtime": "HOLD_REQUIRE_CPYTHON_3_12_TO_3_14_ISOLATED_FLAGS_NO_PROFILE_OVERRIDE_RESTRICTED"}
    sys.path.insert(0, str(ROOT))
    report["runtime"] = "CPYTHON_RANGE_FLAGS_RESTRICTED_ENV_MATCH_NO_ARM"
    if not _local_parity():
        return {**report, "verifier": "HOLD_LOCAL_SOURCE_OR_CACHE_DRIFT"}
    report["verifier"] = "SEVEN_PINNED_LOCAL_FILES_MATCH"
    if _windows() and not _source_paths_safe(directory, manifest):
        return {**report, "source": "HOLD_SOURCE_PATH_OVERLAPS_OR_CANNOT_EXCLUDE_REAL_PROFILE",
                "next": "USE_SEPARATE_LOCAL_SOURCE_PACKAGE_AND_MANIFEST_OUTSIDE_PROFILE"}
    report["source"] = _source(directory, manifest)
    if report["source"] != "MATCH_PINNED_782_FILES":
        return {**report, "next": "PROVIDE_EXACT_PINNED_782_FILE_SOURCE_AND_MANIFEST"}
    if not _windows():
        return {**report, "windows_target": "NOT_RUN_WINDOWS_NATIVE_TARGET_REQUIRED",
                "next": "RUN_SAME_READ_ONLY_COMMAND_IN_NON_ELEVATED_WINDOWS_CMD"}
    try:
        report["windows_target"] = _native_observations(directory)
    except Exception:
        report["windows_target"] = "HOLD_WINDOWS_NATIVE_OBSERVATION_REFUSED"
    if NO_IMPORT & set(sys.modules):
        report["status"] = "HOLD_UNEXPECTED_RUNTIME_IMPORT"
    if _source(directory, manifest) != "MATCH_PINNED_782_FILES":
        report["source"] = "HOLD_SOURCE_CHANGED_DURING_NATIVE_OBSERVATION"
    if not _local_parity():
        report["verifier"] = "HOLD_LOCAL_SOURCE_OR_CACHE_DRIFT"
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--distribution", required=True, help="absolute pinned source-only directory")
    parser.add_argument("--manifest", required=True, help="absolute independently pinned manifest")
    args = parser.parse_args(argv)
    sys.addaudithook(_deny_effects)
    print(json.dumps(measure(args.distribution, args.manifest), sort_keys=True))
    return 3


if __name__ == "__main__":
    raise SystemExit(main())
