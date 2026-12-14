# NICE 0.3 — Trusted Local Workspace & Explicit Memory

## Obiectiv și decizie de design

NICE devine asistent general pentru lucrul local, inclusiv inginerie, nu exclusiv agent de inginerie. Prioritatea este integritatea fișierelor și a cerinței utilizatorului. Acest candidat introduce în chatul local interactiv o etapă deliberat **neaplicabilă automat**: analiză protejată + propuneri de modificări. Nu este încă un agent calificat pentru modificarea autonomă a PC-ului.

## Instalare

- PATCH cumulativ include actualizările Local Chat HIGH, NICE 0.2 și NICE 0.3, relativ la arhiva inițială `nexus-v0.1(7).zip`. Se poate aplica peste NICE 0.2, dacă nu ai schimbat aceleași fișiere între timp.
- Închide NEXUS, dezactivează execuțiile active, fă backup codului și datelor. Copiază conținutul folderului `nexus-v0.1` din PATCH peste instalarea ta. Nu înlocui datele sau profilul browserului. Dacă ai alte modificări locale, compară înainte de înlocuire.
- FULL este copia de cod a proiectului, nu backup pentru conversații. Nu conține baze de date, profile de browser, cache sau jurnale personale.
- Pornește `START_NEXUS_10.bat`. Versiunea afișată a aplicației rămâne v0.10.1; versiunea subsistemului NICE este 0.3.
- La deschiderea bazei existente, `CREATE TABLE IF NOT EXISTS local_chat_memory` adaugă tabelul de memorie fără a șterge datele existente. Backup-ul rămâne recomandat.

## 1. Analiză protejată a workspace-ului (chat interactiv)

- În meniul de acces al v0.10, `Read-only` permite numai instrumentele de citire locale dedicate. `Previzualizare` permite și `preview_file_change`, fără scriere. Conversația pură și analiza imaginilor rămân fără instrumente.
- Selecțiile istorice `workspace-write`/`full-pc` din chat devin previzualizare, respectând politica globală read-only dacă aceasta este activă. Noua interfață nu oferă acces complet PC în chat. Aceasta este o modificare deliberată a comportamentului anterior.
- Backendul v0.10 leagă conversația de workspace-ul validat; dacă workspace-ul global este schimbat, refuză analiza în conversația veche și cere o conversație nouă. Nu alege singur un alt director. Un chat fără workspace asociat îl fixează la prima analiză protejată.
- Filtre de cale relativă și verificări pentru traversări, căi absolute/UNC, dispozitive și stream-uri Windows, symlink/reparse, tipuri speciale de fișier, câteva directoare/nume sensibile uzuale. Refuz pentru rădăcina discului sau directorul home întreg. Nu reprezintă o clasificare exhaustivă a datelor sensibile.
- Un model care emite `write_file`, `run_shell`, `git_info` sau alt instrument nepermis nu primește execuția respectivă, indiferent de `reasoning` sau selecția istorică `full-pc`. Allowlist separat la granița execuției, nu doar în prompt. Citiri protejate de maximum 64 MiB per fișier; limitele mai mici existente pentru text rămân.
- Previzualizare numai pentru tipurile text enumerate, până la 64 KiB și 2500 linii, fără creare de directoare. Se afișează calea, tipul propunerii (create/replace/unchanged), hashurile SHA-256 ale conținutului existent și propus, diff-ul și informațiile despre terminatorii de linii. Diff peste 10.000 caractere marcat trunchiat. Nu aplică, nu șterge, nu redenumește și nu rulează nimic. Propunerea nu este un patch aplicabil automat și nici o copie completă dacă diff-ul e trunchiat.
- Dacă modelul declară în mod greșit că a aplicat o propunere, textul terminal este înlocuit cu raportul determinist al previzualizării; starea rămâne BLOCKED pentru aplicare. Jurnalul din activitate afișează previzualizarea în formă lizibilă. Confirmările de citire includ numărul operațiilor observate și al erorilor, nu dovada că analiza semantică este corectă.
- În HIGH, review-ul compară cererea inițială, nu întregul istoric ca mandat activ. Pentru propuneri scurte și complete, review-ul fără instrumente evaluează diferențele. Dacă dovezile sunt incomplete sau review-ul propune corecții neintegrate în diff, rezultatul rămâne neconfirmat. Niciun verdict AI nu poate autoriza aplicarea. Limitele NICE 0.2 rămân.
- Interfața veche v0.9 are și ea restricția non-mutantă la apelul direct de chat-agent; memoria explicită, fixarea nouă a workspace-ului și prezentarea specială a diff-ului sunt integrate în v0.10, nu complet portate în UI v0.9.

## 2. Memorie explicită locală (v0.10)

Comenzi directe, fără apel Ollama:
- `/memorie tensiune nominala = 12 V` — adaugă sau actualizează o valoare declarată de utilizator.
- `/memorie tensiune nominala` — citește exact cheia.
- `/memorie` — listează memoria activă a conversației.
- `/uita tensiune nominala` — scoate cheia din memoria activă. Istoricul original rămâne; informația poate încă apărea în alte mesaje vechi ori backup-uri. Nu este ștergere completă a datelor.

Cheile sunt normalizate pentru majuscule și diacritice, maximum 32 intrări/conversație, maximum 1000 caractere/valoare. Izolare prin ID de conversație; nicio învățare automată din răspunsurile AI, fișiere sau rapoarte. În ruta de conversație pură, se recuperează maximum patru intrări relevante cu buget limitat, numai lexical și pe chei. Valorile nu sunt fapte verificate independent și nu sunt instrucțiuni sau permisiuni. Comenzile istorice și răspunsurile lor sunt excluse din contextul modelului și din reluarea sarcinii. Nu injectează memoria în analiza imaginilor, reluare ori fluxul instrumentelor. Pentru consultarea deterministă în mod Read-only/Previzualizare folosește `/memorie cheie`. Memoria este stocată în SQLite local, nu criptată separat. Evită stocarea secretelor.

## 3. Verificare și limitări

- 69 fișiere Python verificate sintactic prin AST. 18 teste offline NICE 0.3 și 3 teste noi Qt (neexecutate aici).
- Suita extinsă selectată: `test_v09 test_acceptance_20 test_nice_memory_safety test_nice_cognitive test_local_chat_quality test_chat_continuity test_interactive_budget_update test_local_chat_quality_ui`: 111 teste — 103 PASS, 0 FAIL, 8 SKIP (PySide6 indisponibil). În suita extinsă a fost simulată detecția executabilului Codex pentru testul preexistent cu runner fals; niciun Codex CLI real nu a fost rulat. Testele noi folosesc directoare temporare și Ollama simulat. Raport: TEST_RESULTS_NICE_03.txt.
- Nu a fost executat modelul Ollama de pe Windows, nu au fost validate UI Qt, punctele de reparsare reale Windows, concurența adversarială a sistemului de fișiere sau toate suitele preexistente. Nu este un sandbox OS; verificarea căilor și citirea ulterioară pot avea o fereastră de schimbare concurentă. Nu utiliza workspace-uri controlate de procese neîncrezătoare pentru calificare. Datele aplicației (jurnale, SQLite, atașamente) continuă să fie salvate normal. Nu este promisiunea că nicio parte din aplicație nu scrie pe disc.
- Autopilot, browser bridge, Codex și căile de execuție ale misiunilor externe/manuale din pagina de misiuni nu sunt schimbate. Ele pot păstra permisiunile anterioare; această etapă nu califică autonomia întregului NEXUS. Nu extinde permisiunile și nu introduce execuții shell noi.
- NICE 0.3 nu include aplicare efectivă a modificărilor, aprobări tranzacționale, backup/rollback automat, memorie semantică globală sau benchmark live de inteligență. Acestea rămân etape distincte. Un model local poate propune conținut greșit; review-ul aceluiași model nu dovedește corectitudinea.

## 4. Teste manuale recomandate

Într-un director temporar dedicat, creează `test.txt` cu text de probă și deschide o conversație nouă legată de acel director. Selectează HIGH și `Read-only` pentru citire; apoi `Previzualizare` pentru o cerere de modificare. Verifică jurnalul de activitate și compară manual fișierul înainte/după — trebuie să rămână identic. Dacă politica globală e read-only, previzualizarea nu este disponibilă. Nu folosi fișiere personale la primele teste.

Schimbă directorul global și încearcă o nouă analiză în conversația veche: trebuie refuzată înaintea apelului modelului. Într-o conversație separată, testează comenzile de memorie, închide/redeschide NEXUS, verifică persistența și izolarea. Comenzile nu trebuie să declanșeze Ollama.

```bat
py -3 -m unittest -v test_nice_memory_safety test_nice_cognitive test_local_chat_quality test_chat_continuity test_interactive_budget_update
set QT_QPA_PLATFORM=offscreen
py -3 -m unittest -v test_local_chat_quality_ui
```

Următoarea etapă recomandată: design și calificare pentru aplicarea strict autorizată a unor schimbări locale, cu identificarea exactă a țintei, revizuire umană și verificare după modificare. Nu activa autonomie de modificare înaintea validării acestei etape.
