# NZ727 — Istoric de buget LOCAL, fără cont fictiv

Bază exactă `48a4dee604f637e184efd5ad99cc55ea3fb3e9cb`, tree
`99847a2ec4da2741c72c0c5def3f25f655ea743a`. Candidat **advisory-only, sintetic**,
nu producție/HTTP/UI, nici activation de V2 sau nouă rută/autoritate.

## Contract nou, separat de cloud V1

`adaptive_local_history_planning_fixture` definește
`historical_budget_local_fixture_v2` și `historical_director_local_planning_fixture_v2`.
`Scope` cere proiect, obiectiv, rol, route literal `local`, `ModelIdentity`
(label precis, fingerprint independent de identitate/versiune, config SHA256),
și **`account is None`**. Nu există ID de cont substituit, cloud fallback,
ferestre de cotă cloud împrumutate sau estimări cross-project. Vechile
`adaptive_history_estimator_fixture.estimate` și
`adaptive_history_planning_bridge_fixture.plan` rămân API-uri/versiuni vechi;
nu le lărgim pentru tipurile locale. Singura modificare în estimatorul vechi
este extragerea validării comune a câmpurilor witness; verificarea clasei
`JobReceipt` și a vechiului `Scope` rămâne identică. Noua cale refolosește
SQL-ul exact `_read`, `_schema`, duplicate/receipt checks, nearest-rank P90.

Modelul din fixtura selected LOCAL deja existentă este `fixture-inert`,
`project_mission_local_turn_schema.settings` și
`project_mission_execution._budget_local` construiesc model/route proof.
`adaptive_resource_budget._route_cost` cere config pin și account/model quota
`None` pentru LOCAL. Snapshot-ul curent însă nu conține un hash de greutăți
model verificat și nici ledger-ul nu conține independent measured finish.
`CurrentModelWitness` cere owner independent, source pin, scope exact,
MID/work/snapshot/next proposal SHA256, actual config pin și lease max60s.
Nu deduc modelul din simpla denumire sau din route; nu fabric un cont cloud.
Hash-ul identității în teste este al unui descriptor sintetic de versiune,
nu o dovadă că au fost instalate sau executate greutăți reale. Nicio inferență.
Pentru produs real ar fi necesară observarea independentă a identității
modelului/config efectiv și a timestampului terminal; acest candidat nu le
inventează în profil real.

Istoricul cere `Receipt` distinct versionat, independent model observation
SHA pentru fiecare job, exact scope/model/config, timestamps/metrics witness
și actual `SecurityControl` row fingerprint/binding/route/role/policy/usage.
Independent `Approval` (scope, baseline+receipt hashes, connection, now,
lease, enable/STOP) consumat o dată și reobservat înainte/după cele două reads.
Minim 5 job-uri similare reușite; foreign, model/rol/obiectiv diferit, expirate,
uncertain și mismatch nu devin dovezi pozitive. Foreigner/expired sunt excluse
înainte de SQL astfel că nu se citesc row contents din acele jobs. Ledger-ul
este exact schema SecurityControl in-memory, query-only; nu adoptă profil
persistent. Finish time este witness independent sintetic, verificat față de
start inferat din operation_deadline minus reserved_seconds, nu timeout
interpretat ca timp real.

`plan` cere și `PlanApproval` distinct, witness curent independent de istoricul
aprobării; snapshot/proposal trec evaluatorul original, `ADVISORY_CONTINUE`,
Director/rută literal local. Verifică hard residual exact
`min(steps,local,grant_actions,grant_calls,project_steps,project_local,...)`,
min grant/project tokens, deadline. Istoric P90 este static floor advisory;
oricând full token liability `planned_calls * 32768` depășește hard cap se
refuză. Cote cloud nu sunt luate în calcul în local și nu sunt modificate.
STOP/OFF, current UNCERTAIN, generic history HOLD, owner/receipt drift, expiry,
wrong scope/config/cap/identity sunt fail-closed. Generic HOLD nu publică
positive current forecast; insuficiența dovezilor nu fabrică o propunere.

## Rezultate reale ale testelor sintetice

- 5 job-uri locale comparabile, actual ledger reserve/dispatch/finalize și
  read-only query: P90 măsurat **4 apeluri / 16.000 tokeni / 80 s**, P90 rezervat
  **4 / 131.072 / 720 s** (sumă timeout, nu wall time). Next Director estimat
  1/3208/240 s timeout; full liability pentru 4 apeluri 131.072, cap original
  8/262.144/600 neschimbat. `ADVISORY_CONTEXT_ONLY`, authority/cap/quota/learning
  flags false. Aceste metrice sunt sintetice, nu observații de inferență.
- Actual C snapshot din două partials LOCAL calificate (NZ443, același path
  folosit în NZ720): evaluatorul V1 rămâne soft0, `LOCAL` independent history
  bridge poate acum returna advisory context, read-only, fără a lărgi C/P
  binding sau vreun execution ceiling. Același contract funcționează pe
  candidatul separat V2 cu Director local + cloud delegate, fără a atribui
  contul specialistului Directorului local sau a împărți cotele cloud.
- Negative reale: other model/config/foreign role/project/objective, expired,
  uncertain, insufficient, current scope/mission/proposal/source/expiry drift,
  fake account, wrong tokens, history STOP/expiry înaintea oricărui row read,
  replay, cap local insuficient chiar cu cloud disponibil, full token liability,
  old V1 API respinge tipurile v2. Niciun rezultat pozitiv sub generic HOLD.

Campania finală **8/8** metode noi și **17/17** metode existente cloud
estimator/bridge și V2 planning/STOP PASS. Cele două walkthrough subprocess
wrappers originale nu sunt incluse în guard strict (nu s-a pretins full suite).
Zero audit denials și skips în aceste selector runs. Loguri locale nepublicate
SHA256:
- nou `43740ac99d799f4d55a603d1f6d6129e59d627e2cea45f3fe18942b3eb452892`
- regresie `813bb853ec858b1d7622b52f4737b1d9e08701db561cf9c79b2e6ae405d510b4`

Rulare din checkout Linux nonroot cu `umask 077`, `python -I -S -B`, env nou
privat HOME/TMPDIR/RSA_DATA și `NAZERA_SESSION_POLICY=restricted` per selector,
sys.path exact checkout + tests. Metodele sunt în
`tests/test_adaptive_local_history_planning_fixture.py`; campania guard a
interzis socket/urllib.Request/process/fork/exec, import real credentials și
SQLite în afara disposable root/in-memory. Stub credential load=None,
write/forget forbidden. Nu este sandbox kernel sau calificare Windows.

**Rămâne HOLD:** P-scoped actual user-mission route/UI, model identity și
finish evidence reale persistente, grant/continuation V2 admission/runtime,
provider, account, model inference, file import/native. NZ720 prerechizitul P
owner/claim/association/current readback rămâne neschimbat; acesta rezolvă doar
contractul semantic LOCAL fără cont, nu activarea aplicației.
