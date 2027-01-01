"""NZ773 private one-shot Windows file-ID observation, disabled by default.

Only an independently selected cooperating host epoch and separately approved
exact file scope may be observed, after actual NZ762 mutex comparison. No
profile discovery, path supplied by a request, content/SQLite read, DACL
claim, lock acquisition, native START or authority. Nothing is wired live.
"""
from abc import abstractmethod
from contextlib import contextmanager, ExitStack
import ctypes as c
from dataclasses import dataclass
import os
from pathlib import PureWindowsPath
import re
import sys

import project_session_native_owner_v2 as owner_v2

VERSION = "project-session-native-file-identity-v2-observation-only"
# Win32 FILE_INFO_BY_HANDLE_CLASS, fixed-width layouts, not POSIX wintypes.
_FILE_STANDARD_INFO = 1
_FILE_ATTRIBUTE_TAG_INFO = 9
_FILE_ID_INFO = 18
_FILE_READ_ATTRIBUTES = 0x80
_FILE_READ_DATA_OR_LIST_DIRECTORY = 0x1
_FILE_SHARE_READ_WRITE = 0x3  # intentionally no FILE_SHARE_DELETE
_OPEN_EXISTING = 3
_OPEN_REPARSE_POINT = 0x00200000
_BACKUP_SEMANTICS = 0x02000000
_FILE_ATTRIBUTE_REPARSE_POINT = 0x400
_FILE_ATTRIBUTE_DIRECTORY = 0x10
_DRIVE_FIXED = 3
_FILE_TYPE_DISK = 1
_VOLUME_NAME_NT = 2
_INVALID_HANDLE = c.c_void_p(-1).value
_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(10)), *(f"LPT{i}" for i in range(10))}


class _FileId128(c.Structure):
    _fields_ = [("Identifier", c.c_ubyte * 16)]


class _FileIdInfo(c.Structure):
    _fields_ = [("VolumeSerialNumber", c.c_uint64), ("FileId", _FileId128)]


class _FileAttributeTagInfo(c.Structure):
    _fields_ = [("FileAttributes", c.c_uint32), ("ReparseTag", c.c_uint32)]


class _FileStandardInfo(c.Structure):
    _fields_ = [("AllocationSize", c.c_int64), ("EndOfFile", c.c_int64),
                ("NumberOfLinks", c.c_uint32), ("DeletePending", c.c_ubyte), ("Directory", c.c_ubyte)]


@dataclass(frozen=True, repr=False)
class _FileIdentity:
    """Native volume serial + 128-bit file ID, not a mutex or persistent ID."""
    volume: int
    file_id: bytes


@dataclass(frozen=True, eq=False, repr=False)
class ApprovedFileScope:
    """Separate cooperating host approval to observe only selected objects.

    This is not a proof of file identity/DACL. The profile and workspace must
    be the exact selected path objects; the only file is studio.sqlite in
    that workspace. Return this same object during the observation lifetime.
    No concrete production scope owner exists at this source revision.
    """
    epoch: owner_v2.SelectedHostEpoch
    profile: object
    workspace: object
    database: object


class ReviewedFileIdentityLifecycle(owner_v2.ReviewedHostLifecycle):
    @abstractmethod
    def observe_file_scope(self) -> ApprovedFileScope:
        """Return independently approved exact scope, or raise on revocation."""


@dataclass(frozen=True)
class NativeFileIdentityObservation:
    status: str
    windows_file_ids_observed: bool = False
    version: str = VERSION
    read_only: bool = True
    retained_handles: bool = False
    dacl_measured: bool = False
    path_authority_proven: bool = False
    stop_marker_ledger_measured: bool = False
    sqlite_handle_identity_proven: bool = False
    metadata_measured: bool = False
    operational_authority: bool = False
    native_start_authorized: bool = False
    memory_enabled: bool = False


class _Refusal(RuntimeError):pass


_REASONS = frozenset(("HOLD_NATIVE_WINDOWS_REQUIRED", "HOLD_INDEPENDENT_FILE_SCOPE_LIFECYCLE_REQUIRED",
    "HOLD_FILE_SCOPE_UNAVAILABLE", "HOLD_FILE_SCOPE_CHANGED", "HOLD_FILE_SCOPE_INVALID",
    "HOLD_NATIVE_MUTEX_OR_STOP", "HOLD_LOCAL_FIXED_DRIVE_REQUIRED", "HOLD_NATIVE_FILE_OPEN",
    "HOLD_NATIVE_FILE_KIND", "HOLD_NATIVE_FILE_REPARSE", "HOLD_NATIVE_FILE_LINK_OR_DELETE",
    "HOLD_NATIVE_FINAL_PATH", "HOLD_NATIVE_FILE_ID_UNAVAILABLE", "HOLD_NATIVE_FILE_ID_CHANGED",
    "HOLD_NATIVE_FILE_CLOSE_UNCONFIRMED"))


def _need(ok, reason):
    if not ok:raise _Refusal(reason)


def _windows():
    return os.name == "nt" and sys.platform == "win32"


def _safe_status(exc):
    if type(exc) is _Refusal and len(exc.args)==1 and type(exc.args[0]) is str and exc.args[0] in _REASONS:
        return exc.args[0]
    return "HOLD_NATIVE_FILE_OBSERVATION_FAILED"


def _canonical_local(path):
    # Pure lexical validation only. Never resolve a selected path, expand a
    # short alias, consult cwd, or traverse a UNC/device/alternate stream.
    p=PureWindowsPath(path)
    _need(p.is_absolute() and re.fullmatch(r"[A-Za-z]:",p.drive) is not None
          and len(p.parts)<=32 and len(str(p))<=1024, "HOLD_FILE_SCOPE_INVALID")
    for component in p.parts[1:]:
        base=component.split('.')[0].upper()
        _need(0<len(component)<=255 and component not in ('.','..')
              and not component.endswith((' ','.')) and base not in _RESERVED
              and not any(ord(ch)<32 or ord(ch)==127 or ch in '<>:"|?*' for ch in component),
              "HOLD_FILE_SCOPE_INVALID")
    return p


def _scope_plan(scope, epoch):
    _need(type(scope) is ApprovedFileScope and type(epoch) is owner_v2.SelectedHostEpoch
          and scope.epoch is epoch and scope.profile is epoch.paths.profile
          and scope.workspace is epoch.paths.workspace
          and type(scope.database) is type(scope.workspace)
          and str(scope.database)==str(scope.workspace/'studio.sqlite'), "HOLD_FILE_SCOPE_INVALID")
    # Construct the actual leaf from the selected workspace, not a
    # case-folded equality alias (NTFS can have case-sensitive directories).
    profile,workspace,database=map(_canonical_local,(scope.profile,scope.workspace,scope.workspace/'studio.sqlite'))
    _need(profile!=PureWindowsPath(profile.anchor)
          and str(workspace) in (str(profile),str(profile/'workspace'))
          and str(database)==str(workspace/'studio.sqlite'), "HOLD_FILE_SCOPE_INVALID")
    # Every existing ancestor stays pinned until closing the last handle.
    chain=[PureWindowsPath(workspace.anchor)]
    for part in workspace.parts[1:]:chain.append(chain[-1]/part)
    _need(str(profile) in tuple(map(str,chain)) and str(chain[-1])==str(workspace), "HOLD_FILE_SCOPE_INVALID")
    return tuple(chain),database


def _scope_current(lifecycle, scope=None):
    try:observed=lifecycle.observe_file_scope()
    except (KeyboardInterrupt,SystemExit):raise
    except BaseException:raise _Refusal("HOLD_FILE_SCOPE_UNAVAILABLE") from None
    _need(type(observed) is ApprovedFileScope, "HOLD_FILE_SCOPE_UNAVAILABLE")
    if scope is not None:_need(observed is scope, "HOLD_FILE_SCOPE_CHANGED")
    return observed


def _owner_current(observer, lifecycle, scope):
    # Scope callback precedes the native owner recheck, so a callback-driven
    # selection change is refused before the next filesystem operation.
    _scope_current(lifecycle,scope)
    result=observer.observe()
    _need(result.windows_mutex_observed is True and result.operational_authority is False
          and observer._epoch is scope.epoch, "HOLD_NATIVE_MUTEX_OR_STOP")
    epoch=scope.epoch
    authority=sys.modules.get('execution_authority')
    _need(authority is not None and authority.__dict__.get('_STOP') is epoch.stop_latch
          and not epoch.stop_latch.is_set() and not epoch.closing_latch.is_set(), "HOLD_NATIVE_MUTEX_OR_STOP")


class _Win32ReadOnly:
    """Existing native binding helper, loaded only after actual owner/scope."""
    def __init__(self):
        _need(_windows(), "HOLD_NATIVE_WINDOWS_REQUIRED")
        from tools.restricted_demo import native
        self.open=native.open_dir  # reviewed CreateFileW binding
        self.close=native.close
        self.info=native.api(native.kernel,'GetFileInformationByHandleEx',native.BOOL,
                             native.HANDLE,c.c_int,native.LPVOID,native.DWORD)
        self.final=native.api(native.kernel,'GetFinalPathNameByHandleW',native.DWORD,
                              native.HANDLE,native.LPWSTR,native.DWORD,native.DWORD)
        self.drive=native.api(native.kernel,'GetDriveTypeW',native.DWORD,native.LPWSTR)
        self.kind=native.api(native.kernel,'GetFileType',native.DWORD,native.HANDLE)
        self.dos_device=native.api(native.kernel,'QueryDosDeviceW',native.DWORD,
                                   native.LPWSTR,native.LPWSTR,native.DWORD)


def _drive_mapping(api, root):
    # Query only the already approved drive, not the user's volume inventory.
    # Refuse substituted/redirected/unknown or ambiguous DOS device mappings.
    _need(_windows(), "HOLD_NATIVE_WINDOWS_REQUIRED")
    target=c.create_unicode_buffer(32768)
    length=api.dos_device(root.drive,target,len(target))
    _need(0<length<len(target), "HOLD_LOCAL_FIXED_DRIVE_REQUIRED")
    items=[s for s in target[:length].split('\0') if s]
    _need(len(items)==1 and re.fullmatch(r"\\Device\\HarddiskVolume[0-9]+",items[0],re.IGNORECASE) is not None,
          "HOLD_LOCAL_FIXED_DRIVE_REQUIRED")
    _need(api.drive(root.anchor)==_DRIVE_FIXED, "HOLD_LOCAL_FIXED_DRIVE_REQUIRED")
    return items[0].casefold()


@contextmanager
def _open_existing(api,path,directory):
    _need(_windows(), "HOLD_NATIVE_WINDOWS_REQUIRED")
    handle=None
    # Same existing-object/no-delete-sharing flags as the reviewed helpers.
    # Attribute-only access does not participate in normal share conflicts:
    # request the minimal read/list right as well. This code never reads
    # file contents or enumerates a directory; no write, create, privilege
    # adjustment or DACL mutation is requested.
    name='\\\\?\\'+str(path)
    flags=_OPEN_REPARSE_POINT|(_BACKUP_SEMANTICS if directory else 0)
    try:
        handle=api.open(name,_FILE_READ_ATTRIBUTES|_FILE_READ_DATA_OR_LIST_DIRECTORY,
                        _FILE_SHARE_READ_WRITE,None,_OPEN_EXISTING,flags,None)
        _need(handle not in (None,0,_INVALID_HANDLE), "HOLD_NATIVE_FILE_OPEN")
        yield handle,name
    finally:
        if handle not in (None,0,_INVALID_HANDLE):
            _need(bool(api.close(handle)), "HOLD_NATIVE_FILE_CLOSE_UNCONFIRMED")


def _same_dos_spelling(observed, expected):
    # The normalized final path may change the drive-letter case, but do
    # not fold any path segment in a potentially case-sensitive directory.
    prefix='\\\\?\\'
    return (type(observed) is str and type(expected) is str
            and observed.startswith(prefix) and expected.startswith(prefix)
            and len(observed)>=7 and len(expected)>=7
            and re.fullmatch(r"[A-Za-z]:\\",observed[4:7]) is not None
            and re.fullmatch(r"[A-Za-z]:\\",expected[4:7]) is not None
            and observed[4].casefold()==expected[4].casefold()
            and observed[5:]==expected[5:])


def _same_nt_spelling(observed, path, mapping):
    # Bind the actual opened handle to the approved selected drive's native
    # target as well as its DOS spelling. Only device-name case may differ;
    # exact child segments matter in a case-sensitive directory.
    if type(observed) is not str or type(mapping) is not str:
        return False
    suffix=str(path)[2:]
    if path == PureWindowsPath(path.anchor):
        return observed.casefold() in (mapping.casefold(), (mapping+'\\').casefold())
    return (observed[:len(mapping)].casefold()==mapping.casefold()
            and observed[len(mapping):]==suffix)


def _query_identity(api,handle,name,directory,path,mapping):
    _need(_windows(), "HOLD_NATIVE_WINDOWS_REQUIRED")
    _need(api.kind(handle)==_FILE_TYPE_DISK, "HOLD_NATIVE_FILE_KIND")
    tag=_FileAttributeTagInfo()
    _need(bool(api.info(handle,_FILE_ATTRIBUTE_TAG_INFO,c.byref(tag),c.sizeof(tag))), "HOLD_NATIVE_FILE_KIND")
    _need(not tag.FileAttributes&_FILE_ATTRIBUTE_REPARSE_POINT and tag.ReparseTag==0, "HOLD_NATIVE_FILE_REPARSE")
    _need(bool(tag.FileAttributes&_FILE_ATTRIBUTE_DIRECTORY)==directory, "HOLD_NATIVE_FILE_KIND")
    standard=_FileStandardInfo()
    _need(bool(api.info(handle,_FILE_STANDARD_INFO,c.byref(standard),c.sizeof(standard))), "HOLD_NATIVE_FILE_KIND")
    _need(standard.Directory==int(directory) and standard.DeletePending==0
          and standard.NumberOfLinks>0 and (directory or standard.NumberOfLinks==1), "HOLD_NATIVE_FILE_LINK_OR_DELETE")
    final=c.create_unicode_buffer(32768)
    length=api.final(handle,final,len(final),0)  # normalized DOS path
    _need(0<length<len(final) and _same_dos_spelling(final.value,name), "HOLD_NATIVE_FINAL_PATH")
    nt_final=c.create_unicode_buffer(32768)
    nt_length=api.final(handle,nt_final,len(nt_final),_VOLUME_NAME_NT)
    _need(0<nt_length<len(nt_final) and _same_nt_spelling(nt_final.value,path,mapping), "HOLD_NATIVE_FINAL_PATH")
    native_id=_FileIdInfo()
    _need(bool(api.info(handle,_FILE_ID_INFO,c.byref(native_id),c.sizeof(native_id))), "HOLD_NATIVE_FILE_ID_UNAVAILABLE")
    file_id=bytes(native_id.FileId.Identifier)
    _need(native_id.VolumeSerialNumber>0 and len(file_id)==16 and any(file_id), "HOLD_NATIVE_FILE_ID_UNAVAILABLE")
    return _FileIdentity(native_id.VolumeSerialNumber,file_id)


def _observe_approved_scope(observer,lifecycle,scope):
    # This private seam has no free-standing path argument. The only possible
    # roots come from the already compared and independently approved epoch.
    _need(_windows(), "HOLD_NATIVE_WINDOWS_REQUIRED")
    _owner_current(observer,lifecycle,scope)
    directories,database=_scope_plan(scope,observer._epoch)
    api=_Win32ReadOnly()
    mapping=_drive_mapping(api,directories[0])
    with ExitStack() as stack:
        records=[]
        for path,directory in (*((p,True) for p in directories),(database,False)):
            _owner_current(observer,lifecycle,scope)
            _need(_drive_mapping(api,directories[0])==mapping, "HOLD_LOCAL_FIXED_DRIVE_REQUIRED")
            handle,name=stack.enter_context(_open_existing(api,path,directory))
            _owner_current(observer,lifecycle,scope)
            identity=_query_identity(api,handle,name,directory,path,mapping)
            _need(not records or identity.volume==records[0][3].volume, "HOLD_NATIVE_FILE_ID_CHANGED")
            _need(not any(identity==r[3] for r in records), "HOLD_NATIVE_FILE_ID_CHANGED")
            records.append((handle,name,directory,identity,path))
        # All ancestor handles and the read-capable file handle used only
        # for information queries remain open.
        _owner_current(observer,lifecycle,scope)
        _need(_drive_mapping(api,directories[0])==mapping, "HOLD_LOCAL_FIXED_DRIVE_REQUIRED")
        for handle,name,directory,identity,path in records:
            _owner_current(observer,lifecycle,scope)
            _need(_query_identity(api,handle,name,directory,path,mapping)==identity, "HOLD_NATIVE_FILE_ID_CHANGED")
        _owner_current(observer,lifecycle,scope)
    # Closure is part of the observation. No identities or handles escape;
    # a later SQLite read cannot reuse these closed-handle observations.
    _owner_current(observer,lifecycle,scope)
    _need(_drive_mapping(api,directories[0])==mapping, "HOLD_LOCAL_FIXED_DRIVE_REQUIRED")
    _owner_current(observer,lifecycle,scope)


def observe_selected_file_identity(lifecycle=None,*,enabled=False):
    """One host generation, private read-only observation, never READY.

    New observer consumes the same NZ762 generation; if it was already used,
    actual mutex observation refuses. No retry or fallback after uncertainty.
    Only explicit scope and actual native comparison can reach handle opening.
    """
    if enabled is not True:return NativeFileIdentityObservation("OFF")
    if not isinstance(lifecycle,ReviewedFileIdentityLifecycle):
        return NativeFileIdentityObservation("HOLD_INDEPENDENT_FILE_SCOPE_LIFECYCLE_REQUIRED")
    if not _windows():return NativeFileIdentityObservation("HOLD_NATIVE_WINDOWS_REQUIRED")
    observer=owner_v2.NativeOwnerObserver(lifecycle,enabled=True)
    try:
        result=observer.observe()
        _need(result.windows_mutex_observed is True and result.operational_authority is False,
              "HOLD_NATIVE_MUTEX_OR_STOP")
        scope=_scope_current(lifecycle)
        _scope_plan(scope,observer._epoch)
        _observe_approved_scope(observer,lifecycle,scope)
        return NativeFileIdentityObservation("HOLD_FILE_IDS_OBSERVED_METADATA_AND_DACL_UNAVAILABLE",True)
    except (KeyboardInterrupt,SystemExit):raise
    except BaseException as exc:
        return NativeFileIdentityObservation(_safe_status(exc))
