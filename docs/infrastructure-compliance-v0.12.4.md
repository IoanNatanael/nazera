# v0.12.4 — provisional compliance matrix (WP-00–09 checkpoint)

Status: **Restricted candidate for independent audit / local qualification only. NOT a release candidate. Do not merge.** Code checkpoint `6ce9db00b39593196a54a5dc92abb036aa6e1569` passed [CI run 47437930194](https://github.com/IoanNatanael/nazera/actions/runs/47437930194) on all five jobs. Subsequent code checkpoint `49725ce3631786c5079c3ee395758d7e0c72a260` is the proposed audit target; its CI must be checked separately.

U = verified unit behavior only; P = partial implementation or partial evidence; N = not implemented or not verified for v0.12.4; R = real runtime qualification required; E = deferred to actual v0.13.0 integration. No P0 requirement is closed by this table. Baseline behaviors are not promoted to new compliance evidence.

| Requirement | State | Evidence / remaining work |
|---|---|---|
| SEC-01 | P | Common authority in autonomous/classic, adapter and socket boundaries; independent exhaustive inventory pending |
| SEC-02 | U | test_unknown_and_missing_permissions; test_missing_and_corrupt_policy_fail_closed |
| SEC-03 | P | Action, effect, quota receipt and first-byte guards; alternate trusted host paths require audit |
| SEC-04 | P | Revocation/stop rechecked at write and launch; synthetic socket and real Windows fixture; target runtime pending |
| SEC-05 | P | module policy/grants; complete capability matrix mapping pending |
| SEC-06 | P | route/data/cost restrictions; risk enforcement pending |
| RUN-01 | P | Transactional operational ledger, activity slot, uncertain effect identity and recovery; cross-DB crash windows pending |
| RUN-02 | P | Windows Job Object synthetic descendant test; all solvers and Docker runtime not qualified |
| RUN-03 | P | durable stop latch, callbacks, operator endpoint and UI; external cancellation and cleanup qualification pending |
| RUN-04 | P | Unique provider reservation links and synthetic Gemini timeout; future Learning delegation and cross-DB reconciliation pending |
| NAT-01, NAT-02 | P | Canonical path/hash/status/time, fixed argv and Windows Job Objects; native target tests required |
| DOC-01, DOC-02 | P | Production Python Lab disabled; fixed local probe only; container/volume/evaluator isolation unqualified |
| PI-01, PI-02 | P | immutable control records; untrusted inputs and real sink enforcement pending |
| PI-03 | P | explicit classification and destination checks; real information flow pending |
| DATA-01, DATA-02, DATA-03 | P | Credential scanning, descriptor snapshots, path/size/hash and input integrity checks; exhaustive flow audit pending |
| DATA-04 (P0) | P | Exact known-secret filtering at HTTP and CLI exports and supported adapter paths; opaque binary downloads denied; audit incomplete |
| DATA-05, DATA-06 | N | sensitive data and backup/retention |
| HTTP-01 | P | existing loopback baseline; new acceptance evidence pending |
| HTTP-02, HTTP-03, HTTP-04 | P | Token/origin checks, worker ceiling, framing validation, positive text download; local abuse audit pending |
| HARD-01, HARD-02, HARD-03 | R | actual OS, network and resource controls |
| HARD-04, HARD-05, HARD-06 | P | Quota links, scan guards and synthetic ledger restore test added; full reconciliation/backup pending |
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
| ST-07 | P | Direct-adapter negative and positive controls, durable transport gate; trusted host inventory pending |
| ST-08 | U | test_concurrent_last_call |
| ST-09, ST-10, ST-11, ST-12 | P | Native identity/approval and fixed command contract; actual target probe pending |
| ST-13, ST-14, ST-15 | P | Windows synthetic descendant termination CI; deadline/active stop on actual solvers pending |
| ST-16, ST-17, ST-18, ST-19, ST-20 | P | Production Lab disabled; mocked contract checks and fixed Docker probe supplied; actual isolation/cleanup unrun |
| ST-21, ST-22, ST-23, ST-24 | P | Size, traversal, descriptor and exact-byte snapshot regressions; independent mutation tests pending |
| ST-25, ST-26, ST-27, ST-28 | P | Route and known-secret adapter/body guard; injection corpus and full information-flow audit pending |
| ST-29 | P | sensitive GETs and downloads guarded; complete endpoint audit pending |
| ST-30 | P | transactional recovery unit test; orchestration lifecycle pending |
| ST-31 | U | test_missing_and_corrupt_policy_fail_closed |
| ST-32 | P | candidate tests non-authoritative, trusted-host evaluation separate; tamper qualification pending |
| ST-33 | E | actual Learning Engine end-to-end integration v0.13.0; do not mark PASS |
| ST-34 | P | classic dispatch integration and disabled CLI routes; remaining alternate-path tests pending |
| ST-35, ST-36, ST-37 | R | native resource and concurrency limits |
| ST-38 | P | Synthetic SQLite backup retains latch and uncertain charge test added; complete related DB restore unqualified |
| ST-39 (P0) | P | HTTP/CLI known-secret controls, positive text export, opaque export denied; independent coverage pending |
| ST-40 (P0 for lesson promotion) | P | protected evaluator runtime qualification pending; no lesson promotion |
| ST-41 (P0) | P | Actual Gemini adapter with synthetic transport timeout, unique provider link, uncertain state and no duplicate send; full crash reconciliation pending |
| ST-42 | P | Bounded HTTP admission and actual loopback overload probe; adversarial slow-client audit pending |
| ST-43 | P | Exact unresolved effect identity across sessions and restart; not semantic deduplication |
| ST-44 (P0) | P | Synthetic socket revoke before send, tracked native launch fence, latched stop and conservative cancellation; actual target-process/remote uncertainty qualification pending |

## Verified CI checkpoint

`f29f4ab000e2cca8ee980877cd875d99f05cd275` passed all five jobs of run 47429309121. Windows 3.12 reports 253 tests and OK. Windows 3.14 and Linux jobs succeeded. Synthetic Windows Job Object descendant probe is real process evidence, not proof of full native solver or Docker isolation. Gitleaks and Quality Gate passed. Superseded intermediate runs may have failed or been cancelled; qualification applies only to the exact successful code SHA. Earlier WP-01 baseline: 234 tests per platform, Linux 4 skips, offline selftest 8/8.

## Learning compatibility and remaining gates

ExperienceReader implementation and contract documentation unchanged against baseline. Common ledger and exclusive slot are compatibility primitives only; budget delegation, SHADOW orchestration and full evaluator/routing isolation are not qualified. ST-33 remains E. No P0 requirement is closed by this matrix. WP-02 through WP-08 have partial implementation/evidence; WP-09 is intermediate reporting. No release candidate: complete dispatch and race audit, provider/quota recovery, data/export coverage, native/Docker runtime isolation and independent audit remain outstanding. No Codex runtime acceptance until a complete candidate exists. Reproduce isolated offline tests with `py -3 -B -X utf8 ci_check.py` from an isolated detached worktree. No real credentials/profile or inference used.

## Resume checkpoint

Code checkpoint `6ce9db00b39593196a54a5dc92abb036aa6e1569` passed [CI run 47437930194](https://github.com/IoanNatanael/nazera/actions/runs/47437930194) on all five jobs. Subsequent code checkpoint `49725ce3631786c5079c3ee395758d7e0c72a260` is the proposed audit target; its CI must be checked separately.

WP-02–08 have substantially advanced implementation and regression evidence. WP-09 prepares handoff, not certification. No P0 is independently closed; ST-33 remains E. See [local qualification](hardening-local-qualification.md) for exact target, gates and expected evidence. All fixture results, including the Docker probe if later run, must be classified according to what was actually observed. No merge or release authorization.
