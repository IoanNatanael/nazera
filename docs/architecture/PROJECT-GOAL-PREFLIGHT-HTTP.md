# NZ487 — Preflight al obiectivului de proiect, prin HTTP

Candidate fixture-only peste `0cbc1285e5c8b64fbaf2f71ff9637f096476b97e`.
Learning OFF · Restricted · Free-only · Decision2 OFF.
**DATA_ONLY**, nu decizie Director, plan aprobat, buget real sau admitere misiune.

## Contract
- Un singur GET canonic bodyless: `/api/projects/{p}/conversations/{c}/goal-preflight/{software|engineering|research}`. p/c exact 32 hex lowercase, categorie exact lowercase; fără query, POST, text, digest, revizie, root/path sau configurare din browser. Host/Origin/Sec-Fetch-Site/Token existente, fără duplicate de framing, TE/CE/Expect/Content-Type; Content-Length absent sau literal 0; close connection.
- Fixture P mode2 numai: proprietarul independent trebuie să fi creat deja exact `GoalBinding` prin contractul NZ486 și să îl injecteze explicit pe același server, `_project_goal_preflight_fixture`. Nicio construcție/reemitere din HTTP, fallback, binding implicit, UI marker sau grant. Read/draft bindings, owner/approval/selection/generation/lease/pin/verifier/exclusions și STOP comun trebuie să rămână cele aprobate. Offline D, nonrestricted, closing, token invalid, STOP, orice atribut C (inclusiv orphan None) => deny/HOLD.
- Înaintea owner observation/root/draft, se compară p/c/categorie cu selecția independent aprobată. Scope/categorie necorespunzătoare: 404 fix; binding absent/nepotrivit: 403 sau HOLD. Dacă selecția emisă de owner nu are de fapt composite ownership, NZ486 _selected refuză înainte de root/draft.
- Apelează exact o dată `project_goal_preflight.preview(binding, selection, mode="P")` (două selected reads reale, fără history). Modulul NZ486 nemodificat, blob `0aab94a895bb99445ddcc8b3b69c4fd5b6f31c7d`. Verifică tip exact GoalPreview și tip/valoare exactă a fiecărui câmp/element tuple față de șablonul canonic fix existent. Serializează numai șablonul validat, JSON ASCII <=4096 bytes; status, category, checklist, tipuri de livrabile/dovezi/prerechizite, concepte capabilități, authority false, actual_budget UNKNOWN, semantic_assessment NOT_PERFORMED, prerequisite_status UNCONFIRMED_TYPES_ONLY. Niciodată obiectiv, digest, IDs, nume, istoric, root, ruta/modelul sau cotă reală. Nu interpretează sau execută obiectivul.
- Before respond: recheck current owner/binding și pairing/STOP. Reutilizează exact un `Handler.respond` și export guard existent; 200-only draft_fence după export apelează original goal._read exact o dată, cu referințe capturate și goal._current înainte/după. Revizie/digest actuale și reader exit pozitiv obligatoriu; **trei** selected reads per succes (două preview + unul fence). Nicio a doua proiecție, tranzacție writer sau replay. Dacă draftul salvat se schimbă în timpul exportului ori token/owner/pin/binding/STOP/readback devine neconfirmat: 503 `{"error":"HOLD_DENIED"}`, fără câmpuri parțiale. Export refuzat rămâne 403 existent; nu rulează fence de 200. Wire failure închide fără al doilea răspuns. Fence point-in-time, nu dovadă de atomicitate viitoare sau identitate OS.
- Exclusivitate C/P: toate cele trei liste app.py (render_index, GET C admission, current C fence) includ noul atribut P chiar orphan. Nu se modifică celelalte rute, Store, engine, response helper sau marker existent. Nicio nouă autorizare/provisioning și niciun UI.

## Verificare actuală
Dot Cloud Linux, UID1000, CPython 3.12.16 / SQLite 3.55.0; env-i, UMask0077, -I -S -B, timeout 55s. Socketless Handler real cu BoundedFixture protejat și NZ486 independent Owner; serviciile app fără legătură și export guard sunt stuburile H02 existente. Audit înaintea importurilor test/produs (stdlib ctypes/wintypes/sqlite3/fcntl preloaded), exact source/disposable fixture IO, deny actual socket/network/process/native dynamic/credential/model imports. Python audit nu este izolare kernel/native.
- Prima execuție 8/8 PASS RC0, SHA256 raw `4026c125ee80eda49b2694571f1588421a13398b13aacdf7f0b8db9b3d1bd476`.
- Supplemental final, adaugă numai assertions în noul test pentru binding lipsă & orphan C admission/render_index pe HTML real fără import C: 8/8 PASS RC0, SHA256 raw `163504bdaf46e8a443cd1efe0295746961d84644ac4c23dc24608b91c6477833`.
- Originalul NZ486 separat, neschimbat, 7/7 PASS RC0, SHA256 raw `96d8bf1c1ac6840517779c3e7a9bed30a8bf864c5c7ecf972dca1888b6f5a965`.
- Toate trei: 0 FAIL/ERROR/SKIP, 0 audit denials. Positive exact HTTP/private headers, export guard once, preview once, selected reads 3, zero writer/anchor writes/history/global mission create/credential/model imports; DB+rows+ledger+metadata+anchor parity. Oracles suplimentare: foreign p/c/categorie înainte owner/root/content, wrong approved composite before root, framing/auth/canonical/POST, mode/default/C orphan/closing/STOP; stale actual revision/digest, pin tamper never repaired, owner drift; malformed/oversize/wrong fixed type; export denial, actual independent host CAS schimbă draftul în timpul exportului (numai writer explicit al testului; ledger unchanged, metadata/anchor changed), readback pierdut/owner/token/binding/C drift, STOP după al treilea read.
```
SOFTWARE HTTP 200 bytes 994 preview_calls 1 selected_reads 3 parity True
ENGINEERING HTTP 200 bytes 1104 preview_calls 1 selected_reads 3 parity True
RESEARCH HTTP 200 bytes 1061 preview_calls 1 selected_reads 3 parity True
Ran 8 tests in 1.194s
OK
AUDIT_DENIALS 0
```
Fixture-only. Real network/listener/native/browser, real roots, model/provider/credentials/payment, mission creation, integration/activation/repin, B467, I6 replay, main/CI/merge NOT_RUN. Nu certifică bugetul, adecvarea semantică a obiectivului sau vreo autoritate operativă. I6 UNKNOWN/HOLD rămâne neschimbat.

## Raw receipts (verbatim UTF-8, LF, final newline included in SHA256)

### Initial HTTP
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
Ran 8 tests in 1.122s

OK
AUDIT_DENIALS 0
```

### Supplemental HTTP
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
Ran 8 tests in 1.194s

OK
AUDIT_DENIALS 0
```

### Original detached
```text
test_01_software (test_project_goal_preflight.GoalTests.test_01_software) ... SOFTWARE revision 4 selected_reads 2 preview_bytes 1033 DATA_ONLY budget UNKNOWN anchor/DB parity True
ok
test_02_engineering (test_project_goal_preflight.GoalTests.test_02_engineering) ... ENGINEERING revision 4 selected_reads 2 preview_bytes 1145 DATA_ONLY budget UNKNOWN anchor/DB parity True
ok
test_03_research (test_project_goal_preflight.GoalTests.test_03_research) ... RESEARCH revision 4 selected_reads 2 preview_bytes 1100 DATA_ONLY budget UNKNOWN anchor/DB parity True
ok
test_04_approval_foreign_scope_before_root_content (test_project_goal_preflight.GoalTests.test_04_approval_foreign_scope_before_root_content) ... ok
test_05_stale_digest_blank_size (test_project_goal_preflight.GoalTests.test_05_stale_digest_blank_size) ... SOFTWARE revision 9 selected_reads 2 preview_bytes 1033 DATA_ONLY budget UNKNOWN anchor/DB parity True
ok
test_06_hostile_literal_stays_data (test_project_goal_preflight.GoalTests.test_06_hostile_literal_stays_data) ... SOFTWARE revision 4 selected_reads 2 preview_bytes 1033 DATA_ONLY budget UNKNOWN anchor/DB parity True
SOFTWARE revision 5 selected_reads 2 preview_bytes 1033 DATA_ONLY budget UNKNOWN anchor/DB parity True
ok
test_07_final_readback_owner_drift_and_actual_stop (test_project_goal_preflight.GoalTests.test_07_final_readback_owner_drift_and_actual_stop) ... ok

----------------------------------------------------------------------
Ran 7 tests in 0.913s

OK
AUDIT_DENIALS 0
```
