# NZ417 | Native bounded metadata envelope

27 December 2026 · **HOLD at primary I1 setup. Zero measured STOP requests.** The unchanged NZ381 suite passed separately. The driver called a mode-2-only reader before enabling integrity. This leaves the NZ408 envelope unqualified. There is no latency finding or demonstrated product regression.

## Source and scope

Fresh candidate/nz417-native-bounded-metadata-envelope worktree from accepted NZ411 e156ea2dc5265935f2af4467dc170b8834523b6a, parent 20ebda7b892654bc38f359d13e7e361beb79d488. Before and after the probes, HEAD matched, tree b27c0b2ea17e60ed94e6e73c18b1526766367d96, status clean, 270/270 raw working file Git blob hashes matched the tree. Only this record added afterward.

| Source | Git blob |
|---|---|
| security_state.py | 8b301a204de10fe54265f380cbfb390ccd92780b |
| project_native_transaction_owner.py | 4e327f32b1645d100859ac8d341577aaeb4f9d8d |
| tests/test_project_metadata_bounds.py | 6c4eb96db1bc4b33562155f050215b2ee6a8eeea |
| tests/test_project_native_transaction_owner.py | c1c94b39071cdc5b18d3c537942bb6eb6fc77e68 |
| profile_guard.py | 4d9a34580383ef264a0a79c5c3efda6d6474be8b |
| [NZ408 contract](NZ408-BOUNDED-PROJECT-METADATA-POLICY.md) | a0c88a6e7bf3c8d13aaf5726188b5c445c0dbb82 |
| [NZ406 protocol](NZ406-STOP-PERSISTENCE-4MIB.md) | 8f0c186ebcbc0bc39bcf0a4391cdd06ffb304b22 |

Native Windows 10.0.26300.10253, CPython 3.13.3 AMD64, SQLite 3.49.1. Offline serial children with Python -I -B -u, original profile guard and Windows mutex checks. External driver, user-only staging ACL, fresh per-child temporary directory and isolated TMP, TEMP, TMPDIR, USERPROFILE, APPDATA, LOCALAPPDATA and RSA_DATA. Learning OFF, Restricted, Free-only. No application start, active profile, live data, physical STOP, VM, elevation, provider, GPU, CI, merge or activation.

## Observations

| Child | Outcome | Wall s | Sampled memory bytes | Sampled scratch bytes | Remaining scratch entries |
|---|---|---:|---:|---:|---:|
| Original NZ381 | PASS, exit 0 | 1.396 | 34,070,528 | 151,734 | 0 |
| Primary I1 | HOLD, exit 1 | 0.281 | 33,955,840 | 53,339 | 0 |

NZ381 ran the unchanged test_project_native_transaction_owner module via unittest with failfast. All 17 passed in 1.178 s, zero skips, errors or failures. These are legacy fixture tests. No NZ411 BoundsTests run.

Parent elapsed 1.678 s across both children. Poll interval about 45 ms with stops at 550 s overall, 480 MiB child memory and 800 MiB scratch, within the requested 600 s / 512 MiB / 1 GiB ceilings. Memory is the maximum sampled peak working set or current private bytes. Scratch sums file sizes in the child's temporary directory. Sampling can miss transient peaks and excludes parent overhead. No resource stop.

## First HOLD

The original bounded_temporary_fixture yielded a fresh lease with PROJECT_METADATA_BOUNDS_V1 selected and a mode 1 pin. The external driver's first ledger-baseline request was `read_transaction(path, fixture=pin)`. On context entry, security_state.py line 880 raised `SecurityDenied: security_state_reconciliation_required` before opening the reader. The supplied pin must already be in mode 2. Omitting it would violate the registered bounded owner check. The driver never reached approval issuance, enable, Store construction or seeding. No guard was changed. The parent stopped immediately after this child, without adjustment or retry.

| Planned series | Idle completed | Contended completed | Status |
|---|---:|---:|---|
| NZ406 primary | 0/5 | 0/5 | I1 setup HOLD |
| NZ406 dense | 0/5 | 0/5 | Unstarted |
| 32 roots, 16 conversations, 4096 messages, escaping and multibyte mix, revision 999 to 1000 | 0/5 | 0/5 | Unstarted |
| Multi-project aggregate at 4 MiB with canonical boundary | 0/5 | 0/5 | Unstarted |
| Separate over-capacity edit with ledger STOP | 0/5 | 0/5 | Unstarted |

No measured row counts, payload or canonical sizes. Preliminary arithmetic on synthetic records supplied no fixture evidence. Metadata precheck, commit, nested readback, latch, marker, ledger commit and its readback, and total are all unavailable. No persisted STOP or rejection invariants verified. The provisional 1000 ms target remains unevaluated. No maxima, physical protection or SLA established.

## Next decision

Require a separate mandate for a corrected driver. Review the existing mode 1 enable connection with the exact pin and a validated writer reservation to obtain the initial ledger and anchor, then roll back and close before one-use approval and enable. Require independent baseline agreement and confirmed mode 2 before protected reads. This proposed sequence was not exercised here.

Keep live use on hold. Require a new complete campaign with actual Store admission, independently counted feasible boundaries, five idle and five contended runs per shape, every latch-through-verified-ledger total at most 1000 ms and no ambiguous or busy outcomes. Verify the latch and sticky marker separately, confirm persisted STOP on a fresh reader, and prove rejected edits preserve all logical rows, revisions, digest pair and exact anchor before ledger mutation. Keep the first-failure stop rule.
