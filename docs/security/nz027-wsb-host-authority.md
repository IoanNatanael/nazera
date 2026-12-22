# NZ-031 — authority R1: volatile completion and temporal F01

## NZ-031 / NZ-027-R1 — normative correction

Status **SYNTHETIC_ONLY / NO_NATIVE_ADMISSION / HOLD_EXTERNAL_BOUNDARY**. Exact parent `a3b0437d2c70aacac03f5a5a130e951d5d69abe4`, tree `bde0775826b78394ffc7c1cf698c1c680d68493d`. NZ-029 GO_PARTIAL_SQLITE and NZ-031-ATT-1 mandate define this delta. NZ-015 is unchanged.

### Conservative live finalization

The former NZ-027 unconditional None on prompt successful commit is superseded, but the durable record remains FINALIZED_UNQUALIFIED with completion=null. Never persist Completion in SQLite; the decoder rejects a non-null completion. No persisted TERMINATED or restart reconstruction. On successful SQLite COMMIT, exact readback of the new event and record, trusted live anchor head verification and fence check, the host samples monotonic `confirmed_ms` strictly before the fixed deadline. This is the upper bound of observation of completed transaction/readback, **not an exact COMMIT timestamp**, fsync deadline, or OS termination proof.

The live store issues a volatile FinalizationReceipt holding exact record plus Completion (instance ID, fence, record revision, confirmed_ms, deadline, head sequence and digest). Receipt object identity is retained only in the live store; verification consumes it once before a new transaction/readback, requiring the same durable record, head, live anchor, fence and time budget. Any mismatch, unavailable anchor, copy/replay, lost acknowledgment or late result latches HOLD. Controller verifies the receipt shape and bindings, confirmed time in the invocation interval, exact durable readback and calls verify_completion, then checks the final monotonic clock before setting live TERMINATED. The controller does not persist qualification or rearm. This is an instantaneous synthetic lifecycle result, not a continuous liveness guarantee or native admission. New process/open-existing is always non-admissible, even if a FINALIZED_UNQUALIFIED event is present.

F01 temporal: direct journal CAS rejects future armed time and future START/STOP dispatch/finish timestamps relative to its own injected monotonic clock. Finalization revalidates the stored START/STOP chronology and checks LIST finish/observation against the host clock; timestamps are strictly bounded by relevant deadlines, never accepted merely because a theoretical budget remains. Direct port regression cases cover future dispatch/finish and observation without relying on controller validation.

### Remaining limitations

No physical trust anchor exists: tests use a synthetic high-water authority. SQLite can block on COMMIT/fsync, and checking after return cannot interrupt it. Coordinated rollback, real trust-anchor authentication, actual fencing at OS effect, host independence and physical teardown/whole-tree evidence remain HOLD. No real transport, no native/WSB admission. Operator A remains: NAZERA normal on PC; Sandbox only for autonomous isolated code; D2/D3 UNCERTAIN/HOLD require manual positive reconciliation and fresh authorization, no auto-retry.


### Real single cloud campaign

Reviewed changed sources before execution; staged exactly both changed source files, their two focalized test suites, and unchanged NZ-015 import in an isolated cloud temporary directory. Python 3.13.5 `-I -S -B`, cleared environment and private TMPDIR, SQLite 3.46.1. One unittest TestSuite from discovery of only test_wsb_host_authority.py and test_wsb_host_controller.py. **112 PASS (51 SQLite authority + 61 controller), 0 failures/errors/skips, exit 0**. 91 baseline test cases retained, with positive finalization expectations changed explicitly by this mandate (and proof-shape adapted); 21 new focalized cases. NZ-015 suite not rerun. Actual pre/post SHA-256 equal, exact captured output:

```text
PRE-RUN HASHES
4262e078ed6e9e393f19ccf091cb38f83e50599244b19f01fcb01a5e5fdc16f0  tools/wsb_host_authority.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
8e8edc8469c91304db2087011759d5968711f3f4e464c05db3c83e59612e7616  tests/test_wsb_host_authority.py
69a56b7c0efa21c6ca7cbd5f2609d524e90af8dbe3582938f1a02f84db6abec5  tests/test_wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
Python 3.13.5
SQLite 3.46.1
test_actual_controller_live_synthetic_termination_not_admission (test_wsb_host_authority.StoreTests.test_actual_controller_live_synthetic_termination_not_admission) ... ok
test_anchor_cas_failure_rollback_db (test_wsb_host_authority.StoreTests.test_anchor_cas_failure_rollback_db) ... ok
test_anchor_unavailable_no_admission (test_wsb_host_authority.StoreTests.test_anchor_unavailable_no_admission) ... ok
test_arm_cas_stale_revision (test_wsb_host_authority.StoreTests.test_arm_cas_stale_revision) ... ok
test_arm_without_claim (test_wsb_host_authority.StoreTests.test_arm_without_claim) ... ok
test_claim_durable_before_arm (test_wsb_host_authority.StoreTests.test_claim_durable_before_arm) ... ok
test_clock_regression (test_wsb_host_authority.StoreTests.test_clock_regression) ... ok
test_corrupt_database_no_recreation (test_wsb_host_authority.StoreTests.test_corrupt_database_no_recreation) ... ok
test_deadline_after_anchor_advance_leaves_mismatch (test_wsb_host_authority.StoreTests.test_deadline_after_anchor_advance_leaves_mismatch) ... ok
test_event_tampering_detected (test_wsb_host_authority.StoreTests.test_event_tampering_detected) ... ok
test_exclusive_provision_never_overwrites (test_wsb_host_authority.StoreTests.test_exclusive_provision_never_overwrites) ... ok
test_expired_operation (test_wsb_host_authority.StoreTests.test_expired_operation) ... ok
test_explicit_private_provision (test_wsb_host_authority.StoreTests.test_explicit_private_provision) ... ok
test_f01_future_arm_on_direct_port (test_wsb_host_authority.StoreTests.test_f01_future_arm_on_direct_port) ... ok
test_f01_future_list_finish_at_finalization (test_wsb_host_authority.StoreTests.test_f01_future_list_finish_at_finalization) ... ok
test_f01_future_observation_at_finalization (test_wsb_host_authority.StoreTests.test_f01_future_observation_at_finalization) ... ok
test_f01_future_start_dispatch_on_direct_port (test_wsb_host_authority.StoreTests.test_f01_future_start_dispatch_on_direct_port) ... ok
test_f01_future_start_finish_on_direct_port (test_wsb_host_authority.StoreTests.test_f01_future_start_finish_on_direct_port) ... ok
test_f01_future_stop_dispatch_and_finish_on_direct_port (test_wsb_host_authority.StoreTests.test_f01_future_stop_dispatch_and_finish_on_direct_port) ... ok
test_finalize_late_never_qualified (test_wsb_host_authority.StoreTests.test_finalize_late_never_qualified) ... ok
test_finalize_late_readback_never_qualified (test_wsb_host_authority.StoreTests.test_finalize_late_readback_never_qualified) ... ok
test_finalize_prompt_commit_produces_volatile_witness_only (test_wsb_host_authority.StoreTests.test_finalize_prompt_commit_produces_volatile_witness_only) ... ok
test_finalize_unconfirmed_observation (test_wsb_host_authority.StoreTests.test_finalize_unconfirmed_observation) ... ok
test_finalize_wrong_fence_no_proof (test_wsb_host_authority.StoreTests.test_finalize_wrong_fence_no_proof) ... ok
test_hold_durable_event_and_no_new_admission (test_wsb_host_authority.StoreTests.test_hold_durable_event_and_no_new_admission) ... ok
test_identity_mismatch (test_wsb_host_authority.StoreTests.test_identity_mismatch) ... ok
test_interleaved_claims_two_connections_fail_closed (test_wsb_host_authority.StoreTests.test_interleaved_claims_two_connections_fail_closed) ... ok
test_missing_database_no_creation (test_wsb_host_authority.StoreTests.test_missing_database_no_creation) ... ok
test_observable_rollback_against_anchor (test_wsb_host_authority.StoreTests.test_observable_rollback_against_anchor) ... ok
test_operation_deadline_not_extendable (test_wsb_host_authority.StoreTests.test_operation_deadline_not_extendable) ... ok
test_operation_order (test_wsb_host_authority.StoreTests.test_operation_order) ... ok
test_operation_slot_replay (test_wsb_host_authority.StoreTests.test_operation_slot_replay) ... ok
test_phase_not_resettable (test_wsb_host_authority.StoreTests.test_phase_not_resettable) ... ok
test_postcommit_readback_failure_consumes_admission (test_wsb_host_authority.StoreTests.test_postcommit_readback_failure_consumes_admission) ... ok
test_r1_anchor_unavailable_at_consumption (test_wsb_host_authority.StoreTests.test_r1_anchor_unavailable_at_consumption) ... ok
test_r1_confirmation_upper_bound_sampled_after_readback (test_wsb_host_authority.StoreTests.test_r1_confirmation_upper_bound_sampled_after_readback) ... ok
test_r1_copied_receipt_refuses (test_wsb_host_authority.StoreTests.test_r1_copied_receipt_refuses) ... ok
test_r1_fence_revoked_after_readback (test_wsb_host_authority.StoreTests.test_r1_fence_revoked_after_readback) ... ok
test_r1_head_invalidated_after_readback (test_wsb_host_authority.StoreTests.test_r1_head_invalidated_after_readback) ... ok
test_r1_late_before_commit_no_qualified_snapshot (test_wsb_host_authority.StoreTests.test_r1_late_before_commit_no_qualified_snapshot) ... ok
test_r1_late_consumption (test_wsb_host_authority.StoreTests.test_r1_late_consumption) ... ok
test_r1_lost_witness_controller_holds (test_wsb_host_authority.StoreTests.test_r1_lost_witness_controller_holds) ... ok
test_r1_restart_cannot_reconstruct_witness (test_wsb_host_authority.StoreTests.test_r1_restart_cannot_reconstruct_witness) ... ok
test_r1_witness_replay_latches_hold (test_wsb_host_authority.StoreTests.test_r1_witness_replay_latches_hold) ... ok
test_reopen_after_claim_crash_requires_manual (test_wsb_host_authority.StoreTests.test_reopen_after_claim_crash_requires_manual) ... ok
test_reopen_pristine_ready_never_recovers_admission (test_wsb_host_authority.StoreTests.test_reopen_pristine_ready_never_recovers_admission) ... ok
test_second_provision_other_identity_refused_by_global_anchor (test_wsb_host_authority.StoreTests.test_second_provision_other_identity_refused_by_global_anchor) ... ok
test_two_connections_contending_lock_no_retry (test_wsb_host_authority.StoreTests.test_two_connections_contending_lock_no_retry) ... ok
test_two_sequential_claims_on_fresh_connections (test_wsb_host_authority.StoreTests.test_two_sequential_claims_on_fresh_connections) ... ok
test_write_failure_latches_independent_anchor (test_wsb_host_authority.StoreTests.test_write_failure_latches_independent_anchor) ... ok
test_wrong_fence (test_wsb_host_authority.StoreTests.test_wrong_fence) ... ok
test_arm_consumes_start_budget (test_wsb_host_controller.LifecycleTests.test_arm_consumes_start_budget) ... ok
test_arm_persistence_failure_prevents_start (test_wsb_host_controller.LifecycleTests.test_arm_persistence_failure_prevents_start) ... ok
test_budget_requires_reserve (test_wsb_host_controller.LifecycleTests.test_budget_requires_reserve) ... ok
test_clock_regression (test_wsb_host_controller.LifecycleTests.test_clock_regression) ... ok
test_confirmation_persistence_consumes_deadline (test_wsb_host_controller.LifecycleTests.test_confirmation_persistence_consumes_deadline) ... ok
test_crash_after_start_intent (test_wsb_host_controller.LifecycleTests.test_crash_after_start_intent) ... ok
test_crash_after_stop_intent (test_wsb_host_controller.LifecycleTests.test_crash_after_stop_intent) ... ok
test_crash_running_requires_manual_reconciliation (test_wsb_host_controller.LifecycleTests.test_crash_running_requires_manual_reconciliation) ... ok
test_explicit_positive_confirmation_and_fixed_deadlines (test_wsb_host_controller.LifecycleTests.test_explicit_positive_confirmation_and_fixed_deadlines) ... ok
test_f01_finalization_crash_never_recovers_qualified (test_wsb_host_controller.LifecycleTests.test_f01_finalization_crash_never_recovers_qualified) ... ok
test_f01_late_commit_hold_failure_restart (test_wsb_host_controller.LifecycleTests.test_f01_late_commit_hold_failure_restart) ... ok
test_f01_late_receipt_hold_failure_restart (test_wsb_host_controller.LifecycleTests.test_f01_late_receipt_hold_failure_restart) ... ok
test_f01_wrong_confirmation_proof (test_wsb_host_controller.LifecycleTests.test_f01_wrong_confirmation_proof) ... ok
test_f02_absent_authority_object (test_wsb_host_controller.LifecycleTests.test_f02_absent_authority_object) ... ok
test_f02_authority_consumed_on_crash_before_arm (test_wsb_host_controller.LifecycleTests.test_f02_authority_consumed_on_crash_before_arm) ... ok
test_f02_failed_arm_and_hold_old_ready_restart (test_wsb_host_controller.LifecycleTests.test_f02_failed_arm_and_hold_old_ready_restart) ... ok
test_f02_global_latch_rejects_different_ready_id_after_failure (test_wsb_host_controller.LifecycleTests.test_f02_global_latch_rejects_different_ready_id_after_failure) ... ok
test_f02_missing_authority_refuses_even_pristine_ready (test_wsb_host_controller.LifecycleTests.test_f02_missing_authority_refuses_even_pristine_ready) ... ok
test_f03_expired_at_effect_boundary (test_wsb_host_controller.LifecycleTests.test_f03_expired_at_effect_boundary) ... ok
test_f03_fence_cannot_be_reused_at_transport (test_wsb_host_controller.LifecycleTests.test_f03_fence_cannot_be_reused_at_transport) ... ok
test_f03_recovery_invalidates_previous_fence_before_effect (test_wsb_host_controller.LifecycleTests.test_f03_recovery_invalidates_previous_fence_before_effect) ... ok
test_f03_revoke_after_armed_before_effect (test_wsb_host_controller.LifecycleTests.test_f03_revoke_after_armed_before_effect) ... ok
test_f04_launch_before_dispatch_independently_valid_but_hold (test_wsb_host_controller.LifecycleTests.test_f04_launch_before_dispatch_independently_valid_but_hold) ... ok
test_f04_teardown_before_stop_dispatch_independently_valid_but_hold (test_wsb_host_controller.LifecycleTests.test_f04_teardown_before_stop_dispatch_independently_valid_but_hold) ... ok
test_failed_hold_write_leaves_armed_marker (test_wsb_host_controller.LifecycleTests.test_failed_hold_write_leaves_armed_marker) ... ok
test_incomplete_list (test_wsb_host_controller.LifecycleTests.test_incomplete_list) ... ok
test_incomplete_tree_accounting (test_wsb_host_controller.LifecycleTests.test_incomplete_tree_accounting) ... ok
test_known_start_uses_reserved_stop_after_journal_delay (test_wsb_host_controller.LifecycleTests.test_known_start_uses_reserved_stop_after_journal_delay) ... ok
test_list_after_deadline (test_wsb_host_controller.LifecycleTests.test_list_after_deadline) ... ok
test_list_command_error (test_wsb_host_controller.LifecycleTests.test_list_command_error) ... ok
test_list_missing (test_wsb_host_controller.LifecycleTests.test_list_missing) ... ok
test_list_timeout (test_wsb_host_controller.LifecycleTests.test_list_timeout) ... ok
test_missing_journal (test_wsb_host_controller.LifecycleTests.test_missing_journal) ... ok
test_no_independent_accounting (test_wsb_host_controller.LifecycleTests.test_no_independent_accounting) ... ok
test_not_explicitly_terminated (test_wsb_host_controller.LifecycleTests.test_not_explicitly_terminated) ... ok
test_nz015_integration_pass_is_synthetic_only (test_wsb_host_controller.LifecycleTests.test_nz015_integration_pass_is_synthetic_only) ... ok
test_nz015_integrity_failure_holds (test_wsb_host_controller.LifecycleTests.test_nz015_integrity_failure_holds) ... ok
test_nz015_not_enough_without_lifecycle (test_wsb_host_controller.LifecycleTests.test_nz015_not_enough_without_lifecycle) ... ok
test_nz015_wrong_timeline_holds (test_wsb_host_controller.LifecycleTests.test_nz015_wrong_timeline_holds) ... ok
test_old_ready_record_refused (test_wsb_host_controller.LifecycleTests.test_old_ready_record_refused) ... ok
test_other_instance_observation (test_wsb_host_controller.LifecycleTests.test_other_instance_observation) ... ok
test_r1_copied_receipt_refused (test_wsb_host_controller.LifecycleTests.test_r1_copied_receipt_refused) ... ok
test_r1_fence_invalidated_before_witness_verification (test_wsb_host_controller.LifecycleTests.test_r1_fence_invalidated_before_witness_verification) ... ok
test_r1_late_final_verification_holds (test_wsb_host_controller.LifecycleTests.test_r1_late_final_verification_holds) ... ok
test_r1_lost_witness_holds (test_wsb_host_controller.LifecycleTests.test_r1_lost_witness_holds) ... ok
test_r1_positive_witness_not_persisted (test_wsb_host_controller.LifecycleTests.test_r1_positive_witness_not_persisted) ... ok
test_remaining_descendants (test_wsb_host_controller.LifecycleTests.test_remaining_descendants) ... ok
test_restrictive_configuration (test_wsb_host_controller.LifecycleTests.test_restrictive_configuration) ... ok
test_stale_observation (test_wsb_host_controller.LifecycleTests.test_stale_observation) ... ok
test_start_late (test_wsb_host_controller.LifecycleTests.test_start_late) ... ok
test_start_missing (test_wsb_host_controller.LifecycleTests.test_start_missing) ... ok
test_start_timeout (test_wsb_host_controller.LifecycleTests.test_start_timeout) ... ok
test_start_wrong_id (test_wsb_host_controller.LifecycleTests.test_start_wrong_id) ... ok
test_stop_budget_spent (test_wsb_host_controller.LifecycleTests.test_stop_budget_spent) ... ok
test_stop_exit_or_missing_id_not_termination (test_wsb_host_controller.LifecycleTests.test_stop_exit_or_missing_id_not_termination) ... ok
test_stop_intent_persistence_failure (test_wsb_host_controller.LifecycleTests.test_stop_intent_persistence_failure) ... ok
test_stop_late (test_wsb_host_controller.LifecycleTests.test_stop_late) ... ok
test_stop_rejected_no_list (test_wsb_host_controller.LifecycleTests.test_stop_rejected_no_list) ... ok
test_stop_timeout_no_retry (test_wsb_host_controller.LifecycleTests.test_stop_timeout_no_retry) ... ok
test_tick_waits_and_stops_once_at_cutoff (test_wsb_host_controller.LifecycleTests.test_tick_waits_and_stops_once_at_cutoff) ... ok
test_two_ready_controllers_only_one_start (test_wsb_host_controller.LifecycleTests.test_two_ready_controllers_only_one_start) ... ok

----------------------------------------------------------------------
Ran 112 tests in 0.299s

OK
POST-RUN HASHES
4262e078ed6e9e393f19ccf091cb38f83e50599244b19f01fcb01a5e5fdc16f0  tools/wsb_host_authority.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
8e8edc8469c91304db2087011759d5968711f3f4e464c05db3c83e59612e7616  tests/test_wsb_host_authority.py
69a56b7c0efa21c6ca7cbd5f2609d524e90af8dbe3582938f1a02f84db6abec5  tests/test_wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
SUITE_RETURN=0
```

No WSB/native/VM/fixture/simulator/product subprocess/CI/provider/M130/network tests or real data/credentials. No modifications to product runtime, NZ-015, NEXUS, main or permissions.

---

# Historical NZ-027 evidence (unchanged, superseded finalization design)

The report below records the prior run and old always-None decision. It does not describe the R1 positive live-session path or qualify the new source.

# NZ-027 — SQLite host authority and journal, stage 1

**SQLITE_CANDIDATE / NO_NATIVE_ADMISSION / HOLD_EXTERNAL_BOUNDARY**. Exact base `0539d20ae733e16b6429ede19a92b6ce2aae5712`, tree `be57deab9af75302a7c331f88adb8be8b8cd2dee`. NZ-025 controller and NZ-015 contract remain unchanged. No WSB or operating-system transport, product/NEXUS integration, native qualification or operational authorization.

## Implemented contract

`Store` implements the AdmissionAuthority claim/latch and HostJournal read/CAS interfaces on a common SQLite event store. Explicit provision requires a newly created file (exclusive creation, mode 0600 on POSIX), caller-provided distinct canonical store and instance UUIDs, and an independent TrustAnchor. The parent must be an operator-controlled private directory; Windows ACLs and host path replacement resistance are not qualified. No implicit creation during open/read: SQLite URI mode rw/ro requires an existing DB. An existing path, bad schema/identity, missing/corrupt state or unavailable anchor leaves HOLD. Provisioning failure may leave a non-admissible incomplete file; it is not automatically removed, reset or retried.

- Each transaction uses a fresh connection, rollback journal DELETE, synchronous FULL, zero busy timeout, BEGIN IMMEDIATE for mutations, parameterized append-only inserts. All lifecycle fields, authority state, fence and slots are committed together as a full snapshot in the new event. Revision CAS and chained SHA-256 head check reject stale/mismatched history; verification is bounded to 64 events of at most 65536 characters each. No update/delete/reset/rearm API. Durability here is SQLite configuration and observed transaction/readback behavior; actual disk/fsync power-loss properties remain untested.
- Global claim consumes admission before ARMED; UUID fence is recorded in the same event. One-shot ordered start/stop/list *slot reservations* validate current phase, exact live fence, prior slots, exact fixed deadline and trusted head. No effect is launched. The reservation does not constitute atomic fencing at a later OS effect.
- Anchor.reserve enforces global single-use provisioning across identities; anchor.advance checks exact prior trusted head and atomically advances to new head. This precedes SQLite COMMIT deliberately: a crash, late result or failed commit after anchor advance leaves a mismatch and denial rather than rollback to an apparently safe READY. Commit followed by failed readback also denies authority. Anchor.verify must check head **and** live status; independent anchor invalidation on errors/locks/stale CAS/clock/deadline is mandatory by contract. No automatic retries. If SQLite is unavailable, the global latch depends on the independent anchor, not another write to the same DB.
- latch_hold appends a global HOLD snapshot if possible, then invalidates the independent anchor and disables the live handle. The hold event records the authority loss, not guest termination. The unchanged controller may report its own hold_persisted=false because the store denies subsequent readback after invalidation; do not infer durable global hold from that local flag, and do not infer persistence when the write failed. The store provides no launch from reopened state, even valid READY. reopen checks identity/history/anchor read-only then latches HOLD and returns a disabled handle. Manual positive reconciliation and fresh operator authorization are outside the API; no reusable authority is recovered automatically.
- The model is conservative: duplicate claim, stale CAS or slot replay poisons the entire admission rather than attempting to continue. Serialized independent transactions and the trusted anchor are the concurrency boundary; interleaved fake calls and real SQLite lock denial were tested, not a physical distributed authority or concurrent OS transport.

## Exact limitation: finalize_before

NZ-025 requires a Completion witness bound to the exact record, revision, fence, and durable commit instant strictly inside the deadline. SQLite offers no primitive that atomically proves that condition while bounding COMMIT/fsync. A timestamp acquired either before or after COMMIT is not such a guarantee.

The candidate verifies the current phase/fence/slot sequence and positive structured observation, samples injected monotonic time before transaction/append/anchor advance/COMMIT and after COMMIT/readback. It can append only FINALIZED_UNQUALIFIED without Completion; after any result (even prompt success) it latches HOLD and **returns None**. A late commit/readback or failed write cannot produce qualified TERMINATED. The unchanged controller therefore ends HOLD even with a fully positive fake observation. This is an intentional incompatibility with the positive finalization path, not an implementation of the physical time contract. It cannot be made operational by removing the HOLD.

## Trust boundary and remaining HOLD

The external TrustAnchor is a Protocol only. Tests inject an in-memory high-water mock. Hash chaining alone is not anti-rollback/authentication; coordinated rollback of both the DB and anchor, compromised host/storage, power loss, real storage ordering and trust anchor availability are not demonstrated. An independent non-rollback authority with authenticated provenance is needed, as are atomic effect fencing at the actual transport boundary and, separately, physically independent deadline/termination accounting. SQLite can block even with busy_timeout=0; the checks reject late responses but cannot interrupt a blocked fsync. No claims of physical boundedness, real global anti-rollback or WSB support. Operator A remains: NAZERA normal on PC, WSB only for autonomous isolated code; D2/D3 UNCERTAIN/HOLD manual reconciliation, no automatic relaunch, no positive claim from missing evidence.

## Actual single focalized cloud run

Reviewed sources before execution, copied only the two new files and two unchanged pinned import dependencies into a fresh private cloud temporary directory. Standard library only, SQLite temporary private DBs, fake clock/anchor/slot transport. The SQLite mutation tests affect only their temporary DBs. Python `-I -S -B` with cleared environment, private TMPDIR, unittest discovery of exactly `test_wsb_host_authority.py`. No rerun of the 56 controller tests or 29 NZ-015 tests.

**35 PASS, 0 failures/errors/skips, exit 0**. SHA-256 pre/post exact and unchanged. Captured full output:

```text
PRE-RUN HASHES
cd63cf792ff36fd3bdd5efd6ba3a0543b32bc0996a5f6125832f50b51a76f8f6  tools/wsb_host_authority.py
523e4245bf60ba8ac4bd930e44f925af33ea9c64c9e1168a6d8150bea5fa8831  tests/test_wsb_host_authority.py
195adb357be887237627231bd8d9f48a484e1cfce5c81f1c114915f7eb345e00  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
Python 3.13.5
SQLite 3.46.1
test_actual_controller_no_qualified_result (test_wsb_host_authority.StoreTests.test_actual_controller_no_qualified_result) ... ok
test_anchor_cas_failure_rollback_db (test_wsb_host_authority.StoreTests.test_anchor_cas_failure_rollback_db) ... ok
test_anchor_unavailable_no_admission (test_wsb_host_authority.StoreTests.test_anchor_unavailable_no_admission) ... ok
test_arm_cas_stale_revision (test_wsb_host_authority.StoreTests.test_arm_cas_stale_revision) ... ok
test_arm_without_claim (test_wsb_host_authority.StoreTests.test_arm_without_claim) ... ok
test_claim_durable_before_arm (test_wsb_host_authority.StoreTests.test_claim_durable_before_arm) ... ok
test_clock_regression (test_wsb_host_authority.StoreTests.test_clock_regression) ... ok
test_corrupt_database_no_recreation (test_wsb_host_authority.StoreTests.test_corrupt_database_no_recreation) ... ok
test_deadline_after_anchor_advance_leaves_mismatch (test_wsb_host_authority.StoreTests.test_deadline_after_anchor_advance_leaves_mismatch) ... ok
test_event_tampering_detected (test_wsb_host_authority.StoreTests.test_event_tampering_detected) ... ok
test_exclusive_provision_never_overwrites (test_wsb_host_authority.StoreTests.test_exclusive_provision_never_overwrites) ... ok
test_expired_operation (test_wsb_host_authority.StoreTests.test_expired_operation) ... ok
test_explicit_private_provision (test_wsb_host_authority.StoreTests.test_explicit_private_provision) ... ok
test_finalize_late_never_qualified (test_wsb_host_authority.StoreTests.test_finalize_late_never_qualified) ... ok
test_finalize_late_readback_never_qualified (test_wsb_host_authority.StoreTests.test_finalize_late_readback_never_qualified) ... ok
test_finalize_never_produces_completion_even_prompt_commit (test_wsb_host_authority.StoreTests.test_finalize_never_produces_completion_even_prompt_commit) ... ok
test_finalize_unconfirmed_observation (test_wsb_host_authority.StoreTests.test_finalize_unconfirmed_observation) ... ok
test_finalize_wrong_fence_no_proof (test_wsb_host_authority.StoreTests.test_finalize_wrong_fence_no_proof) ... ok
test_hold_durable_event_and_no_new_admission (test_wsb_host_authority.StoreTests.test_hold_durable_event_and_no_new_admission) ... ok
test_identity_mismatch (test_wsb_host_authority.StoreTests.test_identity_mismatch) ... ok
test_interleaved_claims_two_connections_fail_closed (test_wsb_host_authority.StoreTests.test_interleaved_claims_two_connections_fail_closed) ... ok
test_missing_database_no_creation (test_wsb_host_authority.StoreTests.test_missing_database_no_creation) ... ok
test_observable_rollback_against_anchor (test_wsb_host_authority.StoreTests.test_observable_rollback_against_anchor) ... ok
test_operation_deadline_not_extendable (test_wsb_host_authority.StoreTests.test_operation_deadline_not_extendable) ... ok
test_operation_order (test_wsb_host_authority.StoreTests.test_operation_order) ... ok
test_operation_slot_replay (test_wsb_host_authority.StoreTests.test_operation_slot_replay) ... ok
test_phase_not_resettable (test_wsb_host_authority.StoreTests.test_phase_not_resettable) ... ok
test_postcommit_readback_failure_consumes_admission (test_wsb_host_authority.StoreTests.test_postcommit_readback_failure_consumes_admission) ... ok
test_reopen_after_claim_crash_requires_manual (test_wsb_host_authority.StoreTests.test_reopen_after_claim_crash_requires_manual) ... ok
test_reopen_pristine_ready_never_recovers_admission (test_wsb_host_authority.StoreTests.test_reopen_pristine_ready_never_recovers_admission) ... ok
test_second_provision_other_identity_refused_by_global_anchor (test_wsb_host_authority.StoreTests.test_second_provision_other_identity_refused_by_global_anchor) ... ok
test_two_connections_contending_lock_no_retry (test_wsb_host_authority.StoreTests.test_two_connections_contending_lock_no_retry) ... ok
test_two_sequential_claims_on_fresh_connections (test_wsb_host_authority.StoreTests.test_two_sequential_claims_on_fresh_connections) ... ok
test_write_failure_latches_independent_anchor (test_wsb_host_authority.StoreTests.test_write_failure_latches_independent_anchor) ... ok
test_wrong_fence (test_wsb_host_authority.StoreTests.test_wrong_fence) ... ok

----------------------------------------------------------------------
Ran 35 tests in 0.127s

OK
POST-RUN HASHES
cd63cf792ff36fd3bdd5efd6ba3a0543b32bc0996a5f6125832f50b51a76f8f6  tools/wsb_host_authority.py
523e4245bf60ba8ac4bd930e44f925af33ea9c64c9e1168a6d8150bea5fa8831  tests/test_wsb_host_authority.py
195adb357be887237627231bd8d9f48a484e1cfce5c81f1c114915f7eb345e00  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
SUITE_RETURN=0
```

No real credentials/data, WSB, native processes, VM, fixture, simulator, network test, CI, provider, M130, main, NEXUS, Watchdog archive or product modifications. Native/physical qualification **NOT_RUN**.
