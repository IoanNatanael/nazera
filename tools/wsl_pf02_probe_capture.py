"""NZ-104. Transport evidence only. No process adapter or execution entry point."""
from dataclasses import dataclass, field
from hashlib import sha256
from time import monotonic
from typing import Protocol

_ARGV = tuple(("wsl.exe --distribution Ubuntu --user nobody --cd / --exec "
               "/usr/bin/env -i PATH=/usr/bin:/bin /usr/bin/python3.14 -I -S -B -").split())
_PIN = "9f73c62994ba39dfc0ed27434bc0d4bdf68cd4d50a7b6d6bccbc131754972890"
_LIMIT = 8192


class OwnedPort(Protocol):
    """Fresh capability for one launch. All calls bounded by absolute monotonic time."""

    def start(self, argv: tuple[str, ...], until: float) -> tuple[str, int]:
        """Return session and PID only after exclusive ownership established."""
        ...

    def step(self, pending: bytes | None, limit: int, until: float) -> tuple[str, object]:
        """Multiplex pipes and exit. Accept input only on a written event.

        Empty pending requests close, None disables writing. Return one event
        (written/count, closed/None, stdout|stderr/bytes with empty EOF,
        exit/int or timeout/None). No hidden unbounded queues.
        """
        ...

    def stop(self, until: float) -> bool:
        """Signal only this owned session, leaving readers available."""
        ...

    def release(self, until: float) -> bool:
        """One bounded attempt to close own resources, even after partial start.

        The port retains authority over unresolved resources (not a numeric PID).
        No automatic retry: absence of timely positive evidence requires manual
        reconciliation. A returned False or exception must not discard ownership.
        """
        ...


@dataclass
class Capture:
    started: float
    input_size: int
    input_sha256: str
    argv: tuple[str, ...] = _ARGV
    session: str | None = None
    pid: int | None = None
    written: int = 0
    closed: bool = False
    stdout: bytes = b""
    stderr: bytes = b""
    stdout_eof: bool = False
    stderr_eof: bool = False
    exit_code: int | None = None
    overflow: bool = False
    fault: str | None = None
    stopped: bool | None = None
    cleanup: bool = False
    ended: float | None = None
    cleanup_debt: str | None = None
    retained_owner: OwnedPort | None = field(default=None, repr=False, compare=False)

    @property
    def ownership_retained(self):
        return self.retained_owner is not None

    @property
    def manual_reconciliation(self):
        return self.cleanup_debt is not None

    @property
    def drained(self):
        return self.stdout_eof and self.stderr_eof and self.exit_code is not None

    @property
    def status(self):
        if (self.fault or not self.cleanup or self.manual_reconciliation
                or self.ownership_retained or not self.closed or not self.drained
                or self.exit_code or self.stderr or not self.stdout or self.overflow):
            return "HOLD"
        return "CAPTURED"

    def streams(self):
        return {key: (len(data), sha256(data).hexdigest())
                for key, data in (("stdout", self.stdout), ("stderr", self.stderr))}


def capture(port: OwnedPort, stdin: bytes) -> Capture:
    return _capture(port, stdin, 19766, _PIN, monotonic)


def _capture(port, stdin, size, digest, clock):
    start = clock()
    work, drain, end = start + 45, start + 55, start + 60
    if (type(stdin) is not bytes or len(stdin) != size or not stdin.isascii()
            or sha256(stdin).hexdigest() != digest):
        raise ValueError("unverified stdin")
    # Retain the actual owner before attempting start, including partial start.
    # This is an in-process handoff, not durable reconciliation or new admission.
    r = Capture(start, size, digest, cleanup_debt="release_not_confirmed",
                retained_owner=port)

    def pump(until, writing):
        while not (r.drained and (r.closed or not writing)):
            if clock() >= until:
                raise TimeoutError
            pending = stdin[r.written:r.written + 1024] if writing and not r.closed else None
            left = _LIMIT - len(r.stdout) - len(r.stderr)
            limit = min(1024, left + 1)  # one sentinel byte, never retained
            kind, value = port.step(pending, limit, until)
            if kind in ("stdout", "stderr") and type(value) is bytes:
                if getattr(r, kind + "_eof") or len(value) > limit:
                    raise ValueError
                setattr(r, kind, getattr(r, kind) + value[:left])
                if len(value) > left:
                    r.overflow = True
                    raise OverflowError
                if not value:
                    setattr(r, kind + "_eof", True)
            elif kind == "written" and pending and type(value) is int and 0 < value <= len(pending):
                r.written += value
            elif kind == "closed" and pending == b"" and value is None:
                r.closed = True
            elif kind == "exit" and type(value) is int and r.exit_code is None:
                r.exit_code = value
            elif kind == "timeout":
                raise TimeoutError
            else:
                raise ValueError
            if clock() >= until:
                raise TimeoutError

    try:
        if clock() >= work:
            raise TimeoutError
        session, pid = port.start(_ARGV, work)
        if type(session) is not str or not session or type(pid) is not int or pid <= 0:
            raise ValueError
        r.session, r.pid = session, pid
        pump(work, True)
    except Exception as exc:
        r.fault = type(exc).__name__
        if r.session and clock() < drain:
            r.stopped = False
            try:
                r.stopped = port.stop(drain) is True and clock() < drain
                if r.stopped and isinstance(exc, TimeoutError):
                    pump(drain, False)
            except Exception:
                r.fault += "/stop-or-drain"
    finally:
        # The qualification deadline never resets. Ownership does not disappear
        # when time expires. No blocking release call after the deadline.
        attempted = clock() < end
        if attempted:
            try:
                released = port.release(end) is True
                if not released:
                    r.cleanup_debt = "release_unconfirmed"
                elif r.session is None or r.pid is None:
                    r.cleanup_debt = "identity_unconfirmed"
                elif r.stopped is False or not r.drained:
                    r.cleanup_debt = "lifecycle_unconfirmed"
                else:
                    r.cleanup = True
            except TimeoutError:
                r.cleanup_debt = "release_timeout"
            except Exception:
                r.cleanup_debt = "release_error"
        else:
            r.cleanup_debt = "deadline_expired_before_release"
        r.ended = clock()
        if attempted and r.ended >= end:
            r.cleanup = False
            r.cleanup_debt = "release_deadline_exceeded"
        if r.cleanup:
            r.cleanup_debt = None
            r.retained_owner = None
    return r
