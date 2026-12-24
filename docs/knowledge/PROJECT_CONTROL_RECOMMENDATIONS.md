# NAZERA — Project Control Recommendations

Revizia 0.8 | 14 decembrie 2026 | Operational Lessons & Knowledge

## Registru

| ID | Dată | Incident / lecție | Recomandare | Stare / răspuns Project Control |
|---|---|---|---|---|
| PCR-001 | 2026-12-12 | LL-002-Q (provizoriu), O, P, M | Evaluează separarea percepției deterministe de raționamentul AI înainte de extinderea arhitecturii | PROPOSED — nepresentată ca decizie Project Control |
| PCR-002 | 2026-12-12 | LL-002-R (provizoriu) | Evaluează actualitatea deciziilor de blocare și reconcilierea după schimbarea condițiilor | PROPOSED — decizie Project Control necomunicată |
| PCR-003 | 2026-12-12 | LL-002-S (provizoriu) | Distinge autoritatea de capacitatea efectivă înainte de escaladarea modelului | PROPOSED — decizie Project Control necomunicată |

| PCR-004 | 2026-12-12 | LL-002-T–X (provizorii) | Evaluează ansamblul agent–runtime, bugetul, adaptarea, dovezile și alternativele aprobate | PROPOSED — decizie Project Control necomunicată |

| PCR-005 | 2026-12-12 | LL-002-Y (provizoriu) | Compară reutilizarea și integrarea înainte de reconstrucția unei capacități | PROPOSED — decizie Project Control necomunicată |

| PCR-006 | 2026-12-12 | LL-002-Z (provizoriu) | Verifică aplicarea infrastructurală a restricțiilor critice | PROPOSED — decizie Project Control necomunicată |

### PCR-001 — Percepție deterministă, raționament AI selectiv

**Problema și dovezile:** operatorul identifică riscul consumului AI pentru reobservarea datelor deja accesibile software-ului convențional. LL-001-E documentează dificultăți ale inteligenței locale și preferința pentru soluții deterministe la probleme deterministe. Nu există aici o măsurare comparativă a acestei separări, nici dovada unui defect NAZERA.

**Riscul:** cost și latență evitabile, consum local, dependență de furnizor și complexitate redundantă; risc plauzibil, necuantificat.

**Principiu:** P7 — Bounded Intelligence, în combinație cu P2, P5, P9 și P10.

**Recomandare:** Arhitecții să evalueze dacă observațiile autorizate, deja disponibile în componentele existente, pot fi reutilizate ca date structurate pentru modelul AI. Nu se solicită un motor nou de percepție sau un router suplimentar. Păstrează validitatea, actualitatea, proveniența, tratarea incertitudinii și limitele de acces; folosește AI pentru percepție atunci când informația deterministă nu este suficientă.

**Verificare minimă:** comparație controlată pe același scenariu, conform LL-002-O/P; include calitatea rezultatului, tokenii/apelurile, latența, costurile și consumul local disponibil, inclusiv costul observatorului. Nicio promisiune de economie înaintea măsurării.

**Roadmap:** posibil criteriu pentru evaluările arhitecturale și de performanță existente; prioritatea și orice modificare rămân exclusiv decizia Project Control. Nu se emite mandat de implementare.

**Referințe:** LL-001-E, D, G, secțiunea 5; LL-002-M, O, P, Q (provizoriu).

### PCR-002 — Actualitatea deciziilor și reconcilierea blocajelor

**Problema și dovezile:** operatorul semnalează că o decizie inițial corectă poate rămâne în vigoare după eliminarea cauzei blocajului. LL-001-B/C/K documentează riscurile blocajelor și recuperării incomplete; nu există aici dovezi individuale că NAZERA manifestă exact acest defect.

**Riscul:** activitate legitimă blocată de o decizie depășită sau, invers, reluare neautorizată după eliminarea unui singur impediment.

**Principii:** P3, P4, P5, P6, P11, P13.

**Recomandare:** verifică dacă mecanismele existente păstrează justificarea deciziei și permit reevaluarea la schimbări relevante ale condițiilor. Distinge cauza eliminată, decizia de reevaluat și reluarea autorizată. Păstrează aprobările și celelalte precondiții; verifică rezultatul reluării. Nu introduce implicit un motor nou sau o mașină de stări suplimentară.

**Verificare minimă:** scenariile LL-002-R, inclusiv blocaj persistent, cauză eliminată cu alt impediment, lipsa aprobării necesare și reluare legitimă verificată fără duplicare. Măsoară blocarea reziduală și intervențiile operatorului.

**Roadmap:** posibil criteriu în calificările de recuperare și execuție deja planificate; prioritizarea aparține Project Control. Nicio implementare autorizată.

**Referințe:** LL-001-B/C/D/F/K; LL-002-R (provizoriu).

### PCR-003 — Calificarea capacității efective înainte de escaladarea modelului

**Problema și dovezile:** operatorul semnalează diferența dintre permisiunea declarată și capacitatea efectivă de execuție, precum și posibilitatea ca unele eșecuri atribuite inteligenței AI să provină din configurația mediului. LL-001-A/E/G/K oferă context privind diferențele dintre simulare și realitate, utilizarea selectivă a AI, limitele infrastructurii și rezolvarea operațională. Nu există aici o cauză individuală confirmată sau o comparație măsurată.

**Riscul:** escaladare inutilă la modele costisitoare, diagnostic eronat, consum de resurse și intervenții repetate; riscul opus este confundarea disponibilității tehnice cu autoritatea și executarea unei operațiuni nepermise.

**Principii:** P2, P5, P7, P9, P10, P13.

**Recomandare:** în evaluările existente, diferențiază mandatul, disponibilitatea instrumentului, accesul autorizat efectiv, capacitatea de raționament și rezultatul verificat. Înainte de schimbarea modelului, clarifică dacă eșecul este explicat de mediul de execuție. Respectă politica și permisiunile; nu interpreta lipsa unei aprobări ca defect de configurare. Nu introduce implicit un motor nou și nu relaxa restricțiile.

**Verificare minimă:** scenariile benigne și autorizate din LL-002-S, cu configurații și rezultate comparabile, proveniența dovezilor și incertitudinile consemnate. Măsoară succesul verificat, costul per rezultat și intervenția operatorului; o escaladare de model se justifică numai prin avantaj demonstrat sau necesitate documentată.

**Roadmap:** posibil criteriu în calificările deja planificate ale Resource Manager / Tool Router și în evaluările de performanță; aplicabilitatea, prioritatea și orice schimbare aparțin Project Control. Nicio implementare autorizată.

**Referințe:** LL-001-A/E/G/K; LL-002-M/O/P/Q/R/S (Q/R/S provizorii).

### PCR-004 — Performanța agentului ca ansamblu și continuitatea execuției în limite aprobate

**Problema și dovezile:** operatorul transmite cinci lecții privind modelul și runtime-ul, limitele de pași, reconsiderarea abordării, calitatea dovezilor și dependența de un furnizor. LL-001-B/C/E/F/J/K/L și secțiunea 5 constituie referințe de bază; nu sunt disponibile aici dosare de incidente sau măsurători comparative care să confirme defecte individuale în NAZERA.

**Riscuri:** atribuirea greșită a limitelor infrastructurii modelului; bugete insuficiente sau reîncercări excesive; imposibilitatea acceptării independente; indisponibilitatea executorului unic. Riscurile sunt plauzibile, necuantificate.

**Principii:** P1–P7, P9–P14, cu P8 pentru măsurarea intervențiilor umane; aplicare a principiilor existente, fără P15.

**Recomandare:** extinde evaluările existente, nu arhitectura implicit. Măsoară ansamblul model–runtime și separă cauzele înainte de escaladarea modelului (PCR-003). Califică bugetele de execuție, persistența adaptivă în mandat și în limite totale aprobate, dovezile pentru acceptare independentă și continuitatea cu executori deja autorizați. Reutilizează mecanismele existente de recuperare și selecție. Nu introduce automat motoare, noi furnizori sau validatoare; nu relaxa permisiuni, cote ori limite de cost. Learning OFF rămâne neschimbat.

**Verificare minimă:** scenarii benigne reprezentative, în campaniile existente dacă sunt aplicabile: comparație controlată model–runtime și bugete; eșec recuperabil versus oprire legitimă; evaluare independentă a probelor; indisponibilitate a executorului cu și fără alternativă autorizată. Folosește indicatorii LL-002-O/P și T–X; verifică progresul, efectele și costul total. Nu dubla calificările acceptate.

**Roadmap:** posibile criterii în evaluările Resource Manager / Tool Router, execuție, recuperare și performanță. Project Control decide relevanța, prioritizarea și orice modificare; nu se emite mandat de implementare.

**Referințe:** LL-001-B/C/E/F/J/K/L și secțiunea 5; LL-002-O/P/R/S/T/U/V/W/X; PCR-001–003.

### PCR-005 — Integrate Before Rebuilding

**Problema și dovezile:** operatorul formulează riscul reconstruirii unei capacități disponibile într-o soluție matură doar pentru a deține propria implementare. LL-001, secțiunile 2 și 6, descrie costul acumulării complexității. Nu există aici inventar de duplicări concrete, comparație de soluții sau economii măsurate în NAZERA.

**Riscul:** efort și mentenanță redundante, întârzierea capacităților distinctive și regresii evitabile; riscul opus este integrarea unei dependențe incompatibile, nesigure, greu de înlocuit sau mai costisitoare decât implementarea proprie.

**Principii:** P1, P2, P5, P9, P10, P12; LL-002-Y. Aplicarea principiilor existente, fără principiu fundamental suplimentar.

**Recomandare:** înaintea implementării unei capacități convenționale noi, verifică dacă o componentă existentă sau o soluție matură autorizată îndeplinește obiectivul. Compară costul total, adecvarea, securitatea, licența, confidențialitatea, dependența și controlul efectiv; documentează motivul alegerii în evaluarea deja existentă. Implementarea proprie rămâne legitimă când aduce un avantaj necesar justificat. Nu impune un nou proces, motor, furnizor sau strat de integrare și nu relaxa Restricted / Free-only.

**Verificare minimă:** compară opțiunile relevante în condiții echivalente, conform LL-002-O/P/W/Y; separă dovezile de estimări. O probă practică necesită autorizare. Nu se declară avantaj înainte de validare.

**Roadmap:** posibil criteriu preventiv în deciziile arhitecturale existente, inclusiv pentru componentele convenționale ale runtime-ului. Nu se cere refactorizare, migrare sau integrare imediată. Orice decizie de prioritate aparține Project Control.

**Referințe:** LL-001-E/H, secțiunile 2/6; LL-002-Q/S/T/X/Y.

### PCR-006 — Instructions Are Not Enforcement

**Problema și dovezile:** operatorul distinge instrucțiunile de constrângerile efective; exemplele de cinci operațiuni și read-only sunt ilustrative, nu incidente demonstrate.

**Riscul:** falsă încredere în limite declarative, depășirea bugetelor aprobate ori efecte neautorizate. Riscul opus este blocarea inutilă a activității legitime.

**Principii:** P3, P5, P6, P7, P9, P10, P11; LL-002-S/U/V/Z.

**Recomandare:** verifică dacă mecanismele existente aplică efectiv limitele critice independent de model. Separă mandatul declarat, drepturile efective, bugetul și dovada aplicării. Preferă controalele deja disponibile în infrastructură, cu oprire sigură și conservarea progresului. Nu extinde permisiuni, nu impune componente noi.

**Verificare minimă:** scenarii benigne aprobate cu date sintetice; confirmă refuzurile legitime, respectarea limitei și progresul permis, pe baza efectelor observabile. Nicio calificare nu este executată aici.

**Roadmap:** posibil criteriu în evaluările existente Execution Safety, Resource Manager și Tool Router; decizia aparține Project Control. Nu se emite mandat.

## Completări aprobate documentar M-090 — starea controalelor PROPOSED

Nu se creează PCR noi. Aprobarea documentară M-090 nu este aprobarea implementării sau validarea generală. PCR-001/005 rămân neschimbate. [M-090 report](https://github.com/IoanNatanael/nazera/issues/36#issuecomment-7681593210) · [M-090 documentary approval](https://github.com/IoanNatanael/nazera/issues/36#issuecomment-7681630939) · [M-091 executor report](https://github.com/IoanNatanael/nazera/issues/37#issuecomment-7681726163) · [M-091 final disposition](https://github.com/IoanNatanael/nazera/issues/37#issuecomment-7681822959).

| Recomandare | Incident / măsură preventivă | Responsabil / etapă / criteriu |
|---|---|---|
| PCR-002 | INC-002 și INC-001: verificarea precondițiilor, stării, supersedes și dovezii curente înainte de dispatch/reluare; recuperarea transferului fără duplicare. | PC/NEXUS înainte de dispatch sau schimbare; dependența neîndeplinită nu pornește consumatorul, rezultat tratat nu se redistribuie, reluare autorizată fără duplicare. |
| PCR-004 | INC-001/003/004: inventar probator verificabil; calificare cumulativă focalizată și comparabilitate de mediu; refolosirea probelor fără rerulare nejustificată. | Executor/evaluator/PC la livrare și calificare; identitate și acoperire manifest, delta și conservare, verificări dependente, aceeași reprezentare byte-exact, CI pe exactul candidat numai autorizat. |
| PCR-003 și PCR-006 | INC-005: capacitate și protecții efective, verificarea Free-only înainte de operațiuni cu efect, în special push care declanșează CI. | Operator/PC înainte de autorizare, executor la preflight; dovezi actuale acces/protecții/cost, mandat explicit, o singură execuție dacă aprobată, HOLD dacă necunoscut. |

**Actualizare datată — 14.12.2026 (ora României), M-091:** INC-003 și INC-004 RESOLVED strict pe candidatul cumulativ bfb79f52bd7c4764798cbd773d74c2fbbf78f079 / tree f3315cd8c52b538d2f2db080ec6ef0354e692c49. PC a confirmat CI 49172453117, attempt 1, 5/5 joburi success; Ubuntu și Windows câte 774 teste, 23/18/18 skip-uri, fără eșecuri/erori raportate; skip-urile nu sunt PASS. INC-005: precondiția costului îndeplinită pentru această singură execuție autorizată, main protection inactivă; cota gratuită rămasă nemăsurată, nicio autorizație generală de CI. INC-001 rămâne rezolvat strict pentru M-072; INC-002 rămâne OPEN, cauză NEXUS nedemonstrată. Acceptarea M-091 nu validează universal controalele preventive, nu certifică izolarea OS și nu autorizează runtime, RM-I4, I5/I6 sau Learning. [M-090 report](https://github.com/IoanNatanael/nazera/issues/36#issuecomment-7681593210) · [M-090 documentary approval](https://github.com/IoanNatanael/nazera/issues/36#issuecomment-7681630939) · [M-091 executor report](https://github.com/IoanNatanael/nazera/issues/37#issuecomment-7681726163) · [M-091 final disposition](https://github.com/IoanNatanael/nazera/issues/37#issuecomment-7681822959).

## Șablon de recomandare

### PCR-NNN — Titlu

- Problema observată și contextul:
- Dovezi disponibile și limitele lor:
- Riscul pentru NAZERA (demonstrat / plauzibil / neconfirmat):
- Principiul existent sau concluzia distinctă justificată:
- Recomandare preventivă, inclusiv alternativa cea mai simplă:
- Costuri de complexitate, resurse și intervenție umană:
- Implicații posibile asupra roadmapului (spre decizia Project Control):
- Responsabil / etapă relevantă:
- Verificare minimă propusă și criteriu de eficiență verificabil:
- Stare distinctă: PROPOSED / APPROVED / IMPLEMENTED / VALIDATED (cu referință și dată pentru tranziție):
- Referințe INC/LL:
- Decizia Project Control și data (dacă este comunicată):

Recomandările nu autorizează implementări, modificări de roadmap sau relaxarea limitelor de securitate. Distingem o propunere de o decizie acceptată.

## Istoric

- 0.1 — 2026-12-12: structură inițială.

- 0.2 — 2026-12-12: PCR-001, propunere documentară spre evaluare.

- 0.3 — 2026-12-12: PCR-002, propunere documentară spre evaluare.

- 0.4 — 2026-12-12: PCR-003, propunere documentară spre evaluare.

- 0.5 — 2026-12-12: PCR-004, propunere consolidată pentru LL-002-T–X.

- 0.6 — 2026-12-12: PCR-005, reutilizare și integrare înaintea reconstrucției.

- 0.7 — 2026-12-12: PCR-006, control efectiv al restricțiilor critice.

- 0.8 — 2026-12-14: completări PCR-002/003/004/006 și șablon, aprobate documentar prin M-090; controale PROPOSED, append M-091.

## Consolidare NZ-224 — Rev. 0.9, 23.12.2026
Toate măsurile rămân PROPOSED; nu autorizează implementare sau schimbare roadmap. Dovezi și limite: INCIDENT_REGISTER.md INC-006–009.
| PCR | Responsabil / etapă | Verificare minimă |
|---|---|---|
| 002/006 | PC/NEXUS înainte de dispatch | Agent, scope, contract, repo/SHA, efect, preflight și directive compatibile; refuz atomic fără efect; fără retry orb. |
| 003/006 | Executor/PC la blocaj integritate | Predicat exact și identitate CLI/policy; zero apeluri/efect la refuz; fără fallback nesigur, fără relaxare gate sau atribuire modelului. |
| 002/004 | PC/NEXUS la recuperare | Corelare original/attempt/ACK; zero replay/duplicate; măsoară întârzierea și intervenția; arhivare distinctă de ACK. |
| 004 | Evaluator/PC la calificare | Preflight guard/Node, negative controls, oracole intacte, FAIL/ERROR/NOT_RUN distincte, campanie cumulativă exactă autorizată; fără PASS agregat artificial. |
Costuri observate calitativ: reemitere, intervenții și întârziere; fără estimări inventate. Reutilizează mecanismele existente, fără infrastructură nouă implicită.

## Consolidare NZ-238 — Rev. 0.10, 23.12.2026
Controale PROPOSED, fără mandat de implementare. Dovezi și limite în registru NZ-238.
| PCR | Responsabil / etapă | Verificare minimă |
|---|---|---|
| 002/003/006 | PC înainte de dispatch | Rol, TEXT/CLI/engineering, mount-uri, refresh autorizat și pin exact; refuz fără efect; cotă locală distinctă de remote. |
| 004/006 | PC înainte/după relocare | Topologie Git, autoritate explicită, HEAD/status/registru worktree și hashuri neschimbate unde aplicabil, jurnal reversibil, canonice intacte. |
| 002/004 | PC la acceptare | Branch-only distinct de 40/40 artefacte verificate; zero livrare nu dovedește connector defect; reatribuire legitimă. |
| 004 | Reviewer/evaluator | Verifică shortcut metadata/label, remedii, poziții/lexic, suport și split leakage; loader exact și gold separat; fără calificare model implicită. |
| 004 | Executor înainte de suită | Schema/arity INSERT, campanii distincte, synthetic vs REAL; zero agregare artificială. |

## Consolidare NZ-249 — Rev. 0.11, 24.12.2026
PROPOSED exclusiv; fără aprobare de implementare sau schimbare roadmap.
| PCR | Responsabil / etapă | Verificare minimă |
|---|---|---|
| 002/004 | PC/NEXUS înainte de reluare bridge | Autoritate curentă și report original corelate; evaluați defer atomic al stale ca propunere, fără fals ACK/replay; testați cele două ordini de sosire și restart; măsurați timpul de eliberare a canalului. |
| 003/004 | Operator/evaluator la pilot local | Raportați attempted/valid/timeouts/errors/NOT_RUN, valid-only, cazuri comune și end-to-end; comparați numai profile timeout echivalente, hardware UNKNOWN dacă nemăsurat; respectați UNCERTAIN fără rerun. |
| 003/004 | Reviewer la acceptarea unei constatări AI | Păstrați commit fixat, cod relevant, finding și confirmare independentă; distingeți contribuția punctuală de calificarea modelului și de accesul la tools. |
Impact monetar și timp operațional nu au măsurători independente. Reutilizați mecanismele existente și păstrați recuperabilitatea, fără sistem nou implicit.

## Consolidare NZ-260 — Rev. 0.12, 24.12.2026
PROPOSED, fără mandat de implementare.
| PCR | Responsabil / etapă | Verificare minimă |
|---|---|---|
| 004 | Integrator/evaluator | Transfer exact și oracole originale pe cumulativ; diagnostic separat; trasă caller și fază efect; teste lock pre-admitere, commit incert și cleanup; fără SLA fizic dedus din busy timeout. |
| 003/006 | Arhitect/PC înainte de implementare | Verifică reprezentabilitatea autorității în schema și consumatorii reali, conservarea istoricului/contabilității; HOLD înainte de pregătire ireversibilă dacă prerequisite absent; review independent al alternativei. |

## Consolidare NZ-270 — Rev. 0.13, 24.12.2026
PROPOSED, fără mandat de implementare.
| PCR | Responsabil / etapă | Verificare minimă |
|---|---|---|
| 002/004 | PC la recuperare | Artefact exact și confirmare destinatar distincte; fără replay din stare-only UNCERTAIN. |
| 003/004/006 | Arhitect/evaluator | Eligibilitate reală pozitivă înainte de efect; oracle cu motiv exact și premise neconfundate; expected independent din bytes fixați. |
| 004 | Integrator | Preflight launcher, corpuri intrate, grupuri curate versus PASS observat; denials și cauze neconfirmate conservate; fără relaxare guard sau verdict NZ269 anticipat. |

## Consolidare NZ-277 — Rev. 0.14, 24.12.2026
PROPOSED, fără mandat de implementare.
| PCR | Responsabil / etapă | Verificare minimă |
|---|---|---|
| 002/003/006 | PC pre-dispatch | Rută ordinary vs engineering, broker scoped pentru GIT și refresh separat; refuz pre-effect fără bypass. |
| 004/006 | PC la timeout | Reconciliere quota/efect, identitate proces și descendenți, terminare/drain pozitiv; calls=0 și snapshot nume insuficiente; fără replay. |
| 004 | Evaluator Q0 | Obiect Git frozen exact, status workspace, metadata OS/tool; izolare/egress/runtime verificate separat sau HOLD. |

## Consolidare NZ-295 — Rev. 0.15, 24.12.2026
PROPOSED, fără mandat de implementare.
| PCR | Responsabil / etapă | Verificare minimă |
|---|---|---|
| 003/006 | PC pre-dispatch și contabilitate | Model exact în readiness, cap local/remote separat, tentative vs rezervări, estimator/pacing fără garanție TPM. |
| 002/004 | PC la supersedes | CLOSED live cu proveniență, UNCERTAIN istoric intact, ACK/import/execuție separate, fără replay. |
| 004 | Reviewer la acceptare engineering | Diff/readback exact, API contractual, metode distincte, transcript și exit separat, calificare independentă; fără generalizare din pilot. |
