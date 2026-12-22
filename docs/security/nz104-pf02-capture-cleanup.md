# NZ-104 — PF02 capture cleanup and ownership retention

**CANDIDATE_MOCK_PASS / HOLD_WSL_DISPATCH / HOLD_NATIVE.** Base `e16ab6b0a2178d563003feb41dedd86b4611cffa` (NZ-101 integrated transport), separate branch `candidate/nz104-pf02-capture-cleanup`. NZ-097 CLEANUP_UNKNOWN unchanged. Root trust UNQUALIFIED. Learning OFF, Restricted, Free-only.

## Focused changes (NZ-103 F01/F02)

- F01: `_capture` creates an explicit in-memory ownership handoff before attempting start. Qualification deadlines remain start+45 (work), +55 (stop/drain), +60 (release/final). If time remains, one release attempt on the original owned port even when start threw or the returned identity was invalid. No stop without a valid reported owned session; no numeric PID retry. If the end deadline is observed expired, record debt instead of issuing a blocking release. A false result, exception, timeout, late return, missing identity, unconfirmed stop or incomplete exit/EOF leaves `cleanup=False` and `cleanup_debt` set. `retained_owner` holds the same port instance (excluded from repr/equality; do not serialize/copy it); `ownership_retained` and `manual_reconciliation` are explicit booleans. On confirmed timely cleanup with valid identity and lifecycle evidence, clear debt and the retained reference. `CAPTURED` remains transport-only, and additionally refuses unresolved debt/ownership. Port remains responsible for partial start and unresolved resources. No automatic release retry, relaunch, or arbitrary stop. Caller must retain the handoff and original owner under manual reconciliation; this is not durable crash recovery or a guarantee of continued control after losing the host.
- F02: existing opt-in Windows *test fixture* `_LocalPort.release` burns the release attempt, independently attempts poll/owned stop when appropriate, bounded wait, each pipe close and process handle close (only after timely matching wait/exit confirmation). Each operation checks the original absolute deadline before and after; errors/late/skipped operations accumulate sticky debt. Failed wait still allows independent pipe closes in remaining time, never closes the control handle without positive exit evidence. Any pipe failure does not suppress handle close if exit was confirmed and time remains. Prior uncertain stdin close or stop is not retried. Successful earlier stdin close is recognized without repeating it. Release is never retried, even when partial start left no child identity. The fixture retains its child reference and explicit cleanup debt; no invented cleanup. If a call consumes the remaining deadline, further operations are not dispatched: they remain debt, not silently clean. No OS deadline preemption claim.
- Fixed model argv, 8192-byte combined capture, NZ-099 script pin (19,766 ASCII bytes, SHA-256 `9f73c62994ba39dfc0ed27434bc0d4bdf68cd4d50a7b6d6bccbc131754972890`) and all original 22 test methods preserved. Exactly 3 modified Python paths and this new report; all previous contract/authority/staging sources and docs unchanged.
- Limit: model/fixture are single-owner synchronous contracts, not an actual WSL adapter or trusted global liveness mechanism. A blocking call/kernel operation cannot be interrupted by this code. Host loss or process crash may invalidate an in-memory reference; D2/D3 remain manual HOLD. A future independent host-side authority would have to durably preserve responsibility and prove bounded whole-session cleanup before any real dispatch. No runtime, credential, configuration, policy or native admission change.

## Test evidence

One isolated Linux cloud campaign, Python 3.13.5 `-I -S -B`, private temp tree, cleared environment, reviewed exact base dependencies. `subprocess.Popen` replaced with a rejecting mock for all tests. The generated script was compiled offline only, staging probe tests used their existing simulated OS, and the Windows transport fixture's release was exercised only through Python fake objects/clock, not Windows APIs. Physical Windows child test preserved, explicitly skipped/NOT_RUN. 22 original methods = 21 executed PASS + 1 NOT_RUN; 10 new focused mock methods = 10 PASS. **32 collected, 31 PASS, 1 skip, 0 failure/error, exit 0**. Includes each wait/pipe/handle failure separately, expiry during each operation, prior close/stop uncertainty, partial start crossing final deadline, failure/timeout/late release, missing lifecycle proof, retained owner and clean path. No WSL, bwrap, native process, workload, PC, M130, CI, provider, NEXUS, main or retry.

Actual SHA-256 before/after and full log (all imported product modules and three suites):

```text
PRE SHA256
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
77eac10eb967c07843915884478bdc04f889cd7d9fb769894a67cb8752587779  tools/wsl_pf02_contract.py
c673adc683ea1ed85974b81be3a55566fd47c483b217b74ef8089a1448ac97ec  tools/wsl_pf02_diagnostic.py
7dd4e140398ab52719050d3601718530928f369e5ea5ba569c10a3dfb2176066  tools/wsl_pf02_probe_capture.py
4f984a9cada219f6f1acaa481656d99ea2e20e8f366fc0e0bbae92c0e39f5a8d  tools/wsl_pf02_sealed_staging.py
5e9c3fd3c3f09bd27d0ff6738f96bb666ff80929bec74227c24e009f496ffd52  tools/wsl_pf02_staging_probe.py
ef1d25bb423472693cf019530b98d15484cb550404c4b32deb5e694f3a627bec  tests/test_wsl_pf02_probe_capture.py
592871a70114f1e889cc0883d9d8741a7164b2d00d2ea3dd12d832435f281e9d  tests/test_wsl_pf02_probe_capture_windows.py
425e63ad78dd6c0ddc3b05560ccadd64dda596cc4ba8f3d2001cbac05febe070  tests/test_wsl_pf02_staging_probe.py
PYTHON 3.13.5
SCRIPT 19766 9f73c62994ba39dfc0ed27434bc0d4bdf68cd4d50a7b6d6bccbc131754972890 ASCII True
test_cleanup_uncertain_never_retried (test_wsl_pf02_probe_capture.Tests.test_cleanup_uncertain_never_retried) ... ok
test_interleaved_binary_and_exit_before_eof (test_wsl_pf02_probe_capture.Tests.test_interleaved_binary_and_exit_before_eof) ... ok
test_missing_exit_eof_or_output (test_wsl_pf02_probe_capture.Tests.test_missing_exit_eof_or_output) ... ok
test_missing_lifecycle_retains_owner_even_if_release_true (test_wsl_pf02_probe_capture.Tests.test_missing_lifecycle_retains_owner_even_if_release_true) ... ok
test_no_stop_without_identity (test_wsl_pf02_probe_capture.Tests.test_no_stop_without_identity) ... ok
test_partial_start_expiry_retains_owner_without_release_or_stop (test_wsl_pf02_probe_capture.Tests.test_partial_start_expiry_retains_owner_without_release_or_stop) ... ok
test_partial_start_in_budget_one_release_even_without_identity (test_wsl_pf02_probe_capture.Tests.test_partial_start_in_budget_one_release_even_without_identity) ... ok
test_pin_before_dispatch (test_wsl_pf02_probe_capture.Tests.test_pin_before_dispatch) ... ok
test_release_exception_timeout_and_late_debt (test_wsl_pf02_probe_capture.Tests.test_release_exception_timeout_and_late_debt) ... ok
test_shared_limit (test_wsl_pf02_probe_capture.Tests.test_shared_limit) ... ok
test_warning_stderr_only_and_nonzero (test_wsl_pf02_probe_capture.Tests.test_warning_stderr_only_and_nonzero) ... ok
test_work_timeout_then_reserved_drain (test_wsl_pf02_probe_capture.Tests.test_work_timeout_then_reserved_drain) ... ok
test_clean_release_and_prior_confirmed_stdin (test_wsl_pf02_probe_capture_windows.MockRelease.test_clean_release_and_prior_confirmed_stdin) ... ok
test_each_close_failure_is_sticky_and_other_closes_attempted (test_wsl_pf02_probe_capture_windows.MockRelease.test_each_close_failure_is_sticky_and_other_closes_attempted) ... ok
test_expiry_during_each_operation_skips_remaining_effects (test_wsl_pf02_probe_capture_windows.MockRelease.test_expiry_during_each_operation_skips_remaining_effects) ... ok
test_poll_or_stop_failure_does_not_skip_wait_and_closes (test_wsl_pf02_probe_capture_windows.MockRelease.test_poll_or_stop_failure_does_not_skip_wait_and_closes) ... ok
test_previous_uncertain_close_or_stop_never_retried (test_wsl_pf02_probe_capture_windows.MockRelease.test_previous_uncertain_close_or_stop_never_retried) ... ok
test_wait_failure_still_closes_all_pipes_and_retains_handle (test_wsl_pf02_probe_capture_windows.MockRelease.test_wait_failure_still_closes_all_pipes_and_retains_handle) ... ok
test_local_child (test_wsl_pf02_probe_capture_windows.WindowsTransport.test_local_child) ... skipped 'explicit Windows synthetic campaign only'
test_pin (test_wsl_pf02_probe_capture_windows.WindowsTransport.test_pin) ... ok
test_capture_object_schema_exact_and_concordance (test_wsl_pf02_staging_probe.ProbeTests.test_capture_object_schema_exact_and_concordance) ... ok
test_capture_requires_exact_markers_and_data (test_wsl_pf02_staging_probe.ProbeTests.test_capture_requires_exact_markers_and_data) ... ok
test_complete_ordered_profile_then_exact_seal_cleanup (test_wsl_pf02_staging_probe.ProbeTests.test_complete_ordered_profile_then_exact_seal_cleanup) ... ok
test_drift_rejected_at_builder_and_incomplete_zero_effect (test_wsl_pf02_staging_probe.ProbeTests.test_drift_rejected_at_builder_and_incomplete_zero_effect) ... ok
test_effective_uid_gid_refused_before_any_open (test_wsl_pf02_staging_probe.ProbeTests.test_effective_uid_gid_refused_before_any_open) ... ok
test_fixed_ascii_compile_and_exact_profile_concordance (test_wsl_pf02_staging_probe.ProbeTests.test_fixed_ascii_compile_and_exact_profile_concordance) ... ok
test_partial_create_and_seal_failure_no_success (test_wsl_pf02_staging_probe.ProbeTests.test_partial_create_and_seal_failure_no_success) ... ok
test_partial_evidence_never_claims_unperformed_readback (test_wsl_pf02_staging_probe.ProbeTests.test_partial_evidence_never_claims_unperformed_readback) ... ok
test_source_failures_never_begin_staging (test_wsl_pf02_staging_probe.ProbeTests.test_source_failures_never_begin_staging) ... ok
test_stderr_components_observed_but_global_hold (test_wsl_pf02_staging_probe.ProbeTests.test_stderr_components_observed_but_global_hold) ... ok
test_tuple_allowlist_all_13_and_extra_rejected (test_wsl_pf02_staging_probe.ProbeTests.test_tuple_allowlist_all_13_and_extra_rejected) ... ok
test_uncertain_cleanup_sticky_no_retry (test_wsl_pf02_staging_probe.ProbeTests.test_uncertain_cleanup_sticky_no_retry) ... ok

----------------------------------------------------------------------
Ran 32 tests in 0.393s

OK (skipped=1)
METHODS 32 FAILURES 0 ERRORS 0 SKIP 1
EXIT 0
POST SHA256
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
77eac10eb967c07843915884478bdc04f889cd7d9fb769894a67cb8752587779  tools/wsl_pf02_contract.py
c673adc683ea1ed85974b81be3a55566fd47c483b217b74ef8089a1448ac97ec  tools/wsl_pf02_diagnostic.py
7dd4e140398ab52719050d3601718530928f369e5ea5ba569c10a3dfb2176066  tools/wsl_pf02_probe_capture.py
4f984a9cada219f6f1acaa481656d99ea2e20e8f366fc0e0bbae92c0e39f5a8d  tools/wsl_pf02_sealed_staging.py
5e9c3fd3c3f09bd27d0ff6738f96bb666ff80929bec74227c24e009f496ffd52  tools/wsl_pf02_staging_probe.py
ef1d25bb423472693cf019530b98d15484cb550404c4b32deb5e694f3a627bec  tests/test_wsl_pf02_probe_capture.py
592871a70114f1e889cc0883d9d8741a7164b2d00d2ea3dd12d832435f281e9d  tests/test_wsl_pf02_probe_capture_windows.py
425e63ad78dd6c0ddc3b05560ccadd64dda596cc4ba8f3d2001cbac05febe070  tests/test_wsl_pf02_staging_probe.py
```
