"""NZ-039 Windows exact-HANDLE inspection subset; HOLD_WINDOWS for mutations.

No path opening, ACL changes, writes, guard creation, rename or flush are
performed by this backend. The missing trusted path/namespace durability
contract is intentionally not replaced by a file flush or a mock success.
Native inspection is opt-in and accepts a caller-owned already-open HANDLE.
"""
import ctypes
from dataclasses import dataclass
import os
import struct
from typing import Protocol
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
                           [_PTR, ctypes.c_wchar_p, _DWORD, _DWORD], _DWORD)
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
        name = ctypes.create_unicode_buffer(_MAX_PATH)
        size = self._name(h, name, len(name), 1)  # VOLUME_NAME_GUID | FILE_NAME_NORMALIZED
        if not 0 < size < len(name):
            raise OSError("normalized volume path unavailable")
        return HandleFacts(True, bool(standard.directory), bool(standard.delete_pending),
                           standard.links, attrs.attributes, attrs.tag, ids.volume,
                           bytes(ids.file_id), name.value, self._descriptor(h))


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
