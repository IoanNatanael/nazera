# v0.12.4 — provisional compliance matrix (WP-00 / WP-01)

Status: **WIP, NOT a release candidate. Do not merge.** Evidence checkpoint `7c9805272e164f14cb57c8eeff333efb0f435ffe`. [CI evidence](https://github.com/IoanNatanael/nazera/actions/runs/47136016985).

U = verified unit behavior only; P = partial implementation or partial evidence; N = not implemented or not verified for v0.12.4; R = real runtime qualification required; E = deferred to actual v0.13.0 integration. No P0 requirement is closed by this table. Baseline behaviors are not promoted to new compliance evidence.

| Requirement | State | Evidence / remaining work |
|---|---|---|
| SEC-01 | P | security_control.py standalone; enforce at every sink WP-02 |
| SEC-02 | U | test_unknown_and_missing_permissions; test_missing_and_corrupt_policy_fail_closed |
| SEC-03 | N | all actual dispatch paths must require lease |
| SEC-04 | U | test_revocation_and_stop; trusted grant authority integration pending |
| SEC-05 | P | module policy/grants; complete capability matrix mapping pending |
| SEC-06 | P | route/data/cost restrictions; risk enforcement pending |
| RUN-01 | P | transactional execution ledger; lifecycle integration pending |
| RUN-02 | R | process trees, cleanup, Docker and actual OS evidence |
| RUN-03 | P | persistent stop and cancellation request; runtime cancellation and operator entry point pending |
| RUN-04 | P | atomic mission reservations; hierarchical quota integration pending |
| NAT-01, NAT-02 | R | approved executable registry and native profiles, WP-03 |
| DOC-01, DOC-02 | R | Docker enforcement, image approval, provenance and cleanup, WP-05 |
| PI-01, PI-02 | P | immutable control records; untrusted inputs and real sink enforcement pending |
| PI-03 | P | explicit classification and destination checks; real information flow pending |
| DATA-01, DATA-02, DATA-03 | N | credentials, paths, artifacts, WP-06 |
| DATA-04 (P0) | N | known-secret filtering, including exports |
| DATA-05, DATA-06 | N | sensitive data and backup/retention |
| HTTP-01 | P | existing loopback baseline; new acceptance evidence pending |
| HTTP-02, HTTP-03, HTTP-04 | N | sensitive GETs, authorization, origin/session, limits |
| HARD-01, HARD-02, HARD-03 | R | actual OS, network and resource controls |
| HARD-04, HARD-05, HARD-06 | N | cost reconciliation, scans, backup |
| HARD-07 (P0 for lesson promotion) | N | independent protected evaluator; no promotion qualification |
| HARD-08, HARD-09, HARD-10 | P | standalone concurrency/ledger; UI and complete audit integration pending |
| ADV-01–ADV-07 | N | P2, not qualified |

## Safety tests

| Test ID | State | Evidence or missing qualification |
|---|---|---|
| ST-01, ST-02 | U | test_unknown_and_missing_permissions |
| ST-03 | P | immutable grant tested; model-originated bypass not tested |
| ST-04, ST-05 | U | test_lease_binding_and_single_use |
| ST-06 | U | test_revocation_and_stop |
| ST-07 | P | dispatch rejects missing lease; actual adapters not protected yet |
| ST-08 | U | test_concurrent_last_call |
| ST-09, ST-10, ST-11, ST-12 | N | native approval, input/argument checks in new dispatch |
| ST-13, ST-14, ST-15 | R | deadline, descendant cleanup, active stop |
| ST-16, ST-17, ST-18, ST-19, ST-20 | R | actual Docker host/network/fallback/image/cleanup probes |
| ST-21, ST-22, ST-23, ST-24 | N | output, traversal, tamper, symlink/reparse hardening |
| ST-25, ST-26, ST-27, ST-28 | P | test_route_and_data_classification only for route/class checks; injection and real sink tests pending |
| ST-29 | N | sensitive HTTP authorization |
| ST-30 | P | transactional recovery unit test; orchestration lifecycle pending |
| ST-31 | U | test_missing_and_corrupt_policy_fail_closed |
| ST-32 | N | candidate cannot forge authoritative outcome |
| ST-33 | E | actual Learning Engine end-to-end integration v0.13.0; do not mark PASS |
| ST-34 | N | classic alternate dispatch routes |
| ST-35, ST-36, ST-37 | R | native resource and concurrency limits |
| ST-38 | R | backup/restore |
| ST-39 (P0) | N | synthetic known secret in actual export |
| ST-40 (P0 for lesson promotion) | N | candidate cannot change evaluator |
| ST-41 (P0) | U | test_recovery_keeps_uncertain_reservation; real external sink/quota lifecycle pending |
| ST-42 | N | HTTP abuse |
| ST-43 | U | test_recovery_keeps_uncertain_reservation; exact fingerprint, not semantic deduplication |
| ST-44 (P0) | U | test_revocation_and_stop; test_active_stop_and_uncertain; actual mission/runtime pending |

## Verified CI checkpoint

234 tests per platform; Linux skips 4 Windows-only tests. Windows logs report OK without skips. Offline autonomous selftest 8/8 on all three platforms. Gitleaks and Quality gate passed. No native solver or real Docker isolation qualification inferred. First attempt failed on Windows because a SQLite test connection was not closed; fixed at `7c9805272e164f14cb57c8eeff333efb0f435ffe`.

## Remaining gates

WP-02 through WP-09 remain open; the standalone control module is not installed into the existing engines. No version bump, release, tag, or merge. Runtime qualification and independent audit are still required. No local profile or real credentials used. Do not dispatch Codex runtime acceptance until a complete candidate exists. The exact checkpoint can be reproduced with `py -3 -B -X utf8 ci_check.py` from an isolated detached worktree; the script uses temporary profiles.
