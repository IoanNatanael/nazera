# NZ400 | Windows integrity reproduction and persistence cost

27 December 2026 (local). NZ397 follow-up. Fixture evidence only. Learning OFF, Restricted, Free-only. No application, HTTP, product STOP, execution, live profile, migration, VM, elevation, provider, inference or GPU. No activation or integration decision.

## Source and controls

Fresh separate checkout from IoanNatanael/nazera at cd507ba225a3d50b5109dd9c4b015846690a3e96, sole parent fcc6c0518dabe175312c0c6133d5832bcc8a9495, tree e90ebc82522272de95fa2deaf3abca4d947626f6. Raw Git blob SHA-1 over length-prefixed file bytes matched all 265 tracked entries before and after the probes. Key blobs follow.

| File | Git blob |
|---|---|
| tests/test_project_native_transaction_owner.py | c1c94b39071cdc5b18d3c537942bb6eb6fc77e68 |
| tests/test_project_metadata_integrity.py | cee1f6657a01b98ac1e56b2ad94626a7deca3aa8 |
| project_native_transaction_owner.py | c2659eaa077e63729f842256648ca5929c290dd6 |
| profile_guard.py | 4d9a34580383ef264a0a79c5c3efda6d6474be8b |
| project_scope.py | 0fe86aebfed13249337caf56d4385e40f1ca17f4 |
| project_scope_adapter.py | 964e0acaab1ad7903fda97d1b7cefb2984043e21 |
| security_state.py | 643c89eda708756c1efe1744a822f35617eb0fce |
| security_control.py | f659ed43f8a3d07dff27966860f703106326d029 |

Windows NT 10 build 26300, CPython 3.13.3 AMD64, SQLite 3.49.1. Separate offline children with Python -I -B -u, temporary TMP/TEMP, RSA_DATA and application data directories. Staging driver outside checkout. Only this record added.

## A. Original NZ381

17/17 OK in 1.367 s, zero skips. Imported original Windows unittest module unchanged. Schema 1 temporary_fixture with actual named mutex handles and kernel object comparison, including lost mutex, replacement, contention, ambiguous publication and ledger preservation.

## B. NZ393 on Windows

31/31 OK in 14.650 s, zero skips. This is a staged Windows adaptation, separate from the unchanged Linux run. The POSIX fixture indexes file descriptors and checks lock files with fstat. A subclass inherited every IntegrityTests method and replaced fixture() only. A Fixture subclass used temporary_fixture, lease.integrity_identity for observation, the real DB and marker, expected mode 1 FixturePin, current ledger and marker hash, ABSENT, 60 s monotonic expiry and the original synthetic ApprovalOwner. Lease context cleanup replaced descriptor cleanup. Inherited enable_fixture and ProtectedFixtureStore paths remained intact.

Covered schema 1 bytes, ledger_v1 and RELATED, empty transition to 2, refusal of old readers, invalid and spent approval including fresh-pin replay, tampering, CAS, serialization, real commit and reference readback. Injected failures before publication, after replacement, at readback and after commit acknowledgement exercise refusal and poisoning. No repair or automatic adoption. A coherent old pair can still pass without an independent reference. Tests of synthetic state and fault injection establish neither durable external approval nor physical rollback protection.

## C. Contended fixture persistence

Three sequential fresh fixtures per completed size. Each used lease.enable_integrity with one consumed approval and native Store project/conversation creation. Bulk seed in one authorized metadata transaction, one conversation per project, 256 contiguous messages of 16,384 ASCII x bytes each, revision 256 and empty drafts. Exactly 4 MiB per project, 1/4/8/16/32 projects respectively. Final read checked summed message bytes. No change to the 1 GiB canonical stream cap. This measures a dense text shape, excluding setup, without replaying individual message appends.

Monotonic perf_counter_ns, milliseconds, p50/max by column. One reserved writer at a time. Metadata transaction advanced one revision to 257 and explicitly timed one digest. A second thread signaled immediately before ledger connect while metadata held the reservation. The first thread then committed. Both used real HostConnection, foreign keys, BEGIN IMMEDIATE and 3 s SQLite busy timeout. Scheduling and validated connect preflight are included. No artificial sleep. The signal establishes overlapping requests, without timing the precise kernel lock wait. Metadata and ledger readbacks can overlap.

| MiB | Digest | Metadata commit incl. verified readback | Metadata open through commit incl. extra digest and signaling |
|---|---|---|---|
| 4 | 12.89/13.99 | 93.68/97.63 | 138.68/148.83 |
| 16 | 53.83/56.03 | 292.13/355.89 | 458.15/517.54 |
| 32 | 107.46/109.01 | 561.17/566.82 | 884.09/887.62 |
| 64 | 207.94/226.13 | 1034.14/1065.67 | 1657.39/1704.78 |
| 128 | 414.01/424.36 | 2030.44/2034.06 | 3292.62/3325.36 |

| MiB | Ledger connect incl. contention | FK + validated BEGIN | Policy + STOP | Ledger commit incl. verified readback | Request through verified commit |
|---|---|---|---|---|---|
| 4 | 71.34/71.36 | 27.81/31.51 | 1.23/2.18 | 65.33/70.12 | 166.34/166.66 |
| 16 | 201.38/246.76 | 94.92/112.51 | 1.35/65.69 | 198.70/246.97 | 496.35/671.93 |
| 32 | 354.56/370.33 | 210.88/218.77 | 16.14/60.67 | 363.00/505.68 | 937.28/1130.56 |
| 64 | 661.84/698.76 | 389.10/402.93 | 1.47/4.25 | 664.64/687.69 | 1715.14/1758.22 |
| 128 | 1257.75/1275.17 | 792.36/797.08 | 18.23/19.25 | 1248.32/1274.47 | 3316.57/3351.48 |

STOP used SecurityControl.in_transaction(db).emergency_stop() on the synthetic protected ledger only. No grants or executions. Each commit included anchor publication and required fresh reference readback. Outside timing a new protected read verified stopped=1, changed ledger and preserved post-edit metadata digest. Component medians and maxima need not sum to the total. The busy timeout applies to SQLite waits only.

## Bounds and disposition

No failed campaign attempts, retries, skipped sizes or discarded trials. Expected negative tests are counted in B or A only. Staircase wall time 63.77 s, three children together about 80.2 s of elapsed process time. Sampled peak working sets approximately 32.1/34.9/39.3 MiB (A/B/C). Parent polled at roughly 100 ms with stops above 480 MiB working set high-water or private bytes, 800 MiB scratch files, or 240 s per child. Performance stop on exception or any measured interval above 5 s after a trial. These are probe safeguards, not service thresholds or hard OS quotas. Largest seeded DB about 133 MiB, fixtures disposed between trials, zero scratch files after runs. No exact transient disk high-water claim.

**Hold full-cap live use.** Even with no executions, fixture persistence reached 3351.48 ms at 128 MiB. This is unacceptable as evidence for responsive emergency control. Physical STOP and end-to-end product latency remain **UNKNOWN**. No safety deadline was supplied. Three samples on one Windows host cannot establish a tail bound, power-loss behavior or cost for other row distributions.

Smallest next step is to agree a persistence budget and repeat only the 128 MiB fixture with paired idle and contended requests at the intended busy timeout. Require every request within budget, no busy refusal or ambiguous result, verified stopped state and unchanged metadata across ledger commit. Keep live use on hold pending separate end-to-end qualification. No weakening, redesign, reanchor or repair.
