NEXUS v0.12.0 — NX-E7 / Final offline release candidate
CCO-01–08 + NX-E1–E7 — livrare cumulativa privata

DISPOZITIE: READY_FOR_CONTROLLED_LOCAL_VALIDATION / NOT_OPERATIONALLY_QUALIFIED.
Acesta este ultimul increment offline planificat, NU un release operational acceptat.
NX-E7 nu instaleaza OpenCode, nu modifica routerul si nu activeaza furnizori.
Nu exista inca dovada executiei independente de Codex.

1. INSTALARE SI INTEGRITATE
Opreste Autopilot, inchide NEXUS, pastreaza backup al sursei si al datelor utilizatorului.
Verifica SHA-256 al ZIP-ului comunicat separat. Extrage intr-un director temporar,
NU direct peste aplicatie. In acel director ruleaza:
  py -3 nexus_patch_check.py --installed-root "C:\cale\nexus-v0.1"
Rezultatul LISTED_FILES_COMPATIBLE indica numai ca fisierele din manifest sunt
actuale, noi sau corespund unui hash cunoscut din baza/incrementurile anterioare.
REVIEW_REQUIRED: nu suprascrie; verifica fisierul indicat si conserva modificarile locale.
Manifestul NX_E7_MANIFEST.json este cel curent; cele vechi sunt istorice.
Verificatorul nu copiaza fisiere, nu scrie in DB si nu lanseaza aplicatia. Verificarea
nu este o semnatura de autenticitate si nu inspecteaza fisierele din afara manifestului.
Nu reprezinta garantie de compatibilitate a intregii instalatii. Nu folosi un folder
necunoscut drept destinatie; confirma ca este sursa instalatiei reale.
Dupa preflight si backup, copiaza manual fisierele patch-ului in radacina sursei.
Browser Bridge nu a fost modificat; nu este necesar reload numai din cauza patch-ului.

2. VERIFICARE LOCALA, FARA APELURI API
Din radacina instalatiei, cu Autopilot oprit:
  py -3 nexus_provider_readiness.py
  py -3 nexus_executor_fixture.py
  py -3 nexus_provider_probe.py --budget-status
Inventarul nu demonstreaza acces la model sau competenta operationala. Statusul
bugetului este local si poate arata ca nu exista un lot autorizat. Nicio comanda
anterioara nu solicita un raspuns de la furnizor. Verifica pornirea interfetei Windows,
Setari > Creier & Executanti > Alternative, si pastrarea configuratiei locale.

3. PRIMA PROBA REALA GEMINI, DOAR OPTIONAL SI AUTORIZATA
Urmeaza NX_E4_README.txt (acesta inlocuieste comenzile vechi din NX-E1/NX-E3).
Confirma in AI Studio disponibilitatea modelului, proiectul gratuit fara billing,
cota ramasa reala si rezerva NAZERA. Cheia ramane local in mediu; nu o copia in chat.
Autorizeaza un lot de o singura incercare. Ruleaza o singura proba coding-fixture
cu valori reale; fara retry automat. O eroare consuma unitatea locala.
Conserva statusul, modelul, scorul, hashul, durata si consumul raportat (daca exista),
fara cheie sau cod privat. STATIC_PASS inseamna doar calificare statica a fixture-ului.
Nu demonstreaza ca Gemini editeaza fisiere sau executa teste, nici gratuitatea.

4. OPENCode SI INDEPENDENTA DE CODEX — GATE REAL RESTANT
NX-E2_README.txt descrie fixture-ul sintetic independent. Inaintea oricarei
calificari reale, operatorul confirma manual instalarea, modelul, costul,
izolarea OS si permisiunile. Nu acorda acces la repo-ul NAZERA sau chei suplimentare.
In aceasta serie nu a fost construit un adaptor operational OpenCode.
Evaluarea manuala a unui raspuns foloseste nexus_executor_fixture.py --grade
si numai fisiere sintetice. Un scor 5/5 nu dovedeste executia tehnica.
Pentru acceptarea viitoare a unui executant alternativ sunt necesare dovezi reale
separate de citire, modificare controlata, testare si artefact verificat pe un proiect
fictiv, plus absenta dependentei Codex, respectarea costurilor si a permisiunilor.
Nu se autorizeaza executia nesupravegheata sau comutarea automata pe baza raportului.

5. CCO-09 — VALIDARE WINDOWS RESTANTA
Verifica pornirea, STOP, starea dupa restart, inspecția locala si conservarea
registrului. Pentru rapoarte reale ambigue foloseste dovezile si confirmarea
operatorului, nu retransmiterea oarba. Cele patru rapoarte reale nu au fost accesate.

6. REZULTATE SI LIMITE
Suita offline: 212 teste, 211 PASS, 1 SKIP (Qt), 0 FAIL.
9 teste noi pentru preflight. Arhiva NX-E6 verificata si conservata integral.
Niciun apel API real, nicio instalare OpenCode, nicio misiune NAZERA.
Nu exista dovada ca toate testele proiectului trec: suita a fost selectata.
NX-E7 incheie seria offline, dar ramane PARTIAL: calificarea reala, adaptorul
OpenCode, rutarea operationala, continuitatea fara Codex si CCO-09 nu sunt finalizate.
Nu mai sunt necesare incrementuri de diagnostic fara rezultate din validarea reala.
