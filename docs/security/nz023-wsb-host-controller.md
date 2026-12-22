# NZ-023 — Windows Sandbox host controller, lifecycle stage 1

Status: **SYNTHETIC_ONLY / NO_NATIVE_ADMISSION**. Base: `f84eb68b22f742a400f1277c74d3418d2c91f922`, NZ-019. Operator decision 2026-12-22 13:58:56 EET (D1/D2/D3), as relayed in NZ-023-ATT-1. This is not permission to run a Windows Sandbox instance, a native fixture, or unknown code.

## Scope and trust boundary

NAZERA continues to run normally on the host. Sandboxing applies only to autonomous execution that needs isolation. The candidate contains a state machine, typed ports, and purely synthetic tests; it is not wired into the product or NEXUS. No launcher, subprocess, command string, OS API, WSB JSON parser, guest execution, host/guest file mapping, or actual watchdog is implemented.

[Microsoft WSB CLI reference](https://learn.microsoft.com/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-cli) documents preselectable identity at start, session listing, and identity-scoped stop on Windows 11 24H2. It does not document a hard physical completion deadline or positive whole-tree accounting from list disappearance. Accordingly the port exposes only typed start/list/stop, scoped to the reserved instance; the observation is an abstract future trusted host assertion, not a guessed schema or claimed capability of WSB list. No exec, share, connect or arbitrary payload.

The immutable candidate configuration rejects all networking, clipboard, mapped folders, logon command, vGPU, audio/video input and printer redirection; requires protected client. It is a restrictive typed policy, not validated WSB configuration or operational approval of a particular Windows build. The future adapter must faithfully enforce it or reject admission.

## State and budget

- The trusted journal must provision a pristine READY record explicitly with a globally unique, canonical, nonzero UUID. No UUID generation, default READY on missing storage, reset, resume or identity reuse is performed by the controller.
- ARMED is atomically appended and read back **before** start with identity, configuration and fixed monotonic absolute deadlines. Work cutoff = armed + total - stop reserve - confirmation reserve. Stop cutoff = deadline - confirmation reserve. Each operation receives its relevant absolute cutoff, never a new timeout. All command responses and persisted confirmation must arrive strictly before the applicable cutoff. A known start whose RUNNING checkpoint consumes the work budget goes directly to stop.
- READY -> ARMED -> RUNNING -> STOPPING -> CONFIRMING -> TERMINATED is the sole positive path. Start/stop intent is durable before effects. tick (called by an independent scheduler by work cutoff) or explicit stop consumes the only stop attempt; then one list/evidence observation is required. Errors, missing data, stale or mismatched identity/clock, budget exhaustion and persistence failure lead to HOLD. No retry or automatic relaunch.
- Confirmation requires successful scoped stop and list command evidence, a fresh observation after stop completion for the same UUID, complete observation, independent host source, explicit positive termination, entire tree accounted for, and zero remaining descendants. Missing ID or a successful command alone never proves termination.
- Restart with an outstanding record is HOLD and attempts to latch the uncertainty. No action follows HOLD or a stale recovered snapshot. CAS/readback makes competing stale READY attempts non-admissible. The port assumes a serialized single owner and globally exclusive journal, not a multi-controller concurrency implementation.
- Journal CAS must durably append the event and new snapshot as one transaction, reject stale revisions, and permanently reserve the instance identity. No real durable store is supplied. When writing HOLD fails, the local latch still refuses actions, and a persisted pre-effect marker stays non-admissible on restart. When even initial storage is missing/unavailable, no start is attempted; a durable HOLD cannot be claimed. A real system must fail globally closed on store loss, protect against rollback/corruption and require operator-led positive reconciliation before any new admission. No clearing API is provided.

## D1, D2 and D3

D1: fake host controls the full budget independent of guest progress when called; positive host termination accounting required. A real blocked host port cannot be interrupted by this synchronous Python component. The real control plane must bound both host calls and journal operations independently and schedule tick; a deadline check after a blocking call cannot guarantee physical termination.

D2/D3: host/control-plane loss means persistent uncertainty, not guest termination. Existing in-flight durable markers forbid restart. Manual reconciliation and new explicit operator authorization are outside this candidate. No global mission-admission lock is integrated; the future journal/control-plane must implement that rule across missions, not merely per controller.

NZ-015 is reused unchanged by importing its validator. Lifecycle termination alone is insufficient. The optional synthetic result binds instance UUID to NZ-015 run_id, checks deadline/accounting timeline against the lifecycle, requires the original binding/integrity/fixture/termination verdict, and rejects work-cutoff stops as positive fixture completion. Neither PASS_SYNTHETIC nor TERMINATED is operational admission or physical proof. The NZ-015 historical fixture baseline is deliberately unchanged.

## Actual single focalized cloud run

Only the two new Python sources plus the exact pinned NZ-015 module were staged in a fresh cloud temporary directory. Source reviewed before the run. Standard library only, fake clock/journal/transport; no WSB, runtime, native fixture, network, provider, CI, Windows, M130, simulation engine or product process. Command: isolated Python `-I -S -B` with cleared environment, explicitly adding the temporary directory to sys.path, unittest discovery of only test_wsb_host_controller.py. Exit 0; **41 PASS, 0 failures/errors/skips**, unchanged SHA-256 before/after. Exact captured output:

```text
PRE-RUN HASHES
2efd5872dad63177dd8de1bfe43d4b2993e27c366d8fe2f783d3d4db96330acf  tools/wsb_host_controller.py
ee87ed8e4d5d8d78434edf44b23e31b1a43e5ef4329f8374682decdf9a23d72c  tests/test_wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
Python 3.13.5
test_arm_consumes_start_budget (test_wsb_host_controller.LifecycleTests.test_arm_consumes_start_budget) ... ok
test_arm_persistence_failure_prevents_start (test_wsb_host_controller.LifecycleTests.test_arm_persistence_failure_prevents_start) ... ok
test_budget_requires_reserve (test_wsb_host_controller.LifecycleTests.test_budget_requires_reserve) ... ok
test_clock_regression (test_wsb_host_controller.LifecycleTests.test_clock_regression) ... ok
test_confirmation_persistence_consumes_deadline (test_wsb_host_controller.LifecycleTests.test_confirmation_persistence_consumes_deadline) ... ok
test_crash_after_start_intent (test_wsb_host_controller.LifecycleTests.test_crash_after_start_intent) ... ok
test_crash_after_stop_intent (test_wsb_host_controller.LifecycleTests.test_crash_after_stop_intent) ... ok
test_crash_running_requires_manual_reconciliation (test_wsb_host_controller.LifecycleTests.test_crash_running_requires_manual_reconciliation) ... ok
test_explicit_positive_confirmation_and_fixed_deadlines (test_wsb_host_controller.LifecycleTests.test_explicit_positive_confirmation_and_fixed_deadlines) ... ok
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
Ran 41 tests in 0.005s

OK
POST-RUN HASHES
2efd5872dad63177dd8de1bfe43d4b2993e27c366d8fe2f783d3d4db96330acf  tools/wsb_host_controller.py
ee87ed8e4d5d8d78434edf44b23e31b1a43e5ef4329f8374682decdf9a23d72c  tests/test_wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
SUITE_RETURN=0
```

This does not rerun or replace NZ-015 historical validation; it tests the integration of the pinned module in this candidate. No native validation or real durable persistence qualification has been performed.

## Single next step (separate authorization/qualification)

Design and independently qualify a real host adapter/control plane with a bounded external enforcement mechanism and trusted durable global latch, capable of positive whole-instance/tree accounting and manual reconciliation even on guest/host CLI stalls. Verify actual WSB support, restrictive policy enforcement, identity binding and physical deadline/termination behavior on an authorized lab host before integrating or admitting any native mission. Until then **HOLD_EXTERNAL_BOUNDARY / NOT_RUN / NO_NATIVE_ADMISSION**.
