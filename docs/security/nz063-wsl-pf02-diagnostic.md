# NZ-066 — PF02 no mount crossing delta

**DIAGNOSTIC_CANDIDATE / HOLD_NATIVE / HOLD_EXTERNAL_BOUNDARY / NO_NATIVE_ADMISSION**. Base `83e0909698f3d798817d880cb56a59eee6580f87`, tree `b4ffd2d1cdf11c8b36bcd65cd1e79b216ecf885b`. Branch `candidate/nz066-pf02-no-mount-crossing`. NZ-064 showed no static defect conditional on perimeter; NZ-065 reported ext4 /dev/sdd root=/ and UID65534, not a proof against same-device bind mounts. The unchanged historical NZ-063 report follows below; its description of the old root acquisition and absent openat2 is superseded by this delta, not its historical test evidence.

## Implemented delta (Linux x86-64 LP64 only)

* No implicit open of `/`. The sole public entry `inspect_profile(root_fd=None, expected_root=None)` denies missing/malformed inputs. A trusted D1 operator/host must independently establish the designated current distribution, correct mount/root and descriptor provenance before providing the live descriptor and exact expected metadata tuple (device, inode, full mode/type, UID, GID, nlink, size, mtime_ns, ctime_ns). UID0 is required for public root. Profile owns a non-inheritable duplicate, compares exact metadata before use, before content read and after, closes it, never reopens a root path. The identity tuple detects observable mismatch/staleness; it is **not** an authentication proof and cannot distinguish two bind mounts of the same inode. Actual independent designation/verification of that root is an external precondition, not delivered or inferred from path/hash, UID or mountinfo. The input is a trusted host-side interface, not a caller-controlled security API. No change to the fixed 13 paths, object kinds, expected bytes, hashes or read bounds.
* All metadata lookups, directory opens, file data opens and post-read namespace checks now use Linux openat2, full canonical prefixes relative to the original pinned root. No plain open/openat/stat path fallback; no AT_FDCWD, absolute paths, alias following, or weakening of resolve flags. Metadata uses O_PATH|O_CLOEXEC without O_NOFOLLOW so the no-symlink resolve flag also rejects a final symlink; regular data opens retain O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC; directories retain read-only/directory/no-follow/close-on-exec. Retained descriptors and old type, owner, mode, nlink, exact size, device, inode, hash, mutation, EOF, limits and cleanup checks continue. Kernel refuses any mount traversal including a same-device bind. Full rooted relookup avoids trusting a moved intermediate fd as a new root. A refusal before data open means no content read of that object; late failure on revalidation discards the observation. No retry or fallback on any error, including ENOSYS, EINVAL, EXDEV, EROFS, ELOOP, EAGAIN or unknown errno. Unsupported ABI/binding => HOLD.
* ABI verification (primary references): [Linux v6.12 x86 syscall table](https://raw.githubusercontent.com/torvalds/linux/v6.12/arch/x86/entry/syscalls/syscall_64.tbl) entry 437 common openat2; [Linux UAPI openat2.h](https://raw.githubusercontent.com/torvalds/linux/master/include/uapi/linux/openat2.h) three u64 fields flags/mode/resolve, 24-byte base layout at offsets 0/8/16, mode=0, NO_XDEV=1, NO_SYMLINKS=4, BENEATH=8, combined 0x0d. [openat2(2)](https://man7.org/linux/man-pages/man2/openat2.2.html) documents lack of libc wrapper, struct size, bind/symlink restrictions and error handling; [syscall(2)](https://man7.org/linux/man-pages/man2/syscall.2.html) declares variadic long syscall(long,...). [Linux v6.12 generic UAPI fcntl.h](https://raw.githubusercontent.com/torvalds/linux/v6.12/include/uapi/asm-generic/fcntl.h) flags cross-checked against os constants. Binding resolves existing process libc syscall via ctypes CDLL(None,use_errno=True); c_long return and number, c_int dirfd, c_char_p encoded ASCII relative path, pointer to struct, c_size_t size; errno captured. Exact Linux x86_64 little-endian LP64 (pointer/long/size_t=8, int=4), struct offsets/size and flags checked; no x32, other architecture or unknown ABI. No library lookup by filesystem path, no new privileges.
* No mount creation, no workload, no actual WSL or Ubuntu runtime profile read. The kernel guarantee is per resolution under the designated root; not global mount-namespace authenticity, content sealing, atomic multi-object snapshot, kernel I/O deadline, or defense against compromised host. No proof of a bind-mount-free system from a single successful regular lookup. On mount/identity uncertainty, HOLD. Independent host deadline and cleanup, real OuterSupervisor/SessionAuthority/ProofVerifier, runtime closure/layout, immutable staging, namespace/credentials/FD perimeter and native admission remain HOLD; operator A and D2/D3 manual reconciliation unchanged.

## One actual focused cloud campaign

Reviewed source before execution, only the two authorized changed Python files and three pinned unchanged import modules staged in isolated private temp; Python 3.13.5 -I -S -B, standard library, cleared environment, private TMPDIR. 38/38 PASS including all 29 prior behavioral oracles (symlink and ancestor replacement refusal reason now from constrained kernel-style lookup; device mismatch still denies data open; prior descriptor/hash tests now use mock resolver with real fixture FD I/O), 8 new model regressions and **1 actual benign Linux openat2** relative read on a file created in own temp fixture (exact descriptor identity, non-inheritable, content). Mock asserts exact ABI and flags on every call, simulates same-device EXDEV, intervening mount crossing, errno/unknown flags and unsupported machine/symbol, stale/unbound root, root changes and pinned dup lifetime, no fallback or data read after refusal. Actual benign syscall succeeded; no actual bind mount was created or tested. This is not qualification of the target WSL/Linux distro. Full output and pre/post SHA-256:

```text
PRE-RUN HASHES
600163362b2c98b4259b0cfc277822191c765a4d70a5d954428b6d7eb9ac21e6  tools/wsl_pf02_diagnostic.py
d9d65b6226f8fa30732a41158e82d74d005d16431e17fa8f7e552343c5945b38  tests/test_wsl_pf02_diagnostic.py
5dc5e05511dd6b1624dce18b75edb093a2a2f398ccffe70f3ea0893b1b4ed41a  tools/wsl_pf02_contract.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
Python 3.13.5
test_abi_incompatibility_and_missing_symbol_hold_before_read (test_wsl_pf02_diagnostic.InspectorTests.test_abi_incompatibility_and_missing_symbol_hold_before_read) ... ok
test_abort_profile_after_first_refusal (test_wsl_pf02_diagnostic.InspectorTests.test_abort_profile_after_first_refusal) ... ok
test_aggregate_read_limit_and_duplicate_path_refused (test_wsl_pf02_diagnostic.InspectorTests.test_aggregate_read_limit_and_duplicate_path_refused) ... ok
test_all_kernel_errors_hold_without_retry_or_fallback (test_wsl_pf02_diagnostic.InspectorTests.test_all_kernel_errors_hold_without_retry_or_fallback) ... ok
test_ancestor_replaced_during_read (test_wsl_pf02_diagnostic.InspectorTests.test_ancestor_replaced_during_read) ... ok
test_ancestor_symlink_refused_no_follow (test_wsl_pf02_diagnostic.InspectorTests.test_ancestor_symlink_refused_no_follow) ... ok
test_chunk_reads_bounded_and_exact (test_wsl_pf02_diagnostic.InspectorTests.test_chunk_reads_bounded_and_exact) ... ok
test_device_mismatch_refused_without_data_open (test_wsl_pf02_diagnostic.InspectorTests.test_device_mismatch_refused_without_data_open) ... ok
test_directory_in_place_of_file_denied (test_wsl_pf02_diagnostic.InspectorTests.test_directory_in_place_of_file_denied) ... ok
test_duplicate_identity_not_a_complete_profile (test_wsl_pf02_diagnostic.InspectorTests.test_duplicate_identity_not_a_complete_profile) ... ok
test_every_prefix_and_leaf_rechecked_with_exact_resolve_and_no_fallback (test_wsl_pf02_diagnostic.InspectorTests.test_every_prefix_and_leaf_rechecked_with_exact_resolve_and_no_fallback) ... ok
test_exact_descriptor_mode_owner_and_link_mismatch (test_wsl_pf02_diagnostic.InspectorTests.test_exact_descriptor_mode_owner_and_link_mismatch) ... ok
test_file_growth_and_short_read_refused (test_wsl_pf02_diagnostic.InspectorTests.test_file_growth_and_short_read_refused) ... ok
test_file_mutated_during_hash_same_size (test_wsl_pf02_diagnostic.InspectorTests.test_file_mutated_during_hash_same_size) ... ok
test_file_replaced_between_stat_and_open_even_same_bytes (test_wsl_pf02_diagnostic.InspectorTests.test_file_replaced_between_stat_and_open_even_same_bytes) ... ok
test_file_replaced_during_read_even_same_bytes (test_wsl_pf02_diagnostic.InspectorTests.test_file_replaced_during_read_even_same_bytes) ... ok
test_file_symlink_refused_no_follow (test_wsl_pf02_diagnostic.InspectorTests.test_file_symlink_refused_no_follow) ... ok
test_full_reported_matches_still_hold_alias_closure_perimeter (test_wsl_pf02_diagnostic.InspectorTests.test_full_reported_matches_still_hold_alias_closure_perimeter) ... ok
test_hardlink_rejected (test_wsl_pf02_diagnostic.InspectorTests.test_hardlink_rejected) ... ok
test_mismatch_hash_same_size_holds (test_wsl_pf02_diagnostic.InspectorTests.test_mismatch_hash_same_size_holds) ... ok
test_mismatch_size_denied_before_read (test_wsl_pf02_diagnostic.InspectorTests.test_mismatch_size_denied_before_read) ... ok
test_mock_resolver_real_descriptor_hash_of_private_elf_fixture (test_wsl_pf02_diagnostic.InspectorTests.test_mock_resolver_real_descriptor_hash_of_private_elf_fixture) ... ok
test_mock_resolver_real_descriptor_utf8_source_fixture (test_wsl_pf02_diagnostic.InspectorTests.test_mock_resolver_real_descriptor_utf8_source_fixture) ... ok
test_mount_crossing_between_metadata_and_data_open_denied (test_wsl_pf02_diagnostic.InspectorTests.test_mount_crossing_between_metadata_and_data_open_denied) ... ok
test_no_launch_port_or_workload_effect (test_wsl_pf02_diagnostic.InspectorTests.test_no_launch_port_or_workload_effect) ... ok
test_nonexecutable_runtime_file_denied (test_wsl_pf02_diagnostic.InspectorTests.test_nonexecutable_runtime_file_denied) ... ok
test_oversized_spec_refused_before_fd_access (test_wsl_pf02_diagnostic.InspectorTests.test_oversized_spec_refused_before_fd_access) ... ok
test_partial_profile_not_admissible_even_matching_fixture (test_wsl_pf02_diagnostic.InspectorTests.test_partial_profile_not_admissible_even_matching_fixture) ... ok
test_profile_exact_observed_13_paths_and_sizes (test_wsl_pf02_diagnostic.InspectorTests.test_profile_exact_observed_13_paths_and_sizes) ... ok
test_python_source_binary_or_invalid_utf8 (test_wsl_pf02_diagnostic.InspectorTests.test_python_source_binary_or_invalid_utf8) ... ok
test_python_source_nul_rejected (test_wsl_pf02_diagnostic.InspectorTests.test_python_source_nul_rejected) ... ok
test_root_changes_before_read_hold (test_wsl_pf02_diagnostic.InspectorTests.test_root_changes_before_read_hold) ... ok
test_root_duplicate_pinned_for_profile (test_wsl_pf02_diagnostic.InspectorTests.test_root_duplicate_pinned_for_profile) ... ok
test_same_device_bind_model_denied_before_data_read (test_wsl_pf02_diagnostic.InspectorTests.test_same_device_bind_model_denied_before_data_read) ... ok
test_single_benign_native_openat2_private_fixture (test_wsl_pf02_diagnostic.InspectorTests.test_single_benign_native_openat2_private_fixture) ... ok
test_unbound_and_stale_root_zero_resolution (test_wsl_pf02_diagnostic.InspectorTests.test_unbound_and_stale_root_zero_resolution) ... ok
test_unknown_alias_and_path_refused_without_fd_access (test_wsl_pf02_diagnostic.InspectorTests.test_unknown_alias_and_path_refused_without_fd_access) ... ok
test_wrong_elf_format_and_machine (test_wsl_pf02_diagnostic.InspectorTests.test_wrong_elf_format_and_machine) ... ok

----------------------------------------------------------------------
Ran 38 tests in 0.054s

OK
POST-RUN HASHES
600163362b2c98b4259b0cfc277822191c765a4d70a5d954428b6d7eb9ac21e6  tools/wsl_pf02_diagnostic.py
d9d65b6226f8fa30732a41158e82d74d005d16431e17fa8f7e552343c5945b38  tests/test_wsl_pf02_diagnostic.py
5dc5e05511dd6b1624dce18b75edb093a2a2f398ccffe70f3ea0893b1b4ed41a  tools/wsl_pf02_contract.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
SUITE_RETURN=0
```

**Next step, separate authorization:** independently designate/verify the live intended Ubuntu root and mount identity, provide its descriptor and expected metadata, then perform one read-only host profile diagnostic under the independent time boundary. If the root or openat2 availability/perimeter cannot be established, HOLD before content reads. Physical qualification remains separate. No previous suite rerun, PC, WSL/bwrap, M130, CI, provider, main or NEXUS modification.

---

## Historical NZ-063 report (as delivered, before NZ-066)

# NZ-063 — PF02_DIAGNOSTIC_ONLY, fixed Ubuntu/Python 3.14.4 profile

**DIAGNOSTIC_CANDIDATE / HOLD_NATIVE / HOLD_EXTERNAL_BOUNDARY / NO_NATIVE_ADMISSION**. Exact base `412628c5e79b2eb49aa88cc457262c1c8a9d6157`, tree `57a81897b5da50841e9300c783a71a7bc390d369`. NZ-058 accepted correction retained. All earlier components unchanged. Source data are the operator-supplied NZ-059/NZ-062 observations in NZ-063-ATT-1, not a new inspection or authenticity attestation.

## Implemented read-only inspector

`inspect_profile()` is the only public inspection entry, no configurable path/root, distribution, command, launcher, or workload argument. It opens the current POSIX root read-only, requires UID0-owned root and supported no-follow/dirfd primitives, and visits only the exact 13 canonical public /usr paths embedded in PROFILE, with the supplied expected sizes and SHA-256 (11,590,679 bytes total). No file enumeration or alias-following. Internal fixture seam accepts a directory descriptor and test expected bytes/hash only for the same fixed path/type allowlist; not an external interface or security boundary against malicious in-process Python. Tests use only temporary private fixtures; the public host-profile entry was NOT_RUN.

Every path component is opened relative to its retained parent descriptor using no-follow/directory/close-on-exec flags; initial no-follow stat, exact descriptor fstat and final pathname identity checked. Directory owner/device and no group/world-write checked; file must be regular, same owner/device, single link, correct exact size, no setuid/setgid, owner-executable for Python/CLI ELF. Type/owner/mode/group/link count/device/inode/size/mtime/ctime checked before/after; all ancestors remain open until after hash and revalidation. File read via exact descriptor, chunks <=64 KiB, <=8 MiB each, aggregate <=16 MiB including one-byte EOF checks. Reject short/excess/growing data, mismatch, link, replaced file or ancestor, unknown path/spec and invalid device/format. ELF type check is a narrow x86-64 ELF64 little-endian header check (executable/shared object as appropriate), not complete executable parsing; source check is UTF-8/no NUL, not import or execution. SHA-256 compare without returning file content. On first refusal stop further profile reads. Cleanup closes retained descriptors; uncertain read/close yields HOLD. No Home/DrvFS/credential/other-distribution paths are requested.

**Limitations:** same-device bind mounts cannot in general be distinguished with st_dev alone; independent trusted-current-distribution/root and mount-perimeter confirmation is a prerequisite before any host probe, even for public paths. Linux [openat2 RESOLVE_NO_XDEV](https://man7.org/linux/man-pages/man2/openat2.2.html) is relevant for a subsequent separately qualified no-mount-crossing mechanism; not implemented or assumed here. A malicious/compromised host can coordinate replacements or lie about metadata. A stable descriptor/hash during a bounded read does not prove authenticity, future immutability, atomic 13-file snapshot, or kernel-call deadline. All per-file descriptors close after observation; no runtime pin is carried forward. The diagnostic remains HOLD_NATIVE even on a full observed match.

## Compatibility plan (never an approved PF02 Plan)

If all exact 13 public objects match with distinct observed identities, map to the existing PF02 Artifact type using paths relative to root, observed identity, expected size/hash, role PYTHON/CLI/DEPENDENCY and reported edges only. The runtime mount targets are displayed as the existing contract would derive them, /runtime/usr/...; this is **not** a runnable plan or complete dependency closure. Missing/mismatch/duplicate identity => no artifact candidate. Every report has compatibility HOLD, closure_exhaustive=false; real OuterSupervisor, SessionAuthority and ProofVerifier remain HOLD. No instance of Runner or Plan is constructed.

Concrete incompatibilities requiring separate approval/qualification:

1. Both observed executables use absolute PT_INTERP /lib64/ld-linux-x86-64.so.2. The canonical loader is under /usr/lib/x86_64-linux-gnu; mounting only the current /runtime/usr/... target cannot satisfy the absolute interpreter path. No automatic loader rewrite, alternate loader invocation, or mount relaxation.
2. Observed aliases /usr/bin/true→gnutrue, /lib64/ld-linux-x86-64.so.2→canonical loader, /lib→/usr/lib, and libz.so.1/libexpat.so.1→reported versioned files remain observed only. Aliases are not followed or verified by this inspector. Dynamic SONAME resolution, exact alias and mount namespace topology, all independently verified canonical identities, and approval of any changed PF02 layout are required. No fabricated symlink, host bind or default search fallback.
3. Declared ELF edges: Python→libm/libz/libexpat/libc, gnutrue→libc; libm→libc/loader, libz/libexpat→libc, libc→loader; interpreter edge also noted for the executables. These are reported dependencies, not parsed/re-resolved by the inspector. Python standard-library prefix/module search from /runtime paths is not qualified. Snapshot: 34 modules (16 builtin, 11 frozen, 6 file objects, __main__ None); hashlib was imported after the snapshot and is not inventoried. Loader search and complete transitive file/module closure including any imports/data must be positively enumerated before approval. Do not equate reported closure with exhaustive runtime closure; do not broaden mount permissions automatically.
4. Perimeter remains unqualified: reported WSL systemd user-session warning for nobody despite UID65534/exit0; cgroup namespace was observed but creation not proved. O1 physical deadline/cleanup, O2 immutable staging, O3 namespace/mount/FD/interop/network/credential perimeter, O4 exact init/tree/reap, O5 resources, O6 authoritative fence/antirollback remain HOLD.

## Minimal staging proposal, not performed

For a later approved D1 test under existing rights, preserve a fixed authorized manifest and copy verified canonical bytes into operator-private staging with bounded readback, object IDs and no extra resources. Prefer kernel-enforced immutable content where available, e.g. per-object anonymous [memfd](https://man7.org/linux/man-pages/man2/memfd_create.2.html) with verified write/grow/shrink/seal restrictions ([F_ADD_SEALS/F_GET_SEALS](https://man7.org/linux/man-pages/man2/f_add_seals.2const.html)), rehash exact sealed content, retain trusted descriptors. A seal-capable staging primitive may be unavailable under effective policy; no escalation or fallback to writable staging. Independently qualify mapping of those exact objects into the approved Linux namespace/loader/Python layout and FD closure; memfd alone is not a complete filesystem/runtime, and read-only binds or normal pinned fds do not make underlying bytes immutable. No staging, mount, memfd or workload operation performed here.

**Single next step:** after explicit operator authorization, a read-only host diagnostic against the designated Ubuntu/Python 3.14.4 public root, first independently checking current distribution and no untrusted mount crossing; compare the 13 exact identities/bytes and collect only positive/negative compatibility evidence. If mismatched or perimeter unresolved, HOLD. If feasible, a separate qualification mandate can establish authenticated runtime closure, sealed staging/layout and physical independent bounds. D2/D3 remain manual UNCERTAIN/HOLD; never auto-relaunch.

## Actual single focalized cloud campaign

Reviewed source before testing. Only the two authorized new Python files and three pinned unchanged import modules staged in isolated cloud temp. Python 3.13.5 `-I -S -B` with cleared environment/private TMPDIR; standard library; unittest discovery of test_wsl_pf02_diagnostic.py only. **29 PASS, 0 failures/errors/skips, exit 0**. Pre/post five SHA-256 values match. Real descriptor I/O tested only on private temporary fixtures (including controlled replace/link/size/hash/format/owner/device changes and bounded reads); complete-profile plan test uses fabricated metadata, not a read of actual runtime objects. No inspection of the actual reported Ubuntu/Python3.14.4 profile; no old suite rerun. Exact output:

```text
PRE-RUN HASHES
17f0d5b8a1c64cf2270d67ec086f0438d1b08c45e2cd5f3ec702990b4736faad  tools/wsl_pf02_diagnostic.py
d32b3578d89183eaf6b88cb143546f5863a4b111bcbbe9d532420b60e2632d9b  tests/test_wsl_pf02_diagnostic.py
5dc5e05511dd6b1624dce18b75edb093a2a2f398ccffe70f3ea0893b1b4ed41a  tools/wsl_pf02_contract.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
Python 3.13.5
test_abort_profile_after_first_refusal (test_wsl_pf02_diagnostic.InspectorTests.test_abort_profile_after_first_refusal) ... ok
test_aggregate_read_limit_and_duplicate_path_refused (test_wsl_pf02_diagnostic.InspectorTests.test_aggregate_read_limit_and_duplicate_path_refused) ... ok
test_ancestor_replaced_during_read (test_wsl_pf02_diagnostic.InspectorTests.test_ancestor_replaced_during_read) ... ok
test_ancestor_symlink_refused_no_follow (test_wsl_pf02_diagnostic.InspectorTests.test_ancestor_symlink_refused_no_follow) ... ok
test_chunk_reads_bounded_and_exact (test_wsl_pf02_diagnostic.InspectorTests.test_chunk_reads_bounded_and_exact) ... ok
test_device_mismatch_refused_without_open (test_wsl_pf02_diagnostic.InspectorTests.test_device_mismatch_refused_without_open) ... ok
test_directory_in_place_of_file_denied (test_wsl_pf02_diagnostic.InspectorTests.test_directory_in_place_of_file_denied) ... ok
test_duplicate_identity_not_a_complete_profile (test_wsl_pf02_diagnostic.InspectorTests.test_duplicate_identity_not_a_complete_profile) ... ok
test_exact_descriptor_mode_owner_and_link_mismatch (test_wsl_pf02_diagnostic.InspectorTests.test_exact_descriptor_mode_owner_and_link_mismatch) ... ok
test_file_growth_and_short_read_refused (test_wsl_pf02_diagnostic.InspectorTests.test_file_growth_and_short_read_refused) ... ok
test_file_mutated_during_hash_same_size (test_wsl_pf02_diagnostic.InspectorTests.test_file_mutated_during_hash_same_size) ... ok
test_file_replaced_between_stat_and_open_even_same_bytes (test_wsl_pf02_diagnostic.InspectorTests.test_file_replaced_between_stat_and_open_even_same_bytes) ... ok
test_file_replaced_during_read_even_same_bytes (test_wsl_pf02_diagnostic.InspectorTests.test_file_replaced_during_read_even_same_bytes) ... ok
test_file_symlink_refused_no_follow (test_wsl_pf02_diagnostic.InspectorTests.test_file_symlink_refused_no_follow) ... ok
test_full_reported_matches_still_hold_alias_closure_perimeter (test_wsl_pf02_diagnostic.InspectorTests.test_full_reported_matches_still_hold_alias_closure_perimeter) ... ok
test_hardlink_rejected (test_wsl_pf02_diagnostic.InspectorTests.test_hardlink_rejected) ... ok
test_mismatch_hash_same_size_holds (test_wsl_pf02_diagnostic.InspectorTests.test_mismatch_hash_same_size_holds) ... ok
test_mismatch_size_denied_before_read (test_wsl_pf02_diagnostic.InspectorTests.test_mismatch_size_denied_before_read) ... ok
test_no_launch_port_or_workload_effect (test_wsl_pf02_diagnostic.InspectorTests.test_no_launch_port_or_workload_effect) ... ok
test_nonexecutable_runtime_file_denied (test_wsl_pf02_diagnostic.InspectorTests.test_nonexecutable_runtime_file_denied) ... ok
test_oversized_spec_refused_before_fd_access (test_wsl_pf02_diagnostic.InspectorTests.test_oversized_spec_refused_before_fd_access) ... ok
test_partial_profile_not_admissible_even_matching_fixture (test_wsl_pf02_diagnostic.InspectorTests.test_partial_profile_not_admissible_even_matching_fixture) ... ok
test_profile_exact_observed_13_paths_and_sizes (test_wsl_pf02_diagnostic.InspectorTests.test_profile_exact_observed_13_paths_and_sizes) ... ok
test_python_source_binary_or_invalid_utf8 (test_wsl_pf02_diagnostic.InspectorTests.test_python_source_binary_or_invalid_utf8) ... ok
test_python_source_nul_rejected (test_wsl_pf02_diagnostic.InspectorTests.test_python_source_nul_rejected) ... ok
test_real_descriptor_hash_of_private_elf_fixture (test_wsl_pf02_diagnostic.InspectorTests.test_real_descriptor_hash_of_private_elf_fixture) ... ok
test_real_descriptor_utf8_source_fixture (test_wsl_pf02_diagnostic.InspectorTests.test_real_descriptor_utf8_source_fixture) ... ok
test_unknown_alias_and_path_refused_without_fd_access (test_wsl_pf02_diagnostic.InspectorTests.test_unknown_alias_and_path_refused_without_fd_access) ... ok
test_wrong_elf_format_and_machine (test_wsl_pf02_diagnostic.InspectorTests.test_wrong_elf_format_and_machine) ... ok

----------------------------------------------------------------------
Ran 29 tests in 0.020s

OK
POST-RUN HASHES
17f0d5b8a1c64cf2270d67ec086f0438d1b08c45e2cd5f3ec702990b4736faad  tools/wsl_pf02_diagnostic.py
d32b3578d89183eaf6b88cb143546f5863a4b111bcbbe9d532420b60e2632d9b  tests/test_wsl_pf02_diagnostic.py
5dc5e05511dd6b1624dce18b75edb093a2a2f398ccffe70f3ea0893b1b4ed41a  tools/wsl_pf02_contract.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
SUITE_RETURN=0
```

No workload, WSL/bwrap subprocess, PC, actual runtime inspection, root privilege, sockets, native effect, provider, CI, M130, NEXUS, main, simulator, installation or permission changes. HOLD_NATIVE unchanged.
