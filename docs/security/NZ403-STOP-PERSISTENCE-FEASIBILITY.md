# NZ403 | STOP persistence feasibility at 16 MiB

27 December 2026. **FAIL at 16 MiB.** All five idle requests and three of five contended requests met the provisional 1,000 ms engineering target. C2 and C3 exceeded it. All ten committed and verified. Keep live use on hold. Physical STOP, product latency and cleanup remain **UNKNOWN**. This target applies only to initial synthetic metadata and has no status as an operator-approved limit or safety SLA.

## Provenance and scope

Parent report [NZ400](NZ400-NATIVE-INTEGRITY-REPRODUCTION.md) at a78d0b9e8d2dd0cfabdcd280d96b3e9136a07edf, blob 2e6ac590119a0356b67be79b14e0dfeded75501e, checked before and after. Its sole change over cd507ba225a3d50b5109dd9c4b015846690a3e96 was that report. A new detached worktree ran the latter source, tree e90ebc82522272de95fa2deaf3abca4d947626f6. HEAD and all 265 raw file blob hashes matched before and after with clean status. Only this record added on the report branch. No product edits.

Windows NT 10 build 26300 AMD64, CPython 3.13.3, SQLite 3.49.1. External driver, ten isolated offline Python -I -B -u children with temporary profile paths including RSA_DATA. Learning OFF, Restricted, Free-only. No application, HTTP, real STOP, active profile, migration, grants, executions, provider, GPU, WSL, elevation or activation.

## Method and independent signals

Each child used a fresh native temporary fixture with consumed synthetic approval and schema 2 integrity. Same NZ400 dense seed of four projects, one conversation each, 256 messages each of 16,384 ASCII x bytes, empty drafts. Exactly 16,777,216 message bytes aggregate, excluding row and canonical framing overhead. One metadata writer advanced one revision from 256 to 257 and computed the expected changed digest. Both writers used HostConnection, foreign keys, BEGIN IMMEDIATE and verified 3,000 ms busy timeout. SQLite wait timeout does not bound the whole operation.

Idle requests (I) started on a worker after metadata commit and close. Contended requests (C) started on a worker while the metadata reservation was held. After latch and marker, the worker signaled immediately before ledger connect, releasing the metadata thread to commit. Checked request overlap and connect completion after commit initiation. Exact kernel wait unknown. Alternating pair order shown below. No sleeps in the measured path.

Inspected execution_authority.py (6bed9a0ad6373692b4f83bd1517553164c416527) and stop_signal.py (00a61daab3bd85dfe53572ec146e9d4b692fec0d). request_emergency_stop sets a process event and returned STOP_REQUESTED with persisted false and PERSISTENCE_UNCONFIRMED. Separately, stop_signal.request exclusively creates the sticky workspace file, writes STOP plus newline, flushes and fsyncs. Verified absence first, then exact file contents, requested flag and event still set. No reset. The host reconciliation worker attempts marker and ledger separately, requires both for PERSISTENCE_RECORDED and handles cancellation separately. Neither that worker nor the watchdog ran here. Only the two isolated primitives and fixture ledger ran.

## All attempts in milliseconds

perf_counter_ns. Ledger spans pre-connect signal through verified commit including validated BEGIN, SecurityControl.in_transaction(db).emergency_stop(), anchor publication and fresh reference readback. Commit is a subset of ledger. Total starts immediately before latch and ends at the same verified commit. Apply the target to total. Ledger alone gives the same two misses. Setup and subsequent independent checks excluded.

| Run | Latch | Marker | Commit | Ledger | Total |
|---|---:|---:|---:|---:|---:|
| I1 | 0.0064 | 3.9148 | 182.6474 | 299.3093 | 303.2305 |
| C1 | 0.0064 | 4.8484 | 189.7722 | 497.8114 | 502.6662 |
| C2 | 0.0063 | 4.3186 | 947.6477 | 1243.0019 | **1247.3268** |
| I2 | 0.0067 | 3.3061 | 195.1141 | 308.2081 | 311.5209 |
| I3 | 0.0060 | 13.6323 | 201.3521 | 315.8259 | 329.4642 |
| C3 | 0.0057 | 9.4154 | 868.3249 | 1190.7580 | **1200.1791** |
| C4 | 0.0053 | 13.7073 | 199.8272 | 515.0633 | 528.7759 |
| I4 | 0.0064 | 3.0290 | 190.4203 | 305.6574 | 308.6928 |
| I5 | 0.0056 | 8.3133 | 190.4218 | 293.4754 | 301.7943 |
| C5 | 0.0059 | 14.3224 | 190.2243 | 482.2483 | 496.5766 |
| Idle p50 | 0.0064 | 3.9148 | 190.4218 | 305.6574 | 308.6928 |
| Idle max | 0.0067 | 13.6323 | 201.3521 | 315.8259 | 329.4642 |
| Contended p50 | 0.0059 | 9.4154 | 199.8272 | 515.0633 | 528.7759 |
| Contended max | 0.0064 | 14.3224 | 947.6477 | 1243.0019 | 1247.3268 |

Combined total p50/max 413.0204/1247.3268 ms. No retries, omissions, busy refusals or ambiguous outcomes. In all ten, stopped began at 0, the ledger saw the expected post-edit metadata digest and original ledger digest, and STOP returned no pending items. A separate fresh protected read confirmed stopped=1, changed ledger digest, unchanged post-edit metadata digest and exact message bytes.

Campaign elapsed 18.86 s. Sampled maximum of child peak working set and private bytes 36.84 MiB, sampled scratch files 16.70 MiB, zero scratch files afterward. Parent polled around 50 ms with guards at 240 s, 480 MiB and 800 MiB respectively. Sampling cannot establish exact transient peaks.

## Decision and next acceptance test

NZ400 historical contended ledger p50/max in ms, three per size, separate from this campaign. 4 MiB 166.34/166.66, 16 MiB 496.35/671.93, 32 MiB 937.28/1130.56, 64 MiB 1715.14/1758.22 and 128 MiB 3316.57/3351.48. Only 16 MiB ran here.

C2 and C3 spent 947.65 and 868.32 ms inside verified ledger commit versus a contended median of 199.83 ms. Their connects took 196.74 and 180.85 ms, within the observed range of successful contended requests. The commit interval warrants profiling. These data cannot isolate the cause or establish a safe cap.

Test **4 MiB aggregate** next, the smallest historical point with headroom. Require five fresh pairs under the same protocol, every total at most 1,000 ms, zero busy or ambiguous outcomes and all independent checks above. Before proposing enforcement, repeat with many small rows and nonempty drafts and specify versioned aggregate byte accounting across projects. If tails persist, time digest computation, SQLite commit, anchor publication and verified readback separately before optimizing. Preserve all integrity checks, serialization and fail-closed behavior. No cap implemented, no reanchor, repair, release or SLA claim.
