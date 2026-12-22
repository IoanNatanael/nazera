# NZ-086 — PF02_CANONICAL13 synthetic layout candidate (NZ-083)

**SYNTHETIC_ONLY / HOLD_NATIVE / HOLD_EXTERNAL_BOUNDARY / NO_NATIVE_ADMISSION**. Exact base `e6c8821973d9291092a9c41537f508db2d41de04`, tree `587249a14969c1531054a9bcb135c28cd72d68d7`; branch `candidate/nz086-pf02-canonical-layout`. NZ-084 not relaunched; NZ-085 and other files unchanged.

## Contract delta

* Legacy default PF02_RUNTIME retains /runtime/ mount destinations, prior resource kinds and old constructor defaults. Fixed alternative PF02_CANONICAL13 requires exact sorted 13 canonical relative paths, sizes, digests, role and original NZ-063 kind, exact reported dependencies. One Python and one CLI, unique stable object identities, no collisions with reserved owned resource identities. The duplicated fixed tuple is tested for complete agreement with diagnostic.PROFILE and _OBSERVED_EDGES without circular import. The existing per-plan manifest, exact preflight object, pin token, immutable binding, request, supervisor and independent observation evidence still apply. The old dependency_closure_verified flag is required even in the canonical model: it asserts closure of the **synthetic declared graph only**, never exhaustive host/Python closure.
* Canonical root mount is "/" RO, minimal, run-bound ("root:"+run_id); exact 13 file mounts "/" + Artifact.path, /scratch 32 MiB RW, isolated /proc RO. No arbitrary target selection, extra mount or colliding source. CanonicalLayout typed evidence is bound to the exact Plan via Request/Preflight and LinuxReport, must match across both. It records exact root identity, RO/minimal and complete alias enumeration; supervisor explicitly attests enforcement before runtime, independent observation must attest maintained through exit. Root and alias fields are synthetic evidence, not proofs of actual namespace or source identity.
* Exactly five typed Alias records include absolute link location, exact **relative** link text, and exact resolved canonical location. No normalization/fallback/extra caller-provided link.
  - /usr/bin/true -> gnutrue
  - /lib -> usr/lib
  - /lib64/ld-linux-x86-64.so.2 -> ../usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 (relative from /lib64 inside designated root)
  - /usr/lib/x86_64-linux-gnu/libz.so.1 -> libz.so.1.3.1
  - /usr/lib/x86_64-linux-gnu/libexpat.so.1 -> libexpat.so.1.11.2
* O2 validates the exact manifest/layout and O3 still requires O2 plus original isolation. O4 still requires positive whole-tree accounting. O5 requires O4 and all existing resources plus exact root and aliases resource rows (entire mount list includes root, root identity, five alias paths, owner/run, release and zero remainder). O1 deadlines and O6 fence/provenance unchanged. Synthetic boundary must attest exact layout at effect. No launcher, real supervisor, authority, verifier, namespace operation, mount, symlink creation or workload is added.
* Diagnostic keeps legacy presentation and adds canonical candidate artifact/target/link metadata only for exact observed profile concordance. Canonical status HOLD, root RO requirement, closure_exhaustive=False, no executable Plan or authority. gnutrue is only the proposed bounded diagnostic subset; Python, loader search, transitive runtime/module/data closure, actual alias enforcement, immutable staging, independent physical deadline, namespace/FD/credential perimeter, native qualification all remain HOLD. D2/D3 manual/no automatic retry.

## Focused regression matrix

L01–L04/L06–L07: full fixed-profile concordance and both legacy/canonical synthetic positive cases; wrong/extra/missing/reordered paths, size/hash/kind/dependency/identity and reserved-ID collision rejected before effect; invalid layout/stale Request/preflight/observations and pin-token changes; missing/changed/escaping/absolute/duplicate alias and missing root/RO/minimal/enumeration evidence; exact mount set including root, explicit pre-runtime enforcement and through-exit evidence; altered manifest; independently accounted root/aliases/mounts, O4→O5 dependency; fence/deadline/namespace unchanged. Diagnostic candidate is not a Plan and refuses incomplete/mismatched profile. Tests use fake ports, fabricated metadata, mock resolver and private temporary fixture FD I/O only. Old native openat2 test remains intact in source but intentionally skipped for this synthetic-only mandate.

## One actual focused cloud campaign

Reviewed both changed modules and suites. In a private isolated cloud temp, only the four changed Python files and two pinned unchanged imports staged. Python 3.13.5 -I -S -B, cleared environment/private TMPDIR, standard library. One discovery campaign over precisely the two suites; wrapper marked the one native openat2 oracle NOT_RUN before execution (not a source change). **82 PASS / 1 NOT_RUN / 0 failures / 0 errors, 83 discovered, exit 0** (71 prior synthetic tests + 11 added; 1 prior native test reserved). No runtime inspected, no WSL/bwrap, subprocess-native workload, PC, CI, provider, M130, main, permissions or NZ-085 modification. Pre/post six exact SHA-256 digests match:

```text
PRE-RUN HASHES
77eac10eb967c07843915884478bdc04f889cd7d9fb769894a67cb8752587779  tools/wsl_pf02_contract.py
c673adc683ea1ed85974b81be3a55566fd47c483b217b74ef8089a1448ac97ec  tools/wsl_pf02_diagnostic.py
37979ebc38ca15fe81346836c235c36ab9f8daee7f5c7bab66d675f2d38f40d1  tests/test_wsl_pf02_contract.py
f95e6d50fd3c930b16742678c5dd8e5cd15ed0c83787ff5d2e9fb22f78a66cd7  tests/test_wsl_pf02_diagnostic.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
Python 3.13.5
test_canonical_exact_mounts_and_root (test_wsl_pf02_contract.ContractTests.test_canonical_exact_mounts_and_root) ... ok
test_canonical_existing_deadline_fence_and_namespace_still_enforced (test_wsl_pf02_contract.ContractTests.test_canonical_existing_deadline_fence_and_namespace_still_enforced) ... ok
test_canonical_full_synthetic_layout (test_wsl_pf02_contract.ContractTests.test_canonical_full_synthetic_layout) ... ok
test_canonical_missing_pre_runtime_layout_enforcement (test_wsl_pf02_contract.ContractTests.test_canonical_missing_pre_runtime_layout_enforcement) ... ok
test_canonical_observation_stale_mutated_and_incomplete_layout (test_wsl_pf02_contract.ContractTests.test_canonical_observation_stale_mutated_and_incomplete_layout) ... ok
test_canonical_preflight_alias_root_and_missing_evidence (test_wsl_pf02_contract.ContractTests.test_canonical_preflight_alias_root_and_missing_evidence) ... ok
test_canonical_profile_concordance_and_exact_roles (test_wsl_pf02_contract.ContractTests.test_canonical_profile_concordance_and_exact_roles) ... ok
test_canonical_root_alias_cleanup_and_o4_dependency (test_wsl_pf02_contract.ContractTests.test_canonical_root_alias_cleanup_and_o4_dependency) ... ok
test_canonical_wrong_layout_or_stale_preflight_zero_effect (test_wsl_pf02_contract.ContractTests.test_canonical_wrong_layout_or_stale_preflight_zero_effect) ... ok
test_canonical_wrong_manifest_fields_zero_effect (test_wsl_pf02_contract.ContractTests.test_canonical_wrong_manifest_fields_zero_effect) ... ok
test_complete_synthetic_only (test_wsl_pf02_contract.ContractTests.test_complete_synthetic_only) ... ok
test_independent_source_or_provenance_missing_holds (test_wsl_pf02_contract.ContractTests.test_independent_source_or_provenance_missing_holds) ... ok
test_missing_or_unverified_supervisor_receipt_holds (test_wsl_pf02_contract.ContractTests.test_missing_or_unverified_supervisor_receipt_holds) ... ok
test_missing_supervisor_receipt_no_retry (test_wsl_pf02_contract.ContractTests.test_missing_supervisor_receipt_no_retry) ... ok
test_nz056_f01_remaining_tree_contradicts_cleanup (test_wsl_pf02_contract.ContractTests.test_nz056_f01_remaining_tree_contradicts_cleanup) ... ok
test_o1_authorization_late_zero_effect (test_wsl_pf02_contract.ContractTests.test_o1_authorization_late_zero_effect) ... ok
test_o1_claim_time_consumes_work_budget (test_wsl_pf02_contract.ContractTests.test_o1_claim_time_consumes_work_budget) ... ok
test_o1_cleanup_reserve_not_extended (test_wsl_pf02_contract.ContractTests.test_o1_cleanup_reserve_not_extended) ... ok
test_o1_clock_regression_refuses_before_effect (test_wsl_pf02_contract.ContractTests.test_o1_clock_regression_refuses_before_effect) ... ok
test_o1_independent_observation_at_deadline_holds_no_late_hold_io (test_wsl_pf02_contract.ContractTests.test_o1_independent_observation_at_deadline_holds_no_late_hold_io) ... ok
test_o1_invalid_budget_no_effect (test_wsl_pf02_contract.ContractTests.test_o1_invalid_budget_no_effect) ... ok
test_o1_preflight_late_zero_effect (test_wsl_pf02_contract.ContractTests.test_o1_preflight_late_zero_effect) ... ok
test_o1_supervisor_late_cleanup_no_observation_retry (test_wsl_pf02_contract.ContractTests.test_o1_supervisor_late_cleanup_no_observation_retry) ... ok
test_o1_timeout_and_io_overflow_incomplete_or_error (test_wsl_pf02_contract.ContractTests.test_o1_timeout_and_io_overflow_incomplete_or_error) ... ok
test_o1_verification_late (test_wsl_pf02_contract.ContractTests.test_o1_verification_late) ... ok
test_o2_changed_manifest_hash_type_identity_or_link_refused_prelaunch (test_wsl_pf02_contract.ContractTests.test_o2_changed_manifest_hash_type_identity_or_link_refused_prelaunch) ... ok
test_o2_manifest_replaced_after_execution (test_wsl_pf02_contract.ContractTests.test_o2_manifest_replaced_after_execution) ... ok
test_o2_missing_transitive_dependency_unknown_or_path_escape (test_wsl_pf02_contract.ContractTests.test_o2_missing_transitive_dependency_unknown_or_path_escape) ... ok
test_o2_mount_allowlist_exact_ro_scratch_proc (test_wsl_pf02_contract.ContractTests.test_o2_mount_allowlist_exact_ro_scratch_proc) ... ok
test_o2_pin_token_or_stabilization_missing (test_wsl_pf02_contract.ContractTests.test_o2_pin_token_or_stabilization_missing) ... ok
test_o2_unknown_preflight_closure_or_enumeration_refused (test_wsl_pf02_contract.ContractTests.test_o2_unknown_preflight_closure_or_enumeration_refused) ... ok
test_o3_extra_privilege_socket_fd_credentials_or_interop (test_wsl_pf02_contract.ContractTests.test_o3_extra_privilege_socket_fd_credentials_or_interop) ... ok
test_o3_namespace_missing_host_alias_wrong_pid_or_unknown (test_wsl_pf02_contract.ContractTests.test_o3_namespace_missing_host_alias_wrong_pid_or_unknown) ... ok
test_o4_exact_init_and_own_tree_positive_required (test_wsl_pf02_contract.ContractTests.test_o4_exact_init_and_own_tree_positive_required) ... ok
test_o5_exact_owned_resources_and_scratch_bound (test_wsl_pf02_contract.ContractTests.test_o5_exact_owned_resources_and_scratch_bound) ... ok
test_o6_consumption_not_proven (test_wsl_pf02_contract.ContractTests.test_o6_consumption_not_proven) ... ok
test_o6_deadline_at_effect_no_effect (test_wsl_pf02_contract.ContractTests.test_o6_deadline_at_effect_no_effect) ... ok
test_o6_hold_write_failed_restart_still_refused (test_wsl_pf02_contract.ContractTests.test_o6_hold_write_failed_restart_still_refused) ... ok
test_o6_missing_ports_no_effect (test_wsl_pf02_contract.ContractTests.test_o6_missing_ports_no_effect) ... ok
test_o6_restart_single_use_authority_refuses_even_after_success (test_wsl_pf02_contract.ContractTests.test_o6_restart_single_use_authority_refuses_even_after_success) ... ok
test_o6_revoked_after_authorize_before_effect (test_wsl_pf02_contract.ContractTests.test_o6_revoked_after_authorize_before_effect) ... ok
test_o6_simulated_crash_after_effect_restart_never_relaunches (test_wsl_pf02_contract.ContractTests.test_o6_simulated_crash_after_effect_restart_never_relaunches) ... ok
test_o6_verifier_refusal_no_effect (test_wsl_pf02_contract.ContractTests.test_o6_verifier_refusal_no_effect) ... ok
test_supervisor_does_not_claim_manifest_or_isolation_enforcement (test_wsl_pf02_contract.ContractTests.test_supervisor_does_not_claim_manifest_or_isolation_enforcement) ... ok
test_abi_incompatibility_and_missing_symbol_hold_before_read (test_wsl_pf02_diagnostic.InspectorTests.test_abi_incompatibility_and_missing_symbol_hold_before_read) ... ok
test_abort_profile_after_first_refusal (test_wsl_pf02_diagnostic.InspectorTests.test_abort_profile_after_first_refusal) ... ok
test_aggregate_read_limit_and_duplicate_path_refused (test_wsl_pf02_diagnostic.InspectorTests.test_aggregate_read_limit_and_duplicate_path_refused) ... ok
test_all_kernel_errors_hold_without_retry_or_fallback (test_wsl_pf02_diagnostic.InspectorTests.test_all_kernel_errors_hold_without_retry_or_fallback) ... ok
test_ancestor_replaced_during_read (test_wsl_pf02_diagnostic.InspectorTests.test_ancestor_replaced_during_read) ... ok
test_ancestor_symlink_refused_no_follow (test_wsl_pf02_diagnostic.InspectorTests.test_ancestor_symlink_refused_no_follow) ... ok
test_canonical_candidate_not_plan_and_no_closure (test_wsl_pf02_diagnostic.InspectorTests.test_canonical_candidate_not_plan_and_no_closure) ... ok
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
test_single_benign_native_openat2_private_fixture (test_wsl_pf02_diagnostic.InspectorTests.test_single_benign_native_openat2_private_fixture) ... skipped 'NOT_RUN: NZ-086 synthetic-only mandate'
test_unbound_and_stale_root_zero_resolution (test_wsl_pf02_diagnostic.InspectorTests.test_unbound_and_stale_root_zero_resolution) ... ok
test_unknown_alias_and_path_refused_without_fd_access (test_wsl_pf02_diagnostic.InspectorTests.test_unknown_alias_and_path_refused_without_fd_access) ... ok
test_wrong_elf_format_and_machine (test_wsl_pf02_diagnostic.InspectorTests.test_wrong_elf_format_and_machine) ... ok

----------------------------------------------------------------------
Ran 83 tests in 0.091s

OK (skipped=1)
POST-RUN HASHES
77eac10eb967c07843915884478bdc04f889cd7d9fb769894a67cb8752587779  tools/wsl_pf02_contract.py
c673adc683ea1ed85974b81be3a55566fd47c483b217b74ef8089a1448ac97ec  tools/wsl_pf02_diagnostic.py
37979ebc38ca15fe81346836c235c36ab9f8daee7f5c7bab66d675f2d38f40d1  tests/test_wsl_pf02_contract.py
f95e6d50fd3c930b16742678c5dd8e5cd15ed0c83787ff5d2e9fb22f78a66cd7  tests/test_wsl_pf02_diagnostic.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
SUITE_RETURN=0
```

Next independently authorized step: static review of this exact candidate, then separate qualification of authenticated diagnostic-only layout/perimeter evidence if feasible. No operational admission on the basis of this result.
