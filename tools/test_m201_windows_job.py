"""NZ-002 — bounded disposable native Windows Job fixture. NOT_RUN.

Requires a separately authorized, credential-free Windows sandbox and an
EXTERNAL watchdog/kill-on-close boundary enclosing the *entire* fixture
process. Internal deadlines limit Python waits only: Win32 Job API calls,
managed_process.start_windows() and OS/filesystem cleanup cannot be preempted
reliably by Python. The external watchdog must tear down the Job/process
tree if the fixture does not exit, then independently confirm termination.

Future isolated qualification only:
  python -I -S -B tools/test_m201_windows_job.py

No production runner/--child, provider, or product suite is invoked here.
"""
import os
from pathlib import Path
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

RUNNER_DIR = Path(__file__).resolve().parent
PROJECT_DIR = RUNNER_DIR.parent
sys.path.insert(0, str(PROJECT_DIR))
import managed_process as mp

READ_LIMIT = 96
FIXTURE_DEADLINE = 12.0
CLEANUP_WAIT = 3.0


def _remaining(deadline):
    left = deadline - time.monotonic()
    if left <= 0:
        raise TimeoutError("native fixture deadline exceeded")
    return left


def _bounded_pipe_reader(pipe):
    """Only READ_LIMIT bytes; never block the test thread on readline()."""
    result = queue.Queue(maxsize=1)

    def read():
        try:
            result.put((pipe.readline(READ_LIMIT), None))
        except BaseException as exc:
            result.put((None, exc))

    thread = threading.Thread(target=read, name="nz002-pipe", daemon=True)
    thread.start()
    return thread, result


def _cleanup(process, job, reader):
    """Fail closed: a cleanup exception or nonzero Job accounting fails test."""
    errors = []
    if job is not None:
        try:
            job.terminate()
        except BaseException:
            errors.append("Job termination unconfirmed")
        try:
            count = job.active()
            if type(count) is not int or count != 0:
                errors.append("Job has active processes or invalid accounting")
        except BaseException:
            errors.append("Job accounting unavailable")
        try:
            job.close()
        except BaseException:
            errors.append("Job handle close unconfirmed")
    if process is not None:
        try:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=CLEANUP_WAIT)
            if process.poll() is None:
                errors.append("direct child still active")
        except BaseException:
            errors.append("direct child termination unconfirmed")
        if reader is not None:
            reader.join(timeout=CLEANUP_WAIT)
            if reader.is_alive():
                errors.append("pipe reader still active")
        # Never close a BufferedReader concurrently with its blocked reader:
        # Windows close may itself block. The independent outer OS boundary
        # must tear down remaining handles if this path is reached.
        if reader is None or not reader.is_alive():
            try:
                process.stdout.close()
            except BaseException:
                errors.append("pipe close failed")
    if errors:
        raise AssertionError("; ".join(errors))


@unittest.skipUnless(os.name == "nt", "requires native Windows Job Objects")
class DisposableWindowsJob(unittest.TestCase):
    def test_descendant_reaped_before_following_stage(self):
        # The trusted bootstrap may dispatch only after Job assignment.
        with tempfile.TemporaryDirectory(prefix="nz002-native-") as tmp:
            env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR") if k in os.environ}
            child = (
                "import subprocess,sys;"
                "p=subprocess.Popen([sys.executable,'-I','-S','-c',"
                "'import time;time.sleep(30)'],"
                "stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,"
                "stderr=subprocess.DEVNULL);"
                "print('CHILD',p.pid,flush=True)"
            )
            process = job = reader = None
            deadline = time.monotonic() + FIXTURE_DEADLINE
            try:
                process, job = mp.start_windows(
                    [sys.executable, "-I", "-S", "-c", child], cwd=tmp, env=env)
                reader, response = _bounded_pipe_reader(process.stdout)
                # Process wait and pipe read share one deadline, not two
                # successive 10-second budgets.
                process.wait(timeout=_remaining(deadline))
                try:
                    line, read_error = response.get(timeout=_remaining(deadline))
                except queue.Empty as exc:
                    raise TimeoutError("bounded native pipe read expired") from exc
                if read_error is not None:
                    raise AssertionError("native pipe read failed") from read_error
                match = re.fullmatch(rb"CHILD ([1-9][0-9]{0,9})\r?\n", line or b"")
                self.assertIsNotNone(match, "unexpected or truncated child evidence")
                self.assertLess(time.monotonic(), deadline)
                # The direct bootstrap/child exited, but the synthetic sleeping
                # descendant must still be accounted for by the actual Job.
                self.assertGreaterEqual(job.active(), 1)
                job.terminate()
                self.assertEqual(job.active(), 0)
                self.assertIsNotNone(process.poll())
            finally:
                # Executes on timeout, assertion failure, interruption, or
                # ordinary completion. Failure cannot result in a false PASS.
                _cleanup(process, job, reader)

    def test_pre_gate_assignment_failure_prevents_payload(self):
        with tempfile.TemporaryDirectory(prefix="nz002-native-deny-") as tmp:
            deadline = time.monotonic() + FIXTURE_DEADLINE
            marker = Path(tmp) / "should-not-exist"
            script = "from pathlib import Path;Path(" + repr(str(marker)) + ").write_text('BAD')"
            with patch.object(mp.WindowsJob, "assign",
                              side_effect=mp.JobFailure("synthetic assignment")):
                with self.assertRaises(mp.JobFailure):
                    mp.start_windows([sys.executable, "-I", "-S", "-c", script],
                                     cwd=tmp, env={"SystemRoot": os.environ.get("SystemRoot", "")})
            # A blocked Win32 call requires the external watchdog; this
            # elapsed-time assertion is an oracle, not a preemptive timer.
            self.assertLess(time.monotonic(), deadline)
            self.assertFalse(marker.exists())


class BoundedFixtureRegression(unittest.TestCase):
    def test_pipe_without_newline_does_not_block_fixture_thread(self):
        class StalledPipe:
            def __init__(self):
                self.gate = threading.Event()
                self.limit = None

            def readline(self, limit):
                self.limit = limit
                self.gate.wait(timeout=0.25)
                return b""

        pipe = StalledPipe()
        reader, result = _bounded_pipe_reader(pipe)
        try:
            with self.assertRaises(queue.Empty):
                result.get(timeout=0.02)
            self.assertEqual(pipe.limit, READ_LIMIT)
            self.assertTrue(reader.daemon)
        finally:
            pipe.gate.set()
            reader.join(timeout=0.5)
            self.assertFalse(reader.is_alive())

    def test_missing_positive_job_accounting_fails_even_after_close(self):
        class FakeJob:
            def __init__(self):
                self.calls = []

            def terminate(self):
                self.calls.append("terminate")

            def active(self):
                self.calls.append("active")
                return 1

            def close(self):
                self.calls.append("close")

        job = FakeJob()
        with self.assertRaisesRegex(AssertionError, "active processes"):
            _cleanup(None, job, None)
        self.assertEqual(job.calls, ["terminate", "active", "close"])


if __name__ == "__main__":
    unittest.main()
