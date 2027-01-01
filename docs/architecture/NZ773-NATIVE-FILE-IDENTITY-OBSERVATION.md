# NZ773 — private Windows file identity observation, no production authority

Base `76ed2bdc1a2bbae76505668ed00a8f92d6696689`, tree
`653bfc7ead2584f5a0ab8ac69faa5b9524963b6d`. Current target Linux; **Windows
NOT_RUN, ProjectSession and START HOLD**. Implements the narrow native handle
observation prerequisite after NZ762. No change to reviewed NZ762, startup,
profile guard, storage paths, native/engineering/artifact helpers or metadata
anchor. No concrete production lifecycle/scope owner is wired.

## Combined first observation only

`project_session_native_file_identity_v2.observe_selected_file_identity()` is
OFF by default and rejects a missing `ReviewedFileIdentityLifecycle` or
non-Windows **before any lifecycle callback or Win32 binding import**. It is
not a public route and accepts no user-supplied path, model or browser flag.
The future independently approved cooperating host must provide both the
existing NZ762 epoch and a stable separate `ApprovedFileScope` for that same
epoch. The scope's profile and workspace must be the *exact selected path
objects*; the only allowed file name is the exact `studio.sqlite` derived
from the selected workspace. The scope is permission to observe these exact
objects, not a proof of their identity or DACL. No fallback or profile
selection/discovery; no `session_paths()` call or native lock acquisition.

The new one-shot entry privately creates the actual NZ762 observer and performs
its **first** native mutex comparison before filesystem observation. It is a
combined entry, not a second attempt after a separate mutex observer already
consumed the generation. The same observer, same epoch and same separate
scope object are rechecked before and after each open, before each final
retained identity requery, after that loop and after closure, using the
existing observer's real registry/PID/STOP/closing and Win32 object
comparison, not a browser assertion or stale result. A refused
or uncertain attempt does not authorize another observation of that same
generation. Callbacks outside the storage/registry locks; no application
runtime/profile bootstrap. Results are fixed status only, no paths, handles,
file IDs or exception text. Even an actual future positive observation is
`HOLD_FILE_IDS_OBSERVED_METADATA_AND_DACL_UNAVAILABLE`, not READY.

## Win32 ABI and existing handle discipline

Primary Microsoft documentation used:

- [FILE_ID_INFO](https://learn.microsoft.com/windows/win32/api/winbase/ns-winbase-file_id_info)
  and [FILE_ID_128](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-file_id_128):
  fixed-width uint64 volume serial, opaque 16-byte identifier, 24-byte layout.
  This distinguishes open objects on the same machine, not a persistent
  identity after closure or a guarantee about a later SQLite handle.
- [GetFileInformationByHandleEx](https://learn.microsoft.com/en-us/windows/desktop/api/winbase/nf-winbase-getfileinformationbyhandleex)
  and [FILE_INFO_BY_HANDLE_CLASS](https://learn.microsoft.com/en-us/windows/win32/api/minwinbase/ne-minwinbase-file_info_by_handle_class):
  FileIdInfo=18, FileStandardInfo=1, FileAttributeTagInfo=9; use fixed
  ABI structs, not platform-dependent POSIX `wintypes` sizes.
- [FILE_STANDARD_INFO](https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_standard_info)
  and [FILE_ATTRIBUTE_TAG_INFO](https://learn.microsoft.com/windows/win32/api/winbase/ns-winbase-file_attribute_tag_info):
  uint32 link count, one-byte Boolean fields, directory/reparse/type checks.
- [CreateFileW](https://learn.microsoft.com/en-us/windows/desktop/api/fileapi/nf-fileapi-createfilew),
  [File access rights](https://learn.microsoft.com/en-us/windows/win32/fileio/file-access-rights-constants),
  [sharing nuance](https://learn.microsoft.com/en-us/windows-hardware/drivers/ifs/granting-oplocks):
  attribute-only opens do not participate in ordinary share conflicts.
  Use `FILE_READ_ATTRIBUTES | FILE_LIST_DIRECTORY/FILE_READ_DATA` (0x81),
  share read/write without delete (3), `OPEN_EXISTING`, `OPEN_REPARSE_POINT`
  and `BACKUP_SEMANTICS` only for directories. The additional read/list right
  is requested **only for share semantics in the separately approved scope**;
  there is no ReadFile, enumeration, SQLite connection, write, creation,
  DACL change, privilege adjustment or actual content consumption. Do not
  claim protection against arbitrary concurrent same-user/filesystem attacks.
- [QueryDosDeviceW](https://learn.microsoft.com/en-us/windows/win32/api/FileAPI/nf-fileapi-querydosdevicew),
  [GetDriveTypeW](https://learn.microsoft.com/windows/win32/api/fileapi/nf-fileapi-getdrivetypew),
  [GetFileType](https://learn.microsoft.com/en-us/windows/win32/api/FileAPI/nf-fileapi-getfiletype),
  [GetFinalPathNameByHandleW](https://learn.microsoft.com/windows/win32/api/fileapi/nf-fileapi-getfinalpathnamebyhandlew):
  query only the selected drive's current mapping first, reject substituted/
  remote/unknown/ambiguous targets except a strict local HarddiskVolume name,
  require fixed drive and disk type, compare normalized DOS path (exact
  spelling except drive case) and normalized NT volume target/exact suffix.
  DOS child case aliases are refused, not normalized away. Recheck mapping
  before each open, after observations and after closure. This is bounded
  point-in-time observation, not an adversarial mount-stability guarantee.

Implementation reuses the already reviewed `tools/restricted_demo/native.py`
Win32 binding helper (`api`, `open_dir`, `close`) only after approved actual
mutex owner/scope. Analogous existing canonical/reparse/final-path behavior
in `safe_artifacts._directory` and `engineering_execution.open_windows_artifact`
is retained, not imported as a runtime or broadened. Keep existing ancestor,
profile/workspace and one fixed database handle open together. Refuse non-disk,
reparse, directory/type mismatch, delete pending, unknown/all-zero ID and
DB hardlink count other than one. All opened objects must report the same
volume serial and distinct exact IDs (same profile/workspace only opens once).
Re-read each identity and final path on the same held handle. Close every
assigned temporary handle on exit; failed/unknown closure refuses observation.
No retained handles or IDs escape; no claim of signal/syscall atomicity.

## Actual Linux evidence and what remains

Only fixed ABI layout/constant tests and pure lexical scope/path checks plus
actual POSIX/missing-port/OFF refusal; no mock positive Win32 API result.
Combined existing NZ762 owner/NZ738 classifier regressions run separately
under Linux no-egress. Native Windows ABI execution, exact selected owner,
non-admin profile DACL, path/ancestry qualification under actual Windows,
SQLite's actual handle identity, anchored metadata/STOP/ledger and live
consent all remain separate HOLD conditions. A future protected metadata
reader must keep a separately qualified native handle scope alive throughout
its read rather than reusing these closed-handle observations. The actual
laptop prerequisite in NZ741 remains separately authorized and offline.
