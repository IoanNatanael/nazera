# NZ-019-ATT-1 — Reconciliation of NZ-015 synthetic test evidence

**ORIGINAL_RUN_CORRELATED — documentation correction only. NEW_RUN: NOT_RUN.**

Original candidate: [1fa7e7b64eb98aff7cd5ea346345acd34a7c804e](https://github.com/IoanNatanael/nazera/commit/1fa7e7b64eb98aff7cd5ea346345acd34a7c804e), tree `4a2ffa259394be6fe795c8266451872b940b9295`, single parent `8c3ff4aa1ddfb8f73ca6b10015670cd930f0924b`. Checked these identities via GitHub.

## Provenance and byte correlation

The original final NZ-015 execution transcript is retained and was recovered, not regenerated. It records `sha256sum` of both staged sources in the same shell invocation immediately before the restricted Python unittest run, all 29 per-method results, the summary, CPython 3.13.5 and process exit status 0. The first, superseded development run is not used as final evidence. No new suite execution was performed in NZ-019.

The final original execution staged only the two source strings in a fresh private cloud temporary directory, with a final LF (a quoted heredoc); the interpreter was invoked with `env -i`, `-I -S -B` and standard-library unittest discovery limited to the exact test filename. The prior publication readback matched the retained source text. NZ-019 re-fetched both files at the exact candidate commit; both are byte-for-byte identical to the retained staged source inputs (ASCII/LF) and SHA-256 recalculated on those bytes matches the hashes recorded before the original unit tests.

| Source | SHA-256 recorded in original execution and independently recalculated on exact GitHub bytes | Git blob |
|---|---|---|
| tools/external_boundary_contract.py | `94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d` | `fad26f1943e9234ae830176e421566b25c29615a` |
| tests/test_external_boundary_contract.py | `7cd5f54552a79fd70410d880d240f10960966f241ad2c9e440832e785ee019dd` | `16bf8110ec91a1c0dd58007e4c3ab9bf8a601beb` |

The previous document's test-source digest was `7cd5f54552a79fd70410d880d240f1094666f241ad2c9e440832e785ee019dd` (63 characters), not a valid SHA-256. The original captured output and readback agree on the corrected 64-character digest. Only that transcription and the link to this reconciliation are changed in the prior document.

## Original captured output — verbatim

Original execution result: exit code `0`; 29 PASS, 0 FAIL, 0 ERROR, 0 SKIP. The following is the original captured combined output in its returned order (not a rerun or reconstruction):

```text
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
7cd5f54552a79fd70410d880d240f10960966f241ad2c9e440832e785ee019dd  tests/test_external_boundary_contract.py
test_all_deadline_fields_required (test_external_boundary_contract.BoundaryContractTests.test_all_deadline_fields_required) ... ok
test_all_receipt_fields_required (test_external_boundary_contract.BoundaryContractTests.test_all_receipt_fields_required) ... ok
test_armed_after_start (test_external_boundary_contract.BoundaryContractTests.test_armed_after_start) ... ok
test_bool_timestamp_denied (test_external_boundary_contract.BoundaryContractTests.test_bool_timestamp_denied) ... ok
test_boundaries_exact_deadline (test_external_boundary_contract.BoundaryContractTests.test_boundaries_exact_deadline) ... ok
test_complete_synthetic (test_external_boundary_contract.BoundaryContractTests.test_complete_synthetic) ... ok
test_deadline_extended (test_external_boundary_contract.BoundaryContractTests.test_deadline_extended) ... ok
test_duplicate_keys_denied (test_external_boundary_contract.BoundaryContractTests.test_duplicate_keys_denied) ... ok
test_empty_log (test_external_boundary_contract.BoundaryContractTests.test_empty_log) ... ok
test_extra_artifact (test_external_boundary_contract.BoundaryContractTests.test_extra_artifact) ... ok
test_fixture_wrong_run_or_command (test_external_boundary_contract.BoundaryContractTests.test_fixture_wrong_run_or_command) ... ok
test_internal_only_deadline (test_external_boundary_contract.BoundaryContractTests.test_internal_only_deadline) ... ok
test_invalid_receipt (test_external_boundary_contract.BoundaryContractTests.test_invalid_receipt) ... ok
test_missing_artifact (test_external_boundary_contract.BoundaryContractTests.test_missing_artifact) ... ok
test_missing_or_failed_case (test_external_boundary_contract.BoundaryContractTests.test_missing_or_failed_case) ... ok
test_missing_tree_field (test_external_boundary_contract.BoundaryContractTests.test_missing_tree_field) ... ok
test_nonzero_exit (test_external_boundary_contract.BoundaryContractTests.test_nonzero_exit) ... ok
test_positive_accounting_required (test_external_boundary_contract.BoundaryContractTests.test_positive_accounting_required) ... ok
test_same_controller_and_fixture (test_external_boundary_contract.BoundaryContractTests.test_same_controller_and_fixture) ... ok
test_stale_run (test_external_boundary_contract.BoundaryContractTests.test_stale_run) ... ok
test_tampering (test_external_boundary_contract.BoundaryContractTests.test_tampering) ... ok
test_teardown_over_deadline (test_external_boundary_contract.BoundaryContractTests.test_teardown_over_deadline) ... ok
test_timeout_even_when_tree_reaped (test_external_boundary_contract.BoundaryContractTests.test_timeout_even_when_tree_reaped) ... ok
test_tree_check_after_deadline (test_external_boundary_contract.BoundaryContractTests.test_tree_check_after_deadline) ... ok
test_tree_check_before_teardown (test_external_boundary_contract.BoundaryContractTests.test_tree_check_before_teardown) ... ok
test_tree_wrong_run (test_external_boundary_contract.BoundaryContractTests.test_tree_wrong_run) ... ok
test_wrong_base_or_tree (test_external_boundary_contract.BoundaryContractTests.test_wrong_base_or_tree) ... ok
test_wrong_manifest_size (test_external_boundary_contract.BoundaryContractTests.test_wrong_manifest_size) ... ok
test_wrong_mode (test_external_boundary_contract.BoundaryContractTests.test_wrong_mode) ... ok

----------------------------------------------------------------------
Ran 29 tests in 0.014s

OK
3.13.5
```

## Limitations

There is no contemporaneous post-test hash in the original transcript and no separate signed execution attestation; the recovered pre-run digests, exact staged inputs, original output and GitHub readback supply the historical correlation requested. This is evidence of a pure synthetic unit-test invocation, not native watchdog, OS containment, physical deadline or admission qualification. NZ-018 static disposition is not expanded. Physical boundary HOLD_EXTERNAL_BOUNDARY, native qualification NOT_RUN; no rerun, product code change, provider, CI, Windows, simulator or M130 in NZ-019. Learning OFF, Restricted, Free-only.

**WORKER DOT — STANDBY**
