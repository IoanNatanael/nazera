"""M147 project engineering adapter. Trusted host only; never import into the worker."""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable
import hashlib
import json
import math
import select
import os
import queue
import re
import signal
import stat
import subprocess
import tempfile
import threading
import time

REPO = "IoanNatanael/nazera"
ALLOWED_REPOS = frozenset({"IoanNatanael/nazera", "IoanNatanael/nazera-missions"})
VERSION = "1.0"
HEX = re.compile(r"[0-9a-f]{40}\Z")
BRANCH = re.compile(r"(?:candidate|lab)/[A-Za-z0-9][A-Za-z0-9._/-]{0,150}\Z")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,100}\Z")
MAX_LINE = 2_000_000


def valid_repo(repo) -> bool:
    return isinstance(repo, str) and repo in ALLOWED_REPOS


def github_remote_for(repo: str) -> str:
    if not valid_repo(repo):
        raise ValueError("unsupported repo")
    return f"https://github.com/{repo}.git"


class RelayFailure(RuntimeError):
    """Host-owned bounded diagnostic, never raw provider text."""
    def __init__(self, code, *, diagnostic=None):
        super().__init__(code)
        self.code = code
        self.diagnostic = dict(diagnostic or {})


@dataclass(frozen=True)
class Request:
    mission_id: str
    attempt_id: str
    repo: str
    worktree: Path
    branch: str
    prompt: str
    deadline: float  # epoch seconds
    calls: int
    source_ref: str = ""
    source_commit: str = ""
    source_path: str = ""
    source_blob: str = ""
    delivery: str = "GIT"  # legacy default; v2 runtime requires explicit mode
    tests: tuple = ()  # tuple of argv tuples from trusted mandate


@dataclass(frozen=True)
class Publication:
    commit: str
    diff_sha256: str
    changed_files: int


@dataclass(frozen=True)
class Authority:
    # Construct only from external trusted runtime, not mission text or repo config.
    worktree: Path
    branch: str
    base_sha: str
    cli: Path
    cli_sha256: str
    cli_version: str
    model: str
    max_calls: int
    expires: float
    # Recheck STOP/PAUSE, free-only provider readiness, and data clearance.
    ready: Callable[[], bool]
    # Called by the host, never by model tools. Must reserve quota before send.
    relay: Callable[[dict, float], dict]
    # Independent scoped publisher: bundle, exact branch/base, deadline, cancel.
    # Returns independently verified remote SHA; raises on any uncertainty.
    publish: Callable[[Path, str, str, float, object], Publication]
    evidence_sink: Callable[[dict], None] | None = None
    preflight: Callable[[], str | None] | None = None


@dataclass(frozen=True)
class Result:
    status: str
    effect: str
    fallback_safe: bool
    reason_code: str
    model: str = ""
    cli_version: str = ""
    calls: int = 0  # relay attempts, not provider-reported token consumption
    commit: str = ""
    evidence: dict = field(default_factory=dict)
    version: str = VERSION
    provider: str = "gemini"


def _valid_branch(branch):
    return bool(BRANCH.fullmatch(branch) and ".." not in branch and "//" not in branch
                and all(p and not p.startswith(".") and not p.endswith((".", ".lock"))
                        for p in branch.split("/")))


def _file_sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _check(req, auth):
    if (not valid_repo(req.repo) or req.branch != auth.branch or not _valid_branch(req.branch)
            or not ID.fullmatch(req.mission_id) or not ID.fullmatch(req.attempt_id)
            or not HEX.fullmatch(auth.base_sha) or type(req.calls) is not int
            or not 1 <= req.calls <= auth.max_calls or not req.prompt
            or not math.isfinite(req.deadline) or not math.isfinite(auth.expires)
            or len(req.prompt.encode()) > 180000
            or req.delivery not in ("LOCAL", "GIT")
            or (req.source_commit and req.source_commit != auth.base_sha)
            or (req.delivery == "LOCAL" and auth.evidence_sink is None)
            or len(req.tests) > 16
            or any(not isinstance(cmd, tuple) or not cmd or len(cmd) > 32
                   or any(not isinstance(a, str) or not a or len(a) > 4096 or "\0" in a for a in cmd)
                   for cmd in req.tests)):
        return "AUTHORITY_MISMATCH"
    root = auth.worktree.resolve(strict=True)
    if (req.worktree.resolve(strict=True) != root or root == Path(root.anchor)
            or Path(__file__).resolve().is_relative_to(root)
            or auth.cli.resolve().is_relative_to(root)):
        return "PROJECT_SCOPE"
    if (not (root / ".git").is_dir() or (root / ".git").is_symlink()
            or (root / ".git/objects/info/alternates").exists()):
        return "ISOLATED_CLONE_REQUIRED"
    # The trusted provisioner must exclude confidential data/history, mount
    # aliases, external alternates and shared hardlinks before granting ready().
    if (not auth.cli.is_file() or auth.cli.is_symlink()
            or _file_sha(auth.cli) != auth.cli_sha256):
        return "CLI_INTEGRITY"
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", auth.model) or not auth.cli_version or auth.ready() is not True:
        return "READINESS_UNKNOWN"
    return None


def _command(auth, out, worker):
    # Linux namespace; Windows must host the adapter inside a dedicated WSL
    # Linux environment. No Windows host drive, network, or user home mounted.
    return ["/usr/bin/bwrap", "--unshare-all", "--unshare-user", "--disable-userns",
            "--die-with-parent", "--new-session", "--ro-bind", "/usr/bin", "/usr/bin",
            "--ro-bind", "/usr/lib", "/usr/lib", "--ro-bind", "/usr/lib64", "/usr/lib64",
            "--ro-bind", "/usr/share", "/usr/share",
            "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib",
            "--symlink", "usr/lib64", "/lib64", "--proc", "/proc", "--dev", "/dev",
            "--tmpfs", "/tmp", "--dir", "/etc", "--clearenv", "--setenv", "HOME", "/tmp",
            "--setenv", "PATH", "/usr/bin", "--setenv", "LANG", "C.UTF-8",
            "--bind", str(auth.worktree.resolve()), "/project",
            "--bind", str(out), "/out", "--ro-bind", str(auth.cli.resolve()), "/opencode",
            "--ro-bind", str(worker.resolve()), "/worker.py",
            "--chdir", "/project", "/usr/bin/python3", "/worker.py"]


def _kill(proc):
    if proc.poll() is None:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def _terminate(proc):
    try:
        _kill(proc)
        proc.wait(timeout=5)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def execute(req: Request, auth: Authority, cancel) -> Result:
    """No automatic retries. After launch, unknown effects prohibit fallback."""
    started = False
    calls = 0
    code = "EXECUTION_UNKNOWN"
    proc = None
    done = threading.Event()
    cleanup_failed = False
    provider_error = {}
    def stopped():
        return cancel.is_set() or time.time() >= min(req.deadline, auth.expires)
    def result(status, effect, reason, fallback=False, commit="", **evidence):
        if provider_error:
            evidence["provider_error"] = provider_error
        if started:
            evidence["workspace_retained"] = True
            evidence["attempt_id"] = req.attempt_id
        return Result(status, effect, fallback, reason, auth.model, auth.cli_version,
                      calls, commit, evidence)
    try:
        if stopped():
            return result("CANCELLED", "NONE", "STOP_OR_DEADLINE")
        problem = _check(req, auth)
        if problem:
            # Authority, data and billing failures are not eligible fallbacks.
            return result("BLOCKED", "NONE", problem)
        if auth.preflight is not None:
            reason = auth.preflight()
            if reason:
                return result("BLOCKED", "NONE", reason, reason in {"DAILY_LIMIT", "RPM_LIMIT", "TPM_LIMIT", "PROVIDER_UNAVAILABLE", "QUOTA_COOLDOWN"})
        if os.name != "posix" or not Path("/usr/bin/bwrap").is_file():
            return result("BLOCKED", "NONE", "ISOLATION_UNAVAILABLE", True)
        worker = Path(__file__).parent / "qualification" / "nx_project_worker.py"
        with tempfile.TemporaryDirectory(prefix="nx-project-output-") as tmp:
            out = Path(tmp)
            proc = subprocess.Popen(_command(auth, out, worker), stdin=subprocess.PIPE,
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                    env={}, start_new_session=True)
            started = True
            # STOP/deadline kills the namespace even while a host relay is
            # blocked in transport. In-flight external effects stay unknown.
            def watch_stop():
                while not done.wait(.1):
                    if stopped():
                        try:
                            _kill(proc)
                        except OSError:
                            pass
                        return
            threading.Thread(target=watch_stop, daemon=True).start()
            rows = queue.Queue(maxsize=32)
            reader_stop = threading.Event()
            reader_eof = threading.Event()
            def reader():
                # A descendant may retain the write end even after the launcher
                # exits. Never hold a BufferedReader lock across a blocking read.
                pending = bytearray()
                try:
                    fd = proc.stdout.fileno()
                    os.set_blocking(fd, False)
                    while not reader_stop.is_set():
                        if not select.select([fd], [], [], .2)[0]:
                            continue
                        try:
                            chunk = os.read(fd, 65536)
                        except BlockingIOError:
                            continue
                        if not chunk:
                            reader_eof.set()
                            if pending:
                                rows.put(bytes(pending), timeout=1)
                            break
                        pending.extend(chunk)
                        while not reader_stop.is_set():
                            end = pending.find(b"\n")
                            if end < 0:
                                if len(pending) > MAX_LINE:
                                    return
                                break
                            if end + 1 > MAX_LINE:
                                return
                            rows.put(bytes(pending[:end + 1]), timeout=1)
                            del pending[:end + 1]
                except (OSError, ValueError, queue.Full):
                    pass
                finally:
                    try:
                        rows.put(None, timeout=1)
                    except queue.Full:
                        pass
            read_thread = threading.Thread(target=reader, daemon=True)
            read_thread.start()
            def send(obj):
                data = memoryview(json.dumps(obj).encode() + b"\n")
                if len(data) > 4_000_000:
                    raise ValueError("relay frame")
                fd = proc.stdin.fileno()
                os.set_blocking(fd, False)
                while data:
                    if stopped() or auth.ready() is not True or proc.poll() is not None:
                        raise RuntimeError("send stopped")
                    if select.select([], [fd], [], .2)[1]:
                        try:
                            data = data[os.write(fd, data):]
                        except BlockingIOError:
                            pass
            completed = False
            observed = {"baseline": [], "final": []}
            cli_exit = None
            delta = None
            try:
                send(dict(prompt=req.prompt, branch=req.branch, base=auth.base_sha,
                          model=auth.model, version=auth.cli_version, delivery=req.delivery,
                          tests=req.tests, evidence=auth.evidence_sink is not None))
                while not stopped() and auth.ready() is True:
                    try:
                        line = rows.get(timeout=.2)
                    except queue.Empty:
                        if proc.poll() is not None:
                            break
                        continue
                    if line is None:
                        break
                    msg = json.loads(line)
                    if not isinstance(msg, dict) or completed:
                        completed = False
                        code = "INVALID_WORKER_EVENT"
                        break
                    if "call" in msg:
                        if calls >= req.calls:
                            code = "ATTEMPT_BUDGET"
                            break
                        body = msg["call"]
                        if (not isinstance(body, dict) or body.get("model") != auth.model
                                or body.get("stream") is not True):
                            code = "INVALID_PROVIDER_REQUEST"
                            break
                        calls += 1
                        # Relay must independently enforce credential exclusion,
                        # billing proof, exact endpoint/model and transactional quota.
                        try:
                            reply = auth.relay(body, min(req.deadline, auth.expires))
                        except RelayFailure as exc:
                            provider_error = exc.diagnostic
                            raise
                        if stopped() or auth.ready() is not True:
                            break
                        send(reply)
                    elif "evidence" in msg and auth.evidence_sink is not None:
                        event = msg["evidence"]
                        if not isinstance(event, dict):
                            raise ValueError("invalid evidence")
                        auth.evidence_sink(event)
                        kind = event.get("kind")
                        if kind == "test":
                            phase = event.get("phase")
                            if phase not in observed or type(event.get("exit")) is not int:
                                raise ValueError("invalid test evidence")
                            index = len(observed[phase])
                            if index >= len(req.tests) or event.get("argv") != list(req.tests[index]):
                                raise ValueError("test evidence mismatch")
                            observed[phase].append(event["exit"])
                        elif kind == "cli_exit":
                            if cli_exit is not None or type(event.get("exit")) is not int:
                                raise ValueError("invalid CLI evidence")
                            cli_exit = event["exit"]
                        elif kind == "delta":
                            if delta is not None or not re.fullmatch(r"[0-9a-f]{64}", event.get("sha256", "")) or type(event.get("changed_files")) is not int or event["changed_files"] < 0:
                                raise ValueError("invalid diff evidence")
                            delta = {"diff_sha256": event["sha256"], "changed_files": event["changed_files"]}
                    elif msg == {"completed": True}:
                        completed = True
                    else:
                        code = "INVALID_WORKER_EVENT"
                        break
                if completed and not stopped() and auth.ready() is True:
                    proc.wait(timeout=3)
                if stopped():
                    return result("CANCELLED", "UNKNOWN", "STOP_OR_DEADLINE")
                if auth.ready() is not True:
                    return result("BLOCKED", "UNKNOWN", "READINESS_REVOKED")
                if not completed or calls == 0 or proc.poll() != 0:
                    return result("UNCERTAIN", "UNKNOWN", code)
            finally:
                cleanup_failed = not _terminate(proc)
                done.set()
                # Give the reader a bounded chance to observe actual EOF after
                # launcher termination. A retained writer is not cleanup proof.
                read_thread.join(timeout=1)
                if read_thread.is_alive():
                    reader_stop.set()
                    read_thread.join(timeout=2.5)
                cleanup_failed = (cleanup_failed or read_thread.is_alive()
                                  or not reader_eof.is_set())
                proc.stdin.close()
                if not read_thread.is_alive():
                    proc.stdout.close()
                if cleanup_failed:
                    raise RuntimeError("namespace cleanup unverified")
            if auth.evidence_sink is not None:
                summary = dict(tests=observed, test_provenance="SANDBOX_SUPERVISOR_OBSERVED_NOT_INDEPENDENT_QUALIFICATION",
                               usage="LOCAL_ATTEMPTS_ONLY", **(delta or {}))
                if cli_exit is None or delta is None or any(len(v) != len(req.tests) for v in observed.values()):
                    return result("UNCERTAIN", "UNKNOWN", "EVIDENCE_INCOMPLETE", **summary)
                if cli_exit != 0 or any(observed["final"]):
                    return result("FAILED", "CONFIRMED", "CLI_OR_TEST_FAILED", **summary)
                if req.delivery == "LOCAL" or delta["changed_files"] == 0:
                    return result("SUCCESS", "CONFIRMED", "LOCAL_EXECUTION_OBSERVED" if req.delivery == "LOCAL" else "NO_CHANGES_TO_PUBLISH", **summary)
            # Never run host Git against mutable clone configuration. Only the
            # external publisher can import this candidate into a clean repo.
            bundle = out / "candidate.bundle"
            info = bundle.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 128_000_000:
                return result("UNCERTAIN", "UNKNOWN", "INVALID_BUNDLE")
            if stopped() or auth.ready() is not True:
                return result("CANCELLED", "UNKNOWN", "STOP_BEFORE_PUBLICATION")
            published = auth.publish(bundle, req.branch, auth.base_sha,
                                     min(req.deadline, auth.expires), cancel)
            if (not isinstance(published, Publication) or not HEX.fullmatch(published.commit)
                    or published.commit == auth.base_sha
                    or not re.fullmatch(r"[0-9a-f]{64}", published.diff_sha256)
                    or type(published.changed_files) is not int or published.changed_files < 0):
                return result("UNCERTAIN", "UNKNOWN", "PUBLICATION_UNVERIFIED")
            return result("SUCCESS", "CONFIRMED", "REMOTE_COMMIT_VERIFIED",
                          commit=published.commit, bundle_sha256=_file_sha(bundle),
                          diff_sha256=published.diff_sha256, changed_files=published.changed_files,
                          tests=observed if auth.evidence_sink is not None else "NOT_INDEPENDENTLY_VERIFIED",
                          test_provenance="SANDBOX_SUPERVISOR_OBSERVED_NOT_INDEPENDENT_QUALIFICATION" if auth.evidence_sink is not None else "UNKNOWN", usage="LOCAL_ATTEMPTS_ONLY")
    except Exception as exc:
        if cleanup_failed:
            return result("UNCERTAIN", "UNKNOWN", "PROCESS_CLEANUP_UNVERIFIED")
        if started and stopped():
            return result("CANCELLED", "UNKNOWN", "STOP_OR_DEADLINE")
        if isinstance(exc, RelayFailure):
            return result("BLOCKED", "UNKNOWN" if started else "NONE", exc.code)
        return result("UNCERTAIN" if started else "BLOCKED",
                      "UNKNOWN" if started else "NONE", "ADAPTER_ERROR")
    finally:
        done.set()
        if proc is not None and proc.poll() is None:
            _terminate(proc)
