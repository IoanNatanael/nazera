"""NZ-069 diagnostic staging of already-authorized bytes into sealed memfds.

This module does not inspect a host, resolve paths, launch a workload, or
authorize PF02 execution.  The byte port is responsible for prior inspection.
"""
from dataclasses import dataclass
import hashlib
import importlib
import os
from threading import RLock as Lock  # reentrant cleanup under the transfer lock
from threading import local
from abc import ABC, abstractmethod
from enum import Enum

from tools import wsl_pf02_diagnostic as diagnostic


MODE = "PF02_SEALED_STAGING_DIAGNOSTIC_ONLY"
STAGED = "STAGED_DIAGNOSTIC_ONLY"
HOLD = "HOLD"
MAX_OBJECT_BYTES = diagnostic.MAX_FILE_BYTES
MAX_TOTAL_BYTES = diagnostic.MAX_TOTAL_BYTES
CHUNK_BYTES = diagnostic.CHUNK_BYTES
_FIXED_TARGETS = tuple(item.path for item in diagnostic.PROFILE)
# Shared by every owner and recipient, scoped to the current hook thread.
_HOOK_CONTEXT = local()


def _in_accept_hook():
    return getattr(_HOOK_CONTEXT, "active", False) is True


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
            and all(callable(getattr(os, name, None)) for name in ("pwrite", "pread", "close", "fstat")))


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


@dataclass(frozen=True)
class _Binding:
    fd: int
    profile: diagnostic.ProfileObject
    target: str
    identity: tuple[int, int]


class TransferStatus(Enum):
    ACCEPTED_DIAGNOSTIC_ONLY = "ACCEPTED_DIAGNOSTIC_ONLY"
    HOLD = "HOLD"


@dataclass(frozen=True)
class TransferReport:
    status: TransferStatus
    reason: str
    cleanup: str


def _identity(fd, size):
    st = os.fstat(fd)
    if st.st_size != size:
        raise OSError("descriptor_size_mismatch")
    return st.st_dev, st.st_ino


def _verify_bindings(bindings):
    if (len(bindings) != 13 or tuple(b.target for b in bindings) != _FIXED_TARGETS
            or tuple(b.profile for b in bindings) != diagnostic.PROFILE
            or len({b.fd for b in bindings}) != 13
            or len({b.identity for b in bindings}) != 13):
        raise OSError("fixed_profile_binding_mismatch")
    fcntl_module = _fcntl_module()
    if not _supported(fcntl_module):
        raise OSError("sealed_memfd_unavailable")
    required = _required_seals(fcntl_module)
    for binding in bindings:
        fd, profile = binding.fd, binding.profile
        if (_identity(fd, profile.size) != binding.identity
                or fcntl_module.fcntl(fd, fcntl_module.F_GETFD) & fcntl_module.FD_CLOEXEC == 0
                or fcntl_module.fcntl(fd, fcntl_module.F_GET_SEALS) != required):
            raise OSError("descriptor_identity_or_seal_mismatch")
        digest = hashlib.sha256()
        offset = 0
        while offset < profile.size:
            requested = min(CHUNK_BYTES, profile.size - offset)
            raw = os.pread(fd, requested, offset)
            if type(raw) is not bytes or not raw or len(raw) > requested:
                raise OSError("transfer_readback_uncertain")
            digest.update(raw)
            offset += len(raw)
        if (os.pread(fd, 1, profile.size) != b"" or digest.hexdigest() != profile.sha256
                or _identity(fd, profile.size) != binding.identity
                or fcntl_module.fcntl(fd, fcntl_module.F_GET_SEALS) != required):
            raise OSError("transfer_readback_mismatch")


class _DescriptorOwner:
    """Single in-process owner; no public descriptor accessor."""
    __slots__ = ("_bindings", "_state", "_lock")

    def __init__(self, bindings):
        self._bindings = list(bindings)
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
        if _in_accept_hook():
            return False  # no lock, descriptor access or state change
        # Serialize transition, OS attempts and terminal result together.
        # Never retry a numeric FD after an uncertain close: it may be reused.
        with self._lock:
            if self._state == "EMPTY":
                self._state = "CLOSED_CLEAN"
            if self._state != "OPEN":
                return self._state == "CLOSED_CLEAN"
            clean = True
            completed = False
            try:
                self._state = "CLOSING"
                attempted = set()
                for binding in self._bindings:
                    fd = binding.fd
                    if fd in attempted:
                        clean = False
                        continue
                    attempted.add(fd)
                    try:
                        st = os.fstat(fd)
                        if (st.st_dev, st.st_ino) != binding.identity:
                            clean = False
                            continue
                        if os.close(fd) is not None:
                            clean = False
                    except Exception:
                        clean = False
                completed = True
            finally:
                # Also latch uncertainty if interrupted before the loop finishes.
                self._bindings.clear()
                self._state = "CLOSED_CLEAN" if clean and completed else "CLOSED_UNCERTAIN"
            return self._state == "CLOSED_CLEAN"

    def __enter__(self):
        if _in_accept_hook():
            raise RuntimeError("staging_lifecycle_reentry")
        with self._lock:
            if self._state != "OPEN":
                raise RuntimeError("staging_owner_closed")
            return self

    def __exit__(self, exc_type, exc, tb):
        if _in_accept_hook():
            raise RuntimeError("staging_lifecycle_reentry")
        if not self.close():
            raise OSError("staging_cleanup_uncertain")
        return False

class TrustedStagingPort(_DescriptorOwner, ABC):
    """Single-use recipient for a future trusted materializer, currently synthetic.

    The hook is trusted synchronous inspection only. It must not close,
    duplicate, export, materialize or otherwise consume bindings, or spawn/join
    lifecycle calls on other threads. Public lifecycle reentry on any owner
    in the hook thread is refused before locking. The port owns cleanup after adoption.
    """
    __slots__ = ()

    def __init__(self):
        super().__init__(())
        self._state = "EMPTY"

    @abstractmethod
    def _accept_profile(self) -> TransferStatus:
        """Return exact acceptance only when the complete handoff is certain."""


class _SealedMemfdOwner(_DescriptorOwner):
    __slots__ = ()

    def transfer(self, recipient: TrustedStagingPort) -> TransferReport:
        """One attempt, serialized with close; only the trusted port may receive."""
        if _in_accept_hook():
            return TransferReport(TransferStatus.HOLD, "staging_lifecycle_reentry", "UNCHANGED")
        with self._lock:
            if self._state != "OPEN":
                return TransferReport(TransferStatus.HOLD, "owner_unavailable", self._state)
            self._state = "TRANSFERRING"
            adopted = False
            try:
                if not isinstance(recipient, TrustedStagingPort):
                    raise OSError("trusted_port_required")
                with recipient._lock:
                    if recipient._state != "EMPTY":
                        raise OSError("recipient_unavailable")
                    _verify_bindings(self._bindings)
                    # Both locks cover adoption. A single assignment publishes
                    # the batch to the recipient; no external effect precedes it.
                    batch = self._bindings
                    recipient._state = "RECEIVING"
                    try:
                        recipient._bindings = batch
                        adopted = True
                        self._bindings = []
                        self._state = "TRANSFERRED"
                        previous = getattr(_HOOK_CONTEXT, "active", False)
                        try:
                            _HOOK_CONTEXT.active = True
                            acceptance = recipient._accept_profile()
                        finally:
                            # Restore before any internal cleanup, even when the
                            # hook raises an exception or receives interruption.
                            _HOOK_CONTEXT.active = previous
                        if acceptance is TransferStatus.ACCEPTED_DIAGNOSTIC_ONLY:
                            recipient._state = "OPEN"
                            return TransferReport(TransferStatus.ACCEPTED_DIAGNOSTIC_ONLY,
                                                  "profile_adopted", "RECIPIENT_OWNS")
                    finally:
                        if recipient._bindings is batch:
                            # Also reconcile an interruption between assignment
                            # and source invalidation before any cleanup attempt.
                            adopted = True
                            if self._state == "TRANSFERRING":
                                self._bindings = []
                                self._state = "TRANSFERRED"
                            if recipient._state == "RECEIVING":
                                recipient._state = "OPEN"
                                _DescriptorOwner.close(recipient)
                        elif recipient._state == "RECEIVING":
                            recipient._state = "CLOSED_UNCERTAIN"
                    return TransferReport(TransferStatus.HOLD, "recipient_refused", recipient._state)
            except Exception:
                if adopted:
                    return TransferReport(TransferStatus.HOLD, "recipient_uncertain", recipient._state)
                return TransferReport(TransferStatus.HOLD, "handoff_refused", self._abort_transfer())
            finally:
                if self._state == "TRANSFERRING":
                    self._abort_transfer()

    def _abort_transfer(self):
        self._state = "OPEN"
        self.close()
        return self._state


def stage_authorized_bytes(rows):
    """Seal the exact fixed-profile byte set; never reads source paths.

    Returns ``(report, owner)``.  ``owner`` is present only after all checks
    succeed and owns the descriptors until close/context exit or one-shot
    trusted transfer. No public FD accessor is exposed.  The caller must not interpret this diagnostic result as runtime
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
    bindings = []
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
            bindings.append(_Binding(fd, row.profile_object, row.profile_object.path,
                                     _identity(fd, row.profile_object.size)))
        owner = _SealedMemfdOwner(bindings)
        return StagingReport(MODE, STAGED, ("sealed_bytes_only",), len(rows), total), owner
    except Exception:
        clean = True
        for fd in reversed(fds):
            try:
                if os.close(fd) is not None:
                    clean = False
            except Exception:
                clean = False
        reason = "staging_or_cleanup_uncertain" if not clean else "staging_primitive_or_readback_failed"
        return StagingReport(MODE, HOLD, (reason,), 0, 0), None
