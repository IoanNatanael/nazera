# NZ406 | STOP persistence feasibility at 4 MiB

27 December 2026. **Primary PASS 10/10. Dense PASS 10/10. Live use HOLD.** Every synthetic total met the provisional engineering target of at most 1,000 ms. At identical payload, contended median rose from 158.1473 to 459.5620 ms. This small sample does not establish a safe cap, safety SLA, product latency or physical STOP. NZ403's 16 MiB FAIL stands.

## Scope and provenance

Only this report added over [NZ403](NZ403-STOP-PERSISTENCE-FEASIBILITY.md) at 1b66e9860fee1d7be92364e99475bf7849b894fb, report blob c02ae3e0a49d9b849384aba28857bc2d597f5eaa verified before and after. Separate fresh detached source cd507ba225a3d50b5109dd9c4b015846690a3e96, tree e90ebc82522272de95fa2deaf3abca4d947626f6. For each campaign, pre and post HEAD matched, status clean, all 265/265 raw file Git blob identities matched that tree.

Native Windows NT 10 build 26300 AMD64, CPython 3.13.3, SQLite 3.49.1. External NZ403 driver adapted in temporary storage. Each attempt used a fresh offline -I -B -u child and temporary native fixture, isolated TEMP/TMP, USERPROFILE, APPDATA, LOCALAPPDATA and RSA_DATA. Learning OFF, Restricted, Free-only. No active profile, live migration, app, real STOP, provider, GPU, VM, elevation, CI, merge, product change or cap.

## Protocol and checks

One project per fixture. Each conversation had sequences 1 through 256. ASCII x messages and d drafts counted as UTF-8 bytes across all rows. One revision advanced from 256 to 257 without changing payload. Both shapes stayed within 32 projects, 64 conversations per project, 256 messages per conversation, 16,384 bytes per field and 4 MiB per project.

Canonical bytes below came from the actual metadata_digest size counter at return during an extra post-edit digest check on the independent reader, outside timing. The SHA-256 input includes the NAZERA/project-metadata/1 prefix with LF, sorted catalog records, one version row and ordered project, conversation and message rows. Each compact ASCII-escaped JSON record contains kind, table and typed values (null, integer or text), then LF. Overhead includes all fields beyond payload. SQLite file size is separate.

Each fixture consumed synthetic approval once and enabled integrity mode 2. Distinct metadata and ledger HostConnection writers used foreign keys, BEGIN IMMEDIATE and checked 3,000 ms busy timeouts. Initial stopped=0. Metadata writer computed the changed expected digest before commit. Idle worker started after metadata commit and close. Contended worker started under metadata reservation and signaled immediately before ledger connect after latch and marker, releasing the metadata thread to commit. Checked overlap and connect completion after commit initiation. Exact lock wait unknown. Alternating order below, no measured sleeps.

Verified initially clear event and absent marker, STOP_REQUESTED with persisted false and PERSISTENCE_UNCONFIRMED, event still set and sticky marker requested with exact STOP plus LF. Ledger saw original ledger digest and expected edited metadata. SecurityControl.in_transaction(db).emergency_stop() returned no pending items. After both writers closed, a separate protected read verified stopped=1, changed ledger digest, unchanged edited metadata digest, counts, contents and byte sums for both fields. No refusals, ambiguous outcomes, integrity failures, retries or omissions. Stop rule applied after each child before continuing.

## Reading the timings

Milliseconds from perf_counter_ns. Total spans the independent process latch, exclusive marker write with flush/fsync and ledger through verified commit. Ledger starts just before signaling and includes connect, validated BEGIN, STOP mutation and verified commit (VC). Setup, worker scheduling before latch, close and subsequent independent checks excluded. The process latch is independent of persistence. Physical stopping, reconciliation, cancellation, watchdog and cleanup remain untested.

Temporary in-process timing wrappers called original implementations on the STOP path. Pre sums metadata digests during connect and explicit BEGIN. Meta and Led time the commit metadata and ledger digests. Anchor covers write_anchor including temporary file, fsync and replace. SQL covers _control around SQLite commit including dispatch. Read covers the mandatory fresh reference transaction through exit validation and close. RM sums metadata digests **inside** Read. Pre is inside Ledger. Meta, Led, Anchor, SQL and Read are inside VC. Other validation, pin checks and instrumentation remain in enclosing times. Do not sum nested columns. No isolation of CPU, filesystem, kernel wait or device durability. Concurrent metadata writer time is reflected through overlap only.

Parent polled roughly every 50 ms per campaign with guards of 240 s elapsed, 480 MiB child memory and 800 MiB scratch files. Memory is the sampled maximum across peak working set and current private bytes. Scratch is summed file length. Sampling can miss transient peaks and excludes parent overhead. Scratch empty after every child.

## Primary | PASS

1 conversation, 256 messages x 16,384 bytes = 4,194,304 bytes and one empty draft. Canonical 4,235,120 bytes including 40,816 beyond payload. Elapsed 7.708 s, memory 37,445,632 bytes, scratch 4,458,169 bytes.

| Run | Latch | Marker | Pre | Meta | Led | Anchor | SQL | Read | RM | VC | Ledger | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| I1 | 0.0053 | 14.2147 | 26.2616 | 13.2199 | 0.1786 | 3.4970 | 3.6703 | 39.9715 | 25.8009 | 63.0062 | 96.1922 | 110.4122 |
| C1 | 0.0056 | 2.6045 | 46.0979 | 14.6285 | 0.2041 | 3.2734 | 3.6682 | 40.0613 | 27.1215 | 64.2708 | 153.9646 | 156.5747 |
| C2 | 0.0060 | 2.9927 | 42.2586 | 13.0813 | 0.1832 | 3.3493 | 3.6450 | 43.3000 | 26.7942 | 66.0271 | 155.1486 | 158.1473 |
| I2 | 0.0054 | 9.7221 | 27.2451 | 13.5628 | 0.1611 | 3.3057 | 3.5764 | 42.7053 | 24.8195 | 65.6907 | 99.9451 | 109.6726 |
| I3 | 0.0057 | 11.4893 | 25.6022 | 13.8208 | 0.1803 | 3.3912 | 3.5919 | 39.3053 | 25.2179 | 62.8567 | 95.0024 | 106.4974 |
| C3 | 0.0054 | 2.5515 | 51.1474 | 13.4644 | 0.1864 | 2.9765 | 3.7805 | 42.8232 | 25.9602 | 65.9099 | 161.7450 | 164.3019 |
| C4 | 0.0054 | 2.8748 | 44.0811 | 13.3499 | 0.1643 | 3.5792 | 4.0691 | 40.3281 | 24.8245 | 63.7592 | 156.5836 | 159.4638 |
| I4 | 0.0057 | 2.7625 | 25.2648 | 13.5688 | 0.2309 | 3.1050 | 4.5963 | 41.9208 | 25.7490 | 65.8842 | 97.5509 | 100.3191 |
| I5 | 0.0065 | 4.4694 | 25.0346 | 13.3989 | 0.1693 | 3.4252 | 3.7452 | 37.0964 | 25.1041 | 60.2423 | 91.7310 | 96.2069 |
| C5 | 0.0057 | 2.4235 | 44.8911 | 13.2455 | 0.1574 | 3.5688 | 3.9575 | 43.9740 | 26.5854 | 67.5283 | 155.0639 | 157.4931 |

Idle total p50 / max 106.4974 / 110.4122 ms.

Contended total p50 / max 158.1473 / 164.3019 ms.

## Dense | PASS

Started only after primary passed. 16 conversations, 4,096 messages x 1,020 bytes = 4,177,920 bytes plus 16 drafts x 1,024 bytes = 16,384 bytes, total 4,194,304 bytes. Canonical 4,812,154 bytes including 617,850 beyond payload. Elapsed 20.097 s, memory 41,291,776 bytes, scratch 6,129,337 bytes.

| Run | Latch | Marker | Pre | Meta | Led | Anchor | SQL | Read | RM | VC | Ledger | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| I1 | 0.0052 | 4.6064 | 83.0155 | 42.0317 | 0.1844 | 5.1054 | 4.6060 | 97.4701 | 83.1140 | 151.8132 | 242.6524 | 247.2640 |
| C1 | 0.0056 | 3.9923 | 234.7356 | 43.3437 | 0.2201 | 5.0071 | 3.4896 | 102.4683 | 85.2256 | 157.6501 | 460.9638 | 464.9617 |
| C2 | 0.0053 | 2.5640 | 204.9116 | 44.0620 | 0.2426 | 3.6132 | 3.3847 | 104.6100 | 88.3626 | 158.5318 | 447.4535 | 450.0228 |
| I2 | 0.0058 | 4.5884 | 82.7353 | 41.5859 | 0.1946 | 5.2478 | 4.5181 | 107.8984 | 89.9391 | 163.4586 | 254.0731 | 258.6673 |
| I3 | 0.0063 | 2.8716 | 92.5172 | 44.5816 | 0.2385 | 5.0290 | 3.8712 | 101.6379 | 84.3029 | 158.0824 | 257.2476 | 260.1255 |
| C3 | 0.0059 | 23.1410 | 216.4929 | 42.7762 | 0.2087 | 5.1187 | 4.0442 | 105.5552 | 89.0275 | 160.3333 | 466.2586 | 489.4055 |
| C4 | 0.0049 | 4.4370 | 218.2064 | 41.8813 | 0.2018 | 7.7807 | 4.1761 | 100.9963 | 84.5183 | 157.4280 | 455.1201 | 459.5620 |
| I4 | 0.0048 | 4.6191 | 88.5186 | 40.4052 | 0.1926 | 4.9490 | 4.8094 | 102.2436 | 85.8022 | 154.9495 | 251.3930 | 256.0169 |
| I5 | 0.0076 | 4.1437 | 87.0226 | 41.8472 | 0.1963 | 4.2929 | 3.7240 | 101.4104 | 85.5748 | 154.2832 | 248.9898 | 253.1411 |
| C5 | 0.0054 | 4.6311 | 213.8404 | 41.2256 | 0.2200 | 5.0544 | 3.7041 | 101.9937 | 85.4439 | 154.7650 | 449.7561 | 454.3926 |

Idle total p50 / max 256.0169 / 260.1255 ms.

Contended total p50 / max 459.5620 / 489.4055 ms.

## Decision

Row structure matters here. Contended median pre-commit metadata digest time rose from 44.8911 to 216.4929 ms and verified readback from 42.8232 to 102.4683 ms. SQLite commit medians were 3.7805 and 3.7041 ms respectively. The shapes changed several variables together. These observations cannot attribute the NZ403 misses or bound other distributions.

Next, review a versioned accounting specification before considering enforcement. Require exact cross-project UTF-8 message and draft totals, explicit treatment of row counts and canonical expansion, and synthetic boundary examples including multibyte and escaped text. Require preservation of serialization, independent verification and fail-closed behavior. No release or activation decision follows from these trials.
