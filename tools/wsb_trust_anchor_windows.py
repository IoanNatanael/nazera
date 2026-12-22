"""NZ-039 Windows exact-HANDLE inspection subset; HOLD_WINDOWS for mutations.

No positive storage admission, ACL changes, native writes, guard creation,
rename or flush are performed by this backend. The optional pinned-root
read-only diagnostic uses a single, fixed handle-relative leaf. The missing trusted path/namespace durability
contract is intentionally not replaced by a file flush or a mock success.
Native inspection is opt-in and accepts a caller-owned already-open HANDLE.
"""
import ctypes
from dataclasses import dataclass
import os
import struct
from typing import Protocol
from threading import RLock
from uuid import uuid4
from uuid import UUID

from tools.wsb_host_authority import Head


HOLD_WINDOWS = "HOLD_WINDOWS"
HANDLE_MATCH_ONLY = "HANDLE_MATCH_ONLY"
_MAX_SD = 65536
_MAX_PATH = 32768
_FILE_ALL_ACCESS = 0x001F01FF
_DIR = 0x10
_REPARSE = 0x400
# Strict subset; unsupported attributes are not silently accepted.
_ALLOWED_ATTRS = 0x1 | 0x2 | 0x4 | _DIR | 0x20 | 0x80


@dataclass(frozen=True)
class HandleFacts:
    disk: bool
    directory: bool
    delete_pending: bool
    links: int
    attributes: int
    reparse_tag: int
    volume: int
    file_id: bytes
    final_path: str
    security_descriptor: bytes


@dataclass(frozen=True)
class ExpectedHandle:
    directory: bool
    volume: int
    file_id: bytes
    final_path: str
    owner_sid: bytes


class HandleReader(Protocol):
    def read(self, handle: int) -> HandleFacts: ...


def _sid(raw, offset, limit):
    if offset < 0 or offset + 8 > limit or raw[offset] != 1:
        raise ValueError("invalid SID header")
    count = raw[offset + 1]
    end = offset + 8 + count * 4
    if not 1 <= count <= 15 or end > limit:
        raise ValueError("invalid SID extent")
    return raw[offset:end], end


def _account_sid(sid):
    # Explicit restrictive subset: SID of a conventional local/domain account.
    # No everyone, built-in group, NULL or arbitrary principal accepted.
    if type(sid) is not bytes:
        return False
    try:
        _, end = _sid(sid, 0, len(sid))
        return (end == len(sid) == 28 and sid[2:8] == b"\x00\x00\x00\x00\x00\x05"
                and struct.unpack_from("<I", sid, 8)[0] == 21)
    except (ValueError, struct.error):
        return False


def owner_only_descriptor(raw, expected_sid):
    """Bounded strict self-relative SD parser; deny unknown ACEs/attributes.

    Require explicit protected DACL, one simple owner-only full-access ACE,
    exact owner SID. This does not evaluate arbitrary Windows ACLs or prove
    operator authenticity; unsupported layouts are HOLD, not normalized.
    """
    if type(raw) is not bytes or not 20 <= len(raw) <= _MAX_SD or not _account_sid(expected_sid):
        return False
    try:
        rev, sbz, control, owner, group, sacl, dacl = struct.unpack_from("<BBHIIII", raw)
        required = 0x8000 | 0x1000 | 0x0004  # SELF_RELATIVE, DACL_PROTECTED, DACL_PRESENT
        # Reject defaulted owner/DACL and unsupported controls/SACL. Group
        # may be absent or a bounded SID; it grants no access in this subset.
        if (rev != 1 or sbz != 0 or (control & required) != required
                or control & ~required or sacl != 0
                or owner < 20 or dacl < 20 or owner % 4 or dacl % 4):
            return False
        owner_sid, owner_end = _sid(raw, owner, len(raw))
        if owner_sid != expected_sid or dacl + 8 > len(raw):
            return False
        acl_rev, reserved, acl_size, count, reserved2 = struct.unpack_from("<BBHHH", raw, dacl)
        end = dacl + acl_size
        if (acl_rev != 2 or reserved != 0 or reserved2 != 0 or count != 1
                or acl_size < 16 or end > len(raw) or not (owner_end <= dacl or end <= owner)):
            return False
        if group:
            if group < 20 or group % 4:
                return False
            _, group_end = _sid(raw, group, len(raw))
            if not (group_end <= owner or owner_end <= group) or not (group_end <= dacl or end <= group):
                return False
        at = dacl + 8
        ace_type, flags, size, mask = struct.unpack_from("<BBHI", raw, at)
        if (ace_type != 0 or flags != 0 or mask != _FILE_ALL_ACCESS
                or size < 16 or at + size != end):
            return False
        ace_sid, ace_end = _sid(raw, at + 8, end)
        return ace_end == end and ace_sid == expected_sid
    except (ValueError, struct.error):
        return False


def _canonical_local(path):
    if type(path) is not str or len(path) > _MAX_PATH or not path.startswith("\\\\?\\Volume{"):
        return False
    volume, sep, relative = path[len("\\\\?\\Volume{"):].partition("}\\")
    try:
        if not sep or str(UUID(volume)) != volume.lower():
            return False
    except (ValueError, AttributeError):
        return False
    # No UNC, device aliases, volume root, streams, relative components or
    # alternate path spellings. Exact normalized name comparison is still
    # not a proof of secure handle-relative ancestry.
    parts = relative.split("\\")
    return all(part not in ("", ".", "..") and not part.endswith((".", " "))
               and not any(ch in part for ch in ':/*?"<>|\0')
               and all(ord(ch) >= 32 for ch in part) for part in parts)


def _identity(volume, file_id):
    return (type(volume) is int and 0 <= volume < 2**64
            and type(file_id) is bytes and len(file_id) == 16 and any(file_id))


def _matches(facts, expected):
    return (
        type(facts) is HandleFacts and type(expected) is ExpectedHandle
        and type(expected.directory) is bool and facts.disk is True
        and facts.directory is expected.directory and facts.delete_pending is False
        and type(facts.links) is int and facts.links == 1
        and type(facts.attributes) is int and 0 < facts.attributes <= 0xFFFFFFFF
        and not facts.attributes & _REPARSE and not facts.attributes & ~_ALLOWED_ATTRS
        and bool(facts.attributes & _DIR) is expected.directory
        and type(facts.reparse_tag) is int and facts.reparse_tag == 0
        and _identity(expected.volume, expected.file_id)
        and _identity(facts.volume, facts.file_id)
        and (facts.volume, facts.file_id) == (expected.volume, expected.file_id)
        and _canonical_local(expected.final_path) and facts.final_path == expected.final_path
        and owner_only_descriptor(facts.security_descriptor, expected.owner_sid)
    )


def inspect_handle(reader: HandleReader, handle: int, expected: ExpectedHandle):
    """Inspect the same caller-owned HANDLE twice. Diagnostic only, never admission."""
    if type(handle) is not int or handle <= 0 or handle >= 2 ** (ctypes.sizeof(ctypes.c_void_p)*8) - 1:
        return HOLD_WINDOWS
    try:
        first = reader.read(handle)
        if not _matches(first, expected):
            return HOLD_WINDOWS
        last = reader.read(handle)
        if last != first or not _matches(last, expected):
            return HOLD_WINDOWS
        return HANDLE_MATCH_ONLY
    except Exception:
        return HOLD_WINDOWS


_DWORD = ctypes.c_uint32
_BOOL = ctypes.c_int32
_PTR = ctypes.c_void_p


class _FileId(ctypes.Structure):
    _fields_ = [("volume", ctypes.c_uint64), ("file_id", ctypes.c_ubyte * 16)]


class _Standard(ctypes.Structure):
    _fields_ = [("allocation", ctypes.c_int64), ("end", ctypes.c_int64),
                ("links", _DWORD), ("delete_pending", ctypes.c_ubyte),
                ("directory", ctypes.c_ubyte)]


class _Attributes(ctypes.Structure):
    _fields_ = [("attributes", _DWORD), ("tag", _DWORD)]


def _bind(dll, name, args, result):
    fn = getattr(dll, name)
    fn.argtypes, fn.restype = args, result
    return fn


class Win32HandleReader:
    """Lazy documented Win32 read-only bindings, unqualified on Windows.

    Requires a previously lawfully opened/pinned handle with READ_CONTROL.
    Does not open, close, duplicate or upgrade the caller's handle. No native
    calls at import; cloud tests use synthetic HandleReader instead.
    """
    def __init__(self):
        if os.name != "nt":
            raise OSError("Windows Win32 inspection unavailable")
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        advapi = ctypes.WinDLL("advapi32", use_last_error=True)
        self._get_type = _bind(kernel, "GetFileType", [_PTR], _DWORD)
        self._info = _bind(kernel, "GetFileInformationByHandleEx",
                           [_PTR, ctypes.c_int32, _PTR, _DWORD], _BOOL)
        self._name = _bind(kernel, "GetFinalPathNameByHandleW",
                           [_PTR, _PTR, _DWORD, _DWORD], _DWORD)
        self._security = _bind(advapi, "GetSecurityInfo",
                               [_PTR, ctypes.c_int32, _DWORD, _PTR, _PTR,
                                _PTR, _PTR, ctypes.POINTER(_PTR)], _DWORD)
        self._valid_sd = _bind(advapi, "IsValidSecurityDescriptor", [_PTR], _BOOL)
        self._control = _bind(advapi, "GetSecurityDescriptorControl",
                              [_PTR, ctypes.POINTER(ctypes.c_uint16), ctypes.POINTER(_DWORD)], _BOOL)
        self._length = _bind(advapi, "GetSecurityDescriptorLength", [_PTR], _DWORD)
        self._free = _bind(kernel, "LocalFree", [_PTR], _PTR)

    def _query(self, handle, kind, structure):
        obj = structure()
        if not self._info(handle, kind, ctypes.byref(obj), ctypes.sizeof(obj)):
            raise OSError("GetFileInformationByHandleEx failed")
        return obj

    def _descriptor(self, handle):
        sd = _PTR()
        try:
            # SE_FILE_OBJECT=1, OWNER_SECURITY_INFORMATION|DACL_SECURITY_INFORMATION=5.
            if self._security(handle, 1, 5, None, None, None, None, ctypes.byref(sd)) or not sd.value:
                raise OSError("GetSecurityInfo failed")
            control, revision = ctypes.c_uint16(), _DWORD()
            if (not self._valid_sd(sd) or not self._control(sd, ctypes.byref(control), ctypes.byref(revision))
                    or not control.value & 0x8000):
                raise OSError("invalid/non-self-relative descriptor")
            size = self._length(sd)
            if not 20 <= size <= _MAX_SD:
                raise OSError("security descriptor extent unsupported")
            return ctypes.string_at(sd, size)
        finally:
            if sd.value:
                if self._free(sd):
                    raise OSError("LocalFree failed")

    def read(self, handle):
        if type(handle) is not int or handle <= 0 or handle >= 2 ** (ctypes.sizeof(_PTR)*8) - 1:
            raise OSError("invalid handle")
        h = _PTR(handle)
        if self._get_type(h) != 1:  # FILE_TYPE_DISK
            raise OSError("not a disk handle")
        ids = self._query(h, 18, _FileId)       # FileIdInfo
        standard = self._query(h, 1, _Standard)  # FileStandardInfo
        attrs = self._query(h, 9, _Attributes)  # FileAttributeTagInfo
        if standard.directory not in (0, 1) or standard.delete_pending not in (0, 1):
            raise OSError("invalid standard information")
        name = (ctypes.c_uint16 * _MAX_PATH)(*([0xFFFF] * _MAX_PATH))
        size = self._name(h, name, len(name), 1)  # VOLUME_NAME_GUID | FILE_NAME_NORMALIZED
        if (type(size) is not int or not 0 < size < len(name) or name[size] != 0
                or any(unit == 0 for unit in name[:size])):
            raise OSError("normalized volume path unavailable or truncated")
        try:
            path = struct.pack("<" + "H" * size, *name[:size]).decode("utf-16-le", "strict")
        except UnicodeError as exc:
            raise OSError("invalid UTF-16 normalized path") from exc
        if len(path.encode("utf-16-le")) // 2 != size:
            raise OSError("normalized path length mismatch")
        return HandleFacts(True, bool(standard.directory), bool(standard.delete_pending),
                           standard.links, attrs.attributes, attrs.tag, ids.volume,
                           bytes(ids.file_id), path, self._descriptor(h))



# Fixed single-component namespace. No caller path or multi-component traversal
# is accepted by the relative port. Windows storage admission remains HOLD.
GUARD_LEAF = ".wsb-anchor-owner"
ROOT_PINNED_ONLY = "ROOT_PINNED_ONLY"
GUARD_READBACK_ONLY = "GUARD_READBACK_ONLY"
_FILE_OPEN = 1
_FILE_CREATE = 2
_FILE_OPENED = 1
_FILE_CREATED = 2
_MAX_GUARD = 4096


@dataclass(frozen=True)
class RelativeRequest:
    name: str
    disposition: int
    descriptor: bytes | None


@dataclass(frozen=True)
class RelativeResult:
    handle: int
    information: int


class RootPort(HandleReader, Protocol):
    """Owned root duplicate and exact, single-child relative operations.

    A future mutating implementation must prove no redirect at the effect
    boundary, exclusive creation, pinned root and child, and namespace
    durability. The native subset below deliberately refuses mutations.
    """
    def duplicate(self, source: int) -> int: ...
    def close(self, handle: int) -> None: ...
    def relative(self, root: int, request: RelativeRequest) -> RelativeResult: ...
    def append(self, handle: int, raw: bytes) -> None: ...
    def flush(self, handle: int) -> None: ...
    def readback(self, handle: int, limit: int) -> bytes: ...


def _valid_handle(handle):
    return type(handle) is int and 0 < handle < 2 ** (ctypes.sizeof(_PTR)*8) - 1


def _uuid(value):
    try:
        return type(value) is str and str(UUID(value)) == value and UUID(value).int != 0
    except (ValueError, AttributeError, TypeError):
        return False


def _head_ok(value):
    return (type(value) is Head and type(value.sequence) is int
            and 0 <= value.sequence <= (1 << 63)-1
            and type(value.digest) is str and len(value.digest) == 64
            and all(c in "0123456789abcdef" for c in value.digest))


def _private_descriptor(sid):
    if not _account_sid(sid):
        raise ValueError("unsupported owner")
    ace = struct.pack("<BBHI", 0, 0, 8 + len(sid), _FILE_ALL_ACCESS) + sid
    acl = struct.pack("<BBHHH", 2, 0, 8 + len(ace), 1, 0) + ace
    sd = struct.pack("<BBHIIII", 1, 0, 0x9004, 20, 0, 0, 20 + len(sid)) + sid + acl
    if not owner_only_descriptor(sd, sid):
        raise ValueError("invalid private descriptor")
    return sd


class PinnedRoot:
    """Diagnostic root/guard candidate, never a launch-capable TrustAnchor.

    Local serialized object owns a duplicated root and any created child.
    The expected root UUID/file ID/path/owner are caller-supplied independent
    expectations, not learned from the observed handle. No authority follows
    from a local file or this diagnostic result. Native creation is disabled.
    """
    def __init__(self, port: RootPort, expected: ExpectedHandle):
        self._port, self._expected = port, expected
        self._lock = RLock()
        self._blocked = True
        self._busy = False
        self._attempted = False
        self._root = None
        self._guard = None
        self._child_expected = None
        self._raw = b""
        self._head = None
        self._store = None
        self._session = str(uuid4())
        self._status = HOLD_WINDOWS

    def __copy__(self):
        raise TypeError("pinned handles cannot be copied")

    def __deepcopy__(self, _memo):
        raise TypeError("pinned handles cannot be copied")

    def __reduce_ex__(self, _protocol):
        raise TypeError("pinned handles cannot be serialized")

    @property
    def status(self):
        with self._lock:
            return self._status

    @property
    def held(self):
        # Even a successful root/guard diagnostic is never execution authority.
        return True

    @classmethod
    def pin(cls, port: RootPort, source: int, expected: ExpectedHandle):
        self = cls(port, expected)
        with self._lock:
            try:
                if (not _valid_handle(source) or type(expected) is not ExpectedHandle
                        or expected.directory is not True or not _canonical_local(expected.final_path)
                        or not _account_sid(expected.owner_sid)
                        or not _identity(expected.volume, expected.file_id)):
                    raise ValueError("independent directory expectation required")
                duplicate = port.duplicate(source)
                if not _valid_handle(duplicate) or duplicate == source:
                    raise OSError("own duplicate required")
                self._root = duplicate
                self._blocked = False
                self._check_root()
                self._status = ROOT_PINNED_ONLY
            except BaseException as exc:
                self._deny()
                if not isinstance(exc, Exception):
                    raise
        return self

    def _check_root(self):
        root = self._root
        if (self._blocked or root is None
                or inspect_handle(self._port, root, self._expected) != HANDLE_MATCH_ONLY
                or self._blocked or self._root != root):
            raise OSError("pinned root untrusted")

    def _check_guard(self):
        child = self._guard
        if (self._blocked or child is None or self._child_expected is None
                or inspect_handle(self._port, child, self._child_expected) != HANDLE_MATCH_ONLY
                or self._blocked or self._guard != child):
            raise OSError("pinned guard untrusted")

    def _deny(self):
        # Latch before potentially failing cleanup. Never retry ownership
        # operations or reconstruct authority if the close outcome is unknown.
        self._blocked, self._status = True, HOLD_WINDOWS
        handles = (self._guard, self._root)
        self._guard = self._root = None
        for handle in handles:
            if handle is not None:
                try:
                    self._port.close(handle)
                except Exception:
                    pass
        return HOLD_WINDOWS

    def invalidate(self):
        with self._lock:
            return self._deny()

    def close(self):
        return self.invalidate()

    def _child_path(self):
        return self._expected.final_path + "\\" + GUARD_LEAF

    def inspect_existing_guard(self, expected: ExpectedHandle):
        """Read-only FILE_OPEN of the fixed leaf, no recovered authority."""
        with self._lock:
            child = None
            try:
                if self._attempted or self._busy:
                    raise ValueError("one-shot diagnostic already attempted")
                self._attempted = self._busy = True
                self._check_root()
                if (type(expected) is not ExpectedHandle
                        or expected.directory is not False
                        or expected.final_path != self._child_path()
                        or expected.volume != self._expected.volume
                        or expected.owner_sid != self._expected.owner_sid
                        or expected.file_id == self._expected.file_id):
                    raise ValueError("independent child expectation required")
                root = self._root
                result = self._port.relative(root, RelativeRequest(GUARD_LEAF, _FILE_OPEN, None))
                if (type(result) is RelativeResult and _valid_handle(result.handle)
                        and result.handle != root):
                    child = result.handle
                if (self._blocked or child is None or type(result.information) is not int
                        or result.information != _FILE_OPENED
                        or inspect_handle(self._port, child, expected) != HANDLE_MATCH_ONLY):
                    raise OSError("relative open not positively matched")
                self._check_root()
                self._blocked, self._status = True, HOLD_WINDOWS
                closing, child = child, None
                self._port.close(closing)
                closing, self._root = self._root, None
                self._port.close(closing)
                return HANDLE_MATCH_ONLY
            except BaseException as exc:
                self._blocked, self._status = True, HOLD_WINDOWS
                if child is not None:
                    try:
                        self._port.close(child)
                    except Exception:
                        pass
                self._deny()
                if not isinstance(exc, Exception):
                    raise
                return HOLD_WINDOWS
            finally:
                self._busy = False

    def _record(self, head):
        # Bounded deterministic append record. No authoritative replay parser.
        return (self._session + " " + self._store + " " + str(head.sequence)
                + " " + head.digest + "\n").encode("ascii")

    def _append(self, head):
        self._check_root()
        self._check_guard()
        prior = self._port.readback(self._guard, _MAX_GUARD)
        if type(prior) is not bytes or prior != self._raw or self._blocked:
            raise OSError("unexpected guard prefix")
        raw = self._record(head)
        expected = self._raw + raw
        if len(expected) > _MAX_GUARD:
            raise ValueError("guard extent exhausted")
        self._check_root()
        self._check_guard()
        if self._port.append(self._guard, raw) is not None or self._blocked:
            raise OSError("append unconfirmed")
        self._check_root()
        self._check_guard()
        if self._port.flush(self._guard) is not None or self._blocked:
            raise OSError("flush unconfirmed")
        observed = self._port.readback(self._guard, _MAX_GUARD)
        if type(observed) is not bytes or observed != expected or self._blocked:
            raise OSError("guard readback mismatch")
        self._check_guard()
        self._check_root()
        self._raw, self._head = expected, head
        self._status = GUARD_READBACK_ONLY
        return self._status

    def create_guard(self, store_id: str, initial: Head):
        """Exclusive FILE_CREATE request on pinned root; mutating fake only.

        Native RootPort refuses this before issuing any mutating API. Guard
        readback is a D1 diagnostic, not proof of durable namespace creation.
        """
        with self._lock:
            try:
                if self._attempted or self._busy:
                    raise ValueError("one-shot guard already attempted")
                self._attempted = self._busy = True  # burn intent BEFORE any I/O
                self._check_root()
                if not _uuid(store_id) or not _head_ok(initial) or initial.sequence != 0:
                    raise ValueError("invalid guard reservation")
                request = RelativeRequest(GUARD_LEAF, _FILE_CREATE,
                                          _private_descriptor(self._expected.owner_sid))
                root = self._root
                result = self._port.relative(root, request)
                if (type(result) is RelativeResult and _valid_handle(result.handle)
                        and result.handle != root):
                    self._guard = result.handle
                if (self._blocked or self._guard is None or type(result.information) is not int
                        or result.information != _FILE_CREATED):
                    raise OSError("exclusive creation unconfirmed")
                # New ID cannot be preselected; pin the actual newly returned
                # handle and recheck all facts, then all later comparisons exact.
                facts = self._port.read(self._guard)
                if (type(facts) is not HandleFacts or facts.file_id == self._expected.file_id):
                    raise OSError("new child identity invalid")
                self._child_expected = ExpectedHandle(False, self._expected.volume, facts.file_id,
                                                       self._child_path(), self._expected.owner_sid)
                if not _matches(facts, self._child_expected):
                    raise OSError("new child metadata mismatch")
                self._store = store_id
                return self._append(initial)
            except BaseException as exc:
                self._deny()
                if not isinstance(exc, Exception):
                    raise
                return HOLD_WINDOWS
            finally:
                self._busy = False

    def append_guard(self, old: Head, new: Head):
        """Diagnostic append-only head CAS on the already-pinned child."""
        with self._lock:
            try:
                if (self._blocked or self._busy or self._status != GUARD_READBACK_ONLY
                        or not _head_ok(old) or old != self._head or not _head_ok(new)
                        or new.sequence != old.sequence + 1 or new.digest == old.digest):
                    raise ValueError("guard head CAS refused")
                self._busy = True
                return self._append(new)
            except BaseException as exc:
                self._deny()
                if not isinstance(exc, Exception):
                    raise
                return HOLD_WINDOWS
            finally:
                self._busy = False


class _UnicodeString(ctypes.Structure):
    _fields_ = [("length", ctypes.c_uint16), ("maximum_length", ctypes.c_uint16),
                ("buffer", _PTR)]


class _ObjectAttributes(ctypes.Structure):
    _fields_ = [("length", _DWORD), ("root_directory", _PTR),
                ("object_name", ctypes.POINTER(_UnicodeString)), ("attributes", _DWORD),
                ("security_descriptor", _PTR), ("security_qos", _PTR)]


class _IoStatusUnion(ctypes.Union):
    _fields_ = [("status", ctypes.c_int32), ("pointer", _PTR)]


class _IoStatus(ctypes.Structure):
    _fields_ = [("result", _IoStatusUnion), ("information", ctypes.c_size_t)]


class NativeRootPort(Win32HandleReader):
    """Unqualified Windows read-only relative-open and owned-handle bindings.

    Root source must be a lawfully acquired directory HANDLE from NtCreateFile
    with independently known identity and no unsafe initial path resolution.
    The caller must not close/reuse the source during duplication. No native
    creation, append, flush or claimed namespace durability is implemented.
    """
    def __init__(self):
        super().__init__()
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        ntdll = ctypes.WinDLL("ntdll", use_last_error=True)
        self._current = _bind(kernel, "GetCurrentProcess", [], _PTR)
        self._duplicate = _bind(kernel, "DuplicateHandle",
                                [_PTR, _PTR, _PTR, ctypes.POINTER(_PTR), _DWORD, _BOOL, _DWORD], _BOOL)
        self._close = _bind(kernel, "CloseHandle", [_PTR], _BOOL)
        self._ntcreate = _bind(ntdll, "NtCreateFile",
            [ctypes.POINTER(_PTR), _DWORD, ctypes.POINTER(_ObjectAttributes),
             ctypes.POINTER(_IoStatus), _PTR, _DWORD, _DWORD, _DWORD, _DWORD, _PTR, _DWORD],
            ctypes.c_int32)

    def duplicate(self, source):
        if not _valid_handle(source):
            raise OSError("invalid source handle")
        current = self._current()
        target = _PTR()
        if not self._duplicate(current, _PTR(source), current, ctypes.byref(target),
                               0, False, 2):  # DUPLICATE_SAME_ACCESS, non-inheritable
            raise OSError("DuplicateHandle failed")
        if not _valid_handle(target.value) or target.value == source:
            raise OSError("owned duplicate unavailable")
        return target.value

    def close(self, handle):
        if not _valid_handle(handle) or not self._close(_PTR(handle)):
            raise OSError("CloseHandle unconfirmed")

    def relative(self, root, request):
        if (not _valid_handle(root) or type(request) is not RelativeRequest
                or request.name != GUARD_LEAF or type(request.disposition) is not int
                or request.disposition != _FILE_OPEN or request.descriptor is not None):
            raise OSError("HOLD_WINDOWS: native namespace mutation unsupported")
        raw_name = GUARD_LEAF.encode("utf-16-le")
        units = (ctypes.c_uint16 * (len(raw_name)//2 + 1))()
        ctypes.memmove(units, raw_name, len(raw_name))
        name = _UnicodeString(len(raw_name), len(raw_name)+2, ctypes.cast(units, _PTR))
        attributes = _ObjectAttributes(ctypes.sizeof(_ObjectAttributes), _PTR(root),
                                       ctypes.pointer(name), 0, None, None)
        output, ios = _PTR(), _IoStatus()
        # READ_CONTROL | SYNCHRONIZE | FILE_READ_ATTRIBUTES, share=0,
        # FILE_OPEN, FILE_NON_DIRECTORY_FILE|FILE_SYNCHRONOUS_IO_NONALERT|
        # FILE_OPEN_REPARSE_POINT. No OBJ_DONT_REPARSE reliance (user-mode
        # NtCreateFile's documented Attributes subset is zero/case-insensitive).
        status = self._ntcreate(ctypes.byref(output), 0x120080, ctypes.byref(attributes),
                                ctypes.byref(ios), None, 0, 0, _FILE_OPEN,
                                0x00200060, None, 0)
        if (status != 0 or ios.result.status != 0 or ios.information != _FILE_OPENED
                or not _valid_handle(output.value) or output.value == root):
            if _valid_handle(output.value) and output.value != root:
                self.close(output.value)
            raise OSError("relative FILE_OPEN unconfirmed")
        return RelativeResult(output.value, ios.information)

    def append(self, handle, raw):
        raise OSError("HOLD_WINDOWS: native append unsupported")

    def flush(self, handle):
        raise OSError("HOLD_WINDOWS: native flush unsupported")

    def readback(self, handle, limit):
        raise OSError("HOLD_WINDOWS: native guard content readback unsupported")


class WindowsTrustAnchor:
    """Fail-closed TrustAnchor storage backend until critical proof is available.

    No qualified storage mutation exists: CREATE_NEW + exact-HANDLE ACL and
    identity checks, safe ancestor binding, and durable namespace publication
    still require separate Windows qualification. Even HANDLE_MATCH_ONLY
    cannot activate this object. No path is touched; no HOLD durability claim.
    """
    @property
    def held(self):
        return True

    @property
    def hold_persisted(self):
        return False

    @property
    def reason(self):
        return HOLD_WINDOWS

    @classmethod
    def provision(cls, path):
        return cls()

    @classmethod
    def reopen(cls, path):
        return cls()

    def reserve(self, store_id: str, head: Head) -> bool:
        return False

    def verify(self, store_id: str, head: Head) -> bool:
        return False

    def advance(self, store_id: str, old: Head, new: Head) -> bool:
        return False

    def invalidate(self, store_id: str) -> None:
        pass
