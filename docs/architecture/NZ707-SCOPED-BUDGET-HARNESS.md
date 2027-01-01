# NZ707 — Conformance de test pentru cotele scoped (strict sintetic)

**Bază verificată:** `559ca0167790ba94305cab4e9b4543b35d1320f7`, tree
`fa0c59d95271b2bf790ba38aa488ec9c0146bb96`. Nu modifică produsul, politica,
cele două module de test originale sau oracolele lor.

## Cauza reproductibilă

Campania NZ703 izolată generic a pornit teste de rezervare cu `umask 0022`.
Am repetat separat două metode originale (`ScopedTests.test_01_project_calls_across_mids`
și `MultiTests.test_01_mixed_project_mission`), cu același interpreter nonroot,
source tree, environment privat și fără transport. Singura variabilă schimbată
pentru acest diagnostic a fost masca la crearea fișierelor.

| umask | fixture dir | quota.sqlite | anchor JSON | `_identity` | cele două metode |
|---|---|---|---|---|---|
| `0022` | `0700` | `0644` | `0600` | HOLD | FAIL 2/2 (HOLD în loc de SYNTHETIC_RESERVED) |
| `0077` | `0700` | `0600` | `0600` | PASS | PASS 2/2 |

`tests/test_scoped_cloud_budget.py:62–80` creează un director privat,
setează `RSA_DATA`, obține lock-ul real și inițializează `quotas.connection()`.
`quotas.py:74–85` deschide `quota.sqlite` prin `security_state.connect`
(SQLite real). Permisiunea directorului nu modifică masca pentru baza SQLite.
`scoped_cloud_budget.py:104–119` cere proprietar, pin, tip, fără symlink și fără
biți de grup/others (`st_mode & 0o077 == 0`) inclusiv pentru DB, apoi verifică
STOP și anchor; multi-provider refolosește `_identity` în `_current`.
Prin urmare HOLD la un DB 0644 este comportamentul corect, nu ceva de reparat
în gate. Nu se face `chmod` posterior și nici nu se repară/reutilizează un DB.

Alte precondiții istorice explicite în `SCOPED-CLOUD-BUDGET.md:118–123` și
`MULTI-PROVIDER-SCOPED-BUDGET.md` (secțiunea de execuții originale): nonroot,
`umask0077`, env privat, un selector per proces, restart A/B în procese separate.
Fixture-ul însuși cere `quotas` absent din `sys.modules` înainte de bootstrap;
multi-provider păstrează registrul `_BOUND`/`_SPENT` la nivel de proces.
Restart-urile nici nu sunt executabile ca un `discover` normal fără
`SCOPED_RESTART_PHASE`/`MULTI_RESTART_PHASE`; proof-ul A trebuie păstrat doar
pentru B, nu pentru alte metode. Nu deduc că fiecare eșec NZ703 a avut exact
aceeași cauză; reexecutarea separată dă rezultatul fiecărui ID real.

## Rulare

Din checkout local Linux POSIX nonroot, cu Python compatibil, fără SDK/rețea:

```sh
python -I -S -B tests/run_scoped_budget_guarded.py
```

Supervisorul fixează `0077`, pornește numai selectorii enumerați explicit (nu
un discover general), env nou pentru fiecare proces, HOME/TMPDIR/RSA_DATA
create privat în `/tmp`, și aplică 85s timeout/selector. Pentru restart, numai
perechea A/B partajează root-ul sintetic cu DB/proof; dacă A eșuează, B rămâne
NOT_RUN, fără retry. Guard-ul Python din child refuză imports de app/provider/
credentials, network/listener, subprocess/fork/exec, open write în afara
fixture-ului, read în afara fixture/source/Python runtime și SQLite reală în
afara fixture-ului. Nu este sandbox de kernel și nu rulează cod necunoscut.
Orice audit denial, test skip, timeout sau eșec returnează nonzero; nu se
schimbă niciun rezultat așteptat. Testul real minute reset își păstrează
propriul clock, fără fake time; poate consuma aproape 60s.

Cele două fișiere originale rămân chiar aceleași blobs Git:
`tests/test_scoped_cloud_budget.py` = `9a0cda31c989d58b9263c8bbb949c0c7f30428ac`,
`tests/test_multi_provider_scoped_budget.py` = `29b06ca4b5693032003e980a3c45c34d6b9df943`.

Nu este calificare pentru eligibilitatea cloud, provider/model, cap real,
rețea, plăți, cont real, Windows sau runtime. Nu se relaxează STOP, quota,
UNCERTAIN, pinning, atomicitatea sau limitele existente. Sunt doar oracolele
sintetice istorice, cu precondițiile lor corecte.

## Rezultat măsurat pe baza exactă

Campania finală cu guard-ul de mai sus: **38/38 faze PASS** (36 metode
unice: 9 scoped, 25 multi-provider și 2 restart, fiecare restart A/B în
procese distincte). Zero audit denials și zero skips. Testul real minute
reset a durat 24,732s; oracolele de cap comun, input/full-token, STOP,
UNCERTAIN, rollback, readback loss, cursa SQLite și no-replay au rulat
nemodificate. Raw stdout/stderr SHA256 (log local, nepublicat):
`4238347cb0b006c6f95f9260f57b52372ed17c4ca88dbe70f51aa02a3377be6a`.

Față de raportul NZ703, sunt 29 ID-uri distincte anterior ne-PASS pentru
aceste două module, acum PASS (27 FAIL, 1 ERROR, 1 SUBTEST_FAIL). Raportul
suitei totale trebuie reconciliat doar pe aceste ID-uri; rezultatul nu
înseamnă acceptarea suitei Python totale ori a altor module.
