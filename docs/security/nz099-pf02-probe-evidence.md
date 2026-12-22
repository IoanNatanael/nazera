# NZ-099 — PF02 staging probe evidence (WORKER DOT)

**Candidate only, synthetic/mock qualification.** Exact sole base: `4dfe24d192bc0eae4f126349773889c5482b63d0` (NZ-098), new branch `candidate/nz099-pf02-probe-evidence`. Learning OFF / Restricted / Free-only. NZ-097 cleanup remains UNKNOWN; no rerun. `UNQUALIFIED` root trust, `HOLD_NATIVE`, no operational admission.

## Delta and evidence contract

- `run_probe()` checks exact integer effective UID and GID 65534 before profile/ABI validation and before any root or source open in the probe. Wrong or unavailable identity fails closed with stage `identity`, no staging attempts. This is not a proof of supplementary groups, capabilities, interpreter startup isolation or independently trusted root.
- Retains fixed PROFILE's exact 13 ordered paths and 11,590,679 bytes, pinned NZ-091 helper implementations, descriptor resolution, all-source validation before memfd attempts, original aggregate status/counters/bounds and START/END markers. Existing profile, contract, controller, authority and sealed staging files are unchanged.
- `objects` contains ordered evidence for each successfully read, validated and closed source (all 13 required for diagnostic success). Each row has `path`, actual `size`, SHA-256 computed over actual validated bytes, `source` [dev,ino], `source_cleanup`, `memfd` [dev,ino] when validated, actual `seals` mask observed after seal/readback, `readback` (true only after exact bounded comparison including EOF and post-readback metadata/seals), and `memfd_cleanup`. Source cleanup describes that source and its opened ancestors; root/batch cleanup remains an aggregate requirement. The source rows in a failed partial capture are only the validated prefix, never fabricated for an unread object. Memfd cleanup states NOT_ATTEMPTED, UNCONFIRMED, CLEAN, UNCERTAIN distinguish no attempt, attempted but not confirmed, and local close outcomes. Incomplete row fields cannot pass; aggregate uncertainty is sticky. Numeric FD not published or retried.
- `inspect_capture(stdout, stderr, exit_code)` validates exact framing and ASCII, combined maximum 8192 bytes, duplicate JSON keys at all levels, exact fields/types, exact canonical profile/hash/size/order, exact IDs and aggregate counts/byte sum, 64-bit nonnegative device and positive inode integers, distinct source and memfd identities (same source device, no source/memfd overlap), seal mask 15, boolean readback true, CLEAN rows and aggregate, euid/egid 65534, native HOLD and root UNQUALIFIED. Rejects booleans in integer fields, unknown/missing fields, duplicate identities/paths, swapped rows, incomplete/error or nonzero exit captures (physical timing external and not checked here). With otherwise complete consistent evidence and nonempty stderr within bound, returns global HOLD, `components=OBSERVED_WITH_STDERR` and the validated self-reported rows; malformed/incomplete captures return HOLD/UNCONFIRMED/empty rows. `classify_capture` keeps the status-only interface. Warning text is not trusted or interpreted as permission. Neither clean diagnostic capture nor component observations attest native termination or authorize execution.

## Artifact and test campaign

Generated script: **19,766 ASCII bytes**, SHA-256 `9f73c62994ba39dfc0ed27434bc0d4bdf68cd4d50a7b6d6bccbc131754972890`. Offline compilation only; guest main never executed. One isolated Linux cloud campaign, Python 3.13.5 `-I -S -B`, isolated temp directory and cleared environment. Loaded script definitions under a non-main test namespace; FakeOS and mock syscall/fcntl only, synthetic bytes replacing real source content in test namespace, no actual root/source inspection, memfd/WSL/bwrap/native execution, PC, CI/provider/M130 or launcher. Preserved all 8 prior test methods (capture oracle strengthened to require rows); 4 new regression methods: effective UID/GID refusal, exact row schema/concordance and bounds, warning observation separation, partial evidence. Also checks actual fake producer rows including per-object clean/uncertain and parser concordance, not just hand-constructed aggregate success. **12/12 PASS, exit 0**. Full pre/post digest and output below; imported repository dependencies pinned to the base.

```text
PRE SHA256
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
77eac10eb967c07843915884478bdc04f889cd7d9fb769894a67cb8752587779  tools/wsl_pf02_contract.py
c673adc683ea1ed85974b81be3a55566fd47c483b217b74ef8089a1448ac97ec  tools/wsl_pf02_diagnostic.py
4f984a9cada219f6f1acaa481656d99ea2e20e8f366fc0e0bbae92c0e39f5a8d  tools/wsl_pf02_sealed_staging.py
5e9c3fd3c3f09bd27d0ff6738f96bb666ff80929bec74227c24e009f496ffd52  tools/wsl_pf02_staging_probe.py
425e63ad78dd6c0ddc3b05560ccadd64dda596cc4ba8f3d2001cbac05febe070  tests/test_wsl_pf02_staging_probe.py
PYTHON 3.13.5
SCRIPT 19766 9f73c62994ba39dfc0ed27434bc0d4bdf68cd4d50a7b6d6bccbc131754972890 ASCII True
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
Ran 12 tests in 0.373s

OK
METHODS 12 FAILURES 0 ERRORS 0 SKIP 0
EXIT 0
POST SHA256
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
77eac10eb967c07843915884478bdc04f889cd7d9fb769894a67cb8752587779  tools/wsl_pf02_contract.py
c673adc683ea1ed85974b81be3a55566fd47c483b217b74ef8089a1448ac97ec  tools/wsl_pf02_diagnostic.py
4f984a9cada219f6f1acaa481656d99ea2e20e8f366fc0e0bbae92c0e39f5a8d  tools/wsl_pf02_sealed_staging.py
5e9c3fd3c3f09bd27d0ff6738f96bb666ff80929bec74227c24e009f496ffd52  tools/wsl_pf02_staging_probe.py
425e63ad78dd6c0ddc3b05560ccadd64dda596cc4ba8f3d2001cbac05febe070  tests/test_wsl_pf02_staging_probe.py
```

This is no qualification of physical Linux/WSL execution, trusted runtime closure, host deadline/I/O/drain/cleanup, root provenance, whole-process containment or resource reclamation. Captured guest self-report is not an independent receipt. Keep NZ-097 UNKNOWN and no new host execution absent a separate operator mandate. No changes to main, NEXUS, runtime product or previous policy.
