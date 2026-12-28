# NZ475 — initial Director estimate in the existing budget card

**GO_SCOPED_SYNTHETIC_INITIAL_UI_AND_MARKER / ACTUAL_BROWSER_RUNTIME_HOLD**

Product parent `3874c4979c174d4e28dc825945054206134012eb`, candidate `candidate/nz475-initial-budget-ui`. Only app.py existing render_index C marker block and static/ui.js existing budget card changed; add two tests and this report. 2M+3A, 398 other parent blobs unchanged. No HTTP handler, parser, detached projection, engine/evaluator, policy, continuation adapter, original test, HTML/CSS or launcher change.

## Designer and marker contract

Read actual [NZ366 Designer UX layout](../design/NZ366-PROJECT-CONVERSATION-UX.md), blob `8f46828579a74b74c49bb05ce1b144beea84ad29`: Graphite/Mint, existing mission detail usage/status/event/evidence components, activity area, no duplicate budget calculation, STOP reachable. Reuse exactly the existing card within agent detail beneath agent-usage, no second card/controller/router, CSS, or design system redesign. This is the existing inline activity presentation, not a new qualified right sidebar.

Initial presentation is the shared `data-budget-preview-fixture="1"` AND exact non-sensitive `data-budget-preview-kind="initial"`. Original continuation marker still the exact shared attribute alone, unchanged original branch. No marker on absent/malformed/foreign/wrong/stale/unpaired initial binding, any of four P attributes (even None), D/offline, closing or STOP. Initial-only exact FixtureBinding, independent pinned NZ473 _inputs, same actual owner metadata and held locks through native._owner, marker existence via lstat only, binding refs and _inputs rechecked; same current paired server session, no offline/P/closing/STOP on final check. No DB, ledger, anchor or payload content read, no projector/evaluator or actual quota call. No ID or token in markup. Presentation only: a root page served before pairing needs fresh paired fixture page, then normal pairing; no auto reload or re-pair. No proof that future protected read will succeed.

## UI contract

At bootstrap capture exact initial kind versus absent-kind continuation with shared exact marker. Unknown, changed, removed marker or kind invalidates page (sticky on observed mismatch), not a route switch; require new page. Existing eligibility guards remain; exact current selected/rendered NAZENT mission, positive prior STOP observation, token, generation, matching card/title/button/status/values DOM identities, P/D exclusion. Initial additionally requires current rendered status running and all four used counters zero, clearing presentation once the normal mission observation changes. This is a conservative presentation check, not authority. Same existing title becomes:

**Estimare inițială · înaintea primei decizii NAZENT · fixture sintetic, fără cotă reală sau autorizare**

Only explicit click, single GET on existing /api/autonomous/{mid}/budget-preview, no-store, redirect error, captured session/kind/generation/selection, no automatic read/poll/dispatch/replay. Existing 10s AbortController and strict 4KiB UTF-8/decoded duplicate-key grammar reused. Existing old continuation shape (soft<=1, partial HOLD and STOP handling) unchanged. Initial accepts only exact five-key 200 ADVISORY_CONTINUE/ADVISORY, operational_authority false, soft=2, exactly one call, positive bounded tokens<=32768 and seconds<=240 (no hardcoded estimate), all 15 residual fields exact bounded ints, mission_cloud=0, deadline>=estimate. No partial/continuation cross-shape, no arbitrary text/ID/routes or extra data. Actual fixture HTTP estimate 1/3208/240/soft2 is an illustrative tested output, not a real quota or measurable tokens.

Initial 503 exactly UNCONFIRMED/null or NZ474 legacy transport fence HOLD_DENIED becomes neutral HOLD with no values and no lock. Malformed results similarly neutral. Exact current token invalid403 locks, stale response never locks another view. Abort/clear on existing selection/new/hide/project/Legacy/pagehide/lock/STOP/timeout/unavailable/D actual DOM removal and observed marker mismatch. No positive result retained after observed initial history change. STOP never blocked by budget card. Point-in-time fixture observation only; no actual browser/native execution or operational admission.

## Actual tests

New Node VM from actual exact HTML DOM with removed IDs genuinely absent from lookup; modeled fetch queue and no real browser/server. 7 methods:
1. Exact paired initial marker/kind, current running zero counters, all P/D/default/unpaired/unknown exclusions, no GET on navigation.
2. Actual literal fixture values, all 15 hard counts; dynamic alternative bounded estimate; one explicit GET under double click; no POST/auto read.
3. Initial vs continuation cross-shape both directions, malformed/unknown/extra/caps/bool/duplicate/decimal/invalid UTF8/oversize and hard deadline/cloud failures.
4. Generic late and declared 503, malformed 503 and 403/404 neutral, prior values cleared, current exact invalid-token403 locks.
5. Changed/missing marker/kind aborts, sticky invalid even after restoration, stale 403 no lock.
6. Stale selected mission/header/body, no publish/lock in new view.
7. Actual STOP request remains reachable, hide/new/project/Legacy/lock/unavailable/timeout/pagehide and actual modeled D DOM replacement/no replay.

New socketless marker tests (2) actual NZ418 independently pinned owned fixture via actual Handler root. Positive both marker attrs once, exact owner read one call and two input validations, no DB/anchor/projector/evaluator/workspace/status calls or sentinel exposure. Negative default, foreign owner, invalid approval/permit, wrong latch, unpaired, closing, P attrs, D, STOP before/during owner, token/binding/P/D/closing changes during owner and real STOP marker. DB digest and anchor parity. Existing continuation tests (2) run unchanged on separate process with actual C owner and no protected read/projection for marker.

Original NZ463 VM7, revised I5 NZ472 VM5 (historic original 0/5 stays failed, not reclassified), original NZ466 CSV7 and standalone D VM also separately run with original tests unchanged.

## Execution evidence

Dot Cloud (not Azure). Node v24.24.0, env-i, permission exact test/UI/HTML read allowlist, 30s fresh per test process, no real fetch/browser/listener. Original standalone D reads only test/UI. UI source syntax check PASS.

Python3.12.16/SQLite3.55.0, uid1000, UMask0077, env-i, -I -S -B, 60s wall per process, CPU50/55s, AS512MiB/file16MiB. Initial marker uses H02 service-boundary stubs and exact engine.ROOT for HTML; no provider/model/credential bootstrap. Original continuation marker imports actual engine source with standard ctypes/wintypes initialized before audit, synthetic credentials.load once mocked None and model_registry.load once mocked fixed empty, then zero calls with hard spies. No actual provider or credentials. Test-only audit hook before product imports denies socket/DNS/process/ctypes effects, non-owned SQLite, external writes/credentials/registry files and foreign descriptor locks. Only disposable NZ418 fixture setup can write; actual marker read spies zero. Not OS/native containment/B467 clearance.

Runner SHA256 `274c1ab473fa897feacd2e4387b7983ca4c646713c56c29f7fbdbacbc6021ff0`. Node commands were exact named test, with only read permissions described above; marker commands:
```sh
env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 HOME=/tmp/nz475/run TMPDIR=/tmp/nz475/run \
  RSA_DATA=/tmp/nz475/run/profile NAZERA_SESSION_POLICY=restricted \
  timeout 60s "$P" -I -S -B /tmp/nz475/guard.py initial
env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 HOME=/tmp/nz475/run TMPDIR=/tmp/nz475/run \
  RSA_DATA=/tmp/nz475/run/profile NAZERA_SESSION_POLICY=restricted \
  timeout 60s "$P" -I -S -B /tmp/nz475/guard.py continuation
```

Actual source staged: 82 initial exact Git files, 80 unchanged SHA256 before/after excluding two modifications; additional standalone D exact file verified separately. HTML `7f6816b3c6b827902fb5d826710d71c9d88357b7`, CSS `e85b42da27ed59e9027fedca5d310e5c3983e435` untouched. Original NZ463 VM `9234d17dc02dfaca433314804dcc816178e56dcb`, original marker `024b69035d6283c3cde6d1ac366f8f048db83eb4`, NZ472 revised I5 `5747f5c9bb3138d00ee7f0c8ebe30f17e7e8edb3`, NZ466 `eeaf88dfa61225b268dc4a4a0c5caf23f363903e`, standalone D `767de6a531a1c97ae90be5d5f65977bbb2c525fd`. New files:
- app.py `d62781a67195e13d725e04f7cf2bec89c43d6786`, SHA256 `df5872de4a538ba0c3ab7c0eeb03c5ed59618039b2a4b1eedf7cad32856a80ba`.
- static/ui.js `006ac41a7265e247889ea65c8e31d2d7ccf980fe`, SHA256 `c136a1ed41fd0b765afdae94a8609faccca853106dac11b9e66376d343aa9549`.
- tests/test_initial_director_budget_marker.py `44b6829a43b0adbfb6f8376bf9243cb6e7916427`, SHA256 `700f02bf9383f7c5ca22f00052cba09921ac6bf84eec8c3605d3e9dcdeb0c6b3`.
- tests/test_initial_director_budget_ui.cjs `c849ea13d28b4a2cb85296d52846ee87cf4a57fa`, SHA256 `8dfc6121e05907435bf00d4516c1f28690666052c0cd9bb0124dedd1e6fe5218`.

| Actual run | PASS | Fail/error/skip/cancel | Exit | Raw SHA256 |
| --- | ---: | --- | ---: | --- |
| New initial VM | 7/7 | 0 | 0 | `55b7bd598110e7d1776aa9618d550692ee2b925b69e2829c6b0a856b6cb65930` |
| Original NZ463 VM | 7/7 | 0 | 0 | `eac949a06f1dcb94d024fd2479e5b7a8483ec44bd4489e5a091759fc308d15b6` |
| New initial marker | 2/2 | 0, audit0 | 0 | `bb8ee1509fc447c7f5e91f6d839b820e64b45fd1ff9e7116c4d0628987f595e2` |
| Original NZ463 marker | 2/2 | 0, audit0 | 0 | `69b1d4499af287b4fcc41a78f89ec113bff5045f9bbd3462bba187168337de74` |
| NZ472 revised I5 | 5/5 | 0 | 0 | `f936df24dd7fc01dfaf27374b7fccd78d7e26a805dc34d0b4bb882857870e3a8` |
| NZ466 CSV | 7/7 | 0 | 0 | `d57589fd504b8c2f4115c5b1907d19a8f6a86dd4e083cd42aecc1f93ee8ef37c` |
| Original D standalone | PASS | — | 0 | `9f1037f83c77217c4131a2b24efaf50468eb53fda1c09fef8f60fdae4e8695cd` |

No raw failures in these seven independent scoped runs. Raw exact stdout+stderr follows, UTF-8 with terminating LF.

### new-ui-first (exit0)

```text
✔ NZ475-01 fixed initial card only paired current running zero history and no automatic request (361.825874ms)
✔ NZ475-02 exact one explicit GET and literal aggregate, dynamic bounded estimate and all 15 counts (145.200852ms)
✔ NZ475-03 initial and continuation cross-shape, bounded parser and malformed output never render values (421.200669ms)
✔ NZ475-04 both late and declared generic 503 neutral, no lock except exact current 403 (252.703087ms)
✔ NZ475-05 changed/missing marker or kind permanently invalidates page and aborts stale wire (176.00565ms)
✔ NZ475-06 stale selection and body cannot render or lock a new mission (65.310588ms)
✔ NZ475-07 STOP, timeout, project, lock, pagehide and actual D DOM removal never replay (755.063317ms)
ℹ tests 7
ℹ suites 0
ℹ pass 7
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 2183.231238
```

### old-ui-first (exit0)

```text
✔ NZ463-01 marker, pairing, STOP confirmation, P exclusion and exact rendered selection (243.837854ms)
✔ NZ463-02 explicit single GET, all 15 residual fields, no poll or authority (68.772539ms)
✔ NZ463-03 partial HOLD distinct, zero residual is zero, null is unknown, proof HOLD clears (130.678512ms)
✔ NZ463-04 reject malformed, decoded duplicate, extra data, caps, mismatched status and invalid UTF8 (254.728091ms)
✔ NZ463-05 stale success and stale token 403 cannot leak or lock new mission, current token invalid locks (159.488027ms)
✔ NZ463-06 timeout, STOP unavailable, hide, new, Legacy/project and pagehide clear and abort (406.732637ms)
✔ NZ463-07 actual D DOM removal and lock/pagehide: no stale 403, no unexpected request (74.554806ms)
ℹ tests 7
ℹ suites 0
ℹ pass 7
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 1343.884322
```

### marker-initial (exit0)

```text
Python 3.12.16 SQLite 3.55.0 uid 1000 bootstrap (0, 0)
test_default_unpaired_stale_foreign_p_d_closing_and_stop_drift_absent (test_initial_director_budget_marker.InitialMarkerTests.test_default_unpaired_stale_foreign_p_d_closing_and_stop_drift_absent) ... ok
test_exact_paired_initial_kind_metadata_only_no_sensitive_content (test_initial_director_budget_marker.InitialMarkerTests.test_exact_paired_initial_kind_metadata_only_no_sensitive_content) ... ok

----------------------------------------------------------------------
Ran 2 tests in 0.026s

OK
AUDIT_DENIALS 0 []
```

### marker-continuation (exit0)

```text
Python 3.12.16 SQLite 3.55.0 uid 1000 bootstrap (1, 1)
test_default_p_offline_stop_foreign_and_invalid_inputs_no_marker (test_adaptive_budget_preview_marker.MarkerTests.test_default_p_offline_stop_foreign_and_invalid_inputs_no_marker) ... ok
test_exact_c_marker_no_data_no_projection_or_database (test_adaptive_budget_preview_marker.MarkerTests.test_exact_c_marker_no_data_no_projection_or_database) ... ok

----------------------------------------------------------------------
Ran 2 tests in 0.172s

OK
AUDIT_DENIALS 0 []
POST_BOOTSTRAP_CALLS 0 0
```

### test_integrated_i5_ui.cjs (exit0)

```text
✔ I506 actual removed DOM after successful offline pairing, only allowable requests and legacy/project entries inert (86.046882ms)
✔ I507 fixed ISA preview and actual global STOP header remain usable after main replacement (52.907365ms)
✔ I508 403 lock, pagehide and persisted pageshow after real deletion, no replay or dereference (40.652891ms)
✔ I509 pending P body abort before offline removal; stale 403 cannot lock or publish and legacy timer cannot dereference (83.500954ms)
✔ I510 lost STOP/status and locked offline page never restore project or legacy shell (38.168272ms)
ℹ tests 5
ℹ suites 0
ℹ pass 5
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 306.050443
```

### test_offline_isa_export.cjs (exit0)

```text
✔ NZ466-01 real HTML D calculation then explicit one-shot CSV with exact bytes and cleanup (68.261473ms)
✔ NZ466-02 ordinary, P, C and unpaired D: no exposed control or requests (220.840458ms)
✔ NZ466-03 failed calculation, unavailable authority and disabled or pending STOP deny (195.971022ms)
✔ NZ466-04 bounded exact positive status only; malformed, unknown, STOP, transport refusal (315.550629ms)
✔ NZ466-05 current 403 locks, stale 403 after pagehide/replaced view must not lock or download (200.254663ms)
✔ NZ466-06 awaited STOP, deadline, detached body stream, and URL lifecycle on pagehide (174.512072ms)
✔ NZ466-07 unsupported local Blob or failed click: no fallback, link and URL cleanup (79.473711ms)
ℹ tests 7
ℹ suites 0
ℹ pass 7
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 1260.312751
```

### d-original (exit0)

```text
Offline UI fixture PASS
```

## Disposition

No actual browser/native/live execution or quota proof. No provider/model/credentials/payment, B467 preparation HOLD, I6 UNKNOWN/HOLD/no replay, no repin/activation/merge/main/CI. Learning OFF, Restricted, Free-only, Decision2 OFF.
