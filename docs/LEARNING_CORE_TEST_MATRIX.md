# NAZERA v0.13.0 — Requirement / verification matrix

Scope: standalone core candidate; not an integration or release acceptance certificate. EPI-01–09 names recovered from Architecture I prior discussion; full detailed original wording was not present. EPI-10–21 are mapped to the approved requirement list. Test names are in the accompanying `tests/` modules; all fixtures are synthetic.

| ID | Requirement | Executed test(s) / implementation | Remaining evidence |
|---|---|---|---|
| EPI-01 | Separation of memory from truth | `test_ai_consensus_never_promoted`, `test_tool_success_is_not_truth`, `test_candidate_cannot_be_retrieved`, `test_disputed_experience_not_promoted` | Pinned release metadata-only ingestion tested; full host integration pending |
| EPI-02 | Learning Gate | `test_accept_true_reference_and_record_policy`, `test_refute_wrong_claim_even_convincing_metadata`, `test_wrong_criterion_not_relevant`, `test_extractor_cannot_promote_or_change_policy` | More protected validation policies beyond exact arithmetic and ideal DC resistor |
| EPI-03 | Application Gate | `test_applicable_and_incompatible_and_missing`, `test_sampled_points_are_not_an_interval`, `test_reference_dc_resistor_validates_only_exact_scope` | Actual director integration and later advanced inference |
| EPI-04 | Evidence provenance | `test_unknown_origin_blocks`, `test_immutable_revision_conflict`, `test_cyclic_evidence_rejected`, `test_evidence_retention_trigger` | Producer/artifact verification, external retention |
| EPI-05 | Adversarial validation | `test_extractor_cannot_promote_or_change_policy`, `test_active_retrieval_rejects_hostile_scope`, `test_ordinary_verification_does_not_flood_counter_scan`, `test_refute_wrong_claim_even_convincing_metadata` | Expanded blinded/adversarial suite |
| EPI-06 | Unlearning | `test_policy_revocation_and_transitive_suspension`, `test_transitive_invalidation_evidence_revision`, `test_experience_revision_suspends` | Integration across all adaptive paths |
| EPI-07 | Risk-proportional autonomy | `test_active_requires_baseline_and_explicit_experiment`, `test_live_provider_blocked_before_call`, `test_idle_required`, `test_admin_revocation_available_without_learning_budget` | Host authorization enforcement, risk-specific policies |
| EPI-08 | Continuous learning | `test_end_to_end_true_false_ai_only`, `test_resumes_saved_candidate`, `test_idempotent_ingest_and_extract`, `test_no_mandatory_lesson` | Pinned release reader import tested; real semantic provider / candidate eligibility pending |
| EPI-09 | Measurable evolution | OFF baseline metadata, `test_active_requires_baseline_and_explicit_experiment`, actual synthetic demo | Real OFF baseline and controlled experimental campaign |
| EPI-10 | Semantic provenance / dependencies | `test_duplicate_semantic_origin`, `test_autoconfirmation_from_own_lesson`, `test_transitive_invalidation_evidence_revision` | Actual common-data provenance completeness |
| EPI-11 | Unknown independence is not confirmed | `test_unknown_independence_is_not_counted`, `test_duplicate_semantic_origin`, `test_same_origin_contradiction_not_independent` | Real sources/attestations |
| EPI-12 | Validation scope/limits | `test_sampled_points_are_not_an_interval`, `test_reference_dc_resistor_validates_only_exact_scope` | More claim types |
| EPI-13 | No alternate unchecked learning path | `test_extractor_cannot_promote_or_change_policy`, `test_candidate_cannot_be_retrieved` | Audit existing application routes; integration not implemented |
| EPI-14 | Separate telemetry from persistent adaptation | No routing or execution modifications; `test_shadow_never_retrieves`, `test_observe_collects_only` | Host-level telemetry / routing integration |
| EPI-15 | Contradictions trigger reevaluation | `test_unfounded_contradiction_does_not_suspend`, `test_credible_independent_record_suspends_until_reconsidered`, `test_auto_counterrecord_and_readtime_guard`, `test_auto_counterrecord_same_origin_no_suspend`, `test_batch_counterrecord_review` | General semantic discovery and more validators |
| EPI-16 | Protected versioned policies | `test_policy_code_change_fails_closed`, `test_policy_revocation_and_transitive_suspension`, `test_admin_revocation_available_without_learning_budget` | CI / OS trust boundary |
| EPI-17 | Validator unavailable → safe failure | `test_unavailable_validator_fail_closed`, `test_exhaustion_preserves_candidate` | Host-level unavailable/cancellation behavior |
| EPI-18 | Reversible adaptive strategies | Out of scope v0.13.1 | No adaptive strategy implementation |
| EPI-19 | Advanced applicability | Out of scope v0.13.1 | Elemental gate only in v0.13.0 |
| EPI-20 | Domain regressions | Baseline records per-domain metadata | Full evaluation v0.13.2 |
| EPI-21 | Completeness | Required independent field in baseline metrics | Full scoring v0.13.2 |

## Cross-cutting acceptance

| Requirement | Executed verification |
|---|---|
| Existing data untouched | `test_existing_profile_untouched` (synthetic legacy layout; real profile migration not tested) |
| Versioned DB migration | `test_v1_to_v2_migration_preserves_data`, `test_v1_migration_rolls_back_on_invalid_record`, `test_unknown_database_and_schema_refused`, `test_scope_is_immutable_and_old_unknown_history_quarantined` |
| Restart / rollback | `test_reopen_persists_and_versioned`, `test_interrupted_sql_write_rollback`, `test_transaction_rolls_back_bad_dependency`, `test_resumes_saved_candidate`, `test_release_restart_unknown_revision_two_atomic_cursor_and_history` |
| Idempotency | `test_idempotent_ingest_and_extract`, `test_duplicate_observation_only_one_candidate`, `test_auto_counterrecord_and_readtime_guard` |
| Uncertain / historical results | `test_incomplete_legacy_is_not_promoted`, `test_unknown_outcome_not_confirmed` |
| All five logical types | `test_five_memory_types_persist` (candidate storage; not five validated policies) |
| Concurrent resources | `test_concurrent_reservations_bounded`, `test_budget_total_cannot_be_exceeded_at_creation`, `test_budget_exhaustion_preserves_saved_candidate` |
| OFF / OBSERVE / SHADOW | `test_off_does_not_read_or_consume`, `test_observe_collects_only`, `test_no_shadow_learning_during_running_mission`, `test_shadow_never_retrieves`, `test_idle_required`, `test_t18_shadow_history_is_not_implicitly_reused`, `test_active_retrieval_guard_even_if_mode_field_changes` (standalone, not real host) |
| Sensitive data | `test_sensitive_data_rejected_before_persistence`, `test_restricted_evidence_cannot_enter_learning`, `test_unknown_schema_rejected_without_cursor_advance` |
| Independent protected checks | `test_reference_ground_truth_independent_vectors`, `test_dc_reference_independent_vectors`, `test_extractor_does_not_consult_truth_evaluator` |

## Iteration 3 — independent reaudit reproductions

| Defect / invariant | Executed verification |
|---|---|
| Dictionary page and actual wire validators | `test_release_projection_ingested_without_epistemic_upgrade`; original Iteration 2 rejection independently reproduced in `audit/release-reader-capture.json` |
| Separate evidence lookup, revision 1 only; no invented attestations | `test_release_projection_ingested_without_epistemic_upgrade`, `test_missing_metadata_reference_is_not_manufactured`, `test_tampered_release_page_or_attestation_rollback` |
| Resume with unknown revision 2, immutable history, atomic cursor rollback | `test_release_restart_unknown_revision_two_atomic_cursor_and_history` |
| Concurrent cursor compare-and-swap | `test_concurrent_release_cursor_compare_and_swap` |
| T18 Shadow history not implicitly reused | `test_t18_shadow_history_is_not_implicitly_reused`, `test_scope_is_immutable_and_old_unknown_history_quarantined`, `test_active_retrieval_guard_even_if_mode_field_changes`; original Iteration 2 behavior and migration reproduced in `iteration2-reproduction.json` |
| Entire autonomous release demo | `test_actual_demo_no_inference` — SKIPPED here (complete checkout unavailable), runnable against pinned release checkout |

## Gate status

- Standalone implementation + synthetic offline tests: PASS in recorded Linux/Python environment. 83 tests collected: 82 passed, 1 skipped (full checkout demo).
- Full original repository suite and Windows acceptance: NOT RUN in this environment.
- Claude script reproduction: NOT RUN by Worker GPT I; original ZIP was unavailable here. Worker 1 reported reproducing part of the audit in its own environment; not counted as our test evidence.
- Exact v0.12.3 reader component / consumer boundary: PASS on pinned byte-verified source modules and synthetic SQLite journal; full release demo and application integration: PENDING.
- Provider live calls, production Shadow, baseline performance, ACTIVE and release: NOT AUTHORIZED / NOT VALIDATED.
