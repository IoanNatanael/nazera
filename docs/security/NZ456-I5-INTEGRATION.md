# NZ456 — I5 Restricted shell reconciliation

**GO_SCOPED_FOR_INDEPENDENT_REVIEW / RAW_LEGACY_AND_PLATFORM_HOLD / NO_COMBINED_LAUNCH.** Learning OFF · Restricted · Free-only · Decision2 OFF.

Manual direct cloud relay only, immutable private registry `c51a3a318d61736f7822747f599f9e6c66425d01` / `missions/NZ-456.json` blob `3a15552edc522cd8d7b784b863d8a3688f21e5b0`. Exact registry file read, not legacy main. Prepared handoff `c240f9bc8a36d65a65f58c0791b0e4f0702261e1` / `docs/NZ450-I5-PREPARED-HANDOFF.md` blob `b939178ae546020f0124aa94fc475a5d37fee7f8`; independent I4 acceptance `b361c39b08600fa3bd2493999d4332f31667d1e1` / `docs/NZ455-INDEPENDENT-CLOUD-ACCEPTANCE.md` blob `39cca82dff324bd89c6fde48e296eb5c2f38d8ec`. Exact branch ref returned 404, branch and NZ456 commit search empty, no other execution identified; ref absence rechecked before candidate publication. No NEXUS ATT/ACK/receipt manufactured. No replay. I4 scoped acceptance only.

## Immutable inputs and delta

Accepted I4 `3910344abcfd38d2f6677d6b2a17aa3957ef86f3`, unique parent `5f8c1e638dd157b966499a44ee3947ee42ca586c`, tree `ddd09620f5b135dcabff1e3405c466a8d6f951c7` (349 blobs). Exact D donor `d35b0da6d226f97c3f40e3fb65143033d3bd0739`, tree `3fdefe6e1e556096a96e5b1c9c217c6082dfc953` (266 blobs), exact frozen `f535ecdf9f92dab36965cf6942ca76a710a730e5` (255 blobs), NZ450 `818088ba3b0454badf840bd634374941819d5f36` inventory `d65d909578fa487d48c9454613305f0ca7332dec` §3.4/I5. Actual immutable Git compares and non-truncated recursive trees show D 20 paths (11A/9M), I4 107 frozen-relative changed paths; only app.py and static/ui.js overlap. 18/18 exact non-overlap donor blobs read, hash-object verified; both overlapping D/parent/frozen source blobs verified. Only these two existing paths reconciled, plus two new focused intersection test files and this evidence doc. No other changes. Intended exact delta 14A/9M, 340 unchanged parent blobs; one unique parent, no merge/cherry-pick/main/force-push.

| Path | D donor blob | Candidate treatment |
|---|---|---|
| `app.py` | `6489365e47114dcbbc462bbada963e1c7e569213` | RECONCILED `e32918d49d1abe1ad4273927e93e6992a3ae384c` |
| `docs/security/nz384-console.md` | `02882eb1e3ca326409d2084d2765edd255fcbd0f` | EXACT |
| `engine.py` | `e479f1fd4681719a23d5ca0a8503359788773581` | EXACT |
| `export_guard.py` | `b4e1ca9ccb603efc80ff4d735ef38ae57348ae84` | EXACT |
| `gemini_api.py` | `e50516e2331757e3c868c1f52639ad317d5616a7` | EXACT |
| `quotas.py` | `c382fbbce9b9f1ab455ccf11fc1dc346ffba5428` | EXACT |
| `restricted_policy.py` | `8586975cae5e3cdeb564f5f2848d6a1853f592e2` | EXACT |
| `static/ui.js` | `f8352e6c2c3c33ce9fcd45206fcb5f9d67ab5c7c` | RECONCILED `6bf185a3feb2d9f244fb1dcce6a87f5983a9ff61` |
| `storage_paths.py` | `817fd49ce18c8daa510b9b1d9505b9fb949af189` | EXACT |
| `tests/test_operator_pairing.py` | `92cbab8f81925cce09815b769580a1508c9b80ce` | EXACT |
| `tests/test_pair_console.py` | `7060032e80e1a0ae85287359f8a650ab4e81b399` | EXACT |
| `tests/windows_pair_console.py` | `703d631793680da3dc9db762281a9a8473c0dfba` | EXACT |
| `tools/restricted_demo/RUNME.md` | `e18b3894bff20559eac3d64b4fc706a6243057bf` | EXACT |
| `tools/restricted_demo/native.py` | `b9cf1f627ef92345a0846db14c2f2aa0436698ba` | EXACT |
| `tools/restricted_demo/run_demo.py` | `43136003d4112dd58787f0570d36329e46d7ec12` | EXACT |
| `tools/restricted_demo/test_boundary.py` | `60c2822013a3aa309915a43af7fed07d8c17e049` | EXACT |
| `tools/restricted_demo/test_launch.py` | `478723cedeb6b587019aa393802f7990a7b4b6c5` | EXACT |
| `tools/restricted_demo/test_native.py` | `2a05d225985e41ffe5af792a0405c683bf05b90e` | EXACT |
| `tools/restricted_demo/test_run_demo.py` | `4e001c79fd6e74df0e3e7f9b47b73d5b32fa1221` | EXACT |
| `tools/restricted_demo/test_ui.js` | `767de6a531a1c97ae90be5d5f65977bbb2c525fd` | EXACT |

New `tests/test_integrated_i5_shell.py` blob `c1925a29b7c0850a0870d458d1c70a64d6df5001`; `tests/test_integrated_i5_ui.cjs` blob `b1d85b2131384264be6f52cae41bb971110825d7`. Exact D launcher `tools/restricted_demo/run_demo.py` `43136003d4112dd58787f0570d36329e46d7ec12`, standalone branch, parent/tree/clean-checkout/native identity/interactive consent pin unchanged; new candidate cannot use that pin. No launcher re-pin or combined launch.

## Actual source hunks and boundaries

**app.py** parent `6b948e488ea88b1426c5d99489345f98f473f519` -> candidate `e32918d49d1abe1ad4273927e93e6992a3ae384c`; parent-relative hunks around -7,-111,-119,-159,-185,-433,-511,-522,-572,-713,-722. The D changes to console, startup/close and server guard are exact donor. The one P GET block is moved, not rewritten: validated_route -> guard -> private token -> exact root/static/security status -> OFFLINE_DEMO unconditional refusal -> P four exact read-only paths with original header/Content-Length/Transfer-Encoding checks and private fixture_get -> ordinary legacy. Reversing the single relocated P block produces **exact complete D app.py bytes**. OFFLINE_DEMO refuses before importing project_read_only_http, looking up _project_read_only_fixture, invoking fixture_get or opening the protected store. Non-demo P code byte-identical including path scope and body/header rules; no aliases, query, mutation, root path, global fallback or added native binding. Canonical PASS/STOP parsers unchanged D: pairing sole unauthenticated POST, STOP authenticated before ordinary OFFLINE_DEMO POST denial. Existing D startup/console/close and exact standalone pin preserved. D engine, export_guard, gemini_api, quotas, restricted_policy, storage_paths exactly imported; no added provider access or authority. Real offline arming remains Windows-only and exact pin-gated; test-only flag in separate fixture is not live arming.

**static/ui.js** parent `31d97ae0019dab7ca764387c02845e9acceb49b7` -> candidate `6bf185a3feb2d9f244fb1dcce6a87f5983a9ff61`; parent-relative hunks around -1,-22,-52,-62,-80,-162,-203,-215,-270,-288,-330,-373,-410,-527,-553,-594,-605,-627,-656,-665,-687,-708. Deliberate reconciliation:
- Immutable-at-presentation offline latch for this document plus server-supplied offline attribute, private API allows only exact global status GET and STOP POST in offline mode before fetch and on recheck after response/body. Download blocked; ordinary paired project-mode API restrictions remain. Pairing uses sole unauthenticated in-memory fetch and no storage, retry, provider/legacy refresh or discovery for offline branch. Original D fixed local ISA preview retained, no scientific/measurement claim.
- Before D main.replaceChildren(header,button,result), abort/invalidate pending project generation, clear selected conversation/project/maps, clear surviving rails, clear selected legacy/agent navigation state, keep aside hidden/inert, remove project-workspace body class. Project cleanup always clears state even after main nodes are absent; projectText/projectEmpty check actual lookup before rendering clearing operations. projectCurrent, project entry/reload/open/openChat, projectShell and legacy nav refuse offline; lock/pagehide/pageshow clear state without resurrecting legacy/project nodes. No broad catch masking a DOM exception. Existing original P generation/session/token/abort validation, all four GETs, bounded exact schemas, literal text and non-demo panel behavior retained.
- Legacy compose/settings/external/eco/intel/agent navigation, refreshProviders, refreshMissions, render and agent list/routes/open/render entry and post-read checks deny offline before touching absent DOM. Both original mission/agent polling callbacks have an upfront offline return before original token/selection checks or removed node lookup. Error banner helper handles absent legacy node and stale dismissal timer by node identity; STOP header remains present with existing observation/cancel/recheck, no automatic replay.
- Original D standalone VM initially passed; original Pairing UI source-shape oracle initially failed only because combined guard conditions changed literal timer check. Preserved original token/selection guard literally after a separate offline precheck, no original oracle change. Final actual source: all original D/P/Pairing/NZ262 VMs PASS; new HTML-derived DOM explicitly returns null for detached IDs (not lazy factory). No browser launch or real request.

**Exact donor Pairing fixture correction**, old I4 `a78b4c48a22c444071a99038ad26be63ee2f0d99` -> exact D `92cbab8f81925cce09815b769580a1508c9b80ce`, only setUp change: clear token for methods in Pairing.__dict__, inherited STOP tests retain their authenticated setup. Actual I4 baseline 37/40 (H02-01/08/14 403 Token invalid); actual I5 raw 40/40, P18 separately 18/18. This is donor fixture correction, not retroactive PASS, production auth weakening or original oracle edit. Historical I4 and I3 raw failures stay recorded.

All shared security_control.py, execution_authority.py, managed_process.py, security_state.py, autonomous_engine.py, project backend/memory and I1 R producers unchanged from I4, including scanner unconditional public HOLD, NZ453 STOP witness, P/C/S exclusive fixtures, C binding/no refund/ordinal3/4 HOLD. Existing product modes not co-enabled; D shell is separate, no combined pin/activation.

## Focused new intersection tests — 8 Python + 5 Node VM distinct, 13/13

I501 actual protected P four exact GETs offline refused before import/binding/read/fixture calls even with valid token; no token/incorrect token denied. I502 forged aliases/query/case, POST, duplicate headers, Transfer-Encoding, body, wrong origin/host refused without touching project store. I503 actual distinct non-demo P all four positive; header/token guards and scoped history unchanged. I504 socketless actual root/static/status only, legacy service spies untouched. I505 actual canonical pairing/one-use rejection and authenticated STOP request/status through existing fake-wire parser, marker/ledger persisted only in disposable fixture; unauthenticated STOP refused, termination unconfirmed. I511 mock shell failure/no browser timer or serving after unavailable console, invalid handoff refuses before constructing server. I512 exact launcher checkout refuses combined branch and parent before further inspection; fake Git responses only. I513 fresh synthetic offline import guard: no credential load/catalog refresh/provider DB/status, empty session, engine.available denied, synthetic session secret withheld, unexpected empty providers dir denied. No real arming/native/credentials.

I506 whole actual UI offline pair removes actual HTML-derived main children, connected getElementById returns null, aside hidden/inert, legacy and project entries/timers no requests; I507 fixed ISA densities and retained STOP header/status/one POST; I508 403 lock, pagehide and persisted pageshow after real deletion, no replay/dereference; I509 deliberately separate non-demo P read pending body, abort/generation+state invalidation at synthetic offline presentation switch, stale 403 does not lock or publish, legacy timer no detached node dereference; I510 lost STOP/status and lock, exactly one STOP, no re-pair/legacy restore or exception. VM forbids process/require/WebSocket and fetch spy permits only queued synthetic replies; does not establish browser behavior. Mode switch adversarial fixture is not an available live cross-mode transition.

## Execution evidence

Linux CPython 3.12.16 / SQLite 3.55.0; Node v24.24.0 synthetic VM. Source stage 171 exact Git hashes; 158 I4 baseline exact blobs, 11 D additions and 2 new tests; 9 tracked parent paths replaced/reconciled. All 18 exact donor and unaffected parent stage blobs verified and no unexpected SHA mismatch. Read-only clones for kit tests in disposable roots, all 171 clone hashes post-run identical. Public Gitleaks v8.30.1 tagged config exact Git SHA `256f64790ea6d954f0041024be2938089ae1e7a7`, 97,731 bytes, SHA256 `e163e53b9e7e8a8511e77271e2b323ed057759542a6d988258afe3a1fa329caf`, fetched before tests only for I4 regression parser, no scanner/binary.

Each Python group env -i, isolated owned disposable TMPDIR/HOME/RSA_DATA, -I -S -B, 90s timeout, CPU80/85s, AS512MiB, FSIZE32MiB, umask077. 17/17 negative synthetic audit controls per entered group, deny sockets/DNS/urllib, child process/fork/exec/browser, native DLL/extension loading, external leaf reads, foreign writes, source writes and unauthorized SQLite basenames. Only exact stage, standard library and pinned TOML/harness readonly. Existing exact directory traversal handles O_DIRECTORY|O_NOFOLLOW and EEXIST returned for proven existing ancestors without mutation; relative dir_fd resolved. No real profile, credential store/model/provider, app listener/start, browser, native scanner, payments or physical isolation claim. Storage fixture group permits its expressly created synthetic empty gemini.json marker only under disposable root; no credential loading. Guard is cooperating harness, not OS isolation.

Original tests that require forbidden actual listener or child process were exercised under the guard: refusal before socket creation or Popen retained as raw ERROR; intended scenarios NOT_RUN. No bypass or relaxed guard. Native Windows D tests not qualified on POSIX. Original boundary stops at WinDLL import, Launch module import fails before its three methods, Native seven methods NOT_RUN (not imported), five portable Preflight tests pass; four fail/error due platform, exact D donor-only preflight baseline same. No made-up Windows results.

Command template: `env -i PATH=... LC_ALL=C.UTF-8 HOME="$RUN" TMPDIR="$RUN" RSA_DATA="$RUN/profile" SystemRoot="$RUN/system" NAZERA_SESSION_POLICY=restricted DB_NAMES="<exact group basename allowlist>" STAGE="$STAGE" NZ414_TAGGED_TOML="$PIN" NZ425_TAGGED_TOML="$PIN" timeout 90s <pinned-python> -I -S -B guard.py <selectors>`. Stage clone for Boundary/Launch/Preflight because original temporary directory sits beside kit root. Node direct VM `node --permission --allow-fs-read=<exact test> --allow-fs-read=<static/ui.js> --allow-fs-read=<static/index.html> <test>`, env -i, timeout30s, no child/browser/network.

### Primary complete separated groups: 498 entered, 475 PASS / 5 FAIL / 15 ERROR / 3 SKIP

The table includes same_process separately (82 additional duplicate entries; 80 PASS/2 FAIL), not merged into primary verdict. Launch import failure has zero method entries and is separately recorded, not silently counted as PASS. Native 7 explicitly NOT_RUN, Launch 3 unentered, plus 3 in-campaign SKIP. Primary 476 distinct bodies after 22 inherited Pairing H02 references mapped to original StopAdmission bodies; 453 with a scoped positive, 20 without positive, three SKIP. Supplemental isolated Dispatch STOP positive -> 454 with at least one scoped positive, 19 without positive; never treat mixed results as full PASS.

| Group | Entered | PASS | FAIL | ERROR | SKIP | Guard denials | Exit | seconds | Transcript SHA256 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| new_project | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0.581 | `2fe2987d687affbeb6f9aa311960181dc41bede22cc192223c9d89029a84df04` |
| new_stop | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0.255 | `5e6c3b9285494dd22f6e4af1e78e4abb2f43216b8fee2d61440799df421c4fec` |
| new_pin | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0.209 | `71e36656bbb45f4cbe3759e464480cc32abd4f5b925b6e36bed6f476b2a811fc` |
| new_import | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0.239 | `c5777c946bd1d02bc8a15e843919b1cc9cb5dafb219dc18d56fb278268535e2e` |
| boundary | 1 | 0 | 0 | 1 | 0 | 0 | 1 | 0.173 | `d4b3b225ff866edbd894376fe97756dcd4be715cf61000049e1c02ccf7a278ee` |
| launch | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0.141 | `0ac594df5388c7457635a030d89bccda43f421439a55e4e349d4887da659a86a` |
| preflight | 9 | 5 | 2 | 2 | 0 | 0 | 1 | 0.237 | `57c80918a2552d07e3a478a41ba176a900e5e34473d5403e460c056cf9b445a0` |
| console | 5 | 5 | 0 | 0 | 0 | 0 | 0 | 2.314 | `88dd081ce5d208ccdecac6b0f4378fa6813b9f46531418a695f8297d69d8e273` |
| pairing | 40 | 40 | 0 | 0 | 0 | 0 | 0 | 1.829 | `122cecab40613edb8198bb0530340ad1fff46ed15bf4e7c34ed9c01ed1ccfc1f` |
| stop | 22 | 22 | 0 | 0 | 0 | 0 | 0 | 1.068 | `a8a702163473e205d34cf698908ab15759f94236d7f5f491d48ed6c9bab2491d` |
| storage | 19 | 16 | 0 | 1 | 2 | 1 | 1 | 0.288 | `5a4e37ff38facbd935f6ef7f9cfd895257046b46bbfa2582541a1b03c6a1f654` |
| export | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0.232 | `b805cf52fe47e797041b444d1ccd11003814b187a0a50a90ef8f1736b25d63ae` |
| policy | 7 | 5 | 0 | 2 | 0 | 2 | 1 | 0.371 | `91b7d0f123f2ae4d5c402547c9a70ad23b0e19b321350b7bd141915d92bf7c47` |
| http | 9 | 0 | 0 | 8 | 1 | 8 | 1 | 0.317 | `7c9da51ceb8258a2aa5228be110147fde4615965a110a91da98e216853ff5156` |
| project_http | 20 | 20 | 0 | 0 | 0 | 0 | 0 | 2.524 | `ed38906f8f7ef8846a460478c26f449596bcdccfa97cb29615422109eb070e56` |
| project_demo | 14 | 14 | 0 | 0 | 0 | 0 | 0 | 1.639 | `5306a53284f9873e6692edc82f10ec8d552935b26423826eaeb466fb4488e68b` |
| integrity | 31 | 31 | 0 | 0 | 0 | 0 | 0 | 2.635 | `ce84c97b760b46f1050d4fa65624a011c475d36e0747a244e4765e7d8871892d` |
| bounds | 23 | 23 | 0 | 0 | 0 | 0 | 0 | 4.348 | `1e2e68d3f85034c4a01129094c78755bd040400839a7d8a018a8388857cfc711` |
| recovery | 5 | 5 | 0 | 0 | 0 | 0 | 0 | 0.369 | `59ef116aa01e2f37ca70b1a87c4c1f7cedb97fa7d1c3aaab81cb93556b4eb815` |
| freshness | 20 | 20 | 0 | 0 | 0 | 0 | 0 | 0.945 | `acbce3b8173c166009f50b6c93c5a04ca4dc87eb33a578f336aa5790f3246eca` |
| adapter | 26 | 24 | 2 | 0 | 0 | 0 | 1 | 4.457 | `44740baa9eb33febe0a7dce01f6b36789ee21f540091514e61c44256b6c60e10` |
| dispatch | 17 | 15 | 1 | 1 | 0 | 0 | 1 | 0.713 | `edfaa8ef3162c63e7b882cd5928d8e3ad7095681e83f2a796fffbd8b7e0852e9` |
| i4 | 10 | 10 | 0 | 0 | 0 | 0 | 0 | 0.606 | `8d5bd68ab5d95d12384f2e0bbaeaea581a14bf5bcb2f6da501af999e168aa14d` |
| scannerA | 19 | 19 | 0 | 0 | 0 | 0 | 0 | 0.839 | `0b8b530187a5ec62274783aa640f1619ae79020e93f30c1e6ce5571c297ecb4d` |
| scannerB | 31 | 31 | 0 | 0 | 0 | 0 | 0 | 1.659 | `e3647fa71bc885b30306985e79cacea435d0c2b22a6e2a30912713bb48a1a062` |
| security | 14 | 14 | 0 | 0 | 0 | 0 | 0 | 0.132 | `9a2be366b01c92f9da431ecd7522d618ee0c76ea4d4669ab4e7b8a2b4b908a37` |
| cle | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0.153 | `3ef89724e4747ee90f5346d7c3e3874f3f2a05e16cf644c68dfce9861b9c56a7` |
| i3 | 13 | 13 | 0 | 0 | 0 | 0 | 0 | 0.718 | `84d47c6ba0b522bd9c07b27b9b295fa654c2d0d8f7f7eb1a0115e62e235a8797` |
| cb | 19 | 19 | 0 | 0 | 0 | 0 | 0 | 0.410 | `34adcd22c0cdde92803f3c4bd1ecff169d29cda5f292a54c88d0a4da0b7e0927` |
| cc | 36 | 36 | 0 | 0 | 0 | 0 | 0 | 1.829 | `b3d3084347c7e159997997616909f7c7307091664bae201259d381bd0c714c20` |
| cq | 20 | 20 | 0 | 0 | 0 | 0 | 0 | 2.728 | `ea8b1aab398baa35b5a71be5fc6ddf92df0d8cfa0661f6482b0fab20372311a7` |
| ch | 26 | 26 | 0 | 0 | 0 | 0 | 0 | 4.210 | `c66264d71a321efd471c1b892ef4172e7b79aae771e64a65d6470818ff91e1c7` |
| memory | 27 | 27 | 0 | 0 | 0 | 0 | 0 | 1.422 | `43a4b630aeb683cd0dd4c10e589b4de61e4329b4f27c1dc23a84e61104df9708` |
| same_process | 82 | 80 | 2 | 0 | 0 | 0 | 1 | 3.438 | `dbef8a116ca6dc3692a9874dbcd5f2c248b957b4dcd5c67da5025bf0b3a8690d` |

Selectors: new_project/stop/pin/import = four respective classes in test_integrated_i5_shell.py; boundary=test_boundary.Boundary; launch=test_launch.Launch; preflight=test_run_demo.Preflight; console=test_pair_console.ConsoleTests; pairing=test_operator_pairing.Pairing; stop=test_stop_admission.StopAdmission; storage=test_storage_paths; export=test_export_guard.ExportGuardTests; policy=test_restricted_policy.RestrictedPolicyTests; http=test_http.HTTPTest; project_http=test_project_read_only_http.ProjectReadOnlyTests; project_demo=test_project_fixture_demo.ProjectFixtureDemoTests; integrity=test_project_metadata_integrity.IntegrityTests; bounds=test_project_metadata_bounds.BoundsTests; recovery=test_security_state_recovery.RecoveryAnchorTests; freshness=StatusFreshnessTests + ProtectedStatusFixtureTests + SerializedAdapterTests in test_stop_status_freshness; adapter=test_project_scope_adapter.Tests; dispatch=test_execution_dispatch.DispatchTests; i4=test_integrated_i4_modes.IntersectionTests; scannerA/B=test_scanner_native_authority.ScannerTests/test_scanner_native_process.ScannerProcessTests; security=test_security_control.SecurityControlTests; cle=test_cle_admission_registry_local.TypedRegistryTests; i3=test_integrated_i3_modes.ModeTests + ReportCoexistenceTests; cb=test_adaptive_budget_snapshot.SnapshotTests; cc=test_durable_continuation_identity.ContinuationTests; cq=test_continuation_partial_qualification.PartialTests; ch=test_continuation_history_projection.HistoryProjectionTests; memory=test_project_memory_scope.ProjectMemoryTests. Same_process exactly ordered I4 Intersection10 -> Scanner A19 -> Scanner B31 -> STOP22. SQLite basenames default studio.sqlite only; storage/policy/dispatch add quota.sqlite/providers.sqlite/memory.sqlite/benchmarks.sqlite; export/http/integrity/i3 add quota.sqlite/providers.sqlite; recovery/freshness add old.sqlite; security exactly control.sqlite/host.sqlite/restored.sqlite/missing.sqlite; cle adds host.sqlite/shadow.sqlite; memory adds memory.sqlite. No broad directory/database opening.

### Actual I4 parent comparative baseline, donor-only preflight and narrow supplements

| Group | Entered | PASS | FAIL | ERROR | SKIP | Guard denials | Exit | seconds | Transcript SHA256 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| base_pairing | 40 | 37 | 3 | 0 | 0 | 0 | 1 | 1.694 | `0391981ecff00c932fdf72a95ade65be97d65115fe44a3673364aae454c0f3c2` |
| base_stop | 22 | 22 | 0 | 0 | 0 | 0 | 0 | 1.164 | `c10d8b1aad5c2a99191bbaaeb0da09f8d5cffa752c6c10778e53a1e9df0b3d8e` |
| base_same_process | 82 | 80 | 2 | 0 | 0 | 0 | 1 | 3.514 | `be8a7b184274535f3b1d27d58b52e7b34f76c6cf5e2b214d8311fd8d8f605ce1` |
| base_adapter | 26 | 24 | 2 | 0 | 0 | 0 | 1 | 4.405 | `b55c4c03ad320331e0c343e70af160833dbf5612027e9cbe6d83894ff2ff560e` |
| base_dispatch | 17 | 15 | 1 | 1 | 0 | 0 | 1 | 0.647 | `4fbdacfac5d0972a4f6a92b06816b5f51fe007e7033ed8287684fe62606bb13c` |
| base_storage | 19 | 16 | 0 | 1 | 2 | 1 | 1 | 0.259 | `6cbe3c9dc2dd6386aa1a1240f5781ef159ce7ca159b25684b634f81c465fc18a` |
| base_policy | 7 | 5 | 0 | 2 | 0 | 2 | 1 | 0.320 | `3dacad205fe40fa732a216a6747dd7b4158047f79cb5a8848b436f488d27a78a` |
| base_dispatch_stop | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0.268 | `5d6f1b12a533a23970dae3942c71d51d7a971555d487364fbdbf5a45284b1e0d` |
| donor_preflight | 9 | 5 | 2 | 2 | 0 | 0 | 1 | 0.087 | `1efc0e65025af7fbf401db4dc6fd0498100c5cb181cbe454ca589729cc0c8abf` |
| pairing18 | 18 | 18 | 0 | 0 | 0 | 0 | 0 | 0.693 | `d0fff2fe9a9a0598ce9c7de26ac755dcc2411cfebcb7194c7a5dad431d87e763` |
| dispatch_stop | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0.331 | `c016a2a2f42e73eb474963a423f0a7b594a2c61ac9e0fdc885b9a5c9b389e0b1` |
| pre-project | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0.661 | `9f2f47283e9b724f813a0e275cf234fe0862fc056a1fd1d13663240bb2a8fc6a` |
| pre-stop | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0.301 | `2dc92016ec2a00a6e1d1995fd4005fae2806c43fb82245c9191f21b51ccbc693` |
| pre-pin | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0.214 | `d517881e1f39b1a66fcdbc91923b59061b419b25aae50f2e684e77bc44d56f04` |
| pre-import | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0.223 | `f1542c8136a8b6a98dcdae85d2bb1782b2d4922fad479df6695bcba350751bb0` |

Baseline 223 entries (I4 parent 214 and exact donor-only kit9), 205 PASS / 10 FAIL / 6 ERROR / 2 SKIP; original Pairing18/18 and Dispatch STOP1/1 narrow candidate supplement 19/19, not additive. Preliminary new Python groups 8/8 only. Baseline 158 exact I4 stage blobs; D-only Preflight uses exact donor tools, no app import or actual launch. Parent raw Pairing3 fail fixed only by exact D donor fixture, not retroactive. No original tests edited outside exact 92cbab8 donor.

**Historical and new raw HOLD:** I4 original raw 733 = 708 PASS / 6 FAIL / 1 ERROR / 18 native NOT_RUN; initial 679 = 547 PASS / 14 FAIL / 100 ERROR / 18 SKIP unchanged; I3 historical 575 = 551 PASS / 5 FAIL / 2 ERROR / 17 SKIP preserved. Independent Azure same-process 82 (80/2FAIL, h02_16 and h02_21 persisted=False) and fresh STOP22/22 preserved and **actually reproduced in both exact I4 and I5** locally with the same ordered synthetic group: 80/82, the identical two STOP methods fail; fresh original STOP22/22, I4+S 60/60 independently pass. This remains ordering-dependent I6 HOLD, not evidence of physical termination or introduced I5 defect. No repair, new schema, retry or swallowed exception.

- Adapter actual I4/I5 raw24/26, same two OK+STORE_ERROR vs OK+CONFLICT race assertions. Prior independent diagnostic BEGIN IMMEDIATE/SQLITE_BUSY before admission remains distinct; serialized adapter 2/2 among freshness20; no timeout/mapping/retry or post-state manufactured.
- Dispatch actual I4/I5 raw15/17, ERROR Result capture identity denied (old test direct execute without capture_result context); FAIL full-suite STOP marker ledger stopped assertion, isolated original both1/1 positive. Historical raw class-order HOLD.
- D Preflight 5 PASS/2 FAIL/2 ERROR on exact donor-only and candidate: native reserve WinDLL unavailable in empty/collision and substitution, check rejects non-Windows before expected RSA_DATA, dry-run returns 1 (Windows-required). Boundary 1 ERROR at reserve/native import before bind/listener or scenario. Launch 0 bodies (WinDLL absent at import); native 7 NOT_RUN Linux. No test weakened or native port stub substituted for these raw results. New focused socketless/import/pin tests are explicitly separate, do not claim those native checks.
- Guard prevented real listener in all eight non-native HTTP original bodies, one Windows exclusive-bind SKIP; this is 8 raw ERROR before socket created, intended real HTTP scenarios NOT_RUN (not product regressions). One storage and two Restricted policy methods require real child Python; audit denies Popen before child/launch, identical I4 parent guard refusals. Storage16/19 (2 Windows SKIP/1 child-blocked), policy5/7 (2 child-blocked). No guard bypass; 11 actual refusal events across primary groups, zero actual prohibited effect. Core I5/I4/P/C/STOP socketless groups no unexpected guard denial.
- Node final: new I5 5/5 PASS SHA256 `da8f0a714bb0b10b3a00a067db60358fcb3dd13381632cb9f6f23fb806e45690`; exact standalone D VM PASS `9d0356af4a6689d412afc38b49bd912a693f879c4603c76e4db8e6b14d4d7bbb`; P VM20/20 `5045b79009ff765eb9ba5804017a09761cef6a38e6b2d78253d2548415645368`; Pairing VM PASS `58650c21e442edf6adce47cbdd86198693e970790368b795bd785640a3b3a0a4`; NZ262 VM PASS `aeba250c50eefe577155db868e4b0a73e1b0d34cc9fca3dcbd8a3e4fa0127159`. All exit0, no true browser. Preliminary Pairing VM literal source-condition failure `ba181791d19a732a630e13bf5249b2775a6e685a31ce49161490e956f160fb12` on prior UI draft resolved by preserving existing token conditions plus independent offline guard; no assertion changes.

## Integrity / decision

171/171 staged Git blob hashes identical pre/post, ordered Git manifest SHA256 `41734af5e2b015f52b7a3db4586796db12291c50cc4aac2fc60ba932e69c96de`. Baseline 158/158 exact unchanged `0aeeb344bdb14f7da152da78392d116ff3e63423115fad414ef746c80130a15a`. Stage+guard+runner+public config 174/174 SHA256 identical pre/post `280c55772df8bd87789a7b534ec894a4aa842f1551e5b7be8fb4b7c99061db5b`; guard `15a6167b62ae815fc5c018b6212991d5ea44b3000e5e21625a99a28efa9a9473`; runner `c3d50af2bac78201b9ba151c17caaab232dd9b3da5cb89d5ac32f50b5da7f5b6`; campaign `44070c85ee2ac93cba95fa7688daba567fe09555d1e8fa4a84ee3faaa51061ab`; baseline runner selectors `1bea8e917ae2c9aa3ec155f2f93e20aa8929c6bf0482c0a14330c207efc3e158`. No source modifications following final tests, only evidence doc. Clone manifests pre/post exact; all reconciliation pins independently hash-object checked before delivery. No new permission, provider/model, learning, physical/native/antirollback claim, I6 final qualification, main, CI, merge, combined launch or launcher re-pin. Exact candidate can be reviewed for separate offline shell and non-demo project fixture only. Retain all raw HOLDs and actual native/platform effects NOT_RUN. Temporary fixtures intended for cleanup after verified GitHub delivery. No I6 execution.
