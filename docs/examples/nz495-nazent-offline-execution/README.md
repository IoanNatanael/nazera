# NAZENT: execuție demo ISA offline — HOLD

**Rezultat efectiv:** primul calcul negativ a fost executat și înregistrat
corect ca failed, dar orchestratorul nu a ajuns la a doua decizie. Nu există
livrabil ISA sau raport final în această probă. Acesta nu demonstrează
execuția unei misiuni de proiect. Nu se publică parameters.json, wind.csv,
report.md sau manifest.json: niciunul nu a fost verificat prin download.

## Perimetrul probei

- Profil clasic nou, privat și dispensabil, cu studio.sqlite propriu,
  lock cooperant POSIX, fără copiere, redirecționare sau adoptare a unui
  proiect READY_ONLY. Override storage fixat înainte de admission;
  niciun profil de utilizator atins.
- Actual `autonomous_engine.create`, obiectiv fix DEMO_GOAL,
  mode=demo, limite steps/local/cloud/tool/seconds = 4/0/0/3/180,
  actual `claim` cu grant ledger local synthetic, `run_loop` sincron
  apelat exact o dată. Fără server, thread START, fallback sau AI.
- Engine, decider, validator, calculator, ISA, lease, journal, STOP,
  safe_artifacts și verificarea dovezilor păstrate reale. Importuri
  de subsisteme fără legătură sunt inert-stub; apel extern/model
  refuzat. Seam export strict sintetic, fără registru real.
- Linux cloud UID1000, Python 3.12.16 / SQLite 3.55.0; umask0077,
  env-i, Python -I -S -B, source actual read-only chmod, timeout 55s.
  Audit hook înainte de importul de produs; socket/DNS, subprocess/native,
  credential/model/provider registry și I/O în afara sursei read-only /
  stdlib / fixture refuzate. SQLite numai exact studio.sqlite în profilul
  temporar. PID 1 nu este systemd; aceasta este probă nonroot cu guard
  audit, nu calificare kernel systemd RootDirectory, Windows, sandbox
  fizic sau containment împotriva proceselor ostile.

## Dovezi din prima execuție (nu replay)

Prima invocare de produs s-a încheiat după 0.095s cu FAIL,
zero audit denials. Trace-ul neintruziv al excepțiilor din run_loop a
observat ZeroDivisionError intenționat urmat de KeyError neașteptat.
După întoarcere, checkpoint-ul real și reader-ul ancorat au arătat:

```text
ACTUAL_TERMINAL interrupted
USED {'cloud': 0, 'local': 0, 'steps': 1, 'tool': 1}
REASON Execuția a fost întreruptă în orchestrator
LOOP_EXCEPTIONS [('ZeroDivisionError', 'float division by zero'), ('KeyError', "'step'")]
ACTUAL_EVENTS [(1, 'created'), (2, 'started'), (3, 'decision_started'), (4, 'decision_accepted'), (5, 'action_started'), (6, 'action_failed'), (7, 'interrupted')]
ACTUAL_EXECUTIONS [('calculate', 'failed')]
AssertionError: 'interrupted' != 'completed_unreviewed'
Ran 1 test in 0.095s
FAILED (failures=1)
AUDIT_DENIALS 0
```

Evenimentul action_failed a fost efectiv persistat, iar rândul calculate
are terminal_state failed în ledger-ul citit; verificările receipt/download
pozitive de după aserțiunea de terminal nu au fost atinse. Nu declarăm
receipt validat, ISA executat, finish executat, raport creat, tamper
validat sau zero incertitudine. Fără reemitere, a doua invocare a
run_loop sau reparare în fixture.

Testul STOP separat, alt proces și profil clasic nou, a exercitat
marker-ul real și latch-ul real înainte de claim:

```text
STOP actual marker+latch; claim denied; no grant/execution/action
Ran 1 test in 0.061s
OK
AUDIT_DENIALS 0
```

STOP înainte de claim refuză fără grant, executions, activity, pași
sau folder steps. Această probă nu a reluat misiunea întreruptă și
nu confirmă persistența autorității STOP în ledger/terminarea fizică.

| Selector | Actual | SHA-256 transcript raw |
|---|---|---|
| test_01_actual_claim_loop_receipts_download_tamper | 0/1 FAIL (first real product failure) | `63f96c2b0b20442d2587a33841d31b1acb76cecd72aa45990243cf03ca0a6c41` |
| test_03_fresh_actual_stop_before_claim | 1/1 PASS | `95a11260e43a655a5a07413062fb748c225235cb6c949defd99be70a124e4466` |
| ISA/finish/verified downloads/actual tamper | NOT_REACHED | NONE |
| Portable sample | NOT_RUN; no sample | NONE |

Raw logs retained without rewriting; excerpts above omit the test
staging traceback path and formatting. Initial executed test blob:
`c31f4ad9282f42177e1cd601ce89857b94ac0475`. The two executed selectors
are unchanged; the unexecuted standalone portable-file selector was
omitted from the candidate because no successful captured sample exists.
The positive test retains receipt, numeric and tamper assertions to
reach **only in a separately authorized new campaign after correction**.

## Localizarea exactă (analiză statică a sursei neschimbate)

`autonomous_engine.py` blob
`69714daae598084fd6b22eb770aeef9d07724964`:

- linia 694: observe înregistrează step/kind/message în checkpoint.
- linia 86: _historical_observations returnează deliberat numai
  `[{'kind':'history','provenance':'UNCONFIRMED'}]` când există observații.
- liniile 346–371: begin_decision rezervă pasul și cheamă journal.context
  cu visible=decision_state(...); recent_observations din visible are
  acea formă redactată, fără step.
- `experience_journal.py` blob
  `78b63d671a66e74c281e442f5f58de05805b52c1`, linia 142:
  `'observation_steps': [item['step'] for item in visible['recent_observations']]`.
  Contractul vechi indexează câmpul absent. Acesta explică exact
  KeyError 'step' observat la a doua decizie. Tranzacția acelei decizii
  nu intră în jurnal; used rămâne 1. Outer run_loop (linia 1169) face
  interrupt în loc să reemită o acțiune.

**Următorul pas minim:** corecție separată strict la contractul
director_view/journal.context: tratarea exactă a placeholderului
UNCONFIRMED fără inventare de step, fără reexpunerea observației brute
și fără relaxarea qualification/receipt checks. Test focalizat pentru
placeholder valid, formă malformată și istoric real, apoi un nou fixture
clasic autorizat (niciodată replay-ul acestui mid) cu cele trei acțiuni.
Nu se poate oferi astăzi un exemplu de rezultat final.

Pentru verificarea ulterioară: ISA la 0/1000/2000 m, T aprox.
288.15/281.65/275.15 K, p aprox. 101325/89874.56/79495.20 Pa,
densitate aprox. 1.22500/1.11164/1.00649 kg/m³; toleranțe 0.02 K,
1 Pa, 0.00002 kg/m³. Acestea sunt **referințe predefinite, nu rezultate
observate**. Fără vânt/arie/Cp/putere; fără măsurători, operaționalitate
sau review. Actualele date ar trebui obținute doar din download-ul
receipt-backed al aceleiași execuții reușite, cu hashes/bytes.

## Calea mai târzie către misiunea selectată, fără a dubla engine-ul

1. După închiderea blockerului core, păstrați exact identitatea
   misiunii pregătite, owner p/c/revision/digest, claim și fișierul
   mission.md. PROJECT_MISSION_HANDOFF_V1 din security_state.py /
   project_mission_handoff_schema.py permite în prezent exclusiv
   metadata, handoff_claim și handoff_publish; catalogul ledger este
   gol, mh.transition permite numai trio ready append-only. Claim
   normal ar modifica checkpoint-ul, grant/exec/activity și jurnal.
2. autonomous_engine.db/workspace și execution_authority.control
   folosesc storage_paths.workspace_data global. Nu se poate copia
   misiunea în DB clasic, re-crea id, adopta ambient workspace sau
   ocoli pin-ul prin raw SQLite. Proiectați un adapter strict fixture
   selected-owner pentru aceeași DB/ancoră și folder verificat;
   host transaction dedicată unică, typed ready→running și progres
   append-only cu grant local zero-model exact. Folosiți aceleași
   funcții reale de claim/decide/admit/execute/finalize și receipt,
   fără al doilea engine, DB sau dispatcher.
3. Precondiție independentă: consimțământ separat, one-shot, pentru
   execuția acelei misiuni exacte, nu marker/UI/receipt READY ca grant.
   Verificați STOP înainte/după, pin/generație, fișier și scope,
   ledger & checkpoint parity, one-use claim; pe incertitudine HOLD,
   fără replay, fără START global sau integrare reală.

**Verdict:** HOLD_EXECUTION_CORE; actual synthetic STOP negative PASS.
Selected START, native, browser/UI, provider, model și activare HOLD.
Nicio modificare de produs, nicio autoritate operațională, nicio
reluare a campaniei integrate anterioare.
