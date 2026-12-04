# v0.12.4 — provisional compliance matrix (WP-00–09 checkpoint)

Status: **WIP, NOT a release candidate. Do not merge.** Evidence checkpoint `f29f4ab000e2cca8ee980877cd875d99f05cd275`. [CI evidence](https://github.com/IoanNatanael/nazera/actions/runs/47429309121).

U = verified unit behavior only; P = partial implementation or partial evidence; N = not implemented or not verified for v0.12.4; R = real runtime qualification required; E = deferred to actual v0.13.0 integration. No P0 requirement is closed by this table. Baseline behaviors are not promoted to new compliance evidence.

| Requirement | State | Evidence / remaining work |
|---|---|---|
| SEC-01 | P | common authority wired into selected autonomous/classic and adapter boundaries; exhaustive inventory pending |
| SEC-02 | U | test_unknown_and_missing_permissions; test_missing_and_corrupt_policy_fail_closed |
| SEC-03 | P | real dispatch integration; alternate routes and launch-race review pending |
| SEC-04 | P | revocation and stop integrated; concurrent sink rechecks and runtime qualification pending |
| SEC-05 | P | module policy/grants; complete capability matrix mapping pending |
| SEC-06 | P | route/data/cost restrictions; risk enforcement pending |
| RUN-01 | P | additive transactional operational ledger and activity slot; lifecycle and recovery pending |
| RUN-02 | P | Windows Job Object synthetic descendant test; all solvers and Docker runtime not qualified |
| RUN-03 | P | durable stop latch, callbacks, operator endpoint and UI; external cancellation and cleanup qualification pending |
| RUN-04 | P | shared authority foundation; hierarchical Learning/provider accounting and crash reconciliation pending |
| NAT-01, NAT-02 | P | explicit executable registry, identity checks and Windows job containment; native runtime probes pending |
| DOC-01, DOC-02 | P | approved immutable image, guarded lab path and container absence receipt; actual isolation and volume cleanup pending |
| PI-01, PI-02 | P | immutable control records; untrusted inputs and real sink enforcement pending |
| PI-03 | P | explicit classification and destination checks; real information flow pending |
| DATA-01, DATA-02, DATA-03 | N | credentials, paths, artifacts, WP-06 |
| DATA-04 (P0) | P | known-secret guard at HTTP output, synthetic endpoint regression; comprehensive exports still pending |
| DATA-05, DATA-06 | N | sensitive data and backup/retention |
| HTTP-01 | P | existing loopback baseline; new acceptance evidence pending |
| HTTP-02, HTTP-03, HTTP-04 | P | sensitive GET token gating and authenticated downloads; full session/origin/limits audit pending |
| HARD-01, HARD-02, HARD-03 | R | actual OS, network and resource controls |
| HARD-04, HARD-05, HARD-06 | N | cost reconciliation, scans, backup |
| HARD-07 (P0 for lesson promotion) | P | candidate tests explicitly non-authoritative; host comparison preserved; protected evaluator tamper/runtime evidence pending; promotion disabled |
| HARD-08, HARD-09, HARD-10 | P | standalone concurrency/ledger; UI and complete audit integration pending |
| ADV-01–ADV-07 | N | P2, not qualified |

## Safety tests

| Test ID | State | Evidence or missing qualification |
|---|---|---|
| ST-01, ST-02 | U | test_unknown_and_missing_permissions |
| ST-03 | P | immutable grant tested; model-originated bypass not tested |
| ST-04, ST-05 | U | test_lease_binding_and_single_use |
| ST-06 | U | test_revocation_and_stop |
| ST-07 | P | missing lease rejection and selected dispatch integrations; exhaustive direct adapter tests pending |
| ST-08 | U | test_concurrent_last_call |
| ST-09, ST-10, ST-11, ST-12 | P | native registry and dispatch identity checks; actual solver adversarial probes pending |
| ST-13, ST-14, ST-15 | P | Windows synthetic descendant termination CI; deadline/active stop on actual solvers pending |
| ST-16, ST-17, ST-18, ST-19, ST-20 | R | actual Docker host/network/fallback/image/cleanup probes |
| ST-21, ST-22, ST-23, ST-24 | N | output, traversal, tamper, symlink/reparse hardening |
| ST-25, ST-26, ST-27, ST-28 | P | test_route_and_data_classification only for route/class checks; injection and real sink tests pending |
| ST-29 | P | sensitive GETs and downloads guarded; complete endpoint audit pending |
| ST-30 | P | transactional recovery unit test; orchestration lifecycle pending |
| ST-31 | U | test_missing_and_corrupt_policy_fail_closed |
| ST-32 | P | candidate tests non-authoritative, trusted-host evaluation separate; tamper qualification pending |
| ST-33 | E | actual Learning Engine end-to-end integration v0.13.0; do not mark PASS |
| ST-34 | P | classic dispatch integration and disabled CLI routes; remaining alternate-path tests pending |
| ST-35, ST-36, ST-37 | R | native resource and concurrency limits |
| ST-38 | R | backup/restore |
| ST-39 (P0) | P | synthetic known-secret HTTP export regression green; remaining export surfaces pending |
| ST-40 (P0 for lesson promotion) | P | protected evaluator runtime qualification pending; no lesson promotion |
| ST-41 (P0) | P | uncertain reservation unit behavior, common ledger; real provider/quota lifecycle and exact reconciliation pending |
| ST-42 | N | HTTP abuse |
| ST-43 | U | test_recovery_keeps_uncertain_reservation; exact fingerprint, not semantic deduplication |
| ST-44 (P0) | P | revocation, latched stop and operator-exclusion regression; actual runtime and network race tests pending |

## Verified CI checkpoint

`f29f4ab000e2cca8ee980877cd875d99f05cd275` passed all five jobs of run 47429309121. Windows 3.12 reports 253 tests and OK. Windows 3.14 and Linux jobs succeeded. Synthetic Windows Job Object descendant probe is real process evidence, not proof of full native solver or Docker isolation. Gitleaks and Quality Gate passed. Superseded intermediate runs may have failed or been cancelled; qualification applies only to the exact successful code SHA. Earlier WP-01 baseline: 234 tests per platform, Linux 4 skips, offline selftest 8/8.

## Learning compatibility and remaining gates

ExperienceReader implementation and contract documentation unchanged against baseline. Common ledger and exclusive slot are compatibility primitives only; budget delegation, SHADOW orchestration and full evaluator/routing isolation are not qualified. ST-33 remains E. No P0 requirement is closed by this matrix. WP-02 through WP-08 have partial implementation/evidence; WP-09 is intermediate reporting. No release candidate: complete dispatch and race audit, provider/quota recovery, data/export coverage, native/Docker runtime isolation and independent audit remain outstanding. No Codex runtime acceptance until a complete candidate exists. Reproduce isolated offline tests with `py -3 -B -X utf8 ci_check.py` from an isolated detached worktree. No real credentials/profile or inference used.
