"""M135 offline qualification launcher. NEW_UNVALIDATED; review before use."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import sysconfig
import platform
import tempfile
import time
import unittest

SHA = "6cb03e5058ecbf7ba0b0525fa48db65e701cc33b"
TREE = "15975771ed7a74781d8e5fa38c5b7d49a045db26"
SUITES = (
    ("test_intelligence_classic_qualification", 28),
    ("test_intelligence", 8),
    ("test_benchmark_reliability", 11),
    ("test_secure_http", 5),
    ("test_secure_http_completeness", 8),
)
TIMEOUT = 420


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def inside(path, root):
    return path == root or root in path.parents


def clean_env(root):
    # No inherited PATH, provider keys, proxy, Git configuration or user profile.
    env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR") if k in os.environ}
    for key in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TMP", "TEMP", "TMPDIR"):
        env[key] = str(root)
    env.update(RSA_DATA=str(root / "data"), NAZERA_SESSION_POLICY="restricted",
               PYTHONUTF8="1", PYTHONIOENCODING="utf-8", GIT_CONFIG_NOSYSTEM="1",
               GIT_CONFIG_GLOBAL=os.devnull, GIT_OPTIONAL_LOCKS="0",
               GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1")
    return env


def verify_checkout(src, git, env):
    def run(*args):
        return subprocess.check_output(
            [str(git), "-c", "core.fsmonitor=false", "-c", "core.hooksPath=" + os.devnull,
             "-C", str(src), *args], env=env, stderr=subprocess.DEVNULL,
            timeout=30).decode("utf-8").strip()
    require(Path(run("rev-parse", "--show-toplevel")).resolve() == src, "not checkout root")
    require((src / ".git").is_dir() and not (src / ".git").is_symlink(), "standalone checkout required")
    require(run("rev-parse", "--abbrev-ref", "HEAD") == "HEAD", "detached checkout required")
    require(run("rev-parse", "HEAD") == SHA and run("rev-parse", "HEAD^{tree}") == TREE,
            "candidate identity mismatch")
    require(not run("status", "--porcelain=v1", "--untracked-files=all", "--ignored"),
            "dirty or ignored files")
    # Verify actual tracked bytes, including paths hidden by Git index flags.
    entries = run("ls-tree", "-r", "HEAD").splitlines()
    require(len(entries) == 210, "unexpected tree size")
    for entry in entries:
        meta, name = entry.split("\t", 1)
        mode, kind, digest = meta.split()
        require(kind == "blob" and mode in ("100644", "100755"), "unsupported tree entry")
        path = src / name
        require(inside(path.resolve(), src) and path.is_file() and not path.is_symlink(),
                "invalid tracked path")
        raw = path.read_bytes()
        # Git blob bytes must match exactly; checkout with autocrlf=false.
        require(hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == digest,
                "tracked byte mismatch")
    return {"sha": SHA, "tree": TREE, "entries": len(entries)}


class Guard:
    """Python audit containment, NOT an OS sandbox."""
    def __init__(self, src, scratch, loopback):
        self.src, self.scratch, self.loopback = src, scratch, loopback
        self.read_roots = [src, scratch, Path(sysconfig.get_path("stdlib")).resolve(),
                           Path(sysconfig.get_path("platstdlib")).resolve()]
        self.ports = set()
        self.denials = 0
        self.connects = 0
        self.probing = False

    def deny(self):
        if not self.probing:
            self.denials += 1
        raise PermissionError("M135 audit guard denied operation")

    def file(self, value, write=False):
        if isinstance(value, int):
            self.deny()
        try:
            path = Path(os.fsdecode(value)).resolve()
        except (TypeError, ValueError, OSError):
            self.deny()
        if write:
            if not inside(path, self.scratch):
                self.deny()
        elif not any(inside(path, root) for root in self.read_roots):
            self.deny()
        # No access to Git metadata or third-party site-packages.
        if inside(path, self.src / ".git") or "site-packages" in path.parts:
            self.deny()

    def audit(self, event, args):
        if event == "open":
            path, mode, flags = args
            writing = bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT |
                                    os.O_TRUNC | os.O_APPEND))
            self.file(path, writing)
        elif event in ("os.listdir", "os.scandir", "os.chdir"):
            self.file(args[0] if args[0] is not None else os.getcwd())
        elif event in ("os.remove", "os.rmdir", "os.mkdir", "os.chmod", "os.utime", "os.truncate"):
            self.file(args[0], True)
        elif event in ("os.rename", "os.replace"):
            self.file(args[0], True)
            self.file(args[1], True)
        elif event in ("os.link", "os.symlink", "os.chown", "os.fchdir",
                       "subprocess.Popen", "os.system", "os.exec", "os.spawn",
                       "os.posix_spawn", "os.fork", "os.forkpty", "pty.spawn",
                       "ctypes.dlopen", "ctypes.dlsym"):
            self.deny()
        elif event == "sqlite3.connect":
            self.file(args[0], True)
        elif event == "socket.bind":
            sock, address = args
            if not (self.loopback and sock.family == socket.AF_INET and
                    address == ("127.0.0.1", 0)):
                self.deny()
        elif event == "socket.connect":
            sock, address = args
            if not (self.loopback and sock.family == socket.AF_INET and
                    isinstance(address, tuple) and address[0] == "127.0.0.1" and
                    address[1] in self.ports):
                self.deny()
            self.connects += 1
        elif event == "socket.getaddrinfo":
            if not (self.loopback and args[0] == "127.0.0.1" and args[1] in self.ports):
                self.deny()
        elif event in ("socket.gethostbyname", "socket.gethostbyaddr", "socket.getnameinfo",
                       "socket.sendto", "socket.sendmsg"):
            self.deny()

    def install(self):
        sys.addaudithook(self.audit)
        # Track only ephemeral listeners created by this process, never fixed ports.
        original = socket.socket.bind
        close = socket.socket.close
        guard = self

        def bind(sock, address):
            original(sock, address)
            if sock.family == socket.AF_INET and address == ("127.0.0.1", 0):
                guard.ports.add(sock.getsockname()[1])

        def release(sock):
            try:
                if sock.getsockopt(socket.SOL_SOCKET, socket.SO_ACCEPTCONN):
                    guard.ports.discard(sock.getsockname()[1])
            finally:
                close(sock)

        socket.socket.bind = bind
        socket.socket.close = release

    def negative_controls(self):
        self.probing = True
        try:
            probes = [
                ("open", (str(self.src / "ci_check.py"), "w", os.O_WRONLY)),
                ("open", (str(self.scratch.parent / "outside-probe"), "r", os.O_RDONLY)),
                ("socket.getaddrinfo", ("example.invalid", 443, 0, 0, 0)),
                ("subprocess.Popen", ("forbidden", [], None, None)),
            ]
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                probes.append(("socket.connect", (sock, ("192.0.2.1", 443))))
                probes.append(("socket.connect", (sock, ("127.0.0.1", 11434))))
                for event, args in probes:
                    try:
                        sys.audit(event, *args)
                    except PermissionError:
                        continue
                    raise RuntimeError("negative audit control failed: " + event)
        finally:
            self.probing = False


class Counts(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.methods = dict(PASS=0, FAIL=0, ERROR=0, SKIP=0)
        self.subtests = dict(PASS=0, FAIL=0, ERROR=0, SKIP=0)
        self.bad = None

    def startTest(self, test):
        super().startTest(test)
        self.bad = None

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.bad = "FAIL"

    def addError(self, test, err):
        super().addError(test, err)
        self.bad = "ERROR"

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        if isinstance(test, unittest.case._SubTest):
            self.subtests["SKIP"] += 1
        self.bad = "SKIP"

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        state = "PASS" if err is None else (
            "FAIL" if issubclass(err[0], test.failureException) else "ERROR")
        self.subtests[state] += 1
        if state != "PASS" and self.bad != "ERROR":
            self.bad = state

    def stopTest(self, test):
        self.methods[self.bad or "PASS"] += 1
        super().stopTest(test)


def child(src, scratch, name):
    require(name in dict(SUITES), "unknown suite")
    expected = dict(SUITES)[name]
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode, "interpreter isolation")
    require(scratch.is_dir() and not inside(scratch, src) and not inside(src, scratch), "scratch overlap")
    require(os.environ == clean_env(scratch), "unexpected child environment")
    require(os.environ.get("NAZERA_SESSION_POLICY") == "restricted", "startup policy")
    sys.path[:0] = [str(src), str(src / "tests")]
    guard = Guard(src, scratch, name == "test_secure_http_completeness")
    guard.install()
    guard.negative_controls()
    import ci_check
    env = ci_check.test_env(scratch)
    env["NAZERA_SESSION_POLICY"] = "restricted"
    os.environ.clear()
    os.environ.update(env)
    import restricted_policy
    import storage_paths
    require(restricted_policy.RESTRICTED_SESSION, "policy not Restricted")
    require(inside(storage_paths.user_data_root().resolve(), scratch), "profile outside scratch")
    require(not (storage_paths.user_data_root() / "gemini.json").exists(), "credential file present")
    suite = unittest.defaultTestLoader.loadTestsFromName(name)
    require(suite.countTestCases() == expected, "unexpected test count")
    result = unittest.TextTestRunner(verbosity=2, resultclass=Counts).run(suite)
    require(restricted_policy.RESTRICTED_SESSION and
            os.environ.get("NAZERA_SESSION_POLICY") == "restricted", "policy drift")
    summary = dict(methods=result.methods, subtests=result.subtests,
                   tests_run=result.testsRun, denied=guard.denials,
                   loopback_connects=guard.connects, negative_controls=True)
    print("M135_RESULT " + json.dumps(summary, sort_keys=True), flush=True)
    return 0 if (result.wasSuccessful() and result.methods["PASS"] == expected
                 and sum(result.subtests[k] for k in ("FAIL", "ERROR", "SKIP")) == 0
                 and not guard.denials) else 1


def sanitize(raw, roots):
    text = raw.decode("utf-8", "replace")
    for root in sorted(map(str, roots), key=len, reverse=True):
        text = text.replace(root, "<LAB>").replace(root.replace("\\", "/"), "<LAB>")
    text = re.sub(r"(?i)(api[_ -]?key|authorization|token|password)(\s*[:=]\s*)[^\s,;]+",
                  r"\1\2<REDACTED>", text)
    return text.replace("\r\n", "\n").encode("utf-8")


def parent(src, git, output, authorization):
    require(src.is_dir() and git.is_file(), "missing checkout or trusted Git executable")
    require(not inside(Path(__file__).resolve(), src), "runner must be outside candidate")
    require(not inside(output, src) and not inside(src, output), "output overlaps source")
    output.mkdir(parents=False, exist_ok=False)
    report = {"classification": "NEW_UNVALIDATED", "authorization_ref": authorization,
              "suites": [], "status": "BLOCKED", "platform": platform.platform()}
    try:
        with tempfile.TemporaryDirectory(prefix="m135-") as td:
            root = Path(td).resolve()
            require(not inside(root, src), "temporary directory overlaps source")
            env = clean_env(root)
            report["candidate"] = verify_checkout(src, git, env)
            report["python"] = sys.version
            report["runner_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
            for name, count in SUITES:
                scratch = root / name
                scratch.mkdir()
                started = time.monotonic()
                cmd = [sys.executable, "-I", "-S", "-B", "-X", "utf8",
                       str(Path(__file__).resolve()), "--child", str(src), str(scratch), name]
                entry = {"suite": name, "expected": count, "command": ["python", "-I", "-S",
                         "-B", "-X", "utf8", "<RUNNER>", "--child", "<SRC>", "<SCRATCH>", name]}
                timed_out = False
                try:
                    proc = subprocess.run(cmd, cwd=src, env=clean_env(scratch),
                                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                          timeout=TIMEOUT)
                    raw, entry["exit_code"] = proc.stdout, proc.returncode
                except subprocess.TimeoutExpired as exc:
                    raw, entry["exit_code"] = exc.stdout or b"", 124
                    timed_out = True
                entry["seconds"] = round(time.monotonic() - started, 3)
                log = sanitize(raw, (src, root, Path(__file__).resolve().parent))
                (output / (name + ".log")).write_bytes(log)
                entry["log_sha256"] = hashlib.sha256(log).hexdigest()
                lines = [line[12:] for line in log.decode().splitlines()
                         if line.startswith("M135_RESULT ")]
                if len(lines) == 1:
                    entry["counts"] = json.loads(lines[0])
                report["suites"].append(entry)
                verify_checkout(src, git, env)
                # No retry; stop on missing guard evidence, guard denial or timeout.
                if timed_out or "counts" not in entry or entry["counts"]["denied"]:
                    raise RuntimeError("suite incomplete or guard denied")
            report["status"] = "PASS" if len(report["suites"]) == len(SUITES) and all(
                e["exit_code"] == 0 and e["counts"]["methods"]["PASS"] == e["expected"]
                for e in report["suites"]) else "FAIL"
    except Exception as exc:
        report["reason"] = sanitize(str(exc).encode("utf-8"), (src, output)).decode("utf-8")[:300]
    finally:
        (output / "manifest.json").write_text(json.dumps(report, indent=2, sort_keys=True),
                                             encoding="utf-8")
        print("STATUS: " + report["status"])
    return {"PASS": 0, "FAIL": 1, "BLOCKED": 2}[report["status"]]


def main():
    if len(sys.argv) == 5 and sys.argv[1] == "--child":
        return child(Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve(), sys.argv[4])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", required=True, type=Path)
    parser.add_argument("--git", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--authorization", required=True)
    args = parser.parse_args()
    require(bool(re.fullmatch(r"M-[0-9]+", args.authorization)), "mandate identifier required")
    return parent(args.checkout.resolve(), args.git.resolve(), args.output.resolve(), args.authorization)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        print("STATUS: BLOCKED")
        raise SystemExit(2)
