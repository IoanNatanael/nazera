# NZ-058 / NZ-055-R1 — NZ-056-F01 consistency correction

**SYNTHETIC_ONLY / HOLD_EXTERNAL_BOUNDARY / NO_NATIVE_ADMISSION**. Exact parent `612cb201e2549ff926647498de161801f0ce5777`, tree `89b4a558abcf9917fffdd006384ad3aee03f7c78`. Scope is only NZ-056-F01 (MEDIUM).

At parent lines 554–556, O4 required positive tree accounting and O3 PASS; O5 independently required O3 PASS and complete resource accounting. Therefore a tree reporting remaining=1 could yield O4 HOLD but O5 PASS when the domain resource claimed released=true/remaining=0. Global HOLD was already enforced, but the per-obligation evidence was inconsistent.

The only source change is the O5 prerequisite: require O4 PASS instead of O3 PASS. O4 already includes O3, preserving its prerequisite. Contradictory resource and tree statements cannot now produce O5 PASS. No schema, port, time/resource bound, other behavior, physical status or native admission change.

New exact regression `test_nz056_f01_remaining_tree_contradicts_cleanup` leaves all apparent resource evidence intact (domain released=true/remaining=0), changes only independent tree remaining to 1, and asserts O3 PASS, O4 HOLD, O5 HOLD and aggregate HOLD/no native admission. All original 33 tests are retained.

## Actual single focalized cloud campaign

Reviewed source change and regression before execution. Staged only changed PF02 implementation/test and the two exact pinned unchanged import modules in isolated cloud temp. Python 3.13.5 `-I -S -B`, cleared environment/private TMPDIR; standard library, unittest discovery of test_wsl_pf02_contract.py only. **34 PASS (33 previous + 1 regression), 0 failures/errors/skips, exit 0**. Four pre/post SHA-256 match. Exact captured output:

```text
PRE-RUN HASHES
5dc5e05511dd6b1624dce18b75edb093a2a2f398ccffe70f3ea0893b1b4ed41a  tools/wsl_pf02_contract.py
284cc28c5b3667dff9533ff04ce070e204b92d91959fb9f42f2a8d5f196311d6  tests/test_wsl_pf02_contract.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
Python 3.13.5
test_complete_synthetic_only (test_wsl_pf02_contract.ContractTests.test_complete_synthetic_only) ... ok
test_independent_source_or_provenance_missing_holds (test_wsl_pf02_contract.ContractTests.test_independent_source_or_provenance_missing_holds) ... ok
test_missing_or_unverified_supervisor_receipt_holds (test_wsl_pf02_contract.ContractTests.test_missing_or_unverified_supervisor_receipt_holds) ... ok
test_missing_supervisor_receipt_no_retry (test_wsl_pf02_contract.ContractTests.test_missing_supervisor_receipt_no_retry) ... ok
test_nz056_f01_remaining_tree_contradicts_cleanup (test_wsl_pf02_contract.ContractTests.test_nz056_f01_remaining_tree_contradicts_cleanup) ... ok
test_o1_authorization_late_zero_effect (test_wsl_pf02_contract.ContractTests.test_o1_authorization_late_zero_effect) ... ok
test_o1_claim_time_consumes_work_budget (test_wsl_pf02_contract.ContractTests.test_o1_claim_time_consumes_work_budget) ... ok
test_o1_cleanup_reserve_not_extended (test_wsl_pf02_contract.ContractTests.test_o1_cleanup_reserve_not_extended) ... ok
test_o1_clock_regression_refuses_before_effect (test_wsl_pf02_contract.ContractTests.test_o1_clock_regression_refuses_before_effect) ... ok
test_o1_independent_observation_at_deadline_holds_no_late_hold_io (test_wsl_pf02_contract.ContractTests.test_o1_independent_observation_at_deadline_holds_no_late_hold_io) ... ok
test_o1_invalid_budget_no_effect (test_wsl_pf02_contract.ContractTests.test_o1_invalid_budget_no_effect) ... ok
test_o1_preflight_late_zero_effect (test_wsl_pf02_contract.ContractTests.test_o1_preflight_late_zero_effect) ... ok
test_o1_supervisor_late_cleanup_no_observation_retry (test_wsl_pf02_contract.ContractTests.test_o1_supervisor_late_cleanup_no_observation_retry) ... ok
test_o1_timeout_and_io_overflow_incomplete_or_error (test_wsl_pf02_contract.ContractTests.test_o1_timeout_and_io_overflow_incomplete_or_error) ... ok
test_o1_verification_late (test_wsl_pf02_contract.ContractTests.test_o1_verification_late) ... ok
test_o2_changed_manifest_hash_type_identity_or_link_refused_prelaunch (test_wsl_pf02_contract.ContractTests.test_o2_changed_manifest_hash_type_identity_or_link_refused_prelaunch) ... ok
test_o2_manifest_replaced_after_execution (test_wsl_pf02_contract.ContractTests.test_o2_manifest_replaced_after_execution) ... ok
test_o2_missing_transitive_dependency_unknown_or_path_escape (test_wsl_pf02_contract.ContractTests.test_o2_missing_transitive_dependency_unknown_or_path_escape) ... ok
test_o2_mount_allowlist_exact_ro_scratch_proc (test_wsl_pf02_contract.ContractTests.test_o2_mount_allowlist_exact_ro_scratch_proc) ... ok
test_o2_pin_token_or_stabilization_missing (test_wsl_pf02_contract.ContractTests.test_o2_pin_token_or_stabilization_missing) ... ok
test_o2_unknown_preflight_closure_or_enumeration_refused (test_wsl_pf02_contract.ContractTests.test_o2_unknown_preflight_closure_or_enumeration_refused) ... ok
test_o3_extra_privilege_socket_fd_credentials_or_interop (test_wsl_pf02_contract.ContractTests.test_o3_extra_privilege_socket_fd_credentials_or_interop) ... ok
test_o3_namespace_missing_host_alias_wrong_pid_or_unknown (test_wsl_pf02_contract.ContractTests.test_o3_namespace_missing_host_alias_wrong_pid_or_unknown) ... ok
test_o4_exact_init_and_own_tree_positive_required (test_wsl_pf02_contract.ContractTests.test_o4_exact_init_and_own_tree_positive_required) ... ok
test_o5_exact_owned_resources_and_scratch_bound (test_wsl_pf02_contract.ContractTests.test_o5_exact_owned_resources_and_scratch_bound) ... ok
test_o6_consumption_not_proven (test_wsl_pf02_contract.ContractTests.test_o6_consumption_not_proven) ... ok
test_o6_deadline_at_effect_no_effect (test_wsl_pf02_contract.ContractTests.test_o6_deadline_at_effect_no_effect) ... ok
test_o6_hold_write_failed_restart_still_refused (test_wsl_pf02_contract.ContractTests.test_o6_hold_write_failed_restart_still_refused) ... ok
test_o6_missing_ports_no_effect (test_wsl_pf02_contract.ContractTests.test_o6_missing_ports_no_effect) ... ok
test_o6_restart_single_use_authority_refuses_even_after_success (test_wsl_pf02_contract.ContractTests.test_o6_restart_single_use_authority_refuses_even_after_success) ... ok
test_o6_revoked_after_authorize_before_effect (test_wsl_pf02_contract.ContractTests.test_o6_revoked_after_authorize_before_effect) ... ok
test_o6_simulated_crash_after_effect_restart_never_relaunches (test_wsl_pf02_contract.ContractTests.test_o6_simulated_crash_after_effect_restart_never_relaunches) ... ok
test_o6_verifier_refusal_no_effect (test_wsl_pf02_contract.ContractTests.test_o6_verifier_refusal_no_effect) ... ok
test_supervisor_does_not_claim_manifest_or_isolation_enforcement (test_wsl_pf02_contract.ContractTests.test_supervisor_does_not_claim_manifest_or_isolation_enforcement) ... ok

----------------------------------------------------------------------
Ran 34 tests in 0.014s

OK
POST-RUN HASHES
5dc5e05511dd6b1624dce18b75edb093a2a2f398ccffe70f3ea0893b1b4ed41a  tools/wsl_pf02_contract.py
284cc28c5b3667dff9533ff04ce070e204b92d91959fb9f42f2a8d5f196311d6  tests/test_wsl_pf02_contract.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
SUITE_RETURN=0
```

HOLD_EXTERNAL_BOUNDARY / NO_NATIVE_ADMISSION unchanged. Physical gateway, anti-rollback and independent actual Linux evidence remain unqualified. D2/D3 UNCERTAIN/HOLD manual, no auto-retry. No PF01, real WSL/bwrap, subprocess native, PC, CI/provider/M130, main, NEXUS or permission changes.

---

# Historical NZ-055 evidence (unchanged)

The report below is the original baseline evidence. R1 supersedes only the O5 prerequisite and adds its regression; the old 33-test run is not R1 evidence.

# NZ-055 — PF02 Bounded Portable Sandbox contract (NZ-053 design)

**SYNTHETIC_ONLY / HOLD_EXTERNAL_BOUNDARY / NO_NATIVE_ADMISSION**. Exact base `eaf63d7639ba6b130f3816347a87305094b2d661`, tree `547f0b020fb8f8111430422dc2cd1b0b6cda9b9e`. NZ-052 DESIGN_READY scope reproduced in NZ-055-ATT-1; no dependency on historical chat access. NZ-053 terminal blocked delivery not relaunched. No previous component modified.

## Model / trust boundary

Runner is a one-shot orchestration/evidence contract, not a Linux implementation of HostTransport WSB. It imports the existing Budget and Fence semantics and NZ-015 time bounds; it follows NZ-015's separation of full lifetime, accounted tree, evidence integrity and permanently non-admitting synthetic verdict. It does **not** call the original fixture validator with a fabricated NZ-015 fixture or baseline. POSIX anchor candidate is unchanged; its single-use, non-recovery semantics are expressed through a separately deadline-bounded SessionAuthority port, not claimed as a qualified physical anti-rollback root.

There are four injected ports only: bounded SessionAuthority, independently bounded OuterSupervisor (Windows/WSL outer control), separately sourced IndependentLinuxEvidence, and independent ProofVerifier. No default trusted port, launch commands, OS APIs or effects. The latter must authenticate the exact plan/fence/evidence provenance and qualify the supervisor and Linux sources before execution; opaque proofs and booleans alone cannot authenticate anything. Tests inject deterministic in-memory fakes and record an abstract effect only.

## O1–O6

- **O1 — bounded lifetime:** nonblocking local single-use entrance; trusted monotonic clock arms before plan validation, claim, preflight or any potentially blocking port call. Reuse Budget.stop_ms as cleanup reserve and confirm_ms as independent confirmation reserve. Work cutoff = armed + total - cleanup - confirm; cleanup cutoff = deadline - confirm. Pass absolute cuts, never a new timeout. One supervisor call owns runtime *and* cleanup; it is contractually required to bound every call/capture, refuse lack of physical control and begin cleanup before work cutoff. The request limits aggregate stdout/stderr to 65,536 bytes, with positive complete capture. Preflight/authorization by work cutoff; ordered effect/work/cleanup timestamps and receipt/verification by cleanup cutoff; separately observed evidence and final verification before deadline. Late/timeout/overflow/error/clock regression HOLD. No retry, even if a physical effect may already have occurred. There is no physical interruption primitive; a blocked supervisor/kernel could defeat this model, and a check after return is not a watchdog.
- **O2 — frozen runtime and mounts:** caller's independently approved fixed manifest enumerates exactly one PYTHON and one CLI plus reachable transitive dependencies, sorted canonical relative paths, type, stable object ID, size/hash and exact dependency edges. Refuse missing/unreachable/duplicate objects, path escape, file/ancestor conflicts, aliases, unverified hashes and link count other than one. Bounded manifest (128 objects). Independent preflight proves completeness/root/pinned regular objects/dependency closure; final snapshot and pin token must match exactly with stabilization through cleanup. Exact canonical mount allowlist: each manifest object read-only at /runtime/<relative path>, one private 32 MiB scratch and own read-only proc bound to the proven PID namespace; no arbitrary additions, aliases or host mount. Actual namespace setup and runtime enforcement are required of the future supervisor *before* any runtime effect, not implemented here. No real file hash or transitive dependency analysis performed; expected manifest and independent completeness are prerequisites.
- **O3 — positive isolation:** mandatory user, mount, pid, net, ipc, uts, cgroup namespace identity pairs with distinct sandbox/host IDs, independent complete namespace/mount enumeration, own proc, maintained through exit; unprivileged nonzero uid/gid, no supplementary groups, all five capability sets zero, no_new_privs. Positive independently enumerated and enforced empty external networking (no device or down loopback only, no route), sockets blocked/absent, Windows interop blocked/absent, exact bounded FDs 0/1/2, credentials inheritance blocked/absent, no host mounts or extra devices. Unknown/partial or path absence alone is not proof. Independent verifier is mandatory.
- **O4 — whole owned domain:** exact receipt-bound host init PID, non-reused init identity, namespace PID 1, same PID namespace and own domain ID; positive independent containment before runtime, exclusive domain membership, whole-tree accounting, init exit and reap, all members reaped and zero remaining. A single PID/pidfd or disappearance is insufficient.
- **O5 — resources:** complete independent own-only cleanup for exact required categories scratch, mounts, proc, namespaces, pinned objects, domain and stdio; exact run owner and reported resource identities/member inventories bound to expected mount targets, namespace IDs, manifest objects, proc/domain and FDs. Each released with zero remaining, scratch peak within exact 32 MiB. No claim of foreign-domain cleanup.
- **O6 — fence/admission:** Runner burns local one-use intent before ports; authority claim consumes globally before preflight/dispatch, with a unique run-bound fence. Physical supervisor would have to authenticate the exact preflight and atomically consume live fence/slot at effect, prove pre-runtime manifest/isolation, refuse invalid fence/expired cutoff before effect. Fake models one atomic record-only transition. A refusal sets local HOLD before bounded latch attempt. If deadline exhausted, no late blocking latch call is issued; consumed authority **must** remain non-reusable even if the hold write fails or acknowledgment is lost. No persistent implementation or physical global guarantee is supplied. Recovery/restart requires distinct manual reconciliation/authorization; never automatic relaunch.

All six mandatory checks must PASS for PASS_SYNTHETIC; O1 and O6 do not turn other missing evidence positive. Output always mode SYNTHETIC_ONLY, physical_boundary HOLD_EXTERNAL_BOUNDARY, native_admission NO_NATIVE_ADMISSION. Hold-recorded is only the synthetic port's in-time acknowledgment, not proof of durable storage. D2/D3 host/control loss remains UNCERTAIN/HOLD manual. No guarantee of bounded kernel calls, actual WSL namespaces, verified files, hardware/anti-rollback authority or native containment. Independent qualified gateway and real Linux evidence are required before any operational/native admission; this candidate cannot grant it.

## Actual single focalized cloud campaign

Reviewed source before running. Only the two authorized new Python files and the two exact pinned unchanged import modules staged in an isolated cloud temp directory. Standard library only, Python 3.13.5 `-I -S -B` with cleared environment/private TMPDIR; unittest discovery of test_wsl_pf02_contract.py only. **33 PASS, 0 failures/errors/skips, exit 0**. Pre/post four SHA-256 values match. Focused tests cover O1–O6, invalid and changed manifest, mounts, namespace/FD/credential/interop evidence, tree/reap and own resource accounting, deadline and overflow, zero fake effect on fence revocation or authorization refusal, crash/restart/hold write failure. Exact captured output:

```text
PRE-RUN HASHES
13416b17d9c73fb47a18a1ed5a4343a156d4db0565933b4f732afa35e2d3dea5  tools/wsl_pf02_contract.py
6c28566738eda5a166d775f344a8f73e1f163d1bd73b36ecc463bdd045dd701b  tests/test_wsl_pf02_contract.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
Python 3.13.5
test_complete_synthetic_only (test_wsl_pf02_contract.ContractTests.test_complete_synthetic_only) ... ok
test_independent_source_or_provenance_missing_holds (test_wsl_pf02_contract.ContractTests.test_independent_source_or_provenance_missing_holds) ... ok
test_missing_or_unverified_supervisor_receipt_holds (test_wsl_pf02_contract.ContractTests.test_missing_or_unverified_supervisor_receipt_holds) ... ok
test_missing_supervisor_receipt_no_retry (test_wsl_pf02_contract.ContractTests.test_missing_supervisor_receipt_no_retry) ... ok
test_o1_authorization_late_zero_effect (test_wsl_pf02_contract.ContractTests.test_o1_authorization_late_zero_effect) ... ok
test_o1_claim_time_consumes_work_budget (test_wsl_pf02_contract.ContractTests.test_o1_claim_time_consumes_work_budget) ... ok
test_o1_cleanup_reserve_not_extended (test_wsl_pf02_contract.ContractTests.test_o1_cleanup_reserve_not_extended) ... ok
test_o1_clock_regression_refuses_before_effect (test_wsl_pf02_contract.ContractTests.test_o1_clock_regression_refuses_before_effect) ... ok
test_o1_independent_observation_at_deadline_holds_no_late_hold_io (test_wsl_pf02_contract.ContractTests.test_o1_independent_observation_at_deadline_holds_no_late_hold_io) ... ok
test_o1_invalid_budget_no_effect (test_wsl_pf02_contract.ContractTests.test_o1_invalid_budget_no_effect) ... ok
test_o1_preflight_late_zero_effect (test_wsl_pf02_contract.ContractTests.test_o1_preflight_late_zero_effect) ... ok
test_o1_supervisor_late_cleanup_no_observation_retry (test_wsl_pf02_contract.ContractTests.test_o1_supervisor_late_cleanup_no_observation_retry) ... ok
test_o1_timeout_and_io_overflow_incomplete_or_error (test_wsl_pf02_contract.ContractTests.test_o1_timeout_and_io_overflow_incomplete_or_error) ... ok
test_o1_verification_late (test_wsl_pf02_contract.ContractTests.test_o1_verification_late) ... ok
test_o2_changed_manifest_hash_type_identity_or_link_refused_prelaunch (test_wsl_pf02_contract.ContractTests.test_o2_changed_manifest_hash_type_identity_or_link_refused_prelaunch) ... ok
test_o2_manifest_replaced_after_execution (test_wsl_pf02_contract.ContractTests.test_o2_manifest_replaced_after_execution) ... ok
test_o2_missing_transitive_dependency_unknown_or_path_escape (test_wsl_pf02_contract.ContractTests.test_o2_missing_transitive_dependency_unknown_or_path_escape) ... ok
test_o2_mount_allowlist_exact_ro_scratch_proc (test_wsl_pf02_contract.ContractTests.test_o2_mount_allowlist_exact_ro_scratch_proc) ... ok
test_o2_pin_token_or_stabilization_missing (test_wsl_pf02_contract.ContractTests.test_o2_pin_token_or_stabilization_missing) ... ok
test_o2_unknown_preflight_closure_or_enumeration_refused (test_wsl_pf02_contract.ContractTests.test_o2_unknown_preflight_closure_or_enumeration_refused) ... ok
test_o3_extra_privilege_socket_fd_credentials_or_interop (test_wsl_pf02_contract.ContractTests.test_o3_extra_privilege_socket_fd_credentials_or_interop) ... ok
test_o3_namespace_missing_host_alias_wrong_pid_or_unknown (test_wsl_pf02_contract.ContractTests.test_o3_namespace_missing_host_alias_wrong_pid_or_unknown) ... ok
test_o4_exact_init_and_own_tree_positive_required (test_wsl_pf02_contract.ContractTests.test_o4_exact_init_and_own_tree_positive_required) ... ok
test_o5_exact_owned_resources_and_scratch_bound (test_wsl_pf02_contract.ContractTests.test_o5_exact_owned_resources_and_scratch_bound) ... ok
test_o6_consumption_not_proven (test_wsl_pf02_contract.ContractTests.test_o6_consumption_not_proven) ... ok
test_o6_deadline_at_effect_no_effect (test_wsl_pf02_contract.ContractTests.test_o6_deadline_at_effect_no_effect) ... ok
test_o6_hold_write_failed_restart_still_refused (test_wsl_pf02_contract.ContractTests.test_o6_hold_write_failed_restart_still_refused) ... ok
test_o6_missing_ports_no_effect (test_wsl_pf02_contract.ContractTests.test_o6_missing_ports_no_effect) ... ok
test_o6_restart_single_use_authority_refuses_even_after_success (test_wsl_pf02_contract.ContractTests.test_o6_restart_single_use_authority_refuses_even_after_success) ... ok
test_o6_revoked_after_authorize_before_effect (test_wsl_pf02_contract.ContractTests.test_o6_revoked_after_authorize_before_effect) ... ok
test_o6_simulated_crash_after_effect_restart_never_relaunches (test_wsl_pf02_contract.ContractTests.test_o6_simulated_crash_after_effect_restart_never_relaunches) ... ok
test_o6_verifier_refusal_no_effect (test_wsl_pf02_contract.ContractTests.test_o6_verifier_refusal_no_effect) ... ok
test_supervisor_does_not_claim_manifest_or_isolation_enforcement (test_wsl_pf02_contract.ContractTests.test_supervisor_does_not_claim_manifest_or_isolation_enforcement) ... ok

----------------------------------------------------------------------
Ran 33 tests in 0.013s

OK
POST-RUN HASHES
13416b17d9c73fb47a18a1ed5a4343a156d4db0565933b4f732afa35e2d3dea5  tools/wsl_pf02_contract.py
6c28566738eda5a166d775f344a8f73e1f163d1bd73b36ecc463bdd045dd701b  tests/test_wsl_pf02_contract.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
SUITE_RETURN=0
```

No PC access, launch commands, WSL/bwrap subprocess, root, socket, native, simulator, network test, installation, provider, CI, M130, NEXUS, main or permissions. Physical test/qualification **NOT_RUN**.
