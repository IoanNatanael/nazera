"""NZ-080: metadata-only D1 bootstrap; no profile inspection or admission."""
from dataclasses import dataclass
import os
import re
import secrets
import sys
import threading
import time

from tools.wsl_pf02_root_binding import Binding, Context, _valid_binding
from tools.wsl_pf02_diagnostic import _identity


_FDINFO_LIMIT = 4096
_GRANT_NS = 5_000_000_000


@dataclass(frozen=True)
class _HostContext:
    session: str
    distribution: str


def _host_context() -> _HostContext | None:
    # No authenticated host-to-guest channel exists in NZ-078. Neither CLI,
    # environment, stdin, process ancestry nor guest metadata can replace it.
    return None


def _require_host():
    host = _host_context()
    if (type(host) is not _HostContext or type(host.session) is not str
            or not host.session or type(host.distribution) is not str
            or host.distribution != "Ubuntu"):
        raise _Unavailable("independent host context required")
    return host


class _Unavailable(ValueError):
    pass


def _supported():
    return (sys.platform == "linux" and os.name == "posix"
            and all(hasattr(os, name) for name in
                    ("O_PATH", "O_DIRECTORY", "O_CLOEXEC", "O_RDONLY")))


def _mount_id(data):
    if (type(data) is not bytes or not 0 < len(data) <= _FDINFO_LIMIT
            or not data.endswith(b"\n")):
        raise ValueError("fdinfo incomplete")
    fields = {}
    for line in data.split(b"\n")[:-1]:
        match = re.fullmatch(rb"([a-zA-Z0-9_]+):[ \t]+([!-~]+)", line)
        if match is None or match[1] in fields:
            raise ValueError("fdinfo malformed")
        fields[match[1]] = match[2]
    value = fields.get(b"mnt_id", b"")
    if not re.fullmatch(rb"[1-9][0-9]{0,19}", value) or int(value) > 2**64 - 1:
        raise ValueError("mount id uncertain")
    return int(value)


class _Observer:
    """NZ-078 ContextObserver; live source never receives expected values."""

    def observe(self, root_fd: int) -> Context:
        host = _require_host()
        if type(root_fd) is not int or root_fd < 0 or os.get_inheritable(root_fd):
            raise ValueError("descriptor uncertain")
        namespace = os.stat("/proc/self/ns/mnt")
        with open(f"/proc/self/fdinfo/{root_fd}", "rb") as source:
            mount = _mount_id(source.read(_FDINFO_LIMIT + 1))
        return Context(host.session, host.distribution,
                       (namespace.st_dev, namespace.st_ino), mount)


def _observe_binding(fd, observer):
    binding = Binding(observer.observe(fd), _identity(os.fstat(fd)))
    if not _valid_binding(binding):
        raise ValueError("root metadata uncertain")
    return binding


class _Authority:
    """Private volatile NZ-078 ExternalVerifier for one owned root FD."""

    def __init__(self):
        self._lock = threading.Lock()
        self._pid = os.getpid()
        self._fd = None
        self._binding = None
        self._evidence = None
        self._deadline = 0
        self._state = "NEW"
        self._observer = _Observer()

    def _issue(self):
        if os.getpid() != self._pid:
            raise ValueError("process changed")
        with self._lock:
            if self._state != "NEW":
                raise ValueError("session already used")
            self._state = "REVOKED"
            host = _require_host()
            if not _supported():
                raise _Unavailable("OS capability unavailable")
            self._deadline = time.monotonic_ns() + _GRANT_NS
            self._fd = os.open("/", os.O_RDONLY | os.O_PATH | os.O_DIRECTORY | os.O_CLOEXEC)
            self._binding = _observe_binding(self._fd, self._observer)
            if self._binding.context.session != host.session:
                raise ValueError("host session changed")
            self._evidence = secrets.token_bytes(32)
            if time.monotonic_ns() >= self._deadline:
                raise ValueError("grant expired")
            self._state = "AVAILABLE"
            return self._fd, self._evidence

    def _check(self, evidence, root_fd, required):
        if os.getpid() != self._pid:
            return None
        with self._lock:
            if self._state != required:
                return None
            if (type(evidence) is not bytes or evidence != self._evidence
                    or type(root_fd) is not int or root_fd != self._fd):
                return None
            try:
                if (time.monotonic_ns() < self._deadline
                        and _observe_binding(root_fd, self._observer) == self._binding
                        and time.monotonic_ns() < self._deadline):
                    self._state = "CONSUMED"
                    return self._binding
            except Exception:
                pass
            self._state = "REVOKED"
            return None

    def consume(self, evidence: bytes, root_fd: int) -> Binding | None:
        return self._check(evidence, root_fd, "AVAILABLE")

    def recheck(self, evidence: bytes, root_fd: int) -> Binding | None:
        return self._check(evidence, root_fd, "CONSUMED")

    def _revoke(self):
        with self._lock:
            if self._state in ("NEW", "AVAILABLE", "CONSUMED"):
                self._state = "REVOKED"

    def _close(self):
        with self._lock:
            if self._state == "CLEANUP_UNCERTAIN":
                return False
            fd, self._fd = self._fd, None
            self._state = "CLOSED"
            self._evidence = None
            self._binding = None
            if fd is not None:
                try:
                    os.close(fd)
                except Exception:
                    self._state = "CLEANUP_UNCERTAIN"
                    return False
            return True


@dataclass(frozen=True)
class BootstrapReport:
    reason: str
    binding: Binding | None = None
    status: str = "HOLD_EXTERNAL_BOUNDARY"
    native_admission: str = "NO_NATIVE_ADMISSION"


def _probe_once() -> BootstrapReport:
    authority = _Authority()
    result = BootstrapReport("host_or_capability_unavailable")
    try:
        fd, evidence = authority._issue()
        binding = authority.consume(evidence, fd)
        if binding is None or authority.recheck(evidence, fd) != binding:
            result = BootstrapReport("grant_refused")
        else:
            result = BootstrapReport("metadata_observed_only", binding)
    except _Unavailable:
        result = BootstrapReport("host_or_capability_unavailable")
    except Exception:
        result = BootstrapReport("bootstrap_uncertain")
    finally:
        if not authority._close():
            result = BootstrapReport("cleanup_uncertain")
    return result


def main() -> int:
    """Fixed one-shot entry; no caller inputs or workload."""
    if len(sys.argv) != 1:
        print("HOLD_EXTERNAL_BOUNDARY: arguments_refused")
        return 1
    report = _probe_once()
    print(f"{report.status}: {report.reason}")
    return 0 if report.binding is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())
