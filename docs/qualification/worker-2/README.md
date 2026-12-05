# NAZERA v0.12.4 — Worker 2 independent qualification

Project Control accepted the laboratory selftest and the results of the Q1 checks that ran. The evidence applies to the pinned candidate and to the synthetic scenarios described here.

| Item | Identity |
| --- | --- |
| Candidate code | `97103b5702f2203b635df2f0ce51d20e40705be1` |
| Documentation base | `24d4b5c2021d1e95871a13106d154d3f0e81d089` |
| Candidate review | [PR #14](https://github.com/IoanNatanael/nazera/pull/14) |
| Candidate CI reference | [Run 47448701713](https://github.com/IoanNatanael/nazera/actions/runs/47448701713), separate evidence |

## Qualification laboratory

The independent CMD/Python runner selftest passed **15/15 assertions**, and **8/8 stdout/stderr artifact hashes** were recalculated and matched. The runner required the approved manifest digest, subject digest and test set before creating a workspace. Each admitted run used a unique synthetic profile. It recorded exit codes, timeouts, durations and artifact digests, then verified removal of the temporary workspace.

The assertions covered aggregate exit status, successful execution, controlled failure, timeout, incomplete output, explicit omission without execution, deferred candidate execution, exit and timeout reporting, artifact hashes, digest binding, cleanup and four rejected preconditions. The rejection controls covered a path outside the allowed configuration namespace, a mismatched manifest digest, a mismatched synthetic subject digest and a mismatched test set. CPU and peak RSS of individual laboratory probes were not instrumented.

## Q1 methodology

Worker 2 used a fresh, separate Windows Sandbox session with the existing Q0-qualified settings and offline Python 3.13.3. The host confirmed external networking was disabled. The guest found no default IPv4 or IPv6 routes and no non-loopback addresses. The configuration used a read-only input mapping and a separate output mapping. The host-only synthetic marker was absent in the guest. The approved snapshot and runtime digests were checked before execution. Each suite used a distinct synthetic profile and a restricted environment. The original detached worktree matched the candidate SHA and remained clean.

The laboratory runner was reused for evidence hashing. The independent Q1 adapter loaded the product's `security_control.py` from the exact candidate snapshot. Its digest matched the snapshot and the detached worktree. The negative control rejected dispatch without a lease. The positive control reserved a lease, dispatched the authorized synthetic request and finalized the execution as succeeded in the product ledger. The remaining suites ran only after the adapter passed.

| Q1 group | Executions passed | Scope |
| --- | ---: | --- |
| Independent adapter | 1 | Candidate-module identity and positive and negative product controls |
| Lease admission | 11 | Binding, single use, expiry, policy and grant checks, exclusivity and durable transport receipt |
| Reservation campaigns | 200 | Two scenarios, 100 repetitions each |
| ST-39 | 11 | Synthetic marker checks at persistence and export boundaries |
| ST-41 | 2 | Simulated transport interruption, conservative retention and exact-replay rejection |
| ST-44 | 3 | Revocation and rechecks at tested dispatch and simulated first-write boundaries |
| ST-38 and recovery | 8 | Selective backup and restore, stale or missing state and journal history |
| HTTP | 3 | Loopback token and Origin, download headers, bounded overload and recovery |
| Artifact integrity | 3 | Exact bytes, digest checks and publication receipts |
| Capability gate | 1 | Production Python Lab refused execution in the synthetic check |
| **Total** | **243/243** | Zero failures or skips in the selected suites |

The last-call campaign used two threads synchronized at a barrier and admitted exactly one reservation in **100/100** repetitions. The duplicate-link campaign verified atomic rollback and preservation of one reservation and one link in **100/100** repetitions. These are counts of test executions. The transport recovery test covered five interruption phases within one test execution.

The guest completed in **97.56 s**. The host session, including teardown, completed in **117.81 s**. The host stopped the session by its recorded ID and confirmed cleanup. Host and guest receipt digests matched.

## Limits

The [requirements crosswalk](COVERAGE.md) maps the executed tests to evidenced behavior. The full numbered LEASE and RACE matrices and the coordinated restore of all related stores and adapters remain **NOT TESTED**. Worker 1's separate native Windows checks were outside this run. Docker Fixed Probe, real providers, Q2 and Q3 were outside this run. The acceptance of these results covers synthetic Q1 and does not authorize merge, release or capability activation.

The [evidence manifest](EVIDENCE.md) records publishable metadata. The complete evidence packages are retained locally.
