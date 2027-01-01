"""Fixed offline supervisor for historical scoped quota fixtures (NZ707).

Run: python -I -S -B tests/run_scoped_budget_guarded.py
Selected Gemini fixtures only: append --selected-gemini (NZ711).
Each existing method executes once in a fresh nonroot private process; paired
restart phases share only their own disposable root and run in distinct PIDs.
The Python audit guard is not an OS sandbox. No production runtime is started.
"""
import os
import threading
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
TESTS = (
    ("test_scoped_cloud_budget", "ScopedTests", 9),
    ("test_multi_provider_scoped_budget", "MultiTests", 25),
)
RESTARTS = (
    ("test_scoped_cloud_budget.RestartTests.test_10_restart_guarded_two_processes", "SCOPED_RESTART_PHASE"),
    ("test_multi_provider_scoped_budget.RestartTests.test_restart", "MULTI_RESTART_PHASE"),
)
# Existing exact methods, not unittest discovery of other product tests.
SCOPED = (
    "project_calls_across_mids", "project_total_not_input", "account_and_shared_across_models_projects",
    "independent_scopes_positive_count_once", "default_unknown_stale_contradictory_and_stop",
    "duplicate_and_atomic_rollback", "uncertain_commit_readback_fresh_owner_no_replay",
    "legacy_or_settlement_drift_hold", "actual_serialized_race",
)
MULTI = (
    "mixed_project_mission", "shared_org_three_models", "full_tpm_output", "tpd_exact_and_one_over",
    "real_minute_reset_tpd_retained", "account_cap", "independent_groups_and_model_equality",
    "project_total_one_over", "admission_negatives", "identity_inflation", "rollback_actual_after_calls",
    "uncertain_real_commit", "legacy_row_rejected", "old_anchor_tamper", "actual_race",
    "anchored_policy_drift", "lost_readback", "mission_total_one_over", "model_rpd_baseline",
    "model_tpd_one_over", "exact_old_selected_rejects_new_single", "new_rejects_old_exact_tag",
    "stale_lock_handle_denied", "owner_loss_after_calls", "rotation_cannot_refund_daily",
)
SELECTORS = tuple(
    f"{module}.{cls}.test_{n:02d}_{suffix}"
    for (module, cls, count), suffixes in zip(TESTS, (SCOPED, MULTI))
    for n, suffix in enumerate(suffixes, 1)
)
SELECTED = tuple(
    f"test_selected_gemini_{kind}.SelectedGemini{cls}Tests.test_{n:02d}_{suffix}"
    for kind, cls, suffixes in (
        ("quota", "Quota", ("actual_quota_bound", "wrong_prompt", "wrong_scope_eid", "loss_after_quota",
                            "stop_after_quota", "context_bound", "tamper_quota_anchor", "wrong_receipt_after_reserve")),
        ("turn", "Turn", ("actual_full_turn", "wrong_model", "bad_usage", "wrong_action",
                          "stop_before_send", "loss_after_send", "tamper_quota_before_send", "wrong_response_digest")),
    ) for n, suffix in enumerate(suffixes, 1)
)
FORBIDDEN = {"app", "engine", "autonomous_engine", "external_providers", "gemini_api", "credentials"}


def require(ok):
    if not ok:
        raise RuntimeError("HOLD: guarded scoped quota test prerequisite")


def child(selector):
    selected = selector in SELECTED
    require(selected or selector in SELECTORS or selector in {name for name, _ in RESTARTS})
    require(os.umask(0o077) == 0o077)
    base = Path(os.environ["TMPDIR"]).parent
    require(base.parent == Path("/tmp") and base.name.startswith("nz707-quota-")
            and base.resolve() == base and base.stat().st_uid == os.geteuid()
            and base.stat().st_mode & 0o077 == 0)
    expected_env = {"HOME", "TMPDIR", "RSA_DATA", "LC_ALL", "NAZERA_SESSION_POLICY"}
    phase_keys = {key for name, key in RESTARTS if name == selector}
    require(set(os.environ) == expected_env | phase_keys
            and os.environ["NAZERA_SESSION_POLICY"] == "restricted"
            and all(os.environ[key] in {"A", "B"} for key in phase_keys))
    for name in ("HOME", "TMPDIR", "RSA_DATA"):
        p = Path(os.environ[name])
        require(p.parent == base and p.is_dir() and p.resolve() == p
                and p.stat().st_uid == os.geteuid() and p.stat().st_mode & 0o077 == 0)
    denied = []
    # Selected fixture imports real app/adapter classes only after test stubs
    # are installed. It exercises _GeminiMemorySocket, never a real socket.
    forbidden = FORBIDDEN - {"app", "autonomous_engine", "gemini_api"} if selected else FORBIDDEN
    if selected:
        require(sys.platform.startswith("linux") and Path("/proc/self/fd").is_dir())
        # The protected fixture imports these Python definitions; bootstrap
        # before the audit hook, then prohibit actual native lookup/calls.
        import ctypes
        import ctypes.wintypes
    runtime_roots = (Path(sys.base_prefix).resolve(), Path("/usr/lib"), Path("/usr/share/zoneinfo"))

    def reject(label):
        denied.append(label)
        raise PermissionError("offline scoped quota test")

    def resolve_at(raw, dir_fd=None):
        path = Path(os.fsdecode(raw))
        if dir_fd not in (None, -1) and not path.is_absolute():
            require(type(dir_fd) is int and dir_fd >= 0)
            path = Path(os.readlink(f"/proc/self/fd/{dir_fd}")) / path
        return path.resolve()

    opened = threading.local()
    if selected:
        # Python's `open` audit event omits dir_fd. Observe the actual fd
        # path while forwarding the unchanged OS call; do not mock results,
        # replace product path handling, or authorize a different target.
        actual_open = os.open
        def checked_open(path, flags, mode=0o777, *, dir_fd=None):
            before = getattr(opened, "path", None)
            try:
                opened.path = resolve_at(path, dir_fd)
                return actual_open(path, flags, mode, dir_fd=dir_fd)
            finally:
                opened.path = before
        os.open = checked_open

    def guard(event, args):
        if ((event == "import" and args and args[0].split(".", 1)[0] in forbidden)
                or event.startswith("socket.") or event in {"subprocess.Popen", "os.system",
                "os.posix_spawn", "os.spawn", "os.exec", "os.startfile", "webbrowser.open",
                "urllib.Request", "os.fork", "os.forkpty"}):
            reject(event)
        if selected and (event.startswith("ctypes.") or event == "os.chroot"):
            reject(event)
        if selected and event in {"os.mkdir", "os.remove", "os.rmdir", "os.rename", "os.link", "os.symlink"}:
            # Path-mutating calls include dir_fd in their audit event. The
            # selected fixture must keep every target beneath its temp root.
            if event == "os.mkdir":
                paths = ((args[0], args[2]),)
            elif event in {"os.remove", "os.rmdir"}:
                paths = ((args[0], args[1]),)
            elif event in {"os.rename", "os.link"}:
                paths = ((args[0], args[2]), (args[1], args[3]))
            else:
                reject(event)
            for raw, fd in paths:
                path = resolve_at(raw, fd)
                # Artifact traversal performs mkdir on each ancestor, then
                # expects EEXIST from the already-present /tmp. The fixed
                # system ancestor is not writable by our nonroot UID as a
                # directory entry under /; allow the real unchanged EEXIST.
                if (event == "os.mkdir" and path == Path("/tmp")
                        and path.is_dir() and not path.is_symlink()):
                    continue
                if not path.is_relative_to(base):
                    reject("outside disposable mutation: " + event)
        if event == "open" and isinstance(args[0], (str, bytes)) and isinstance(args[2], int):
            flags = args[2]
            path = getattr(opened, "path", None) or Path(os.fsdecode(args[0])).resolve()
            if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
                if not path.is_relative_to(base):
                    reject("outside disposable write")
            elif (not any(path.is_relative_to(p) for p in (base, ROOT, *runtime_roots))
                  and path not in {Path("/dev/null"), Path("/etc/localtime").resolve()}
                  and not (selected and flags & os.O_DIRECTORY and base.is_relative_to(path))):
                reject("outside fixture/runtime read")
        if event == "sqlite3.connect":
            raw = os.fsdecode(args[0])
            if raw != ":memory:":
                parsed = urlsplit(raw)
                if parsed.scheme not in {"", "file"} or parsed.netloc:
                    reject("outside disposable SQLite")
                path = Path(unquote(parsed.path)).resolve()
                if not path.is_relative_to(base):
                    reject("outside disposable SQLite")

    sys.addaudithook(guard)
    sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
    suite = unittest.defaultTestLoader.loadTestsFromName(selector)
    require(suite.countTestCases() == 1)
    result = unittest.TextTestRunner(verbosity=2, failfast=True).run(suite)
    if denied:
        print("AUDIT_DENIALS", sorted(set(denied)), flush=True)
    require(not denied and result.testsRun == 1 and not result.skipped)
    return 0 if result.wasSuccessful() else 1


def run_one(selector, base, phase=None):
    env = {"HOME": str(base / "home"), "TMPDIR": str(base / "temp"),
           "RSA_DATA": str(base / "profile"), "LC_ALL": "C.UTF-8", "NAZERA_SESSION_POLICY": "restricted"}
    if phase:
        env[phase[0]] = phase[1]
    # The only child process permitted by the supervisor is the exact current
    # Python executable, this file and a fixed test selector; no shell/SDK.
    print("SELECTOR", selector, *(phase or ()), flush=True)
    try:
        return subprocess.run([sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()),
                               "--child", selector], cwd=ROOT, env=env, timeout=85).returncode == 0
    except subprocess.TimeoutExpired:
        print("HOLD: selector timed out; no retry", flush=True)
        return False


def fresh():
    return tempfile.TemporaryDirectory(prefix="nz707-quota-", dir="/tmp")


def prepare(base):
    for name in ("home", "temp", "profile"):
        (base / name).mkdir(mode=0o700)


def main():
    require(os.name == "posix" and os.geteuid() != 0 and sys.flags.isolated
            and sys.flags.no_site and sys.flags.dont_write_bytecode)
    if len(sys.argv) == 3 and sys.argv[1] == "--child":
        return child(sys.argv[2])
    require(sys.argv[1:] in ([], ["--selected-gemini"]))
    selected = sys.argv[1:] == ["--selected-gemini"]
    require(tuple(map(len, (SCOPED, MULTI))) == tuple(count for _, _, count in TESTS))
    os.umask(0o077)
    failed = []
    total = 0
    for selector in SELECTED if selected else SELECTORS:
        with fresh() as scratch:
            base = Path(scratch)
            prepare(base)
            total += 1
            if not run_one(selector, base):
                failed.append(selector)
    for selector, key in () if selected else RESTARTS:
        with fresh() as scratch:
            base = Path(scratch)
            prepare(base)
            total += 1
            if not run_one(selector, base, (key, "A")):
                failed.append(selector + " phase A; B NOT_RUN (no replay)")
                continue
            total += 1
            if not run_one(selector, base, (key, "B")):
                failed.append(selector + " phase B")
    expected = 16 if selected else 38
    label = "Selected Gemini guarded selector phases" if selected else "Scoped quota guarded selector phases"
    print(f"{label}: {total-len(failed)}/{total} PASS; expected {expected}")
    for item in failed:
        print("HOLD", item)
    return int(bool(failed) or total != expected)


if __name__ == "__main__":
    raise SystemExit(main())
