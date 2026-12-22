"""NZ-069 diagnostic staging of already-authorized bytes into sealed memfds.

This module does not inspect a host, resolve paths, launch a workload, or
authorize PF02 execution.  The byte port is responsible for prior inspection.
"""
from dataclasses import dataclass
import hashlib
import importlib
import os
from threading import Lock

from tools import wsl_pf02_diagnostic as diagnostic


MODE = "PF02_SEALED_STAGING_DIAGNOSTIC_ONLY"
STAGED = "STAGED_DIAGNOSTIC_ONLY"
HOLD = "HOLD"
MAX_OBJECT_BYTES = diagnostic.MAX_FILE_BYTES
MAX_TOTAL_BYTES = diagnostic.MAX_TOTAL_BYTES
CHUNK_BYTES = diagnostic.CHUNK_BYTES


@dataclass(frozen=True)
class AuthorizedBytes:
    """One fixed-profile identity and bytes supplied by an authorized port."""
    profile_object: diagnostic.ProfileObject
    data: bytes


@dataclass(frozen=True)
class StagingReport:
    mode: str
    status: str
    reasons: tuple[str, ...]
    object_count: int
    total_bytes: int
    physical_boundary: str = "HOLD_EXTERNAL_BOUNDARY"
    native_admission: str = "NO_NATIVE_ADMISSION"
    proof_authority: str = "HOLD"
    runtime_layout: str = "HOLD"


def _fcntl_module():
    try:
        return importlib.import_module("fcntl")
    except (ImportError, OSError):
        return None


def _supported(fcntl_module):
    names = ("MFD_CLOEXEC", "MFD_ALLOW_SEALING")
    seal_names = ("F_ADD_SEALS", "F_GET_SEALS", "F_GETFD", "FD_CLOEXEC", "F_SEAL_SEAL",
                  "F_SEAL_SHRINK", "F_SEAL_GROW", "F_SEAL_WRITE")
    return (os.name == "posix" and callable(getattr(os, "memfd_create", None))
            and all(type(getattr(os, name, None)) is int for name in names)
            and fcntl_module is not None
            and callable(getattr(fcntl_module, "fcntl", None))
            and all(type(getattr(fcntl_module, name, None)) is int for name in seal_names)
            and all(callable(getattr(os, name, None)) for name in ("pwrite", "pread", "close")))


def _required_seals(fcntl_module):
    return (fcntl_module.F_SEAL_WRITE | fcntl_module.F_SEAL_GROW
            | fcntl_module.F_SEAL_SHRINK | fcntl_module.F_SEAL_SEAL)


def _valid_inputs(rows):
    if type(rows) is not tuple or len(rows) != len(diagnostic.PROFILE):
        return False, 0
    total = 0
    seen = set()
    for row, expected in zip(rows, diagnostic.PROFILE):
        if (type(row) is not AuthorizedBytes or type(row.profile_object) is not diagnostic.ProfileObject
                or row.profile_object != expected or expected.path in seen or type(row.data) is not bytes):
            return False, 0
        seen.add(expected.path)
        size = len(row.data)
        if size != expected.size or size < 1 or size > MAX_OBJECT_BYTES:
            return False, 0
        if hashlib.sha256(row.data).hexdigest() != expected.sha256:
            return False, 0
        if not diagnostic._validate_type(expected.kind, row.data[:64]):
            return False, 0
        if expected.kind == "PY_SOURCE":
            try:
                row.data.decode("utf-8", "strict")
            except UnicodeError:
                return False, 0
            if b"\0" in row.data:
                return False, 0
        total += size
        if total > MAX_TOTAL_BYTES:
            return False, 0
    return seen == {item.path for item in diagnostic.PROFILE}, total


def _write_bounded(fd, data):
    offset = 0
    while offset < len(data):
        end = min(offset + CHUNK_BYTES, len(data))
        written = os.pwrite(fd, data[offset:end], offset)
        if type(written) is not int or written <= 0 or written > end - offset:
            raise OSError("bounded_write_uncertain")
        offset += written


def _readback(fd, expected):
    digest = hashlib.sha256()
    offset = 0
    while offset < len(expected):
        requested = min(CHUNK_BYTES, len(expected) - offset)
        raw = os.pread(fd, requested, offset)
        if type(raw) is not bytes or not raw or len(raw) > requested:
            raise OSError("bounded_readback_uncertain")
        if raw != expected[offset:offset + len(raw)]:
            raise OSError("readback_content_mismatch")
        digest.update(raw)
        offset += len(raw)
    if os.pread(fd, 1, len(expected)) != b"":
        raise OSError("readback_size_mismatch")
    if digest.hexdigest() != hashlib.sha256(expected).hexdigest():
        raise OSError("readback_hash_mismatch")


class _SealedMemfdOwner:
    """Single in-process owner; no descriptor accessor or transferable state."""
    __slots__ = ("_fds", "_state", "_lock")

    def __init__(self, fds):
        self._fds = list(fds)
        self._state = "OPEN"
        self._lock = Lock()

    def __copy__(self):
        raise TypeError("staging_owner_not_copyable")

    def __deepcopy__(self, memo):
        raise TypeError("staging_owner_not_copyable")

    def __reduce__(self):
        raise TypeError("staging_owner_not_serializable")

    def __reduce_ex__(self, protocol):
        raise TypeError("staging_owner_not_serializable")

    def __getstate__(self):
        raise TypeError("staging_owner_not_serializable")

    def __setstate__(self, state):
        raise TypeError("staging_owner_not_serializable")

    def close(self):
        # Serialize transition, OS attempts and terminal result together.
        # Never retry a numeric FD after an uncertain close: it may be reused.
        with self._lock:
            if self._state != "OPEN":
                return self._state == "CLOSED_CLEAN"
            clean = True
            completed = False
            try:
                self._state = "CLOSING"
                for fd in self._fds:
                    if fd is None:
                        continue
                    try:
                        if os.close(fd) is not None:
                            clean = False
                    except Exception:
                        clean = False
                completed = True
            finally:
                # Also latch uncertainty if interrupted before the loop finishes.
                self._fds.clear()
                self._state = "CLOSED_CLEAN" if clean and completed else "CLOSED_UNCERTAIN"
            return self._state == "CLOSED_CLEAN"

    def __enter__(self):
        with self._lock:
            if self._state != "OPEN":
                raise RuntimeError("staging_owner_closed")
            return self

    def __exit__(self, exc_type, exc, tb):
        if not self.close():
            raise OSError("staging_cleanup_uncertain")
        return False

def stage_authorized_bytes(rows):
    """Seal the exact fixed-profile byte set; never reads source paths.

    Returns ``(report, owner)``.  ``owner`` is present only after all checks
    succeed and owns the descriptors until close/context exit.  No FD number is
    exposed.  The caller must not interpret this diagnostic result as runtime
    compatibility, proof authority, fence enforcement, or native acceptance.
    """
    valid, total = _valid_inputs(rows)
    if not valid:
        return StagingReport(MODE, HOLD, ("profile_identity_hash_size_or_type_mismatch",), 0, 0), None
    fcntl_module = _fcntl_module()
    if not _supported(fcntl_module):
        return StagingReport(MODE, HOLD, ("sealed_memfd_unavailable",), 0, 0), None

    required = _required_seals(fcntl_module)
    fds = []
    try:
        for row in rows:
            fd = os.memfd_create("nz069-pf02-object", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
            if type(fd) is not int or fd < 0 or fd in fds:
                raise OSError("descriptor_identity_invalid_or_duplicate")
            fds.append(fd)
            if fcntl_module.fcntl(fd, fcntl_module.F_GETFD) & fcntl_module.FD_CLOEXEC == 0:
                raise OSError("close_on_exec_missing")
            _write_bounded(fd, row.data)
            fcntl_module.fcntl(fd, fcntl_module.F_ADD_SEALS, required)
            if fcntl_module.fcntl(fd, fcntl_module.F_GET_SEALS) != required:
                raise OSError("exact_seal_readback_mismatch")
            _readback(fd, row.data)
            if fcntl_module.fcntl(fd, fcntl_module.F_GET_SEALS) != required:
                raise OSError("seals_changed_after_readback")
        owner = _SealedMemfdOwner(fds)
        return StagingReport(MODE, STAGED, ("sealed_bytes_only",), len(rows), total), owner
    except Exception:
        clean = True
        for fd in reversed(fds):
            try:
                os.close(fd)
            except OSError:
                clean = False
        reason = "staging_or_cleanup_uncertain" if not clean else "staging_primitive_or_readback_failed"
        return StagingReport(MODE, HOLD, (reason,), 0, 0), None
