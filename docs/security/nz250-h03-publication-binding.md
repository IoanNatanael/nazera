# NZ250 — H03-F01 engineering publication binding

**GO_CANDIDATE_SYNTHETIC_SCOPED / HOLD_NATIVE_PUBLICATION_PRIMITIVE.**
Exact sole parent `9385e0b78f879e57ff9eb41f74e4527b13c818b9`, tree
`d0f813b8acbb2828da62b78df73ba27b7bfe6e0d`. Only safe_artifacts.py,
engineering_execution.py, the two authorized test modules and this report.
No change to authority/ledger/schema, lifecycle, Restricted policy, H07
receipt/consumer code, classic, NEXUS, main, CI, provider, PC, M130, native
processes, physical substrate or deployment.

## Verified root and candidate closure

Previously engineering_execution.publish wrote captured files under a temporary
stage and then performed a broad Path.rename to artifacts. ResultCapture.entries
retained stage-relative paths, so the exact H07 terminal inventory did not match
and could not be sealed. A raw rename does not establish a receipt or a safe
no-replace primitive. The prior NZ159 H03-16 negative is preserved as H03-16b.

- New engineering_publication is a single-use, exact live autonomous
  ResultCapture only (not classic, not retrospective). Matches folder/capture,
  mission/action/execution and current simulate/effect-used lease rechecked by
  existing authority, plus current checkpoint through the existing trusted
  autonomous store (running, not paused, inflight phase/action ID, execution ID,
  simulate kind). No new grants/checkpoint/registry and no new ledger writes.
  Wrong scope/checkpoint, closed/invalid/cross-capture and replay are refused.
- Authorized scoped stage is one exclusive randomly named directory under
  pinned action parent descriptor. Parent/capture directory identity and
  stage-directory descriptor/entry identity checked before and after bounded
  stage and final readback; fixed destination artifacts, no caller-chosen final
  path, no target replace/delete branch. Only the exact private primitive port
  could move the staged directory. _engineering_noreplace_port returns None
  on every shipped platform; Windows path with no pinned POSIX descriptor
  refuses. Both engineering run entrypoints retain Restricted guard first and
  independently refuse unavailable publication before simulator discovery/launch
  (run refuses before tool_sink); no physical API/substrate qualified here.
  No real rename/replace fallback exists in the candidate publication route.
- The only test port is the controlled fixture function fixture_noreplace:
  explicitly checks absence, exact stage descriptor and entry, then uses a
  private descriptor-relative rename to model a successful transfer. That
  separate check+rename is **not atomic** on a real concurrent host, is never
  installed in production, and is not offered as a physical implementation.
  Future trusted port must enforce actual no-replace and scoped identity at
  the effect boundary with independent fencing/STOP; no assertion of atomic
  OS source/STOP fence, hostile same-UID host protection, mount/rollback
  resistance, crash durability or physical ABI is made.
- Captured stage entries must equal the exact manifest set, with unchanged
  per-entry size, digest, dev/ino, one link, regular type, limits (32 files,
  8MiB each, 24MiB aggregate, bounded depth/path; existing H07 40-file and
  40MiB limits unchanged). Traverse actual pinned descriptors with exact
  immediate bounded inventory including missing/extra/empty directory
  refusal, check no symlink and type/identity before file open, bounded byte read,
  metadata/ctime/mtime/size/hash/identity before and after. No discovery-based
  attribution. After the port effect, exact staged inode now named artifacts,
  stage absent, same parent/capture and active lease/checkpoint, repeat exact
  pinned inventory/bytes verification. Only then replace the entire live
  capture entries mapping once, excluding old stage keys and mapping exact
  captured identities/hashes to final keys; other legitimate entries unchanged.
- Mark attempted before calling port. On any failure after possible effect
  (exception, mismatch, new/competing target, STOP/revocation, late verification,
  close error), cap.invalid sticky, no receipt/replay; do not delete, overwrite
  or roll back final/stage to pretend effect did not happen. Known owned
  pre-effect stage alone may be cleaned via descriptor-relative rmtree after
  checking its identity (never substituted stage). A pre-effect failure with
  unknown stage identity remains unconfirmed. Already-existing ledger
  finish_action rejects invalid capture, latches UNCERTAIN without evidence
  or diagnostic receipt; crash before terminal seal has no qualified receipt.
  No new lifecycle path is necessary. A physical capability cannot be inferred
  from synthetic rekeying or exact receipt alone.

## Tests and result

Linux isolated private temp; Python 3.13.5 -I -S -B, exact NZ250 baseline
imports and stubs, strict NZ214 descriptor guard used unchanged for audit and
negative/positive controls, selected only exact H03/H07 scope. Explicit actual
engineering_execution module permitted in place of its original inert stub,
engineering_runtime/models/native_registry blocked and replaced by
effect-denying stubs (NZ159 setup), inherited H07 fixture retains strict
external/lab/credential/network/subprocess denial. No actual source data or
real simulator; ordinary filesystem operations only inside synthetic private
fixtures, no physical no-replace primitive/ABI test. Compile+Git blob preflight.
25 H03 (17 historical including H03-16 revised positive, raw negative H03-16b
separate; 7 new H03-18..24), 18 H07 (15 historical intact, P01..03 new).
Original H03 positive/helper now explicitly creates a correct current synthetic
capture and mock port; historical source bounds, identity, zero partial
publication, same-handle, fd ownership, Restricted-denial assertions kept.
H03-18 competitor target retained, 19 uncaptured/extra/missing/empty directory,
20 identical-byte different inode and nonregular before open, 21 before/after
drift, 22 parent/final substitution, 23 effect-then-failure retained output
and no replay, 24 wrong lease/action checkpoint/scope, unavailable platform
incl hypothetical nonrestricted deny before effect and replay.
H07-P01 real anchored calculate receipt/consumer containing synthetically
published files, exact original receipt schema/terminal binding; P02 failure
after effect and distinct crash pre-finalization, no receipt/no download;
P03 STOP before/after possible effect, zero positive output/receipt authority.
For P01..03, actual calculate reservation/scope/checkpoint/EXECUTION and result
seal/consumer remain real; solely the fixture projection of an independently
rechecked calculate lease and checkpoint kind treats it as synthetic simulate
for publication, not a simulator grant, actual simulation receipt/authorization,
or mock ledger positive. H03-17 verifies Restricted denial unchanged.

Three explicitly scoped campaigns, not retries after failed tests and not
129 distinct tests: first implementation 43/43 exit0 25.308s; additional
static review tightened pre-open regular identity, path/inventory bounds, STOP
before effect and unqualified-platform no dispatch, then 43/43 exit0 25.192s;
second static refinement required actual current checkpoint action ID even for
same mission/execution and regression, then final exact 43/43 exit0 24.746s,
0 FAIL/ERROR/SKIP, 43 bodies entered once on final, 13 expected independent
guard denials per campaign, zero unintended/forbidden audits, 21/21 pre/post
SHA256 each, private dirs empty. No post-final-test source delta. No unrelated
INT, classic, provider or native campaign. No claim prior versions fully qualify
the final changes. Full final actual log and exact guard below; previous exact
log hashes and changed input digests retained separately.

```text
Python 3.13.5
run.log
GROUPS {'H03': 25, 'H07': 18}
Ran 43 tests in 25.308s
METHODS 43 PASS 43 FAIL 0 ERROR 0 SKIP 0
FORBIDDEN_AUDIT_ATTEMPTS 0 []
PRIVATE_TMP_REMAINING 0
H03_H07_SCOPED PASS
run-r1.log
GROUPS {'H03': 25, 'H07': 18}
Ran 43 tests in 25.192s
METHODS 43 PASS 43 FAIL 0 ERROR 0 SKIP 0
FORBIDDEN_AUDIT_ATTEMPTS 0 []
PRIVATE_TMP_REMAINING 0
H03_H07_SCOPED PASS
run-final.log
GROUPS {'H03': 25, 'H07': 18}
Ran 43 tests in 24.746s
METHODS 43 PASS 43 FAIL 0 ERROR 0 SKIP 0
FORBIDDEN_AUDIT_ATTEMPTS 0 []
PRIVATE_TMP_REMAINING 0
H03_H07_SCOPED PASS
78b8c81a048e25371a2d4e7c1c6ca4f69e6021e260a7953980f55c5495d48e7b  run.log
6cfa714649eb1f48b015590a85bbd46ebe1bd388d53be64c96ed46219e631717  run-r1.log
860c3c895d61ea21da6a27750ad6d13f4751dc64dcf276a4febe47f085e0eb81  run-final.log
FINAL
80da92ecba0f884a35c44545c11899eac5dd864e715bd3c95e48beeea4c55b88  source/autonomous_engine.py
6f53eb768e333846b31e1509c1a0c172b0d75023df543974c889e709380789ac  source/autonomous_tools.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  source/cle_budget.py
878450a49308be21f8543b9d54661b28ab09b2498d33c4a7df7bbaead9f30611  source/engineering_execution.py
091c071f1458c77b11b629cfd5d894d282c5cc70b0b6c1b2f81c36546d07ec0a  source/engineering_specs.py
d04f665a3d5416cddd5c62a735bc2c3e6d2cfc555f22e4bab02f5cffa7c1f8cb  source/evidence_integrity.py
528559f961b3bc3dee2ce740280598e31bced95f875c262d92a070df03605d2b  source/execution_authority.py
6c71ba0fa6a1927490cb6ed5560872aa3bcaee9c04bcd7ffc9b923ff78bcdd2b  source/experience_errors.py
e85577bafd8483344ac84d8127b8df97007b48eecdfc2e6a15c79b3eee217e40  source/experience_journal.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  source/identity.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  source/profile_guard.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  source/restricted_policy.py
08663ea9aaf02ef4070444c79e80be8f63740a742bb93113fe7b780b899b0a8c  source/runner_nz250.py
bb7476c14c480d2ecc26483ddbebef81d9fd52e202bace66cf46eebd67cf968e  source/safe_artifacts.py
f90506262849ab034a79865ceef1704a750dddb4bdee69f549626a7241bf0608  source/secure_http.py
5ddbd139deee0669dab0a9f66c38046b5f2a5bf7b8d399471bcdf716b99e3411  source/security_control.py
ed80e3eee7be96c008d515c9e680fa36753ea20c7e74ef49e24ad386eac1b425  source/security_state.py
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  source/stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  source/storage_paths.py
98b282f2ba99d64368b72996034f74b32df7df6cfb90621407179bda89afad5e  source/tests/test_artifact_provenance.py
70e8610c7797f21fcd67c3284b4305f83a10644aa0b074c0c7786137b0a4fe30  source/tests/test_engineering_publication_contract.py
PREVIOUS-CHANGED
pre.sha:878450a49308be21f8543b9d54661b28ab09b2498d33c4a7df7bbaead9f30611  source/engineering_execution.py
pre.sha:dd81548610a8100cf01a1887059758ec3af1b3f57d210edc8478616ec629d3b2  source/safe_artifacts.py
pre.sha:8b6d1166612cf0a96cf4a6b16b37bddb218f75fd8739eddf3debe62630789aec  source/tests/test_artifact_provenance.py
pre.sha:3e842ba15e2e0f7ed0c6c37f4512a69cddc0172ff18975c4083251cd0712d85b  source/tests/test_engineering_publication_contract.py
pre-r1.sha:878450a49308be21f8543b9d54661b28ab09b2498d33c4a7df7bbaead9f30611  source/engineering_execution.py
pre-r1.sha:cc8332472cd4e901838df00744342febd632fd1e7e839367505f885b06bad0d6  source/safe_artifacts.py
pre-r1.sha:582d15a05cf531b234078fec3735c9349d312ca05a54e2b0394ad31f88b5f0c3  source/tests/test_artifact_provenance.py
pre-r1.sha:0d606f261fd82178ec0f3678d71aad810004f2e052464d66bc54800e18df0d87  source/tests/test_engineering_publication_contract.py
CLEANUP

```

Final actual campaign log including exit and hash checks:

```text
POSITIVE_PASS real descriptor open/exclusive/link/replace/unlink
NEGATIVE_PASS exterior descriptor exterior_dir_fd
NEGATIVE_PASS closed descriptor invalid_dir_fd
NEGATIVE_PASS traversal unsafe_component
NEGATIVE_PASS multi-component unsafe_component
NEGATIVE_PASS symlink symlink_leaf
NEGATIVE_PASS contextless relative write unbound_relative_open
NEGATIVE_PASS exterior rename exterior_namespace
NEGATIVE_PASS exterior link exterior_namespace
NEGATIVE_PASS exterior cleanup exterior_namespace
NEGATIVE_PASS synthetic socket audit socket.connect
NEGATIVE_PASS synthetic subprocess audit subprocess.Popen
NEGATIVE_PASS synthetic credential audit credential_path
NEGATIVE_PASS synthetic exterior sqlite audit sqlite_exterior
PREFLIGHT_EXPECTED_DENIALS 13 [('preflight', 'exterior_dir_fd'), ('preflight', 'invalid_dir_fd'), ('preflight', 'unsafe_component'), ('preflight', 'unsafe_component'), ('preflight', 'symlink_leaf'), ('preflight', 'unbound_relative_open'), ('preflight', 'exterior_namespace'), ('preflight', 'exterior_namespace'), ('preflight', 'exterior_namespace'), ('preflight', 'socket.connect'), ('preflight', 'subprocess.Popen'), ('preflight', 'credential_path'), ('preflight', 'sqlite_exterior')]
GROUPS {'H03': 25, 'H07': 18}
PYTHON 3.13.5 (main, Aug 10 2026, 12:06:59) [GCC 14.2.0]
COLLECTED 43
test_common_source_reader_verifies_digest (test_engineering_publication_contract.EngineeringPublicationContract.test_common_source_reader_verifies_digest) ... ok
ORACLE test_common_source_reader_verifies_digest PASS entered 1 denied 0 relative_write 0
test_published_bytes_and_receipt_match (test_engineering_publication_contract.EngineeringPublicationContract.test_published_bytes_and_receipt_match) ... ok
ORACLE test_published_bytes_and_receipt_match PASS entered 1 denied 0 relative_write 1
test_reader_refusal_has_no_publication (test_engineering_publication_contract.EngineeringPublicationContract.test_reader_refusal_has_no_publication) ... ok
ORACLE test_reader_refusal_has_no_publication PASS entered 1 denied 0 relative_write 0
test_size_limit_has_no_publication (test_engineering_publication_contract.EngineeringPublicationContract.test_size_limit_has_no_publication) ... ok
ORACLE test_size_limit_has_no_publication PASS entered 1 denied 0 relative_write 0
test_h03_05_parent_substitution_uses_pinned_directory (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_05_parent_substitution_uses_pinned_directory) ... ok
ORACLE test_h03_05_parent_substitution_uses_pinned_directory PASS entered 1 denied 0 relative_write 0
test_h03_06_windows_parent_reparse_refused (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_06_windows_parent_reparse_refused) ... ok
ORACLE test_h03_06_windows_parent_reparse_refused PASS entered 1 denied 0 relative_write 0
test_h03_07_windows_leaf_wrong_final_path_refused (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_07_windows_leaf_wrong_final_path_refused) ... ok
ORACLE test_h03_07_windows_leaf_wrong_final_path_refused PASS entered 1 denied 0 relative_write 0
test_h03_08_same_windows_handle_no_reopen (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_08_same_windows_handle_no_reopen) ... ok
ORACLE test_h03_08_same_windows_handle_no_reopen PASS entered 1 denied 0 relative_write 0
test_h03_09_identity_and_ctime_drift_denied_publication (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_09_identity_and_ctime_drift_denied_publication) ... ok
ORACLE test_h03_09_identity_and_ctime_drift_denied_publication PASS entered 1 denied 0 relative_write 0
test_h03_10_hardlink_nonregular_denied (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_10_hardlink_nonregular_denied) ... ok
ORACLE test_h03_10_hardlink_nonregular_denied PASS entered 1 denied 0 relative_write 0
test_h03_11_growth_aggregate_bounds (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_11_growth_aggregate_bounds) ... ok
ORACLE test_h03_11_growth_aggregate_bounds PASS entered 1 denied 0 relative_write 1
test_h03_12_second_file_refusal_no_partial_final (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_12_second_file_refusal_no_partial_final) ... ok
ORACLE test_h03_12_second_file_refusal_no_partial_final PASS entered 1 denied 0 relative_write 1
test_h03_13_fdopen_failure_single_close_posix (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_13_fdopen_failure_single_close_posix) ... ok
ORACLE test_h03_13_fdopen_failure_single_close_posix PASS entered 1 denied 0 relative_write 0
test_h03_14_windows_parent_release_if_fdopen_fails (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_14_windows_parent_release_if_fdopen_fails) ... ok
ORACLE test_h03_14_windows_parent_release_if_fdopen_fails PASS entered 1 denied 0 relative_write 0
test_h03_15_h07_identity_and_ctime_preserved (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_15_h07_identity_and_ctime_preserved) ... ok
ORACLE test_h03_15_h07_identity_and_ctime_preserved PASS entered 1 denied 0 relative_write 0
test_h03_16_verified_staging_rekeys_capture (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_16_verified_staging_rekeys_capture) ... ok
ORACLE test_h03_16_verified_staging_rekeys_capture PASS entered 1 denied 0 relative_write 1
test_h03_16b_raw_rename_still_unattributed (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_16b_raw_rename_still_unattributed) ... ok
ORACLE test_h03_16b_raw_rename_still_unattributed PASS entered 1 denied 0 relative_write 1
test_h03_17_restricted_simulate_deny_before_effect (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_17_restricted_simulate_deny_before_effect) ... ok
ORACLE test_h03_17_restricted_simulate_deny_before_effect PASS entered 1 denied 0 relative_write 0
test_h03_18_competing_target_not_replaced (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_18_competing_target_not_replaced) ... ok
ORACLE test_h03_18_competing_target_not_replaced PASS entered 1 denied 0 relative_write 1
test_h03_19_uncaptured_extra_missing_and_empty_dir (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_19_uncaptured_extra_missing_and_empty_dir) ... ok
ORACLE test_h03_19_uncaptured_extra_missing_and_empty_dir PASS entered 1 denied 0 relative_write 4
test_h03_20_same_byte_replacement_inode_denied (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_20_same_byte_replacement_inode_denied) ... ok
ORACLE test_h03_20_same_byte_replacement_inode_denied PASS entered 1 denied 0 relative_write 2
test_h03_21_drift_before_and_after_effect (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_21_drift_before_and_after_effect) ... ok
ORACLE test_h03_21_drift_before_and_after_effect PASS entered 1 denied 0 relative_write 2
test_h03_22_parent_and_final_directory_substitution (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_22_parent_and_final_directory_substitution) ... ok
ORACLE test_h03_22_parent_and_final_directory_substitution PASS entered 1 denied 0 relative_write 2
test_h03_23_failure_after_effect_retains_output_and_no_replay (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_23_failure_after_effect_retains_output_and_no_replay) ... ok
ORACLE test_h03_23_failure_after_effect_retains_output_and_no_replay PASS entered 1 denied 0 relative_write 1
test_h03_24_scope_mismatch_platform_refusal_and_replay (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_24_scope_mismatch_platform_refusal_and_replay) ... ok
ORACLE test_h03_24_scope_mismatch_platform_refusal_and_replay PASS entered 1 denied 0 relative_write 1
test_h07_01_coherent_manifest_without_receipt_rejected (test_artifact_provenance.ProvenanceTests.test_h07_01_coherent_manifest_without_receipt_rejected) ... ok
ORACLE test_h07_01_coherent_manifest_without_receipt_rejected PASS entered 1 denied 0 relative_write 2
test_h07_02_cross_mission_execution_action_and_checkpoint_identity (test_artifact_provenance.ProvenanceTests.test_h07_02_cross_mission_execution_action_and_checkpoint_identity) ... ok
ORACLE test_h07_02_cross_mission_execution_action_and_checkpoint_identity PASS entered 1 denied 0 relative_write 5
test_h07_03_role_path_size_hash_summary_and_file_identity (test_artifact_provenance.ProvenanceTests.test_h07_03_role_path_size_hash_summary_and_file_identity) ... ok
ORACLE test_h07_03_role_path_size_hash_summary_and_file_identity PASS entered 1 denied 0 relative_write 3
test_h07_04_failed_and_uncertain_diagnostic_only (test_artifact_provenance.ProvenanceTests.test_h07_04_failed_and_uncertain_diagnostic_only) ... ok
ORACLE test_h07_04_failed_and_uncertain_diagnostic_only PASS entered 1 denied 0 relative_write 5
test_h07_05_live_capture_crash_pre_finalize_and_preexisting (test_artifact_provenance.ProvenanceTests.test_h07_05_live_capture_crash_pre_finalize_and_preexisting) ... ok
ORACLE test_h07_05_live_capture_crash_pre_finalize_and_preexisting PASS entered 1 denied 0 relative_write 3
test_h07_06_partial_restore_and_unattributed_file (test_artifact_provenance.ProvenanceTests.test_h07_06_partial_restore_and_unattributed_file) ... ok
ORACLE test_h07_06_partial_restore_and_unattributed_file PASS entered 1 denied 0 relative_write 5
test_h07_07_legacy_terminal_and_anchor_inconsistent (test_artifact_provenance.ProvenanceTests.test_h07_07_legacy_terminal_and_anchor_inconsistent) ... ok
ORACLE test_h07_07_legacy_terminal_and_anchor_inconsistent PASS entered 1 denied 0 relative_write 3
test_h07_08_positive_consume_inspect_review_report_and_download (test_artifact_provenance.ProvenanceTests.test_h07_08_positive_consume_inspect_review_report_and_download) ... ok
ORACLE test_h07_08_positive_consume_inspect_review_report_and_download PASS entered 1 denied 0 relative_write 9
test_h07_09_forged_review_finish_lab_and_inspect_no_effect (test_artifact_provenance.ProvenanceTests.test_h07_09_forged_review_finish_lab_and_inspect_no_effect) ... ok
ORACLE test_h07_09_forged_review_finish_lab_and_inspect_no_effect PASS entered 1 denied 0 relative_write 3
test_h07_10_commit_rollback_no_receipt_crossref_gate_preserved (test_artifact_provenance.ProvenanceTests.test_h07_10_commit_rollback_no_receipt_crossref_gate_preserved) ... ok
ORACLE test_h07_10_commit_rollback_no_receipt_crossref_gate_preserved PASS entered 1 denied 0 relative_write 3
test_h07_11_unconfirmed_success_and_review_not_in_context (test_artifact_provenance.ProvenanceTests.test_h07_11_unconfirmed_success_and_review_not_in_context) ... ok
ORACLE test_h07_11_unconfirmed_success_and_review_not_in_context PASS entered 1 denied 0 relative_write 2
test_h07_12_arbitrary_kind_and_event_payload_never_projected (test_artifact_provenance.ProvenanceTests.test_h07_12_arbitrary_kind_and_event_payload_never_projected) ... ok
ORACLE test_h07_12_arbitrary_kind_and_event_payload_never_projected PASS entered 1 denied 0 relative_write 1
test_h07_13_report_invalid_absent_or_dependency_missing_consistent (test_artifact_provenance.ProvenanceTests.test_h07_13_report_invalid_absent_or_dependency_missing_consistent) ... ok
ORACLE test_h07_13_report_invalid_absent_or_dependency_missing_consistent PASS entered 1 denied 0 relative_write 5
test_h07_14_valid_report_independent_of_legacy_diagnostic (test_artifact_provenance.ProvenanceTests.test_h07_14_valid_report_independent_of_legacy_diagnostic) ... ok
ORACLE test_h07_14_valid_report_independent_of_legacy_diagnostic PASS entered 1 denied 0 relative_write 6
test_h07_15_qualified_context_and_public_start_pause (test_artifact_provenance.ProvenanceTests.test_h07_15_qualified_context_and_public_start_pause) ... ok
ORACLE test_h07_15_qualified_context_and_public_start_pause PASS entered 1 denied 0 relative_write 6
test_h07_p01_exact_publication_receipt_and_consumer (test_artifact_provenance.ProvenanceTests.test_h07_p01_exact_publication_receipt_and_consumer) ... ok
ORACLE test_h07_p01_exact_publication_receipt_and_consumer PASS entered 1 denied 0 relative_write 4
test_h07_p02_uncertain_publication_and_crash_no_receipt (test_artifact_provenance.ProvenanceTests.test_h07_p02_uncertain_publication_and_crash_no_receipt) ... ok
ORACLE test_h07_p02_uncertain_publication_and_crash_no_receipt PASS entered 1 denied 0 relative_write 7
test_h07_p03_stop_before_and_after_possible_publication_no_receipt (test_artifact_provenance.ProvenanceTests.test_h07_p03_stop_before_and_after_possible_publication_no_receipt) ... ok
ORACLE test_h07_p03_stop_before_and_after_possible_publication_no_receipt PASS entered 1 denied 0 relative_write 7

----------------------------------------------------------------------
Ran 43 tests in 24.746s

OK
METHODS 43 PASS 43 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 43 ['test_common_source_reader_verifies_digest', 'test_published_bytes_and_receipt_match', 'test_reader_refusal_has_no_publication', 'test_size_limit_has_no_publication', 'test_h03_05_parent_substitution_uses_pinned_directory', 'test_h03_06_windows_parent_reparse_refused', 'test_h03_07_windows_leaf_wrong_final_path_refused', 'test_h03_08_same_windows_handle_no_reopen', 'test_h03_09_identity_and_ctime_drift_denied_publication', 'test_h03_10_hardlink_nonregular_denied', 'test_h03_11_growth_aggregate_bounds', 'test_h03_12_second_file_refusal_no_partial_final', 'test_h03_13_fdopen_failure_single_close_posix', 'test_h03_14_windows_parent_release_if_fdopen_fails', 'test_h03_15_h07_identity_and_ctime_preserved', 'test_h03_16_verified_staging_rekeys_capture', 'test_h03_16b_raw_rename_still_unattributed', 'test_h03_17_restricted_simulate_deny_before_effect', 'test_h03_18_competing_target_not_replaced', 'test_h03_19_uncaptured_extra_missing_and_empty_dir', 'test_h03_20_same_byte_replacement_inode_denied', 'test_h03_21_drift_before_and_after_effect', 'test_h03_22_parent_and_final_directory_substitution', 'test_h03_23_failure_after_effect_retains_output_and_no_replay', 'test_h03_24_scope_mismatch_platform_refusal_and_replay', 'test_h07_01_coherent_manifest_without_receipt_rejected', 'test_h07_02_cross_mission_execution_action_and_checkpoint_identity', 'test_h07_03_role_path_size_hash_summary_and_file_identity', 'test_h07_04_failed_and_uncertain_diagnostic_only', 'test_h07_05_live_capture_crash_pre_finalize_and_preexisting', 'test_h07_06_partial_restore_and_unattributed_file', 'test_h07_07_legacy_terminal_and_anchor_inconsistent', 'test_h07_08_positive_consume_inspect_review_report_and_download', 'test_h07_09_forged_review_finish_lab_and_inspect_no_effect', 'test_h07_10_commit_rollback_no_receipt_crossref_gate_preserved', 'test_h07_11_unconfirmed_success_and_review_not_in_context', 'test_h07_12_arbitrary_kind_and_event_payload_never_projected', 'test_h07_13_report_invalid_absent_or_dependency_missing_consistent', 'test_h07_14_valid_report_independent_of_legacy_diagnostic', 'test_h07_15_qualified_context_and_public_start_pause', 'test_h07_p01_exact_publication_receipt_and_consumer', 'test_h07_p02_uncertain_publication_and_crash_no_receipt', 'test_h07_p03_stop_before_and_after_possible_publication_no_receipt']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
EXACT_CALL_CONTEXT_CLEARED True
PRIVATE_TMP_REMAINING 0
H03_H07_SCOPED PASS
TEST_EXIT=0
source/autonomous_engine.py: OK
source/autonomous_tools.py: OK
source/cle_budget.py: OK
source/engineering_execution.py: OK
source/engineering_specs.py: OK
source/evidence_integrity.py: OK
source/execution_authority.py: OK
source/experience_errors.py: OK
source/experience_journal.py: OK
source/identity.py: OK
source/profile_guard.py: OK
source/restricted_policy.py: OK
source/runner_nz250.py: OK
source/safe_artifacts.py: OK
source/secure_http.py: OK
source/security_control.py: OK
source/security_state.py: OK
source/stop_signal.py: OK
source/storage_paths.py: OK
source/tests/test_artifact_provenance.py: OK
source/tests/test_engineering_publication_contract.py: OK
HASH_EXIT=0

```

Exact isolated runner (ephemeral, no runtime integration). Stage the exact
sources named above to private Linux temp source tree; use separate owner-only
TMPDIR; from staged source cwd run
`env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 HOME="$PRIVATE" TMPDIR="$PRIVATE" /usr/bin/python3 -I -S -B runner_nz250.py`.

```python
"""NZ214: one offline INT campaign, exact-call POSIX descriptor guard.

This is a trusted synthetic qualification harness, not a hostile-code sandbox.
Run only with the exact staged NZ174 files and an empty, private TMPDIR.
"""
import os
import sys
import stat
import unittest
import socket
import subprocess
from collections import Counter
from contextvars import ContextVar
from pathlib import Path
from urllib.parse import urlsplit, unquote
from importlib.abc import MetaPathFinder

NODE_PRELOAD = r"""
'use strict';
const Module = require('node:module');
const load = Module._load;
const built = process.getBuiltinModule.bind(process);
const allowed = new Set(['node:fs','node:vm','node:assert/strict']);
const main = process.argv[1];
const denied = [];
function refuse(kind) { denied.push(kind); throw Error('NZ214 denied '+kind); }
Module._load = function(request, parent, isMain) {
  if (!(allowed.has(request) || (isMain && request === main))) refuse('module');
  return load.apply(this, arguments);
};
process.getBuiltinModule = function(name) {
  if (!allowed.has(name)) refuse('builtin');
  return built(name);
};
globalThis.fetch = () => refuse('fetch');
process.on('exit', () => {
  console.error('NODE_FORBIDDEN_ATTEMPTS', denied.length, JSON.stringify(denied));
  if (denied.length) process.exitCode = 1;
});
"""

if sys.argv[1:] == ["--emit-node-guard"]:
    print(NODE_PRELOAD.strip())
    raise SystemExit(0)

work = Path.cwd().resolve()
private = Path(os.environ["TMPDIR"]).resolve(strict=True)
if not private.is_dir() or private.stat().st_uid != os.getuid() or private.stat().st_mode & 0o077:
    raise SystemExit("private TMPDIR required")
if private == work or private.is_relative_to(work) or work.is_relative_to(private):
    raise SystemExit("separate source and private fixture required")
sys.path.insert(0,str(work)); sys.path.insert(0,str(work/"tests"))
sys.dont_write_bytecode = True

DENIED_MODULES = frozenset({
    "credentials","cle_active_profile","learning_host","engineering_runtime","engineering_models","native_registry","intelligence_lab",
    "external_providers","capacity","tool_ecosystem","specialist_tools","semantic_memory","data_engine","engine","benchmark_policy","quotas",
    "export_guard","gemini_api","research_tools","python_lab",
})
DENIED_PARTS = frozenset({"credentials.py",".env",".aws",".ssh"})
WRITE = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
CLOEXEC = getattr(os,"O_CLOEXEC",0)
current = "preflight"
blocked = []
accepted = Counter()
permit = ContextVar("nz214_exact_open",default=None)
real_open = os.open


def deny(code):
    blocked.append((current,code))
    raise PermissionError("NZ214 denied "+code)


class DenyEffects(MetaPathFinder):
    def find_spec(self,fullname,path=None,target=None):
        if fullname.split(".")[0] in DENIED_MODULES:
            blocked.append((current,"import:"+fullname.split(".")[0]))
            raise ImportError("Forbidden effect module")


def safe_component(name):
    if (type(name) is not str or not name or name in (".","..") or "/" in name
            or "\\" in name or ":" in name or name.endswith((" ","."))
            or any(ord(c)<32 or 127<=ord(c)<=159 for c in name)
            or name in DENIED_PARTS):
        deny("unsafe_component")
    return name


def info_key(st):
    return st.st_dev,st.st_ino,stat.S_IFMT(st.st_mode)


def pinned_directory(fd):
    if type(fd) is not int or fd<0:
        deny("invalid_dir_fd")
    try:
        info=os.fstat(fd)
        named=os.readlink("/proc/self/fd/"+str(fd))
        p=Path(named)
        if not p.is_absolute() or ".." in p.parts or named.endswith(" (deleted)"):
            deny("unresolved_dir_fd")
        if not stat.S_ISDIR(info.st_mode) or p.resolve(strict=True)!=p:
            deny("not_pinned_directory")
        actual=p.lstat()
        if info_key(info)!=info_key(actual):
            deny("descriptor_identity")
        if any(part in DENIED_PARTS for part in p.parts):
            deny("credential_path")
        return p,info_key(info)
    except PermissionError:
        raise
    except (OSError,ValueError,TypeError):
        deny("invalid_dir_fd")


def child(path,fd):
    name=safe_component(os.fsdecode(path))
    parent,key=pinned_directory(fd)
    return parent/name,parent,key


def inspect_leaf(path):
    try:
        return path.lstat()
    except FileNotFoundError:
        return None


def inspect_child(path,fd,flags):
    target,parent,key=child(path,fd)
    leaf=inspect_leaf(target)
    inside=parent.is_relative_to(private)
    # _directory pins '/' then the existing ancestors of TMPDIR. No other
    # exterior relative access; this narrow read-only directory walk cannot
    # publish data or inspect an unrelated directory.
    ancestor=(private.is_relative_to(target)
              and private.is_relative_to(parent)
              and not flags & WRITE
              and flags & os.O_DIRECTORY and flags & os.O_NOFOLLOW
              and leaf is not None and stat.S_ISDIR(leaf.st_mode))
    if not inside and not ancestor:
        deny("exterior_dir_fd")
    if leaf is not None:
        if stat.S_ISLNK(leaf.st_mode):
            deny("symlink_leaf")
        if flags & WRITE and (not stat.S_ISREG(leaf.st_mode) or leaf.st_nlink!=1):
            deny("unsafe_write_leaf")
        if not (stat.S_ISDIR(leaf.st_mode) or stat.S_ISREG(leaf.st_mode)):
            deny("unsafe_open_leaf")
    return target,key


def guarded_open(path,flags,mode=0o777,*,dir_fd=None):
    if dir_fd is None:
        return real_open(path,flags,mode)
    name=os.fsdecode(path)
    target,key=inspect_child(name,dir_fd,flags)
    if permit.get() is not None:
        deny("nested_open_permit")
    claim={"name":name,"flags":flags & ~CLOEXEC,"fd":dir_fd,
           "target":target,"key":key,"consumed":False}
    token=permit.set(claim)
    try:
        # Keep the actual original dir_fd call, not a pathname substitute.
        result=real_open(path,flags,mode,dir_fd=dir_fd)
        if not claim["consumed"]:
            os.close(result)
            deny("missing_open_audit")
        return result
    finally:
        permit.reset(token)


def absolute_path(path,*,namespace=False):
    p=Path(os.fsdecode(path))
    if not p.is_absolute() or ".." in p.parts:
        deny("unbound_relative_path")
    if any(part in DENIED_PARTS for part in p.parts):
        deny("credential_path")
    if (p.parent.resolve()!=p.parent if namespace else p.resolve()!=p):
        deny("symlink_path")
    return p


def namespace_path(path,fd,op):
    if fd is None or fd==-1:
        target=absolute_path(path,namespace=True)
        parent=target.parent
    else:
        target,parent,_=child(path,fd)
    leaf=inspect_leaf(target)
    if not parent.is_relative_to(private):
        # The real artifact walk attempts mkdir on already existing ancestors
        # and handles EEXIST. Only that exact existing directory is admissible.
        if (op=="mkdir" and private.is_relative_to(target)
                and private.is_relative_to(parent) and leaf is not None
                and stat.S_ISDIR(leaf.st_mode)):
            return target
        deny("exterior_namespace")
    if leaf is not None and stat.S_ISLNK(leaf.st_mode) and op!="remove":
        deny("symlink_namespace")
    return target


def audit(event,args):
    if event=="sqlite3.connect":
        value=str(args[0]); name=unquote(urlsplit(value).path) if value.startswith("file:") else value
        p=absolute_path(name)
        if not p.is_relative_to(private):
            deny("sqlite_exterior")
    elif event.startswith("socket.") or event in {
            "subprocess.Popen","os.system","os.exec","os.posix_spawn","os.fork",
            "os.forkpty","ctypes.dlopen","os.startfile"}:
        deny(event)
    elif event=="open" and isinstance(args[0],(str,bytes,os.PathLike)):
        path,mode,flags=args
        n=os.fsdecode(path); flags=flags or 0
        claim=permit.get()
        if claim is not None:
            if (claim["consumed"] or n!=claim["name"] or flags & ~CLOEXEC!=claim["flags"]
                    or mode is not None):
                deny("open_permit_mismatch")
            target,key=inspect_child(n,claim["fd"],flags)
            if (target,key)!=(claim["target"],claim["key"]):
                deny("open_identity_drift")
            claim["consumed"]=True
            accepted[(current,"relative_write" if flags & WRITE else "relative_read")]+=1
        else:
            p=Path(n)
            if any(part in DENIED_PARTS for part in p.parts):
                deny("credential_path")
            if not p.is_absolute():
                deny("unbound_relative_open")
            if flags & WRITE:
                p=absolute_path(n)
                if not p.is_relative_to(private):
                    deny("exterior_write")
    elif event in ("os.mkdir","os.remove","os.rmdir"):
        fd=args[-1]
        op={"os.mkdir":"mkdir","os.remove":"remove","os.rmdir":"rmdir"}[event]
        namespace_path(args[0],fd,op)
        accepted[(current,event)]+=1
    elif event in ("os.rename","os.link"):
        src=namespace_path(args[0],args[2],event)
        dst=namespace_path(args[1],args[3],event)
        if event=="os.link":
            st=inspect_leaf(src)
            if st is None or not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or inspect_leaf(dst) is not None:
                deny("unsafe_link")
        accepted[(current,event)]+=1
    elif event=="os.symlink":
        # Negative control fixture is made BEFORE installing the hook. No
        # campaign symlink creation or arbitrary redirection is authorized.
        deny("symlink_creation")
    elif event in ("os.chmod","os.chown","os.truncate"):
        p=namespace_path(args[0],args[-1] if event!="os.truncate" else None,event)
        if not p.is_relative_to(private):
            deny("exterior_metadata")


# Prepare a private, harmless symlink-negative fixture before installing hooks.
probe=private/"nz214-guard-probe";probe.mkdir(mode=0o700)
(probe/"target").write_bytes(b"fixture")
(probe/"linked").symlink_to(probe/"target")

sys.meta_path.insert(0,DenyEffects())
sys.addaudithook(audit)
os.open=guarded_open


def expect_denial(name,call,code):
    before=len(blocked)
    try:
        call()
    except PermissionError as exc:
        if str(exc)!="NZ214 denied "+code:
            raise AssertionError("wrong denial "+name) from None
    else:
        raise AssertionError("negative control permitted "+name)
    if len(blocked)!=before+1 or permit.get() is not None:
        raise AssertionError("negative control count/context "+name)
    print("NEGATIVE_PASS",name,code,flush=True)


def preflight():
    fd=os.open(probe,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    exterior=os.open(work,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    closed=os.open(probe,os.O_RDONLY|os.O_DIRECTORY);os.close(closed)
    try:
        flags=os.O_WRONLY|os.O_CREAT|os.O_EXCL
        created=os.open("stage",flags,0o600,dir_fd=fd)
        try:
            os.write(created,b"preflight")
        finally:
            os.close(created)
        try:
            os.open("stage",flags,0o600,dir_fd=fd)
        except FileExistsError:
            pass
        else:
            raise AssertionError("exclusive original call was not preserved")
        assert permit.get() is None
        os.link("stage","published",src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
        os.unlink("stage",dir_fd=fd)
        os.replace("published","renamed",src_dir_fd=fd,dst_dir_fd=fd)
        assert (probe/"renamed").read_bytes()==b"preflight"
        print("POSITIVE_PASS real descriptor open/exclusive/link/replace/unlink",flush=True)
        expect_denial("exterior descriptor",lambda:os.open("forbidden",flags,0o600,dir_fd=exterior),"exterior_dir_fd")
        expect_denial("closed descriptor",lambda:os.open("bad",flags,0o600,dir_fd=closed),"invalid_dir_fd")
        expect_denial("traversal",lambda:os.open("../escape",flags,0o600,dir_fd=fd),"unsafe_component")
        expect_denial("multi-component",lambda:os.open("a/b",flags,0o600,dir_fd=fd),"unsafe_component")
        expect_denial("symlink",lambda:os.open("linked",os.O_RDONLY,dir_fd=fd),"symlink_leaf")
        expect_denial("contextless relative write",lambda:real_open("bypass",flags,0o600,dir_fd=fd),"unbound_relative_open")
        expect_denial("exterior rename",lambda:os.replace("renamed","outside",src_dir_fd=fd,dst_dir_fd=exterior),"exterior_namespace")
        expect_denial("exterior link",lambda:os.link("renamed","outside",src_dir_fd=fd,dst_dir_fd=exterior),"exterior_namespace")
        expect_denial("exterior cleanup",lambda:os.unlink("outside",dir_fd=exterior),"exterior_namespace")
        expect_denial("synthetic socket audit",lambda:sys.audit("socket.connect",None,None),"socket.connect")
        expect_denial("synthetic subprocess audit",lambda:sys.audit("subprocess.Popen",None,None,None,None),"subprocess.Popen")
        expect_denial("synthetic credential audit",lambda:sys.audit("open",str(probe/".env"),None,0),"credential_path")
        expect_denial("synthetic exterior sqlite audit",lambda:sys.audit("sqlite3.connect",str(work/"outside.sqlite")),"sqlite_exterior")
        assert not (work/"forbidden").exists() and not (work/"outside").exists()
        assert (probe/"target").read_bytes()==b"fixture"
    finally:
        os.close(fd);os.close(exterior)
        for p in (probe/"renamed",probe/"linked",probe/"target"):
            p.unlink(missing_ok=True)
        probe.rmdir()
    assert permit.get() is None and not probe.exists()
    print("PREFLIGHT_EXPECTED_DENIALS",len(blocked),blocked,flush=True)


try:
    preflight()
except BaseException:
    print("PREFLIGHT_FAILED",len(blocked),blocked,flush=True)
    raise
blocked.clear()
current="import_and_collect"
# NZ159 real source reader and publication module only; all native effect ports inert.
from types import ModuleType
class EngineeringFailure(Exception):
    def __init__(self,code,detail=None):
        self.code=code;self.detail=detail
        super().__init__(code)
def forbidden(*args,**kw):
    blocked.append((current,"native_or_registry_port"))
    raise AssertionError("Forbidden native or registry effect")
runtime=ModuleType("engineering_runtime")
runtime.EngineeringFailure=EngineeringFailure
runtime.catalog=runtime.discover=runtime.Runner=forbidden
models=ModuleType("engineering_models");models.run=forbidden
registry=ModuleType("native_registry");registry.approved=forbidden
export=ModuleType("export_guard");export.checked_bytes=lambda b:b
export.checked_text=lambda s:s;export.diagnostic=str;export.permitted=lambda b:True
sys.modules.update(engineering_runtime=runtime,engineering_models=models,native_registry=registry,export_guard=export)
import test_engineering_publication_contract as h03
import test_artifact_provenance as provenance
entered=[]
def profile(frame,event,arg):
    if (event=="call" and frame.f_code.co_filename in (
           str(work/"tests/test_engineering_publication_contract.py"),
           str(work/"tests/test_artifact_provenance.py"))
            and frame.f_code.co_name.startswith("test_")):
        entered.append(frame.f_code.co_name)

class PerOracle(unittest.TextTestResult):
    def startTest(self,test):
        global current
        current=test._testMethodName
        super().startTest(test)
    def stopTest(self,test):
        global current
        name=test._testMethodName
        status=("ERROR" if any(t is test for t,_ in self.errors) else
                "FAIL" if any(t is test for t,_ in self.failures) else
                "SKIP" if any(t is test for t,_ in self.skipped) else "PASS")
        print("ORACLE",name,status,"entered",entered.count(name),
              "denied",sum(1 for n,_ in blocked if n==name),
              "relative_write",accepted[(name,"relative_write")],flush=True)
        current="between_oracles"
        super().stopTest(test)


loader=unittest.defaultTestLoader
groups={
 "H03":unittest.TestSuite([loader.loadTestsFromTestCase(h03.EngineeringPublicationContract),
    unittest.TestSuite(h03.ExtendedPublicationContract(n) for n in loader.getTestCaseNames(h03.ExtendedPublicationContract) if n.startswith("test_h03_"))]),
 "H07":unittest.TestSuite(provenance.ProvenanceTests(n) for n in loader.getTestCaseNames(provenance.ProvenanceTests) if n.startswith("test_h07_"))
}
print("GROUPS",{k:v.countTestCases() for k,v in groups.items()},flush=True)
suite=unittest.TestSuite(groups.values())
print("PYTHON",sys.version.replace("\n"," "),flush=True)
print("COLLECTED",suite.countTestCases(),flush=True)
if suite.countTestCases()!=43 or blocked:
    raise SystemExit("pre-campaign collection/guard mismatch")
sys.setprofile(profile)
try:
    result=unittest.TextTestRunner(verbosity=2,resultclass=PerOracle).run(suite)
finally:
    sys.setprofile(None)
    os.open=real_open
print("METHODS",result.testsRun,"PASS",result.testsRun-len(result.failures)-len(result.errors)-len(result.skipped),
      "FAIL",len(result.failures),"ERROR",len(result.errors),"SKIP",len(result.skipped))
print("BODIES_ENTERED",len(entered),entered)
print("FORBIDDEN_AUDIT_ATTEMPTS",len(blocked),blocked)
print("EXACT_CALL_CONTEXT_CLEARED",permit.get() is None)
print("PRIVATE_TMP_REMAINING",len(list(private.iterdir())))
print("H03_H07_SCOPED", "PASS" if result.wasSuccessful() and not blocked else "NOT_QUALIFIED")
raise SystemExit(0 if result.wasSuccessful() and len(entered)==43 and len(set(entered))==43
                 and not blocked and not result.skipped and permit.get() is None
                 and not list(private.iterdir()) else 1)
```

**HOLD:** physical atomic scoped no-replace/source identity and STOP effect
fencing, native admission, physical interruption/termination and bounded STOP
persistence remain unqualified. Product no native publication path is enabled.
Learning OFF · Restricted · Free-only.
