# NZ-087 - PF02 one-shot sealed staging transfer (NZ-083 L05)

**HOLD / DIAGNOSTIC_ONLY / HOLD_NATIVE / HOLD_EXTERNAL_BOUNDARY / NO_NATIVE_ADMISSION.**

Base `fd98a70da638e00023ee115a6b35a28ad71f77c7` on branch `candidate/nz087-pf02-staging-transfer`. Candidate implements a synthetic typed handoff contract. Learning OFF, Restricted, Free-only. NZ-084, PF02 contract and root binding are outside this delta. NZ-085 ATT-2 remains terminal NOT_EXECUTED per Project Control.

## Ownership and cleanup contract

- Staging records each descriptor's exact ProfileObject (path, kind, SHA-256 and size), its observed device/inode and its canonical absolute destination. PROFILE paths already start with `/`; the destination is equivalent to `/` plus the fixed relative path. The exact ordered 13 targets are captured from PROFILE. No target is accepted from a caller. The private binding has no workload-facing accessor.
- `transfer(TrustedStagingPort)` is a single attempt. The source and recipient locks serialize adoption against close and competing transfer. The source is initially OPEN, and the recipient must be EMPTY. The source owns cleanup during validation. Before any binding reaches the recipient, all 13 profile identities and fixed targets, distinct descriptors and device/inode pairs, size, close-on-exec, exact seals, bounded SHA-256 readback, EOF and identity/seals after readback are verified. Failure closes the source once and returns HOLD. An identity-mismatched descriptor is never closed by number because it may belong to another object. Cleanup is then uncertain.
- Adoption occurs under both locks by publishing the private batch to the recipient, invalidating the source, and entering RECEIVING. The recipient alone is responsible for cleanup once adopted. The typed abstract port's acceptance hook is confined to trusted in-process inspection of the private batch. It must not duplicate, close, export, mutate or otherwise consume the descriptors, or cause external effects. Only the exact `ACCEPTED_DIAGNOSTIC_ONLY` enum produces a positive transfer report. A refused, malformed or exceptional return triggers recipient-side cleanup and HOLD. Interruption propagates after cleanup attempt. Source close/transfer after adoption cannot touch those descriptors. The recipient's own close is single-use with a sticky result; a closed recipient cannot receive again.
- Close started first completes before transfer, which then returns HOLD. Transfer started first serializes close and replay until resolution; neither may access transferred descriptors. F01-F03 retain sticky uncertainty, copy/deepcopy/pickle refusal, and serialized cleanup. The implementation uses a reentrant lock for nested internal cleanup and trusted synchronous callbacks. Numeric descriptor close is never retried after uncertainty.
- `TrustedStagingPort` is an abstract trusted-code interface. It does not authenticate arbitrary Python subclasses or contain malicious same-process code. Ownership depends on the trusted port honoring the hook contract and exclusive FD control. No materializer, mount, writable inode copy, workload execution or generic FD API exists. Process loss, asynchronous interruption during cleanup, arbitrary reflection, fork, compromised host and external cleanup/deadline guarantees remain outside this synthetic contract; manual reconciliation is required on uncertainty.

## Single Windows isolated mock campaign - INCOMPLETE

Python 3.13.3, `python -I -S -B -X utf8 -`, six explicit source copies in a temporary directory, temporary RSA_DATA/LOCALAPPDATA, cleared environment. Only `test_wsl_pf02_sealed_staging.py` selected. The 15 original test methods are preserved and eight regression methods added (full 13-object handoff, replay/copy refusal, target/hash/seal/size/identity/profile mismatch, recipient refusal/exception/malformed response, sticky recipient cleanup, closed/untyped recipient, both orders of concurrent close/transfer, and interruption).

**Actual result: import ERROR, 0 test methods executed, suite exit 1, process exit 1.** Python's unittest loader emitted one `_FailedTest`; this is not a unit-test execution. The cleared Windows environment caused the standard-library `unittest.mock -> asyncio.windows_events -> _overlapped` import to fail with `OSError: [WinError 10106] The requested service provider could not be loaded or initialized`. No descriptor mock test ran. No second campaign was launched. No PASS claimed. Raw local log SHA-256 `78f63507673e1169f7791b5ad1bf5bdd52df86d8fd15dfea679ca4054a9f0293`; local absolute paths omitted from the public record.

```text
PRE-RUN HASHES
24446f0f3c3ac1dcb2d94cd4bfb322ff66777ffd4218223c0da088180e45dd73 tools/wsl_pf02_sealed_staging.py
cc4ea24b03606e666029c2fa6830f40a6e2bfc6a606c4d50cc52d23dcab0f893 tests/test_wsl_pf02_sealed_staging.py
17f0d5b8a1c64cf2270d67ec086f0438d1b08c45e2cd5f3ec702990b4736faad tools/wsl_pf02_diagnostic.py
5dc5e05511dd6b1624dce18b75edb093a2a2f398ccffe70f3ea0893b1b4ed41a tools/wsl_pf02_contract.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d tools/external_boundary_contract.py
test_wsl_pf02_sealed_staging (unittest.loader._FailedTest.test_wsl_pf02_sealed_staging) ... ERROR
ImportError: Failed to import test module: test_wsl_pf02_sealed_staging
OSError: [WinError 10106] The requested service provider could not be loaded or initialized
Ran 1 test in 0.000s
FAILED (errors=1)
POST-RUN HASHES
24446f0f3c3ac1dcb2d94cd4bfb322ff66777ffd4218223c0da088180e45dd73 tools/wsl_pf02_sealed_staging.py
cc4ea24b03606e666029c2fa6830f40a6e2bfc6a606c4d50cc52d23dcab0f893 tests/test_wsl_pf02_sealed_staging.py
17f0d5b8a1c64cf2270d67ec086f0438d1b08c45e2cd5f3ec702990b4736faad tools/wsl_pf02_diagnostic.py
5dc5e05511dd6b1624dce18b75edb093a2a2f398ccffe70f3ea0893b1b4ed41a tools/wsl_pf02_contract.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d tools/external_boundary_contract.py
SUITE_RETURN=1
PROCESS_EXIT=1
```

No WSL, bwrap, native execution, CI dispatch, provider, M130, NEXUS, main mutation or product activation. All pre/post file SHA-256 values match. The candidate is unqualified pending a separately authorized Windows mock campaign preserving the OS-required environment while isolating application data, with all 23 methods passing, coverage of both race orders and no cleanup/replay uncertainty. Independent review of the trusted port ownership boundary is also required before any later native mandate. STANDBY.
