"""Actual offline Gitleaks CLI against two fixed synthetic directories.

No user repository, Git history, credentials, default rules, network, install
or production gate admission. The pinned Linux binary is not the historical
Windows adapter pin. Reports and logs remain private and are never exported.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
try:
    import resource
except ImportError:
    resource = None
import signal
import stat
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
PIN = "88f91962aa2f93ac6ab281d553b9e125f5197bbbce38f9f2437f7299c32e5509"
SIZE = 21958840
VERSION = "8.30.1"
RULE = "nz672-fixture-marker"
MARKER = b"NZ672-FIXTURE-MARKER-ABCDEFGH"  # not a credential
CLEAN = b"fixture: ordinary synthetic note\n"
FINDING = b"fixture: " + MARKER + b"\n"
RULES = (b'title = "NZ672 synthetic only"\n[[rules]]\nid = "nz672-fixture-marker"\n'
         b'description = "Harmless marker"\nregex = \'\'\'NZ672-FIXTURE-MARKER-[A-Z]{8}\'\'\'\n')
MAX_REPORT = 16 * 1024
MAX_LOG = 16 * 1024
CASES = {"clean": CLEAN, "finding": FINDING}
DENIED_IMPORTS = {"app", "engine", "autonomous_engine", "external_providers",
                  "gemini_api", "quotas", "credentials", "storage_paths"}
CHILD_CODE = """
import sys
sys.path.insert(0,sys.argv[1])
from tools.operator_rehearsal.defensive_scanner_demo import child
raise SystemExit(child(sys.argv[2],sys.argv[3]))
"""


class Hold(RuntimeError):
    pass


def need(ok):
    if not ok:
        raise Hold("HOLD_SYNTHETIC_SCANNER")


def _runtime():
    return (sys.platform == "linux" and os.geteuid() != 0 and sys.flags.isolated
            and sys.flags.no_site and sys.dont_write_bytecode and resource is not None
            and "RSA_DATA" not in os.environ and not DENIED_IMPORTS & set(sys.modules))


def _ordinary_file(path, length, *, mode=None):
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size == length
         and (mode is None or (stat.S_IMODE(info.st_mode) == mode and info.st_uid == os.geteuid())))
    return info


def _identity(info):
    return (info.st_dev, info.st_ino, info.st_uid, info.st_mode, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _read(path, cap):
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and before.st_uid == os.geteuid() and 0 <= before.st_size <= cap)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        need(_identity(os.fstat(fd)) == _identity(before))
        with os.fdopen(os.dup(fd), "rb") as stream:
            raw = stream.read(cap + 1)
        need(len(raw) == before.st_size and _identity(os.fstat(fd)) == _identity(before)
             == _identity(path.lstat()))
        return raw
    finally:
        os.close(fd)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _binary(source, destination):
    # Explicit binary path only; the scanner target is never supplied by the
    # caller. Verify byte pin before making it executable in private fixture.
    from tools.operator_rehearsal import current_install_preflight as check
    path = check._local_absolute(source)
    check._parents(path)
    _ordinary_file(path, SIZE)
    digest, raw = check._read(path, SIZE, keep=True)
    need(digest == PIN and len(raw) == SIZE)
    with destination.open("xb") as file:
        need(file.write(raw) == SIZE)
    destination.chmod(0o700)
    need(_sha(_read(destination, SIZE)) == PIN)


def _private_directory(path):
    s = path.lstat()
    need(path.resolve() == path and stat.S_ISDIR(s.st_mode)
         and s.st_uid == os.geteuid() and stat.S_IMODE(s.st_mode) == 0o700)


def _verify_fixture(root, reports=False):
    expected = {"gitleaks", "rules.toml", "empty-ignore", "clean", "finding"}
    if reports:
        expected.update({"clean.json", "clean.log", "finding.json", "finding.log"})
    _private_directory(root)
    need(set(p.name for p in root.iterdir()) == expected)
    for name in CASES:
        case = root / name
        _private_directory(case)
        need(set(p.name for p in case.iterdir()) == {"fixture.txt"})
        _ordinary_file(case / "fixture.txt", len(CASES[name]), mode=0o600)
        need(_read(case / "fixture.txt", 1024) == CASES[name])
    _ordinary_file(root / "gitleaks", SIZE, mode=0o700)
    need(_sha(_read(root / "gitleaks", SIZE)) == PIN)
    _ordinary_file(root / "rules.toml", len(RULES), mode=0o600)
    need(_read(root / "rules.toml", 1024) == RULES)
    _ordinary_file(root / "empty-ignore", 0, mode=0o600)


def _isolation(before):
    # Reuse the earlier actual namespace parser, not a synthetic admission
    # witness. Only fixed procfs records, no sockets or network probes.
    from tools.operator_rehearsal import current_start_measurement as prior
    paths = {"status": "/proc/self/status", "devices": "/proc/net/dev",
             "ipv4_route": "/proc/net/route", "ipv6_route": "/proc/net/ipv6_route",
             "ipv4_fib": "/proc/net/fib_trie", "ipv6_addr": "/proc/net/if_inet6",
             "tcp": "/proc/net/tcp", "tcp6": "/proc/net/tcp6"}
    observed = {k: prior.read_proc(v) for k,v in paths.items()}
    observed.update(uid=os.getuid(), euid=os.geteuid(),
                    namespace=os.readlink("/proc/self/ns/net"))
    result = prior._namespace_eval(observed, before, os.geteuid())
    need(result["namespace"] == "ISOLATED_TRANSIENT_SNAPSHOT")
    return result["egress"]


def _limit_scanner():
    # Fixed trusted local scanner only. Bound file writes, CPU and open files;
    # no claim of actual Windows Job or complete physical containment.
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_REPORT, MAX_REPORT))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))


def _unique(items):
    result = {}
    for key, value in items:
        need(key not in result)
        result[key] = value
    return result


def _parse_report(raw, code, name, log, *, source=None):
    need(type(raw) is bytes and 0 < len(raw) <= MAX_REPORT
         and type(log) is bytes and 0 < len(log) <= MAX_LOG)
    # Strictly fixed test-case output. Discard paths, fingerprint, Match,
    # author/commit/raw fields entirely; no real report is exported.
    def invalid_constant(_):
        raise Hold("HOLD_INVALID_REPORT")
    rows = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique,
                      parse_constant=invalid_constant)
    need(type(rows) is list)
    expected = 0 if name == "clean" else 1
    need(len(rows) == expected and code == (0 if expected == 0 else 23))
    if expected:
        row = rows[0]
        need(type(row) is dict and set(row) == {
             "Author","Commit","Date","Description","Email","EndColumn","EndLine",
             "Entropy","File","Fingerprint","Match","Message","RuleID","Secret",
             "StartColumn","StartLine","SymlinkFile","Tags"}
             and row.get("RuleID") == RULE and row.get("Secret") == "REDACTED"
             and type(row.get("StartLine")) is int and row.get("StartLine") == row.get("EndLine") == 1
             and row.get("SymlinkFile") in ("", None))
        if source is not None:
            need(row.get("File") == str(source))
        # Even the literal harmless marker must not escape in a report;
        # use its presence only as a refusal, never output the raw record.
        need(MARKER not in raw)
    # Observed byte count must equal the *entire* fixed file. Reject unexpected
    # warnings/errors/size skips, no coverage inference from exit alone.
    text = log.decode("utf-8")
    lines = [line for line in text.splitlines() if line.strip()]
    need(len(lines) == 3 and re.fullmatch(r".* INF Overriding enabled rules: nz672-fixture-marker", lines[0]))
    total = len(CASES[name])
    need(re.fullmatch(r".* INF scanned ~" + str(total) + r" bytes \(" + str(total)
                      + r" bytes\) in [0-9.]+(?:ns|µs|ms|s)", lines[1]) is not None)
    if expected:
        need(re.fullmatch(r".* WRN leaks found: 1", lines[2]) is not None)
    else:
        need(re.fullmatch(r".* INF no leaks found", lines[2]) is not None)
    need(MARKER not in log)
    return {"case": name, "synthetic_files": 1, "scanned_bytes": total,
            "finding_count": expected, "exit_code": code,
            "rule_alias": "R0001" if expected else None,
            "redaction": "VERIFIED_FIXED_REPORT" if expected else "NO_FINDINGS"}


def _run_scan(root, name):
    report, log = root / (name + ".json"), root / (name + ".log")
    need(not report.exists() and not log.exists())
    argv = [str(root/"gitleaks"), "dir", "--no-banner", "--no-color", "--redact=100",
            "--exit-code", "23", "--report-format", "json", "--report-path", str(report),
            "--config", str(root/"rules.toml"), "--enable-rule", RULE,
            "--gitleaks-ignore-path", str(root/"empty-ignore"),
            "--ignore-gitleaks-allow", "--max-archive-depth", "0", "--max-decode-depth", "0",
            "--max-target-megabytes", "1", "--timeout", "5", str(root/name)]
    started = time.monotonic_ns()
    with log.open("xb") as stderr:
        result = subprocess.run(argv, cwd=root, env={"HOME":str(root),"PATH":"/usr/bin:/bin",
                                "LC_ALL":"C.UTF-8","GOMAXPROCS":"2"},
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=stderr, timeout=7, check=False, preexec_fn=_limit_scanner)
    elapsed = (time.monotonic_ns()-started)//1_000_000
    result = _parse_report(_read(report, MAX_REPORT), result.returncode, name,
                           _read(log, MAX_LOG), source=root/name/"fixture.txt")
    return {**result, "duration_ms": elapsed}


def child(root_arg, before):
    # Not a CLI entry. Even a direct call must use exactly our private fixed
    # corpus and distinct isolated namespace. No caller scan target/flags.
    try:
        need(_runtime() and re.fullmatch(r"net:\[[0-9]+\]", before))
        root = Path(root_arg)
        need(root.parent == Path("/tmp") and re.fullmatch(r"nz672-[a-zA-Z0-9_-]+", root.name))
        _verify_fixture(root)
        egress = _isolation(before)
        version = subprocess.run([str(root/"gitleaks"), "version"], cwd=root,
                                 env={"HOME":str(root),"PATH":"/usr/bin:/bin","LC_ALL":"C.UTF-8"},
                                 capture_output=True, timeout=3, check=False, preexec_fn=_limit_scanner)
        need(version.returncode == 0 and version.stdout.strip() == VERSION.encode() and not version.stderr)
        rows = []
        for name in CASES:
            need(_isolation(before) == egress)
            rows.append(_run_scan(root, name))
            need(_isolation(before) == egress)
        _verify_fixture(root, reports=True)
        print(json.dumps({"scope": "FIXED_SYNTHETIC_DIRECTORY_ONLY", "version": VERSION,
                          "namespace_before_after": egress, "cases": rows}, sort_keys=True))
        return 0
    except Exception:
        print('{"status":"HOLD_SCANNER_CHILD"}')
        return 3


def _run_child(root):
    from tools.operator_rehearsal import current_start_measurement as prior
    unshare = prior._trusted_executable("/usr/bin/unshare")
    python = prior._trusted_executable(sys.executable)
    before = os.readlink("/proc/self/ns/net")
    argv = [unshare, "--user", "--map-current-user", "--net", "--", python, "-I", "-S", "-B",
            "-c", CHILD_CODE, str(ROOT), str(root), before]
    started = time.monotonic_ns()
    p = subprocess.Popen(argv, cwd="/", env={"PATH":"/usr/bin:/bin","LC_ALL":"C.UTF-8"},
                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    try:
        raw, _ = p.communicate(timeout=18)
    except BaseException:
        try: os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError: pass
        p.wait(timeout=3)
        raise
    need(p.returncode == 0 and 0 < len(raw) <= MAX_REPORT)
    result = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    need(type(result) is dict and set(result) == {"scope","version","namespace_before_after","cases"}
         and result["scope"] == "FIXED_SYNTHETIC_DIRECTORY_ONLY" and result["version"] == VERSION
         and result["namespace_before_after"] == "ONLY_LOOPBACK_NO_EXTERNAL_ROUTE_ZERO_COUNTERS_SNAPSHOT"
         and type(result["cases"]) is list and len(result["cases"]) == 2)
    for row, name in zip(result["cases"], CASES):
        expected = int(name == "finding")
        need(type(row) is dict and set(row) == {"case","synthetic_files","scanned_bytes","finding_count",
             "exit_code","rule_alias","redaction","duration_ms"}
             and row["case"] == name and type(row["finding_count"]) is int and row["finding_count"] == expected
             and row["scanned_bytes"] == len(CASES[name]) and row["synthetic_files"] == 1
             and row["exit_code"] == (23 if expected else 0)
             and row["rule_alias"] == ("R0001" if expected else None)
             and row["redaction"] == ("VERIFIED_FIXED_REPORT" if expected else "NO_FINDINGS")
             and type(row["duration_ms"]) is int and 0 <= row["duration_ms"] <= 7000)
    return {**result, "child_elapsed_ms": (time.monotonic_ns()-started)//1_000_000}


def demo(scanner):
    base = {"operational_authority": False, "production_gate": "HOLD_HISTORICAL_SYNTHETIC_WINDOWS_GIT_HISTORY_ONLY",
            "scope": "FIXED_SYNTHETIC_DIRECTORY_ONLY", "scanner_sha256": PIN,
            "real_repository": "NOT_ACCESSED", "sast": "NOT_RUN", "dependencies": "NOT_RUN",
            "dast": "NOT_RUN", "history": "NOT_RUN", "rules": "CUSTOM_FIXED_HARMLESS_MARKER_NOT_DEFAULT_RULESET",
            "rule_config_sha256": _sha(RULES), "host_filesystem_containment": "NOT_QUALIFIED"}
    if not _runtime():
        return {**base, "status": "HOLD_REQUIRE_NONROOT_ISOLATED_LINUX"}
    sys.path.insert(0, str(ROOT))
    previous = os.umask(0o077)
    root = None
    try:
        root = Path(tempfile.mkdtemp(prefix="nz672-", dir="/tmp"))
        _private_directory(root)
        _binary(scanner, root/"gitleaks")
        for path, data in ((root/"rules.toml", RULES), (root/"empty-ignore", b"")):
            with path.open("xb") as file:
                need(file.write(data) == len(data))
        for name, data in CASES.items():
            (root/name).mkdir(mode=0o700)
            with (root/name/"fixture.txt").open("xb") as file:
                need(file.write(data) == len(data))
        _verify_fixture(root)
        evidence = _run_child(root)
        _verify_fixture(root, reports=True)
        # No recursive deletion, only fixed synthetic files after full
        # positive verification. Failed/uncertain attempts are retained.
        for name in CASES:
            (root/name/"fixture.txt").unlink()
            (root/name).rmdir()
        for name in ("gitleaks","rules.toml","empty-ignore","clean.json","clean.log","finding.json","finding.log"):
            (root/name).unlink()
        root.rmdir()
        need(not root.exists())
        return {**base, **evidence, "status": "PASS_ACTUAL_SYNTHETIC_SCANNER",
                "cleanup": "PRIVATE_SYNTHETIC_FIXTURE_REMOVED", "physical_process_tree": "NOT_QUALIFIED"}
    except (Exception, KeyboardInterrupt):
        # Do not claim cleanup or replay on a lost child/report. Any
        # retained folder contains only our synthetic bytes/pinned binary.
        return {**base, "status": "HOLD_SCANNER_OR_ISOLATION_OR_EVIDENCE",
                "finding_count": None, "cleanup": "HOLD_PRIVATE_FIXTURE_RETAINED_IF_CREATED"}
    finally:
        os.umask(previous)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--scanner", required=True, help="absolute path to already pinned local Linux binary")
    args = parser.parse_args(argv)
    result = demo(args.scanner)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "PASS_ACTUAL_SYNTHETIC_SCANNER" else 3


if __name__ == "__main__":
    raise SystemExit(main())
