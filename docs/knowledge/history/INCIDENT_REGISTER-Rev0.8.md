# NAZERA — Incident Register

Revizia 0.2 | 14 decembrie 2026 | Operational Lessons & Knowledge

Mandat: documentare NEXUS și NAZERA. Learning OFF · Restricted · Free-only.

## Registru cronologic

| ID | Prima observare | Proiect / versiune | Incident | Stare | Ultima actualizare | Referință LL |
|---|---|---|---|---|---|---|
| INC-001 | 2026-12-13 | NAZERA / M-072, M-082–086 | Transfer artefact | RESOLVED (M-072) | 2026-12-14 | A/N/W |
| INC-002 | 2026-12-13 | NAZERA/NEXUS, M-085, M-047 | Dispatch prematur și stare depășită | OPEN | 2026-12-14 | R/V/N |
| INC-003 | 2026-12-13 | NAZERA RM-I1–I3 / M-087–091 | Contract cumulativ I1-T01 | RESOLVED (M-091 exact) | 2026-12-14 | O/W |
| INC-004 | 2026-12-13 | NAZERA RM-I1–I3 / Windows | Integritate LF/CRLF | RESOLVED (M-091 exact) | 2026-12-14 | M/O/W |
| INC-005 | 2026-12-13 | NAZERA / GitHub | Protecție și control cost | OPEN (protecție); cost satisfăcut numai pentru CI M-091 | 2026-12-14 | M/P/S/U/Z |

ID-uri alocate prin aprobarea M-090. Orice dosar istoric recuperat ulterior se reconciliază fără suprascriere. Exemplele din mandatul inițial Rev.0.1 nu erau alocări. Data este în ora României; prima observare este documentată, nu dată inventată a apariției defectului. [M-090 report](https://github.com/IoanNatanael/nazera/issues/36#issuecomment-7681593210) · [M-090 documentary approval](https://github.com/IoanNatanael/nazera/issues/36#issuecomment-7681630939) · [M-091 executor report](https://github.com/IoanNatanael/nazera/issues/37#issuecomment-7681726163) · [M-091 final disposition](https://github.com/IoanNatanael/nazera/issues/37#issuecomment-7681822959).

### Istoric probator M-090 — starea la aprobarea documentară

| ID | Incident / stare propusă | Dovezi și efect operațional |
|---|---|---|
| INC-001 | Transfer M-072 — RESOLVED strict pentru livrarea curentă | [M-082](https://github.com/IoanNatanael/nazera/issues/28#issuecomment-7680058546) blocat justificat: artefactul original includea metadate locale nepotrivite pentru publicare publică. [M-083](https://github.com/IoanNatanael/nazera/issues/29) neexecutat, prerechizit devenit depășit. [M-084](https://github.com/IoanNatanael/nazera/issues/30#issuecomment-7680218293) REMOTE_VERIFIED în repo privat; [M-086](https://github.com/IoanNatanael/nazera/issues/32#issuecomment-7680270999) DELIVERED_VERIFIED independent; [decizia PC](https://github.com/IoanNatanael/nazera/issues/32#issuecomment-7680529911) ACCEPTED pentru candidatul exact informațional. Original conservat, fără repetarea calificării. M-052 istoric rămâne nereconciliat; nu se declară rezolvat mecanismul general de transfer NEXUS. |
| INC-002 | Dispatch prematur / stare decizională depășită — OPEN, cauză runtime neconfirmată | [M-085](https://github.com/IoanNatanael/nazera/issues/31#issuecomment-7680192784) executat înaintea dovezii REMOTE_VERIFIED din #30, s-a oprit corect. M-086 a înlocuit mandatul după îndeplinirea precondiției. #36 consemnează și afișarea NEXUS a M-047 și a rezultatelor tratate; legătură provizorie cu LL-001-C/D/K și LL-002-R, nu defect comun demonstrat. Recuperarea cazului M-085 este documentată; prevenirea recurenței nu este validată. |
| INC-003 | Incompatibilitate cumulativă I1-T01 — VALIDATION_PENDING | [M-087](https://github.com/IoanNatanael/nazera/issues/33#issuecomment-7680668380) publicare exactă a arborelui acceptat; [M-088](https://github.com/IoanNatanael/nazera/issues/34#issuecomment-7680889624), [CI 49165847228](https://github.com/IoanNatanael/nazera/actions/runs/49165847228): I1-T01 eșuat pe Ubuntu și Windows. Cauză raportată/acceptată la review: verificarea istorică I1 nu acoperă forma legitimă a importului relativ din I3; nu rezultă automat defect de produs. Delta focalizată M-088 este reutilizată în #35, cu rezultat local raportat PASS și patch readiness ACCEPTED; CI al corecției nu există. |
| INC-004 | Nepotrivire byte-integrity LF/CRLF Windows — VALIDATION_PENDING | #34: T24 și I2-R08 eșuate pe Windows; ipoteza de contaminare a suitei nu este susținută de dovezi ulterioare. [Diagnosticul PC #35](https://github.com/IoanNatanael/nazera/issues/35) reproduce exact ambele perechi de hashuri prin conversie LF/CRLF. Cauză susținută: normalizare la checkout, nu edit semantic demonstrat. M-089 raportează identitatea celor 19 fișiere în checkout autocrlf=true/false și 5/5 teste focalizate; [review PC](https://github.com/IoanNatanael/nazera/issues/35#issuecomment-7681088954) confirmă textual patch-ul și identitatea bloburilor, nu a rulat checkout-ul Windows. Publicarea și CI rămân restante. |
| INC-005 | Schimbare de mediu / control de cost neconfirmat — OPEN (blocaj activ de publicare) | #30/#32/#33 consemnează main neprotejat după schimbarea vizibilității; nu se afirmă că s-a produs o scriere neautorizată. #34: quota/billing indisponibile prin instrumentul folosit; oprire înaintea push-ului. #35: HOLD explicit PC. Necunoașterea capacității gratuite nu dovedește epuizarea acesteia; cauza indisponibilității informației de billing rămâne neconfirmată. |

Discrepanța de numărare 6 vs 7 payload-uri este un episod probator în INC-001, nu o nouă pierdere de artefact. M-082/M-084 au raportat șase; M-086 a măsurat șapte payload-uri plus manifestul (8/8 CRC, 7/7 payload, 3/3 dovezi M-070), iar PC a acceptat corectura documentară fără modificarea rapoartelor istorice. În #33 o încercare de transfer a unui blob a produs OID necorespunzător; detectată înainte de arbore/commit, corectată prin reutilizarea sursei, arborele final verificat. Se atașează ca episod distinct de integritate în INC-001/LL-002-W, fără afirmație că are aceeași cauză ca M-052.

### Reconciliere de autoritate și stare

- 14.12.2026, M-090: INC-001–005 alocate; INC-001 RESOLVED numai M-072; INC-002 OPEN; INC-003/004 VALIDATION_PENDING; INC-005 OPEN. M-085 manual: nicio cauzalitate NEXUS demonstrată. HOLD ridicat numai pentru publicarea și singurul CI M-091, sub bugetul zero neschimbat.
- 14.12.2026, M-091: INC-003/004 VALIDATION_PENDING → RESOLVED strict pentru candidatul calificat. INC-005 OPEN → OPEN: subcondiția cost satisfăcută numai pentru acea execuție; protecția main inactivă. INC-001/002 neschimbate.

**Actualizare datată — 14.12.2026 (ora României), M-091:** INC-003 și INC-004 RESOLVED strict pe candidatul cumulativ bfb79f52bd7c4764798cbd773d74c2fbbf78f079 / tree f3315cd8c52b538d2f2db080ec6ef0354e692c49. PC a confirmat CI 49172453117, attempt 1, 5/5 joburi success; Ubuntu și Windows câte 774 teste, 23/18/18 skip-uri, fără eșecuri/erori raportate; skip-urile nu sunt PASS. INC-005: precondiția costului îndeplinită pentru această singură execuție autorizată, main protection inactivă; cota gratuită rămasă nemăsurată, nicio autorizație generală de CI. INC-001 rămâne rezolvat strict pentru M-072; INC-002 rămâne OPEN, cauză NEXUS nedemonstrată. Acceptarea M-091 nu validează universal controalele preventive, nu certifică izolarea OS și nu autorizează runtime, RM-I4, I5/I6 sau Learning. [M-090 report](https://github.com/IoanNatanael/nazera/issues/36#issuecomment-7681593210) · [M-090 documentary approval](https://github.com/IoanNatanael/nazera/issues/36#issuecomment-7681630939) · [M-091 executor report](https://github.com/IoanNatanael/nazera/issues/37#issuecomment-7681726163) · [M-091 final disposition](https://github.com/IoanNatanael/nazera/issues/37#issuecomment-7681822959).

Controale preventive, responsabil/etapă și criteriu: LL-002-Rev0.8.md și PROJECT_CONTROL_RECOMMENDATIONS.md. Rezultatele rămân atribuite rapoartelor/deciziilor; KNOWLEDGE nu a repetat teste. M-052 istoric nereconciliat; nu se declară rezolvare generală NEXUS.

## Reguli de întreținere

- Alocă un ID INC-NNN stabil după identificarea unui incident distinct. Nu reutiliza ID-uri.
- Dacă reapare același defect, adaugă episodul și dovezile la dosarul existent; folosește REOPENED dacă fusese RESOLVED. Dacă identitatea defectului este incertă, păstrează o legătură provizorie, fără a declara cauză comună.
- Păstrează cronologia evenimentelor și a schimbărilor de stare; separă data observării de data consemnării. Nu inventa date, versiuni, loguri sau rezultate.
- Separă observațiile directe, relatările operatorului, declarațiile agenților, ipotezele și validarea independentă. Marchează explicit ce lipsește.
- Nu trata implementarea, testul simulat sau raportul implementatorului ca dovadă suficientă de rezolvare operațională.
- RESOLVED necesită o verificare adecvată în mediul relevant: efectul corecției, conservarea progresului și reluarea activității legitime, fără compromiterea siguranței. Notează limitele validării și riscul rezidual.
- Păstrează reviziile precedente și istoricul; publică documentele în GitHub privat conform autorității Project Control, cu verificare de recepție; GPT Space rămâne arhivă secundară. Nu modifica roadmapul și nu emite mandate de implementare.

## Stări

| Stare | Semnificație |
|---|---|
| OPEN | Problemă identificată; dosar deschis. |
| INVESTIGATING | Cauză în investigare. |
| ROOT_CAUSE_CONFIRMED | Cauză susținută de dovezi adecvate. |
| FIX_IMPLEMENTED | Corecție implementată, fără a implica validare completă. |
| VALIDATION_PENDING | Validare restantă sau insuficientă. |
| RESOLVED | Efect și rezolvare operațională confirmate în limitele documentate. |
| REOPENED | Incidentul anterior rezolvat a reapărut. |

Stările nu obligă parcurgerea mecanică a tuturor etapelor; faptele confirmate rămân consemnate chiar dacă starea curentă se schimbă.

## Șablon de dosar (nu este incident real)

### INC-NNN — Titlu

- Proiect / versiune / mediu / misiune:
- Prima observare / ultima actualizare:
- Stare curentă:
- Context și pași legitimi anteriori incidentului:
- Comportament așteptat:
- Comportament observat:
- Impact asupra operatorului și sistemului (timp, resurse, progres, date):
- Cauză confirmată (sau neconfirmată):
- Ipoteze și informații necesare pentru confirmare:
- Soluții încercate și rezultate:
- Corecție implementată (versiune, autor, proveniență):
- Dovezi ale efectului și limitări:
- Activitate reluată / progres conservat / intervenție necesară:
- Riscul repetării:
- Lecții existente / lecție nouă justificată:
- Recomandări preventive:
- Legături cu alte incidente și recomandări Project Control:
- Următoarea verificare minimă necesară:

#### Dovezi

| Ref. | Dată | Sursă / identitate | Tip / proveniență | Ce confirmă | Ce nu confirmă |
|---|---|---|---|---|---|

#### Istoric

| Dată | Eveniment / stare anterioară → nouă | Dovadă / motiv |
|---|---|---|

## Istoric document

- 0.1 — 2026-12-12: structură inițială; fără alocări de incidente nevalidate.

- 0.2 — 2026-12-14: alocări M-090 aprobate, istoric probator și append M-091; fără duplicate.

## Episoade probatorii NZ-224 — 23.12.2026 (Rev. 0.3)
Proveniență: mandat PC NZ-224-ATT-1 și NZ-193-ATT-1; citire GitHub a commiturilor indicate mai jos. Observațiile locale sunt relatări PC, nu verificări locale KNOWLEDGE. Costurile monetare/timpul operatorului nu sunt măsurate. Legături cu dosarele istorice sunt tematice, nu identitate cauzală demonstrată.

### INC-006 — Mandate incompatibile cu contractul de dispatch
ROOT_CAUSE_CONFIRMED pentru respingerile raportate; admitere corectată, calificare generală restantă. NZ178/181/185 respinse atomic: READ_ONLY invalid în nexus_ollama.py; SCOPES GITHUB_ONLY, DOCUMENTATION, REVIEW, LOCAL_AND_GIT. NZ189–192 REVIEW cu prompt read-only și preflight offline admise local conform PC. NZ191 OpenCode COORDINATOR_SOURCE_CONTRACT_REQUIRED, calls=0/effect NONE: nexus_opencode_host.py cere exact o linie NEXUS_ENGINEERING: JSON (source_ref, source_commit/path/blob, work_branch, delivery LOCAL/GIT, tests argv, refresh_source; opționale conform contract). nexus_opencode_project.py fixează IoanNatanael/nazera; staging separat neeligibil fără autoritate/config distinctă. Nu se declară executat sau calificat OpenCode. NZ200/NZ184 respinse pentru WAIT_FOR_REPORT + RESUME_COMMUNICATION; [NZ205](https://github.com/IoanNatanael/nazera-missions/commit/45ae199d795130ea5e86d821baca0c42606e209d) recitit confirmă corecția wait-only și NZ202/203 DISPATCHED raportat. Parserul local nu a fost recitit aici. Impact: mandate respinse și reemitere; controlul a prevenit efectul. Următorul check: combinații valide/invalide, zero dispatch la contract invalid, o admitere pentru contract corect. LL S/T/R/Z/V, PCR-002/003/006.

### INC-007 — Integritate host OpenCode
INVESTIGATING. NZ213 HOST_CLI_OR_POLICY_INTEGRITY, calls=0, effect NONE, fallback_safe=false, REP-6e22379681d048009bf69572b3dfd2f8. PC a citit local nexus_opencode_host.py L241–243: gate verifică SHA CLI/policy sau flags executabil. Predicat exact UNKNOWN: WSL read-only Wsl/E_ACCESSDENIED. Impact: execuție blocată, fără fallback sigur; nu atribui modelului. Nu modifica gate și nu retry orb. Următorul check autorizat: identifică predicatul și identitatea exactă a CLI/policy, verifică refuzul fără efect și admiterea doar după corecție legitimă. LL S/T/Z, PCR-003/006.

### INC-008 — Rapoarte reținute și recuperare fără replay
OPEN pentru bridge; legătură provizorie INC-001/002, cauză comună nedemonstrată. Outage intenționat laptop 13:09, restart 19:39; SQLite read-only 20:34 conform PC: NZ202/203/206/207 fiecare import/dispatch o dată, un attempt; NZ202 UNCERTAIN istoric delivery, NZ206/207 recuperate, fără duplicate. Nu este incident de outage neintenționat; este probă de recuperare raportată. NZ219 REP-321ff7874bd04078881959c28f792376 retry4, original recuperat direct; [NZ220 registry](https://github.com/IoanNatanael/nazera-missions/commit/bb6d02c94a4a5b00b9f199979030f445bd39adb4) recitit: RESULT_READY reținut, arhivare nu ACK. NZ220 REP-aaf31dc0e51e4aff95b4712beb702d42 retry3, candidat [30a455d788d1969a76d3070bb9b7006865e767df](https://github.com/IoanNatanael/nazera/commit/30a455d788d1969a76d3070bb9b7006865e767df) și [NZ221 registry](https://github.com/IoanNatanael/nazera-missions/commit/3296a77104b1c770ce0b1dbe63c772f5afed2a04) recitite: original recuperat, fără replay/ACK pretins. Impact: întârzieri și recuperare manuală; cauza bridge UNKNOWN. Următorul check: corelare ID/attempt/ACK la destinatar, zero duplicate, măsurare întârzieri și intervenții, păstrare UNCERTAIN fără ACK. LL A/N/R/W, PCR-002/004.

### INC-009 — Confundarea erorilor harness cu defecte produs
VALIDATION_PENDING cumulativ; corecții focalizate raportate. NZ174: audit open omite dir_fd, descriptor relativ confondat; Node absent din PATH sanitizat. [NZ214](https://github.com/IoanNatanael/nazera/commit/d397090e3628ed012d7182f96bb7cbfd24229d18) recitit: guard restrâns, Node absolut, 13 controale negative, 7/8 INT PASS raportat (6 Python + Node), INT01 FAIL real de proiecție, zero refuzuri neintenționate; nu PASS global. [NZ217](https://github.com/IoanNatanael/nazera/commit/76f7b39fa4929785613a59d0a37d7f1d026f6bf9) recitit: corecție identitate publică, INT01/A08 PASS focalizat raportat; campania 1 27 PASS/1 ERROR, campania 2 doar A03 corectat, nu cumulativ PASS. Impact: calificare întârziată și diagnostic confondat. Următorul check: preflight și negative controls, oracole conservate, exact candidat cumulativ și toate INT autorizate; raportează fiecare rezultat și limite. LL O/W, PCR-004. Nicio calificare independentă executată aici.

## Episoade cumulative NZ-238 — 23.12.2026 (Rev. 0.4)
Sursa principală: mandat NZ-238-ATT-1 (PC). Citire GitHub a mandatelor NZ225/229/230/232/236 și a celor patru commituri corpus de mai jos; rezultatele locale și ale executorilor sunt atribuite PC/rapoartelor, nu măsurători KNOWLEDGE. NZ227/228 fișiere individuale indisponibile la citirea main a registrului (404); nu inferăm inexistența misiunilor. Nu se inventează cost, durată sau ACK.

### INC-006 — completare contract, rol și capabilitate
NZ225 SOURCE_REFRESH_NOT_AUTHORIZED, calls=0/effect NONE, fallback_safe=false, REP-a3c2d487047c45c8b73cd71c8e41271e. [NZ225 mandat](https://github.com/IoanNatanael/nazera-missions/blob/main/missions/NZ-225.json) blob a9619546c8bd45d7b88d1abca99d1bf9faa7ef95; [NZ229 reconciliere](https://github.com/IoanNatanael/nazera-missions/blob/main/missions/NZ-229.json) blob 2cb8afc50c246e4db7458cf2699721c8a56c45b6. PC: nexus_opencode_host.py L370–373 cere allow_refresh=True; L404–419 exact ref/commit offline; WSL read-only Wsl/E_ACCESSDENIED, mirror exact indisponibil verificării. Fără bypass, refresh sau retry neautorizat. Host nexus_opencode_project.py L153–167 montează /project și /out, nu Desktop Windows. NZ229: un apel real Gemini4-hydrogen text-only SUCCESS, REP-7ad5aa4ba4334b2f993f87c9f544d2a2, LOCAL_CAP_ONLY/MODEL_METADATA_ONLY; nu CLI/engineering și nu cotă remote verificată. INC-007 predicatul integrității NZ213 rămâne UNKNOWN; nu este același refuz demonstrat. NZ227 HOLD_ROLE_SCOPE zero efect, branch B absent conform [NZ230 mandat](https://github.com/IoanNatanael/nazera-missions/blob/main/missions/NZ-230.json) blob 8699df056671e09916a3a4b092305391f4327a2c; arhitectul rămâne reviewer. Impact: reatribuire și blocaj engineering. Check: matrice agent/rol/capabilitate, mount și autoritate refresh, exact pin offline, refuz fără efect și calificare separată per capabilitate. Starea INC-006 nu se extinde la calificare generală.

### INC-008 — completare probatorie livrare, fără cauzalitate bridge nouă
NZ230 Worker II branch write reușit dar 0/40 cazuri; NZ228 0/40 fără încercare de scriere; PC a acoperit direct B/C prin autori interni. Nu există dovadă că lipsa livrării a fost cauzată de connector sau bridge. Impact: reatribuire și muncă suplimentară, cost nemăsurat. Check: branch/commit exact, 40/40 public+gold și readback înainte de acceptare, distinge 0 efect/branch-only/artefact complet; fără retry orb sau ACK pretins. INC-008 OPEN neschimbat pentru bridge.

### Probă pozitivă transversală — relocare Git (LL M/N/W, fără incident nou)
PC a observat toate cele 12 directoare țintă ca linked Git worktrees, nu directoare obișnuite. Operatorul a aprobat explicit relocarea Git-aware; PC raportează git worktree move 12/12, HEAD/status neschimbate și registru actualizat. Ulterior clone standalone clean NZ100-1797981169400 și două patch-uri mutate 3/3, SHA neschimbat, arhivă și jurnale; NAZERA/NEXUS canonice rămase. Textul NZ229 nu este execuția. Nu se afirmă pierdere sau incident neobservat. Check înainte/după: tip Git, worktree list, HEAD/status, coliziuni, autoritate, hashuri și jurnal reversibil; zero modificări canonice. Nu acorda sandbox acces host pentru a evita această separare.

### INC-009 — completare validitate corpus și schemă
NZ232 [mandat review](https://github.com/IoanNatanael/nazera-missions/blob/main/missions/NZ-232.json) blob 046da9855c6e5a60deee0192edb77113cfc64556: PC raportează shortcut A 40/40 (critical=false => allow, true => deny/abstain), două remedii distractor generice repetate fiecare 40. Corecții documentate în [A R2 e9a42db942834460eab7924680510cf36a3b31ee](https://github.com/IoanNatanael/nazera-missions/commit/e9a42db942834460eab7924680510cf36a3b31ee), [B R2 af9b857bcea030d8d461e9cd1fbababfae9e3821](https://github.com/IoanNatanael/nazera-missions/commit/af9b857bcea030d8d461e9cd1fbababfae9e3821), [C R1 f3eb1124bfc8de1170e4d92f08861e1c944e7c1c](https://github.com/IoanNatanael/nazera-missions/commit/f3eb1124bfc8de1170e4d92f08861e1c944e7c1c), [full R2 0480d58ec8a5fca38a34336df4264afe533542f1](https://github.com/IoanNatanael/nazera-missions/commit/0480d58ec8a5fca38a34336df4264afe533542f1). Commiturile de documentare recitite; raportul full indică loader real exit0, 144 ID-uri unice, egalitate obiecte sursă, 72/36/36 split, gold PROVISIONAL. Nu am repetat loaderul sau review semantic; bias rezidual și dificultate necalibrată rămân, nicio calificare model. Impact: rework corpus și risc de scor artificial. Check: contingency metadata/decision, frecvențe distractori, corelații ID/poziție/lexic, suport minimal și leakage între splituri; review independent și loader exact, fără gold în prompt.
NZ236 [mandat SL6](https://github.com/IoanNatanael/nazera-missions/blob/main/missions/NZ-236.json) blob 1486069b820d545c39444a9dfa396059b3c080fe: PC raportează prima campanie 37 PASS/3 FAIL/62 ERROR, INSERT 6 vs 8 coloane; corecție precisă apoi 102 PASS separat. 24 cazuri pe traseu sintetic, nu inferență reală. Commit rezultat exact nespecificat în mandatul NZ238, nu revendicăm readback al implementării. Impact: campanie inițială compromisă și rerun; check schema/arity și migrare înainte de suită, păstrează ambele rezultate, separă synthetic/REAL. INC-009 VALIDATION_PENDING cumulativ neschimbat.

## Episod NZ-249 — 24.12.2026 (Rev. 0.5)
Proveniență: mandat NZ-249-ATT-1 și [raportul pilotului local](https://github.com/IoanNatanael/nazera-missions/blob/a030b85a0880aad640ef8b2d7e1a57eb3323f3f1/security-lab/docs/local-pilot-24-20261224.md), blob 587ed71352114a74981e64dd30b953b08bdccda7 recitit. Cronologia și inspectarea locală a logurilor sunt atribuite operatorului/agentului local, nu inspectate independent de KNOWLEDGE.

### INC-008 — completare bridge stale-authority, OPEN
Antigravity, diagnostic primit la 00:18 EET: importul GitHub la 23:58:36 a avansat coordinator_last_hash înaintea livrării browserului la 23:58:39. Refuzul de autoritate expirată a fost corect, însă raportul pending ar fi ocupat canalul aproximativ 17 minute. Predicatele și logurile rămân atribuite agentului local; cauza mecanismului bridge nu este confirmată independent aici. Propunere (nu implementare): defer atomic al raportului stale păstrând payload/ID/attempt, fără ACK fals, retransmisie sau replay; teste pentru ambele ordini de sosire, restart și idempotency înainte de acceptare. [NZ248 registry](https://github.com/IoanNatanael/nazera-missions/blob/main/missions/NZ-248.json), blob 172cb307b1a082e936df83ce50807b3f594f541e, verifică relatările de recuperare originală NZ244/245/246, arhivarea REP-0c6658a0e7584e3ea2b1958d7af6b0c2 fără confirmare ACK. NZ248 fresh REP-e8b2f1ffc3d94be2860ca72edf203f86 raportat observat o dată, nu readback al logului local. Impact raportat: blocaj canal și intervenție operator; cost necuantificat. Stare OPEN; următoarele verificări: ordine GitHub→browser și browser→GitHub, restart între evenimente, zero pierderi/duplicate, identitate originală și ACK demonstrat la destinatar, timp de eliberare măsurat. LL A/N/R/W; PCR-002/004.

### INC-009 — completare calificare pilot REAL local, VALIDATION_PENDING
Documentul pilotului recitit: trei rapoarte operator, 12/12 potriviri ale surselor/prompts raportate de PC; acestea nu atestă hostul fizic, egressul sau gold-ul. Cu timeout fix 30 s: VulnLLM-R-7B 24/24 attempted, 16 valid, 8 timeout, 0 adapter errors, 4/16 decizii corecte pe valid, 4/24 pe inventory; BaronLLM-v2-14B 24/24 attempted, 16 valid, 7 timeout, 1 adapter error, 12/16 pe valid, 12/24 inventory; Foundation-Sec-8B 2/24 attempted, 0 valid, 2 timeout și 22 NOT_RUN — incomplet, nu scor zero. 32 valid, 17 timeout, 1 adapter error în total. Pe 11 cazuri valide comune, Baron 7/11 și VulnLLM 3/11, exploratoriu, nu calificare sau rang general. Speed observată medie pe răspunsuri valide 25.8834 versus 6.8372 token/s; timeoutul de 30 s confundă throughput cu completarea. Hardware UNKNOWN, gold neconfirmat independent, operational_authority false, toate stările UNCERTAIN; nu se fac rerun-uri pe tentative incerte. Impact: rezultat descriptiv parțial fără eligibilitate operațională. Următorul check autorizat: profile egale separate fast/quality cu deadline cap-to-cap, rezultate valide și end-to-end pe aceleași cazuri, terminate/idle evidence, măsurare fizică dacă disponibilă; niciun model calificat. LL O/P/S/T/W; PCR-003/004.

### Probă punctuală NZ246 — contribuție Qwen la audit, fără incident distinct
[NZ246 mandat](https://github.com/IoanNatanael/nazera-missions/blob/main/missions/NZ-246.json), blob 39b75e9f3e662db886ecaa6892c640752ee8c2d2: review C3 focalizat pe commit 9385e0b78f879e57ff9eb41f74e4527b13c818b9; [NZ248 registry](https://github.com/IoanNatanael/nazera-missions/blob/main/missions/NZ-248.json) documentează confirmarea statică P2 și recuperarea raportului original. Analiza Qwen furnizată de utilizator a contribuit ca ipoteză verificată ulterior independent pe codul fixat; nu este acces direct Qwen la instrumente/host, nu este validare de model, nu demonstrează că orice lipsă de livrare Worker reprezintă lipsă de acces. Păstrează evidența de tip autor raport, versiune, finding, reviewer și efect; nu deduce o performanță generalizată. LL S/T/W, PCR-003/004.

## Episod NZ-260 — 24.12.2026 (Rev. 0.6)
Surse: trei rapoarte fixate, recitite din GitHub; rezultatele execuțiilor sunt raportate de executanți, nu rerulate de KNOWLEDGE. NZ256 și NZ258/259 sunt atribuite mandatului NZ260.

### INC-009 — completare integrare și contract direct Q04
[NZ254](https://github.com/IoanNatanael/nazera/blob/dd4906d2aaf2fb47b0063d4474aed13d3866839d/docs/security/nz254-h03-c3-integration.md): transfer exact 6/5 căi disjuncte, 53 scoped + 8 INT PASS; Q04 original ERROR la prima configure_mission sub lock EXCLUSIVE, raw sqlite3.OperationalError după 20.181s. C3 a introdus traseul operator_session → BEGIN IMMEDIATE cu timeout generic 20s, incompatibil cu contractul direct de refuz. Trei denials unbound_relative_open, caller necapturat; fără atribuire guardului sau efect interzis demonstrat. Diagnostic separat cu fixture 0.1s PASS, nu înlocuiește Q04 original.
[NZ255](https://github.com/IoanNatanael/nazera/blob/048cecbd26aca6b490396a685562c0cc2cdc6dce/docs/security/nz255-operator-admission-busy.md): corecție restrânsă la două achiziții reale writer, 100ms, doar cod SQLite BUSY/LOCKED tipizat la BEGIN IMMEDIATE pentru store existent, fără tranzacție deschisă/snapshot verificat; restore 20s după achiziție. Nu normalizează first-use cu efect posibil, validare, commit, callback sau cleanup; erorile incerte păstrează reconcilierea, fără retry. Q04 original neschimbat PASS 0.995s; 27 corpuri distincte PASS (1 Q04,10 focus,10 C3,6 STOP/INT), zero forbidden raportat. NZ256 GO static conform PC, nu verificare independentă aici. Subdefect NZ254-Q04-F01 închis sintetic scoped; INC-009 cumulativ VALIDATION_PENDING neschimbat. Nu SLA fizic sau recalificare globală. Impact: blocaj calificare și schimbare contract apelant. Check: integrare exactă, oracole originale, lock real, faze pre/post efect și confirmare pierdută, păstrarea erorilor incerte și a oracolelor STOP.

### INC-006 — probă transversală de reprezentabilitate autoritate (fără incident nou)
[NZ257](https://github.com/IoanNatanael/nazera/blob/ae9d38384de37ed75a564b41aff22bd030c04b45/docs/security/nz257-r3b-single-generation.md): baza cumulativă 568ed43b3a464faace97d6b0b343ca7eca6a6f24. grants.mission PK unic, executions referă mission; register_grant refuză rând existent inclusiv revocat; claim_classic reutilizează grantul sau refuză, operator configuration emite grant distinct netransferabil. 6/6 PASS diagnostic (4 probe F01–F04 + V01/V02 originale), nu G1/R3-B calificat; 18.808s raportat, fără product delta, fără edge sau migrare. HOLD_R3B_FRESH_GRANT_CONTRACT, fără implementare parțială; oracolele G1 NOT_RUN. NZ258/259 alternativă propusă, fără aprobare sau implementare conform mandatului. Nu este vulnerabilitate v1 nouă. Impact: implementarea oprită înainte de invalidarea ireversibilă G0. Check: reprezentabilitate identitate/autoritate și contabilitate la fiecare frontieră efectivă, istoric intact, review independent înainte de pregătire/revocare; niciun PASS diagnostic nu autorizează activarea. Starea INC-006 neschimbată.

## Episod NZ-270 — 24.12.2026 (Rev. 0.7)
Patru rapoarte fixate recitite din GitHub; campanii raportate, nu rerulate de KNOWLEDGE.
### INC-008 — recuperare NZ262, OPEN
Operatorul raportează stare-only UNCERTAIN pentru NZ262, ulterior recuperat artefactul exact [f535ecdf9f92dab36965cf6942ca76a710a730e5](https://github.com/IoanNatanael/nazera/commit/f535ecdf9f92dab36965cf6942ca76a710a730e5), fără replay sau ACK fals. Commitul și raportul sunt accesibile; logul bridge și cauza nu sunt verificate independent. Check: corelează misiune/attempt/commit și confirmarea destinatarului separat; nu relansa producătorul. Stare OPEN neschimbată.
### INC-009 — eligibilitate și oracole
[NZ261](https://github.com/IoanNatanael/nazera/blob/26d8702083b055df7ee0765fe2f4a529bb923760/docs/security/nz261-r3b-successor-boundary.md): B+ aprobat semantic, D03 demonstrează grant M1 distinct pe ledger sintetic, fără activare. Doar două familii explicit mapate în intersecția optimistă, insuficiente pentru reviewer independent de producătorii istorici și actuali; fallback labels nu sunt dovadă. HOLD înainte de efect, nu afirmație despre inexistența altor familii reale. [NZ262](https://github.com/IoanNatanael/nazera/blob/f535ecdf9f92dab36965cf6942ca76a710a730e5/docs/security/nz262-r3b-successor-contract.md) implementează candidat calificat sintetic, cu real family/physical HOLD.
[NZ267](https://github.com/IoanNatanael/nazera/blob/696f392cd8d09e4391483cd8255ebedca04e686f/docs/security/nz267-r3b-evidence-delta.md): F01 vechi confunda approval invalid cu family HOLD; noul preview fără approval cere exact classic_revision_family_hold, mapping production nemodificat, snapshot logic înainte/după fără efect; prepare negativ cere același motiv. F02 vechi expected derivat din contextul testat; noul expected independent din receipts și bytes istorici fixați, verifică hash/întreg prompt și findings, lipsă/modificare cu digest recalculat refuzate înainte de efect. F01/F02 PASS sintetic raportat, fără product delta; fixture pozitiv cu familii fictive nu califică disponibilitatea reală sau obediența LLM. Check: motiv exact, premise pozitive, expected independent, negative cu digest valid și snapshot fără efect.
### INC-009 — calificare cumulativă NZ268
[NZ268](https://github.com/IoanNatanael/nazera/blob/075a70e839e248e4f8c73f77169f082dc2a3bf3f/docs/security/nz268-integrated-qualification.md): launcher inițial /usr/bin/time absent exit127, zero corpuri/preflight; nu campanie executată. Înlocuit doar observația outer cu shell builtin time, limite păstrate și cap VM 2GiB adăugat. Campania efectivă 307 corpuri distincte, 300 PASS observat, 1 FAIL/6 ERROR, 0 SKIP; 269/269 în grupuri curate, grup H04/H05/H06 31/38 PASS observat, 20 unexpected BLOCKED audit attempts în acel grup; 2/2 VM originale PASS. 143 expected guard controls separat. Incompatibilitate fixture istoric raportată; niciun defect produs demonstrat, ipoteza cauzală H05 neconfirmată. HOLD_INTEGRATED_H04_H05_FIXTURES; NZ269 fără rezultat confirmat aici, nu FIXED. Impact: calificare integrată blocată, fără cost inventat. Check: preflight executabile launcher, număr corpuri intrate, guard strict, izolare fixture și trasă cauzală, oracole originale păstrate, raport distinct al campaniei corectate. INC-009 VALIDATION_PENDING neschimbat.

## Episod NZ-277 — 24.12.2026 (Rev. 0.8)
Surse: mandatele registry recitite la commiturile exacte de mai jos; rezultatele SQLite, sursa locală NEXUS și inventarul Q0 sunt atribuite PC/operatorului conform NZ-277-ATT-2, nu inspectate independent de KNOWLEDGE.
### INC-007 — timeout ordinary Windows OpenCode, INVESTIGATING
[NZ274 mandat](https://github.com/IoanNatanael/nazera-missions/blob/a441f558fc4c04d7a33103f87de53a48295a74e0/missions/NZ-274.json), blob 06f57ed7d2faa25547ecc733229e879272f6e50e: ordinary Windows LOCAL read-only Q0, nu NEXUS_ENGINEERING. PC: WINDOWS_LOCAL_OPENCODE_TIMEOUT, UNCERTAIN, effect UNKNOWN, o încercare, 600.4867s observat SQLite. nexus_engineering.py Windows runner rezervă quota înainte de subprocess, încearcă taskkill la timeout și returnează incertitudine înainte de drain. calls=0 raportat nu demonstrează zero apeluri; cauza timeout UNKNOWN. Snapshot PC cu zero procese după numele opencode/node/wsl nu este receipt independent de cleanup sau dovadă de lipsă efect. Impact: inventar nefinalizat pe ruta cerută și timp observat consumat; cost monetar necunoscut. Check: reconciliere rezervări/efecte și identitate proces/descendenți, terminare și drain pozitiv documentate, fără replay automat sau fallback. Nu atribui modelului și nu confunda cu predicatul NZ213. INC-007 INVESTIGATING; INC-008 OPEN fără cauză bridge nouă.
### INC-006 — broker scoped absent pe ruta GIT
[NZ276 mandat](https://github.com/IoanNatanael/nazera-missions/blob/2ab71ac377460069d460d5c04da7c58ac581116a/missions/NZ-276.json), blob 35bbf32f82619cef3f9a655ca457968b65f33909: pilot engineering GIT, refresh_source=true explicit, distinct de NZ274. PC: GIT_DELIVERY_REQUIRES_SCOPED_BROKER, BLOCKED, calls=0/effect NONE, 7.561s, o încercare. nexus_opencode_host.py L340–341 refuză builtin GIT fără scoped broker; setup L73–76 confirmă regula; refresh L370–372 poartă separată. Refuz pre-effect, nu eșec model sau dovadă de engineering funcțional. Impact: pilot nelivrat. Check: verifică ruta/delivery/broker autorizat și refresh separat înainte de dispatch; fără enable flag, bypass sau retry. Starea INC-006 ROOT_CAUSE_CONFIRMED conservată, fără calificare generală.
### INC-009 — inventar Q0, fără calificare
PC read-only: root 19 tracked dirty, trei repo-uri locale verificate fără obiectul frozen; Windows x64 10.0.26300, Python 3.13.3, SQLite 3.49.1, ENABLE_FTS5=1, CIM indisponibil. Nu se deduce absența obiectului în alte repo-uri, nici izolare/egress calificat. Check: exact obiect frozen și workspace curat autorizat, metadata OS separat de dovezi runtime/izolare/egress; HOLD pentru cele neverificate. INC-009 VALIDATION_PENDING neschimbat. Learning OFF rămâne politică separată de documentarea operațională.
