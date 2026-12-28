# Director context: observații istorice redactate

## Defect și corecție

În `autonomous_engine.py` (blob `69714daae598084fd6b22eb770aeef9d07724964`),
`_historical_observations` returnează exact lista goală sau singletonul
`[{"kind":"history","provenance":"UNCONFIRMED"}]`. Versiunea anterioară a
`experience_journal.context` (blob `78b63d671a66e74c281e442f5f58de05805b52c1`,
linia 142) indexa necondiționat `item['step']` în director_view.
După primul calcul 1/0, a doua decizie producea KeyError('step'),
cu terminal `interrupted`, used 1 step/1 tool, fără ISA sau finish.
Acel rezultat anterior rămâne FAIL; nu se reia sau repară acel mid.

Corecția schimbă exclusiv `director_view.observation_steps`:

- Listă goală -> []; singletonul exact history/UNCONFIRMED -> [];
  step este necunoscut, nu 0, nu step din checkpoint. Nu se inventează
  sau recuperează step din observații brute pentru director_view.
- Shape istoric legitim verificat în sursa product veche:
  `autonomous_engine.py` blob `6c507bcfa69e86bf190d32833334ed2617531f18`,
  commit `166dfeea9a2bbfbe0b26fbb65b8369c19e847859`, linia 298
  `m['observations'][-4:]`, liniile 438–439 producer exact
  `{'step':m['used']['steps'],'kind':kind,'message':...[:500]}`.
  Liniile 449/479/574/577/597/603 confirmă tipurile de kind; limita
  steps este 40. Se păstrează exclusiv proiecția pașilor pentru această
  listă de maximum patru dict-uri exact step/kind/message, int 1..40,
  kind din producer și message string max500. Niciodată message în
  director_view.
- Tip greșit, extra, mixt, placeholder multiplu, formă incompletă,
  boolean/numeric alias/provenance diferit sau valoare peste limite:
  ValueError fix, fără conținut. Nu se acceptă un subset sau default.
- Nicio modificare la formatul visible redacted, alte câmpuri ale
  contextului (inclusiv metadatele existente step/kind ale jurnalului),
  text_retained=false, versiunea 1.0, stored history, engine, lease,
  qualification, receipt, STOP sau Learning. Nu se proiectează text brut.

## Probe focalizate

`tests/test_journal_redacted_observation_context.py`, pure context:
empty, singleton exact, shape istoric tipizat, malformed/mixed/overbound,
action/unprojected context. Comparație exactă a tuturor celorlalte câmpuri
și a intrărilor nemodificate, fără sentinel brut.

Pe sursa veche, separat, trei oracole de compatibilitate (empty, producer
istoric, action/unprojected) 3/3 PASS. Pe corecție 5/5 PASS; zero audit.
Nu se reexecută anteriorul fixture întrerupt.

## Calificare NOUĂ, clasică, strict sintetică

Fișierul original `tests/test_nazent_actual_offline_demo.py` păstrat exact
blob `4408681f69770ad13128997a4f71307bd41157af`. Selectorii test_01 și
test_03 au fost executați în **procese separate, profile temporare private
noi**, fără a vedea sau adopta modelul de proiect READY_ONLY. Actual
create(DEMO_GOAL, demo, 4/0/0/3/180), claim real, synchronous run_loop
o singură dată. Actuală ancoră și ledger, calculator, ISA, finish,
safe_artifacts și downloads; doar subsistemele importate fără legătură
inert-stub și export seam strict sintetic, nicio decizie/tool favorabil
mock-uit. Linux cloud UID1000, Python 3.12.16 / SQLite 3.55.0,
env-i, umask0077, -I -S -B, sursa exact read-only, 55s per proces.
Audit înainte de import produs: deny socket/DNS, process/native,
provider/credentials/model registry și filesystem în afara fixture
privat/sursei read-only/stdlib; SQLite numai studio.sqlite exact.
Nicio calificare kernel systemd/Windows sau containment fizic.

### Rezultat real complet

```text
ACTUAL_TERMINAL completed_unreviewed
USED {'cloud': 0, 'local': 0, 'steps': 3, 'tool': 2}
REASON Raport salvat; validare științifică separată
LOOP_EXCEPTIONS [('ZeroDivisionError', 'float division by zero')]
ACTUAL_EVENTS [(1, 'created'), (2, 'started'), (3, 'decision_started'), (4, 'decision_accepted'), (5, 'action_started'), (6, 'action_failed'), (7, 'decision_started'), (8, 'decision_accepted'), (9, 'action_started'), (10, 'action_finished'), (11, 'decision_started'), (12, 'decision_accepted'), (13, 'action_started'), (14, 'action_finished'), (15, 'completed_unreviewed')]
ACTUAL_EXECUTIONS [('calculate', 'failed'), ('isa', 'succeeded'), ('finish', 'succeeded')]
MODEL_CALLS 0 TAMPER_DENIED True
Ran 1 test in 0.311s
OK
AUDIT_DENIALS 0
```

1/0 intenționat -> action_failed cu division_by_zero -> ISA fără vânt
numai după eroarea observată -> finish. Actual trei terminal receipts
(diagnostic failed / evidence succeeded / report succeeded), identity,
hash, length, exact ledger rows, grant zero calls/tokens/routes, cleanup=1
pentru toate, activity count 0, classic missions 0, used 3/0/0/2,
uncertain 0, un singur evidence ISA. Actual verified download pentru
fiecare fișier portabil, bundle verificat și control negativ de tamper:
modificarea wind.csv refuză download-ul evidence și raportului dependent;
detail devine interrupted, ledger anchor neschimbat. Nu s-au reparat
bytes și nu s-a reexecutat misiunea. Sample capturat din bytes originali
în memorie, numai după trecerea controalelor.

STOP separat: marker real și latch real înainte de claim, 1/1 PASS.
Niciun grant/execution/action sau steps folder, DB bytes și anchor
nemodificate; nu este confirmare a terminării fizice/persistenței ledger.

| Probă | Actual | Raw SHA-256 |
| --- | --- | --- |
| Compatibilitate pure baseline | 3/3 PASS | `2b6f63a6bc11f28f52871f7511f109d72e72abbfabd20a72483bf556ce98fa75` |
| Focalizate final | 5/5 PASS | `17417c95ed941bd564c71a9807f081a205b7081fbaddf5b5b56b13ce90c3be3e` |
| Original test_01 fresh | 1/1 PASS | `f28e4872d36b2e3984abd5190739eccecad991ec41790284152c7db20d5f48be` |
| Original test_03 fresh | 1/1 PASS | `779ca19cf8ca989903c2fdc0ddc6084e4847ee4d34928125bc29bedfc108c9e8` |
| Portable fixed-name bytes + recomputed numeric references, in-memory altered-byte negative | MATCH | `91f2e8acf9ab908ec23f9d1e5982d72e989f50828161a9c5956fbdac325247` |

## Livrabile reale portabile

`docs/examples/nz496-nazent-offline-execution/` conține exact bytes
capturați de testul original în execuția reușită, nu report scris
manual. Manifestul public conține numai IDs sintetice, file relative
receipts, hashes, numeric references și counters, fără path de profil,
credential sau altă autoritate. Recalcul read-only separat pe copierea
exactă, fără import produs/execuție, a confirmat formula ISA și hashes;
tamper în memorie refuzat. Nu validează o ancoră persistentă independentă
în alt profil.

| Fișier | Bytes | SHA-256 |
|---|---:|---|
| parameters.json | 104 | `f864d1c5d3eca997f8ed5349a7dc14ca4ae561fe9fbe9729f247c91e58832ae9` |
| wind.csv | 255 | `37ac223d07192b46c1ae6256eec9eb85da1c69171f2113e689e5d0ba0a8aab15` |
| report.md | 2342 | `596356531de94c1236b66f41870db18ea2b2edae35aa950a08ab90b29e75f944` |
| manifest.json | 7653 | `a2855983d363ff1c1bf4abe7b85f08915e2373b3a0cbab27d6e22a010d426920` |

Densitate ISA actual calculată, nu măsurată:

| Altitudine geopotențială (m) | T (K) | p (Pa) | rho kg/m³ | abatere rho față de referință literală |
|---:|---:|---:|---:|---:|
| 0 | 288.15 | 101325.0 | 1.225000018124288 | 1.81243e-8 |
| 1000 | 281.65 | 89874.56291621955 | 1.1116425003060326 | 2.50031e-6 |
| 2000 | 275.15 | 79495.20193405099 | 1.0064900974626037 | 9.74626e-8 |

Sub toleranțele independente (0.02 K, 1 Pa, 0.00002 kg/m³).
wind_ms/arie/Cp/putere absente; `ISA_ONLY`, nu înseamnă vânt zero.
`completed_unreviewed`, `MODEL_ASSUMPTIONS_NOT_MEASURED`, review
UNCONFIRMED, fără concluzie de fezabilitate/autoritate operațională.

## Verdict și limita ulterioară

GO core clasic determinist offline sintetic; contractul redacted reparat.
Misiunea selectată din proiect READY_ONLY nu a fost pornită, copiată sau
adoptată. Pentru ea rămân lipsă explicit transition host ready->running
și ledger grant/exec/activity în același pin/DB/journal, plus adapter
scoped către aceleași primitive de engine și fișier exact, independent
one-shot execution consent, STOP și anchor. Nicio a doua DB sau engine.
Selected START, live, native, activare, rollout și browser real HOLD.
