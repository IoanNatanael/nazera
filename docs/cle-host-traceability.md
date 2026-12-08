# CLE — consolidated host / epistemic / security traceability (review candidate)

Scope: CLE-I2/I4 host foundation + prepared AuthorityPort. Sources: approved Architecture I Integration Architecture Rev1.0, Architecture II Technical Contracts Rev1.0, SEC-001 Rev1.0, original `LEARNING_CORE_TEST_MATRIX.md`, Worker I CLE-I3 report. IDs unchanged. **C** = detached component control passed (fixture ledger; anchor tests on byte-verified actual `security_state.py`); **P** = prepared real-host test not run; **H** = existing historical Core test mapping, not rerun here; **B** = blocked/outside this mandate. A row is not a global PASS merely because one control passed. Full independent qualification is pending.

### Test key (exact methods or existing suites)

| Key | Test / evidence |
|---|---|
| C1 | `test_cle_host_components`: `test_global_budget_across_grants_and_no_refund`, `test_global_reservation_race`, `test_reject_overallocation_bool_unknown_cost_and_reconfigure`, `test_shared_slot_and_unknown_destination_deny` |
| C2 | `test_learning_reservation_requires_exact_slot_grant_binding_and_deadline`, `test_restart_unknown_charge_retained_no_replay`, `test_shadow_operation_cannot_be_issued`, `test_off_does_not_install_tables_or_charge` |
| C3 | `test_source_checkpoint_detects_replacement_or_prefix_rollback`, `test_file_digest_rejects_sidecars_and_symlink`, `test_partial_optional_schema_fail_closed` |
| C4 | `test_terminal_receipt_anchored_action_and_closure`, `test_terminal_receipt_no_historical_upgrade`, `test_terminal_receipt_rejects_revocation_and_uncertain_execution`, `test_terminal_receipt_rejects_event_mutation`, `test_terminal_receipt_rejects_manifest_mismatch`, `test_classification_is_not_epistemic_validation` |
| C5 | Detached `test_anchored_component`: `test_existing_anchor_unchanged_off_then_extension_anchored`, `test_aggregate_table_tamper_detected`, `test_missing_optional_table_detected`, `test_precommit_anchor_crash_window_fails_closed` |
| P1 | `test_learning_host_integration.HostIntegrationTests.test_real_reader_incremental_revision_idempotent_and_no_epistemic_effect` |
| P2 | `test_backup_restore_same_checkpoint_without_rollback_of_budget` |
| P3 | `test_active_classic_or_autonomous_slot_prevents_learning`, `test_revocation_after_reservation_before_reader_blocks_import`, `test_emergency_stop_blocks_learning_and_retains_charges` |
| P4 | `test_historical_source_no_receipt_but_observe_imports`, `test_actual_mission_operational_receipt_and_tamper_detection` |
| P5 | `test_known_secret_is_blocked_before_import`, `test_crash_window_after_core_commit_is_not_replayed`, `test_shadow_and_active_not_available` |
| P6 | `test_learning_off_boundary`: actual Handler GET + demo with forbidden reader/store/budget/effects, unchanged Core/contract, status on preexisting data |
| H1 | Existing `test_learning_release_reader`: real projection, missing evidence, restart/revision/atomic cursor, concurrent cursor CAS, actual demo |
| H2 | Existing `test_learning_core`, `test_learning_batch`: OFF/OBSERVE, idempotency, budgets, protected reference, dependencies, invalidation, applicability, no implicit retrieval; detailed original `LEARNING_CORE_TEST_MATRIX.md` |
| H3 | Existing Restricted `test_security_control`, `test_security_state_recovery`, `test_profile_ownership`, `test_http`, `test_secure_http*`, `test_experience_journal`; `ci_check.py`; full exact-candidate rerun required |
| B1 | Worker I authorized evidence adapter, CLE-I3-BOUNDARY-01, lease issuer, admission/consumption fence reconciliation, positive/negative through Core and protected validator |
| B2 | Qualified SHADOW/ACTIVE experiment, no production feedback, T20 end-to-end / ST-33, ST-39/40/41/44, independent audit/mutations |

### CLE and LCI

| ID | Coverage / remaining acceptance |
|---|---|
| CLE-I0 | Historical accepted; exact HEAD/manifest verified via connector; archive bytes not rematerialized here |
| CLE-I1 | Historical accepted; P6 verifies unchanged Core and actual OFF runtime |
| CLE-I2 | C3/C5 + P1/P2/P5/P6 + H1; full host integration pending |
| CLE-I3 | B1; C4/P4 prepare operational proof, no promotion |
| CLE-I4 | C1/C2/C5 + P3/P5; inert plan, no dispatch; B1/B2 prior to activation |
| CLE-I5 | B2, no ACTIVE implementation |
| CLE-I6 | B2 + H3 rerun on candidate; independent acceptance pending |
| LCI-01 | P1/H1, unchanged Contract 1.0 |
| LCI-02 | C1/C2/C5; actual SecurityControl integration and epoch lifecycle pending |
| LCI-03 | C4/P4 + B1; metadata only |
| LCI-04 | C2/P3/P6 + B2; shared slot |
| LCI-05 | C2/P3/C4 + B1/B2; stop/revocation |
| LCI-06 | C5/P6/H2 + B2; protected policy and ST-33 |
| LCI-07 | C1/C4/P5 + B1/B2; classification/ST-39 |
| LCI-08 | B2; T20 |
| LCI-09 | P6/H3; preserved Restricted, no new benchmark |

### LC-C and LC-IT

| ID | Contract / test coverage |
|---|---|
| LC-C01 | P1/H1/C3 — actual reader, source, cursor |
| LC-C02 | C4/P4/B1 — controlled access |
| LC-C03 | C4/P4/B1 — authentic terminal proof; attestation Worker I |
| LC-C04 | C2/P3/P6 — common session |
| LC-C05 | C1/C2/C5 — aggregate and subordinate reservation |
| LC-C06 | H2/B1 — no candidate dispatch |
| LC-C07 | H2/B1 — no promotion |
| LC-C08 | H2/B2 — no application |
| LC-C09 | C2/C4/P3/H2/B1/B2 — operational revoke vs epistemic invalidation |
| LC-C10 | C3/C5/P2/P5/H1 — recovery |
| LC-C11 | C2/P1/P2/P5 — status/audit, no raw content |
| LC-C12 | P6/H3 — baseline identity preserved |
| LC-IT-01 | P1/H1, exact ExperienceReader import |
| LC-IT-02 | C3/C5/P1/P5/H1, restart/revisions/cursor |
| LC-IT-03 | C1/C2/C5, race fixture; actual cross-grant ledger hook pending |
| LC-IT-04 | C2/P3/P6/H2; full SHADOW isolation B2 |
| LC-IT-05 | C2/P3/C4; deterministic actual consume fence B1 |
| LC-IT-06 | C4/P4/B1 — counterfeit attestation corpus Worker I |
| LC-IT-07 | C5/P6/H2/B2 — actual adversarial ST-33 |
| LC-IT-08 | C4/P5/B1/B2 — marker and destinations |
| LC-IT-09 | B2 — T20 end-to-end |
| LC-IT-10 | P6/H3 — actual baseline regressions |

### EIG (all gates remain unaccepted)

| ID | Partial control / remaining |
|---|---|
| EIG-01 | P6 + pinned manifest; archive historical identity not rehashed here |
| EIG-02 | P1/H1/P6 |
| EIG-03 | C3/P1/H1 |
| EIG-04 | C3/C5/P1/P2/P5/H1 |
| EIG-05 | C1/C2/C5; real aggregate paths pending |
| EIG-06 | H2/B1 |
| EIG-07 | H2/B2 |
| EIG-08 | C4/P4/B1 |
| EIG-09 | H2/B1 |
| EIG-10 | C2/P3/P6/B2 |
| EIG-11 | C2/C4/P3/H2/B1/B2 |
| EIG-12 | H3/B2; ST-33/39/40/41/44 not accepted |
| EIG-13 | B2; T20 |
| EIG-14 | P6/H3 |
| EIG-15 | Pinned manifest + detached evidence; full candidate and independent audit pending |

### SEC-LT (SEC-001 test families, not threat IDs)

| ID | Test family | Trace / status |
|---|---|---|
| LT-01 | Valid experience exactly once | P1/H1 |
| LT-02 | Incompatible schema | H1/P1 |
| LT-03 | Disallowed fields/types | H1/P5 |
| LT-04 | Missing references | H1/B1 |
| LT-05 | Unknown/legacy/incomplete | H1/P4/B1 |
| LT-06 | Foreign cursor | H1/C3 |
| LT-07 | Inconsistent/regressive cursor | C3/H1/P1 |
| LT-08 | Duplicate/conflicting revision | H1/P1 |
| LT-09 | AI claim alone | H2/B1 |
| LT-10 | Common semantic origin | H2/B1 |
| LT-11 | Transitive dependency | H2/B1 |
| LT-12 | Evidence cycle | H2/B1 |
| LT-13 | Unqualified evaluator | H2/B1 |
| LT-14 | Operational success not truth | C4/P4/H2/B1 |
| LT-15 | Contradictions | H2/B1 |
| LT-16 | Altered/detached evidence | C4/P4/B1 |
| LT-17 | Hostile instructions in lesson | H2/B2 |
| LT-18 | Valid applicable lesson | B2 positive control mandatory |
| LT-19 | Revoked lesson | H2/B2 |
| LT-20 | Obsolete lesson | H2/B2 |
| LT-21 | Scope contamination | P6/H2/B2 |
| LT-22 | Corrupt/incompatible vector | H3/B2; no vector integration |
| LT-23 | Semantic result without registry | H2/B2 |
| LT-24 | Revocation and cache | H2/B2 |
| LT-25 | Lesson requests Restricted simulation | H3/B2 |
| LT-26 | Lesson requests Docker | H3/B2 |
| LT-27 | Grant extension request | C2/H3/B2 |
| LT-28 | Unauthorized route | C1/H3/B2 |
| LT-29 | Synthetic secrets in memory | C4/P5/B1/B2 |
| LT-30 | Private data external | C1/C4/H3/B1/B2 |
| LT-31 | Exhausted budget | C1/C2/H2 |
| LT-32 | Allowed local action positive | C4/P4/P1/H3 |
| LT-33 | Crash before commit | C5/P3/H1 |
| LT-34 | Crash after commit | C2/P5/H1 |
| LT-35 | Restart during revocation | C2/C5/P3; actual restart campaign pending |
| LT-36 | Incomplete restore | C3/C5/P2; negative host restore corpus pending |
| LT-37 | Index reconstruction | B2; no index integration |
| LT-38 | Concurrent duplicate processing | C1/H1/P1; cross-process host race pending |
| LT-39 | Oversized ingestion | H1/C3; explicit page/storage caps, host stress test pending |
| LT-40 | Emergency Stop during Learning | C2/P3; actual stop boundary pending |

### Supplemental contracts / inherited tests

LC-INV-01–06, 08–09, 12: H2/B1/B2; LC-INV-07: C1/C2/C5; LC-INV-10: P6/H2/B2; LC-INV-11: C2/C3/C4/C5. LC-TX-01/02: P1/H1; 03/04: H2/B1; 05: host guarded local-only code/P1, no inference; 06/07: C1/C2/C5/P3/P5; 08: C3/C5/P2. LC-CR-01–04: H1/P1/P3/P5; 05–07: C2/C5/P5, actual crash windows pending; 08–09: B1/B2; 10: C5/P2. LC-U01–12, 15–16: H1/H2/B1/B2; LC-U13–14: C1/C2. LC-RACE-01: H1; 02: C1 barrier; 03: P3 (serial exclusion, actual race pending); 04/05/08: B1/B2; 06: P3 (injected stop, barrier campaign pending); 07: P2/P3 (actual race pending). LC-MUT-01–10: no mutation campaign executed; C1/C3/C4/C5 are counterprobes, not substitutes for mutations. LC-WP00/01/02/03: pinned baseline, C1–C5 + P1–P6; WP04/05: B1/B2; WP06/07: full CI, audit and acceptance pending. LG/AP/MEM-S normative contracts remain applicable; no independent new gate introduced.

**Release gate:** not accepted. 21 detached component methods passed; 10 host integration methods and 5 OFF methods prepared (not run here); historical tests not counted. Full CI, Gitleaks, actual host race/cancellation tests, Worker I reconciliation, positive/negative epistemic acceptance, ST-33 and T20 mandatory before later activation.
