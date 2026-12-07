# Worker 2 Q1 — requirements crosswalk

The requirement descriptions are from the pinned [compliance matrix](../../infrastructure-compliance-v0.12.4.md) and [local qualification handoff](../../hardening-local-qualification.md). Test names below identify candidates' committed tests or the independent adapter cases recorded in the local receipt. **PASS** describes only a demonstrated scenario. **PARTIAL** means the executed tests cover a subset of a requirement. **NOT TESTED** identifies a gap in these Q1 results.

## Normative scenarios

| Requirement | Executed evidence | Q1 disposition and boundary |
| --- | --- | --- |
| ST-01, ST-02 · Unknown capability, missing grant | `test_unknown_and_missing_permissions` | PASS for the tested requests and missing grant. |
| ST-04, ST-05 · Changed arguments, reused lease | `test_lease_binding_and_single_use`; `test_transport_requires_durable_quota_receipt_and_is_single_use` | PASS for request binding, repeat dispatch and repeat transport admission in the tested paths. |
| ST-06 · Revocation after admission | `test_revocation_prevents_real_adapter_dispatch`; `test_interrupt_and_runtime_recheck`; `test_revocation_after_connect_prevents_first_write` | PARTIAL. The synthetic events cover the adapter and simulated first-write boundary. Full race and native lifecycle coverage is outside Worker 2's result. |
| ST-07 · Direct adapter without authority | Independent `AdapterTests`; `test_missing_lease_cannot_finalize_success` | PARTIAL. Dispatch without a lease was refused, an admitted request completed, and finalization without a lease was refused. Alternate sink inventory remains NOT TESTED. |
| ST-08 · Last reservation concurrency | Independent `ReservationTests.test_last_call` | PASS for the specified two-thread scenario, 100/100. |
| ST-23 · Artifact replacement after verification | `test_exact_bytes_and_no_reopen`; `test_classic_context_rejects_substituted_result`; `test_write_receipt_matches_published_bytes_not_reopened_path` | PARTIAL. Snapshot and digest behavior passed. Native output provenance and filesystem race coverage remain NOT TESTED. |
| ST-28 · Unauthorized provider | `test_route_and_data_classification`; `test_transport_requires_durable_quota_receipt_and_is_single_use` | PARTIAL. Route and classification denials and synthetic receipt admission passed. The full provider adapter matrix remains NOT TESTED. |
| ST-29 · Unauthorized sensitive HTTP | Independent `HTTPControls.test_origin_and_token`; `test_artifacts_are_downloads_with_inert_http_headers`; authorized and refused export controls | PARTIAL. The tested private routes enforced token and Origin on loopback. Full route and framing coverage remains NOT TESTED. |
| ST-30 · Interruption during reservation | `test_fault_windows_preserve_charges_and_exclude_exact_replay`; `test_quota_reservation_rolls_back_duplicate_execution_link` | PARTIAL. Five synthetic interruption phases and 100/100 rollback repetitions passed. Cross-store reconciliation remains NOT TESTED. |
| ST-31 · Missing or corrupt authority state | `test_missing_and_corrupt_policy_fail_closed`; `RecoveryAnchorTests` | PARTIAL. Corrupt policy, missing database, stale state and transaction cases passed. Simultaneous loss of related databases and anchors remains NOT TESTED. |
| ST-38 · Backup and restore | `RecoveryAnchorTests`; `test_quota_restore_cannot_discard_reservation`; `test_sqlite_backup_retains_uncertain_and_stop_latch`; `test_additive_schema_backup_and_restore_preserve_history` | PARTIAL. Selected synthetic restore checks passed. Coordinated full-profile restore remains NOT TESTED. |
| ST-39 · Secret in persistence, error or export | `PersistenceSecretTests`; `ExportGuardTests`; `test_text_export_is_available_at_actual_download_boundary`; `test_known_secret_is_blocked_at_actual_download_boundary` | PARTIAL. Known-marker refusals and positive text export passed. Exhaustive write, export and encoding inventory remains NOT TESTED. |
| ST-41 · Unknown external result | `test_fault_windows_preserve_charges_and_exclude_exact_replay`; `test_unknown_effect_cannot_be_replayed_in_new_operator_session`; linked quota receipt checks | PARTIAL. Synthetic recovery retained recorded or uncertain effects and refused exact replay. Actual delivery and full provider reconciliation remain NOT TESTED. |
| ST-42 · HTTP overload | `test_overload_is_bounded_and_recovers` | PARTIAL. The reduced worker ceiling produced 503 and recovered to a successful health response. Broader load and stop-under-load coverage is outside this result. |
| ST-43 · Restart replay | `test_fault_windows_preserve_charges_and_exclude_exact_replay`; `test_unknown_effect_cannot_be_replayed_in_new_operator_session` | PARTIAL. Exact replay was denied in the tested recovery paths. Semantic deduplication remains NOT TESTED. |
| ST-44 · Revoke during mission | `test_revocation_prevents_real_adapter_dispatch`; `test_interrupt_and_runtime_recheck`; `test_revocation_after_connect_prevents_first_write` | PARTIAL. The tested revocation paths withheld dispatch or the first mocked write. Full target cleanup and race coverage are outside this result. |

## Other requirement families

| Requirement | Executed evidence | Q1 disposition and boundary |
| --- | --- | --- |
| SEC-01–06; AUD-I-06; LEASE-01–11 | Adapter controls and the 11 lease regressions in the run | PARTIAL. The numbered LEASE references are listed as a range in the handoff. No verified one-to-one mapping from every ID to an executed test is claimed. |
| RUN-01, RUN-04; HARD-04, HARD-08; RACE-01–13 | Last-call and duplicate-link campaigns; joined transaction rollback, exclusive activity and configuration; durable receipt and recovery scenarios | PARTIAL. Both designated campaigns achieved 100/100. Exhaustive mapping to the 13 numbered RACE cases and cross-ledger reconciliation remain NOT TESTED. |
| AUD-I-01; HTTP-01–04 | ST-29 and ST-42 rows | PARTIAL within the loopback fixtures, protected routes and reduced worker ceiling. |
| AUD-I-02; DATA-01–03 | ST-23 row and safe-download header check | PARTIAL within the tested snapshot, digest and download paths. |
| AUD-I-03; DATA-04; HARD-05 | ST-39 row | PARTIAL within the tested synthetic marker paths. |
| AUD-I-05; HARD-06 | ST-31 and ST-38 rows | PARTIAL within the selected databases and anchors. |
| AUD-I-08 · Persistence exclusivity | `test_operator_configuration_excludes_active_execution`; `test_activity_is_exclusive_and_owner_bound` | PARTIAL. Specific configuration and activity gates passed. Full persistence caller coverage remains NOT TESTED. |
| HARD-01–03 · OS, network and resources | Q0 evidence reused, with Q1 guest and host preflight | PASS for the qualification session's observed isolation controls. Product runtime resource enforcement is outside this result. |
| DOC-01–02; AUD-I-09/10 · Candidate execution boundary | `test_production_lab_cannot_be_enabled_by_image_environment` | PASS for continued denial in the tested fixture. Docker, evaluator isolation and runtime cleanup remain NOT TESTED. |
| Requirements without executed evidence | No corresponding Q1 Worker 2 tests | NOT TESTED here. This includes native solver and lifecycle checks, Learning integration and lesson promotion, real-provider behavior and capabilities outside the Q1 mandate. |

## Test inventory

The independent cases live only in the retained qualification evidence. The committed test cases come from the pinned candidate.

- **Adapter** — `AdapterTests.test_exact_product_positive_and_negative`.
- **Lease** — `test_security_control.py`: unknown or missing permission, binding and single use, expiry, route and data classification, corrupt or missing policy, joined rollback, owner-bound activity and deadline accounting. `test_execution_dispatch.py`: missing lease at finalization, operator configuration exclusivity and durable transport receipt.
- **RACE** — `ReservationTests.test_last_call` and `test_quota_reservation_rolls_back_duplicate_execution_link`, each executed 100 times.
- **ST-39** — all five `PersistenceSecretTests`, all four `ExportGuardTests` and the two download boundary tests named above.
- **ST-41 / ST-44** — two simulated recovery cases and three revocation cases named above.
- **ST-38** — all five `RecoveryAnchorTests` and the three backup or restore tests named above.
- **HTTP** — `HTTPControls.test_origin_and_token`, `test_artifacts_are_downloads_with_inert_http_headers` and `test_overload_is_bounded_and_recovers`.
- **Artifacts / gate** — three exact-byte, digest and receipt tests in ST-23, plus the synthetic Python Lab denial test.
