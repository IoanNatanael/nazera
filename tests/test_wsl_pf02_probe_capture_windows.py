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
                    p.stdin.close()
                    return "closed", None
                n = p.stdin.write(pending)
                if n:
                    self.sent += n
                    return "written", n
            time.sleep(min(.002, max(0, until - time.monotonic())))
        return "timeout", None

    def stop(self, until):
        if time.monotonic() >= until:
            return False
        if self.child.poll() is None:
            self.child.kill()
        return True

    def release(self, until):
        p = self.child
        if self.released or p is None:
            return False
        self.released = True
        try:
            if p.poll() is None and not self.stop(until):
                return False
            p.wait(timeout=max(0, until - time.monotonic()))
        finally:
            for stream in (p.stdin, p.stdout, p.stderr):
                stream.close()
        # CPython Windows keeps the process handle after wait().
        p._handle.Close()
        return p.returncode is not None and p._handle.closed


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
