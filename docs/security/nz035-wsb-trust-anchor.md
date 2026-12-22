# NZ-042 — Windows trusted root and namespace binding

**ROOT_DIAGNOSTIC_CANDIDATE / HOLD_WINDOWS / HOLD_REAL / NO_NATIVE_ADMISSION**. Exact parent `1adcf88a0a0c31aa5204d82755568db5fb6f27d6`, tree `0af790ea6daaf4f85bb4e7f7fd275c9c8b6912ef`. Prior NZ-041 14/14 Windows read-only ABI PASS is a reported baseline result, not qualification of this new delta. NZ-040/041 mandate used as scope. No new module needed. POSIX anchor, SQLite, controller, NZ-015 and independent NZ-038 transport remain unchanged.

## F01 — normalized path length

[GetFinalPathNameByHandleW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getfinalpathnamebyhandlew) reports a successful length not including terminating NUL, and insufficient buffer requires a larger count. The candidate now uses a fixed buffer of 16-bit code units initialized to a nonzero sentinel (independent of host wchar size). Require positive count strictly below capacity, NUL at exactly that count, no interior NUL, strict UTF-16LE decode and exact UTF-16 code-unit count on re-encoding. Supplementary Unicode uses two units. Reject truncation, missing/early terminator, malformed surrogate or reported code-point rather than code-unit count. Three focalized regression methods exercise these cases; prior mocked native dispatch was adapted to write actual UTF-16 units.

## Implemented root diagnostic

- `PinnedRoot.pin` accepts a caller-owned existing directory HANDLE and *independently specified* expected normalized volume GUID path, volume/file ID, owner SID and directory type. The original source must have been lawfully obtained by NtCreateFile without unsafe path resolution and retained during duplication; this is a prerequisite, not proven by a returned name. [DuplicateHandle](https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-duplicatehandle) duplicates into the current process with same access and no inheritance. Candidate owns the distinct duplicate, validates exact HANDLE twice using NZ-039 owner-only DACL, identity, type and no reparse/links/deletion checks. No path is opened by absolute-name verification followed by unbound open. Copy/serialization of owned handles is refused. Recheck root before/after relative and guard operations. Cleanup only owned handles; latch before cleanup, never retry uncertain close.
- `NativeRootPort.relative` accepts ONLY the fixed single-component leaf `.wsb-anchor-owner`, no slash, relative traversal, ADS, or arbitrary pathname/API flags. [NtCreateFile (user mode)](https://learn.microsoft.com/en-us/windows/win32/api/winternl/nf-winternl-ntcreatefile) documents RootDirectory-relative naming and FILE_OPEN/FILE_CREATE; [OBJECT_ATTRIBUTES](https://learn.microsoft.com/en-us/windows/win32/api/ntdef/ns-ntdef-_object_attributes) defines the handle field. The actual native subset implements **FILE_OPEN only**, non-directory, synchronous, FILE_OPEN_REPARSE_POINT, share zero, READ_CONTROL/READ_ATTRIBUTES/SYNCHRONIZE, no data write access, default Attributes=0. It accepts only status SUCCESS and IO_STATUS_BLOCK FILE_OPENED on a valid new handle; otherwise closes the returned owned handle if present and refuses. `inspect_existing_guard` independently checks expected child ID, volume, owner and exact child path under root; it closes child and root before returning metadata-only match. This does not read actual guard content or reactivate existing state.
- The mock-only `RootPort` creation path consumes one-shot intent in memory before I/O, passes the pinned directory HANDLE and FILE_CREATE request (not overwrite/open-if) with explicitly protected owner-only descriptor. Only FILE_CREATED accepted. New child ID necessarily comes from returned handle, then is pinned and checked exactly; root/child volume and expected owner/path/type must match. It appends a bounded initial record containing session/store UUID, head sequence and digest on that handle, flushes and reads back exact bytes. Subsequent diagnostic CAS appends a new record to the same pinned child after exact prefix/identity checks, no rename/overwrite; readback and root/child verification repeated. Failure, collision, stale head, reparse/redirect/identity mismatch, late missing evidence, flush/readback/cleanup uncertainty latch the diagnostic before cleanup. Fake append may have happened even on failure: no claim of rollback or durable namespace creation.
- ROOT_PINNED_ONLY, HANDLE_MATCH_ONLY and GUARD_READBACK_ONLY are diagnostics; `PinnedRoot.held` remains True even on a probative diagnostic. No positive reopen, no recovery parser, no OS-effect or operational admission. The unchanged product-facing `WindowsTrustAnchor` continues to deny every provision/reserve/verify/advance and cannot become live via this class.

## Why native creation and append remain HOLD_WINDOWS

The documented user-mode NtCreateFile page lists Attributes zero or OBJ_CASE_INSENSITIVE. While the general OBJECT_ATTRIBUTES page describes OBJ_DONT_REPARSE, the candidate does not assume that it establishes a guaranteed user-mode filesystem root-binding contract. FILE_OPEN_REPARSE_POINT avoids regular processing for the opened object; post-open exact HANDLE checks do not prove that the original root was securely acquired or that a concurrent malicious host could not redirect an operation. Native FILE_CREATE, append, flush and guard content readback are explicitly refused *before* dispatch: no ACL or namespace mutation. The mock path exercises the contract and exact HANDLE readback, not native capability.

[FlushFileBuffers](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-flushfilebuffers) describes flushing a file handle. Even with one append-only preopened object, initial exclusive guard creation and durable trusted-root namespace publication after crash are unproven here. A successful flush cannot be equated to proof of persistent directory namespace or coordinated rollback resistance. D1 trusted functional host diagnostic: owned root/child identity positions, relative request parameters, refusal of observed redirection and append-only fake CAS verified; actual NtCreateFile ABI, root acquisition, ACL/security semantics, durable namespace, OS effect fencing and physical deadline remain **NOT_RUN/HOLD_WINDOWS**. Separate operator-authorized lab qualification required; no physical guarantee or universal API impossibility claim.

D2/D3 host/control-plane loss, coordinated rollback, operator authorization and actual termination remain UNCERTAIN/HOLD manual reconciliation; no automatic retry/rearm/reopen. No hardware root, native admission, Windows storage activation or product integration.

## Actual single focalized cloud campaign

Reviewed changed sources before execution; staged exactly the two changed Python files and four pinned unchanged import modules in a fresh cloud temporary directory. Python 3.13.5 `-I -S -B` with cleared environment/private TMPDIR; unittest discovery of only test_wsb_trust_anchor_windows.py. **50 PASS, 0 failures/errors/skips, exit 0** (24 previous mock oracles retained, 26 new). Mock native calls and fake pinned namespace only; no actual Win32 or real data. Six SHA-256 values match before and after. Exact captured output:

```text
PRE-RUN HASHES
6c56b73e122da9eba18b1ab91c1896a7f86bbb43c1f9df0702ac73a6ad85354a  tools/wsb_trust_anchor_windows.py
82df92406ce242e38c0f335c329bf44db63a302910792bd638f07723a625c9a7  tests/test_wsb_trust_anchor_windows.py
549309874051e3c3d2aeea531340f97359aae469b53c3e25b1afbbb95c34cc41  tools/wsb_trust_anchor.py
4262e078ed6e9e393f19ccf091cb38f83e50599244b19f01fcb01a5e5fdc16f0  tools/wsb_host_authority.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
Python 3.13.5
test_guard_child_wrong_type_reparse_or_path_rejected (test_wsb_trust_anchor_windows.RootTests.test_guard_child_wrong_type_reparse_or_path_rejected) ... ok
test_guard_collision_never_overwrite (test_wsb_trust_anchor_windows.RootTests.test_guard_collision_never_overwrite) ... ok
test_guard_create_exclusive_fake_append_exact_handle (test_wsb_trust_anchor_windows.RootTests.test_guard_create_exclusive_fake_append_exact_handle) ... ok
test_guard_external_prefix_change_latches_no_new_append (test_wsb_trust_anchor_windows.RootTests.test_guard_external_prefix_change_latches_no_new_append) ... ok
test_guard_flush_failure_no_diagnostic (test_wsb_trust_anchor_windows.RootTests.test_guard_flush_failure_no_diagnostic) ... ok
test_guard_invalidation_before_cleanup_latches (test_wsb_trust_anchor_windows.RootTests.test_guard_invalidation_before_cleanup_latches) ... ok
test_guard_readback_failure_no_diagnostic (test_wsb_trust_anchor_windows.RootTests.test_guard_readback_failure_no_diagnostic) ... ok
test_guard_reopened_port_never_reuses_existing_object (test_wsb_trust_anchor_windows.RootTests.test_guard_reopened_port_never_reuses_existing_object) ... ok
test_guard_retry_never_creates_twice (test_wsb_trust_anchor_windows.RootTests.test_guard_retry_never_creates_twice) ... ok
test_guard_root_changes_before_create_no_effect (test_wsb_trust_anchor_windows.RootTests.test_guard_root_changes_before_create_no_effect) ... ok
test_guard_stale_head_cas_latches (test_wsb_trust_anchor_windows.RootTests.test_guard_stale_head_cas_latches) ... ok
test_relative_open_cleanup_failure_refuses_diagnostic (test_wsb_trust_anchor_windows.RootTests.test_relative_open_cleanup_failure_refuses_diagnostic) ... ok
test_relative_open_existing_only_metadata_then_hold (test_wsb_trust_anchor_windows.RootTests.test_relative_open_existing_only_metadata_then_hold) ... ok
test_relative_open_requires_independent_child_identity (test_wsb_trust_anchor_windows.RootTests.test_relative_open_requires_independent_child_identity) ... ok
test_root_change_during_fake_create_no_append (test_wsb_trust_anchor_windows.RootTests.test_root_change_during_fake_create_no_append) ... ok
test_root_identity_and_owned_duplicate (test_wsb_trust_anchor_windows.RootTests.test_root_identity_and_owned_duplicate) ... ok
test_root_reparse_or_owner_refused (test_wsb_trust_anchor_windows.RootTests.test_root_reparse_or_owner_refused) ... ok
test_root_wrong_expected_id_releases_duplicate (test_wsb_trust_anchor_windows.RootTests.test_root_wrong_expected_id_releases_duplicate) ... ok
test_unrelated_child_path_denied_before_open (test_wsb_trust_anchor_windows.RootTests.test_unrelated_child_path_denied_before_open) ... ok
test_broad_sid_not_expected_identity (test_wsb_trust_anchor_windows.WindowsTests.test_broad_sid_not_expected_identity) ... ok
test_delete_pending (test_wsb_trust_anchor_windows.WindowsTests.test_delete_pending) ... ok
test_descriptor_bounds_and_alignment (test_wsb_trust_anchor_windows.WindowsTests.test_descriptor_bounds_and_alignment) ... ok
test_directory_handle_type (test_wsb_trust_anchor_windows.WindowsTests.test_directory_handle_type) ... ok
test_exact_handle_metadata_is_diagnostic_only (test_wsb_trust_anchor_windows.WindowsTests.test_exact_handle_metadata_is_diagnostic_only) ... ok
test_f01_reject_missing_terminator_early_nul_and_truncation (test_wsb_trust_anchor_windows.WindowsTests.test_f01_reject_missing_terminator_early_nul_and_truncation) ... ok
test_f01_reject_reported_codepoint_count (test_wsb_trust_anchor_windows.WindowsTests.test_f01_reject_reported_codepoint_count) ... ok
test_f01_supplementary_unicode_utf16_units (test_wsb_trust_anchor_windows.WindowsTests.test_f01_supplementary_unicode_utf16_units) ... ok
test_hardlink (test_wsb_trust_anchor_windows.WindowsTests.test_hardlink) ... ok
test_invalid_handle_never_queried (test_wsb_trust_anchor_windows.WindowsTests.test_invalid_handle_never_queried) ... ok
test_metadata_change_between_reads (test_wsb_trust_anchor_windows.WindowsTests.test_metadata_change_between_reads) ... ok
test_mock_security_descriptor_handle_and_cleanup (test_wsb_trust_anchor_windows.WindowsTests.test_mock_security_descriptor_handle_and_cleanup) ... ok
test_native_binding_dispatch_mock_uses_same_handle (test_wsb_trust_anchor_windows.WindowsTests.test_native_binding_dispatch_mock_uses_same_handle) ... ok
test_native_duplicate_mock_non_inheritable (test_wsb_trust_anchor_windows.WindowsTests.test_native_duplicate_mock_non_inheritable) ... ok
test_native_root_mutating_and_arbitrary_relative_requests_never_dispatch (test_wsb_trust_anchor_windows.WindowsTests.test_native_root_mutating_and_arbitrary_relative_requests_never_dispatch) ... ok
test_native_root_relative_mock_uses_fixed_leaf_and_owned_root (test_wsb_trust_anchor_windows.WindowsTests.test_native_root_relative_mock_uses_fixed_leaf_and_owned_root) ... ok
test_native_root_relative_wrong_information_cleanup (test_wsb_trust_anchor_windows.WindowsTests.test_native_root_relative_wrong_information_cleanup) ... ok
test_non_disk_handle (test_wsb_trust_anchor_windows.WindowsTests.test_non_disk_handle) ... ok
test_noncanonical_names_refused_even_when_equal (test_wsb_trust_anchor_windows.WindowsTests.test_noncanonical_names_refused_even_when_equal) ... ok
test_null_or_absent_dacl (test_wsb_trust_anchor_windows.WindowsTests.test_null_or_absent_dacl) ... ok
test_other_sid_ace (test_wsb_trust_anchor_windows.WindowsTests.test_other_sid_ace) ... ok
test_owner_sid_mismatch (test_wsb_trust_anchor_windows.WindowsTests.test_owner_sid_mismatch) ... ok
test_path_redirection (test_wsb_trust_anchor_windows.WindowsTests.test_path_redirection) ... ok
test_query_failure_on_second_read (test_wsb_trust_anchor_windows.WindowsTests.test_query_failure_on_second_read) ... ok
test_reparse_tag_or_attribute (test_wsb_trust_anchor_windows.WindowsTests.test_reparse_tag_or_attribute) ... ok
test_unprotected_or_defaulted_dacl (test_wsb_trust_anchor_windows.WindowsTests.test_unprotected_or_defaulted_dacl) ... ok
test_unsupported_ace_flags_type_or_mask (test_wsb_trust_anchor_windows.WindowsTests.test_unsupported_ace_flags_type_or_mask) ... ok
test_unsupported_offline_attribute (test_wsb_trust_anchor_windows.WindowsTests.test_unsupported_offline_attribute) ... ok
test_volume_and_id_mismatch (test_wsb_trust_anchor_windows.WindowsTests.test_volume_and_id_mismatch) ... ok
test_windows_route_always_hold_without_touching_path (test_wsb_trust_anchor_windows.WindowsTests.test_windows_route_always_hold_without_touching_path) ... ok
test_zero_file_id (test_wsb_trust_anchor_windows.WindowsTests.test_zero_file_id) ... ok

----------------------------------------------------------------------
Ran 50 tests in 0.027s

OK
POST-RUN HASHES
6c56b73e122da9eba18b1ab91c1896a7f86bbb43c1f9df0702ac73a6ad85354a  tools/wsb_trust_anchor_windows.py
82df92406ce242e38c0f335c329bf44db63a302910792bd638f07723a625c9a7  tests/test_wsb_trust_anchor_windows.py
549309874051e3c3d2aeea531340f97359aae469b53c3e25b1afbbb95c34cc41  tools/wsb_trust_anchor.py
4262e078ed6e9e393f19ccf091cb38f83e50599244b19f01fcb01a5e5fdc16f0  tools/wsb_host_authority.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
SUITE_RETURN=0
```

No POSIX/SQLite/controller/NZ-015 historical suite rerun, no native product processes, guest/WSB/M130/CI/provider/credentials/installation/permission changes. **HOLD_WINDOWS / NO_NATIVE_ADMISSION**.

---

# Historical NZ-039 and NZ-035 reports (unchanged evidence)

The historical description of no relative-open binding is superseded by the read-only diagnostic subset above; their actual evidence, tests and HOLD status remain historical.

# NZ-039 — Windows D1 inspection subset + NZ-037 F01/F02

**POSIX_F01_F02_CANDIDATE / HOLD_WINDOWS / HOLD_REAL / NO_NATIVE_ADMISSION**. Exact parent `eaf63d7639ba6b130f3816347a87305094b2d661`, tree `547f0b020fb8f8111430422dc2cd1b0b6cda9b9e`. Authority SQLite, controller and NZ-015 unchanged. NZ-038 transport is independent and not implemented here.

## F01/F02 correction

- F01: POSIX lstat precheck remains, but exact opened descriptor now independently verifies private regular type, owner, mode and single link; the identity tuple includes mode, uid, gid and link count along with device, inode, size and timestamps. Check descriptor again after sync/read and latest pathname identity. A substituted descriptor with identical recorded timestamp/inode but different owner, type, mode, group or link count is refused.
- F02: existing HOLD marker no longer qualifies on directory sync alone. It is opened without following links where supported, verified, fsynced on the exact descriptor, checked again and read back; then directory sync and a new exact readback with matching identity/content. A marker sync failure or replacement leaves irreversible HOLD and hold_persisted=false. All 38 existing POSIX tests are preserved; five focused regression cases added.

## Windows adapter: safe subset, blocked mutation

LocalTrustAnchor dispatches Windows provision/reopen to WindowsTrustAnchor, whose reserve/verify/advance are unconditionally false; invalidation remains held. No path is touched, no credential/ACL/token privileges are requested, no guard is created, and hold_persisted is always false. A root or an existing file cannot establish authority. This is intentionally a *non-admitting* backend until the Windows-specific critical storage properties can be established; it is not operational Windows D1 support.

The optional read-only Win32HandleReader accepts a caller-owned already-open HANDLE with appropriate read access. It does not open/close/duplicate or upgrade the caller handle. Native calls are lazily bound only on Windows; cloud tests use synthetic facts and native call mocks, never actual Win32. The diagnostic inspect_handle reads the same HANDLE twice and rejects any mismatch, failure or invalid handle:

- [GetFileInformationByHandleEx](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-getfileinformationbyhandleex) with FileIdInfo, FileStandardInfo and FileAttributeTagInfo reads volume serial, 128-bit file identity, directory flag, delete-pending, link count, attributes and reparse tag. Require expected volume/file ID, disk type, expected directory/file type, one link, no pending deletion, no reparse tag/attribute and only the narrow supported attribute set.
- [GetFinalPathNameByHandleW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getfinalpathnamebyhandlew) obtains a normalized volume-GUID path. Exact expected canonical local name required; reject UNC/device aliases, streams, relative components and observed redirects. This checks the observed final object, **not** absence of redirection in every ancestor during an earlier pathname open.
- [GetSecurityInfo](https://learn.microsoft.com/en-us/windows/win32/api/aclapi/nf-aclapi-getsecurityinfo) requests owner and DACL from that same handle. [IsValidSecurityDescriptor](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-isvalidsecuritydescriptor), [GetSecurityDescriptorLength](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-getsecuritydescriptorlength) and control flags support bounded copying of the self-relative descriptor, allocated result released with LocalFree. The strict parser follows the [self-relative descriptor layout](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-dtyp/7d4dac05-9cef-4563-a058-f108abecce1d) and [ACCESS_ALLOWED_ACE](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-access_allowed_ace) layout. It requires the exact expected binary owner SID in a conventional local/domain-account-shaped subset, explicit protected non-null DACL, one simple owner-only full-access ACE, no inherited/extra/unknown ACE or unsupported controls. Malformed bounds/offsets and broad principal shapes are refused. This neither authenticates the expected SID as the operator nor evaluates general Windows ACL policy.
- Result HANDLE_MATCH_ONLY is diagnostic, never positive anchor authority. It does not bind or guarantee the lifetime of a caller-owned handle; a future adapter must own/pin it and establish safe reference/ancestry and authorization before any effect.

### Why writes remain HOLD_WINDOWS

[CreateFileW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew) documents exclusive CREATE_NEW and security attributes; OPEN_REPARSE_POINT avoids normal processing at the opened component, not a proof of an entire safe ancestor chain. [FlushFileBuffers](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-flushfilebuffers) describes file-buffer flushing, and [MoveFileExW](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw) documents write-through behavior. Those APIs do not, on the evidence available for this candidate, establish the exact trusted-root traversal, durable exclusive guard and crash-atomic namespace replacement contract needed here. A file flush or write-through flag cannot be promoted to proof of independently durable directory publication. This is a conservative limitation of the candidate, not a claim that no Windows implementation could meet the requirement.

Consequently no native creation, ACL mutation, flush/rename/publication, or external effect is wired. There is no positive Windows persistence path to accidentally qualify. Separate authorized lab work must establish exact-HANDLE security provenance, trusted ancestor binding, exclusive guard creation and durable namespace/flush/publication on the specific Windows filesystem before activation. Restart remains HOLD, distinct new operator authorization required. Real Windows ACL, Win32 ABI/runtime and storage validity NOT_RUN.

Coordinated rollback/compromised host, operator authentication, atomic OS-effect fencing, physical deadline/termination accounting remain HOLD_REAL. D2/D3 UNCERTAIN/HOLD manual, no automatic retry/rearm. No user data, ACL changes, registers, credentials, installation or escalation.

## Actual single focalized cloud campaign

Reviewed source before execution. Staged exactly the two affected implementation modules, two test suites, and three unchanged pinned dependency modules in a fresh cloud temporary directory. Python 3.13.5 `-I -S -B` with cleared environment, private TMPDIR, SQLite 3.46.1. One combined unittest campaign only: **67 PASS (43 POSIX/temp SQLite and 24 Windows synthetic/mock), 0 failures/errors/skips, exit 0**. 38 baseline tests remain, plus five F01/F02 and 24 new Windows tests. All seven Python SHA-256 values match before and after. Exact captured output:

```text
PRE-RUN HASHES
549309874051e3c3d2aeea531340f97359aae469b53c3e25b1afbbb95c34cc41  tools/wsb_trust_anchor.py
4f5cb5a14dbe08a73450e601e7d18b68458a96f836c2973aeb9baab75338c3c2  tools/wsb_trust_anchor_windows.py
2c709e29673590dae3669f7cfcb22288021018d27ef053f471c4bcfbfebb081b  tests/test_wsb_trust_anchor.py
d33583d7c3fbb8ee016aa08ae277f95f83c4e06d6294882f7722e4b9fea69187  tests/test_wsb_trust_anchor_windows.py
4262e078ed6e9e393f19ccf091cb38f83e50599244b19f01fcb01a5e5fdc16f0  tools/wsb_host_authority.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
Python 3.13.5
SQLite 3.46.1
test_cas_advances_exact_head_and_persists (test_wsb_trust_anchor.AnchorTests.test_cas_advances_exact_head_and_persists) ... ok
test_constructor_not_authority (test_wsb_trust_anchor.AnchorTests.test_constructor_not_authority) ... ok
test_corrupt_state_denies (test_wsb_trust_anchor.AnchorTests.test_corrupt_state_denies) ... ok
test_directory_sync_fault_after_replace_cannot_return_pass (test_wsb_trust_anchor.AnchorTests.test_directory_sync_fault_after_replace_cannot_return_pass) ... ok
test_duplicate_provision_existing_path_refused_without_overwrite (test_wsb_trust_anchor.AnchorTests.test_duplicate_provision_existing_path_refused_without_overwrite) ... ok
test_equal_bytes_replacement_detected (test_wsb_trust_anchor.AnchorTests.test_equal_bytes_replacement_detected) ... ok
test_existing_sqlite_port_integration (test_wsb_trust_anchor.AnchorTests.test_existing_sqlite_port_integration) ... ok
test_explicit_provision_and_session_identity (test_wsb_trust_anchor.AnchorTests.test_explicit_provision_and_session_identity) ... ok
test_externally_created_hold_revokes_live (test_wsb_trust_anchor.AnchorTests.test_externally_created_hold_revokes_live) ... ok
test_f01_descriptor_rechecked_after_read (test_wsb_trust_anchor.AnchorTests.test_f01_descriptor_rechecked_after_read) ... ok
test_f01_descriptor_rejects_changed_type_owner_mode_links (test_wsb_trust_anchor.AnchorTests.test_f01_descriptor_rejects_changed_type_owner_mode_links) ... ok
test_f02_existing_hold_marker_descriptor_synced (test_wsb_trust_anchor.AnchorTests.test_f02_existing_hold_marker_descriptor_synced) ... ok
test_f02_existing_marker_replacement_during_sync_denied (test_wsb_trust_anchor.AnchorTests.test_f02_existing_marker_replacement_during_sync_denied) ... ok
test_f02_existing_marker_sync_fault_never_persisted (test_wsb_trust_anchor.AnchorTests.test_f02_existing_marker_sync_fault_never_persisted) ... ok
test_invalid_store_refuses (test_wsb_trust_anchor.AnchorTests.test_invalid_store_refuses) ... ok
test_invalidate_is_global_permanent (test_wsb_trust_anchor.AnchorTests.test_invalidate_is_global_permanent) ... ok
test_live_object_copy_pickle_refused (test_wsb_trust_anchor.AnchorTests.test_live_object_copy_pickle_refused) ... ok
test_lost_global_guard_latches_and_root_cannot_be_reprovisioned (test_wsb_trust_anchor.AnchorTests.test_lost_global_guard_latches_and_root_cannot_be_reprovisioned) ... ok
test_malformed_digest_denies (test_wsb_trust_anchor.AnchorTests.test_malformed_digest_denies) ... ok
test_missing_directory_not_recreated (test_wsb_trust_anchor.AnchorTests.test_missing_directory_not_recreated) ... ok
test_missing_state_denies (test_wsb_trust_anchor.AnchorTests.test_missing_state_denies) ... ok
test_observable_rollback_denies_even_if_caller_uses_old_head (test_wsb_trust_anchor.AnchorTests.test_observable_rollback_denies_even_if_caller_uses_old_head) ... ok
test_post_replace_readback_corruption_refuses (test_wsb_trust_anchor.AnchorTests.test_post_replace_readback_corruption_refuses) ... ok
test_removed_hold_does_not_restore_live_authority (test_wsb_trust_anchor.AnchorTests.test_removed_hold_does_not_restore_live_authority) ... ok
test_repeated_digest_denies (test_wsb_trust_anchor.AnchorTests.test_repeated_digest_denies) ... ok
test_reserve_nonzero_sequence_refuses (test_wsb_trust_anchor.AnchorTests.test_reserve_nonzero_sequence_refuses) ... ok
test_reserve_other_store_latches_global (test_wsb_trust_anchor.AnchorTests.test_reserve_other_store_latches_global) ... ok
test_reserve_twice_latches (test_wsb_trust_anchor.AnchorTests.test_reserve_twice_latches) ... ok
test_restart_after_reserve_only_hold (test_wsb_trust_anchor.AnchorTests.test_restart_after_reserve_only_hold) ... ok
test_restart_from_pristine_state_never_ready (test_wsb_trust_anchor.AnchorTests.test_restart_from_pristine_state_never_ready) ... ok
test_second_provision_at_sibling_path_refused_in_registered_root (test_wsb_trust_anchor.AnchorTests.test_second_provision_at_sibling_path_refused_in_registered_root) ... ok
test_sequence_skip_denies (test_wsb_trust_anchor.AnchorTests.test_sequence_skip_denies) ... ok
test_sqlite_reopen_latches_local_anchor (test_wsb_trust_anchor.AnchorTests.test_sqlite_reopen_latches_local_anchor) ... ok
test_staged_crash_marker_refuses (test_wsb_trust_anchor.AnchorTests.test_staged_crash_marker_refuses) ... ok
test_stale_cas_denies (test_wsb_trust_anchor.AnchorTests.test_stale_cas_denies) ... ok
test_stale_verify_permanently_denies (test_wsb_trust_anchor.AnchorTests.test_stale_verify_permanently_denies) ... ok
test_state_directory_copy_cannot_activate (test_wsb_trust_anchor.AnchorTests.test_state_directory_copy_cannot_activate) ... ok
test_synthetic_concurrent_cas_one_success_then_hold (test_wsb_trust_anchor.AnchorTests.test_synthetic_concurrent_cas_one_success_then_hold) ... ok
test_synthetic_concurrent_reservations_one_success_then_hold (test_wsb_trust_anchor.AnchorTests.test_synthetic_concurrent_reservations_one_success_then_hold) ... ok
test_two_explicit_provisioners_same_root_at_most_one (test_wsb_trust_anchor.AnchorTests.test_two_explicit_provisioners_same_root_at_most_one) ... ok
test_verify_before_reserve_refuses (test_wsb_trust_anchor.AnchorTests.test_verify_before_reserve_refuses) ... ok
test_write_fault_latches_and_preserves_no_positive_return (test_wsb_trust_anchor.AnchorTests.test_write_fault_latches_and_preserves_no_positive_return) ... ok
test_wrong_store_verification_denies (test_wsb_trust_anchor.AnchorTests.test_wrong_store_verification_denies) ... ok
test_broad_sid_not_expected_identity (test_wsb_trust_anchor_windows.WindowsTests.test_broad_sid_not_expected_identity) ... ok
test_delete_pending (test_wsb_trust_anchor_windows.WindowsTests.test_delete_pending) ... ok
test_descriptor_bounds_and_alignment (test_wsb_trust_anchor_windows.WindowsTests.test_descriptor_bounds_and_alignment) ... ok
test_directory_handle_type (test_wsb_trust_anchor_windows.WindowsTests.test_directory_handle_type) ... ok
test_exact_handle_metadata_is_diagnostic_only (test_wsb_trust_anchor_windows.WindowsTests.test_exact_handle_metadata_is_diagnostic_only) ... ok
test_hardlink (test_wsb_trust_anchor_windows.WindowsTests.test_hardlink) ... ok
test_invalid_handle_never_queried (test_wsb_trust_anchor_windows.WindowsTests.test_invalid_handle_never_queried) ... ok
test_metadata_change_between_reads (test_wsb_trust_anchor_windows.WindowsTests.test_metadata_change_between_reads) ... ok
test_mock_security_descriptor_handle_and_cleanup (test_wsb_trust_anchor_windows.WindowsTests.test_mock_security_descriptor_handle_and_cleanup) ... ok
test_native_binding_dispatch_mock_uses_same_handle (test_wsb_trust_anchor_windows.WindowsTests.test_native_binding_dispatch_mock_uses_same_handle) ... ok
test_non_disk_handle (test_wsb_trust_anchor_windows.WindowsTests.test_non_disk_handle) ... ok
test_noncanonical_names_refused_even_when_equal (test_wsb_trust_anchor_windows.WindowsTests.test_noncanonical_names_refused_even_when_equal) ... ok
test_null_or_absent_dacl (test_wsb_trust_anchor_windows.WindowsTests.test_null_or_absent_dacl) ... ok
test_other_sid_ace (test_wsb_trust_anchor_windows.WindowsTests.test_other_sid_ace) ... ok
test_owner_sid_mismatch (test_wsb_trust_anchor_windows.WindowsTests.test_owner_sid_mismatch) ... ok
test_path_redirection (test_wsb_trust_anchor_windows.WindowsTests.test_path_redirection) ... ok
test_query_failure_on_second_read (test_wsb_trust_anchor_windows.WindowsTests.test_query_failure_on_second_read) ... ok
test_reparse_tag_or_attribute (test_wsb_trust_anchor_windows.WindowsTests.test_reparse_tag_or_attribute) ... ok
test_unprotected_or_defaulted_dacl (test_wsb_trust_anchor_windows.WindowsTests.test_unprotected_or_defaulted_dacl) ... ok
test_unsupported_ace_flags_type_or_mask (test_wsb_trust_anchor_windows.WindowsTests.test_unsupported_ace_flags_type_or_mask) ... ok
test_unsupported_offline_attribute (test_wsb_trust_anchor_windows.WindowsTests.test_unsupported_offline_attribute) ... ok
test_volume_and_id_mismatch (test_wsb_trust_anchor_windows.WindowsTests.test_volume_and_id_mismatch) ... ok
test_windows_route_always_hold_without_touching_path (test_wsb_trust_anchor_windows.WindowsTests.test_windows_route_always_hold_without_touching_path) ... ok
test_zero_file_id (test_wsb_trust_anchor_windows.WindowsTests.test_zero_file_id) ... ok

----------------------------------------------------------------------
Ran 67 tests in 0.078s

OK
POST-RUN HASHES
549309874051e3c3d2aeea531340f97359aae469b53c3e25b1afbbb95c34cc41  tools/wsb_trust_anchor.py
4f5cb5a14dbe08a73450e601e7d18b68458a96f836c2973aeb9baab75338c3c2  tools/wsb_trust_anchor_windows.py
2c709e29673590dae3669f7cfcb22288021018d27ef053f471c4bcfbfebb081b  tests/test_wsb_trust_anchor.py
d33583d7c3fbb8ee016aa08ae277f95f83c4e06d6294882f7722e4b9fea69187  tests/test_wsb_trust_anchor_windows.py
4262e078ed6e9e393f19ccf091cb38f83e50599244b19f01fcb01a5e5fdc16f0  tools/wsb_host_authority.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
SUITE_RETURN=0
```

No actual Win32, WSB, guest, native product processes, VM, fixture, simulator, network test, CI, provider, M130, NEXUS, main or permissions modified. Native Windows qualification **NOT_RUN**. Positive Windows admission **HOLD_WINDOWS**.

---

# Historical NZ-035 report (unchanged evidence, superseded F01/F02 details)

# NZ-035 — Host-owned local TrustAnchor candidate

**LOCAL_D1_CANDIDATE / HOLD_REAL / HOLD_EXTERNAL_BOUNDARY / NO_NATIVE_ADMISSION**. Exact base `be5ce93a3e51251542e6906e91c0cc43ee580267`, tree `ead49c898153a015a8239fa69cb83cd405fb2e0f`. Implements the structural `TrustAnchor` protocol (reserve, verify, advance, invalidate) without modifying the SQLite authority, controller, or NZ-015. No transport or runtime connection.

## Small local model

A trusted operator application would have to provide a designated, existing, pristine private parent directory and explicitly invoke provision on one new child path. The POSIX candidate checks parent/child ownership and restrictive mode; does not change permissions of existing files. The parent-wide exclusive `.wsb-anchor-owner` guard is created and synced first, binding a random session UUID. Any existing entry in that parent prevents fresh provisioning, and a competing provisioner cannot create a second guard. The child directory and initial state are created exclusively, never overwritten nor loaded as live authority. A failure may leave partial files or the guard; no cleanup, restart, backup restore, reset or automatic retry.

Global scope means the **one operator-registered private parent root**, not arbitrary paths chosen by a caller or an authenticated machine-wide registry. A different pristine root could be provisioned by a trusted caller only after distinct operator authorization/reconciliation; the local API cannot authenticate that authorization or prove that an attacker did not choose another root. Hence HOLD_REAL and no integration into admission of actual work.

The live witness consists of session UUID, process identity, exact store UUID/head, expected bytes and file identities in memory; no local file alone creates a launch authority. Python copy, deepcopy and serialization of the live object are refused. PID checks deny inherited use across process identity change (not a general process-bound cryptographic capability). The live object serializes operations using RLock. No host process or network operation is launched.

- reserve: one valid canonical store UUID, sequence zero, exact lowercase SHA-256 shape. Second or wrong reservation latches HOLD. verify: exact head+store, live object and expected private directory, guard, state bytes/identities and absence of HOLD/abandoned staging. Stale revision, identity, rollback, corruption, replacement or missing state latches HOLD.
- advance: verify prior exact head, next sequence with distinct digest, atomically publish same-directory staged state via replace, fsync file and directory, exact post-write readback, verify again. The lock makes CAS linearizable for trusted callers on the one live object. The parent guard excludes additional provisioners in that root. SQLite still has separate transactional ordering (anchor first); if SQLite subsequently fails, its existing logic denies on head mismatch.
- invalidate is global even if the supplied store is wrong; sets the irreversible in-memory latch first, attempts exclusive HOLD marker creation and synced readback separately from SQLite. An existing marker, including corrupted/untrusted content, denies live operations. hold_persisted reports observed successful marker write/sync/readback, not a physical power-loss guarantee. On I/O failure, it remains false and the session remains held. No successful operation is returned after an observed persistence failure. Removing the marker does not restore in-memory authority; reopened objects are always HOLD.
- reopen: no reader recovers a live session from the disk. If an existing private root/child is trustworthy enough to access, attempt durable HOLD marker, without reconstructing the previous head or store. Missing/untrusted directory is not recreated. Existing live handle sees a marker at subsequent verification. Manual reconciliation and new distinct operator authorization are required outside this API.

## Trust boundaries and remaining HOLD_REAL

D1 functional trusted host: local guard and live high-water witness detect **observable** rollback, stale head, copied/replaced files, loss of guard, revocation, untrusted storage/error. An adversary with control of host memory, parent/path selection or coordinated rollback/deletion of the entire registered root can defeat this local model. Exact bytes/metadata/hash values are not authenticated, and the two local persistence surfaces are not independent physical trust roots. Do not equate exclusive creation, filesystem replacement, process identity or RLock with global OS-effect fencing. A real Windows host ACL, durable flush semantics and actual power-loss/rollback are not qualified; the current POSIX ownership and directory-fsync requirements intentionally refuse unsupported platforms rather than relaxing checks. Blocking fsync is not physically bounded.

D2/D3: host/control-plane unavailability or compromised trust remains UNCERTAIN/HOLD; no termination claim, no new mission/relaunch. No local recovery can prove positive termination. An authenticated independent anchor (or an operator-approved trustworthy equivalent), actual atomic OS fencing and independent deadline/termination accounting remain unimplemented/unqualified. This component is a safe local subset, **not permission to execute WSB/native work**.

## Actual single focalized cloud campaign

Reviewed source before execution. Staged exactly the two new Python sources plus three unchanged pinned dependency modules in a fresh cloud temporary directory. Standard library only, private temporary filesystem/SQLite DBs, synthetic thread interleavings and I/O fault injection. Existing SQLite integration verified claim/ARMED/one slot reservation/revocation/reopen only; no OS effect. Python 3.13.5 `-I -S -B` with cleared environment and private TMPDIR, SQLite 3.46.1. Unittest discovery restricted to test_wsb_trust_anchor.py. **38 PASS, 0 failures/errors/skips, exit 0**. Pre/post SHA-256 equal. No historical suite rerun. Exact captured output:

```text
PRE-RUN HASHES
c42a6a5279548be3a6b67636629e8d0e5460b74affab522d447e76bec03808e8  tools/wsb_trust_anchor.py
6165b3fed04daad5c7486e3d354a3e82e3e272bd81a07169d6485d6620f18f7a  tests/test_wsb_trust_anchor.py
4262e078ed6e9e393f19ccf091cb38f83e50599244b19f01fcb01a5e5fdc16f0  tools/wsb_host_authority.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
Python 3.13.5
SQLite 3.46.1
test_cas_advances_exact_head_and_persists (test_wsb_trust_anchor.AnchorTests.test_cas_advances_exact_head_and_persists) ... ok
test_constructor_not_authority (test_wsb_trust_anchor.AnchorTests.test_constructor_not_authority) ... ok
test_corrupt_state_denies (test_wsb_trust_anchor.AnchorTests.test_corrupt_state_denies) ... ok
test_directory_sync_fault_after_replace_cannot_return_pass (test_wsb_trust_anchor.AnchorTests.test_directory_sync_fault_after_replace_cannot_return_pass) ... ok
test_duplicate_provision_existing_path_refused_without_overwrite (test_wsb_trust_anchor.AnchorTests.test_duplicate_provision_existing_path_refused_without_overwrite) ... ok
test_equal_bytes_replacement_detected (test_wsb_trust_anchor.AnchorTests.test_equal_bytes_replacement_detected) ... ok
test_existing_sqlite_port_integration (test_wsb_trust_anchor.AnchorTests.test_existing_sqlite_port_integration) ... ok
test_explicit_provision_and_session_identity (test_wsb_trust_anchor.AnchorTests.test_explicit_provision_and_session_identity) ... ok
test_externally_created_hold_revokes_live (test_wsb_trust_anchor.AnchorTests.test_externally_created_hold_revokes_live) ... ok
test_invalid_store_refuses (test_wsb_trust_anchor.AnchorTests.test_invalid_store_refuses) ... ok
test_invalidate_is_global_permanent (test_wsb_trust_anchor.AnchorTests.test_invalidate_is_global_permanent) ... ok
test_live_object_copy_pickle_refused (test_wsb_trust_anchor.AnchorTests.test_live_object_copy_pickle_refused) ... ok
test_lost_global_guard_latches_and_root_cannot_be_reprovisioned (test_wsb_trust_anchor.AnchorTests.test_lost_global_guard_latches_and_root_cannot_be_reprovisioned) ... ok
test_malformed_digest_denies (test_wsb_trust_anchor.AnchorTests.test_malformed_digest_denies) ... ok
test_missing_directory_not_recreated (test_wsb_trust_anchor.AnchorTests.test_missing_directory_not_recreated) ... ok
test_missing_state_denies (test_wsb_trust_anchor.AnchorTests.test_missing_state_denies) ... ok
test_observable_rollback_denies_even_if_caller_uses_old_head (test_wsb_trust_anchor.AnchorTests.test_observable_rollback_denies_even_if_caller_uses_old_head) ... ok
test_post_replace_readback_corruption_refuses (test_wsb_trust_anchor.AnchorTests.test_post_replace_readback_corruption_refuses) ... ok
test_removed_hold_does_not_restore_live_authority (test_wsb_trust_anchor.AnchorTests.test_removed_hold_does_not_restore_live_authority) ... ok
test_repeated_digest_denies (test_wsb_trust_anchor.AnchorTests.test_repeated_digest_denies) ... ok
test_reserve_nonzero_sequence_refuses (test_wsb_trust_anchor.AnchorTests.test_reserve_nonzero_sequence_refuses) ... ok
test_reserve_other_store_latches_global (test_wsb_trust_anchor.AnchorTests.test_reserve_other_store_latches_global) ... ok
test_reserve_twice_latches (test_wsb_trust_anchor.AnchorTests.test_reserve_twice_latches) ... ok
test_restart_after_reserve_only_hold (test_wsb_trust_anchor.AnchorTests.test_restart_after_reserve_only_hold) ... ok
test_restart_from_pristine_state_never_ready (test_wsb_trust_anchor.AnchorTests.test_restart_from_pristine_state_never_ready) ... ok
test_second_provision_at_sibling_path_refused_in_registered_root (test_wsb_trust_anchor.AnchorTests.test_second_provision_at_sibling_path_refused_in_registered_root) ... ok
test_sequence_skip_denies (test_wsb_trust_anchor.AnchorTests.test_sequence_skip_denies) ... ok
test_sqlite_reopen_latches_local_anchor (test_wsb_trust_anchor.AnchorTests.test_sqlite_reopen_latches_local_anchor) ... ok
test_staged_crash_marker_refuses (test_wsb_trust_anchor.AnchorTests.test_staged_crash_marker_refuses) ... ok
test_stale_cas_denies (test_wsb_trust_anchor.AnchorTests.test_stale_cas_denies) ... ok
test_stale_verify_permanently_denies (test_wsb_trust_anchor.AnchorTests.test_stale_verify_permanently_denies) ... ok
test_state_directory_copy_cannot_activate (test_wsb_trust_anchor.AnchorTests.test_state_directory_copy_cannot_activate) ... ok
test_synthetic_concurrent_cas_one_success_then_hold (test_wsb_trust_anchor.AnchorTests.test_synthetic_concurrent_cas_one_success_then_hold) ... ok
test_synthetic_concurrent_reservations_one_success_then_hold (test_wsb_trust_anchor.AnchorTests.test_synthetic_concurrent_reservations_one_success_then_hold) ... ok
test_two_explicit_provisioners_same_root_at_most_one (test_wsb_trust_anchor.AnchorTests.test_two_explicit_provisioners_same_root_at_most_one) ... ok
test_verify_before_reserve_refuses (test_wsb_trust_anchor.AnchorTests.test_verify_before_reserve_refuses) ... ok
test_write_fault_latches_and_preserves_no_positive_return (test_wsb_trust_anchor.AnchorTests.test_write_fault_latches_and_preserves_no_positive_return) ... ok
test_wrong_store_verification_denies (test_wsb_trust_anchor.AnchorTests.test_wrong_store_verification_denies) ... ok

----------------------------------------------------------------------
Ran 38 tests in 0.074s

OK
POST-RUN HASHES
c42a6a5279548be3a6b67636629e8d0e5460b74affab522d447e76bec03808e8  tools/wsb_trust_anchor.py
6165b3fed04daad5c7486e3d354a3e82e3e272bd81a07169d6485d6620f18f7a  tests/test_wsb_trust_anchor.py
4262e078ed6e9e393f19ccf091cb38f83e50599244b19f01fcb01a5e5fdc16f0  tools/wsb_host_authority.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
SUITE_RETURN=0
```

No real data, credentials, Windows/WSB, native product processes, VM, fixture, simulator, network test, CI, provider, M130, NEXUS, main or permission changes. Physical qualification **NOT_RUN**.
