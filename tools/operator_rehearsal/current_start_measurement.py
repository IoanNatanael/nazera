"""NZ653 independent no-listener readiness observations for exact NZ650–652.

Never grants START, calls the NZ609 synthetic decision with real observations,
or imports the candidate product distribution. No provider, real profile,
listener, browser, network traffic, or host configuration. The
transient namespace child only reads fixed Linux procfs records and exits.
The observations are point-in-time and do not establish an operating sandbox.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

PIN = "a7af2cb3e9db16c0769ea1703a970f653cb5695c"
TREE = "a58624b4e87bcd9d039e7d38f6b050b54a48d6ad"
MANIFEST_SHA256 = "cb821a6553b30a6ab401f7933363cb90668f8f341d6829b9afb61fcfde3c5a74"
FILE_COUNT = 773
# Independent verifier dependency bytes from the same exact release, outside
# the supplied package. This is source parity, not a signature or race proof.
VERIFIER_FILES = {
    "tools/operator_rehearsal/current_install_preflight.py": "ff2ddb8acea8b29130bc8f9be205e02bd5f5992f3f0ece03f8d1d425ad52a1f8",
    "profile_guard.py": "c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e",
    "restricted_policy.py": "dde470d1bc66afad4835f55c34c20206fdc168496de959a6947f9554b03b133c",
    "stop_signal.py": "e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b",
}
ROOT = Path(__file__).resolve().parents[2]
PORT = 8773
MAX_PROC = 1024 * 1024
DENIED_IMPORTS = {"app", "engine", "autonomous_engine", "external_providers",
                  "gemini_api", "quotas", "credentials", "storage_paths"}
# Fixed source, not a command, script, path or environment supplied by the
# operator. Namespace probe does not open a socket or alter any interface.
NAMESPACE_CHILD = """
import json, os
def read(name):
    with open(name, 'r', encoding='ascii') as f:
        out = f.read(1048577)
    if len(out) > 1048576:
        raise ValueError('record too large')
    return out
print(json.dumps({
    'uid': os.getuid(), 'euid': os.geteuid(),
    'namespace': os.readlink('/proc/self/ns/net'),
    'status': read('/proc/self/status'),
    'devices': read('/proc/net/dev'),
    'ipv4_route': read('/proc/net/route'),
    'ipv6_route': read('/proc/net/ipv6_route'),
    'ipv4_fib': read('/proc/net/fib_trie'),
    'ipv6_addr': read('/proc/net/if_inet6'),
    'tcp': read('/proc/net/tcp'), 'tcp6': read('/proc/net/tcp6'),
}, separators=(',', ':')))
"""
LOCK_CHILD = """
import fcntl, os, stat, sys
for p in sys.argv[1:]:
    fd = os.open(p, os.O_RDWR | os.O_NOFOLLOW)
    try:
        s = os.fstat(fd)
        if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_uid != os.geteuid():
            raise ValueError('lock identity')
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            continue
        raise RuntimeError('competing lock unexpectedly acquired')
    finally:
        os.close(fd)
print('COMPETING_LOCKS_REFUSED')
"""


class Hold(RuntimeError):
    pass


def need(condition):
    if not condition:
        raise Hold("MEASUREMENT_HOLD")


def read_proc(name):
    with open(name, "r", encoding="ascii") as f:
        value = f.read(MAX_PROC + 1)
    need(len(value) <= MAX_PROC)
    return value


def status_value(text, name):
    rows = [line.split(":", 1)[1].strip()
            for line in text.splitlines() if line.startswith(name + ":")]
    need(len(rows) == 1)
    return rows[0]


def port_snapshot(tcp, tcp6):
    """Only parse numeric local endpoint rows; no bind/connect attempt."""
    for raw in (tcp, tcp6):
        lines = raw.splitlines()
        need(lines and "local_address" in lines[0].split())
        for row in lines[1:]:
            fields = row.split()
            need(len(fields) >= 4 and re.fullmatch(r"[0-9]+:", fields[0]))
            address, port = fields[1].split(":")
            need(re.fullmatch(r"[0-9A-Fa-f]{8}|[0-9A-Fa-f]{32}", address)
                 and re.fullmatch(r"[0-9A-Fa-f]{4}", port))
            if int(port, 16) == PORT:
                return False
    return True


def verifier_parity():
    try:
        for name, digest in VERIFIER_FILES.items():
            path = ROOT / name
            before = path.lstat()
            need(path.resolve() == path and stat.S_ISREG(before.st_mode)
                 and before.st_nlink == 1 and 0 < before.st_size <= MAX_PROC
                 and not (path.parent / "__pycache__").exists())
            with open(path, "rb") as file:
                raw = file.read(before.st_size + 1)
            identity = lambda st: (st.st_dev, st.st_ino, st.st_mode, st.st_nlink,
                                   st.st_size, st.st_mtime_ns, st.st_ctime_ns)
            need(identity(path.lstat()) == identity(before) and len(raw) == before.st_size
                 and hashlib.sha256(raw).hexdigest() == digest)
        return True
    except Exception:
        return False


def source_observation(directory, manifest):
    # Import the already reviewed local verifier, never the distribution.
    from tools.operator_rehearsal import current_install_preflight as check
    if not check.inspect_distribution(directory, manifest, MANIFEST_SHA256):
        return "HOLD_EXACT_PACKAGE_BYTES"
    # Re-read with existing no-follow/identity/size bounds. Exact digest binds
    # the commit/tree/count and every file row of the previous release package.
    try:
        digest, raw = check._read(Path(manifest), check.MAX_MANIFEST, keep=True)
        data = json.loads(raw)
        need(digest == MANIFEST_SHA256 and data["commit"] == PIN
             and data["tree"] == TREE and len(data["files"]) == FILE_COUNT)
        return "MATCH_PINNED_773_FILES"
    except Exception:
        return "HOLD_MANIFEST_METADATA"


def _trusted_executable(path):
    path = Path(path)
    need(path.is_absolute())
    path = path.resolve(strict=True)
    s = path.stat()
    need(stat.S_ISREG(s.st_mode) and s.st_uid != os.geteuid()
         and not s.st_mode & (0o022 | stat.S_ISUID | stat.S_ISGID)
         and os.access(path, os.X_OK))
    # Root itself can be virtualized by the execution environment. Other
    # path ancestors may not be mutable by the cooperating process.
    for parent in path.parents:
        if parent == Path(parent.anchor):
            continue
        st = parent.lstat()
        need(stat.S_ISDIR(st.st_mode) and st.st_uid != os.geteuid()
             and not st.st_mode & 0o022)
    return str(path)


def _run_fixed(argv):
    return subprocess.run(argv, cwd="/", env={"LC_ALL": "C", "PATH": "/usr/bin:/bin"},
                          stdin=subprocess.DEVNULL, capture_output=True,
                          timeout=5, check=False, text=True, encoding="utf-8")


def _namespace_eval(obj, before, uid):
    keys = {"uid", "euid", "namespace", "status", "devices", "ipv4_route",
            "ipv6_route", "ipv4_fib", "ipv6_addr", "tcp", "tcp6"}
    need(type(obj) is dict and obj.keys() == keys)
    need(type(obj["uid"]) is int and obj["uid"] == obj["euid"] == uid
         and uid != 0 and type(obj["euid"]) is int)
    need(all(type(obj[k]) is str and len(obj[k]) <= MAX_PROC
             for k in keys - {"uid", "euid"}))
    need(re.fullmatch(r"net:\[[0-9]+\]", obj["namespace"])
         and obj["namespace"] != before)
    need(status_value(obj["status"], "NoNewPrivs") == "1"
         and status_value(obj["status"], "CapEff") == "0000000000000000")
    device_rows = obj["devices"].splitlines()
    need(len(device_rows) == 3 and device_rows[2].split(":", 1)[0].strip() == "lo")
    counts = device_rows[2].split(":", 1)[1].split()
    need(len(counts) == 16 and all(v.isdigit() for v in counts)
         and all(int(v) == 0 for v in counts))
    # No IPv4/IPv6 usable external route observed. IPv6 may contain only
    # unreachable default sentinel rows on lo. Do not equate this with a
    # durable guarantee or attempt a socket to test external reachability.
    v4 = obj["ipv4_route"].splitlines()
    need(not v4 or (len(v4) == 1 and v4[0].split()[0] == "Iface"))
    for row in obj["ipv6_route"].splitlines():
        fields = row.split()
        need(len(fields) == 10 and fields[-1] == "lo"
             and fields[0] == "0" * 32 and fields[1] == "00"
             and fields[4] == "0" * 32 and fields[5] == "ffffffff"
             and int(fields[8], 16) & 0x200000)
    need(port_snapshot(obj["tcp"], obj["tcp6"]))
    loopback_address = ("127.0.0.1" in obj["ipv4_fib"] or
                        "0"*31+"1" in obj["ipv6_addr"])
    return {
        "namespace": "ISOLATED_TRANSIENT_SNAPSHOT",
        "egress": "ONLY_LOOPBACK_NO_EXTERNAL_ROUTE_ZERO_COUNTERS_SNAPSHOT",
        "loopback": ("ADDRESS_OBSERVED_FUNCTION_NOT_TESTED" if loopback_address
                     else "HOLD_NO_CONFIGURED_LOOPBACK_ADDRESS_OBSERVED"),
        "port": "8773_EMPTY_NAMESPACE_SNAPSHOT",
        "capabilities": "SAME_NONROOT_UID_ZERO_EFFECTIVE_CAPABILITIES_NO_NEW_PRIVS",
        "lifetime": "CHILD_EXITED_NOT_REUSABLE",
    }


def namespace_observation():
    try:
        before = os.readlink("/proc/self/ns/net")
        need(re.fullmatch(r"net:\[[0-9]+\]", before))
        unshare = _trusted_executable("/usr/bin/unshare")
        python = _trusted_executable(sys.executable)
        child = _run_fixed([unshare, "--user", "--map-current-user", "--net",
                            "--", python, "-I", "-S", "-B", "-c", NAMESPACE_CHILD])
        if child.returncode != 0:
            return {"namespace": "HOLD_UNPRIVILEGED_TRANSIENT_NAMESPACE_UNAVAILABLE",
                    "egress": "NOT_PROVEN", "loopback": "NOT_PROVEN",
                    "port": "NOT_PROVEN", "lifetime": "NO_REUSABLE_NAMESPACE"}
        return _namespace_eval(json.loads(child.stdout), before, os.geteuid())
    except Exception:
        return {"namespace": "HOLD_NAMESPACE_OBSERVATION_AMBIGUOUS", "egress": "NOT_PROVEN",
                "loopback": "NOT_PROVEN", "port": "NOT_PROVEN",
                "lifetime": "NO_REUSABLE_NAMESPACE"}


def _directory(path):
    s = path.lstat()
    need(path.resolve() == path and stat.S_ISDIR(s.st_mode)
         and s.st_uid == os.geteuid() and stat.S_IMODE(s.st_mode) == 0o700)
    return (s.st_dev, s.st_ino, s.st_uid)


def _lock_identity(path, fd):
    st = path.lstat()
    bound = os.fstat(fd)
    identity = lambda s: (s.st_dev, s.st_ino, s.st_uid, s.st_mode, s.st_nlink)
    need(identity(st) == identity(bound) and stat.S_ISREG(st.st_mode)
         and st.st_nlink == 1 and st.st_uid == os.geteuid()
         and stat.S_IMODE(st.st_mode) == 0o600)
    return identity(st)


def profile_observation():
    """Private disposable directory and competing-process flock proof only."""
    from profile_guard import acquire, _HANDLES, _LOCK
    from stop_signal import NAME, requested
    need(not _HANDLES)
    oldmask = os.umask(0o077)
    owns = {}
    directories = {}
    lock_ids = {}
    try:
        base = Path(tempfile.mkdtemp(prefix="nazera-nz653-", dir="/tmp"))
        directories[base] = _directory(base)
        profile = base / "profile"
        workspace = profile / "workspace"
        profile.mkdir(mode=0o700)
        directories[profile] = _directory(profile)
        workspace.mkdir(mode=0o700)
        directories[workspace] = _directory(workspace)
        need(len(set(directories.values())) == 3 and list(workspace.iterdir()) == []
             and list(profile.iterdir()) == [workspace] and not requested(workspace))
        for path in (profile, workspace):
            acquire(path)
            owns[path] = _HANDLES[str(path)]
            lock = path / ".nazera-process.lock"
            lock_ids[lock] = _lock_identity(lock, owns[path])
        paths = list(lock_ids)
        need(len(set(lock_ids.values())) == 2)
        child = _run_fixed([_trusted_executable(sys.executable), "-I", "-S", "-B",
                            "-c", LOCK_CHILD, *map(str, paths)])
        need(child.returncode == 0 and child.stdout == "COMPETING_LOCKS_REFUSED\n")
        need(all(_directory(p) == expected for p, expected in directories.items())
             and all(_lock_identity(p, owns[p.parent]) == expected
                     for p, expected in lock_ids.items())
             and not requested(workspace) and not (workspace / NAME).exists())
        result = {
            "profile": "FRESH_PRIVATE_DISPOSABLE_DIRECTORY",
            "owner": "POSIX_NONROOT_UID_IDENTITIES_VERIFIED",
            "locks": "TWO_LOCKS_HELD_COMPETING_PROCESS_REFUSED",
            "stop": "FRESH_FIXTURE_MARKER_ABSENT_NO_LIVE_LEDGER_PROOF",
        }
    finally:
        try:
            with _LOCK:
                for p, fd in owns.items():
                    need(_HANDLES.get(str(p)) == fd)
                    del _HANDLES[str(p)]
                    os.close(fd)
                need(not _HANDLES)
            # Never recursively remove a tree. Delete only verified exact
            # private synthetic paths; ambiguous contents are retained HOLD.
            need(all(_directory(p) == expected for p, expected in directories.items()))
            for lock, expected in lock_ids.items():
                fd = os.open(lock, os.O_RDONLY | os.O_NOFOLLOW)
                try:
                    need(_lock_identity(lock, fd) == expected)
                finally:
                    os.close(fd)
            for lock in lock_ids:
                lock.unlink()
            for directory in reversed(directories):
                directory.rmdir()
            need(all(not p.exists() for p in directories))
        finally:
            os.umask(oldmask)
    return {**result, "cleanup": "VERIFIED_REMOVED"}


def _deny_effects(event, args):
    if (event.startswith("socket.") or event in
            {"os.system", "os.exec", "os.spawn", "os.posix_spawn",
             "os.startfile", "webbrowser.open", "urllib.Request"}):
        raise PermissionError("measurement cannot use network or ambient launch")
    if event == "import" and args and args[0].split(".", 1)[0] in DENIED_IMPORTS:
        raise PermissionError("measurement cannot import product runtime")


def _requirements():
    return (sys.platform == "linux" and os.geteuid() != 0
            and sys.implementation.name == "cpython" and (3, 12) <= sys.version_info[:2] <= (3, 14)
            and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
            and "RSA_DATA" not in os.environ
            and os.environ.get("NAZERA_SESSION_POLICY", "restricted").strip().lower() == "restricted"
            and not (DENIED_IMPORTS & set(sys.modules)))


def measure(directory, manifest):
    report = {
        "status": "HOLD_CURRENT_START", "operational_authority": False,
        "source_commit": PIN, "source_tree": TREE, "source_manifest_sha256": MANIFEST_SHA256,
        "source_signature": "NOT_VERIFIED",
        "live_product": "NOT_STARTED", "listener": "NOT_CREATED",
        "expiry": "NO_LIVE_SESSION_ISSUED", "consent": "NO_LIVE_START_CONSENT",
        "windows": "NATIVE_DACL_CONSOLE_STORAGE_NOT_MEASURED",
        "next": "REVIEW_EXACT_R2_LIFECYCLE_AND_QUALIFY_LOCAL_LOOPBACK_BROWSER_IN_SAME_ISOLATED_HOST",
    }
    if not _requirements():
        return {**report, "prerequisites": "HOLD_NEED_NONROOT_LINUX_ISOLATED_CPYTHON_NO_PROFILE"}
    # Only verifier imports from the separately trusted checkout. Never put
    # the caller's distribution or manifest directory on the import path.
    sys.path.insert(0, str(ROOT))
    report["prerequisites"] = "LINUX_NONROOT_CPYTHON_ISOLATED_FLAGS_MATCH"
    if not verifier_parity():
        return {**report, "verifier": "HOLD_LOCAL_VERIFIER_SOURCE_OR_CACHE_DRIFT",
                "next": "USE_EXACT_REVIEWED_SOURCE_ONLY_VERIFIER"}
    report["verifier"] = "FOUR_PINNED_LOCAL_VERIFIER_FILES_MATCH"
    report["source"] = source_observation(directory, manifest)
    if report["source"] != "MATCH_PINNED_773_FILES":
        return {**report, "next": "PROVIDE_EXACT_PINNED_773_FILE_SOURCE_PACKAGE_AND_MANIFEST"}
    try:
        import restricted_policy as policy
        if not (policy.RESTRICTED_SESSION is True and policy.OFFLINE_DEMO is False):
            return {**report, "policy": "HOLD_UNEXPECTED_PROCESS_POLICY"}
        report["policy"] = "RESTRICTED_SNAPSHOT_NO_OFFLINE_ARM"
        # Deliberately never manufacture a CurrentStartFixture or call its
        # synthetic decision. These real observations aren't its evidence type.
        report["host_port"] = ("8773_EMPTY_PROC_SNAPSHOT" if port_snapshot(
            read_proc("/proc/net/tcp"), read_proc("/proc/net/tcp6"))
            else "HOLD_8773_OCCUPIED_PROC_SNAPSHOT")
    except Exception:
        report["host_port"] = "HOLD_HOST_PORT_SNAPSHOT_UNAVAILABLE"
    try:
        report["disposable_profile"] = profile_observation()
    except Exception:
        report["disposable_profile"] = {"status": "HOLD_OWNER_LOCK_OR_CLEANUP_UNCONFIRMED"}
    report["isolation"] = namespace_observation()
    if report["isolation"]["loopback"] == "HOLD_NO_CONFIGURED_LOOPBACK_ADDRESS_OBSERVED":
        report["next"] = "SEPARATELY_QUALIFY_REUSABLE_NO_EGRESS_HOST_WITH_CONFIGURED_LOOPBACK_AND_CLEAN_BROWSER"
    if DENIED_IMPORTS & set(sys.modules):
        report["status"] = "HOLD_UNEXPECTED_MODULE_IMPORT"
    if not verifier_parity():
        report["verifier"] = "HOLD_LOCAL_VERIFIER_SOURCE_OR_CACHE_DRIFT"
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--distribution", required=True, help="absolute exact source-only package path")
    parser.add_argument("--manifest", required=True, help="absolute pinned external manifest path")
    args = parser.parse_args(argv)
    sys.addaudithook(_deny_effects)
    result = measure(args.distribution, args.manifest)
    print(json.dumps(result, sort_keys=True, ensure_ascii=True))
    # A true measurement report is not a READY result or startup grant.
    return 3


if __name__ == "__main__":
    raise SystemExit(main())
