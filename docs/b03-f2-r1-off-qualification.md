# B03-F2-R1 — Calificare defensivă OFF Boundary (`OFF-R01`–`OFF-R03`)

> Reconciliere documentară finală (8 decembrie 2026): lista `violations` din `test_OFF_R02_import_boundary` la `bf76812181b5f6520b9c048dba3d76a63da2926e` conține 20 de tuple, nu 19 cum indica textul R1. Numărătoarea este corectată mai jos; rezultatul metodei rămâne PASS, fără test nou și fără schimbare de cod. CI R2 [48146310528](https://github.com/IoanNatanael/nazera/actions/runs/48146310528) a trecut 5/5; eșecul R1 48144431848 este conservat integral în secțiunea 4. Project Control acceptă B03 OFF și B04 limitat, nu EIG integral sau activarea Learning.

* **Repository:** `IoanNatanael/nazera`
* **Baseline de cod obligatoriu (candidat):** `6c9c81c391f5b55925d522367bce857d8c38e546` (Draft PR #26)
* **Baseline Restricted:** `c62dafaa14fb514b3ef43d9aad397da3e9321bc6`
* **Reguli aplicate:** Modificări exclusiv în teste (`tests/test_learning_off_boundary.py`) și documentația probatorie aferentă; `learning_core/`, modulele produsului, Docker, Q2/Q3, furnizorii externi și Learning experimental nu au fost modificate sau activate. Nu s-au repetat `HT01–18`, B01, B02 sau EXT-03.

## 1. Delta exactă

| Fișier | Tip modificare | Scop |
|---|---|---|
| `tests/test_learning_off_boundary.py` | Modificat | Adaugă `_scan_off_import_boundary`, `EXPERIMENTAL_CLE_MODULES`, `DETACHED_HOST_MODULES`, `INERT_PRODUCT_HOOKS` și testele `test_OFF_R01_http_boundary`, `test_OFF_R02_import_boundary`, `test_OFF_R03_restricted_and_off`, păstrând integral cele 6 teste existente. |
| `docs/b03-f2-r1-off-qualification.md` | Adăugat | Documentația probatorie a execuției și rezultatelor `OFF-R01`–`OFF-R03`. |

## 2. Rezultate executate (`tests/test_learning_off_boundary.py`)

Comandă executată (profil temporar izolat, fără credențiale reale, fără inferență):

```powershell
py -3 -B -X utf8 -m unittest tests/test_learning_off_boundary.py -v
```

| Test | Rezultat | Controale pozitive și negative acoperite |
|---|---|---|
| `test_OFF_R01_http_boundary` | **PASS** | Server real `app.LocalServer` + `app.Handler` + `http.client.HTTPConnection` pe `/api/learning/status`. Pozitiv: `200` cu `X-Studio-Token`, headere `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, payload `OFF`, absență `learning/` și `studio.sqlite`. Negative: `403` fără token și cu token greșit; `400` pe `//api/learning/status`, query `?extra=1`, `POST`, `Origin` străin, `Sec-Fetch-Site: cross-site`; `403` cu blocarea secretului sintetic `synthetic-off-r01-secret` înregistrat real prin `export_guard.register_secret` și filtrat real de `Handler.respond` + `export_guard.permitted`. |
| `test_OFF_R02_import_boundary` | **PASS** | Scanare AST completă pe `*.py` pentru toate cele 11 module CLE/Learning (`learning_core`, `learning_evidence_adapter`, `learning_host`, `learning_admission_port`, `learning_authority_port`, `cle_admission_registry`, `cle_shadow_profile`, `cle_active_manifest`, `cle_active_profile`, `cle_exact_host`, `cle_budget`). Pozitiv: diferențiază hook-urile inerte aprobate (`app.Handler.do_GET` → `learning_host.status`, `autonomous_engine.finish_action.op` → `cle_budget.record_action`, `security_control.SecurityControl.{reserve,dispatch,check_running,revoke_mission,emergency_stop,recover}` → funcțiile pasive `cle_budget`, `security_state.snapshot` → `TABLES`, `cle_budget.check_operation` → `cle_active_profile.require_active_harness`). Negative: 20 de cazuri sintetice de încălcare (importuri interzise în module de produs, `importlib.import_module`, apeluri activatoare ca `learning_host.observe`/`shadow` sau `cle_budget.activate`/`operation`, import eager în `learning_host.py`/`cle_budget.py`). |
| `test_OFF_R03_restricted_and_off` | **PASS** | Subproces izolat cu `NAZERA_SESSION_POLICY=restricted`, `RSA_DATA` și `LOCALAPPDATA` temporare, capcane pe `LearningStore`, `ExperienceReader`, `LearningEngine`, `learning_core.budget`, `cle_budget.{activate,operation,reserve}` și `ae.tools.invoke`. Pozitiv: misiune demo clasică (`engine.create` + `engine.start` → `done`, 4 sarcini, 4 execuții `calculate` finalizate) și misiune demo autonomă (`ae.create` + `ae.claim` + `ae.run_loop` → `completed_unreviewed`, >=2 execuții finalizate). Negative: `simulate` refuzat pe traseul clasic (`authority.request`, `engineering_execution.run`) și autonom (`ae.create(..., engineering=True)`, `ae.validate` cu `simulate`). Verificări pe `studio.sqlite` via `security_state.connect`: `cle_budget.installed(db) is False`, zero tabele `cle_*`, zero `learning/`, `execution_activity` eliberat, `executions` pentru `simulate` = 0, digest `security_state.snapshot(db)` identic cu algoritmul baseline `c62dafaa` și cu `.nazera-security-state.json`. |
| Cele 6 teste anterioare din `test_learning_off_boundary.py` | **6/6 PASS** | Pini Contract 1.0 (`v0.12.4`), pini `learning_core/*`, default `Mode.OFF`, non-deschidere DB preexistent, zero efecte Learning pe `ae.run_loop`, gardă AST anterioară. |

**Total observat în această execuție:** **9/9 PASS** (`test_learning_off_boundary.py`), zero eșecuri, zero skip-uri; `ci_check.py --docs-only`: **PASS**.

## 3. Verdict privind izolarea OFF

**PASS pentru izolarea `OFF` pe candidatul `6c9c81c391f5b55925d522367bce857d8c38e546`.** Regresiile defensive `OFF-R01`, `OFF-R02` și `OFF-R03` confirmă în execuție reală (fără mock-uri pe controalele demonstrate) că ruta `/api/learning/status` aplică autentificarea, validarea rutei și `export_guard`, că nicio cale de produs nu poate importa sau activa module CLE dincolo de hook-urile inerte auditate și că profilul `Restricted` cu `SecurityControl` activ își păstrează identic rezervările, politicile și snapshot-ul autorității comune fără inițializarea Learning sau a tabelelor `cle_*`.

## 4. B03-F2-R2 — izolarea stării volatile în OFF-R01

Commitul B03-F2-R1 `10401ddff16801944f49f816dc05cd1c06cfbf0b` a eșuat în CI [48144431848](https://github.com/IoanNatanael/nazera/actions/runs/48144431848): Ubuntu/Python 3.12 și Windows/Python 3.12/3.14 au raportat câte un eșec `test_OFF_R01_http_boundary` în suita integrală; Gitleaks history a trecut, iar Quality gate a eșuat. `learning_host.status()` reflectă `_STATUS` volatil din proces, iar o operațiune anterioară poate lăsa legitim `last_operation` și `last_result` nenule. Testul izolat presupunea incorect valori nule la intrare. Reproducerea sintetică a setat `last_operation='synthetic-prior-operation'` și un rezultat `UNCERTAIN` înaintea OFF-R01; aceeași aserțiune a eșuat determinist.

Corecția salvează starea anterioară sub `_STATUS_LOCK`, instalează explicit starea OFF inițială pentru controlul strict, apoi o restaurează prin `addCleanup` inclusiv după excepție. Controlul pozitiv HTTP folosește în continuare `learning_host.status()` real și compară întregul payload OFF. Un al doilea control pozitiv setează metadate istorice sintetice și verifică exact payloadul HTTP real; autentificarea, headerele, refuzurile de rută și `export_guard` rămân testate. O probă separată cu excepție sintetică la inițializarea serverului a confirmat restaurarea stării originale. În local, suita OFF Boundary corectată a trecut 9/9, iar reluarea cu stare istorică preexistentă a trecut și a restaurat-o. Suita offline integrală a trecut 690 teste (668 PASS, 22 skip-uri); acceptanța autonomă offline a trecut 8/8; verificarea documentației și `git diff --check` au trecut. CI pentru commitul corectiv se consemnează la predare; eșecul anterior rămâne parte din evidență.
