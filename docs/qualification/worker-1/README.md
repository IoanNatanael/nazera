# Q1 Windows synthetic runtime qualification

**PASS within the synthetic Worker 1 scope.** Each isolated session passed Q0 checks before the selected product tests and synthetic native probes. Fixtures used new synthetic profiles, a pinned code snapshot, fixed benign child processes and the verified offline runtime. Q2 and Q3 were skipped.

| Probe | Result |
|---|---|
| Profile ownership | A second cooperating process could not recover the live profile. A fresh process recovered it after owner exit. |
| Bootstrap and native refusal | The fixture was refused before its launch gate opened. The positive control ran. The product test rejected an unauthorized native CLI launch. |
| Windows Job lifecycle | The bootstrap, parent and child were observed in the Job. Independent handles for the parent and child signaled exit after termination or Job close. |
| Timeout | The bounded wait returned at 256.648 ms and confirmed cleanup took 5.716 ms. Direct termination took 3.099 ms and kill-on-close took 4.428 ms. The product timeout and log-cap test passed. |
| Revocation | Cleanup was confirmed in 25.499 ms with zero cleanup errors and one execution pending at receipt time. Subsequent launch was refused. |
| Emergency Stop | A separate CLI wrote the marker. The watchdog stopped the Job and later launch was denied. A fresh process verified persistence and launch denial after the original owner exited. |
| Configured limits and reduced fixture | The Job API reported a configured limit of 32 processes and 4 GiB. Separate Jobs with reduced limits rejected a second process and an oversized allocation. |

Emergency Stop took **139.219 ms** from the marker timestamp to watchdog and process-exit confirmation and **494.009 ms** from CLI launch to the same confirmation. These values are single observations.

## RAM limit uncertainty

At the reduced 64 MiB limit, a 4 MiB allocation succeeded and a 96 MiB request returned MemoryError. Windows reported `PeakJobMemoryUsed` of **110,301,184 bytes**, above the configured fixture threshold. The discrepancy remains unexplained. Continuous enforcement at 64 MiB and the physical RAM peak are unconfirmed. The production 4 GiB threshold was inspected through the Job API and was not stress-tested.

## Attempts and resource observations

| Attempt | Disposition | Elapsed including teardown | Confirmed Sandbox stop | Peak VM working set, sampled | Host free-space decrease, sampled |
|---|---|---:|---:|---:|---:|
| Initial suite | BLOCKED at the outer 25 s timing bound for process exclusivity | 74.984 s | 3.167 s | 2.14 GiB | 367.46 MB |
| Suite rerun | Eight cases passed. The Stop restart check was inconclusive because the original process still held the profile lock. | 66.727 s | 3.014 s | 2.17 GiB | 385.76 MB |
| Targeted Stop and restart rerun | PASS after separating process exit from reacquisition of the profile | 44.957 s | 1.896 s | 2.16 GiB | 366.13 MB |

Each session was stopped by its own identifier. Host-side working-set measurements refer to the Sandbox VM process. Host volume deltas can include unrelated activity. No production simulators, provider calls, or performance stress tests form part of this qualification.
