import unittest
from hashlib import sha256

from tools.wsl_pf02_probe_capture import _capture, capture

DATA = b"x" * 1025
DIGEST = sha256(DATA).hexdigest()
SEND = [("written", 1000), ("written", 25), ("closed", None)]
EOF = [("stdout", b""), ("stderr", b"")]
DONE = EOF + [("exit", 0)]


class Fake:
    now = 10
    identity = ("owned", 42)
    released = True
    late = False

    def __init__(self, events):
        self.events = iter(events)
        self.calls = []
        self.sent = b""

    def start(self, argv, until):
        self.argv = argv
        self.calls.append(("start", until))
        return self.identity

    def step(self, pending, limit, until):
        self.calls.append(("step", until))
        kind, data = next(self.events, ("timeout", None))
        if kind == "timeout":
            self.now = until
        elif kind == "written":
            self.sent += pending[:data]
        elif kind in ("stdout", "stderr") and len(data) > limit:
            raise RuntimeError
        return kind, data

    def stop(self, until):
        self.calls.append(("stop", until))
        return True

    def release(self, until):
        self.calls.append(("release", until))
        if self.late:
            self.now = until
        if self.released is None:
            raise OSError
        return self.released

    def collect(self):
        return _capture(self, DATA, len(DATA), DIGEST, lambda: self.now)


class Tests(unittest.TestCase):
    def test_pin_before_dispatch(self):
        p = Fake([])
        for data in (b"", b"x" * 18375, b"\xff" * 18375):
            with self.assertRaises(ValueError):
                capture(p, data)
        with self.assertRaises(ValueError):
            _capture(p, b"\xff", 1, sha256(b"\xff").hexdigest(), lambda: 10)
        self.assertEqual(p.calls, [])

    def test_interleaved_binary_and_exit_before_eof(self):
        p = Fake(SEND[:1] + [("stdout", b"a\x00")] + SEND[1:] +
                 [("exit", 0), ("stdout", b"\xff")] + EOF)
        r = p.collect()
        self.assertEqual(" ".join(p.argv), "wsl.exe --distribution Ubuntu --user nobody "
                         "--cd / --exec /usr/bin/env -i PATH=/usr/bin:/bin /usr/bin/python3.14 -I -S -B -")
        self.assertEqual((r.argv, p.sent, r.input_sha256), (p.argv, DATA, DIGEST))
        self.assertEqual((r.session, r.pid, r.started, r.ended), ("owned", 42, 10, 10))
        self.assertEqual((r.status, r.stdout, r.exit_code), ("CAPTURED", b"a\x00\xff", 0))
        self.assertEqual(r.streams()["stdout"], (3, sha256(r.stdout).hexdigest()))
        self.assertTrue(r.drained and r.closed and r.cleanup)

    def test_warning_stderr_only_and_nonzero(self):
        for out, err, code in [(b"ok", b"warn", 0), (b"", b"error", 20), (b"x", b"", 22)]:
            r = Fake(SEND + [("stdout", out), ("stderr", err), ("exit", code)]).collect()
            self.assertEqual((r.status, r.stdout, r.stderr, r.exit_code), ("HOLD", out, err, code))

    def test_work_timeout_then_reserved_drain(self):
        p = Fake([("timeout", None), ("stderr", b"late")] + DONE)
        r = p.collect()
        self.assertEqual((r.status, r.fault, r.stderr), ("HOLD", "TimeoutError", b"late"))
        self.assertTrue(r.drained and r.stopped)
        self.assertEqual(p.calls, [("start", 55), ("step", 55), ("stop", 65)]
                         + [("step", 65)] * 4 + [("release", 70)])

    def test_missing_exit_eof_or_output(self):
        for tail in (EOF, [("exit", 0)], DONE):
            r = Fake(SEND + tail).collect()
            self.assertEqual(r.status, "HOLD")
            self.assertEqual(r.exit_code, None if tail == EOF else 0)
            self.assertEqual(r.drained, tail == DONE)

    def test_shared_limit(self):
        full = SEND + [("stdout", b"x" * 1024)] * 8
        self.assertEqual(Fake(full + DONE).collect().status, "CAPTURED")
        p = Fake(full + [("stderr", b"!")])
        r = p.collect()
        self.assertEqual((r.status, len(r.stdout) + len(r.stderr)), ("HOLD", 8192))
        self.assertTrue(r.overflow and r.stopped)

    def test_cleanup_uncertain_never_retried(self):
        for released, late in [(False, False), (None, False), (True, True)]:
            p = Fake(SEND + [("stdout", b"x")] + DONE)
            p.released, p.late = released, late
            r = p.collect()
            self.assertEqual((r.status, r.cleanup), ("HOLD", False))
            self.assertEqual(p.calls.count(("release", 70)), 1)

    def test_no_stop_without_identity(self):
        p = Fake([])
        p.identity = ("", 0)
        self.assertEqual(p.collect().status, "HOLD")
        self.assertEqual(p.calls, [("start", 55), ("release", 70)])
