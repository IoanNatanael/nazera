# NZ473 — detached initial Director budget advisory

**GO_SCOPED_SYNTHETIC_INITIAL_ESTIMATE / OPERATIONAL_AND_RUNTIME_HOLD**

## Scope

Product parent `dc4ff69dff8219d88ed10acb4189dc1d2e5680ba`, candidate `candidate/nz473-initial-director-budget`.
Only three additions: initial_director_budget_preview.py, tests/test_initial_director_budget_preview.py and this report. All pre-existing product code, original tests, manifests, activation and launcher pins remain untouched.

This is after the exact synthetic mission has already been created and started, but **before the first model decision**. It is not approval to create/start a real mission, call a model, reserve budget, resume work, qualify partials, or promise that future steps fit. No HTTP, UI, engine integration or new database/authority. No provider, credential, registry, model or live quota access. Learning OFF, Restricted, Free-only, Decision2 OFF.

## Contract

The sole detached entry point `preview(binding, mode=..., project_enabled=..., offline_demo=..., continuation_enabled=...)` requires explicit trusted C_INITIAL mode, all three conflicting flags exactly False, and a frozen FixtureBinding. No default binding. The flags are trusted provisioning inputs, not discovery or enforcement of a live application mode. FixtureApproval is independently supplied, owner identity exact, with SHA256 pins of the canonical typed permit, observations, and proposal and exact restricted/free policy label. This module does not mint approval. The existing actual NZ418 POSIX owner, lock handles, database identity and separately pinned ledger, anchor, checkpoint, journal are verified by the unchanged native functions. Shared actual execution_authority._STOP Event identity and workspace marker are checked. Synthetic as_of/now freshness uses the existing 30-second rule; not a wall-clock provider quota observation.

Only local director step1 ordinal1, no resume/continuation, exactly one local proof, eligible/free/zero-price/no-fallback route, no account/model windows or cloud route candidates. Unknown eligibility, wrong mode, mismatched pins, history, stopped, stale, uncertain, in-flight, invalid type or ambiguous readback results are fixed generic HOLD, no preview counts and no alternate route/retry. Learning and PRO/Decision2 checked in pins and actual evaluator. Existing native grant and checkpoint must be local-only with zero cloud limit; no new grant is created by the projection.

On an eligible input the actual unchanged `adaptive_budget_snapshot.project` is invoked exactly once. NZ418 itself is responsible for native zero-history verification and invokes the unchanged `adaptive_resource_budget.evaluate` exactly once on the permitted positive path. No new snapshot construction or estimation algorithm; invalid/incomplete native history does not reach evaluation. The output validates exact native Projection, native immutable zero-history snapshot (created/started, all counters zero, no executions, no in-flight or uncertain state, actual autonomous activity), typed core Snapshot and Decision, exact original pins and proposal/route, no evidence refs/windows, soft remaining 2, bounded integer estimates and hard residuals. The zero-history residual counts must equal the observed pre-call limits and deadline check. This validates existing output, not a second estimation or allocation.

Before releasing a positive result, recheck original frozen binding/independent approval, owner, raw anchor, shared STOP and marker, then one additional existing protected read transaction using the unchanged native reader. Exact current NativeSnapshot equality and report_count=0; require positive read exit, final identity, anchor, STOP, and approval validation. Checkpoint/journal changes with unchanged ledger anchor are thus rejected. Point-in-time only, not atomic with future execution, not filesystem or OS adversary containment, no guarantee beyond the final check.

Public detached value only the fixed shape: scope SYNTHETIC_FIXTURE, operational_authority false, status, fixed reason, preview=null or integer estimates plus existing NZ462-style 15 hard aggregate counts and soft count. No route, IDs (project/mission/account), raw snapshots, evidence, hashes, paths, prompts, account windows, credentials or application authority. Generic failure reason UNCONFIRMED intentionally hides internals. No partial data on HOLD.

## Actual synthetic evidence

One fixture-only positive uses the original NZ418 Fixture with actual HostConnection/SecurityControl setup, exact independent test-side permit and approved observations/proposal, then actual projector/evaluator. Literal expected estimates: 1 call, 3208 estimated tokens, 240 seconds; reservation is NOT performed (existing evaluator retains the conservative 32768 token allowance for eligibility). Hard pre-call residuals: mission steps12/local12/cloud0/tool10; grant actions24/calls12/tokens393216; project steps60/local60/cloud60/tool60/actions120/calls100/tokens3276800; deadline600 seconds; soft2. Project cloud is only a synthetic aggregate ceiling, not a candidate or entitlement. No real quota or actual token consumption verified.

Seven final test bodies exercise:
1. Actual positive with independent literal counts, one projector/evaluator, two protected read contexts, no writer/anchor/grant/reserve/dispatch/workspace selector calls, same DB digest and raw anchor, no private output.
2. Default, conflicting P/D/continuation modes, foreign owner/permit, wrong policy/latch, shared STOP and marker before projection.
3. Independently stale and changed approval pins, foreign owner observation, actual checkpoint drift before read.
4. Actual existing history, inflight, uncertain ledger rows, counter drift, and ledger STOP. No evaluator for rejected history.
5. Invalid role/ordinal/step/continuation/resume, auto route, unknown eligibility, no-fallback refusal, cloud candidate.
6. Actual projector/evaluator with bounded malformed output injection (wrong authority, foreign snapshot, bool estimate, invalid call count, evidence refs, impossible remaining deadline, window) always generic HOLD, no release.
7. Actual projector followed by shared STOP, marker, owner identity change, approval replacement, checkpoint drift and journal drift. No second evaluation. Intentional test-side checkpoint/journal writes change DB digest with anchor unchanged; other cases preserve DB and anchor. Fault injections only in disposable fixtures.

## Execution

Dot Cloud, not Azure. CPython 3.12.16, SQLite 3.55.0, uid1000, umask0077, env-i, isolated -I -S -B, 45s process wall limit, CPU30/35s, AS512MiB, output file16MiB. Audit before any product or test import: deny socket/DNS/process/ctypes/native events, named provider/model/credential/runtime imports, outside path writes, nonfixture SQLite connections and foreign fd locks; allow source/stdlib reads and the exact disposable NZ418 studio.sqlite URI modes within run root. Setup/fault injection writes only in disposable fixture; projection checked with writer spies. No actual provider/credentials imports, no test model bootstrap. Test-only audit hook is an additional Python guard, not a comprehensive native filesystem/SQLite sandbox and not B467 qualification. No physical Windows/native/browser evidence.

Runner selected exactly InitialBudgetTests (7 methods), fresh process. Runner SHA256 `487e818582a8cf771bb152196b2da9d3188d536f9564461f149e60e58c56d582`. Actual env command:
```sh
env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 HOME=/tmp/nz473/run TMPDIR=/tmp/nz473/run \
  RSA_DATA=/tmp/nz473/run/profile NAZERA_SESSION_POLICY=restricted \
  timeout 45s "$P" -I -S -B /tmp/nz473/guard.py
```

Exact source pins: projector `bc6f8da35327d2870f63d04b42e901e6666a5880`, evaluator `1f4930195b1a7bee13d600557028b6741dae1412`, original NZ418 test `c4ff727aa58a4b3f4bbdc3bc534a7e44f5922610`, original budget test `c60901d1cf144837a6cda772194d0cced0f75665`. Thirteen staged original source files Git-verified and SHA256 parity before/after. New preview Git blob `3fc2bf2e7cba7b175839b41780e0a1b3d943be8e`, SHA256 `7695d1ecea9498b0ad08286b68b973ff5c679510717b4c6124893366e7cabf06`; test Git blob `da0f2071bb254876f4989eb2607e4899c2f44fda`, SHA256 `0ecba08355cfada4d489beecdc81b6d24916360fed75bd6f713fdecab7781bc1`.

First actual run 7/7 PASS, 0 FAIL/ERROR/SKIP/audit denials, exit0, raw SHA256 `7b5b6b0a3b816ec2ee88b792a088919c4a5a559479376d3f83953ede8afe2c62`. Subsequently tightened policy type, post-owner approval check and exact deadline residual validation with additional malformed-deadline subcase. Final actual run 7/7 PASS, 0 FAIL/ERROR/SKIP/audit denials, exit0, raw SHA256 `f2ce2f5c139822887d1c49a75e483d127c62ce4214a9b236059ed309835b8bd4`. Runs are separate, not additive. No other original tests run.

Raw UTF-8 logs follow with final LF intact.

### Initial run (exit0)

```text
Python 3.12.16 SQLite 3.55.0 uid 1000
test_default_modes_foreign_and_stop_before_projection (test_initial_director_budget_preview.InitialBudgetTests.test_default_modes_foreign_and_stop_before_projection) ... ok
test_initial_actual_projection_once_and_literal_aggregate (test_initial_director_budget_preview.InitialBudgetTests.test_initial_actual_projection_once_and_literal_aggregate) ... ok
test_invalid_proposal_and_local_eligibility_no_fallback (test_initial_director_budget_preview.InitialBudgetTests.test_invalid_proposal_and_local_eligibility_no_fallback) ... ok
test_malformed_result_withholds_all_counts (test_initial_director_budget_preview.InitialBudgetTests.test_malformed_result_withholds_all_counts) ... ok
test_real_history_inflight_uncertainty_counter_and_ledger_stop (test_initial_director_budget_preview.InitialBudgetTests.test_real_history_inflight_uncertainty_counter_and_ledger_stop) ... ok
test_stale_and_changed_independent_inputs (test_initial_director_budget_preview.InitialBudgetTests.test_stale_and_changed_independent_inputs) ... ok
test_stop_identity_approval_and_checkpoint_drift_after_actual_project (test_initial_director_budget_preview.InitialBudgetTests.test_stop_identity_approval_and_checkpoint_drift_after_actual_project) ... ok

----------------------------------------------------------------------
Ran 7 tests in 0.156s

OK
AUDIT_DENIALS 0 []
```

### Final actual run (exit0)

```text
Python 3.12.16 SQLite 3.55.0 uid 1000
test_default_modes_foreign_and_stop_before_projection (test_initial_director_budget_preview.InitialBudgetTests.test_default_modes_foreign_and_stop_before_projection) ... ok
test_initial_actual_projection_once_and_literal_aggregate (test_initial_director_budget_preview.InitialBudgetTests.test_initial_actual_projection_once_and_literal_aggregate) ... ok
test_invalid_proposal_and_local_eligibility_no_fallback (test_initial_director_budget_preview.InitialBudgetTests.test_invalid_proposal_and_local_eligibility_no_fallback) ... ok
test_malformed_result_withholds_all_counts (test_initial_director_budget_preview.InitialBudgetTests.test_malformed_result_withholds_all_counts) ... ok
test_real_history_inflight_uncertainty_counter_and_ledger_stop (test_initial_director_budget_preview.InitialBudgetTests.test_real_history_inflight_uncertainty_counter_and_ledger_stop) ... ok
test_stale_and_changed_independent_inputs (test_initial_director_budget_preview.InitialBudgetTests.test_stale_and_changed_independent_inputs) ... ok
test_stop_identity_approval_and_checkpoint_drift_after_actual_project (test_initial_director_budget_preview.InitialBudgetTests.test_stop_identity_approval_and_checkpoint_drift_after_actual_project) ... ok

----------------------------------------------------------------------
Ran 7 tests in 0.169s

OK
AUDIT_DENIALS 0 []
```

## Disposition

Only scoped detached synthetic estimate. Expected exact Git delta 3A, 394 previous blobs unchanged. Actual browser, model, quota, native, activation and launch HOLD. B467 preparation HOLD, I6 UNKNOWN/HOLD/no replay. No repin, CI, merge/main, real provider/model/credential/payment.
