# NZ262 — R3-B B+ single-successor contract and scoped synthetic qualification

**SYNTHETIC_QUALIFIED_CANDIDATE / REAL_FAMILY_ELIGIBILITY_HOLD / PHYSICAL_HOLD.**
NZ-262-ATT-1, exact parent `26d8702083b055df7ee0765fe2f4a529bb923760`, tree
`2ac99bdbd99a14058547dae0d678d6d447805616`; cumulative product base
`568ed43b3a464faace97d6b0b343ca7eca6a6f24`. This is a candidate for scoped independent
review, not an operational release or authority to invoke a real provider.
Learning OFF · Restricted · Free-only.

Operator decision 24 December 10:47 EET and NZ262 clarification: B+ is a distinct
actual successor mission/grant, not an in-place generation. This document and
the implementation supersede the same-mission parts of NZ245/NZ248. Their
preservation, source, authority and accounting constraints remain applicable.
The four reference documents already present in the exact parent were read
and checked against exact donor `bee972ef57325074c85cf5a841d4cfeb24dc9fec`:
`nz245-r3b-storage-boundary.md` 20e45433bea7bc0ee9b5de2dcaed30b1c8f9d261;
`nz248-r3b-generation-contract.md` 878421dd8259da11ec442fee7933e22f485e08d4;
`nz258-r3b-successor-proposal.md` 2912e4714bc7ccb0dc041b68ac61532bcf5b5579;
`nz259-r3b-accounting-constraints.md` dbf382ea97104fd57972166aa9b31a07df555054.
NZ261 boundary report also read. No donor byte changes.

## 1. Implementation boundary

- `security_state.py`: one optional append-only `classic_revision_edges` table,
  first-column deterministic primary-key order, exact canonical bounded (256 KiB)
  payload, unique predecessor/successor/revision/proposal/decision. Reject
  overlapping pairs, extra indexes/triggers, schema or payload mismatch; only
  dedicated append after a positive existing anchor, no reader DDL. Absence
  preserves the previous host digest. The same existing marker precedes DB
  commit; interruption/mismatch is reconciliation HOLD, not physical atomicity
  or an anti-malware/anti-rollback attestation.
- `engine.py`: explicit preview reads qualified M0 root work + independent REVISE
  only; no other task/deps/INPUT_ONLY or unresolved effects. Binds exact M0
  checkpoint, both selected canonical receipts, pinned bytes/digests, historical
  families, existing quota execution links, original grant/policy/caps/deadline,
  two exact successor roles/routes/IDs/attempts/task digests and approval SHA.
  History is reconstructed from immutable pinned evidence; no copied raw
  feedback field is an authority or live dependency.
- T1 validates the exact preview before operator ownership, then again under
  operator_configuration -> LAUNCH_GATE -> engine.LOCK -> anchored writer,
  rechecks STOP, revokes M0 through the current authority, appends the edge and
  inserts inactive M1 atomically. No M1 grant, leaf, reservation, provider effect
  or runner. T1 cannot consume a recursive successor or modify M0's selected
  receipts. Unknown model family or insufficient selected quota evidence HOLD.
- T2 is a separate explicit authenticated approval of the anchored edge digest,
  LAUNCH_GATE -> engine.LOCK -> anchored transaction, actual free activity slot
  (no nested operator slot). Verifies the exact inactive checkpoint, no grant
  including revoked grant, no orphan grant flag, no old unresolved effects,
  M0 revoked, actual families/routes, STOP, policy, budget and original deadline.
  Fresh M1 grant + activity + checkpoint are committed together before scheduling.
  All old reservation rows, including revoked/failed, are charged; unresolved
  uncertainty blocks admission. New grant is delegate-only, LOCAL-only, exactly
  the two approved Gemini routes, no Crossref or inherited permission.
- `security_control.py` applies all-row cumulative actions/calls/tokens/reserved
  seconds M0+M1 at every successor reserve; ordinary mission seconds remain
  a per-operation/deadline constraint. Preallocated task attempts are fixed.
  `execution_authority.py` denies ordinary claim/start/retry/resume/legacy leaf
  for lineage members; one actual role route, no repeated attempt, live
  checkpoint, exact v2 witness and eligible mapped families rechecked before
  reservation and at callback/effect/transport. Actual M1 grant/execution IDs
  remain ordinary distinct ledger IDs, not logical display IDs.
- `quotas.py` resolves immutable lineage from authenticated host execution
  context before quota writer/lock; verifies exact M0 selected quota links
  against existing calls and counts both old actual IDs and current IDs across
  calls + external_calls, including the premium per-model cap. At actual
  successor quota write, resolve again under LAUNCH_GATE and retain original
  shared cap (not residual twice). No row relabelling, no quota link reset,
  no caller-supplied lineage, no change to global RPM/TPM/RPD/cooldown,
  no new host/quota distributed transaction. Quota preflight is read-only,
  not a reservation. Missing quota evidence HOLD. The existing CLE network
  destination refusal is preserved: already installed CLE envelope => B+
  admission HOLD, with no reset or charge/envelope delta.
- Strict `classic_v2` pending/terminal receipt and exact source witness only for
  M1: edge SHA, role, task/attempt and actual rendered prompt SHA, even for
  the empty live-dependency root; original work and REVISE text rendered as
  delimited untrusted DATA. Selection, review, report and download rebuild
  current evidence under the anchor. New reviewer must be explicitly mapped,
  independent of actual new work AND both relevant historical producers.
  No v1 re-emission or modification. M0 live results/handles are refused;
  historical receipts/bytes remain bound in the edge for evidence. A new REVISE
  is HOLD, never automatic revision or accepted result. Derived report remains
  conservative about scientific truth/legacy objective freshness.
- `app.py`, `http_routes.py`, `static/ui.js`: private authenticated
  revision-preview, revision-prepare, revision-start with exact request shape,
  explicit operator confirmations. One current card and derived opaque logical
  task identity separate from actual capability ID. Version history on demand,
  actual mission ID, approved routes, conservative remaining budget, historical
  REVISE and M1 PASS only when independently verified. Ordinary v1 UI retained.
  Tested actual Handler via fake socket and exact UI functions via Node VM;
  browser/live operating-system console is NOT_RUN.

## 2. Real eligibility vs synthetic development

The existing production family table and provider implementation are unchanged.
NZ261 established only two explicitly mapped eligible Gemini/Gemma families in
the optimistic intersection. Distinct fallback provider:model labels do NOT
establish approved independent families. With historical work and historical
REVISE reviewer both relevant, no third explicit independent reviewer family
exists in the admitted current pool. Real preparation/start are therefore HOLD
before M0 revocation, successor creation, new grant or effect. Product checks
explicit mapping, exact existing candidate/nonalias normalized catalog metadata,
current FREE flag, enabled and previously verified model membership, quota
configuration and the original grant intersection; none asserts actual provider
availability, billing or free account entitlement. No provider/catalog call,
credentials, model-family expansion or user-configurable waiver. Official
catalog/pricing/deprecation docs are metadata, not qualification.

Positive tests only use fictitious family groups and synthetic model eligibility
within fixture scope, plus a mocked delegate transport. Exact existing
`gemini_api.routed/generate/_generate_impl` AST is executed with actual authority,
quota reservations/links, prompt binding, effect claims, begin_transport and
captured bytes. The mock returns bounded JSON after the real transport-claim
entry; no socket/DNS/provider/real key. The only key value is a clearly marked
nonsecret test sentinel. Separate negative uses the unchanged production map,
two actual mapped model identifiers in synthetic eligibility, and asserts no
M0 grant revocation, no edge or transport. D01/D02 historical optimistic
enumeration additionally verifies zero supported family tuples. No production
fixture switch. The actual provider and model-family files are byte-identical.

## 3. Scoped test disposition and oracle mapping

Final exact-source campaigns: **136 distinct Python test methods PASS**:
22 new B+ (18 + 4 extra), 67 unchanged Classic artifact/review/projection
regressions (including original B01–B18, C01–C06, D01–D03, R01–R10, A01–A07,
I01–I12, V01–V11), 33 unchanged boundary tests (NZ261 D01–D05, Q01–Q05
including original Q04, C3 T01–T10, NZ255 A01–A08, NZ220 L01–L05), and 14
unchanged SecurityControl tests. Two separate Node VM oracles PASS (NZ262 UI
and original INT02); JS syntax PASS. 0 final FAIL/ERROR/SKIP, 0 forbidden
audit attempts in all qualified campaigns. Each Python campaign had 13 expected
negative guard controls, separately counted; no test retries counted twice.

The new grouped test methods exercise the broad B01–B18 and NZ259 additional
requirements as follows (grouped assertions, not a fictional count of named
individual methods):
- T1/T2 positive distinct ID/one-use explicit approval/zero M1 grant before
  separate start, unchanged M0 execution rows, actual separate M1 receipt and
  quota links, fresh PASS only: `test_prepare_start_full`,
  `test_http_pairing_prepare_explicit_start_and_ui_projection`.
- Wrong approval, extra task, unresolved M0, immutable preallocated attempt,
  orphan grant flag, free slot and revoked/no replay: `test_prepare_wrong_approval_scope_and_unresolved`,
  `test_stop_and_changed_checkpoint_no_grant`, `test_b08_residual_failed_revoked_all_dimensions_and_active_slot`,
  `test_no_retry_after_recovery_and_revocation`, `test_b18_fresh_revise_is_hold_and_no_recursive_chain`.
- NZ259 B08 accounting: all-state SQL dimension sums; real M0 failed/revoked
  calculation history plus selected model reservations, conservative remaining
  caps and deadline; revoked seconds still charged, strict additional sum
  at actual reserve; no change to ordinary per-op rule. Historical D03
  confirms failed/revoked model charge arithmetic. Unbound model reservations
  invalidate the latest review rather than silently qualify it. `test_seconds_and_revoked_charge_no_reset`,
  `test_b08_residual_failed_revoked_all_dimensions_and_active_slot`, D03/D04 and
  `test_deadline_is_not_sum_of_sequential_timeouts`.
- NZ259 B09 unresolved/expiry/STOP: `test_b09_uncertainty_and_deadline_before_m0_revocation`,
  `test_prepare_wrong_approval_scope_and_unresolved`, `test_stop_and_changed_checkpoint_no_grant`,
  `test_stop_after_transport_latch_no_second_effect` (first simulated effect
  claimed, persisted private STOP, one uncertain execution, no second send).
- REC: actual row deletion and unexpected trigger, modified pinned historical
  bytes, failed T1 append rollback, precommit marker interruption T1/T2,
  rejected restored/changed attempt, no fresh dispatch or implicit recovery:
  `test_anchor_schema_and_record_rollback`, `test_historical_bytes_change_denies_current_and_start`,
  `test_prepare_failure_rolls_back_m0`, `test_marker_commit_uncertainty_no_reconstruction`,
  `test_t2_commit_uncertainty_no_dispatch`, `test_no_retry_after_recovery_and_revocation`.
- V2 root witness, altered prompt/missing relation/wrong route/legacy leaf
  refused before reservation, old handle denied, no repeated leaf attempt,
  actual strict v2 receipt and pinned current bytes:
  `test_v2_root_exact_prompt_legacy_and_retry_denied`. Fresh independent REVISE
  never accepted and cannot start recursive chain:
  `test_b18_fresh_revise_is_hold_and_no_recursive_chain`.
- NZ259 B17 quota: real old external charges plus old/new model counts and
  immutable execution links, late old shared/premium charge prevents actual
  successor reserve before send, global cooldown and shared capacity deny
  preparation, existing CLE envelope no waiver. `test_quota_old_external_shared_and_late_charge`,
  `test_premium_lineage_no_reset`, `test_b17_global_cooldown_and_quota_exhausted_before_prepare`,
  `test_existing_cle_envelope_no_waiver`.
- Family independence, exact eligibility drift, production fail-closed:
  `test_prod_map_hold`, `test_family_drift_after_prepare_hold`, D01/D02,
  actual v2 positive full flow and original V01-V11.
- HTTP bad token/ordinary start refusal, separate affirmative prepare/start;
  UI single card/logical vs actual ID/version history explicit confirmation
  and current opaque download; original v1 and pairing invalidation:
  `test_http_pairing_prepare_explicit_start_and_ui_projection`,
  `test_nz262_revision_ui.js`, original INT02 VM, old A01-A07/Q01-Q05/C3/Q04.

Earlier development passes are **not** counted as final. Earlier negative
fixture expected a SecurityDenied while the artifact reader returned a
ValueError on changed bytes (11/12; one guard relative-open attempt in that
error path); normalized history refusal and requalified, guard unchanged.
First HTTP fixture displaced the existing inert routing stub (16/17 in that
intermediate pass); actual Handler T1/T2 succeeded but result HOLD; restoring
the fixture's original stub qualified the actual flow. Extra B08 fixture
initially appended unbound extra delegate rows, correctly refused by
classic_review_not_current (3/4; one guard relative-open attempt in error
path). Kept that product restriction and used resolved calculation
reservations for B+ residual positive; old D03 independently covers model
reservation arithmetic. No failure relabelled as a product PASS. Final
campaigns below restarted from exact staged source and clean private fixtures;
only final distinct methods counted.

Limits: no Windows/real PC/real provider/native/CI/Codex/M130, no production
activation, no new model route, no actual browser console. Physical anchor
durability/atomicity, OS operator identity, physical STOP persistence/host
termination, WSB/WSL/bwrap/native remain separately held. No general
downstream/upstream/INPUT_ONLY revision, recursive lineage, automatic
retry/resume or real eligibility assumption. Independent candidate review and
Project Control acceptance still required; feature freeze follows acceptance,
not this delivery.

## 4. Exact validation evidence

Linux cloud Python 3.13.5, sanitized environment, -I -S -B, separate private TMPDIR per campaign, explicit old NZ214 descriptor-relative audit guard with selector-only changes. No credentials.py contents fetched/imported. 85 staged Python/JS/HTML files plus 6 guard/preload scripts: 91/91 SHA256 pre/post identical. Literal secret-pattern scan across 11 intended code/test files: zero matches; Gitleaks unavailable, no claim of Gitleaks qualification. No source edits after final test.

| Campaign | Distinct methods | PASS | Elapsed | Exit | Log SHA256 |
|---|---:|---:|---:|---:|---|
| new | 18 | 18 | 148.565s | 0 | `c75b51bdb16d9ff3cb550455d3d6d9f1fefe5a6dab62277aad38342e0ac1a55c` |
| extra | 4 | 4 | 35.987s | 0 | `1afbd8ce6e0a066619a9c15d3df9d3f73468b2d7b885b8a7437a66358cec730f` |
| legacy | 67 | 67 | 141.369s | 0 | `0b05d840d69c21684b90921677522e84ceb8344a559c98b4bafa9588c3cfac72` |
| boundaries | 33 | 33 | 19.845s | 0 | `903c3aa6f4d721e1fcfe0d495ff83fcdd86f9f0e1db0b0b1351876c10d288c11` |
| authority | 14 | 14 | 0.443s | 0 | `28de37b7fd38c059aa489d956e82ae81a8f0fd2b0dcc74517c8e42a7eb584923` |

### Actual per-oracle transcripts (final campaigns)

**new**
```text
PREFLIGHT_EXPECTED_DENIALS 13 [('preflight', 'exterior_dir_fd'), ('preflight', 'invalid_dir_fd'), ('preflight', 'unsafe_component'), ('preflight', 'unsafe_component'), ('preflight', 'symlink_leaf'), ('preflight', 'unbound_relative_open'), ('preflight', 'exterior_namespace'), ('preflight', 'exterior_namespace'), ('preflight', 'exterior_namespace'), ('preflight', 'socket.connect'), ('preflight', 'subprocess.Popen'), ('preflight', 'credential_path'), ('preflight', 'sqlite_exterior')]
PYTHON 3.13.5 (main, Aug 10 2026, 12:06:59) [GCC 14.2.0]
COLLECTED 18
ORACLE test_anchor_schema_and_record_rollback PASS entered 1 denied 0 relative_write 4
ORACLE test_existing_cle_envelope_no_waiver PASS entered 1 denied 0 relative_write 4
ORACLE test_family_drift_after_prepare_hold PASS entered 1 denied 0 relative_write 4
ORACLE test_historical_bytes_change_denies_current_and_start PASS entered 1 denied 0 relative_write 4
ORACLE test_http_pairing_prepare_explicit_start_and_ui_projection PASS entered 1 denied 0 relative_write 8
ORACLE test_marker_commit_uncertainty_no_reconstruction PASS entered 1 denied 0 relative_write 4
ORACLE test_no_retry_after_recovery_and_revocation PASS entered 1 denied 0 relative_write 4
ORACLE test_premium_lineage_no_reset PASS entered 1 denied 0 relative_write 5
ORACLE test_prepare_failure_rolls_back_m0 PASS entered 1 denied 0 relative_write 4
ORACLE test_prepare_start_full PASS entered 1 denied 0 relative_write 8
ORACLE test_prepare_wrong_approval_scope_and_unresolved PASS entered 1 denied 0 relative_write 4
ORACLE test_prod_map_hold PASS entered 1 denied 0 relative_write 4
ORACLE test_quota_old_external_shared_and_late_charge PASS entered 1 denied 0 relative_write 5
ORACLE test_seconds_and_revoked_charge_no_reset PASS entered 1 denied 0 relative_write 4
ORACLE test_stop_after_transport_latch_no_second_effect PASS entered 1 denied 0 relative_write 6
ORACLE test_stop_and_changed_checkpoint_no_grant PASS entered 1 denied 0 relative_write 4
ORACLE test_t2_commit_uncertainty_no_dispatch PASS entered 1 denied 0 relative_write 4
ORACLE test_v2_root_exact_prompt_legacy_and_retry_denied PASS entered 1 denied 0 relative_write 6
Ran 18 tests in 148.565s
METHODS 18 PASS 18 FAIL 0 ERROR 0 SKIP 0
FORBIDDEN_AUDIT_ATTEMPTS 0 []
EXACT_CALL_CONTEXT_CLEARED True
PRIVATE_TMP_REMAINING 0
```

**extra**
```text
PREFLIGHT_EXPECTED_DENIALS 13 [('preflight', 'exterior_dir_fd'), ('preflight', 'invalid_dir_fd'), ('preflight', 'unsafe_component'), ('preflight', 'unsafe_component'), ('preflight', 'symlink_leaf'), ('preflight', 'unbound_relative_open'), ('preflight', 'exterior_namespace'), ('preflight', 'exterior_namespace'), ('preflight', 'exterior_namespace'), ('preflight', 'socket.connect'), ('preflight', 'subprocess.Popen'), ('preflight', 'credential_path'), ('preflight', 'sqlite_exterior')]
PYTHON 3.13.5 (main, Aug 10 2026, 12:06:59) [GCC 14.2.0]
COLLECTED 4
ORACLE test_b08_residual_failed_revoked_all_dimensions_and_active_slot PASS entered 1 denied 0 relative_write 4
ORACLE test_b09_uncertainty_and_deadline_before_m0_revocation PASS entered 1 denied 0 relative_write 4
ORACLE test_b17_global_cooldown_and_quota_exhausted_before_prepare PASS entered 1 denied 0 relative_write 4
ORACLE test_b18_fresh_revise_is_hold_and_no_recursive_chain PASS entered 1 denied 0 relative_write 8
Ran 4 tests in 35.987s
METHODS 4 PASS 4 FAIL 0 ERROR 0 SKIP 0
FORBIDDEN_AUDIT_ATTEMPTS 0 []
EXACT_CALL_CONTEXT_CLEARED True
PRIVATE_TMP_REMAINING 0
```

**legacy**
```text
PREFLIGHT_EXPECTED_DENIALS 13 [('preflight', 'exterior_dir_fd'), ('preflight', 'invalid_dir_fd'), ('preflight', 'unsafe_component'), ('preflight', 'unsafe_component'), ('preflight', 'symlink_leaf'), ('preflight', 'unbound_relative_open'), ('preflight', 'exterior_namespace'), ('preflight', 'exterior_namespace'), ('preflight', 'exterior_namespace'), ('preflight', 'socket.connect'), ('preflight', 'subprocess.Popen'), ('preflight', 'credential_path'), ('preflight', 'sqlite_exterior')]
PYTHON 3.13.5 (main, Aug 10 2026, 12:06:59) [GCC 14.2.0]
COLLECTED 67
ORACLE test_a01_stable_handle_exact_bytes_and_safe_name_single_capture PASS entered 1 denied 0 relative_write 1
ORACLE test_a02_same_bytes_reselection_changes_identity PASS entered 1 denied 0 relative_write 2
ORACLE test_a03_unselected_new_attempt_denies_old PASS entered 1 denied 0 relative_write 2
ORACLE test_a04_changed_bytes_and_replacement_identity PASS entered 1 denied 0 relative_write 1
ORACLE test_a05_unknown_cross_mission_and_ambiguous_handles PASS entered 1 denied 0 relative_write 3
ORACLE test_a06_raw_path_and_wrong_version_no_fallback PASS entered 1 denied 0 relative_write 1
ORACLE test_a07_derived_handle_current_snapshot_and_stale_denial PASS entered 1 denied 0 relative_write 3
ORACLE test_b01_two_leaves_explicit_selected_not_last PASS entered 1 denied 0 relative_write 2
ORACLE test_b02_unattributed_file_never_output PASS entered 1 denied 0 relative_write 3
ORACLE test_b03_same_text_wrong_path_modified_or_replaced PASS entered 1 denied 0 relative_write 1
ORACLE test_b04_mission_task_attempt_request_identity_swap PASS entered 1 denied 0 relative_write 1
ORACLE test_b05_router_propagates_selected_actual_leaf PASS entered 1 denied 0 relative_write 4
ORACLE test_b06_failed_and_uncertain_diagnostic_only PASS entered 1 denied 0 relative_write 2
ORACLE test_b07_crash_before_task_selection PASS entered 1 denied 0 relative_write 1
ORACLE test_b08_selection_rollback_no_positive_checkpoint PASS entered 1 denied 0 relative_write 1
ORACLE test_b09_partial_ledger_restore_anchor_detected PASS entered 1 denied 0 relative_write 1
ORACLE test_b10_two_parallel_tasks_callbacks_outside_db_lock PASS entered 1 denied 0 relative_write 2
ORACLE test_b11_new_attempt_invalidates_restored_previous_selection PASS entered 1 denied 0 relative_write 2
ORACLE test_b12_native_uncaptured_and_untracked_leaf_hold PASS entered 1 denied 0 relative_write 1
ORACLE test_b13_legacy_manual_dataset_not_output PASS entered 1 denied 0 relative_write 4
ORACLE test_b14_qualified_dependencies_download_and_report_hold PASS entered 1 denied 0 relative_write 2
ORACLE test_b15_existing_autonomous_receipt_same_ledger_unchanged PASS entered 1 denied 0 relative_write 4
ORACLE test_b16_selection_cannot_be_forged_in_checkpoint PASS entered 1 denied 0 relative_write 2
ORACLE test_b17_revise_without_selection_no_dependency_reopen_or_dispatch PASS entered 1 denied 0 relative_write 3
ORACLE test_b18_raw_feedback_denied_before_reserve_then_distinct_qualified_text PASS entered 1 denied 0 relative_write 3
ORACLE test_c01_stale_checkpoint_before_first_new_dispatch PASS entered 1 denied 0 relative_write 1
ORACLE test_c02_upstream_reselected_same_text_after_context PASS entered 1 denied 0 relative_write 2
ORACLE test_c03_public_projection_no_internal_feedback_or_arbitrary_output PASS entered 1 denied 0 relative_write 1
ORACLE test_c04_fragment_request_and_current_source_checked_at_boundaries PASS entered 1 denied 0 relative_write 2
ORACLE test_c05_missing_duplicate_cycle_and_unbound_legacy_deny PASS entered 1 denied 0 relative_write 1
ORACLE test_c06_multi_source_order_transitive_and_parallel PASS entered 1 denied 0 relative_write 8
ORACLE test_d01_persisted_uncertain_blocks_transitive_consumption PASS entered 1 denied 0 relative_write 2
ORACLE test_d02_callback_uncertain_never_qualifies PASS entered 1 denied 0 relative_write 1
ORACLE test_d03_selection_checks_both_checkpoints_without_reexecution PASS entered 1 denied 0 relative_write 2
ORACLE test_i01_submit_input_only PASS entered 1 denied 0 relative_write 1
ORACLE test_i02_leaf_spoof_legacy PASS entered 1 denied 0 relative_write 1
ORACLE test_i03_drift PASS entered 1 denied 0 relative_write 1
ORACLE test_i04_mission_attempt PASS entered 1 denied 0 relative_write 1
ORACLE test_i05_fragment_receipt PASS entered 1 denied 0 relative_write 2
ORACLE test_i06_callback_drift PASS entered 1 denied 0 relative_write 2
ORACLE test_i07_public_download_ui PASS entered 1 denied 0 relative_write 1
ORACLE test_i08_no_dispatch PASS entered 1 denied 0 relative_write 1
ORACLE test_i09_mixed_report_hold PASS entered 1 denied 0 relative_write 2
ORACLE test_i10_selection_both_checkpoints PASS entered 1 denied 0 relative_write 2
ORACLE test_i11_input_publish_checkpoint_failure_orphan_refused PASS entered 1 denied 0 relative_write 1
ORACLE test_i12_input_truncation_marker_bound_to_rendered_prompt PASS entered 1 denied 0 relative_write 2
ORACLE test_r01_all_selected_report_and_terminal_runner PASS entered 1 denied 0 relative_write 2
ORACLE test_r02_determinism_exact_bytes_and_provenance PASS entered 1 denied 0 relative_write 2
ORACLE test_r03_stale_checkpoint_cannot_derive_or_read PASS entered 1 denied 0 relative_write 2
ORACLE test_r04_same_bytes_reselection_rejects_old_identity PASS entered 1 denied 0 relative_write 3
ORACLE test_r05_changed_or_replaced_primary_refuses_report PASS entered 1 denied 0 relative_write 2
ORACLE test_r06_legacy_failed_uncertain_or_unselected_refuse PASS entered 1 denied 0 relative_write 3
ORACLE test_r07_graph_order_duplicate_cycle_and_report_cap PASS entered 1 denied 0 relative_write 2
ORACLE test_r08_manual_and_dataset_not_derived_source PASS entered 1 denied 0 relative_write 4
ORACLE test_r09_list_detail_download_share_virtual_identity PASS entered 1 denied 0 relative_write 3
ORACLE test_r10_no_new_effect_receipt_or_report_file PASS entered 1 denied 0 relative_write 2
ORACLE test_v01_pass_real_flow PASS entered 1 denied 0 relative_write 3
ORACLE test_v02_revise_read_only PASS entered 1 denied 0 relative_write 3
ORACLE test_v03_strict PASS entered 1 denied 0 relative_write 0
ORACLE test_v04_incomplete PASS entered 1 denied 0 relative_write 3
ORACLE test_v05_input_only PASS entered 1 denied 0 relative_write 1
ORACLE test_v06_transitive_family PASS entered 1 denied 0 relative_write 4
ORACLE test_v07_stale_uncertain_and_drift PASS entered 1 denied 0 relative_write 3
ORACLE test_v08_no_downstream PASS entered 1 denied 0 relative_write 3
ORACLE test_v09_newer_unselected PASS entered 1 denied 0 relative_write 4
ORACLE test_v10_pure_family_import_table_aliases_and_fallback PASS entered 1 denied 0 relative_write 0
ORACLE test_v11_v06_cross_provider_alias_is_same_review_family PASS entered 1 denied 0 relative_write 0
Ran 67 tests in 141.369s
METHODS 67 PASS 67 FAIL 0 ERROR 0 SKIP 0
FORBIDDEN_AUDIT_ATTEMPTS 0 []
EXACT_CALL_CONTEXT_CLEARED True
PRIVATE_TMP_REMAINING 0
```

**boundaries**
```text
PREFLIGHT_EXPECTED_DENIALS 13 [('preflight', 'exterior_dir_fd'), ('preflight', 'invalid_dir_fd'), ('preflight', 'unsafe_component'), ('preflight', 'unsafe_component'), ('preflight', 'symlink_leaf'), ('preflight', 'unbound_relative_open'), ('preflight', 'exterior_namespace'), ('preflight', 'exterior_namespace'), ('preflight', 'exterior_namespace'), ('preflight', 'socket.connect'), ('preflight', 'subprocess.Popen'), ('preflight', 'credential_path'), ('preflight', 'sqlite_exterior')]
PYTHON 3.13.5 (main, Aug 10 2026, 12:06:59) [GCC 14.2.0]
COLLECTED 33
ORACLE test_d01_catalog_does_not_establish_an_approved_family PASS entered 1 denied 0 relative_write 0
ORACLE test_d02_no_third_explicit_gemini_family_for_historical_pair PASS entered 1 denied 0 relative_write 0
ORACLE test_d03_distinct_grant_representable_with_conservative_residual PASS entered 1 denied 0 relative_write 0
ORACLE test_d04_legacy_seconds_are_not_a_successor_cumulative_limit PASS entered 1 denied 0 relative_write 0
ORACLE test_d05_distinct_quota_mission_id_resets_shared_and_premium_counters PASS entered 1 denied 0 relative_write 0
ORACLE test_q01_absent_and_anchored_no_missions_startup PASS entered 1 denied 0 relative_write 0
ORACLE test_q02_planning_recovery_classic_state_and_coexistence PASS entered 1 denied 0 relative_write 0
ORACLE test_q03_locked_list_detail_download_prompt_refuse_before_read PASS entered 1 denied 0 relative_write 2
ORACLE test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume PASS entered 1 denied 0 relative_write 1
ORACLE test_q05_unsupported_wal_denied_without_conversion PASS entered 1 denied 0 relative_write 1
ORACLE test_c3_t01_idle_config_status_and_order PASS entered 1 denied 0 relative_write 0
ORACLE test_c3_t02_idle_upload_bytes_exclusive_and_limits PASS entered 1 denied 0 relative_write 3
ORACLE test_c3_t03_offline_valid_edit_and_input_constraints PASS entered 1 denied 0 relative_write 0
ORACLE test_c3_t04_latch_marker_and_persistent_stop_refuse_zero_target_mutation PASS entered 1 denied 0 relative_write 0
ORACLE test_c3_t05_other_activity_and_legacy_running_checkpoint_deny PASS entered 1 denied 0 relative_write 0
ORACLE test_c3_t06_target_active_waiting_and_grant_change_unchanged PASS entered 1 denied 0 relative_write 0
ORACLE test_c3_t07_four_http_callers_busy_and_unauthenticated_no_effect PASS entered 1 denied 0 relative_write 0
ORACLE test_c3_t08_nasa_positive_exact_local_snapshot_single_operator_session PASS entered 1 denied 0 relative_write 4
ORACLE test_c3_t09_admitted_errors_release_owner_and_keep_orphan_unconfirmed PASS entered 1 denied 0 relative_write 1
ORACLE test_c3_t10_concurrent_stop_lock_order_and_inflight_no_rollback PASS entered 1 denied 0 relative_write 1
ORACLE test_a01_actual_preflight_busy_three_and_http PASS entered 1 denied 0 relative_write 0
ORACLE test_a02_actual_second_begin_busy_after_preflight PASS entered 1 denied 0 relative_write 0
ORACLE test_a03_error_codes_not_messages_and_anchor_validation PASS entered 1 denied 0 relative_write 0
ORACLE test_a04_first_use_creation_is_not_existing_busy_no_effect PASS entered 1 denied 0 relative_write 0
ORACLE test_a05_anchor_precommit_fault_never_normalized PASS entered 1 denied 0 relative_write 0
ORACLE test_a06_post_commit_confirmation_loss_stays_uncertain PASS entered 1 denied 0 relative_write 0
ORACLE test_a07_callback_and_cleanup_errors_not_admission_busy PASS entered 1 denied 0 relative_write 0
ORACLE test_a08_idle_timeout_restored_and_cleanup_unchanged PASS entered 1 denied 0 relative_write 0
ORACLE test_l01_reserved_writer_no_results_inventory_and_projection PASS entered 1 denied 0 relative_write 0
ORACLE test_l02_anchored_query_only_no_writes_or_creation PASS entered 1 denied 0 relative_write 0
ORACLE test_l03_positive_projection_with_reserved_writer_and_single_capture PASS entered 1 denied 0 relative_write 1
ORACLE test_l04_held_positive_reader_stop_latch_and_persistence PASS entered 1 denied 0 relative_write 1
ORACLE test_l05_read_error_missing_stale_anchor_fail_closed PASS entered 1 denied 0 relative_write 1
Ran 33 tests in 19.845s
METHODS 33 PASS 33 FAIL 0 ERROR 0 SKIP 0
FORBIDDEN_AUDIT_ATTEMPTS 0 []
EXACT_CALL_CONTEXT_CLEARED True
PRIVATE_TMP_REMAINING 0
```

**authority**
```text
PREFLIGHT_EXPECTED_DENIALS 13 [('preflight', 'exterior_dir_fd'), ('preflight', 'invalid_dir_fd'), ('preflight', 'unsafe_component'), ('preflight', 'unsafe_component'), ('preflight', 'symlink_leaf'), ('preflight', 'unbound_relative_open'), ('preflight', 'exterior_namespace'), ('preflight', 'exterior_namespace'), ('preflight', 'exterior_namespace'), ('preflight', 'socket.connect'), ('preflight', 'subprocess.Popen'), ('preflight', 'credential_path'), ('preflight', 'sqlite_exterior')]
PYTHON 3.13.5 (main, Aug 10 2026, 12:06:59) [GCC 14.2.0]
COLLECTED 14
ORACLE test_active_stop_and_uncertain PASS entered 1 denied 0 relative_write 0
ORACLE test_activity_is_exclusive_and_owner_bound PASS entered 1 denied 0 relative_write 0
ORACLE test_concurrent_last_call PASS entered 1 denied 0 relative_write 0
ORACLE test_deadline_is_not_sum_of_sequential_timeouts PASS entered 1 denied 0 relative_write 0
ORACLE test_expiry PASS entered 1 denied 0 relative_write 0
ORACLE test_interrupt_and_runtime_recheck PASS entered 1 denied 0 relative_write 0
ORACLE test_joined_transaction_rolls_back_grant_and_activity PASS entered 1 denied 0 relative_write 0
ORACLE test_lease_binding_and_single_use PASS entered 1 denied 0 relative_write 0
ORACLE test_missing_and_corrupt_policy_fail_closed PASS entered 1 denied 0 relative_write 0
ORACLE test_recovery_keeps_uncertain_reservation PASS entered 1 denied 0 relative_write 0
ORACLE test_revocation_and_stop PASS entered 1 denied 0 relative_write 0
ORACLE test_route_and_data_classification PASS entered 1 denied 0 relative_write 0
ORACLE test_sqlite_backup_retains_uncertain_and_stop_latch PASS entered 1 denied 0 relative_write 0
ORACLE test_unknown_and_missing_permissions PASS entered 1 denied 0 relative_write 0
Ran 14 tests in 0.443s
METHODS 14 PASS 14 FAIL 0 ERROR 0 SKIP 0
FORBIDDEN_AUDIT_ATTEMPTS 0 []
EXACT_CALL_CONTEXT_CLEARED True
PRIVATE_TMP_REMAINING 0
```

### Node exact-source VM and syntax
```text
UI_SYNTAX_PASS
NZ262 UI VM PASS: identity, versions, explicit confirmation, history, opaque download, ordinary legacy
NODE_FORBIDDEN_ATTEMPTS 0 []
INT02 PASS
NODE_FORBIDDEN_ATTEMPTS 0 []
```

### Reproducible guard selection

The original `tests/nz214_int_campaign.py` is unchanged. The five guards replace only import/selector/profile/final count and omit the irrelevant INT04 callback-specific print. For all five, replace the original import with the following imports, then profile call entry when filename starts with the staged tests directory and function name starts with test_. Keep all original preflight/audit/descriptor controls and per-test reporting.
```python
import test_nz262_revision as rev
import test_classic_artifact_provenance as classic
import test_nz261_successor_boundaries as diag
import test_nz242_changed_read_callers as callers
import test_nz252_operator_mutations as c3
import test_nz255_operator_admission_busy as busy
import test_nz220_public_read_liveness as live
# Replace original profile condition only:
if (event=="call" and frame.f_code.co_filename.startswith(str(work/"tests"))
        and frame.f_code.co_name.startswith("test_")):
    entered.append(frame.f_code.co_name)
# new: suite = unittest.defaultTestLoader.loadTestsFromTestCase(rev.Revision), count 18
# extra: import test_nz262_revision_extra as rev; suite = unittest.defaultTestLoader.loadTestsFromTestCase(rev.RevisionExtra), count 4
# legacy: suite = unittest.defaultTestLoader.loadTestsFromTestCase(classic.ClassicProvenance), count 67
# boundaries: suite = unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromTestCase(diag.SuccessorBoundaryDiagnostics),unittest.defaultTestLoader.loadTestsFromTestCase(callers.ChangedReadCallers),unittest.defaultTestLoader.loadTestsFromTestCase(c3.C3OperatorMutation),unittest.defaultTestLoader.loadTestsFromTestCase(busy.OperatorAdmissionBusy),unittest.defaultTestLoader.loadTestsFromTestCase(live.PublicReadLiveness)]), count 33
# authority: import test_security_control as rev; suite = unittest.defaultTestLoader.loadTestsFromTestCase(rev.SecurityControlTests), count 14
# Set the original collection count and both original body-entry count comparisons to the matching count; omit INT04-specific print.
```
Invocation from exact source: env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 HOME=<private> TMPDIR=<private> NAZERA_SESSION_POLICY=restricted /usr/bin/python3 -I -S -B <guard>. Node preload emitted by original harness --emit-node-guard; node --check static/ui.js, node --require <preload> tests/test_nz262_revision_ui.js and tests/test_hardening_integration_ui.js.

### SHA256 source/guard manifest (pre/post identical)
```text
2b3edcc9692f60eeff837208a8d2d5196ab508c14c8fdf1d05b6fd2b54598bb6  ./app.py
80da92ecba0f884a35c44545c11899eac5dd864e715bd3c95e48beeea4c55b88  ./autonomous_engine.py
d35861ed79ccfb44cdbedc6b0b5948711cb771eb774603dbf98052358a451c8d  ./autonomous_selftest.py
6f53eb768e333846b31e1509c1a0c172b0d75023df543974c889e709380789ac  ./autonomous_tools.py
b7598e1c78b47077a188191435b63a18aad68d51e31b1f1cbb577ec99f247b65  ./benchmark_policy.py
e9480e14b6e46cf0a94e9732c04b9f91a8477b7033d2286a0617b944a4241b1f  ./benchmark_selftest.py
bb48ece50d55cb01dd6bae20ad1a7857311949914188c5080eb5fca9680b278e  ./capacity.py
dfbff208d8b714bbee981d4b4feed83fe4f0d7869a7cd77c43961fadd93ba44b  ./ci_check.py
cb883c8e0131c695b1fba88e8a56e01c6f1ab109052fa35f43e260f65c9f27b4  ./cle_active_manifest.py
17396ebbac608c929e67135fea7f05a7b085143c180823e39a781b6156eaeea3  ./cle_active_profile.py
ab41eeb8e81c6de01f348909a667db937b9862912a94c818c1e3665d92c5388b  ./cle_admission_registry.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  ./cle_budget.py
6c13bc3002b21a66874c1385a004c296944bc8db9b3e19fc0a65efe23e8c1b93  ./cle_exact_host.py
7298d3cd2856e99a1e7a8af5b9b590f7f633b7e105ee3836fd9ff0bae75115f4  ./cle_shadow_profile.py
28672229c869fa8e70410037c69075ee39efa90695d66339240d14143cbe9568  ./data_engine.py
76926ebba5c27164095b58623d5c914c9f5cbea4fb980dbd2a116df926972f29  ./docker_network_qualification.py
5f43af1c82dfd9ae24edf4537c93b0529b25760345362fa605a82e17046ab983  ./docker_stage_lifecycle.py
f1c849f342869cd556c513edda0e0a238e9d7efd332deccb3e935dbf1013fbe5  ./engine.py
878450a49308be21f8543b9d54661b28ab09b2498d33c4a7df7bbaead9f30611  ./engineering_execution.py
a766834156a6215c2cb31ebf4e6df0dbc0cf936cea609ab4a43da572b062359f  ./engineering_models.py
de8c70cb0815b10eee3de2dfa9ae2caa6b9b9d792d1646bd8fe24ecfd9948702  ./engineering_runtime.py
346b64d6d758522fd25bf8d112a92067a0fcc10e8a928302787122bf80ec2a2a  ./engineering_selftest.py
091c071f1458c77b11b629cfd5d894d282c5cc70b0b6c1b2f81c36546d07ec0a  ./engineering_specs.py
3e0b99347a8b59f8732d74a8e761a8b69696d192558cf4bf384c0637aff1af6f  ./engineering_suite.py
d04f665a3d5416cddd5c62a735bc2c3e6d2cfc555f22e4bab02f5cffa7c1f8cb  ./evidence_integrity.py
74630810f386a7c7190785342dadd519b2701251ffe51d1a4b28e538c49335cc  ./execution_authority.py
6c71ba0fa6a1927490cb6ed5560872aa3bcaee9c04bcd7ffc9b923ff78bcdd2b  ./experience_errors.py
e85577bafd8483344ac84d8127b8df97007b48eecdfc2e6a15c79b3eee217e40  ./experience_journal.py
c395c823772a4459efd05563ab3f4483762552c0ad93b710ed92c4772f460fac  ./export_guard.py
720838c3473a0b18bf270bc494e542dba931bbee8886519630704cd6b8606337  ./external_providers.py
383581317a35092e637cc3411d47fd892d96e4f78dcc3f9e13412e44500a8474  ./gemini_api.py
faa7ed1d4c9de24081566413645de88a0cbcd936ecc99d3e4a672cf1547b6c6c  ./hardening_docker_selftest.py
4ea7016f1358d9a5c5d75e583bc34aba865fd20c0ac9d3e59975b63e2056ddf0  ./http_routes.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  ./identity.py
60a056d542518f67e96c6776c393214540aa4e56d375965b2ef773f819522a69  ./intelligence_lab.py
72d991ccba3178d35eff4fcf8d98b5040a6bb90ec3a58cd63ad0caad3bea7c58  ./lab_reproducibility.py
a7fbac0dc220f9868ebb2f2fb2784c3f94892fd1cd31d14457e859d1bff828ee  ./learning_admission_port.py
b4402ee8a56e1f281d834791c3eb306fa098a6cf6503e9fbdbf45c981283adaf  ./learning_authority_port.py
e7e956c8a0fae95c9b93380793ea6e7d4a9da371690d3715ac7fc401e458392d  ./learning_evidence_adapter.py
3123baf9e73ad023270827eee2734fefcfdf01c8f04100f2a3cb667eaa99abf5  ./learning_host.py
265470c204dbf9d3830fa952d9c6f60086b9ce6ee73df071a68b6c95d56d69ea  ./managed_process.py
3ed32ae5eb84b6d775156d7ac2c4f2860bd6d9bd3787c0e69427dd06dba17c1a  ./model_family.py
57c6ebe4847f38ed3772943326da80bdf302e4d65168d2567ef1e5cf9ee0dbb9  ./model_registry.py
f1f630d7b553edc2b8bd7229e045240fd612966297fb0a19767f4379dd0f35c7  ./native_registry.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  ./profile_guard.py
c52471251df48d9e86b8959ffe87c657f8e4daaa0bbe5c309da8f85780df0f1a  ./python_lab.py
9a7d26047030b53ae4113fff7535514beab7c10f0936bcc330695c1386584bac  ./q3_evidence_harness.py
4584b60f69f67188031c3443bbfd9afa3be4b799bfb2e69abacd2a48cd26ea48  ./q3_offline_review.py
415a4a220a87372df717cddcf161e6b9c89c80796d6ef29a5bb6f8c70b5ebcb3  ./q3_session_controller.py
36d7eda28b7f3cef4678b6e95a0e0ff85d75cc6b8c8a667eee3b065cf2a1b9cb  ./quotas.py
cf822c41f87abfb8518f86422d0f5aa27b7a5e286d8b8e1ea38060ee8628c572  ./research_tools.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  ./restricted_policy.py
bb7476c14c480d2ecc26483ddbebef81d9fd52e202bace66cf46eebd67cf968e  ./safe_artifacts.py
f90506262849ab034a79865ceef1704a750dddb4bdee69f549626a7241bf0608  ./secure_http.py
d95b27fd5bde1c93cf346eab681b2fc1051bb1ea8dc550d5b82406566e6495fa  ./security_control.py
d111923be3015099a143e5d8f08c66d161a8054941360f9fe7c31fdcb3f623f7  ./security_state.py
98139fe6adbb604570cab42cce5f21476b4689994768e0ccbf17d86b0942e83e  ./semantic_memory.py
97d1f1c0382e773acd95cefb600958b2dba8d3f74a589455c4386bf1c4b21bfa  ./specialist_tools.py
83197a5d33841dddd015a61b26f2ea3b64cb786f2b5373c638dfa582af926fa9  ./static/index.html
500338b40e7f59f942c8675d7e7d2e0053d79884f4597b32416f48006f9de155  ./static/ui.js
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  ./stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  ./storage_paths.py
4aac65a195a5a57b574ae0ca30bf85570efaf66587efe6857cf485438a8eb503  ./tests/nz214_int_campaign.py
b520abe0f136638a13b9489a7aa855c7c9bbba61e8c1b898c691f54efdd73098  ./tests/storage_fixtures.py
98b282f2ba99d64368b72996034f74b32df7df6cfb90621407179bda89afad5e  ./tests/test_artifact_provenance.py
e21599174f642a9c2577bf6bd981ed808490cd990ea16c0239383bc3acf8d74a  ./tests/test_classic_artifact_provenance.py
ec1db7efbbf5f30ce81e5e04d9c3e32b140288221d2ed075869233b2d6d21210  ./tests/test_cle_host_components.py
4e687e075f9754322303eb1e7be7d29f7eac14e0bc449d839d57f253878d98ff  ./tests/test_execution_dispatch.py
a423af4319ebaddfe6260764dfd02f5ba24a26f3d9d40de3af0d91abaf5425d8  ./tests/test_hardening_integration.py
7be7ef008e759f795a67ed0525279e2166969af1338a1d51a0681a87aaaa09d8  ./tests/test_hardening_integration_ui.js
f68868b2062ebfb7a749651999a56cc34fa2ab50f0c133f54632e1a7a14402a6  ./tests/test_nz220_public_read_liveness.py
32138d41996962ba96520b5e31bd219a77fb7163b64506ef238b9b466dd3b99b  ./tests/test_nz242_changed_read_callers.py
6fdff19887bfe2c97ecd6cee0ead5ec6926bd99cf76804ad8f4f350f3cc3de7c  ./tests/test_nz252_operator_mutations.py
85b7597e765ac6497bd9a5ab99305b058765177c1922b8c1f3a1381bdf2c9774  ./tests/test_nz255_operator_admission_busy.py
9cf8f3f1e7cadabd9e24ee8484330f7948f4c5c8f957b9b9337c1923805d8c0b  ./tests/test_nz261_successor_boundaries.py
91f730d8fdf16a323443017dc18bbbb0bd2c9139210e25baf579f7f61f2319ca  ./tests/test_nz262_revision.py
11f7a81746d2e50bb8ea216c5bf17d970de5d29f30975210e418239ab540aa2a  ./tests/test_nz262_revision_extra.py
9d0995eaf5ae3449abbd8bb3a439a2beb1178e4239e287f2c5950dea2446595c  ./tests/test_nz262_revision_ui.js
9cbfbdb048e2ba9af0f1f5886b21fe42337cc9e7cf795452a46a07848e6ef726  ./tests/test_operator_pairing.py
23650dd4efef11871450d5326b0dec649b4cb79332257b5c3653b5582e105743  ./tests/test_operator_pairing_ui.js
851267cff9dc957793b0a30582a635b97de8460f67e6292ebd6805f9304a7de3  ./tests/test_security_control.py
d872c3ae29443764bf0aa71af96fcf9c75e646db64b1f133b828546ef8c35ebc  ./tests/test_security_state_recovery.py
bc26e3ee1e5570ab6dc1ded3a6069c6f1c0ae441cd479d0162837d9fea13e448  ./tests/test_stop_admission.py
e77821f612da90743195d44b41ca5c8d3169dd019cd94bfaacc5af49771faa7e  ./tool_ecosystem.py
4c8e0d950cc76e56ecb92920118e58a4cc2bb5408a3f94e5898cd837375773d6  ./wind_demo.py
f0d76af51849b2559fc33b6ebf4d27213bdb05100a36ef53592cf482213984df  guard-final-new.py
9fccd832d6ded54d03056fd2a4af77558e8a11a4efc63d05a86b0704022c0a64  guard-final-legacy.py
2cebd2a8bc2fc1e2100cffb163f876599b33566c23ea5b7cc08cc1da046be577  guard-final-boundaries.py
7951dd22cc20ee6358a7fbdb62cbf29d2c010fbd3ab261548b89208fde8db412  guard-final-extra.py
742b82f02df909e9b862b6117c9ce999ea5ef06b88aa8221356cf5efcdf606b3  node-guard.cjs
a8a657f0f400aaba7eb06c843210cb92fabc65fa5a304a554c68f6ed398d3c1a  guard-final-authority.py
```

### Intended delta Git blobs
```text
5f46730866db710eeaee76b0fc55bf2f667dc3a3  app.py
2935b59e9419cbb7ef04663cbd31d7c158150dd9  engine.py
6bed9a0ad6373692b4f83bd1517553164c416527  execution_authority.py
2182ee453204e21cb91e685e00809641f6446a6f  http_routes.py
b042982e10e6aa3b9ecaff25d988f2cbda6eec90  quotas.py
f659ed43f8a3d07dff27966860f703106326d029  security_control.py
72e63d5f64b43166caba15183140f90ae065c86e  security_state.py
aac93c29ea605c6ebf436d5a72554ab243f27d32  static/ui.js
8305fb007d683d81473b4358f0eb81c4b0708c7a  tests/test_nz262_revision.py
2b5635e2e7e7ff3665e02097e2ee244e95b36eec  tests/test_nz262_revision_extra.py
19c2fe43611c4276ca1705fc367e5beef03d9933  tests/test_nz262_revision_ui.js
```
