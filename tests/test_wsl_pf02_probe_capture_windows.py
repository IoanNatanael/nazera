"""Opt-in NZ-101 local transport fixture. Never dispatch the model argv."""
import os
from pathlib import Path
import subprocess
import sys
import time
import unittest
from hashlib import sha256

from tools import wsl_pf02_probe_capture as model
from tools.wsl_pf02_staging_probe import build_script

_TEXT = b"NZ101 marker\n" + b"synthetic text\n" * 100
_CHILD = r"""
import sys
data = sys.stdin.buffer.read(1514)
if data != b'NZ101 marker\n' + b'synthetic text\n' * 100:
    sys.exit(12)
sys.stdout.buffer.write(b'NZ101 accepted\x00\n')
sys.stderr.buffer.write(b'diagnostic\xff\n')
sys.exit(7)
"""
_EXE_HASH = "d87063e5597f257004c731b66c59c56c91038861c6877b1a3dca6b8c4e919125"


class _LocalPort:
    child = None
    error = None
    sent = 0
    exited = False
    released = False
    stdin_close_attempted = False
    stdin_close_confirmed = False
    stop_attempted = False
    stop_confirmed = False
    cleanup_confirmed = False
    cleanup_debt = ()

    @property
    def ownership_retained(self):
        return (self.child is not None or self.released) and not self.cleanup_confirmed

    def start(self, argv, until):
        import _winapi
        import msvcrt

        exe = Path(sys.executable).resolve(strict=True)
        if (self.child is not None or self.released or argv != model._ARGV
                or exe.name.lower() != "python.exe"
                or sha256(exe.read_bytes()).hexdigest() != _EXE_HASH):
            raise ValueError("fixture identity")
        if time.monotonic() >= until:
            raise TimeoutError
        self.child = subprocess.Popen(
            [str(exe), "-I", "-S", "-B", "-c", _CHILD],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            bufsize=0, close_fds=True, env={"SystemRoot": os.environ["SystemRoot"]},
            cwd=exe.parent, creationflags=subprocess.CREATE_NO_WINDOW)
        self.readers = {name: msvcrt.get_osfhandle(getattr(self.child, name).fileno())
                        for name in ("stdout", "stderr")}
        self.peek = _winapi.PeekNamedPipe
        os.set_blocking(self.child.stdin.fileno(), False)
        return "nz101-local", self.child.pid

    def step(self, pending, limit, until):
        p = self.child
        while time.monotonic() < until:
            for name, handle in list(self.readers.items()):
                try:
                    available = self.peek(handle, 0)[0]
                except BrokenPipeError:
                    del self.readers[name]
                    return name, b""
                if available:
                    return name, os.read(getattr(p, name).fileno(), min(limit, available))
            if not self.exited and p.poll() is not None:
                self.exited = True
                return "exit", p.returncode
            if pending is not None:
                if pending != _TEXT[self.sent:self.sent + 1024]:
                    raise ValueError("unexpected input")
                if not pending:
                    if self.stdin_close_attempted:
                        raise ValueError("stdin close already attempted")
                    self.stdin_close_attempted = True
                    p.stdin.close()
                    if p.stdin.closed is not True:
                        raise ValueError("stdin close unconfirmed")
                    self.stdin_close_confirmed = True
                    return "closed", None
                n = p.stdin.write(pending)
                if n:
                    self.sent += n
                    return "written", n
            time.sleep(min(.002, max(0, until - time.monotonic())))
        return "timeout", None

    def stop(self, until):
        if self.stop_attempted or time.monotonic() >= until:
            return False
        self.stop_attempted = True
        if self.child.poll() is None:
            if time.monotonic() >= until:
                return False
            self.child.kill()
        self.stop_confirmed = time.monotonic() < until
        return self.stop_confirmed

    def release(self, until):
        p = self.child
        if self.released:
            return False
        self.released = True  # burn even if partial start left no child identity
        self.cleanup_debt = ("release_in_progress",)
        debt = []

        def mark(reason):
            debt.append(reason)
            self.cleanup_debt = tuple(debt)

        def attempt(name, operation):
            # One independent operation, never dispatched after observed expiry.
            if time.monotonic() >= until:
                mark(name + ":deadline")
                return False, None
            try:
                value = operation()
            except Exception:
                mark(name + ":error")
                return False, None
            if time.monotonic() >= until:
                mark(name + ":late")
                return False, None
            return True, value

        if p is None:
            mark("child:unconfirmed")
            return False

        polled, code = attempt("poll", p.poll)
        if self.stop_attempted and not self.stop_confirmed:
            mark("stop:unconfirmed")
        elif polled and code is None and not self.stop_attempted:
            stopped, result = attempt("stop", lambda: self.stop(until))
            if stopped and result is not True:
                mark("stop:unconfirmed")

        def wait_child():
            remaining = until - time.monotonic()
            if remaining <= 0:
                raise TimeoutError
            result = p.wait(timeout=remaining)
            if type(result) is not int or type(p.returncode) is not int or result != p.returncode:
                raise ValueError("exit unconfirmed")
            return result

        # Do not let a failed poll/stop/wait skip independent pipe closes.
        exited, _ = attempt("wait", wait_child)

        def close_stream(name):
            stream = getattr(p, name)
            if name == "stdin" and self.stdin_close_attempted:
                # A failed earlier close is not retryable, even if it reported
                # closed later. Preserve uncertainty and continue other pipes.
                if not self.stdin_close_confirmed or stream.closed is not True:
                    raise ValueError("prior stdin close unconfirmed")
                return
            if stream.closed is True:
                raise ValueError("unexpected preclosed pipe")
            if time.monotonic() >= until:
                raise TimeoutError
            if name == "stdin":
                self.stdin_close_attempted = True
            stream.close()
            if stream.closed is not True:
                raise ValueError("pipe close unconfirmed")
            if name == "stdin":
                self.stdin_close_confirmed = True

        for name in ("stdin", "stdout", "stderr"):
            attempt(name, lambda name=name: close_stream(name))

        # CPython Windows keeps the process handle after wait(). Never discard
        # that control handle without positive exit evidence, even if pipe
        # cleanup was complete. A failed pipe must not suppress a safe close.
        def close_handle():
            handle = p._handle
            if handle.closed is True:
                raise ValueError("unexpected preclosed handle")
            if time.monotonic() >= until:
                raise TimeoutError
            handle.Close()
            if handle.closed is not True:
                raise ValueError("handle close unconfirmed")

        if exited:
            attempt("handle", close_handle)
        else:
            mark("handle:exit_unconfirmed")
        if time.monotonic() >= until:
            mark("release:deadline")
        self.cleanup_debt = tuple(debt)
        self.cleanup_confirmed = not debt
        return self.cleanup_confirmed


def _record(method):
    def checked(self, *args):
        try:
            return method(self, *args)
        except Exception as exc:
            self.error = self.error or repr(exc)
            raise
    return checked


class _Observed(_LocalPort):
    start = _record(_LocalPort.start)
    step = _record(_LocalPort.step)
    stop = _record(_LocalPort.stop)
    release = _record(_LocalPort.release)


class WindowsTransport(unittest.TestCase):
    def test_pin(self):
        script = build_script()
        self.assertEqual((len(script), sha256(script).hexdigest()), (19766, model._PIN))
        from unittest.mock import patch
        with patch.object(model, "_capture") as dispatch:
            port = object()
            model.capture(port, script)
            dispatch.assert_called_once_with(port, script, 19766, model._PIN, time.monotonic)

    @unittest.skipUnless(sys.platform == "win32" and os.getenv("NZ101_LOCAL") == "1",
                         "explicit Windows synthetic campaign only")
    def test_local_child(self):
        port = _Observed()
        r = model._capture(port, _TEXT, len(_TEXT), sha256(_TEXT).hexdigest(), time.monotonic)
        self.assertIsNone(port.error, port.error)
        self.assertIsNone(r.fault)
        p = port.child
        self.assertEqual((r.pid, r.written, r.exit_code, p.poll()), (p.pid, 1513, 7, 7))
        self.assertEqual((r.stdout, r.stderr), (b"NZ101 accepted\x00\n", b"diagnostic\xff\n"))
        self.assertTrue(r.closed and r.drained and r.cleanup and p._handle.closed)
        self.assertTrue(all(s.closed for s in (p.stdin, p.stdout, p.stderr)))
        self.assertEqual((r.status, r.stopped), ("HOLD", None))
        print(r.session, r.pid, r.started, r.ended, r.input_sha256, r.streams())


class _FakeChild:
    """Pure Python fixture for release. No process, OS or handle API calls."""

    def __init__(self, faults=(), late=None, running=False):
        self.now = 10
        self.calls = []
        self.faults = set(faults)
        self.late = late
        self.returncode = None if running else 7
        self.stdin = self.Stream(self, "stdin")
        self.stdout = self.Stream(self, "stdout")
        self.stderr = self.Stream(self, "stderr")
        self._handle = self.Handle(self)

    def effect(self, name):
        if self.now >= 20:
            raise AssertionError("operation after deadline")
        self.calls.append(name)
        if name == self.late:
            self.now = 20
        if name in self.faults:
            raise OSError("synthetic " + name)

    def poll(self):
        self.effect("poll")
        return self.returncode

    def wait(self, timeout):
        if not 0 < timeout <= 10:
            raise AssertionError("unbounded wait")
        self.effect("wait")
        self.returncode = 7
        return self.returncode

    def kill(self):
        self.effect("kill")

    class Stream:
        def __init__(self, child, name):
            self.child, self.name = child, name
            self.closed = False

        def close(self):
            self.child.effect(self.name)
            self.closed = True

    class Handle:
        def __init__(self, child):
            self.child = child
            self.closed = False

        def Close(self):
            self.child.effect("handle")
            self.closed = True


class MockRelease(unittest.TestCase):
    def release(self, child, setup=None):
        from unittest.mock import patch
        port = _LocalPort()
        port.child = child
        with patch.object(time, "monotonic", lambda: child.now):
            if setup:
                setup(port)
            result = port.release(20)
            before = list(child.calls)
            debt = port.cleanup_debt
            self.assertFalse(port.release(20))
            self.assertEqual(child.calls, before)
            self.assertEqual(port.cleanup_debt, debt)
        self.assertIs(port.child, child)
        return port, result

    def test_wait_failure_still_closes_all_pipes_and_retains_handle(self):
        child = _FakeChild(faults=("wait",))
        port, result = self.release(child)
        self.assertFalse(result)
        self.assertEqual(child.calls, ["poll", "wait", "stdin", "stdout", "stderr"])
        self.assertTrue(all(s.closed for s in (child.stdin, child.stdout, child.stderr)))
        self.assertFalse(child._handle.closed)
        self.assertIn("wait:error", port.cleanup_debt)
        self.assertIn("handle:exit_unconfirmed", port.cleanup_debt)
        self.assertTrue(port.ownership_retained)

    def test_each_close_failure_is_sticky_and_other_closes_attempted(self):
        for fault in ("stdin", "stdout", "stderr", "handle"):
            with self.subTest(fault=fault):
                child = _FakeChild(faults=(fault,))
                port, result = self.release(child)
                self.assertFalse(result)
                self.assertEqual(child.calls, ["poll", "wait", "stdin", "stdout", "stderr", "handle"])
                self.assertIn(fault + ":error", port.cleanup_debt)
                self.assertTrue(port.ownership_retained)
                for name in ("stdin", "stdout", "stderr", "handle"):
                    resource = child._handle if name == "handle" else getattr(child, name)
                    self.assertEqual(resource.closed, name != fault)

    def test_expiry_during_each_operation_skips_remaining_effects(self):
        ordered = ["poll", "wait", "stdin", "stdout", "stderr", "handle"]
        for late in ordered:
            with self.subTest(late=late):
                child = _FakeChild(late=late)
                port, result = self.release(child)
                self.assertFalse(result)
                self.assertTrue(port.ownership_retained)
                self.assertEqual(child.calls, ordered[:ordered.index(late) + 1])
                self.assertIn(late + ":late", port.cleanup_debt)
                if late != "handle":
                    self.assertFalse(child._handle.closed)

    def test_poll_or_stop_failure_does_not_skip_wait_and_closes(self):
        for fault in ("poll", "kill"):
            child = _FakeChild(faults=(fault,), running=True)
            port, result = self.release(child)
            self.assertFalse(result)
            self.assertTrue(port.ownership_retained)
            self.assertEqual(child.calls[-5:], ["wait", "stdin", "stdout", "stderr", "handle"])
            self.assertTrue(child._handle.closed)
            self.assertIn(("poll" if fault == "poll" else "stop") + ":error", port.cleanup_debt)
            self.assertLessEqual(child.calls.count("kill"), 1)

    def test_previous_uncertain_close_or_stop_never_retried(self):
        child = _FakeChild(running=True)

        def setup(port):
            port.stdin_close_attempted = True
            port.stdin_close_confirmed = False
            port.stop_attempted = True
            port.stop_confirmed = False

        port, result = self.release(child, setup)
        self.assertFalse(result)
        self.assertTrue(port.ownership_retained)
        self.assertEqual(child.calls, ["poll", "wait", "stdout", "stderr", "handle"])
        self.assertIn("stdin:error", port.cleanup_debt)
        self.assertIn("stop:unconfirmed", port.cleanup_debt)

    def test_clean_release_and_prior_confirmed_stdin(self):
        child = _FakeChild()

        def setup(port):
            child.stdin.closed = True
            port.stdin_close_attempted = True
            port.stdin_close_confirmed = True

        port, result = self.release(child, setup)
        self.assertTrue(result)
        self.assertEqual(child.calls, ["poll", "wait", "stdout", "stderr", "handle"])
        self.assertFalse(port.ownership_retained)
        self.assertEqual(port.cleanup_debt, ())
