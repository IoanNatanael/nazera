# NZ-035 — Host-owned local TrustAnchor candidate

**LOCAL_D1_CANDIDATE / HOLD_REAL / HOLD_EXTERNAL_BOUNDARY / NO_NATIVE_ADMISSION**. Exact base `be5ce93a3e51251542e6906e91c0cc43ee580267`, tree `ead49c898153a015a8239fa69cb83cd405fb2e0f`. Implements the structural `TrustAnchor` protocol (reserve, verify, advance, invalidate) without modifying the SQLite authority, controller, or NZ-015. No transport or runtime connection.

## Small local model

A trusted operator application would have to provide a designated, existing, pristine private parent directory and explicitly invoke provision on one new child path. The POSIX candidate checks parent/child ownership and restrictive mode; does not change permissions of existing files. The parent-wide exclusive `.wsb-anchor-owner` guard is created and synced first, binding a random session UUID. Any existing entry in that parent prevents fresh provisioning, and a competing provisioner cannot create a second guard. The child directory and initial state are created exclusively, never overwritten nor loaded as live authority. A failure may leave partial files or the guard; no cleanup, restart, backup restore, reset or automatic retry.

Global scope means the **one operator-registered private parent root**, not arbitrary paths chosen by a caller or an authenticated machine-wide registry. A different pristine root could be provisioned by a trusted caller only after distinct operator authorization/reconciliation; the local API cannot authenticate that authorization or prove that an attacker did not choose another root. Hence HOLD_REAL and no integration into admission of actual work.

The live witness consists of session UUID, process identity, exact store UUID/head, expected bytes and file identities in memory; no local file alone creates a launch authority. Python copy, deepcopy and serialization of the live object are refused. PID checks deny inherited use across process identity change (not a general process-bound cryptographic capability). The live object serializes operations using RLock. No host process or network operation is launched.

- reserve: one valid canonical store UUID, sequence zero, exact lowercase SHA-256 shape. Second or wrong reservation latches HOLD. verify: exact head+store, live object and expected private directory, guard, state bytes/identities and absence of HOLD/abandoned staging. Stale revision, identity, rollback, corruption, replacement or missing state latches HOLD.
- advance: verify prior exact head, next sequence with distinct digest, atomically publish same-directory staged state via replace, fsync file and directory, exact post-write readback, verify again. The lock makes CAS linearizable for trusted callers on the one live object. The parent guard excludes additional provisioners in that root. SQLite still has separate transactional ordering (anchor first); if SQLite subsequently fails, its existing logic denies on head mismatch.
- invalidate is global even if the supplied store is wrong; sets the irreversible in-memory latch first, attempts exclusive HOLD marker creation and synced readback separately from SQLite. An existing marker, including corrupted/untrusted content, denies live operations. hold_persisted reports observed successful marker write/sync/readback, not a physical power-loss guarantee. On I/O failure, it remains false and the session remains held. No successful operation is returned after an observed persistence failure. Removing the marker does not restore in-memory authority; reopened objects are always HOLD.
- reopen: no reader recovers a live session from the disk. If an existing private root/child is trustworthy enough to access, attempt durable HOLD marker, without reconstructing the previous head or store. Missing/untrusted directory is not recreated. Existing live handle sees a marker at subsequent verification. Manual reconciliation and new distinct operator authorization are required outside this API.

## Trust boundaries and remaining HOLD_REAL

D1 functional trusted host: local guard and live high-water witness detect **observable** rollback, stale head, copied/replaced files, loss of guard, revocation, untrusted storage/error. An adversary with control of host memory, parent/path selection or coordinated rollback/deletion of the entire registered root can defeat this local model. Exact bytes/metadata/hash values are not authenticated, and the two local persistence surfaces are not independent physical trust roots. Do not equate exclusive creation, filesystem replacement, process identity or RLock with global OS-effect fencing. A real Windows host ACL, durable flush semantics and actual power-loss/rollback are not qualified; the current POSIX ownership and directory-fsync requirements intentionally refuse unsupported platforms rather than relaxing checks. Blocking fsync is not physically bounded.

D2/D3: host/control-plane unavailability or compromised trust remains UNCERTAIN/HOLD; no termination claim, no new mission/relaunch. No local recovery can prove positive termination. An authenticated independent anchor (or an operator-approved trustworthy equivalent), actual atomic OS fencing and independent deadline/termination accounting remain unimplemented/unqualified. This component is a safe local subset, **not permission to execute WSB/native work**.

## Actual single focalized cloud campaign

Reviewed source before execution. Staged exactly the two new Python sources plus three unchanged pinned dependency modules in a fresh cloud temporary directory. Standard library only, private temporary filesystem/SQLite DBs, synthetic thread interleavings and I/O fault injection. Existing SQLite integration verified claim/ARMED/one slot reservation/revocation/reopen only; no OS effect. Python 3.13.5 `-I -S -B` with cleared environment and private TMPDIR, SQLite 3.46.1. Unittest discovery restricted to test_wsb_trust_anchor.py. **38 PASS, 0 failures/errors/skips, exit 0**. Pre/post SHA-256 equal. No historical suite rerun. Exact captured output:

```text
PRE-RUN HASHES
c42a6a5279548be3a6b67636629e8d0e5460b74affab522d447e76bec03808e8  tools/wsb_trust_anchor.py
6165b3fed04daad5c7486e3d354a3e82e3e272bd81a07169d6485d6620f18f7a  tests/test_wsb_trust_anchor.py
4262e078ed6e9e393f19ccf091cb38f83e50599244b19f01fcb01a5e5fdc16f0  tools/wsb_host_authority.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
Python 3.13.5
SQLite 3.46.1
test_cas_advances_exact_head_and_persists (test_wsb_trust_anchor.AnchorTests.test_cas_advances_exact_head_and_persists) ... ok
test_constructor_not_authority (test_wsb_trust_anchor.AnchorTests.test_constructor_not_authority) ... ok
test_corrupt_state_denies (test_wsb_trust_anchor.AnchorTests.test_corrupt_state_denies) ... ok
test_directory_sync_fault_after_replace_cannot_return_pass (test_wsb_trust_anchor.AnchorTests.test_directory_sync_fault_after_replace_cannot_return_pass) ... ok
test_duplicate_provision_existing_path_refused_without_overwrite (test_wsb_trust_anchor.AnchorTests.test_duplicate_provision_existing_path_refused_without_overwrite) ... ok
test_equal_bytes_replacement_detected (test_wsb_trust_anchor.AnchorTests.test_equal_bytes_replacement_detected) ... ok
test_existing_sqlite_port_integration (test_wsb_trust_anchor.AnchorTests.test_existing_sqlite_port_integration) ... ok
test_explicit_provision_and_session_identity (test_wsb_trust_anchor.AnchorTests.test_explicit_provision_and_session_identity) ... ok
test_externally_created_hold_revokes_live (test_wsb_trust_anchor.AnchorTests.test_externally_created_hold_revokes_live) ... ok
test_invalid_store_refuses (test_wsb_trust_anchor.AnchorTests.test_invalid_store_refuses) ... ok
test_invalidate_is_global_permanent (test_wsb_trust_anchor.AnchorTests.test_invalidate_is_global_permanent) ... ok
test_live_object_copy_pickle_refused (test_wsb_trust_anchor.AnchorTests.test_live_object_copy_pickle_refused) ... ok
test_lost_global_guard_latches_and_root_cannot_be_reprovisioned (test_wsb_trust_anchor.AnchorTests.test_lost_global_guard_latches_and_root_cannot_be_reprovisioned) ... ok
test_malformed_digest_denies (test_wsb_trust_anchor.AnchorTests.test_malformed_digest_denies) ... ok
test_missing_directory_not_recreated (test_wsb_trust_anchor.AnchorTests.test_missing_directory_not_recreated) ... ok
test_missing_state_denies (test_wsb_trust_anchor.AnchorTests.test_missing_state_denies) ... ok
test_observable_rollback_denies_even_if_caller_uses_old_head (test_wsb_trust_anchor.AnchorTests.test_observable_rollback_denies_even_if_caller_uses_old_head) ... ok
test_post_replace_readback_corruption_refuses (test_wsb_trust_anchor.AnchorTests.test_post_replace_readback_corruption_refuses) ... ok
test_removed_hold_does_not_restore_live_authority (test_wsb_trust_anchor.AnchorTests.test_removed_hold_does_not_restore_live_authority) ... ok
test_repeated_digest_denies (test_wsb_trust_anchor.AnchorTests.test_repeated_digest_denies) ... ok
test_reserve_nonzero_sequence_refuses (test_wsb_trust_anchor.AnchorTests.test_reserve_nonzero_sequence_refuses) ... ok
test_reserve_other_store_latches_global (test_wsb_trust_anchor.AnchorTests.test_reserve_other_store_latches_global) ... ok
test_reserve_twice_latches (test_wsb_trust_anchor.AnchorTests.test_reserve_twice_latches) ... ok
test_restart_after_reserve_only_hold (test_wsb_trust_anchor.AnchorTests.test_restart_after_reserve_only_hold) ... ok
test_restart_from_pristine_state_never_ready (test_wsb_trust_anchor.AnchorTests.test_restart_from_pristine_state_never_ready) ... ok
test_second_provision_at_sibling_path_refused_in_registered_root (test_wsb_trust_anchor.AnchorTests.test_second_provision_at_sibling_path_refused_in_registered_root) ... ok
test_sequence_skip_denies (test_wsb_trust_anchor.AnchorTests.test_sequence_skip_denies) ... ok
test_sqlite_reopen_latches_local_anchor (test_wsb_trust_anchor.AnchorTests.test_sqlite_reopen_latches_local_anchor) ... ok
test_staged_crash_marker_refuses (test_wsb_trust_anchor.AnchorTests.test_staged_crash_marker_refuses) ... ok
test_stale_cas_denies (test_wsb_trust_anchor.AnchorTests.test_stale_cas_denies) ... ok
test_stale_verify_permanently_denies (test_wsb_trust_anchor.AnchorTests.test_stale_verify_permanently_denies) ... ok
test_state_directory_copy_cannot_activate (test_wsb_trust_anchor.AnchorTests.test_state_directory_copy_cannot_activate) ... ok
test_synthetic_concurrent_cas_one_success_then_hold (test_wsb_trust_anchor.AnchorTests.test_synthetic_concurrent_cas_one_success_then_hold) ... ok
test_synthetic_concurrent_reservations_one_success_then_hold (test_wsb_trust_anchor.AnchorTests.test_synthetic_concurrent_reservations_one_success_then_hold) ... ok
test_two_explicit_provisioners_same_root_at_most_one (test_wsb_trust_anchor.AnchorTests.test_two_explicit_provisioners_same_root_at_most_one) ... ok
test_verify_before_reserve_refuses (test_wsb_trust_anchor.AnchorTests.test_verify_before_reserve_refuses) ... ok
test_write_fault_latches_and_preserves_no_positive_return (test_wsb_trust_anchor.AnchorTests.test_write_fault_latches_and_preserves_no_positive_return) ... ok
test_wrong_store_verification_denies (test_wsb_trust_anchor.AnchorTests.test_wrong_store_verification_denies) ... ok

----------------------------------------------------------------------
Ran 38 tests in 0.074s

OK
POST-RUN HASHES
c42a6a5279548be3a6b67636629e8d0e5460b74affab522d447e76bec03808e8  tools/wsb_trust_anchor.py
6165b3fed04daad5c7486e3d354a3e82e3e272bd81a07169d6485d6620f18f7a  tests/test_wsb_trust_anchor.py
4262e078ed6e9e393f19ccf091cb38f83e50599244b19f01fcb01a5e5fdc16f0  tools/wsb_host_authority.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
SUITE_RETURN=0
```

No real data, credentials, Windows/WSB, native product processes, VM, fixture, simulator, network test, CI, provider, M130, NEXUS, main or permission changes. Physical qualification **NOT_RUN**.
