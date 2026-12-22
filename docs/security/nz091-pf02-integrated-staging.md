# NZ-091 — Integrated PF02 staging and NZ-090 F01 lifecycle reentry correction

**SYNTHETIC_ONLY / HOLD_NATIVE / HOLD_EXTERNAL_BOUNDARY / NO_NATIVE_ADMISSION**. Exact parent NZ-086 `eeb93a647ec54675668f0276d5efc7d3501103d7` tree `4f893f2e3e8069838de0ea9b9a63c2c0a16b1514`. Source NZ-087 `2c69d0241a401a6f17a09bf429ce4d3d7e2144ea` tree `e8645866a78fc2793e98d353c4aeab3a507a198a`. Branch `candidate/nz091-pf02-integrated-staging`. NZ-089 separately confirmed original NZ-087 23/23 mock PASS; historical Windows import failure remains as documented. This integration is not a cherry-pick or relaunch.

## Exact intake before editing

The four staging paths were absent from the NZ-086 base. Read exact NZ-087 blobs via GitHub, verified against source tree, staged all four byte-for-byte before changing either Python file. Recomputed Git blob SHA-1 (blob header plus exact bytes) and SHA-256 for each, matched the NZ-087 reported source/test digests; both original documents retained byte-identical by reusing their exact source blob IDs. The four import modules were fetched from the **NZ-086** base, not NZ-087. Initial output (path, Git blob SHA, SHA-256, match):

```text
tools/wsl_pf02_sealed_staging.py a97900c854fe7612f1d21b0d19f96828d754de58 24446f0f3c3ac1dcb2d94cd4bfb322ff66777ffd4218223c0da088180e45dd73 MATCH
tests/test_wsl_pf02_sealed_staging.py dcb4f4a83af1037da8b4de756c381f6a952f542b cc4ea24b03606e666029c2fa6830f40a6e2bfc6a606c4d50cc52d23dcab0f893 MATCH
docs/security/nz069-pf02-sealed-staging.md 36184d984218343bee205079faaa1d15ab261e9f 5e7ccbcdd7f329b75cb2d1fe5e14132bb9675f7a7aa43a3e41fc2ef72d5213c7 MATCH
docs/security/nz087-pf02-staging-transfer.md 4a2f9988afad0d469825908b1de5a125611b1594 ad4d2096e165c087c40e945e82f84cba55e5b2293355c54fd67863988e4a04ac MATCH
tools/wsl_pf02_diagnostic.py dc978ce2b85bf10b685dcb647f7ed69b162da8eb c673adc683ea1ed85974b81be3a55566fd47c483b217b74ef8089a1448ac97ec MATCH
tools/wsl_pf02_contract.py 6db69c45f4ea9db9471ce17f452ded60876d0984 77eac10eb967c07843915884478bdc04f889cd7d9fb769894a67cb8752587779 MATCH
tools/wsb_host_controller.py 1b5032237c54713ee352db31faa6d24d154fa575 48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d MATCH
tools/external_boundary_contract.py fad26f1943e9234ae830176e421566b25c29615a 94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d MATCH
```

All existing NZ-086 paths remain unchanged in candidate. Only five added paths: both staging Python files (after F01 correction), both unchanged original reports, this new report. No change to PF02 contract, diagnostic, CANONICAL13, root binding/authority or O1–O6.

## F01 MEDIUM — cross-owner hook lifecycle reentry

Root cause: a trusted synchronous _accept_profile hook ran under source and recipient adoption locks. RLock permits same-owner recursive calls but not cycles across different owners/threads. Two concurrent pairs can each hold their own adoption locks and enter a hook which tries the other's transfer/close; both wait indefinitely.

Delta: one module-wide thread-local guard active for the synchronous hook invocation. All public lifecycle entries `transfer`, `close`, `__enter__`, `__exit__` check it **before any owner or recipient lock, descriptor access, state transition or cleanup**. Nested transfer returns typed HOLD / staging_lifecycle_reentry / UNCHANGED; nested close returns False (refused, not a cleanup assertion); enter/exit raise RuntimeError with staging_lifecycle_reentry. Applies regardless of which owner/recipient is targeted. The outer attempt keeps its legitimate state and proceeds according to the actual trusted hook result. Previous thread-local value restored in finally for normal return, refusal, exception or interruption, before internal cleanup runs. Adoption locks, binding/hash/seal/readback checks, unique ownership and sticky cleanup remain intact. No FD accessor or arbitrary new effect.

Hook contract remains trusted, synchronous, inspection-only. It must not spawn or join cross-thread lifecycle work, consume/duplicate/export/close descriptors, manipulate private fields or initiate other effects. Thread-local guard is not a sandbox against malicious code and does not guarantee OS liveness, arbitrary callback completion or physical deadline. Process crash and D2/D3 remain manual UNCERTAIN/HOLD; no retry.

## Regression and actual single integrated cloud campaign

Reviewed source and tests before running. All 23 original NZ-087 mock methods preserved; three focused methods added:
- Two distinct 13-object batches using shared fake descriptor allocator (26 distinct identities), two synchronized hook threads with Barrier, separate monotonic 8-second fixture deadline and bounded observed locks (3 seconds), daemon workers joined with deadline. Each hook calls cross-owner transfer/close and same-/cross-recipient close; the test's independent lock-entry oracle rejects *any* attempted lock from a hook before it could hang. Both legitimate transfers accepted, nested calls refused, exact distinct ownership and exactly one eventual close attempt per fake descriptor.
- Enter/exit refusal tested against own and unrelated owner/recipient using explicit no-lock sentinel, then ordinary lifecycle still works, cleanup exact.
- Guard restoration and cleanup confirmed for success, HOLD, OSError and KeyboardInterrupt, with unrelated owner unaffected until called outside the hook.

Private isolated Linux cloud temp, Python 3.13.5 -I -S -B, cleared environment/private TMPDIR, standard library. Only original staging/test suite selected, importing actual unchanged NZ-086 dependency bytes. **26/26 PASS, exit 0** (23 previous + 3 new). All memfd/fstat/seals/pread/pwrite/close operations in tests remain mock; no runtime native probe, no WSL/bwrap, subprocess native, PC, CI/provider, M130, main, permissions or integration activation. One campaign only; no rerun. Exact output, all eight pre/post SHA-256 unchanged, including both legacy documents and four actual import modules:

```text
PRE-RUN HASHES
4f984a9cada219f6f1acaa481656d99ea2e20e8f366fc0e0bbae92c0e39f5a8d  tools/wsl_pf02_sealed_staging.py
25155fd23f33a6345e343284b7378d40a129d4af4f8071abd107419667696eef  tests/test_wsl_pf02_sealed_staging.py
5e7ccbcdd7f329b75cb2d1fe5e14132bb9675f7a7aa43a3e41fc2ef72d5213c7  docs/security/nz069-pf02-sealed-staging.md
ad4d2096e165c087c40e945e82f84cba55e5b2293355c54fd67863988e4a04ac  docs/security/nz087-pf02-staging-transfer.md
c673adc683ea1ed85974b81be3a55566fd47c483b217b74ef8089a1448ac97ec  tools/wsl_pf02_diagnostic.py
77eac10eb967c07843915884478bdc04f889cd7d9fb769894a67cb8752587779  tools/wsl_pf02_contract.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
Python 3.13.5
test_close_wins_concurrent_transfer (test_wsl_pf02_sealed_staging.SealedStagingTests.test_close_wins_concurrent_transfer) ... ok
test_closed_or_untyped_recipient_and_closed_source_refused (test_wsl_pf02_sealed_staging.SealedStagingTests.test_closed_or_untyped_recipient_and_closed_source_refused) ... ok
test_concurrent_transfer_close_and_replay_serialized (test_wsl_pf02_sealed_staging.SealedStagingTests.test_concurrent_transfer_close_and_replay_serialized) ... ok
test_context_manager_cleanup_failure_sticky (test_wsl_pf02_sealed_staging.SealedStagingTests.test_context_manager_cleanup_failure_sticky) ... ok
test_cross_owner_hook_lifecycle_reentry_refused_before_any_lock (test_wsl_pf02_sealed_staging.SealedStagingTests.test_cross_owner_hook_lifecycle_reentry_refused_before_any_lock) ... ok
test_hash_mismatch_fails_before_memfd_creation (test_wsl_pf02_sealed_staging.SealedStagingTests.test_hash_mismatch_fails_before_memfd_creation) ... ok
test_hook_enter_exit_refused_for_any_owner_before_lock (test_wsl_pf02_sealed_staging.SealedStagingTests.test_hook_enter_exit_refused_for_any_owner_before_lock) ... ok
test_hook_guard_restored_on_success_refusal_exception_and_interrupt (test_wsl_pf02_sealed_staging.SealedStagingTests.test_hook_guard_restored_on_success_refusal_exception_and_interrupt) ... ok
test_missing_close_on_exec_holds_and_closes_descriptor (test_wsl_pf02_sealed_staging.SealedStagingTests.test_missing_close_on_exec_holds_and_closes_descriptor) ... ok
test_missing_object_extra_object_and_duplicate_rejected (test_wsl_pf02_sealed_staging.SealedStagingTests.test_missing_object_extra_object_and_duplicate_rejected) ... ok
test_missing_seal_holds_and_closes_partial_descriptor (test_wsl_pf02_sealed_staging.SealedStagingTests.test_missing_seal_holds_and_closes_partial_descriptor) ... ok
test_owner_cleanup_failure_is_reported (test_wsl_pf02_sealed_staging.SealedStagingTests.test_owner_cleanup_failure_is_reported) ... ok
test_owner_close_uncertain_is_sticky_and_never_retried (test_wsl_pf02_sealed_staging.SealedStagingTests.test_owner_close_uncertain_is_sticky_and_never_retried) ... ok
test_owner_concurrent_close_clean_and_uncertain (test_wsl_pf02_sealed_staging.SealedStagingTests.test_owner_concurrent_close_clean_and_uncertain) ... ok
test_owner_copy_deepcopy_pickle_refused_without_effect (test_wsl_pf02_sealed_staging.SealedStagingTests.test_owner_copy_deepcopy_pickle_refused_without_effect) ... ok
test_owner_interrupted_cleanup_latches_uncertainty (test_wsl_pf02_sealed_staging.SealedStagingTests.test_owner_interrupted_cleanup_latches_uncertainty) ... ok
test_per_object_and_aggregate_budgets_reject_before_creation (test_wsl_pf02_sealed_staging.SealedStagingTests.test_per_object_and_aggregate_budgets_reject_before_creation) ... ok
test_recipient_failure_and_uncertainty_are_terminal (test_wsl_pf02_sealed_staging.SealedStagingTests.test_recipient_failure_and_uncertainty_are_terminal) ... ok
test_recipient_interruption_cleans_without_replay (test_wsl_pf02_sealed_staging.SealedStagingTests.test_recipient_interruption_cleans_without_replay) ... ok
test_recipient_uncertain_cleanup_sticky (test_wsl_pf02_sealed_staging.SealedStagingTests.test_recipient_uncertain_cleanup_sticky) ... ok
test_second_create_error_closes_all_partial_descriptors (test_wsl_pf02_sealed_staging.SealedStagingTests.test_second_create_error_closes_all_partial_descriptors) ... ok
test_synthetic_complete_fixture_seals_and_returns_private_owner (test_wsl_pf02_sealed_staging.SealedStagingTests.test_synthetic_complete_fixture_seals_and_returns_private_owner) ... ok
test_transfer_exact_profile_one_shot (test_wsl_pf02_sealed_staging.SealedStagingTests.test_transfer_exact_profile_one_shot) ... ok
test_transfer_mismatch_never_exposes_batch (test_wsl_pf02_sealed_staging.SealedStagingTests.test_transfer_mismatch_never_exposes_batch) ... ok
test_uncertain_readback_holds_and_closes_partial_descriptor (test_wsl_pf02_sealed_staging.SealedStagingTests.test_uncertain_readback_holds_and_closes_partial_descriptor) ... ok
test_unsupported_windows_or_missing_api_has_no_positive_path (test_wsl_pf02_sealed_staging.SealedStagingTests.test_unsupported_windows_or_missing_api_has_no_positive_path) ... ok

----------------------------------------------------------------------
Ran 26 tests in 0.069s

OK
POST-RUN HASHES
4f984a9cada219f6f1acaa481656d99ea2e20e8f366fc0e0bbae92c0e39f5a8d  tools/wsl_pf02_sealed_staging.py
25155fd23f33a6345e343284b7378d40a129d4af4f8071abd107419667696eef  tests/test_wsl_pf02_sealed_staging.py
5e7ccbcdd7f329b75cb2d1fe5e14132bb9675f7a7aa43a3e41fc2ef72d5213c7  docs/security/nz069-pf02-sealed-staging.md
ad4d2096e165c087c40e945e82f84cba55e5b2293355c54fd67863988e4a04ac  docs/security/nz087-pf02-staging-transfer.md
c673adc683ea1ed85974b81be3a55566fd47c483b217b74ef8089a1448ac97ec  tools/wsl_pf02_diagnostic.py
77eac10eb967c07843915884478bdc04f889cd7d9fb769894a67cb8752587779  tools/wsl_pf02_contract.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
SUITE_RETURN=0
PROCESS_EXIT=0
```

**HOLD_NATIVE:** this demonstrates synthetic hook lifecycle and compatibility with the actual NZ-086 imports only. Independent review, trusted materialization, source/recipient authority and OS containment/cleanup qualification remain separate. No native admission.
