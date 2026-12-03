# Historical documentation — through v0.12.0

Snapshot retained for reference. Versions, commands, test counts and limitations below describe their original releases; use the current README and PROJECT_STATUS for active operations.

# NAZERA

**Think. Build. Validate. Evolve.**

*Born in Nazna. Built for discovery.*

NAZERA este ecosistemul de inteligență artificială autonomă pornit în Nazna. NAZENT este primul său agent, specializat în inginerie, cercetare, programare, proiectare și simulări. În această versiune, NAZENT este identitatea agentului activ în interfața și fluxul de lucru existent.

## Documentație și predare

Pentru a continua proiectul fără contextul unei conversații, începe cu [PROJECT_STATUS.md](../../PROJECT_STATUS.md) și [AGENTS.md](../../AGENTS.md).

| Document | Scop |
|---|---|
| [VISION.md](../../VISION.md) | Viziune și principii |
| [ROADMAP.md](../../ROADMAP.md) | Etape și criterii propuse |
| [ARCHITECTURE.md](../../ARCHITECTURE.md) | Fluxuri, componente, persistență |
| [CHANGELOG.md](../../CHANGELOG.md) | Evoluția versiunilor |
| [VALIDATION.md](../../VALIDATION.md) | Dovezi, rezultate și verificări pendinte |
| [KNOWN_ISSUES.md](../../KNOWN_ISSUES.md) | Limitări și probleme |
| [CONTRIBUTING.md](../../CONTRIBUTING.md) / [CODEX_RUNBOOK.md](../../CODEX_RUNBOOK.md) | Colaborare și comenzi |

Secțiunile de versiuni de mai jos sunt istorice; pentru starea curentă au prioritate PROJECT_STATUS.md, VALIDATION.md și Git/PR-ul activ.

## v0.12.0 — Engineering Execution Engine

NAZENT poate alege acțiunea `simulate` în bucla autonomă, dacă utilizatorul autorizează simulatoarele locale. La creare se fixează lista șabloanelor detectate. Parametrii sunt numerici, cu unități în denumiri, intervale și ipoteze explicite; câmpurile omise folosesc valorile implicite. Nu există shell sau intrări arbitrare generate de model pentru simulatoarele native. Codul Python generat de AI rămâne exclusiv în laboratorul Docker existent.

| Șablon | Instrument | Verificare deterministă |
|---|---|---|
| cad_box | FreeCADCmd | Volum, arie, solid valid, export STEP/FCStd |
| mesh_rectangle | Gmsh | Arie, număr de triunghiuri, calitate geometrică |
| axial_bar | CalculiX | Deplasare axială, reacții, uniformitatea deplasării |
| bar_mesh_fem | Gmsh + CalculiX | Transfer mesh hexaedric, volum, două discretizări și echilibru |
| rc_charge | ngspice | Tensiune la o constantă de timp și la cinci constante |
| first_order_decay | OpenModelica | Soluția analitică și eroarea traiectoriei |
| volume_integral | ParaView | Volum și integrală a unui câmp liniar |
| diffusion_1d | OpenFOAM | Profil staționar 1D de temperatură la centrele celulelor |

Motorul descoperă executabile cu nume fixe din `tools/`, instalări cunoscute din Program Files și PATH. Nu instalează nimic, nu interpretează comenzi din registrul local și nu schimbă `engineering-tools.json`. Catalogul distinge detecția de proba efectivă; OpenFOAM folosește numai imaginea locală `opencfd/openfoam-run:2606`, identificată prin digest, într-un context Docker local, fără rețea, fără montarea directoarelor gazdei și fără pull.

OpenModelica are o limită separată de compilare (768 MiB și 15.000 fișiere în scratch); celelalte șabloane păstrează 192 MiB și 3.000 fișiere. Diagnosticul diferențiază volumul, numărul de fișiere, linkurile și logul. OpenFOAM folosește entrypointul implicit al imaginii locale, nu calea `/openfoam/bash`.

Execuția nativă folosește șabloane din repository, un director temporar separat, argumente fixe fără shell, mediu filtrat, monitorizare a logului și a spațiului de lucru, timeout per proces și maximum 480 s per acțiune (sau timpul rămas al misiunii). Curățarea are o fereastră proprie limitată. Aplicațiile native instalate sunt de încredere, NU sunt un sandbox de securitate; limitele și oprirea arborelui de procese sunt best effort. Nu porni teste CLI concomitent cu misiuni. Un apel `simulate` consumă o acțiune din buget, chiar dacă șablonul rulează mai multe executabile; eroarea consumă buget. Replanificarea se face prin bucla existentă. Timeouturile și curățarea incertă nu permit replay automat identic.

Fiecare execuție păstrează `engineering.json`, parametrii, verificările, identitatea SHA-256 a executabilelor, comenzile locale, durata, logurile și artefactele selectate. Hashul executabilului nu identifică toate bibliotecile instalate. Un rezultat fără verificări trecute nu devine dovadă; diagnosticul rămâne descărcabil separat. Raportul și tabelele UI indică rezultatul și referința, nu pretind validare științifică generală. Nu este necesară migrarea bazelor de date; câmpurile noi sunt opționale pentru misiunile vechi.

### Validare locală

Cu aplicația oprită și Docker Desktop pornit în modul Linux:

    py -3 -B -X utf8 engineering_selftest.py
    py -3 -B -X utf8 engineering_selftest.py --execute --keep --agent

Prima comandă doar detectează instalările. A doua rulează cele opt șabloane reale, fără AI, folosind parametri sintetici și păstrează diagnosticele sub profilul local activ în `engineering-diagnostics/`. Opțiunea `--agent` verifică suplimentar un solver RC real în bucla autonomă cu director scriptat și profil temporar. Rezervările directorului scriptat nu sunt apeluri de inferență. Pentru reverificare selectivă: `--execute --keep --models rc_charge`. Nu se modifică benchmarkurile, cotele sau misiunile existente. Testele unitare verifică separat contractele și parserele; nu substituie probele native.

### Limitele v0.12

Sunt implementate șabloane parametrice finite, nu CAD/CFD/FEM arbitrar sau import general STEP în mesh. Pipeline-ul Gmsh–CalculiX transferă efectiv meshul unei bare dreptunghiulare, nu orice geometrie. OpenFOAM rezolvă difuzie scalară, nu curgere Navier–Stokes. ParaView integrează un câmp sintetic. Nu există încă învățare continuă, optimizare autonomă generală sau certificare inginerească. Pilotul cu modele AI reale rămâne separat.

## v0.11.0 — Autonomous Agent Engine

NAZENT are un motor separat de DAG-ul clasic. Interfața „NAZENT · Autonom” permite crearea unei misiuni fără apeluri AI, apoi pornirea explicită. Demo-ul offline demonstrează o eroare numerică, replanificare, execuție ISA și raport cu proveniență. Live folosește un director local Ollama (modelul configurat este fixat la creare) sau un director cloud ales din rutele autorizate; Auto folosește numai un profil de planificare aprobat din suita curentă și cade pe local dacă nu există. Alegerea explicită a unui director cloud fără profil aprobat este posibilă, dar nu dovedește competența acestuia. Delegarea poate utiliza o rută autorizată încă nevalidată; competența necunoscută nu este un scor.

### Contract de execuție

- Bucla este serială: observă checkpointul, rezervă o decizie, validează o acțiune JSON, rezervă bugetul acțiunii, execută un adaptor și salvează rezultatul. Modelele nu primesc acces la shell, fișiere arbitrare, URL-uri arbitrare sau chei. Calculul numeric interpretează numai un AST aritmetic restrâns; Python generat rulează exclusiv în laboratorul Docker existent, dacă este autorizat.
- Acțiuni: calculate, isa, inspect (fragmente ale artefactelor cu hash verificat), research (Crossref), data (NASA POWER), lab (Python Docker), delegate, review, finish, stop. Datele publice sunt opt-in; interogările și coordonatele sunt trimise surselor publice. Cloud necesită consimțământ separat și rute exacte autorizate în configurația existentă. Nu activa billing, nu trimite secrete.
- În `studio.sqlite` se adaugă tabelele agent_missions și agent_events, fără a înlocui tabelele clasice. Checkpointul și evenimentele se actualizează în aceeași tranzacție SQLite. Artefactele și specificațiile acțiunilor se află în `workspace/autonomous/<id>/steps/<id>/`. Fiecare dovadă are manifest SHA-256; fișierele modificate sau lipsă sunt respinse. Acțiunile nefinalizate pot lăsa fișiere locale nepublicate; acestea nu devin dovezi.
- Tentativele directorului, specialiștilor și instrumentelor sunt rezervate înaintea apelului. Erorile consumă buget. Fără retry/fallback ascuns în adaptorul AI; directorul poate replanifica. Un fingerprint logic previne repetarea succeselor sau operațiunilor incerte; o acțiune locală eșuată poate fi încercată cel mult de două ori. Fingerprintul nu detectează toate reformulările semantice ale aceleiași cereri. După trei decizii invalide consecutive, misiunea se oprește. După eroare de transport a directorului, cere reluare explicită.
- Pauza este cooperativă, după apelul curent, nu întrerupere brutală. Fereastra de timp include pauzele și nu este un timeout hard per apel. La restart, misiunile în execuție sunt marcate interrupted; rezervările rămân consumate, acțiunile începute sunt incerte și nu se reexecută identic. Reluarea cere confirmare. Nicio pornire automată la restart. O singură misiune autonomă activă; UI blochează suprapunerea cu misiunile clasice. Nu lansa campanii CLI concurente.
- Review opțional/obligatoriu după configurare: reviewerul trebuie să fie distinct de director și de familiile cunoscute ale producătorilor direcți și indirecți de dovezi. Un verdict pass se leagă de afirmația exactă și setul de dovezi. Acesta nu garantează ponderi/model complet diferit și nu este validare științifică. Reviewerul primește fragmente limitate; dacă informația lipsește, trebuie să se abțină. Raportul fără review este marcat completed_unreviewed. Hashurile verifică integritate, nu adevăr.
- Limite de versiune: obiectiv autonom maximum 5000 caractere (fără trunchiere silențioasă; împarte misiunile lungi), 4–40 decizii, 0–40 apeluri locale, 0–30 cloud, 1–24 acțiuni instrumente, 1–120 minute. Nu există încă planificare paralelă adaptivă, control FreeCAD/Gmsh/OpenFOAM/CalculiX/OpenModelica/ngspice/ParaView, învățare continuă, verificare fizică independentă sau campanii AI automate. Acestea apar în etapele ulterioare; catalogul și fluxul clasic rămân disponibile.

### Validare

În CMD, cu NAZERA oprită și date temporare conform CONTRIBUTING.md:

    py -3 -B -X utf8 autonomous_selftest.py --execute

Probele deterministe folosesc date sintetice, zero inferențe, zero cereri externe, fără profilul de producție. Testele unitare simulează directorul, delegarea și reviewerul. Un pilot live cu buget mic se face numai după autorizare explicită și verificarea rutelor; trecerea testelor offline nu demonstrează competența unui model real.

## v0.10.2 — Benchmark Reliability

- Suita activă este `engineering-advanced-2.1`, cu 12 teste. Rezultatele 1.0/2.0 și aprobările istorice nu sunt rescrise sau șterse, dar nu contribuie la profilurile și rutarea curentă. Exporturile includ istoricul și câmpurile suite/outcome/finish_reason.
- E01 clarifică pragurile de VALOARE și durata, apoi verifică 32 de trasee de stare (față de 31 anterior). Un automat permanent OFF poate trece numai 4/32. E10 verifică numeric rezultatul și 20 de cazuri valide/invalide pentru funcția energy_stats. Ambele execută codul candidat numai în laboratorul Docker existent. Adevărul de referință rămâne pe gazdă; în container ajung intrările, nu rezultatele așteptate. E10: 40 puncte numerice, 30 cod, 30 review independent.
- Separă statusul de livrare (429, 403, timeout, conexiune, eroare server, lipsă text final, trunchiere, blocare etc.) de formatul răspunsului și de scorul intelectual. JSON invalid nu primește scor numeric, dar rămâne un eșec de conformitate distinct. Răspunsul trunchiat nu este evaluat chiar dacă pare JSON valid.
- `benchmark_policy.py` folosește un buget de răspuns implicit 4096 tokenuri; pentru anumite familii cu reasoning pe NVIDIA/OpenRouter încearcă o rezervă de 8192 dacă plafoanele per-apel configurate permit (altfel 4096). Acestea sunt euristici locale, nu garanții de capabilitate sau cotă. Gemini respectă limita de ieșire din catalog. Timeouturile configurate sunt 120–300 s, în funcție de rută; ele nu garantează un termen strict de finalizare al tuturor operațiilor de transport. Nu impune parametri de reasoning specifici neverificați la furnizori.
- Reluarea unei campanii sau a suitei omite răspunsurile obținute pentru aceeași suită, endpoint și configurație (inclusiv format invalid și evaluarea Docker/manuală în așteptare). Erorile tranzitorii pot primi încă o încercare la o campanie explicită ulterioară, maximum două tentative/configurație/test înainte de blocare. Erorile de acces/politică se blochează direct. Retestarea manuală explicită este posibilă printr-un test individual sau CLI `--repeat`. Nu există retry automat în cadrul unei inferențe. Nu rula mai multe campanii simultan.
- Reverificarea E01/E10 după disponibilitatea Docker actualizează același ID de rezultat și păstrează consumul, răspunsul și data inițială; nu trimite alte apeluri AI. Un rezultat fără Docker rămâne neevaluat complet. Tabelul permite sortare pe competență și arată separat numărul/statusul încercărilor. Rezultatele istorice sunt doar pentru consultare.
- Verificările unitare folosesc răspunsuri și artefacte sintetice; probele Docker reale cu candidați și furnizorii live trebuie validate separat. Cotele, datele permanente, imaginile Docker și modelele locale nu se resetează. Nu porni automat nicio campanie și nu activa billing.

## v0.10.1 — Identity & Foundation

- Numele, versiunea și identificatorii aplicației provin din [identity.py](identity.py). Versiunea păstrează fluxul de lucru de la v0.10.0 și pregătește baza pentru etapa viitoare a motorului agentic autonom.
- Pe Windows, pornește `START.bat` din `%USERPROFILE%\Desktop\NAZERA` și deschide `http://127.0.0.1:8773`. Folosește o singură instanță. Actualizările stabile se fac prin Git pe `main`, după revizuire.
- Profilul permanent folosește `%LOCALAPPDATA%\NAZERA`. Un profil anterior în `%LOCALAPPDATA%\ResearchStudioAI` poate fi utilizat dacă este singurul profil cu date și migrarea nu a fost validată. Profilul este fixat pentru întreaga sesiune; dacă ambele profiluri conțin date și marcajul de migrare lipsește, pornirea se oprește. Vezi Recuperarea profilului în CONTRIBUTING.md. Păstrează backupurile local și folosește același cont Windows pentru cheile DPAPI.
- Laboratorul Python folosește `nazera-lab:0.5`. `SETUP_LAB.bat` reutilizează imaginea disponibilă și poate adăuga tagul dacă există imaginea anterioară `research-studio-lab:0.5`. Modelele Ollama, inclusiv EmbeddingGemma, sunt gestionate de Ollama.
- NAZCORE, NAZIUM, NAZFORGE, NAZMIND, NAZVISION și NAZLAB sunt nume rezervate, fără alocări de componente sau agenți în această versiune.

Pentru teste offline, migrare locală și colaborarea dintre ChatGPT, Codex și alți agenți, vezi [CONTRIBUTING.md](../../CONTRIBUTING.md) și [AGENTS.md](../../AGENTS.md).

## Arhiva versiunilor anterioare

Secțiunile de mai jos păstrează porturile, căile și pașii aplicabili versiunilor lor.

## Documentație istorică v0.5.0 — Python Lab

## Instalare / upgrade Windows

1. Oprește serverul vechi, fă backup la `data/`, extrage arhiva. Copiază `data/` dacă instalezi într-un folder nou. Configurația Gemini protejată DPAPI rămâne în profilul Windows.
2. Instalează Docker Desktop, cu backend WSL 2 și Linux containers: https://docs.docker.com/desktop/setup/install/windows-install/ . Pornește Docker Desktop. Este necesară conexiune la internet pentru construirea imaginii, nu pentru execuția codului generat.
3. Rulează `SETUP_LAB.bat` o dată. Imaginea `research-studio-lab:0.5` conține Python 3.12 și numpy, scipy, pandas, matplotlib, sympy, openpyxl, pyarrow, xarray, netCDF4. Versiunile dependențelor nu sunt încă fixate prin lockfile; build-urile viitoare pot diferi.
4. Pornește `START.bat`, adresa http://127.0.0.1:8770 . În «Laborator Python · diagnosticare», apasă «Testează laboratorul fără API». Testul determinist verifică integrala lui x² între 0 și 1 (1/3) și suma 0..9 (45).
5. Creează o misiune multi-agent și autorizează «Python · laborator general». Verifică planul înainte de aprobare. Vechea sarcină `python` rămâne ISA, nu este convertită automat în `lab`. Pentru un plan vechi fără `lab`, duplică obiectivul și generează un plan nou.

## Flux

Agentul de codare selectat (Gemini router dacă autorizat, altfel Codex dacă autorizat, altfel Ollama) returnează JSON cu `code` și `tests`. Motorul verifică sintaxa fără să execute pe Windows. Aprobarea planului autorizează maximum trei încercări per sarcină lab. Programul și testele se rulează separat, apoi se exportă artefactele. O sarcină reușește numai când ambele procese se termină cu exit 0 și cel puțin un fișier este exportat. La eroare agentul primește jurnalul și un fragment al programului anterior. Rezultatele textuale și fragmentele CSV/JSON sunt incluse în raport și în contextul sarcinilor dependente; nu reprezintă validare științifică independentă. Cere în plan o verificare de către alt model și compararea cu date măsurate / soluții analitice.

Fiecare încercare se păstrează în `data/workspaces/<mission>/<task>/run-.../`: `main.py`, `tests.py`, `execution.json`, `output/` sau `error.json`. Pentru intrări, înainte de execuție, secțiunea «Date pentru laborator» acceptă CSV, JSON, TXT, XLSX, NPZ, Parquet și NetCDF. Totalul intrărilor per sarcină (inclusiv artefactele dependente) este limitat la 8 MiB. Folosește nume ASCII simple. Fișierele brute nu sunt trimise automat la API, dar fragmentele din rezultate și loguri pot ajunge la furnizorii selectați. Nu atașa date confidențiale fără a evalua acest lucru. Datele ERA5 nu sunt descărcate automat; atașează extrase reale sau folosește un instrument de achiziție separat. Nu folosi date sintetice ca și cum ar fi observate.

## Izolare / limite

- Nu există fallback la execuție Python pe gazdă. Docker trebuie să fie disponibil.
- Container Linux non-root cu rootfs read-only, rețea dezactivată, capabilități Linux eliminate și acces limitat la intrările selectate. Intrările sunt copiate într-un volum Docker temporar și montate read-only în container, astfel încât Docker Desktop să poată porni după curățarea fișierelor temporare Windows. Artefactele sunt transferate printr-un protocol JSON/base64 cu validare de nume și dimensiune.
- 1 CPU, 1 GiB RAM, 64 PID, două tmpfs de 64 MiB, 45 secunde per program/test și 115 secunde total container. Maximum 24 artefacte, 2 MiB per artefact, 6 MiB total. Un laborator simultan; max. trei încercări. Aceste limite sunt deliberate pentru MVP, nu pentru CFD/FEA industrial sau ani de date ERA5 integrale.
- Docker nu este o garanție absolută împotriva codului malițios. Actualizează Docker/WSL, păstrează aprobarea umană și nu rula codul exportat direct pe gazdă fără audit. Testele AI pot fi greșite sau tautologice. Artefactele generate nu sunt de încredere implicit. Deschiderea fișierelor (inclusiv CSV/XLSX) trebuie făcută cu precauție.
- Cotele Gemini și configurarea persistentă v0.4 sunt păstrate; nu se sincronizează automat cu AI Studio. Codex/Claude necesită autentificare eligibilă; ChatGPT web rămâne asistat.

## Verificări

`python -m unittest discover -s tests -q`: 38 teste executate, 37 reușite, 1 omis (DPAPI pe Windows). Teste suplimentare: contract comenzi Docker, lipsa fallback-ului host, runner numeric cu fixture controlat, refuz căi invalide, sintaxă, date atașate și reîncercare orchestratată cu Docker simulat. `node --check static/ui.js` și `python -m py_compile *.py lab/runner.py` trecute. Docker nu este instalat în mediul de dezvoltare, deci imaginea, execuția containerizată reală, Windows și integrarea cloud live trebuie validate pe PC. Nu a fost efectuat un test de penetrare.

---

## Documentație istorică v0.4 (unele limitări au fost depășite de v0.5)
### Research Studio AI 0.4.0

Orchestrator local multi-agent, Windows-first, Python 3.11+, fără dependențe pip. Server HTTP pe localhost, SQLite, Ollama și Gemini/Gemma REST.

## Instalare și actualizare
1. Oprește instanța veche (Ctrl+C). Extrage arhiva într-un folder nou.
2. Opțional: copiază folderul `data` din v0.3 în folderul nou, după backup. Nu utiliza simultan același folder de date din două instanțe.
3. Pornește `START.bat`. Interfața: http://127.0.0.1:8769. Diagnostic: http://127.0.0.1:8769/api/health.
4. Ollama trebuie să fie pornit, cu `ollama pull qwen3:4b` deja executat. Alternativ: `$env:RSA_MODEL='qwen3:8b'; py -3 app.py`.
5. Deschide Configurează Gemini API. Folosește cheia proprie, neexpusă public. Confirmă că proiectul este Free Tier și facturarea dezactivată. Modelul selectat este cel pentru test; bifează modelele permise routerului. Inițial, Hydrogen și Gemma 31B sunt selectate deoarece utilizatorul le-a testat separat. Testează fiecare model nou înainte să-l folosești în misiuni. Testul consumă cotă.
6. Pentru misiune live, selectează agenții (Gemini, ChatGPT asistat, Python sau Crossref după caz), profilul și bugetul. Consilierul cloud este opțional și primește obiectivul înaintea aprobării planului; debifează-l pentru planificare locală. Verifică instrucțiunile și parametrii, apoi aprobă planul.
7. Pentru sarcinile ChatGPT, copiază promptul în chat și importă răspunsul. La review respectă formatul JSON. Misiunea continuă automat.

## Actualizare v0.4.0
- Păstrează folderul `data` din versiunea veche (backup întâi). Cheia DPAPI salvată în v0.3.1 se încarcă automat. Din v0.3.0 poate fi necesară configurarea o singură dată.
- Port nou 8769. Titlul are max. 100 caractere; obiectivul se afișează separat, extensibil, cu font de 14 px. Limita misiunii este 200.000 caractere; textul prea lung este respins, nu trunchiat din UI. Obiectivul se păstrează în `mission.md` pentru misiuni noi. Textul pierdut prin vechea limită de 12.000 nu poate fi recuperat: lipește originalul integral într-o misiune nouă pentru cercetarea completă.
- Pentru misiunea blocată: deschide sarcina ISA > Editează parametrii. De exemplu, `{"altitudes_m":[100,200,500,1000,1500,2000,2500,3000,4500,6000,8000,10000,12000,15000,20000],"wind_ms":null}` calculează numai atmosfera standard. Validează, apoi Reîncearcă sarcinile. Sarcinile finalizate rămân păstrate. Nu înseamnă că au fost obținute date ERA5.
- Configurare agenți și cote din bara laterală. Ajustează RPM/TPM/RPD în conformitate cu AI Studio. Externe azi = doar cererile efectuate în afara registrului local în ziua curentă Pacific; nu copia utilizarea de vârf istorică. 0 la o limită blochează modelul. Valorile sunt persistente în `data/quota_settings.json`. Setările unei misiuni pot fi ajustate când nu rulează: profil, buget și actualizarea listei autorizate de modele. Bugetul include apelurile deja consumate. Nu activa billing.
- Pentru misiuni noi, validarea parametrilor ISA are loc înainte de aprobare; planificatorul poate corecta JSON-ul în maximum trei încercări. Planificarea locală ierarhică sintetizează fragmentele obiectivului lung, ceea ce poate pierde detalii. Pentru execuție se folosesc fragmente relevante din obiectiv și dependențe, nu acces automat la orice fișier. Modelul Ollama are context configurat la 8192; consumul GPU real rămâne de verificat. Planul trebuie revizuit de utilizator înainte de execuție.

## Router și cote
- Planuri DAG validate: 2–24 sarcini. Trei încercări pentru plan JSON invalid; dacă Gemma nu este disponibilă, încearcă Ollama. Qwen rămâne agent local, Python controlează programarea, nu modelul.
- Rolurile general / engineering / critical / planning sunt sugerate de planificator; profilurile economic / echilibrat / performanță modifică prioritățile.
- Default: Gemma 31B pentru planificare, Flash Lite pentru volum, Flash pentru inginerie, Hydrogen pentru critic. Numai modelele explicit permise pot primi cereri. Lista modelelor și limitele provin din tabelul transmis de utilizator, nu dintr-un contract permanent al Google.
- Maximum 2 sarcini concurente per misiune. Evită mai multe misiuni simultane pe RTX 3050.
- `data/quota.sqlite`: rezervare persistentă pentru fiecare încercare HTTP. RPM și TPM pe 60 secunde, RPD după miezul nopții Pacific (regula SUA DST actuală). TPM este input, aproximat înaintea apelului prin bytes UTF-8 / 2,5 + marjă și corectat ulterior cu `usageMetadata.promptTokenCount`, dacă disponibil. Nu este un tokenizer exact. Pentru datele migrate, valorile TPM vechi pot fi supraestimate până expiră fereastra de 60 s. RPD include încercări eșuate, conservator. Cererile externe pot fi introduse manual; nu se sincronizează automat cu Google. Limitele sunt per proiect Google, nu per cheie. Documentație: https://ai.google.dev/gemini-api/docs/rate-limits
- Buget per misiune implicit 60, configurabil 1–200, incluzând planificarea cloud, retry și fallback. Hydrogen și 3.8 Flash: maxim 8 încercări/model/misiune. Retry la 5xx o dată; fallback la model autorizat la 429/5xx/conexiune sau cotă locală. Nu schimbă modelul după 401/403. Cooldown persistent pentru 429 și erori 5xx finale (Retry-After numeric, max 3600 s, altfel 60/20 s). Dacă toate rutele sunt blocate și o limită locală temporară expiră în max. 65 s, așteaptă o singură dată și încearcă din nou. Altfel afișează eroare specifică și permite retry; nu așteaptă automat resetarea zilnică.
- Aplicația nu poate verifica facturarea, quota reală, accesul sau gratuitatea. Nu activa billing dacă vrei să eviți costuri API. Valorile implicite sunt în `quotas.py`, modificabile din interfață. Pe Windows, cheia este criptată prin DPAPI (utilizatorul Windows curent) și salvată în `%LOCALAPPDATA%\ResearchStudioAI\gemini.json`, împreună cu modelul, lista autorizată și confirmarea Free Tier. Configurația se încarcă automat la pornire, inclusiv din alt folder al aplicației. Nu este inclusă în SQLite sau arhivă. Pe alte sisteme cheia rămâne în RAM. `GEMINI_API_KEY` este acceptată ca fallback dacă nu există configurație salvată; confirmarea Free Tier rămâne necesară. DPAPI nu protejează împotriva programelor rău intenționate rulate de același utilizator. Butonul Șterge cheia salvată elimină configurația locală, nu revocă cheia la Google. Verificarea live a modelelor este per sesiune; nu sunt făcute apeluri API automat la pornire.
- Părțile marcate thought nu sunt incluse în rezultatul Gemini. Dacă API nu le marchează, nu încercăm să ghicim unde se termină raționamentul; planurile/review-urile sunt validate strict ca JSON.

## Cercetare și laborator
- Crossref: interogare reală de metadate bibliografice prin endpoint-ul public `api.crossref.org/works`, salvează DOI, titlu, URL și an în sources.json. Nu descarcă articolul integral, nu certifică relevanța sau adevărul afirmațiilor. Rețeaua reală nu a fost verificată în mediul de testare.
- Python: instrument ISA configurabil (1–200 altitudini geopotențiale, 0–20 km, troposferă și strat izoterm inferior; vânt opțional, suprafață și Cp pentru calculul puterii). Nu confundă altitudinea geopotențială cu AGL. Parametrii sunt validați înainte de aprobare și execuție; erorile identifică câmpul exact. Salvează wind.csv și parameters.json. Vitezele sunt presupuse, nu măsurători ERA5. Putere brută, fără masa cablului, pierderi sau flotabilitate. Demo-ul original rămâne disponibil.
- Review: verdict JSON `{"verdict":"pass|revise","findings":"..."}`. Preferă model diferit pentru review cloud dacă disponibil. O revizuire automată pentru dependențe AI locale/cloud (nu pentru manual sau unelte externe), doar într-un lot fără sarcini concurente; invalidează starea dependențelor afectate. În caz de eșec persistent, utilizatorul vede eroarea și poate reîncerca. Review manual negativ rămâne în așteptare și cere intervenție. Un verdict AI pozitiv nu certifică adevărul științific. Artefactele intermediare pot rămâne pe disc și nu sunt rezultate validate.
- Rezultate și jurnale în `data/workspaces/<id>/` și `data/studio.sqlite`. Raport final doar când toate sarcinile planului sunt terminate; nu garantează validarea dacă planul nu include review.

## Limitări și securitate
- Nu există automatizare a chatului web. ChatGPT rămâne asistat; autentificarea oficială automată nu este implementată. CLI Codex/Claude sunt opționale, detectarea executabilului nu confirmă loginul. Verifică permisiunile și cotele înainte de utilizare. Adaptoarele CLI nu sunt o graniță de securitate garantată.
- Nu există execuție arbitrară de cod generat de AI, sandbox general, descărcare ERA5 sau agent complet autonom. Laboratorul execută numai funcții numerice predefinite. Nu executa cod nesigur primit în răspunsuri.
- Nu introduce secrete sau date private în misiuni: furnizorii selectați primesc obiectivul și fragmentele rezultatelor. Crossref primește interogarea. Nu expune serverul local în internet. Rulează doar o instanță pe același folder de date.
- Întreruperea serverului poate lăsa procese CLI active; verifică Task Manager. La repornire stările running/planning devin interrupted. Retry reia sarcinile nefinalizate; un plan fără sarcini trebuie recreat.

## Teste
`py -3 -m unittest discover -s tests -v` sau `python -m unittest discover -s tests -v`.
31 teste automate trecute (1 test DPAPI Windows omis în mediul Linux). Regresii noi: misiune lungă salvată integral, rezervare pentru prompt lung, limite editabile și utilizare externă, reset Pacific/DST, ISA la 20 km, prevalidare plan, reparare și retry fără pierdere de rezultate, așteptare cotă. Testele noi verifică salvarea și încărcarea cu DPAPI simulat, actualizarea fără reintroducerea cheii, ștergerea, erorile de stocare și lipsa cheii din status. Testul DPAPI real rulează numai pe Windows. Testele anterioare includ: demo numeric, planuri invalide, UTF-8 HTTP, API simulat, cotă persistentă, fallback, confirmare Free Tier, consilier, Crossref simulat, laborator parametrizat, review cu corecție, flux ChatGPT manual. JavaScript verificat sintactic cu Node. Test HTTP local reușit; browserul Chromium a blocat navigarea la localhost din cauza politicii mediului de test, astfel că nu s-a verificat vizual interfața. Nu s-au rulat apeluri reale Gemini/Crossref, Ollama GPU sau CLI pe Windows. Testele folosesc directoare temporare și nu consumă chei API.

Documentație furnizori: https://ai.google.dev/gemini-api/docs ; https://ollama.com ; https://www.crossref.org/documentation/retrieve-metadata/rest-api/ ; https://developers.openai.com/codex/ ; https://code.claude.com/docs/en/overview .

## v0.6.0 — registru dinamic și evaluare pe model (port 8771)

- Păstrează folderul `data` la actualizare. Cheia DPAPI existentă este reutilizată; catalogul, cotele și evaluările sunt în `data`.
- În Configurare agenți și cote → Catalog modele și evaluări → Sincronizează catalogul API: citește `GET /v1beta/models` cu paginare și metadate. Afișează și modelele specializate; adaptorul de text nu le execută. Numele de tip `latest` sunt informative (nu sunt rute separate). Un model text nou are cote 0/0/0 și trebuie autorizat explicit. Modelul absent din catalogul sincronizat nu este executat.
- În Configurează limitele modelelor, copiază RPM/TPM/RPD din AI Studio. Nu presupune că variantele, aliasurile ori modelele diferite au cote independente. Confirmarea Free Tier este manuală; listarea nu dovedește accesul gratuit. Nu activa billing.
- Bifează modelul în configurație și salvează. Testează generarea pentru conectivitate, apoi, în Fișă de evaluare, alege modelul și rulează un prompt de benchmark comun. Fiecare încercare folosește cota modelului. Răspunsurile benchmarkului, durata și tokenurile returnate de API sunt salvate în `data/model_benchmarks/<model>/<id>.json`. Nu există evaluare automată a calității; notează manual dimensiunile testate de la 0 la 10 și numărul testelor. Câmpurile necompletate nu sunt tratate ca zero.
- Scorurile complete pentru un rol prioritizează modelele evaluate, în ordinea punctajului ponderat; modelele neevaluate păstrează ordinea implicită. Permisiunile și cotele rămân obligatorii. O schimbare a versiunii declarate în catalog invalidează prioritatea unui profil anterior. Routerul folosește rolurile planning, engineering, critical, general, research, review, coding și extraction. Profilurile sunt deocamdată pentru modelele Gemini/Gemma text; ceilalți furnizori păstrează adaptoarele anterioare.
- Testele API reale și disponibilitatea cotelor se verifică pe PC; testele automate folosesc simulări HTTP. Modelele specializate (embeddings, agenți, imagini, audio, video, computer use) necesită adaptoare specifice, neimplementate aici. Cotele rămân locale și estimarea TPM nu este un contor al furnizorului.

## v0.7.0 — Intelligence Lab (port 8772)

- În meniul lateral, **Intelligence Lab**. Suita `engineering-advanced-1.0` are 8 probleme noi, fără încălzire elementară. Prompturile sunt disponibile prin `GET /api/intelligence/suite` și în `engineering_suite.py`; baremele sunt separate logic și nu sunt incluse în cererile către modele. Nu schimba prompturile/baremele sub același ID de versiune. Aceasta este o suită de screening, nu o validare completă a capacităților.
- Alege providerul și ID-ul exact al modelului; Gemini necesită cheia salvată, model autorizat, cote pozitive și confirmare Free Tier. Ollama poate folosi oricare model local instalat. Codex folosește configurația CLI implicită (versiunea exactă și tokenurile pot fi necunoscute); ChatGPT, Claude și alte modele se pot importa manual. Un viitor furnizor automat necesită adaptor, fără rescrierea suitei.
- Un test sau toate cele 8; confirmare înainte de pornire. Batch UI așteaptă 13 s între cererile Gemini, respectă registrul existent și se oprește la prima eroare; se poate opri după apelul curent. CLI permite alegerea oricărei submulțimi. Un test normal = un apel, fără retry/fallback. Context nou; temperatură 0,1 pentru Gemini/Ollama, output 4096 (sau limita catalogului Gemini), reasoning implicit; dacă providerul nu acceptă setarea, eroarea se păstrează separat. Codex CLI folosește propriile setări. Nicio cerere reală de benchmark nu este lansată la instalare. Cotele rămân cele locale, nu garanții de billing. Nu porni mai multe procese de benchmark pe același registru simultan.
- E01: teste ascunse față de prompt în container Docker, fără execuție pe gazdă. 31 cazuri (deterministe și pseudoaleatoare); dacă Docker lipsește, rezultatul rămâne neexecutat. Reverificarea folosește răspunsul salvat, fără API. Testele nu demonstrează formal complexitatea O(n) și nu sunt rezistente la un program intenționat adversarial care caută să falsifice fixture-urile în același container. Nu folosi rezultate adversariale pentru aprobare automată.
- E02–E07: verificare numerică/booleană deterministă (1% toleranță numerică, prag absolut 0,005), plus puncte pentru evaluarea explicației. E08: schemă, unicitate ID, dependențe, DAG, buget, roluri, review; independența semantică și calitatea planului necesită evaluare. Răspunsurile subiective nu sunt notate prin cuvinte-cheie. E04 testează interpretarea dovezilor sintetice, nu browsing real. Punctajul general este disponibil numai după toate cele 8 domenii complet evaluate. Evaluarea anonimă exportă prompt, răspuns, barem și ID; ascunde metadatele modelului, dar textul poate divulga identitatea. Evaluatorul independent/manual introduce punctele și justificarea. Nu se aplică automat note AI. Un model cu eroare API are scor necunoscut, nu zero.
- În Windows, baza de date **%LOCALAPPDATA%\ResearchStudioAI\intelligence\benchmarks.sqlite** și memoria **agent_memory.json** sunt comune versiunilor viitoare care păstrează acest format, chiar dacă schimbi directorul de instalare. `RSA_DATA` explicit redirecționează stocarea în `<RSA_DATA>/intelligence`; în alte sisteme implicit `data/intelligence`. Salvează periodic un backup al folderului intelligence, după închiderea serverului, precum și export JSON/CSV/Markdown. Istoricul notelor este în SQLite; exporturile conțin ultima notă per rezultat, nu toate reviziile. Niciun secret nu este inclus intenționat în profiluri; nu introduce secrete în răspunsuri sau note. Datele nu se sincronizează cu cloud-ul.
- Separă rezultatele după ID, versiunea raportată și configurația testului. Versiuni neanunțate de API sunt marcate `unreported`; două schimbări de model neanunțate nu pot fi detectate. Scorurile repetărilor complete sunt mediate; erorile API și rezultatele parțiale sunt separate. Recheck E01 produce o înregistrare nouă; nu repeta recheck după obținerea scorului. Scoruri aprobate sunt snapshot-uri; revocă și reaprobă dacă vrei să actualizezi profilul. Doar profilurile aprobate sunt utilizate ca priorități în routerul Gemini și rezumat numeric în planificarea locală Ollama, nu fine-tuning. Routerul folosește domeniul relevant; unde lipsesc măsurători aplică profilurile manuale anterioare sau ordinea implicită. Permisiunile și cotele au prioritate. Profilurile aprobate pentru Codex/Ollama/manual sunt accesibile managerului local, dar nu permit automat rutarea între furnizori. Pentru un rol de tip engineering sunt necesare scoruri pentru math/coding/data/control; pentru review sunt necesare critical/research. Clasamentul global nu determină singur rolul. Schimbarea versiunii declarate în catalog invalidează prioritatea benchmarkului aprobat.
- Limitări: nu există încă evaluare automată a prozei de către un alt model, istoric de performanță al misiunilor reale, recomandări automate cross-provider sau nivelurile de research web/agentic/multiagent efectiv. Nu se confundă evaluarea unui plan scris E08 cu execuția unei echipe reale. Batch-ul UI funcționează cât timp pagina este activă; CLI este recomandat pentru rulări repetate. Nu se poate verifica exact reasoning-ul sau consumul când furnizorul nu raportează aceste date. Durata înregistrată este durata apelului, nu timpul verificării Docker.
- Teste: `python -m unittest discover -s tests -v`. 52 teste rulate, 51 trecute, 1 omis (DPAPI Windows). JavaScript `node --check static/ui.js` trecut. Nu au fost rulate modele cloud, GPU local, CLI pe Windows sau Docker real în acest mediu; testele noi acoperă evaluatoare, DAG, erori simulate, memorie/approvals, separarea versiunilor, mock Ollama și lipsa execuției pe host.

## v0.8.0 — Provider Expansion (port 8773)

Etapă de explorare, înaintea selecției modelelor. Păstrează suita **Engineering Advanced 1.0 (8 teste)** și toate rezultatele v0.7; extinderea la 12 teste și campania completă rămân pentru următoarea versiune. Noile modele sunt conectate la Intelligence Lab și CLI, nu încă la routerul misiunilor. Nu se rulează teste automat și nu sunt șterse modele pe baza reputației.

1. Oprește serverul, fă backup la `data/` și `%LOCALAPPDATA%\ResearchStudioAI\`, extrage peste o copie a proiectului, păstrează `data/`, pornește `START.bat`. Deschide http://127.0.0.1:8773.
2. Intră în **Furnizori AI**. Pentru fiecare furnizor, introdu cheia local, confirmă planul gratuit/trial fără billing activ, verifică valorile din cont și salvează. Pentru Cloudflare, folosește un API token cu permisiuni Workers AI și Account ID, nu Global API Key. Nu trimite cheile în chat, fișiere Git, Codex sau prompturi.
3. Sincronizează catalogul. Catalogul indică existența modelului, nu garantează accesul gratuit. Modelele specializate sunt inventariate informativ. Autorizează modele text cu cote confirmate. Pentru Groq, OpenRouter și Cohere, există și autorizare explicită în grup (numai preseturi Groq cunoscute, preț zero OpenRouter, modele chat Cohere). Pentru NVIDIA și Cloudflare confirmă individual disponibilitatea și limitele. Testul de conectivitate este opțional și consumă o cerere.
4. În Intelligence Lab poți alege fiecare furnizor nou și model autorizat. Același benchmark, aceleași evaluatoare. Nu lansa campania completă înaintea finalizării suitei noi. Nu se schimbă automat modelul și nu există retry automat în benchmark.

| Furnizor | Descoperire | Generare | Limite inițiale (confirmă în cont) |
|---|---|---|---|
| Groq | GET /openai/v1/models | POST /openai/v1/chat/completions | GPT-OSS 120B/20B, Qwen 3.8 27B: 30 RPM, 8k TPM, 1k RPD, 200k TPD. Restul: configurare manuală |
| NVIDIA NIM | GET /v1/models | POST /v1/chat/completions | necunoscute; configurează limite finite conservatoare și eligibilitatea în cont |
| OpenRouter | GET /api/v1/models | POST /api/v1/chat/completions | 20 RPM, 50 RPD comune; verificare preț zero înaintea fiecărei inferențe, max_price zero, fără fallback; alias aleator openrouter/free exclus |
| Cohere | GET /v1/models paginat | POST /v2/chat | 1k apeluri / 31 zile comune, 20 RPM preset chat; trial numai conform condițiilor contului |
| Cloudflare | GET /accounts/{id}/ai/models/search paginat | POST /accounts/{id}/ai/v1/chat/completions | 10k Neurons / 24h comune; rezervare manuală conservatoare per apel; numai modele confirmate eligibile Free |

**Persistență:** `%LOCALAPPDATA%\ResearchStudioAI\providers\providers.sqlite` include catalogul, autorizările, cotele, jurnalul local și cheile criptate DPAPI (scope utilizator). Pe Linux/macOS, cheile rămân doar în memoria procesului. Baza de benchmark existentă este separată. Nu muta fișierul de chei către alt utilizator Windows. Status/export nu returnează cheile.

**Limitări deliberate:** catalogul nu poate verifica billing-ul efectiv al tuturor conturilor. Pentru OpenRouter există o verificare de preț și un plafon la nivel de cerere; ceilalți furnizori necesită verificarea planului în dashboard. Nu activa billing/credit auto-recharge. Limitele sunt locale, pe ferestre mobile 60 s / 24 h / 31 zile, nu sincronizate cu dashboardul. TPM și TPD rezervă estimarea conservatoare input + max output, iar Cloudflare rezervă estimarea Neurons introdusă manual, nu consum facturat. Erorile după expediere sunt contorizate conservator; cererile externe și consumul de catalog nu sunt incluse. Nu sunt implementate adaptoarele specializate audio/imagine/embedding/agent, testarea multi-provider într-o campanie unică sau rutarea misiunilor prin furnizorii noi. Disponibilitatea NIM și compatibilitatea unor modele trebuie verificate live. Modelul poate refuza temperatura sau max_tokens și atunci testul se oprește, fără modificare ascunsă a protocolului.

**Documentații:** https://console.groq.com/docs/rate-limits ; https://console.groq.com/docs/models ; https://build.nvidia.com/models ; https://openrouter.ai/docs/api/api-reference/models/get-models ; https://openrouter.ai/collections/free-models ; https://docs.cohere.com/v2/docs/rate-limits ; https://docs.cohere.com/reference/list-models ; https://developers.cloudflare.com/workers-ai/configuration/open-ai-compatibility/ ; https://developers.cloudflare.com/workers-ai/platform/pricing/ .

Verificare locală în Linux: `python -m unittest discover -s tests -q` (63 teste, 62 trecute, 1 omis specific DPAPI Windows); `node --check static/ui.js`. Adaptoarele au fost testate cu răspunsuri simulate, nu cu cheile reale. Nu a fost consumată nicio cotă API și nu s-a verificat vizual UI pe Windows.

## v0.8.1 — diagnostic Groq (port 8773)

- Identificator HTTP explicit și onest `ResearchStudioAI/0.8.1` pentru adaptoarele externe; elimină identificatorul implicit urllib. Nu schimbă endpointul, autentificarea, permisiunile sau cotele.
- Afișează mesajele JSON de eroare scurte, cu cheia redactată; recunoaște răspunsul Cloudflare 1010. Nu reîncearcă automat erori HTTP.
- Compatibil cu baza de date și cheile v0.8.0. Oprește serverul înainte de actualizare, păstrează `data/` și `%LOCALAPPDATA%\ResearchStudioAI`. Pornește START.bat, verifică versiunea și sincronizează Groq.
- Testele HTTP externe sunt simulate. Nu a fost verificată conexiunea reală cu cheia utilizatorului. Dacă 403 persistă, verifică mesajul nou și permisiunile sau contactează suportul furnizorului.

## v0.8.2 — catalog curat și date permanente (port 8773)

- Închide serverul înainte de actualizare. Extrage arhiva direct peste folderul existent (înlocuiește fișierele codului). Arhiva nu conține `data/`, chei sau baze de date. Nu șterge directorul vechi `data/` înainte de prima pornire.
- În Windows, cheile Gemini (`gemini.json`) și ale furnizorilor (`providers/providers.sqlite`) sunt deja protejate DPAPI, în `%LOCALAPPDATA%\ResearchStudioAI\`. Rezultatele Intelligence Lab rămân în `intelligence/`. De acum misiunile, fișierele și cotele Gemini sunt în subdirectorul permanent `workspace/`. La prima pornire, dacă nu există `workspace/`, datele din `data/` sunt copiate ne-distructiv. Dacă există deja un workspace permanent, acesta este folosit; datele vechi nu sunt combinate automat și rămân intacte. Nu porni simultan versiuni diferite. Dacă folosești `RSA_DATA`, păstrează aceeași valoare: aceasta are prioritate asupra căilor implicite (nu migrează automat). În Linux, stocarea implicită rămâne locală, iar cheile furnizorilor nu persistă fără DPAPI. Verifică căile în Furnizori AI → Locația datelor și backup.
- Implicit catalogul afișează modele text cu eligibilitate gratuită cunoscută/confirmată (Cohere trial necesită confirmare). Filtre: Gratuite, Autorizate, De confirmat, Toate; separat text și specializate. Modelele cu plată nu sunt șterse și nu pot fi autorizate prin OpenRouter; pentru OpenRouter cerem ID `:free` și preț zero. Modelele fără informații de gratuitate (în special NVIDIA/Cloudflare) sunt vizibile în De confirmat, nu sunt activate implicit.
- Autorizare în grup pentru preseturi Groq, OpenRouter și Cohere; selecție multiplă pentru orice furnizor, cu confirmare explicită, buget finit și (Cloudflare) rezervă Neurons per apel. Pentru NVIDIA, configurează cotele confirmate în cont înainte de activare. Nu ghici cotele. Modelele specializate sunt catalogate, dar nu execută benchmarkul text. Nu se trimit cereri de generare prin sincronizare/autorizare.
- Consum comun în format lizibil, cu bare pentru limite configurate, valori separate per model. Contoarele sunt locale (tokenuri rezervate, ferestre mobile), nu date sincronizate din facturare. Preseturile cunoscute completează limitele la descoperire fără să suprascrie valorile editate. Setările comune avansate pot fi ascunse/expandate și readuse explicit la valorile cunoscute.
- Cheia salvată rămâne disponibilă la actualizare, pe același utilizator Windows. Pentru backup, oprește serverul și copiază `%LOCALAPPDATA%\ResearchStudioAI\` într-un loc local protejat. Cheile DPAPI nu sunt portabile între conturi Windows; nu trimite folderul către alte persoane.

## v0.9.0 — Intelligence Capacity & Engineering Advanced 2.0

This version is based on the user-supplied `Research-Studio-AI-Cloudflare-Fix(1).zip`, including the Cloudflare catalog model-name fix. Install by overwriting application files after stopping the server. Keep `%LOCALAPPDATA%\ResearchStudioAI\` untouched. No keys, databases or user data are included in this release. Same port 8773.

### Capacity dashboard (Intelligence Lab → Capacitate de testare)

- Click **Calculează bugetul** to inspect saved authorizations, individual/shared limits, local consumption and Groq observed rate headers when available. It does not generate any AI response. The live Ollama catalog is read from localhost if reachable.
- It computes a conservative per-endpoint capacity with the actual frozen prompts, an output reservation of 4096 tokens (including reasoning where accounted), and a configurable reserve (default 10%). Per-endpoint caps assume exclusive access to shared quota; DO NOT add those caps across models on one provider. The planned jobs consume each shared budget exactly once.
- The fair round-robin plan distributes one test per endpoint per round; completed automatically generated responses of the current suite and settings are skipped. Invalid-format responses count as attempted benchmark responses, not API failures. API errors are recorded separately and can be retried on a later explicitly started campaign. No retry or model substitution inside an individual benchmark attempt.
- Known model-family equivalences are explicit. They are labels, not evidence that deployments are identical. Same family hosted by different providers may increase available capacity if the quotas are genuinely independent. Keep separate results for every endpoint; no benchmark fallback to a different endpoint.
- Groq: known Free caps are applied as upper ceilings; lower user limits remain. RPD and TPM response headers are saved with expiry and enforced while fresh. Actual reported total token usage settles local token reservations. Organization limits, caching and separate ITPM/OTPM not reported by the adapter are not assumed. No automatic cap increases.
- Cloudflare: published per-model Neuron pricing snapshot (Nov 18, 2026) plus 20% margin; the user's manual per-call reserve is a floor. A model without a verified price snapshot still needs a manual reserve; no guessing. When full usage is reported, known-rate Neuron reservations settle using actual usage plus margin and manual floor. Otherwise retain the original reservation. The Neuron ledger resets at 00:00 UTC. Source: https://developers.cloudflare.com/workers-ai/platform/pricing/ . Free allocation 10,000 Neurons shared per day.
- Other external RPD/TPD windows are conservative rolling 24h, monthly rolling 31 days; Gemini RPD follows Pacific midnight. Provider counters and outside-app usage can differ; actual account limits are not readable for every provider. OpenRouter caps shared 50 RPD/20 RPM; Cohere shared trial monthly limits, NVIDIA user-confirmed. Never infer free eligibility from catalog alone.
- Groq voice models (Orpheus) are now excluded from text generation even if stale authorization exists. They remain in the catalog. Codex default is shown as separate because subscription quota is not numerically available; manual chat providers are not in the automatic campaign.

### Campaign via local Codex / PowerShell

`py -3 capacity.py plan` previews without generation. `py -3 capacity.py run --execute --max-calls 20` explicitly runs at most 20 benchmark attempts from the plan. `--headroom 10` is the default. Each call checks current limits again; there is one bounded local wait for minute-window/cooldown and no retry of a failed API request. After a failure that endpoint is skipped for this invocation; other endpoints continue. A subsequent invocation recalculates the plan from persisted results and usage. Stop with Ctrl+C; completed stored runs survive. Do not execute simultaneous campaigns or manual tests during a campaign. An interruption mid-request may still consume quota without a saved result. The CLI does not launch a scheduler in the background or automatically wait until tomorrow.

The `Engineering Advanced 2.0` suite now has 12 independently defined tasks. E09 DC cable optimization, E10 debugging, E11 resource-constrained scheduling, E12 uncertainty. Earlier 1.0 results stay in the database; they are not mixed into 2.0 scores or automatically applied to the new suite. E10 generated code requires independent review (not automatically executed); E01 uses Docker hidden tests. Open-ended grading is still independent/manual or via exported blind packet. The current cross-provider planner is for benchmark execution; production mission routing remains unchanged pending selection and validation.

No API inference was run by the developer for this release. Tests use simulated APIs and isolated temporary databases; Windows DPAPI / real Docker / provider quotas require local verification.

## v0.10.0 — Engineering Tool Ecosystem

Base: v0.9.0, including the Codex Cloudflare fix (catalog uses `name` rather than the internal UUID). Comparison with the two supplied v0.8.2 archives showed that fix was already present. Extract over the existing application while the server is stopped. Back up `%LOCALAPPDATA%\ResearchStudioAI` first; no application database or credentials are included in this archive. Existing suite Engineering Advanced 2.0 and approved profiles remain unchanged.

### Start and setup

- Run `START.bat`, open http://127.0.0.1:8773. Navigate to **Laborator & memorie**.
- Click **Adaugă endpointurile documentate** to register 3 NVIDIA text and 8 specialist candidates without sending API requests. Verify actual free access in your NVIDIA account before enabling them. Catalog registration is not a connection test. Enable text models from the provider settings, specialist models from the new lab section.
- Old NVIDIA RPD settings of exactly 100 are migrated to unspecified (0) on reading and saved on the next configuration write; the prior values are retained in `legacy_rpd`. Other configured values remain unchanged. Set a real daily quota if known. A separate local safety budget defaults to 300 attempts/rolling 24h (configurable 1–10000); a conservative local 30 RPM guard also applies. These are not NVIDIA entitlements. Chat and specialist requests share the provider ledger. Unknown limits do not imply unlimited access. HTTP 429 pauses affected routes.
- For local semantic memory, run `ollama pull embeddinggemma`. Ingest text with source label, then search. The SQLite index resides in `%LOCALAPPDATA%\ResearchStudioAI\semantic\memory.sqlite` (RSA_DATA override supported). Reingestion replaces a source atomically after successful embedding; delete is explicit. No cloud ingestion by default; local memory passages may be forwarded only as part of a separately authorized cloud task. Memory is retrieval, not model training. No automatic ingestion of every mission.
- Specialist adapters: Nemotron 3.5 Embed 1B/8B (text embeddings), Rerank 1B/8B, Parse (PNG/JPEG page up to 1 MB), Cosmos3 Nano Reasoner (image + prompt), Kumo Tabular and Relational (inline JSON). Request parameters are inspectable. Each explicit call consumes provider budget. Actual hosted endpoint entitlement, response shape and hosted Cosmos route remain unverified; no automatic retry/fallback for specialist calls. The Kumo example is a synthetic schema fixture; check the current provider schema before real prediction. Do not send sensitive documents to cloud services without permission.
- Specialist Smoke 1.0 uses fixed synthetic fixtures; results are stored separately. Retrieval measures top-two relevance, Parse/vision check four literal fields, Kumo checks one example prediction. These are smoke tests, not comprehensive accuracy scores; they do not automatically change routing. Failed requests have an error and no score.
- NASA POWER: select coordinates, historical dates (up to 31 days) and supported variables. Explicit fetch saves raw JSON, UTC CSV, source URL, retrieval time, parameter metadata, missing-value counts and SHA-256 manifest. Hash verification establishes integrity of the saved bytes, not the scientific truth of the measurements. Data are gridded estimates, not direct site observations, and not ERA5 altitude profiles. CSV can be attached to a mission; the mission `data` tool also saves the raw data and manifest. No automatic downloads at application start.
- Tool registry detects installed OpenModelica, FreeCAD, Gmsh, CalculiX, OpenFOAM and ngspice. These are detection-only entries, not execution adapters. Python Docker lab, ISA, Crossref, memory and NASA POWER have execution paths. External software is not auto-installed.
- `external_ai` enables cross-provider text routing in a mission, including Gemini when separately selected. Authorized routes are snapshotted at creation; the router uses approved current-suite domain scores, local quotas, and fallback attempts. Gemini and external text calls share the mission call cap. Local tools and specialist calls have their own budget boundaries; specialist operations are explicitly invoked in the lab UI, not yet autonomously delegated by the mission planner. Codex and Ollama remain separate execution providers. Routes not admitted at mission creation are not automatically introduced. The router is not yet a full autonomous optimal scheduler.

### Verification and limitations

`python -m unittest discover -s tests -q` — 98 tests executed: 97 passed, 1 Windows-only test skipped in Linux. `node --check static/ui.js` verifies JS syntax. New tests include quota migration, authorization, shared budget, request shapes, synthetic specialist benchmark persistence, atomic memory replacement, NASA hash/missing data and routing fallback. HTTP and specialist responses in tests are mocked. No real cloud inference, NASA download, billing change, Docker-on-Windows test or end-to-end live Windows UI test performed. DPAPI keys remain in existing storage. Keep backups. Capacity forecast remains a local estimate and includes the NVIDIA operational guard separately from true provider quotas. No full specialized benchmark campaign starts automatically.
