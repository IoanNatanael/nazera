# Selected READY_ONLY fixture HTTP boundary

Status: bounded socketless fixture only. No UI, consent issuance, listener, launcher, START, operational grant, real root, provider/model, payment or execution. Learning OFF; Restricted; Free-only; Decision2 OFF.

## Canonical contract

* Private authenticated POST `/api/projects/{p}/conversations/{c}/mission-preparation`, exact lowercase 32hex identifiers, no query/path variants. Only exact UTF-8 JSON object `{"consent_handle":"<independently preissued lowercase 32hex approval_id>"}`, maximum 256 bytes. Strict Host/Origin/token checks, exact single Content-Type and canonical positive length, no transfer/content encoding, Expect, duplicates, unknown or missing fields, no goal/path/revision/mid/flags from browser. No handle returned or minted.
* Private bodyless GET `/api/projects/{p}/conversations/{c}/mission-preparation/{mid}` (exact content length absent or literal 0; no body framing/content type). Manual read of original association only. Neither endpoint discovers a mission, owner, root or permit using the request.
* Trusted fixture supplies the existing exact handoff Binding and separately **already independently approved** ReadPermit pointer via server._project_mission_handoff_read_permit. Pointer alone is not authority: existing handoff owner must independently approve and freshly observe that exact permit, selected scope, registered pin, root/exclusions, session/STOP and expiry. The permit is independently issued before POST from the approved immutable claim parameters, never issued or renewed from a response. Read-only binding also supported. Static pair/mid comparison against captured exact pointers before any owner method, selected data or IO. Wrong pair/mid receives neutral 404; invalid handle/binding/permit/mode/STOP/token/closing/C orphan receive fixed denial. The orphan read pointer participates in sticky READY_ONLY classification; never allows a global/C lookup. Existing legacy P/C/D routes and STOP/pair authority unchanged. No new marker.
* POST validates current approval and separate permit via existing handoff checks before invocation, verifies same exact claim as calculated from existing approved parameters, then denial-only lock/weakset records attempted exact registered pin (or already spent owner) for the fixture lifetime. At most one prepare_ready invocation even when the invoked method returns HOLD before consent consumption. Actual one-use consent and durable host claim are still the independent authority/one-shot layer; no new grant/DB/schema/writer. After invocation ANY HOLD/exception/malformed result/lost export/readback/token/STOP produces HTTP503 fixed `{"error":"HOLD_DENIED","outcome":"UNCERTAIN"}` if wire available, no positive success or retry. A lost/truncated wire is uncertain, not a second response. No repair, alternate target or cleanup.
* Exact HTTP200 only for typed READY / HOLD_NOT_STARTED, operational_authority literally false, captured p/c/mid/revision, mode demo, exact integer zero steps/local/cloud/tool. Canonical compact ASCII JSON <=4096 bytes; no goal/digest/root/file/handle/token/error details in receipt. Bool/int substitutions rejected. Existing export boundary followed by post-export success200-only fence. POST uses narrow read-only verify_current_ready reusing old approved approval/read permit, original exact current selected revision+draft digest/root, actual protected anchor/association, held file identity+size+digest and positive reader exit, final current owner/session/STOP. No second prepare or write. Any post-export drift makes POST uncertain. GET uses existing historical read_ready, twice (before and after export), with exact current read permit and matching receipt bytes; draft edits at later revision do not deny the historical association. GET failure yields neutral HOLD, no possible mutation. Receipt is only valid on complete positive wire; no proof of atomic future admission, physical native file/DB atomicity or real consent principal. 
* App dispatches these two exact routes before generic owner projection, after original Host/Origin/token/auth check. The original exporter still runs; new route uses fixed generic HOLD on refused GET export, or UNCERTAIN for possible POST effect. Existing legacy and C fences remain sticky; STOP handled before ordinary dispatch. No real listener or profile startup.

## Actual verification

Linux nonroot UID1000, Python 3.12.16 and SQLite 3.55.0; umask0077, isolated -I -S -B, empty environment except disposable HOME/TMPDIR/RSA_DATA/restricted policy/locale, 55s process bound. Audit installed before product import, blocks sockets/process/native/credentials/real engine/model/provider access and restricts writes and SQLite to exact temporary fixture; existing standard-library ctypes/SQLite preload only for fixture owner. Actual NZ491 JourneyTests owner, actual protected Store/HostConnection and actual POSIX mission.md; H02 fake socket Handler, specific synthetic checked_bytes/text/export seam (no credential lookup). Actual collision, saved revision drift during export, file tamper, token rotation+STOP during export, lost wire and no replay after possible effect, exact hostile input no owner/content/IO, distinct preissued permit and strict typed receipt tested. Initial 10/10 and final 10/10; original NZ491 journey 10/10, NZ490 host 10/10, original read/parser 20/20, draft 8/8, goal HTTP 8/8 separate. Goal HTTP first selector miss (no test entered), then 7/8 due absent staged static/index.html; staged the verified original unchanged blob and fresh 8/8. All raw outcomes preserved, audit denials 0. No old test source changes; listener-based test_http.py and broader I6/B467 campaigns NOT_RUN. Independent reproduction pending.

Raw SHA256 and transcripts below (only disposable staging path redacted).

- raw1: 0e38dcea77d53e0e44ef0831754bf9c64051a22a3f154c43dbe6b211d3c556c6

- final: 8f7cd88008f9378b089c4d75b8bcfbb3d311a936b534a1c8e64307e4294d7639

- journey: 5c8094934eb9d49126e7c4dc041e41acf81b461fbfb6a85cb9e4985e1698c78c

- host: 5b8288201b4d9a0696ead73e560f6ceb2fd2849e4f94be1337b9ee3ef2966f97

- read: 255462145565dafc063bea16da7d40ae7a4c9fca9d9eb2e6750062f24e5041d2

- draft: 554fa0a45e9f76776f462f0ddab3f572f68663105714616942850e529abb20df

- goalhttp: 33263a386e9f57cdc6cad8687a028dbbe52c2170beb4154740e18bf148f766df

- goalhttp2: 466c74f04f3a156349f7026456052da6768c6a4827ebb1016b2666c28798c310

- goalhttp3: c4dba2400509f29905042b20feef8d40b24f0e484b2685a397fa2723deb228a9

### raw1

```text
test_actual_collision_then_no_replay (test_project_mission_handoff_http.HTTPTests.test_actual_collision_then_no_replay) ... ok
test_actual_post_get_and_exact_wire (test_project_mission_handoff_http.HTTPTests.test_actual_post_get_and_exact_wire) ... ok
test_canonical_parser_framing_body_and_auth (test_project_mission_handoff_http.HTTPTests.test_canonical_parser_framing_body_and_auth) ... ok
test_export_refusal_after_actual_effect (test_project_mission_handoff_http.HTTPTests.test_export_refusal_after_actual_effect) ... ok
test_hold_after_invocation_never_repeat_even_no_effect (test_project_mission_handoff_http.HTTPTests.test_hold_after_invocation_never_repeat_even_no_effect) ... ok
test_independent_permit_required_and_owner_stale (test_project_mission_handoff_http.HTTPTests.test_independent_permit_required_and_owner_stale) ... ok
test_lost_wire_and_sticky_legacy_fences (test_project_mission_handoff_http.HTTPTests.test_lost_wire_and_sticky_legacy_fences) ... ok
test_mismatched_pair_mid_handle_before_any_owner_or_io (test_project_mission_handoff_http.HTTPTests.test_mismatched_pair_mid_handle_before_any_owner_or_io) ... ok
test_post_export_current_revision_fence_and_historical_get (test_project_mission_handoff_http.HTTPTests.test_post_export_current_revision_fence_and_historical_get) ... ok
test_token_and_stop_late_fence (test_project_mission_handoff_http.HTTPTests.test_token_and_stop_late_fence) ... ok

----------------------------------------------------------------------
Ran 10 tests in 1.593s

OK
AUDIT_DENIALS 0
```

### final

```text
test_actual_collision_then_no_replay (test_project_mission_handoff_http.HTTPTests.test_actual_collision_then_no_replay) ... ok
test_actual_post_get_and_exact_wire (test_project_mission_handoff_http.HTTPTests.test_actual_post_get_and_exact_wire) ... ok
test_canonical_parser_framing_body_and_auth (test_project_mission_handoff_http.HTTPTests.test_canonical_parser_framing_body_and_auth) ... ok
test_export_refusal_after_actual_effect (test_project_mission_handoff_http.HTTPTests.test_export_refusal_after_actual_effect) ... ok
test_hold_after_invocation_never_repeat_even_no_effect (test_project_mission_handoff_http.HTTPTests.test_hold_after_invocation_never_repeat_even_no_effect) ... ok
test_independent_permit_required_and_owner_stale (test_project_mission_handoff_http.HTTPTests.test_independent_permit_required_and_owner_stale) ... ok
test_lost_wire_and_sticky_legacy_fences (test_project_mission_handoff_http.HTTPTests.test_lost_wire_and_sticky_legacy_fences) ... ok
test_mismatched_pair_mid_handle_before_any_owner_or_io (test_project_mission_handoff_http.HTTPTests.test_mismatched_pair_mid_handle_before_any_owner_or_io) ... ok
test_post_export_current_revision_fence_and_historical_get (test_project_mission_handoff_http.HTTPTests.test_post_export_current_revision_fence_and_historical_get) ... ok
test_token_and_stop_late_fence (test_project_mission_handoff_http.HTTPTests.test_token_and_stop_late_fence) ... ok

----------------------------------------------------------------------
Ran 10 tests in 1.380s

OK
AUDIT_DENIALS 0
```

### journey

```text
test_collision_never_overwrite (test_project_mission_handoff.JourneyTests.test_collision_never_overwrite) ... ok
test_commit_loss_no_positive_receipt (test_project_mission_handoff.JourneyTests.test_commit_loss_no_positive_receipt) ... ok
test_competing_claim_no_reissue (test_project_mission_handoff.JourneyTests.test_competing_claim_no_reissue) ... ok
test_exact_ready_file_and_checkpoint (test_project_mission_handoff.JourneyTests.test_exact_ready_file_and_checkpoint) ... ok
test_file_failure_and_late_stop (test_project_mission_handoff.JourneyTests.test_file_failure_and_late_stop) ... ok
test_foreign_stale_default_and_owner_denied (test_project_mission_handoff.JourneyTests.test_foreign_stale_default_and_owner_denied) ... ok
test_global_and_experience_fences_sticky (test_project_mission_handoff.JourneyTests.test_global_and_experience_fences_sticky) ... ok
test_historical_read_fresh_store_and_file_tamper (test_project_mission_handoff.JourneyTests.test_historical_read_fresh_store_and_file_tamper) ... ok
test_shared_checkpoint_legacy_shape (test_project_mission_handoff.JourneyTests.test_shared_checkpoint_legacy_shape) ... ok
test_stop_and_binding_drift_before_effect (test_project_mission_handoff.JourneyTests.test_stop_and_binding_drift_before_effect) ... ok

----------------------------------------------------------------------
Ran 10 tests in 1.592s

OK
AUDIT_DENIALS 0
```

### host

```text
test_anchor_failure_and_commit_uncertainty (test_project_mission_handoff_host.HandoffTests.test_anchor_failure_and_commit_uncertainty) ... ok
test_anchor_tamper_and_mode1_stop (test_project_mission_handoff_host.HandoffTests.test_anchor_tamper_and_mode1_stop) ... ok
test_enable_claim_publish_and_historical_readback (test_project_mission_handoff_host.HandoffTests.test_enable_claim_publish_and_historical_readback) ... ok
test_fixed_sql_and_cross_component_denials (test_project_mission_handoff_host.HandoffTests.test_fixed_sql_and_cross_component_denials) ... ok
test_foreign_stale_root_and_digest_claim (test_project_mission_handoff_host.HandoffTests.test_foreign_stale_root_and_digest_claim) ... ok
test_malformed_publish_and_no_replay (test_project_mission_handoff_host.HandoffTests.test_malformed_publish_and_no_replay) ... ok
test_old_policy_digest_and_exclusion (test_project_mission_handoff_host.HandoffTests.test_old_policy_digest_and_exclusion) ... ok
test_readback_loss_after_actual_commit_poison (test_project_mission_handoff_host.HandoffTests.test_readback_loss_after_actual_commit_poison) ... ok
test_stop_after_insert_before_anchor (test_project_mission_handoff_host.HandoffTests.test_stop_after_insert_before_anchor) ... ok
test_tampered_checkpoint_and_sequence_refuse_old_anchor (test_project_mission_handoff_host.HandoffTests.test_tampered_checkpoint_and_sequence_refuse_old_anchor) ... ok

----------------------------------------------------------------------
Ran 10 tests in 1.221s

OK
AUDIT_DENIALS 0
```

### read

```text
test_actual_export_boundary_called_with_exact_bytes_and_token_refusal (test_project_read_only_http.ProjectReadOnlyTests.test_actual_export_boundary_called_with_exact_bytes_and_token_refusal) ... ok
test_anchor_tamper_fixed_hold_no_data_and_no_repair (test_project_read_only_http.ProjectReadOnlyTests.test_anchor_tamper_fixed_hold_no_data_and_no_repair) ... ok
test_default_off_and_untrusted_injection_no_database_access (test_project_read_only_http.ProjectReadOnlyTests.test_default_off_and_untrusted_injection_no_database_access) ... ok
test_exact_conversation_inventory_scoped_duplicate_names_and_empty (test_project_read_only_http.ProjectReadOnlyTests.test_exact_conversation_inventory_scoped_duplicate_names_and_empty) ... ok
test_exact_encoded_256k_cap_and_overflow_no_partial_response (test_project_read_only_http.ProjectReadOnlyTests.test_exact_encoded_256k_cap_and_overflow_no_partial_response) ... ok
test_exact_project_inventory_and_detail_no_root_metadata (test_project_read_only_http.ProjectReadOnlyTests.test_exact_project_inventory_and_detail_no_root_metadata) ... ok
test_exact_route_allowlist_no_encoding_queries_or_extra_routes (test_project_read_only_http.ProjectReadOnlyTests.test_exact_route_allowlist_no_encoding_queries_or_extra_routes) ... ok
test_exact_selected_messages_no_draft_read_or_foreign_data (test_project_read_only_http.ProjectReadOnlyTests.test_exact_selected_messages_no_draft_read_or_foreign_data) ... ok
test_get_body_transfer_encoding_and_post_denied_without_mutation (test_project_read_only_http.ProjectReadOnlyTests.test_get_body_transfer_encoding_and_post_denied_without_mutation) ... ok
test_host_origin_fetch_site_and_ambiguous_headers_rejected (test_project_read_only_http.ProjectReadOnlyTests.test_host_origin_fetch_site_and_ambiguous_headers_rejected) ... ok
test_invalid_missing_duplicate_tokens_refused_before_any_fixture_call (test_project_read_only_http.ProjectReadOnlyTests.test_invalid_missing_duplicate_tokens_refused_before_any_fixture_call) ... ok
test_missing_root_status_and_scoped_hold_no_content_or_foreign_root_oracle (test_project_read_only_http.ProjectReadOnlyTests.test_missing_root_status_and_scoped_hold_no_content_or_foreign_root_oracle) ... ok
test_not_found_same_fixed_body_for_wrong_project_unknown_conversation_and_project (test_project_read_only_http.ProjectReadOnlyTests.test_not_found_same_fixed_body_for_wrong_project_unknown_conversation_and_project) ... ok
test_owner_lock_loss_checked_before_read_and_no_other_store (test_project_read_only_http.ProjectReadOnlyTests.test_owner_lock_loss_checked_before_read_and_no_other_store) ... ok
test_pairing_stop_latch_and_globals_unchanged (test_project_read_only_http.ProjectReadOnlyTests.test_pairing_stop_latch_and_globals_unchanged) ... ok
test_poisoned_binding_denies (test_project_read_only_http.ProjectReadOnlyTests.test_poisoned_binding_denies) ... ok
test_protected_read_exit_failure_no_success_bytes_or_repair (test_project_read_only_http.ProjectReadOnlyTests.test_protected_read_exit_failure_no_success_bytes_or_repair) ... ok
test_reads_keep_anchor_exact_db_rows_and_ledger_no_mutation (test_project_read_only_http.ProjectReadOnlyTests.test_reads_keep_anchor_exact_db_rows_and_ledger_no_mutation) ... ok
test_root_verifier_exception_sanitized_no_echo (test_project_read_only_http.ProjectReadOnlyTests.test_root_verifier_exception_sanitized_no_echo) ... ok
test_unbounded_mode2_and_mode1_rejected_before_projection (test_project_read_only_http.ProjectReadOnlyTests.test_unbounded_mode2_and_mode1_rejected_before_projection) ... ok

----------------------------------------------------------------------
Ran 20 tests in 2.569s

OK
AUDIT_DENIALS 0
```

### draft

```text
test_framing_offline_auth_and_canonical_route (test_project_fixture_draft_http.DraftTests.test_framing_offline_auth_and_canonical_route) ... ok
test_get_export_stop_fence (test_project_fixture_draft_http.DraftTests.test_get_export_stop_fence) ... ok
test_independent_binding_stop_and_c_exclusion (test_project_fixture_draft_http.DraftTests.test_independent_binding_stop_and_c_exclusion) ... ok
test_postcommit_uncertainty_no_retry_and_previous_contracts (test_project_fixture_draft_http.DraftTests.test_postcommit_uncertainty_no_retry_and_previous_contracts) ... ok
test_selected_save_reopen_empty_and_unchanged_old_projection (test_project_fixture_draft_http.DraftTests.test_selected_save_reopen_empty_and_unchanged_old_projection) ... ok
test_stop_before_commit (test_project_fixture_draft_http.DraftTests.test_stop_before_commit) ... ok
test_strict_json_bounded_maximum_and_empty (test_project_fixture_draft_http.DraftTests.test_strict_json_bounded_maximum_and_empty) ... ok
test_wrong_pair_and_stale_before_content_or_root (test_project_fixture_draft_http.DraftTests.test_wrong_pair_and_stale_before_content_or_root) ... ok

----------------------------------------------------------------------
Ran 8 tests in 1.151s

OK
AUDIT_DENIALS 0
```

### goalhttp

```text
AUDIT_DENIALS 0
Traceback (most recent call last):
  File "<isolated guard>", line 48, in <module>
AttributeError: module 'test_project_goal_preflight_http' has no attribute 'GoalHttpTests'. Did you mean: 'GoalHTTPTests'?
```

### goalhttp2

```text
test_01_three_categories_exact_one_preview_three_selected_reads (test_project_goal_preflight_http.GoalHTTPTests.test_01_three_categories_exact_one_preview_three_selected_reads) ... SOFTWARE HTTP 200 bytes 994 preview_calls 1 selected_reads 3 parity True
ENGINEERING HTTP 200 bytes 1104 preview_calls 1 selected_reads 3 parity True
RESEARCH HTTP 200 bytes 1061 preview_calls 1 selected_reads 3 parity True
ok
test_02_wrong_scope_category_before_owner_content (test_project_goal_preflight_http.GoalHTTPTests.test_02_wrong_scope_category_before_owner_content) ... ok
test_03_canonical_framing_token_origin (test_project_goal_preflight_http.GoalHTTPTests.test_03_canonical_framing_token_origin) ... ok
test_04_default_mode_orphan_c_stop_closing (test_project_goal_preflight_http.GoalHTTPTests.test_04_default_mode_orphan_c_stop_closing) ... FAIL
test_05_stale_digest_revision_pin_owner (test_project_goal_preflight_http.GoalHTTPTests.test_05_stale_digest_revision_pin_owner) ... ok
test_06_malformed_projection_never_exports_positive (test_project_goal_preflight_http.GoalHTTPTests.test_06_malformed_projection_never_exports_positive) ... ok
test_07_export_denial_and_actual_saved_revision_change (test_project_goal_preflight_http.GoalHTTPTests.test_07_export_denial_and_actual_saved_revision_change) ... ok
test_08_late_owner_token_binding_stop_and_final_read_failure (test_project_goal_preflight_http.GoalHTTPTests.test_08_late_owner_token_binding_stop_and_final_read_failure) ... ok

======================================================================
FAIL: test_04_default_mode_orphan_c_stop_closing (test_project_goal_preflight_http.GoalHTTPTests.test_04_default_mode_orphan_c_stop_closing)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "tests/test_project_goal_preflight_http.py", line 158, in test_04_default_mode_orphan_c_stop_closing
    self.assertEqual(status,200)
AssertionError: 400 != 200

----------------------------------------------------------------------
Ran 8 tests in 1.185s

FAILED (failures=1)
AUDIT_DENIALS 0
```

### goalhttp3

```text
test_01_three_categories_exact_one_preview_three_selected_reads (test_project_goal_preflight_http.GoalHTTPTests.test_01_three_categories_exact_one_preview_three_selected_reads) ... SOFTWARE HTTP 200 bytes 994 preview_calls 1 selected_reads 3 parity True
ENGINEERING HTTP 200 bytes 1104 preview_calls 1 selected_reads 3 parity True
RESEARCH HTTP 200 bytes 1061 preview_calls 1 selected_reads 3 parity True
ok
test_02_wrong_scope_category_before_owner_content (test_project_goal_preflight_http.GoalHTTPTests.test_02_wrong_scope_category_before_owner_content) ... ok
test_03_canonical_framing_token_origin (test_project_goal_preflight_http.GoalHTTPTests.test_03_canonical_framing_token_origin) ... ok
test_04_default_mode_orphan_c_stop_closing (test_project_goal_preflight_http.GoalHTTPTests.test_04_default_mode_orphan_c_stop_closing) ... ok
test_05_stale_digest_revision_pin_owner (test_project_goal_preflight_http.GoalHTTPTests.test_05_stale_digest_revision_pin_owner) ... ok
test_06_malformed_projection_never_exports_positive (test_project_goal_preflight_http.GoalHTTPTests.test_06_malformed_projection_never_exports_positive) ... ok
test_07_export_denial_and_actual_saved_revision_change (test_project_goal_preflight_http.GoalHTTPTests.test_07_export_denial_and_actual_saved_revision_change) ... ok
test_08_late_owner_token_binding_stop_and_final_read_failure (test_project_goal_preflight_http.GoalHTTPTests.test_08_late_owner_token_binding_stop_and_final_read_failure) ... ok

----------------------------------------------------------------------
Ran 8 tests in 1.145s

OK
AUDIT_DENIALS 0
```

Next separately approved: explicit scoped user UX consent and receipt without automatically issuing approval or starting execution. Native/live/START remain HOLD.
