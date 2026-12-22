"""NZ-035: single-live-session local anchor candidate, no OS-effect authority.

The live witness is deliberately not recoverable from disk. This component is
for a trusted functional host with a private operator-owned directory; it is
not an authenticated hardware root, coordinated rollback defense, or WSB fence.
"""
import json
import os
from pathlib import Path
import stat
from threading import RLock
from uuid import UUID, uuid4

from tools.wsb_host_authority import Head


_MAX = 4096
_HOLD = b"UNCERTAIN/HOLD\n"


def _uuid(value):
    try:
        return type(value) is str and str(UUID(value)) == value and UUID(value).int != 0
    except (ValueError, AttributeError, TypeError):
        return False


def _head(value):
    return (type(value) is Head and type(value.sequence) is int
            and 0 <= value.sequence <= (1 << 63) - 1
            and type(value.digest) is str and len(value.digest) == 64
            and all(c in "0123456789abcdef" for c in value.digest))


def _identity(st):
    return st.st_dev, st.st_ino


def _file_identity(st):
    return (*_identity(st), st.st_size, st.st_mtime_ns, st.st_ctime_ns,
            st.st_mode, st.st_uid, st.st_gid, st.st_nlink)


def _private(st):
    # POSIX check only. Windows ACL and durability need separate qualification;
    # absence of a comparable check is not positive authorization.
    return (hasattr(os, "geteuid") and st.st_uid == os.geteuid()
            and stat.S_IMODE(st.st_mode) & 0o077 == 0)


def _sync_directory(path):
    if not hasattr(os, "O_DIRECTORY"):
        raise OSError("directory durability unsupported")
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_NOFOLLOW", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _write_exclusive(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                 getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "wb") as stream:
        if stream.write(raw) != len(raw):
            raise OSError("short write")
        stream.flush()
        os.fsync(stream.fileno())


def _private_regular(st):
    return stat.S_ISREG(st.st_mode) and _private(st) and st.st_nlink == 1


def _read_exact(path, *, sync=False):
    before = path.lstat()
    if not _private_regular(before):
        raise OSError("not a private regular single-link file")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
                 | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(fd, "rb") as stream:
        opened = os.fstat(stream.fileno())
        if not _private_regular(opened) or _file_identity(opened) != _file_identity(before):
            raise OSError("descriptor type, owner, mode, link count or identity changed")
        if sync:
            os.fsync(stream.fileno())
            synced = os.fstat(stream.fileno())
            if not _private_regular(synced) or _file_identity(synced) != _file_identity(opened):
                raise OSError("descriptor changed during sync")
        raw = stream.read(_MAX + 1)
        after = os.fstat(stream.fileno())
    latest = path.lstat()
    if (len(raw) > _MAX or not _private_regular(after) or not _private_regular(latest)
            or _file_identity(after) != _file_identity(opened)
            or _file_identity(latest) != _file_identity(after)):
        raise OSError("state changed or oversized")
    return raw, _file_identity(after)


class LocalTrustAnchor:
    """Structural TrustAnchor implementation, single-use within one live object.

    Provision is explicit, never open-existing. All public operations on the
    live object serialize through one lock. Disk is a second, separate witness,
    not authority by itself. A real independent trust root remains HOLD_REAL.
    """
    def __init__(self, path):
        self._path = Path(path).absolute()
        self._lock = RLock()
        self._held = True
        self._hold_persisted = False
        self._dir = None
        self._parent = None
        self._pid = None
        self._session = None
        self._store = None
        self._head = None
        self._raw = None
        self._file = None
        self._guard_raw = None
        self._guard_file = None
        self._reason = "not_provisioned"

    def __copy__(self):
        raise TypeError("live authority cannot be copied")

    def __deepcopy__(self, _memo):
        raise TypeError("live authority cannot be copied")

    def __reduce_ex__(self, _protocol):
        raise TypeError("live authority cannot be serialized")

    @property
    def held(self):
        with self._lock:
            return self._held

    @property
    def hold_persisted(self):
        with self._lock:
            return self._hold_persisted

    @property
    def reason(self):
        with self._lock:
            return self._reason

    def _directory(self):
        current = self._path.lstat()
        parent = self._path.parent.lstat()
        if (not stat.S_ISDIR(current.st_mode) or not _private(current)
                or _identity(current) != self._dir
                or not stat.S_ISDIR(parent.st_mode) or not _private(parent)
                or _identity(parent) != self._parent):
            raise OSError("private directory identity lost")

    def _no_hold(self):
        try:
            (self._path / "HOLD").lstat()
        except FileNotFoundError:
            return
        raise OSError("durable HOLD marker exists")

    def _check(self, *, staged=False):
        if self._held or self._session is None or self._pid != os.getpid():
            raise OSError("no live authority")
        self._directory()
        self._no_hold()
        guard, guard_ident = _read_exact(self._path.parent / ".wsb-anchor-owner")
        if guard != self._guard_raw or guard_ident != self._guard_file:
            raise OSError("global provisioning guard lost or replaced")
        if not staged:
            try:
                (self._path / "state.next").lstat()
            except FileNotFoundError:
                pass
            else:
                raise OSError("unexpected staged state")
        raw, ident = _read_exact(self._path / "state.json")
        if raw != self._raw or ident != self._file:
            raise OSError("observable rollback, copy or corrupt state")
        self._directory()
        self._no_hold()

    def _payload(self, store, head):
        return (json.dumps({"schema": 1, "session_id": self._session,
                            "store_id": store, "head": None if head is None else
                            {"sequence": head.sequence, "digest": head.digest}},
                           sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")

    def _persist_hold(self):
        # A failed durable write never re-enables the in-memory latch.
        self._directory()
        marker = self._path / "HOLD"
        try:
            _write_exclusive(marker, _HOLD)
        except FileExistsError:
            pass
        raw, ident = _read_exact(marker, sync=True)
        _sync_directory(self._path)
        observed, observed_ident = _read_exact(marker)
        if raw != _HOLD or observed != raw or observed_ident != ident:
            raise OSError("existing marker untrusted or changed")
        self._directory()
        self._hold_persisted = True

    def _deny(self, reason):
        self._held, self._reason = True, reason
        try:
            if self._dir is not None:
                self._persist_hold()
        except Exception:
            self._hold_persisted = False
        return False

    @classmethod
    def provision(cls, path):
        """Create a NEW private anchor directory under a trusted private parent.

        No existing directory is ever made live. The caller must explicitly
        authorize a new session; local files cannot establish operator identity.
        """
        if os.name == "nt":
            from tools.wsb_trust_anchor_windows import WindowsTrustAnchor
            return WindowsTrustAnchor.provision(path)
        self = cls(path)
        with self._lock:
            try:
                parent = self._path.parent.lstat()
                if not stat.S_ISDIR(parent.st_mode) or not _private(parent):
                    raise OSError("parent must be operator-owned private directory")
                self._parent = _identity(parent)
                # Dedicated registered root: no existing anchor, guard, backup
                # or unrelated file may be interpreted as a fresh authority.
                if any(self._path.parent.iterdir()):
                    raise OSError("provisioning root is not pristine")
                self._pid = os.getpid()
                self._session = str(uuid4())
                if not _uuid(self._session):
                    raise OSError("invalid generated session identity")
                guard = (self._session + "\n").encode("ascii")
                guard_path = self._path.parent / ".wsb-anchor-owner"
                _write_exclusive(guard_path, guard)
                _sync_directory(self._path.parent)
                self._guard_raw, self._guard_file = _read_exact(guard_path)
                if self._guard_raw != guard:
                    raise OSError("global guard readback mismatch")
                self._path.mkdir(mode=0o700, exist_ok=False)
                current = self._path.lstat()
                self._dir = _identity(current)
                self._directory()
                raw = self._payload(None, None)
                _write_exclusive(self._path / "state.json", raw)
                _sync_directory(self._path)
                _sync_directory(self._path.parent)
                self._raw, self._file = _read_exact(self._path / "state.json")
                if self._raw != raw:
                    raise OSError("provision readback mismatch")
                self._held, self._reason = False, ""
                self._check()
            except BaseException as exc:
                self._deny("provision_uncertain")
                if not isinstance(exc, Exception):
                    raise
        return self

    @classmethod
    def reopen(cls, path):
        """Recovery is HOLD only; do not parse or reconstruct old authority."""
        if os.name == "nt":
            from tools.wsb_trust_anchor_windows import WindowsTrustAnchor
            return WindowsTrustAnchor.reopen(path)
        self = cls(path)
        with self._lock:
            try:
                parent = self._path.parent.lstat()
                current = self._path.lstat()
                if (not stat.S_ISDIR(parent.st_mode) or not _private(parent)
                        or not stat.S_ISDIR(current.st_mode) or not _private(current)):
                    raise OSError("untrusted recovery directory")
                self._dir = _identity(current)
                self._parent = _identity(parent)
                self._deny("manual_reconciliation_required")
            except Exception:
                self._deny("recovery_missing_or_untrusted")
        return self

    def _publish(self, store, head):
        self._check()
        raw = self._payload(store, head)
        temporary = self._path / "state.next"
        _write_exclusive(temporary, raw)
        self._check(staged=True)
        # Same-directory atomic replacement. Lock serializes live-object CAS.
        # No promise about a malicious host racing/replacing this directory.
        os.replace(temporary, self._path / "state.json")
        _sync_directory(self._path)
        observed, ident = _read_exact(self._path / "state.json")
        if observed != raw:
            raise OSError("commit/readback mismatch")
        self._directory()
        self._no_hold()
        self._store, self._head, self._raw, self._file = store, head, raw, ident
        self._check()

    def reserve(self, store_id: str, head: Head) -> bool:
        with self._lock:
            if self._held:
                return False
            try:
                self._check()
                if (self._store is not None or not _uuid(store_id)
                        or store_id == self._session or not _head(head) or head.sequence != 0):
                    return self._deny("reserve_refused")
                self._publish(store_id, head)
                return True
            except BaseException as exc:
                self._deny("reserve_uncertain")
                if not isinstance(exc, Exception):
                    raise
                return False

    def verify(self, store_id: str, head: Head) -> bool:
        with self._lock:
            if self._held:
                return False
            try:
                self._check()
                if (not _uuid(store_id) or self._store is None or store_id != self._store
                        or not _head(head) or head != self._head):
                    return self._deny("head_or_store_untrusted")
                return True
            except BaseException as exc:
                self._deny("verification_uncertain")
                if not isinstance(exc, Exception):
                    raise
                return False

    def advance(self, store_id: str, old: Head, new: Head) -> bool:
        with self._lock:
            if self._held:
                return False
            try:
                self._check()
                if (not _uuid(store_id) or self._store is None or store_id != self._store
                        or not _head(old) or old != self._head or not _head(new)
                        or new.sequence != old.sequence + 1 or new.digest == old.digest):
                    return self._deny("advance_cas_refused")
                self._publish(store_id, new)
                return True
            except BaseException as exc:
                self._deny("advance_uncertain")
                if not isinstance(exc, Exception):
                    raise
                return False

    def invalidate(self, store_id: str) -> None:
        # A possibly wrong identity is not reason to leave global authority
        # active. The interface is global, not an operator authentication API.
        with self._lock:
            self._deny("global_hold")
