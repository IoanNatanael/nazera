"""M135 offline qualification launcher. NEW_UNVALIDATED; review before use."""
import argparse
import configparser
import ctypes
from ctypes import wintypes
import shutil
import threading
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
MAX_OUTPUT = 1024 * 1024
STOP_GRACE = 5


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


def separate(*paths):
    for i, a in enumerate(paths):
        for b in paths[i+1:]:
            require(not inside(a, b) and not inside(b, a), "overlapping roots")


def trusted_metadata(src):
    # Narrow standalone git-init/fetch checkout contract. No external config
    # directives or helpers. Trust of binaries and filesystem is external.
    meta = src / ".git"
    require(meta.is_dir() and not meta.is_symlink() and meta.resolve() == meta,
            "standalone checkout required")
    require((meta / "HEAD").is_file() and not (meta / "HEAD").is_symlink(), "invalid HEAD")
    require((meta / "HEAD").read_text(encoding="ascii").strip() == SHA,
            "detached exact HEAD required before Git")
    for rel in ("objects/info/alternates", "objects/info/http-alternates",
                "refs/replace", "config.worktree", "commondir", "gitdir",
                "packed-refs", "info/attributes"):
        require(not (meta / rel).exists(), "unsupported Git metadata")
    require(not any((meta / "objects" / "pack").glob("*.promisor")), "promisor objects")
    config = meta / "config"
    require(config.is_file() and not config.is_symlink(), "invalid Git config")
    parser = configparser.ConfigParser(interpolation=None, strict=True)
    parser.read_string(config.read_text(encoding="utf-8"))
    require(not parser.defaults() and set(parser.sections()) == {"core"},
            "unsupported Git config section")
    allowed = {"repositoryformatversion": {"0"}, "filemode": {"true", "false"},
               "bare": {"false"}, "logallrefupdates": {"true", "false"},
               "autocrlf": {"false"}, "symlinks": {"true", "false"},
               "ignorecase": {"true", "false"}}
    require(all(k in allowed and v.lower() in allowed[k]
                for k, v in parser["core"].items()), "unsupported Git config option")


def verify_checkout(src, git, env):
    trusted_metadata(src)
    def run(*args):
        return subprocess.check_output(
            [str(git), "-c", "core.fsmonitor=false", "-c", "core.hooksPath=" + os.devnull,
             "-C", str(src), *args], env=env, stderr=subprocess.DEVNULL,
            timeout=30).decode("utf-8").strip()
    require(Path(run("rev-parse", "--show-toplevel")).resolve() == src, "not checkout root")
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
        require(kind == "blob" and mode == "100644", "unsupported tree entry")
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
        if os.name == "nt":
            self.read_roots.append(Path(sys.base_prefix, "DLLs").resolve())
        self.bound = {}
        self.listeners = {}
        self.lock = threading.RLock()
        self.denials = 0
        self.connects = 0
        self.probing = False

    def deny(self):
        if not self.probing:
            self.denials += 1
        raise PermissionError("M135 audit guard denied operation")

    def file(self, value, write=False, dir_fd=None):
        if dir_fd not in (None, -1):
            self.deny()
        if isinstance(value, int):
            self.deny()
        try:
            name = os.fsdecode(value)
            if not name or "\0" in name or name.startswith(("file:", "\\\\?\\", "\\\\.\\")):
                self.deny()
            path = Path(name).resolve()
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
        elif event in ("os.remove", "os.rmdir"):
            self.file(args[0], True, args[1])
        elif event in ("os.mkdir", "os.chmod"):
            self.file(args[0], True, args[2])
        elif event == "os.utime":
            self.file(args[0], True, args[3])
        elif event == "os.truncate":
            self.file(args[0], True)
        elif event in ("os.rename", "os.replace"):
            self.file(args[0], True, args[2])
            self.file(args[1], True, args[3])
        elif event in ("os.link", "os.symlink", "os.chown", "os.fchdir",
                       "subprocess.Popen", "os.system", "os.exec", "os.spawn",
                       "os.posix_spawn", "os.fork", "os.forkpty", "pty.spawn",
                       "ctypes.dlsym/handle"):
            self.deny()
        elif event in ("ctypes.dlopen", "ctypes.dlsym"):
            # Only the real profile_guard.acquire ownership path may resolve
            # these two kernel32 symbols; no DPAPI or general native allowance.
            frame = sys._getframe(1)
            owner = False
            while frame:
                if (frame.f_code.co_name == "acquire" and
                        frame.f_globals.get("__name__") == "profile_guard" and
                        Path(frame.f_code.co_filename).resolve() == self.src / "profile_guard.py"):
                    owner = True
                    break
                frame = frame.f_back
            allowed = (event == "ctypes.dlopen" and args == ("kernel32",)) or (
                event == "ctypes.dlsym" and getattr(args[0], "_name", None) == "kernel32"
                and args[1] in ("CreateMutexW", "CloseHandle"))
            if not (os.name == "nt" and owner and allowed):
                self.deny()
        elif event == "sqlite3.connect":
            self.file(args[0], True)
        elif event == "socket.bind":
            sock, address = args
            if not (self.loopback and sock.family == socket.AF_INET and
                    sock.type == socket.SOCK_STREAM and address == ("127.0.0.1", 0)):
                self.deny()
        elif event == "socket.connect":
            sock, address = args
            if not (self.loopback and sock.family == socket.AF_INET and
                    sock.type == socket.SOCK_STREAM and isinstance(address, tuple) and
                    len(address) == 2 and address[0] == "127.0.0.1" and self.live(address[1])):
                self.deny()
            self.connects += 1
        elif event == "socket.getaddrinfo":
            if not (self.loopback and args[0] == "127.0.0.1" and self.live(args[1])):
                self.deny()
        elif event in ("socket.gethostbyname", "socket.gethostbyaddr", "socket.getnameinfo",
                       "socket.sendto", "socket.sendmsg"):
            self.deny()

    def live(self, port):
        with self.lock:
            sock = self.listeners.get(port)
            if sock is None:
                return False
            try:
                valid = (sock.fileno() >= 0 and sock.getsockname() == ("127.0.0.1", port)
                         and sock.getsockopt(socket.SOL_SOCKET, socket.SO_ACCEPTCONN) == 1)
            except OSError:
                valid = False
            if not valid:
                self.listeners.pop(port, None)
            return valid

    def revoke(self, sock):
        self.bound.pop(sock, None)
        for port, listener in list(self.listeners.items()):
            if listener is sock:
                del self.listeners[port]

    def install(self):
        sys.addaudithook(self.audit)
        original_bind = socket.socket.bind
        original_listen = socket.socket.listen
        original_close = socket.socket.close
        original_detach = socket.socket.detach
        original_shutdown = socket.socket.shutdown
        original_connect = socket.socket.connect
        original_connect_ex = socket.socket.connect_ex
        guard = self

        def bind(sock, address):
            with guard.lock:
                try:
                    original_bind(sock, address)
                    guard.bound[sock] = sock.getsockname()
                except BaseException:
                    guard.revoke(sock)
                    raise

        def listen(sock, *args):
            with guard.lock:
                try:
                    address = guard.bound.get(sock)
                    if not guard.loopback or not address or address[0] != "127.0.0.1":
                        guard.deny()
                    original_listen(sock, *args)
                    if sock.getsockopt(socket.SOL_SOCKET, socket.SO_ACCEPTCONN) != 1:
                        guard.deny()
                    guard.listeners[address[1]] = sock
                except BaseException:
                    guard.revoke(sock)
                    raise

        def release(sock):
            with guard.lock:
                guard.revoke(sock)
                return original_close(sock)

        def detach(sock):
            with guard.lock:
                guard.revoke(sock)
                guard.deny()

        def shutdown(sock, how):
            with guard.lock:
                guard.revoke(sock)
                return original_shutdown(sock, how)

        def connect(sock, address):
            with guard.lock:
                return original_connect(sock, address)

        def connect_ex(sock, address):
            with guard.lock:
                return original_connect_ex(sock, address)

        socket.socket.bind = bind
        socket.socket.listen = listen
        socket.socket.close = release
        socket.socket.detach = detach
        socket.socket.shutdown = shutdown
        socket.socket.connect = connect
        socket.socket.connect_ex = connect_ex

    def negative_controls(self):
        self.probing = True
        try:
            probes = [
                ("open", (str(self.src / "ci_check.py"), "w", os.O_WRONLY)),
                ("open", (str(self.scratch.parent / "outside-probe"), "r", os.O_RDONLY)),
                ("socket.getaddrinfo", ("example.invalid", 443, 0, 0, 0)),
                ("subprocess.Popen", ("forbidden", [], None, None)),
                ("os.remove", (str(self.scratch / "probe"), 9)),
                ("ctypes.dlopen", ("crypt32",)),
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
    STATES = ("PASS", "SKIP", "FAIL", "ERROR")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.methods = dict.fromkeys(self.STATES, 0)
        self.subtests = dict.fromkeys(self.STATES, 0)
        self.special = dict(fixture_errors=0, fixture_skips=0,
                            expected_failures=0, unexpected_successes=0,
                            incomplete=0)
        self.active_test = None
        self.outcome = None

    def startTest(self, test):
        super().startTest(test)
        self.active_test = test
        self.outcome = None

    def mark(self, state):
        if self.outcome is None or self.STATES.index(state) > self.STATES.index(self.outcome):
            self.outcome = state

    def addSuccess(self, test):
        super().addSuccess(test)
        self.mark("PASS")

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.mark("FAIL")

    def addError(self, test, err):
        super().addError(test, err)
        if test is self.active_test:
            self.mark("ERROR")
        else:
            self.special["fixture_errors"] += 1

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        if isinstance(test, unittest.case._SubTest):
            self.subtests["SKIP"] += 1
            self.mark("SKIP")
        elif test is self.active_test:
            self.mark("SKIP")
        else:
            self.special["fixture_skips"] += 1

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        self.special["expected_failures"] += 1
        self.mark("FAIL")

    def addUnexpectedSuccess(self, test):
        super().addUnexpectedSuccess(test)
        self.special["unexpected_successes"] += 1
        self.mark("FAIL")

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        state = "PASS" if err is None else (
            "FAIL" if issubclass(err[0], test.failureException) else "ERROR")
        self.subtests[state] += 1
        if state != "PASS":
            self.mark(state)

    def stopTest(self, test):
        if self.outcome is None:
            self.special["incomplete"] += 1
            self.mark("ERROR")
        self.methods[self.outcome] += 1
        self.active_test = None
        super().stopTest(test)


def verdict(summary, expected, name):
    require(type(summary) is dict and set(summary) == {
        "methods", "subtests", "special", "tests_run", "denied",
        "loopback_connects", "negative_controls"}, "summary schema")
    def counters(obj, keys):
        require(type(obj) is dict and set(obj) == set(keys)
                and all(type(v) is int and v >= 0 for v in obj.values()), "counter schema")
    counters(summary["methods"], Counts.STATES)
    counters(summary["subtests"], Counts.STATES)
    counters(summary["special"], ("fixture_errors", "fixture_skips", "expected_failures",
                                  "unexpected_successes", "incomplete"))
    for key in ("tests_run", "denied", "loopback_connects"):
        require(type(summary[key]) is int and summary[key] >= 0, "counter type")
    require(summary["negative_controls"] is True and summary["denied"] == 0,
            "guard evidence invalid")
    require(name == SUITES[-1][0] or summary["loopback_connects"] == 0,
            "unexpected loopback")
    require(summary["tests_run"] == expected == sum(summary["methods"].values()),
            "incomplete methods")
    require(not any(summary["special"][k] for k in ("fixture_errors", "fixture_skips", "incomplete")),
            "fixture or incomplete outcome")
    require(summary["special"]["expected_failures"] + summary["special"]["unexpected_successes"]
            <= summary["methods"]["FAIL"] + summary["methods"]["ERROR"], "special count contradiction")
    for key in ("FAIL", "ERROR", "SKIP"):
        require(not summary["subtests"][key] or any(summary["methods"][k] for k in
                Counts.STATES[Counts.STATES.index(key):]), "subtest outcome contradiction")
    return "PASS" if (summary["methods"]["PASS"] == expected
        and not any(summary["subtests"][k] for k in ("FAIL", "ERROR", "SKIP"))
        and not any(summary["special"].values())) else "FAIL"


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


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
    summary = dict(methods=result.methods, subtests=result.subtests, special=result.special,
                   tests_run=result.testsRun, denied=guard.denials,
                   loopback_connects=guard.connects, negative_controls=True)
    require(not guard.listeners, "listener cleanup incomplete")
    print("M135_RESULT " + json.dumps(summary, sort_keys=True), flush=True)
    return 0 if verdict(summary, expected, name) == "PASS" and result.wasSuccessful() else 1


def sanitize(raw, roots):
    text = raw.decode("utf-8", "replace")
    for root in sorted(map(str, roots), key=len, reverse=True):
        text = text.replace(root, "<LAB>").replace(root.replace("\\", "/"), "<LAB>")
    text = re.sub(r"(?i)(api[_ -]?key|authorization|token|password)(\s*[:=]\s*)[^\s,;]+",
                  r"\1\2<REDACTED>", text)
    return text.replace("\r\n", "\n").encode("utf-8")


def _contained_process(cmd, src, scratch):
    """Reuse Windows Job containment, gated before test code launches."""
    if os.name != "nt":
        raise RuntimeError("HOLD_INTER_SUITE_CONTAINMENT: no per-suite OS gate")
    # Reuse the exact candidate's existing managed_process, not a second
    # process manager. Checkout bytes were verified before dispatch.
    import importlib.util
    path = src / "managed_process.py"
    require(path.is_file() and not path.is_symlink(),
            "trusted process lifecycle unavailable")
    spec = importlib.util.spec_from_file_location("_m199_process_gate", path)
    require(spec is not None and spec.loader is not None, "invalid managed process")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.start_windows(cmd, cwd=src, env=clean_env(scratch),
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def capture(cmd, src, scratch):
    # All five suites retain bounded capture/timeout. No suite launch without
    # an OS job assigned before the trusted bootstrap opens its execution gate.
    data = bytearray()
    overflow = threading.Event()
    reader_failed = threading.Event()
    proc = job = None
    proc, job = _contained_process(cmd, src, scratch)
    def drain():
        try:
            while True:
                chunk = proc.stdout.read1(65536)
                if not chunk:
                    break
                remaining = MAX_OUTPUT - len(data)
                data.extend(chunk[:remaining])
                if len(chunk) > remaining:
                    overflow.set()
                    break
        except BaseException:
            reader_failed.set()
    reader = threading.Thread(target=drain, daemon=True)
    reader.start()
    deadline = time.monotonic() + TIMEOUT
    reason = None
    direct_stopped = False
    descendants_stopped = False
    try:
        try:
            while proc.poll() is None:
                if overflow.is_set() or reader_failed.is_set():
                    reason = "OUTPUT_LIMIT_OR_READ_ERROR"
                    break
                if time.monotonic() >= deadline:
                    reason = "TIMEOUT"
                    break
                time.sleep(.025)
        except KeyboardInterrupt:
            reason = "OPERATOR_STOP"
    finally:
        try:
            # Even clean child exit does not prove descendants are gone.
            # Terminate and read actual OS job accounting before next suite.
            job.terminate()
            count = job.active()
            descendants_stopped = type(count) is int and count == 0
            if proc.poll() is None:
                proc.wait(timeout=STOP_GRACE)
            direct_stopped = proc.poll() is not None
        except (Exception, KeyboardInterrupt):
            reason = reason or "JOB_TERMINATION_UNCONFIRMED"
        # Always close the job even when termination/accounting failed.
        try:
            job.close()
        except (Exception, KeyboardInterrupt):
            descendants_stopped = False
            reason = reason or "JOB_CLOSE_UNCONFIRMED"
        reader.join(STOP_GRACE)
        if reader.is_alive() or not direct_stopped:
            reason = reason or "STOP_OR_PIPE_UNCONFIRMED"
        if not reader.is_alive():
            try:
                proc.stdout.close()
            except (OSError, ValueError):
                reason = reason or "PIPE_CLOSE_UNCONFIRMED"
    if overflow.is_set() or reader_failed.is_set():
        reason = reason or "OUTPUT_LIMIT_OR_READ_ERROR"
    if reason or not descendants_stopped or not direct_stopped:
        reason = reason or "DESCENDANT_TERMINATION_UNCONFIRMED"
    # Keep incomplete output; the parent persists it before checking gate.
    return bytes(data), proc.returncode, reason, direct_stopped, descendants_stopped

def durable_bytes(path, data):
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    require(path.read_bytes() == data, "evidence readback mismatch")


def persist(path, report):
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, sort_keys=True)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def parent(src, git, output, authorization):
    require(src.is_dir() and git.is_file(), "missing checkout or trusted Git executable")
    runner = Path(__file__).resolve()
    separate(src, output, runner, git, Path(sys.executable).resolve())
    trusted_metadata(src)
    # Private output directory: external ACL and trusted account mandatory.
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    manifest = output / "manifest.json"
    report = {"classification": "NEW_UNVALIDATED", "authorization_ref": authorization,
              "suites": [], "status": "BLOCKED", "platform": platform.platform(),
              "publication": "PRIVATE_REVIEW_REQUIRED"}
    root = None
    uncertain = False
    proposed = "BLOCKED"
    try:
        persist(manifest, report)
        root = Path(tempfile.mkdtemp(prefix="m137-")).resolve()
        separate(src, output, root, runner, git, Path(sys.executable).resolve())
        env = clean_env(root)
        report["candidate"] = verify_checkout(src, git, env)
        report["python"] = sys.version
        report["runner_sha256"] = hashlib.sha256(runner.read_bytes()).hexdigest()
        for name, count in SUITES:
            scratch = root / name
            scratch.mkdir()
            started = time.monotonic()
            cmd = [sys.executable, "-I", "-S", "-B", "-X", "utf8",
                   str(runner), "--child", str(src), str(scratch), name]
            entry = {"suite": name, "expected": count, "command": ["python", "-I", "-S",
                     "-B", "-X", "utf8", "<RUNNER>", "--child", "<SRC>", "<SCRATCH>", name],
                     "state": "STARTING"}
            report["suites"].append(entry)
            persist(manifest, report)
            uncertain = True
            try:
                raw, code, reason, child_stopped, descendants_stopped = capture(cmd, src, scratch)
            except (Exception, KeyboardInterrupt) as exc:
                # A failed bootstrap can be uncertain; no additional suite.
                entry.update(state="INCOMPLETE", termination="UNCERTAIN",
                             reason=type(exc).__name__ + ": OS containment unavailable",
                             descendants_stopped=False)
                persist(manifest, report)
                raise
            entry.update(exit_code=code, seconds=round(time.monotonic()-started, 3),
                         direct_child_stopped=child_stopped, descendants_stopped=descendants_stopped,
                         reason=reason,
                         state="INCOMPLETE" if reason else "CAPTURED")
            # Preserve raw privately before parsing or generating review draft.
            durable_bytes(output / (name + ".private.log"), raw)
            entry["raw_sha256"] = hashlib.sha256(raw).hexdigest()
            entry["raw_bytes"] = len(raw)
            entry["termination"] = "UNCERTAIN" if reason or not (child_stopped and descendants_stopped) else "JOB_ACCOUNTING_ZERO_CONFIRMED"
            persist(manifest, report)
            log = sanitize(raw, (src, root, runner.parent, output))
            durable_bytes(output / (name + ".review.log"), log)
            entry["review_sha256"] = hashlib.sha256(log).hexdigest()
            persist(manifest, report)
            if reason or not child_stopped or not descendants_stopped:
                entry["termination"] = "UNCERTAIN"
                persist(manifest, report)
                raise RuntimeError("capture interrupted")
            uncertain = False
            entry["termination"] = "JOB_ACCOUNTING_ZERO_CONFIRMED"
            verify_checkout(src, git, env)
            lines = [line[12:] for line in raw.decode("utf-8").splitlines()
                     if line.startswith("M135_RESULT ")]
            require(len(lines) == 1, "summary absent or duplicate")
            entry["counts"] = json.loads(lines[0], object_pairs_hook=unique_pairs)
            state = verdict(entry["counts"], count, name)
            require(code == {"PASS": 0, "FAIL": 1}[state], "exit/summary contradiction")
            entry["state"] = state
            persist(manifest, report)
        require(len(report["suites"]) == len(SUITES), "incomplete suites")
        verify_checkout(src, git, env)
        report["test_outcome"] = "PASS" if all(e["state"] == "PASS" for e in report["suites"]) else "FAIL"
        # No demonstrated external process-tree/OS containment verifier exists
        # in this mandate. Never promote local test evidence to qualification.
        report["external_gate"] = "NOT_VERIFIED_BY_RUNNER"
        proposed = "BLOCKED"
    except (Exception, KeyboardInterrupt) as exc:
        report["reason"] = type(exc).__name__ + ": qualification incomplete"
        proposed = "BLOCKED"
    finally:
        if root is not None and not uncertain:
            try:
                shutil.rmtree(root)
                require(not root.exists(), "cleanup incomplete")
                report["cleanup"] = "CONFIRMED"
            except (Exception, KeyboardInterrupt):
                report["cleanup"] = "FAILED"
                proposed = "BLOCKED"
        elif root is not None:
            report["cleanup"] = "PRESERVED_UNCERTAIN"
            # Scratch path is private evidence, never automatic publication.
            report["private_scratch"] = str(root)
            proposed = "BLOCKED"
        report["status"] = proposed
        try:
            for entry in report["suites"]:
                name = entry["suite"]
                for key, suffix in (("raw_sha256", ".private.log"), ("review_sha256", ".review.log")):
                    if key in entry:
                        require(hashlib.sha256((output / (name + suffix)).read_bytes()).hexdigest()
                                == entry[key], "evidence integrity mismatch")
            persist(manifest, report)
        except (Exception, KeyboardInterrupt):
            # Previous checkpoint was BLOCKED; never emit success on failed commit.
            report["status"] = "BLOCKED"
            report["finalization"] = "FAILED"
            try:
                persist(manifest, report)
            except (Exception, KeyboardInterrupt):
                pass
            print("STATUS: BLOCKED")
            return 2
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
        code = main()
    except SystemExit as exc:
        if exc.code == 0:
            raise
        print("STATUS: BLOCKED")
        raise SystemExit(2)
    except (Exception, KeyboardInterrupt):
        print("STATUS: BLOCKED")
        raise SystemExit(2)
    raise SystemExit(code)
