# NZ703 / NZ705 — Restricted offline suite health

## Measured parent campaign

Exact public source: `559ca0167790ba94305cab4e9b4543b35d1320f7` /
tree `fa0c59d95271b2bf790ba38aa488ec9c0146bb96`.
Nine separately bounded groups, then isolated reruns of affected methods.
Fresh private HOME/data per group, no credentials, Restricted policy,
audit refused network, process starts and real-profile paths. No CI
standard-mode override or native/product startup.

| Distinct methods (one per failing subtest parent) | Initial | Latest actual reruns, same parent |
|---|---:|---:|
| PASS | 1,187 | 1,296 |
| FAIL | 108 | 67 |
| ERROR | 91 | 91 |
| SUBTEST_FAIL | 4 | 1 |
| SKIP | 18 | 18 |
| Total | 1,408 | 1,473 |

The 65 additionally reached methods were enabled by adding the exact
tools directory to the isolated test runner import path; no production
code change. Three class-setup errors on historical source pins and 165
of 264 test modules were not executed. This is **not full-suite PASS**.
Observed failures are not all confirmed product defects.

- Memory 262/262 and learning 183/183 passed in the initial groups.
- Many archived or historical tests require retained fixture/oracle
  inputs (e.g. `NZ576_EXPECTED`) or exact historical commits. Do not
  fabricate oracle files, re-pin history or suppress failing tests.
- Engineering, classic, routing and provider groups had mixed results
  with Restricted mode; one attempted urllib request was denied during
  a router test, with no network used. Do not relax policy to get green.
- Some grouped tests share import-time state. Isolated reruns resolved
  additional cases (e.g. hybrid Director and Gemini STOP interference).
  Remaining failures require exact source-bound diagnosis.

## Confirmed test-harness fixes

1. NZ703: the project scope adapter test fixture formerly created its
   SQLite file under ambient umask 022 then immediately required private
   mode. It now exclusively creates the fixture file at mode 0600;
   duplicate creation refuses and leaves original bytes untouched.
2. NZ705: independently reproduced the two existing race tests under
   umask 077. Fixture observer queried another thread's SQLite
   `in_transaction` while the peer was inside `BEGIN IMMEDIATE`,
   blocking the winner until the peer's busy timeout. Current-connection
   positive observation now short-circuits the same existing
   any-active-transaction rule; no product retry or SQLite busy
   behavior changes. One-winner and explicit no-retry busy assertions
   remain. Added active/idle journal observation and orphan denial test.

The combined fixture correction passed all 27 methods under ambient
umask 022. The scope adapter tests measure synthetic local test profiles.
No actual client data, native Windows mutex, provider, or runtime
activation was involved.

This campaign does not qualify the current product for native START,
operational Director requests, Learning, or Capture.
