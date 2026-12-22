# NZ-077 / NZ-069-R1 — F01–F03 FD ownership and cleanup delta

**DIAGNOSTIC_ONLY / HOLD_NATIVE / HOLD_EXTERNAL_BOUNDARY / NO_NATIVE_ADMISSION**. Exact parent `7c868cb5293ddb1018198e436e4b10e0f38e953d`, tree `72be0b54c592d9d4078caf589f272048a4903cdf`; candidate `candidate/nz077-pf02-staging-owner`. NZ-072 findings refer to the prior `_SealedMemfdOwner` L124–145. NZ-075 not relaunched. Scope: only this owner's lifecycle, targeted regressions, and this report. Existing staging input validation, flags, bounded I/O, seal/readback, failure path and prior contracts unchanged.

## Corrections

| Finding | Root cause | Delta and oracle |
|---|---|---|
| F01 MEDIUM | Boolean closed conflated clean close with uncertain close. | Explicit OPEN → CLOSING → CLOSED_CLEAN or CLOSED_UNCERTAIN. A single terminal result; failure remains False even on later close/context exit, with no retry. Every descriptor from the already deduplicated staging list is attempted at most once. Success requires each close to return normally with None. Exceptions keep cleanup uncertain and other owned descriptors are attempted. Interruption (e.g. KeyboardInterrupt) propagates after latching uncertainty; subsequent calls return False without touching numeric descriptors. Context enter refuses non-OPEN and exit raises on uncertain cleanup. |
| F02 MEDIUM | Default copy and pickle protocols could duplicate the owner / numeric FD list. | Explicit TypeError guards for copy, deepcopy, reduce/reduce_ex and get/set state. Test copy.copy, copy.deepcopy and pickle protocols 0/highest; no close or extra ownership effect, original owner closes exactly once per FD. No FD accessor. |
| F03 MEDIUM | Concurrent callers could both pass the original _closed guard. | A per-owner Lock serializes check, close attempts and terminal outcome. Both callers see the same sticky clean/uncertain result. A deterministic two-thread test uses events and observed lock entry while first caller is blocked inside mock close; clean and uncertain subcases each report exactly [20,21] attempts, no second OS call per descriptor, identical results. No sleeps, no native descriptor effects. |

The initial staging report remains an observation of supplied sealed bytes, not a later cleanup certificate. The private owner is an in-process contract for trusted callers, not protection against arbitrary Python introspection, raw FD manipulation, fork/process copying, host compromise or a physical cleanup deadline. A lock may wait while close blocks; no claim to interrupt the OS. Uncertain close never reuses or retries a numeric descriptor. Process loss, D2/D3 and actual native cleanup require manual reconciliation. Native and prior PF02 contract holds are unchanged.

## Single actual synthetic cloud campaign

Reviewed changed code before test; staged only the two authorized changed Python files and four pinned unchanged import modules from exact parent in a private isolated cloud temporary directory. Python 3.13.5 -I -S -B, cleared environment, private TMPDIR, standard library; discovered only test_wsl_pf02_sealed_staging.py. **15/15 PASS, exit 0** (10 preserved + 5 new; the concurrent test exercises both clean and uncertain subcases). All descriptor operations modeled/mock, no actual memfd, seals, read/write/close of product FDs or runtime host probe. Python threading only for the specified concurrency oracle. No real POSIX staging, WSL/bwrap, subprocess native, PC, M130, provider, CI, supervisor, NEXUS, main or permissions changed. Pre/post SHA-256 for all six staged Python files match:

```text
PRE-RUN HASHES
8757579d23a379f0e539ae87002f3a88641629ff698c9ccf617da607ac3498ac  tools/wsl_pf02_sealed_staging.py
0d1d07d049109e8d0719906e4dc3ba9f612baedb6a56ae848a5c920d84ab61b7  tests/test_wsl_pf02_sealed_staging.py
17f0d5b8a1c64cf2270d67ec086f0438d1b08c45e2cd5f3ec702990b4736faad  tools/wsl_pf02_diagnostic.py
5dc5e05511dd6b1624dce18b75edb093a2a2f398ccffe70f3ea0893b1b4ed41a  tools/wsl_pf02_contract.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
Python 3.13.5
test_context_manager_cleanup_failure_sticky (test_wsl_pf02_sealed_staging.SealedStagingTests.test_context_manager_cleanup_failure_sticky) ... ok
test_hash_mismatch_fails_before_memfd_creation (test_wsl_pf02_sealed_staging.SealedStagingTests.test_hash_mismatch_fails_before_memfd_creation) ... ok
test_missing_close_on_exec_holds_and_closes_descriptor (test_wsl_pf02_sealed_staging.SealedStagingTests.test_missing_close_on_exec_holds_and_closes_descriptor) ... ok
test_missing_object_extra_object_and_duplicate_rejected (test_wsl_pf02_sealed_staging.SealedStagingTests.test_missing_object_extra_object_and_duplicate_rejected) ... ok
test_missing_seal_holds_and_closes_partial_descriptor (test_wsl_pf02_sealed_staging.SealedStagingTests.test_missing_seal_holds_and_closes_partial_descriptor) ... ok
test_owner_cleanup_failure_is_reported (test_wsl_pf02_sealed_staging.SealedStagingTests.test_owner_cleanup_failure_is_reported) ... ok
test_owner_close_uncertain_is_sticky_and_never_retried (test_wsl_pf02_sealed_staging.SealedStagingTests.test_owner_close_uncertain_is_sticky_and_never_retried) ... ok
test_owner_concurrent_close_clean_and_uncertain (test_wsl_pf02_sealed_staging.SealedStagingTests.test_owner_concurrent_close_clean_and_uncertain) ... ok
test_owner_copy_deepcopy_pickle_refused_without_effect (test_wsl_pf02_sealed_staging.SealedStagingTests.test_owner_copy_deepcopy_pickle_refused_without_effect) ... ok
test_owner_interrupted_cleanup_latches_uncertainty (test_wsl_pf02_sealed_staging.SealedStagingTests.test_owner_interrupted_cleanup_latches_uncertainty) ... ok
test_per_object_and_aggregate_budgets_reject_before_creation (test_wsl_pf02_sealed_staging.SealedStagingTests.test_per_object_and_aggregate_budgets_reject_before_creation) ... ok
test_second_create_error_closes_all_partial_descriptors (test_wsl_pf02_sealed_staging.SealedStagingTests.test_second_create_error_closes_all_partial_descriptors) ... ok
test_synthetic_complete_fixture_seals_and_returns_private_owner (test_wsl_pf02_sealed_staging.SealedStagingTests.test_synthetic_complete_fixture_seals_and_returns_private_owner) ... ok
test_uncertain_readback_holds_and_closes_partial_descriptor (test_wsl_pf02_sealed_staging.SealedStagingTests.test_uncertain_readback_holds_and_closes_partial_descriptor) ... ok
test_unsupported_windows_or_missing_api_has_no_positive_path (test_wsl_pf02_sealed_staging.SealedStagingTests.test_unsupported_windows_or_missing_api_has_no_positive_path) ... ok

----------------------------------------------------------------------
Ran 15 tests in 0.060s

OK
POST-RUN HASHES
8757579d23a379f0e539ae87002f3a88641629ff698c9ccf617da607ac3498ac  tools/wsl_pf02_sealed_staging.py
0d1d07d049109e8d0719906e4dc3ba9f612baedb6a56ae848a5c920d84ab61b7  tests/test_wsl_pf02_sealed_staging.py
17f0d5b8a1c64cf2270d67ec086f0438d1b08c45e2cd5f3ec702990b4736faad  tools/wsl_pf02_diagnostic.py
5dc5e05511dd6b1624dce18b75edb093a2a2f398ccffe70f3ea0893b1b4ed41a  tools/wsl_pf02_contract.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
SUITE_RETURN=0
```

**HOLD:** native seal/cleanup qualification and physical deadline remain separate. Historical NZ-069 evidence below is preserved as originally reported; its original owner description is superseded by this delta. No historical run repeated except the ten required focused oracles in this one campaign.

---

## Historical NZ-069 report (before NZ-077)

# NZ-069 — PF02 sealed staging diagnostic

**Candidate disposition: DIAGNOSTIC ONLY / HOLD_NATIVE / HOLD_EXTERNAL_BOUNDARY / NO_NATIVE_ADMISSION.**

Base: `83e0909698f3d798817d880cb56a59eee6580f87`; work branch: `candidate/nz069-pf02-sealed-staging`. This is independent of NZ-066. Scope is limited to the staging adapter, its focused tests, and this record.

## Contract

`stage_authorized_bytes()` accepts a complete ordered tuple for the exact 13 NZ-063 `ProfileObject` entries. The caller supplies already inspected bytes through `AuthorizedBytes`; this module never opens a path, reads a host profile, resolves aliases, or copies a runtime. It checks exact profile identity, object count/order, byte type, size, SHA-256, ELF/source type, and the NZ-063 budget of 8 MiB per object / 16 MiB aggregate before creating any memfd. Extra, missing, duplicate, reordered, wrong-sized, wrong-hash, or wrong-type inputs return HOLD.

On supported POSIX hosts, each object is copied in bounded `pwrite` chunks to a `memfd_create` descriptor with `MFD_CLOEXEC | MFD_ALLOW_SEALING`. The adapter verifies close-on-exec, applies exactly `F_SEAL_WRITE | F_SEAL_GROW | F_SEAL_SHRINK | F_SEAL_SEAL`, requires exact `F_GET_SEALS` readback, and checks bounded descriptor readback byte-for-byte and by SHA-256, including EOF and seal recheck. A private single owner retains descriptors; it has no FD accessor and closes every partial descriptor on failure. Cleanup uncertainty returns HOLD. Unsupported OS/APIs have no positive route and no writable staging fallback.

Successful status is only `STAGED_DIAGNOSTIC_ONLY`. It means those supplied bytes were copied and checked under the observed API behavior. It does not claim a kernel-guaranteed duration, complete dependency closure, `/runtime/` topology, loader compatibility, FD closure for a future workload, PF02 acceptance, native PASS, or proof authority/fence. Those remain HOLD. No real POSIX staging run was made; no WSL, bwrap, VM, installer, sudo, provider, CI, product/M130, or live inference was used.

## Focused evidence

The focused suite uses only small synthetic source bytes and mocked memfd/fcntl/read/write/close behavior. It covers exact staging, input mismatch, missing/extra/duplicate objects, missing seal readback, uncertain content readback, partial cleanup, owner cleanup uncertainty, and Windows/unsupported API rejection. POSIX behavior is **NOT_RUN** because no already-approved isolated POSIX runtime was available in this mandate.

Windows local run: `py -3 -B -m unittest tests.test_wsl_pf02_sealed_staging -v` — **10 passed**, exit 0. This campaign used mocked descriptors only; POSIX remains **NOT_RUN**. The pre/post SHA-256 values match:

| File | SHA-256 before | SHA-256 after |
|---|---|---|
| `tools/wsl_pf02_sealed_staging.py` | `c50daaebaa6259f2acdc494e34f698e89bcf30472f1741233ac99a1c6cf9cd36` | `c50daaebaa6259f2acdc494e34f698e89bcf30472f1741233ac99a1c6cf9cd36` |
| `tests/test_wsl_pf02_sealed_staging.py` | `538d549d7fe9225376393444aa4216bdf488df72e4f671cdab33e6611575f43e` | `538d549d7fe9225376393444aa4216bdf488df72e4f671cdab33e6611575f43e` |

No broader suite is implied.

## Next acceptance criteria

Keep native admission, external boundary, proof authority, and fence at HOLD. A later separately authorized task would need an existing approved isolated POSIX runtime, exact supported kernel/API evidence, descriptor-based independent seal/readback observation, close/cleanup evidence, and separate qualification for namespace layout, loader behavior, complete runtime closure, FD perimeter, and physical bounds before any native decision.
