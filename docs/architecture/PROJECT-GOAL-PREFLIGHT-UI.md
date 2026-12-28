# NZ488 — Pregătirea obiectivului salvat, UI fixture

Candidate peste `75239fb6e2f8cdc107117d1a58a935687b416b47`. Learning OFF · Restricted · Free-only · Decision2 OFF.
**DATA_ONLY**, checklist fix, fără autorizare, buget real UNKNOWN, nu plan Director sau misiune.

## Contract de prezentare
- Marker exact `data-project-goal-preflight-fixture="1"` exclusiv render_index, doar pe pagina fixture deja asociată, cu token curent, P Restricted, read/draft/GoalBinding aprobate independent pe același server, fără D/offline/C (inclusiv orphan)/closing/STOP. Niciun marker implicit și nicio auto-reîncărcare/reasociere. Modulul marker apelează exact o dată bridge._current (verificările independente interne existente), nu current_binding (care recitește draftul), goal._read, preview, export, root, history, DB sau model. Recheck identitate/token/STOP după verificare. Marker non-sensitive, nu conține p/c, revizie, digest, text sau categorie aprobată. Nu certifică faptul că draftul literal mai corespunde aprobării; GET verifică aceasta la cerere.
- Card Graphite/Mint lângă draftul local, separat de context, New Project, conversații și note. Select fără categorie preselectată: Software / Inginerie / Cercetare; buton explicit „Verifică obiectivul”. Vizibil numai pe conversație curentă P cu marker pozitiv și draftul nonblank, curat, citit explicit prin „Încarcă draft”, revizia exactă și fără busy/conflict/uncertainty. După save/discard/reconcile este necesară o nouă încărcare manuală, nu presupunem aprobarea noului draft. Nu transmitem obiectiv, digest sau revizie și nu inferăm categoria din text.
- Un singur GET `/api/projects/{p}/conversations/{c}/goal-preflight/{software|engineering|research}`, exact IDs locale validate, token capturat, cache no-store, redirect error, timelimit 10s; fără query, body, POST, polling, api() generic, fallback sau retry automat. Selectarea categoriei singură nu solicită nimic. Backend unic arbitru al aprobării, scope/revizie/digest/STOP. Refuz/timeout/malformed => HOLD neutru, fără valori, fără lock pe răspuns învechit.
- Strict media `application/json; charset=utf-8`, Content-Length canonic 1..4096, stream <=4096 bytes cu fatal UTF-8 și exact length. NZ487 serializează JSON ASCII compact în ordinea fixă GoalPreview. Comparăm integral bytes decodați cu JSON.stringify al șablonului local exact (994/1104/1061 bytes; whitelist de valori identice cu NZ486); ordine alternativă, duplicate inclusiv escaped alias, whitespace suplimentar, câmpuri extra/missing, tipuri greșite sau text diferit sunt refuzate. Nu parsează/afișează raw server; numai valori constante validate, prin textContent. Checklist, tipuri livrabile/dovezi/prerechizite neconfirmate/capabilități, DATA_ONLY, UNKNOWN și fără autoritate. Prerechizitele sunt tipuri, nu constatări semantice.
- Rezultat și cerere eliminate/abort pe categorie, editare/încărcare/salvare draft, schimbare scoped history/revision/project/session/gen, busy/uncertainty, STOP, lock, pagehide/visibility, marker/DOM/Legacy/exit. Verificări înainte/după fetch și fiecare chunk, exact nodurile și obiectul draft încărcat capturate, MutationObserver în browser pentru schimbarea markerului/DOM. Nicio cerere reactivată dacă revine view-ul. STOP nu așteaptă preview. Celelalte controale păstrează starea și mecanismele proprii; cardul advisory nu devine writer/mutation HOLD. C budget eligibility exclude chiar atribut goal orphan; D rămâne separat.

## Dovezi actuale
Dot Cloud Linux UID1000, Node24.24.0 cu permission mode (read exact test/HTML/JS, fără rețea/proces real), separate VM processes, actual HTML-derived DOM și JS, mock fetch numai. Marker socketless real Handler + actual NZ486 protected BoundedFixture, Python3.12.16 SQLite3.55.0, env-i, umask0077, -I -S -B, timeout55s, audit înainte import test/produs (stdlib ctypes/wintypes/sqlite3/fcntl preloaded); H02 servicii fără legătură stub existente, no native/kernel qualification.
- Prima VM 7/8: test08 absent get isConnected în harness copiat din NZ477 (controlul real registration verifică isConnected); definit getter ca în harness original NZ484 numai în noul test. Fără modificare produs pentru această eroare. Raw SHA256 `7e5e7a5b23efc300c8b1bb8035b8b5462aad8223748d2ee7593afabe6602b663`. Transcriptul de mai jos redactează doar prefixul directorului temporar.
- Final VM 8/8 PASS RC0, SHA256 `ee4704524a2f4d90b90c48d0a80f46ffad42796a1b2086c9d7e51ec6ce671008`: marker absent/D/C/pair, nicio cerere automată sau generică, toate trei templates exacte, malformed/oversize/HOLD, dirty/busy/unloaded/uncertain, explicit reload after save, category switch, stale selection/edit/session/STOP/DOM/hide, timeout și păstrarea panelurilor.
- Marker actual 3/3 PASS RC0, `94221e401e9b932bd4a2e1b19d07dd3abf2bf49a117d842c844387cae0ce9159`, zero audit denials. Bridge _current once; spies zero selected/preview/root/history/DB/writer/export; exact snapshot parity; absent/foreign/invalid/offline/C/STOP/closing/token și owner drift.
- NZ487 HTTP original separat 8/8 PASS RC0, `6cd6582cef9190c37e40d368061c7940dc7dbc64975820636f048a0cbd3c0412`, zero audit denials. 994/1104/1061 bytes observed match exact UI templates.
- Original VM separate: P20/20, create7/7, append7/7, draft7/7, context7/7, registration7/7, C initial7/7, continuation7/7, I5 revised5/5, CSV7/7, D standalone PASS. Toate RC0, original sources unchanged. Node --check PASS.
- 50 source blobs staged exact; only 4 modified allowed paths and 4 additions. Raw actual receipts below with digest; no independent Azure run by this worker. No actual browser/native/display, live root, model/provider/credentials/payment, mission/activation/repin/B467/I6 replay/main/CI/merge. I6 UNKNOWN/HOLD.

## Raw receipts

### ui1.log · RC 1
SHA256 original `7e5e7a5b23efc300c8b1bb8035b8b5462aad8223748d2ee7593afabe6602b663`

```text
✔ NZ488-01 independent marker / pair / D / C / no automatic or generic request (823.868289ms)
✔ NZ488-02 all three exact typed fixed templates; one explicit bounded GET and literal output (296.786811ms)
✔ NZ488-03 exact shape/type/cardinality, bounded UTF8 and generic neutral HOLD (571.747433ms)
✔ NZ488-04 unloaded/blank/dirty/busy/uncertain and deliberate fresh explicit load after save (425.826182ms)
✔ NZ488-05 stale category switch / newer result / abort single flight (235.275059ms)
✔ NZ488-06 selection/history/draft edit and reload invalidate without replay (463.869581ms)
✔ NZ488-07 STOP/pagehide/lock and marker/DOM removal discard stale results (1464.981158ms)
✖ NZ488-08 timeout no retry; preserve draft/context/registration panels and normal project STOP (232.813409ms)
ℹ tests 8
ℹ suites 0
ℹ pass 7
ℹ fail 1
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 4526.73647

✖ failing tests:

test at tests/test_project_goal_preflight_ui.cjs:304:1
✖ NZ488-08 timeout no retry; preserve draft/context/registration panels and normal project STOP (232.813409ms)
  AssertionError [ERR_ASSERTION]: The expression evaluated to a falsy value:
  
    assert(f.visible('project-register-open'))
  
      at TestContext.<anonymous> (<fixture-source>/tests/test_project_goal_preflight_ui.cjs:306:46)
      at async Test.run (node:internal/test_runner/test:1439:7)
      at async Test.processPendingSubtests (node:internal/test_runner/test:1004:7) {
    generatedMessage: true,
    code: 'ERR_ASSERTION',
    actual: false,
    expected: true,
    operator: '==',
    diff: 'simple'
  }
```

### test_project_goal_preflight_ui.cjs.log · RC 0
SHA256 original `ee4704524a2f4d90b90c48d0a80f46ffad42796a1b2086c9d7e51ec6ce671008`

```text
✔ NZ488-01 independent marker / pair / D / C / no automatic or generic request (1726.370431ms)
✔ NZ488-02 all three exact typed fixed templates; one explicit bounded GET and literal output (638.423601ms)
✔ NZ488-03 exact shape/type/cardinality, bounded UTF8 and generic neutral HOLD (1046.208861ms)
✔ NZ488-04 unloaded/blank/dirty/busy/uncertain and deliberate fresh explicit load after save (769.103222ms)
✔ NZ488-05 stale category switch / newer result / abort single flight (411.464084ms)
✔ NZ488-06 selection/history/draft edit and reload invalidate without replay (724.839894ms)
✔ NZ488-07 STOP/pagehide/lock and marker/DOM removal discard stale results (1858.096601ms)
✔ NZ488-08 timeout no retry; preserve draft/context/registration panels and normal project STOP (328.763721ms)
ℹ tests 8
ℹ suites 0
ℹ pass 8
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 7516.926706
```

### marker1.log · RC 0
SHA256 original `94221e401e9b932bd4a2e1b19d07dd3abf2bf49a117d842c844387cae0ce9159`

```text
test_01_marker_only_current_paired_without_content (test_project_goal_preflight_marker.MarkerTests.test_01_marker_only_current_paired_without_content) ... MARKER positive current bridge once; selected/body/DB/export reads zero
ok
test_02_absent_unpaired_mismatched_c_offline_stop (test_project_goal_preflight_marker.MarkerTests.test_02_absent_unpaired_mismatched_c_offline_stop) ... ok
test_03_owner_generation_pair_stop_drift (test_project_goal_preflight_marker.MarkerTests.test_03_owner_generation_pair_stop_drift) ... ok

----------------------------------------------------------------------
Ran 3 tests in 0.358s

OK
AUDIT_DENIALS 0
```

### old-http.log · RC 0
SHA256 original `6cd6582cef9190c37e40d368061c7940dc7dbc64975820636f048a0cbd3c0412`

```text
test_01_three_categories_exact_one_preview_three_selected_reads (test_project_goal_preflight_http.GoalHTTPTests.test_01_three_categories_exact_one_preview_three_selected_reads) ... SOFTWARE HTTP 200 bytes 994 preview_calls 1 selected_reads 3 parity True
ENGINEERING HTTP 200 bytes 1104 preview_calls 1 selected_reads 3 parity True
RESEARCH HTTP 200 bytes 1061 preview_calls 1 selected_reads 3 parity True
ok
test_02_wrong_scope_category_before_owner_content (test_project_goal_preflight_http.GoalHTTPTests.test_02_wrong_scope_category_before_owner_content) ... ok
test_03_canonical_framing_token_origin (test_project_goal_preflight_http.GoalHTTPTests.test_03_canonical_framing_token_origin) ... ok
test_04_default_mode_orphan_c_stop_closing (test_project_goal_preflight_http.GoalHTTPTests.test_04_default_mode_orphan_c_stop_closing) ... ok
test_05_stale_digest_revision_pin_owner (test_project_goal_preflight_http.GoalHTTPTests.test_05_stale_digest_revision_pin_owner) ... ok
test_06_malformed_projection_never_exports_positive (test_project_goal_preflight_http.GoalHTTPTests.test_06_malformed_projection_never_exports_positive) ... ok
test_07_export_denial_and_actual_saved_revision_change (test_project_goal_preflight_http.GoalHTTPTests.test_07_export_denial_and_actual_saved_revision_change) ... ok
test_08_late_owner_token_binding_stop_and_final_read_failure (test_project_goal_preflight_http.GoalHTTPTests.test_08_late_owner_token_binding_stop_and_final_read_failure) ... ok

----------------------------------------------------------------------
Ran 8 tests in 1.064s

OK
AUDIT_DENIALS 0
```

### test_adaptive_budget_preview_ui.cjs.log · RC 0
SHA256 original `06e738c29a61ae2e150e831c010f7c84dab5f163dc4c700a0ab7a15d9a4aa97c`

```text
✔ NZ463-01 marker, pairing, STOP confirmation, P exclusion and exact rendered selection (391.452631ms)
✔ NZ463-02 explicit single GET, all 15 residual fields, no poll or authority (153.126238ms)
✔ NZ463-03 partial HOLD distinct, zero residual is zero, null is unknown, proof HOLD clears (258.38028ms)
✔ NZ463-04 reject malformed, decoded duplicate, extra data, caps, mismatched status and invalid UTF8 (749.010353ms)
✔ NZ463-05 stale success and stale token 403 cannot leak or lock new mission, current token invalid locks (497.603836ms)
✔ NZ463-06 timeout, STOP unavailable, hide, new, Legacy/project and pagehide clear and abort (1168.484904ms)
✔ NZ463-07 actual D DOM removal and lock/pagehide: no stale 403, no unexpected request (224.275046ms)
ℹ tests 7
ℹ suites 0
ℹ pass 7
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 3447.42637
```

### test_initial_director_budget_ui.cjs.log · RC 0
SHA256 original `01d08f7f688ffa4ae8a734f9c317665b2f5a20540162891aee3b6527082deb09`

```text
✔ NZ475-01 fixed initial card only paired current running zero history and no automatic request (1210.910588ms)
✔ NZ475-02 exact one explicit GET and literal aggregate, dynamic bounded estimate and all 15 counts (326.703681ms)
✔ NZ475-03 initial and continuation cross-shape, bounded parser and malformed output never render values (898.372195ms)
✔ NZ475-04 both late and declared generic 503 neutral, no lock except exact current 403 (552.682491ms)
✔ NZ475-05 changed/missing marker or kind permanently invalidates page and aborts stale wire (445.722142ms)
✔ NZ475-06 stale selection and body cannot render or lock a new mission (134.550249ms)
✔ NZ475-07 STOP, timeout, project, lock, pagehide and actual D DOM removal never replay (1477.398256ms)
ℹ tests 7
ℹ suites 0
ℹ pass 7
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 5060.266849
```

### test_integrated_i5_ui.cjs.log · RC 0
SHA256 original `3eab205792cd194bd72da5c7eeb887152b9a18046f1094de854c43a26b95a0f1`

```text
✔ I506 actual removed DOM after successful offline pairing, only allowable requests and legacy/project entries inert (259.677871ms)
✔ I507 fixed ISA preview and actual global STOP header remain usable after main replacement (179.798067ms)
✔ I508 403 lock, pagehide and persisted pageshow after real deletion, no replay or dereference (226.827047ms)
✔ I509 pending P body abort before offline removal; stale 403 cannot lock or publish and legacy timer cannot dereference (486.028893ms)
✔ I510 lost STOP/status and locked offline page never restore project or legacy shell (226.697878ms)
ℹ tests 5
ℹ suites 0
ℹ pass 5
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 1386.133336
```

### test_offline_isa_export.cjs.log · RC 0
SHA256 original `3e14a83713edccca1edc58215fc24900efd6b735221153d0b5765c77e3fc43f7`

```text
✔ NZ466-01 real HTML D calculation then explicit one-shot CSV with exact bytes and cleanup (248.770073ms)
✔ NZ466-02 ordinary, P, C and unpaired D: no exposed control or requests (592.736614ms)
✔ NZ466-03 failed calculation, unavailable authority and disabled or pending STOP deny (790.101707ms)
✔ NZ466-04 bounded exact positive status only; malformed, unknown, STOP, transport refusal (1212.207277ms)
✔ NZ466-05 current 403 locks, stale 403 after pagehide/replaced view must not lock or download (849.271615ms)
✔ NZ466-06 awaited STOP, deadline, detached body stream, and URL lifecycle on pagehide (445.522378ms)
✔ NZ466-07 unsupported local Blob or failed click: no fallback, link and URL cleanup (219.349905ms)
ℹ tests 7
ℹ suites 0
ℹ pass 7
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 4375.42301
```

### test_project_append_note_ui.cjs.log · RC 0
SHA256 original `a14cb8bf1a9475d8976199680d9d11454f3ef84be200add726148aa77c1e8601`

```text
✔ NZ461-01 independent marker, validated selection, cap, offline and STOP unknown (2342.614494ms)
✔ NZ461-02 exact bounded note + single 201 readback, no optimistic or HTML rendering (510.586756ms)
✔ NZ461-03 shared busy and uncertainty cross create/append in both directions (696.012449ms)
✔ NZ461-04 stale CAS definite conflict needs fresh exact GET before next intentional note (387.932073ms)
✔ NZ461-05 lost/malformed/ambiguous 201 or readback HOLD, manual exact GET never enables (2576.415676ms)
✔ NZ461-06 conversation/project stale 403 and current token invalid / pagehide never leak (878.315296ms)
✔ NZ461-07 STOP during pending readback and actual D DOM removal never restores note (318.749269ms)
ℹ tests 7
ℹ suites 0
ℹ pass 7
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 7729.978382
```

### test_project_context_preview_ui.cjs.log · RC 0
SHA256 original `cc7b68ecb863a46c613d911e5bb49f91b8fe0588ba8148698cb73024971a07cd`

```text
✔ NZ477-01 independent marker, selected project root history, no default/D/C/auto or generic call (1818.76962ms)
✔ NZ477-02 literal summary, one explicit GET, dynamic aggregate and no raw data (453.015656ms)
✔ NZ477-03 strict bounded duplicate-key grammar, skill allowlist, sum and types (861.045117ms)
✔ NZ477-04 neutral HOLD, fixed late transport error, 400/403/404 and no values on bad wire (669.066436ms)
✔ NZ477-05 stale selection, detached DOM and marker loss cannot render or lock later view (1740.843075ms)
✔ NZ477-06 mutations and dirty draft invalidate context without blocking existing operations (408.967083ms)
✔ NZ477-07 STOP known/unknown, timeout, Legacy and real modeled D removal abort no replay (1310.927696ms)
ℹ tests 7
ℹ suites 0
ℹ pass 7
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 7270.591553
```

### test_project_create_conversation_ui.cjs.log · RC 0
SHA256 original `4746204c48ae607020b1b126f7cedaf980b25185b6d7e346cfd439d970dcb24c`

```text
✔ NZ459-01 default/read-only/forged-later and offline no action; cap/STOP unknown deny (1003.76427ms)
✔ NZ459-02 valid literal name, one exact scoped POST even on duplicate submit (411.52655ms)
✔ NZ459-03 exact known rejection, HOLD vs token invalid, malformed duplicate 201 uncertain (918.546952ms)
✔ NZ459-04 lost response, manual exact GET reconciliation only, failure remains HOLD (389.262526ms)
✔ NZ459-05 stale A to B cannot publish name or lock for late 403; only original manual GET (471.389952ms)
✔ NZ459-06 current token invalid locks; pagehide pending abort and persisted pageshow never replay (731.388071ms)
✔ NZ459-07 STOP while pending and D actual DOM removal preserve header and no write replay (389.886766ms)
ℹ tests 7
ℹ suites 0
ℹ pass 7
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 4324.388446
```

### test_project_fixture_draft_ui.cjs.log · RC 0
SHA256 original `5f308b5ebc39e57d0cb12d63683e276792298fb9225433ad481a607fde7695a1`

```text
✔ NZ471-01 independent marker, explicit read only, literal text and generic API deny (1188.421297ms)
✔ NZ471-02 dirty blocks reload/switch/legacy/create/append; cancel local only; explicit save + reopen/discard (789.168988ms)
✔ NZ471-03 strict bounded JSON, framing, duplicate keys, unsafe revision, foreign scope and text (840.563669ms)
✔ NZ471-04 one busy request; no optimistic revision; receipt then two exact GETs, lost/malformed remains HOLD (496.962362ms)
✔ NZ471-05 switch during read or mutation; stale 403 never locks different selection; original target only (676.88582ms)
✔ NZ471-06 definite conflict needs manual read; append clears saved draft; STOP/lock clear dirty without prompt (613.175858ms)
✔ NZ471-07 pagehide/DOM removal during mutation and timeout preserve warning, no stale data (1185.586216ms)
ℹ tests 7
ℹ suites 0
ℹ pass 7
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 5799.049603
```

### test_project_read_only_ui.cjs.log · RC 0
SHA256 original `aebafbd4f2c2495af2ccbad5b72b0b2bc0c3e4643a1c0754d654941d7d3c96c6`

```text
✔ 01 locked initial shell, ordinary backend OFF HOLD does not fake data or invalidate valid pairing (146.366621ms)
✔ 02 exact four GETs through auth, names/status and hostile-looking text remain literal DOM data (38.808575ms)
✔ 03 manual refresh, empty project inventory, empty conversations and empty history distinctly (44.243685ms)
✔ 04 inventory exact schemas, invalid IDs, duplicates, unknown statuses and bounds fail closed (223.747721ms)
✔ 05 project identity and root denial before conversation query, no fallback on unknown ID (142.415592ms)
✔ 06 exact conversation ownership/inventory before selected read (121.401069ms)
✔ 07 invalid selected conversation or any message rejects entire response and clears previous data (391.684058ms)
✔ 08 project switch aborts previous generation, late detail response cannot publish or issue next GET (19.619531ms)
✔ 09 project switch clears history immediately and discards late conversation-list response (58.339986ms)
✔ 10 conversation switch during late body decode: stale 403 cannot lock newer selection (52.83405ms)
✔ 11 wrong associated conversation and detached stale navigation never send a foreign GET (26.883399ms)
✔ 12 real current 403 token invalid locks, aborts, clears and denies future navigation (43.829406ms)
✔ 13 pagehide/page restore and explicit Legacy exit discard outstanding project data (39.245169ms)
✔ 14 in-flight legacy/autonomous polls cannot re-show detail, no new polling calls in project view (38.818112ms)
✔ 15 project view blocks legacy routes, arbitrary project aliases, POST and exports before fetch (24.42548ms)
✔ 16 actual global STOP handler remains reachable with project view, no repeat or real dispatch (11.158012ms)
✔ 17 exact response byte boundary, overlimit and malformed body sanitized HOLD (35.085656ms)
✔ 18 STOP observation timeout remains uncertain, late positive read cannot normalize it (8.85725ms)
✔ 19 lost STOP acknowledgement never retries POST and retains bounded observation (13.536596ms)
✔ 20 STOP observation is bounded to ten negative reads without a new POST (13.57541ms)
ℹ tests 20
ℹ suites 0
ℹ pass 20
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 1510.804352
```

### test_project_registration_ui.cjs.log · RC 0
SHA256 original `9414790f633211ea8df4c57704f98b1cc7bf7cc13d1dae16710a5dc05ec8108d`

```text
✔ NZ484-01 explicit marker, one GET, no preselection, exact POST/readback empty project (1416.287505ms)
✔ NZ484-02 default/legacy/offline/mixed and generic api denied; cancel, empty inventory (1410.97256ms)
✔ NZ484-03 strict slot shape, duplicate keys, utf8/size and no write (2083.787065ms)
✔ NZ484-04 shared busy, draft dirty, no overwrite or double request (538.93609ms)
✔ NZ484-05 malformed receipt or readback, manual GET only retains HOLD (1868.038454ms)
✔ NZ484-06 late response on switch, lock, detached nodes and marker change never renders or retries (1286.917173ms)
✔ NZ484-07 STOP and deadline independent, no automatic retry (550.468179ms)
ℹ tests 7
ℹ suites 0
ℹ pass 7
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 9167.423367
```

### test_ui.js.log · RC 0
SHA256 original `9f1037f83c77217c4131a2b24efaf50468eb53fda1c09fef8f60fdae4e8695cd`

```text
Offline UI fixture PASS
```
