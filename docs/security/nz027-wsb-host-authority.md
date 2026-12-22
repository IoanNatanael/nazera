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
