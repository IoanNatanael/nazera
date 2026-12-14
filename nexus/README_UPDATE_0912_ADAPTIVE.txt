NEXUS — Browser Bridge 0.9.12
Adaptive Decision & Autonomous Recovery Engine
Actualizare cumulativă pentru nexus-v0.1(8).zip sau patch 0.9.11.
Interfața desktop rămâne versiunea existentă.

INSTALARE
1. Oprește Autopilot și închide NEXUS, după ce ai verificat activitățile în curs.
2. Salvează o copie a directorului și a datelor persistente (%LOCALAPPDATA%\NEXUS sau NEXUS_USER_DATA_DIR).
3. Extrage arhiva în directorul care conține nexus_orchestrator.py și START_NEXUS_10.bat; acceptă înlocuirea fișierelor incluse. Arhiva nu conține baze de date sau conversații.
4. În pagina de extensii a browserului, apasă Reload pe NEXUS Bridge; verifică versiunea 0.9.12. Reîncarcă taburile înregistrate.
5. Pornește START_NEXUS_10.bat; verifică rolurile și URL-urile; activează Autopilot numai după această verificare.
6. Nu șterge misiuni, rapoarte sau chei sessionStorage/SQLite pentru a forța deblocarea.

PERCEPTION / DECISION
- Observarea DOM separă generarea, raționamentul, reconectarea, dialogurile modale, drafturile operatorului și controalele aferente răspunsului.
- Stop/raționament/reconectare/dialog activ: așteaptă. Nu trimite alt prompt și nu confirmă finalizarea.
- Copy al răspunsului: stabilitate 3s; feedback de tură + composer disponibil: stabilitate 8s. Identitatea mesajului, textul și tipul de dovadă trebuie să rămână stabile. Absența Stop singură nu este suficientă.
- Nu suprascrie drafturi. Nu acordă modelului local dreptul de a decide sau modifica permisiunile. Deciziile de comunicare sunt deterministe.

RECOVERY
- Identitatea unei încercări 0.9.12, URL-ul și dreptul unic de click sunt păstrate în SQLite. Dacă răspunsul local la primul poll s-a pierdut, dar încă nu a fost acordat dreptul de click, aceeași încercare poate fi oferită din nou, fără a crea altă misiune.
- Odată acordat dreptul de click, orice eroare de transport sau requeue este tratată conservator: nu se execută automat o nouă încercare. Permisul și originea sunt scrise împreună în SQLite.
- Pentru încercări UNCERTAIN fără rezultat parțial salvat și cu dovadă persistentă a originii, workerul inactiv poate verifica maximum 8 încercări: prompt exact, ID unic, exact un răspuns înaintea următoarei ture a utilizatorului, mesaj identificabil, Copy aferent și stabilitate 8s. Nu se apasă Send și nu se descarcă fișiere istorice. Un rezultat text valid poate deveni RESULT_READY și fi raportat din nou, fără a crește attempts.
- Captura istorică nu este o validare semantică a raportului. Răspunsurile parțiale deja salvate, artefactele istorice, lipsa provenienței și cazurile ambigue rămân pentru verificare.
- O repornire păstrează UNCERTAIN pentru încercările browser care au permis de click persistent. Execuțiile locale și cazurile fără dovadă urmează procedura conservatoare existentă.

SUPERVISOR
- NUDGE fără progres: păstrează raportul, eliberează canalul; nu îl marchează confirmat. Prag 180s pentru NUDGE fără intenție, 600s pentru intenție existentă sau ultima stare GENERATION_ACTIVE. Limita absolută de observare pentru un raport cu intenție este 125 min. Un heartbeat recent de generare protejează raportul până la limita absolută; aceasta nu întrerupe generarea în browser.
- Raport cu misiuni șterse sau versiuni de rezultat schimbate: nu primește permis nou de trimitere. Se păstrează separat; rezultatul nou nu este ascuns.
- Decizia independentă nouă a Coordonatorului poate fi citită separat. Răspunsul tardiv la un raport deja amânat este păstrat fără import automat de mandate. Un răspuns la un raport amânat nu confirmă raportul.
- Rapoartele amânate reale sunt menționate, limitat, în rapoartele reale ulterioare; textul integral nu este retrimis automat. Dacă nu există activități ulterioare, operatorul trebuie să verifice raportul amânat, folosind nexus_recovery.py.
- Misiunile noi aprobate au prioritate față de reconcilierea istorică pasivă. Blocajele UNCERTAIN pot fi raportate independent de alte misiuni active.
- Poll local cu timeout 10s; reia observarea la focus/visibilitychange. Nu se adaugă permisiuni de browser, alarme periodice de trezire sau mecanisme de ocolire a suspendării taburilor.

VERIFICARE RAPOARTE AMÂNATE
  py -3 nexus_recovery.py
  py -3 nexus_recovery.py --report REP-... --out raport_recuperat.txt
Pentru altă locație a bazei: --db "C:\cale\nexus_v09.sqlite3". Scriptul este read-only; nu suprascrie fișiere existente. Un raport amânat nu este un raport confirmat.

VALIDARE LOCALĂ
62 teste Python PASS, 22 teste Node PASS (84 în total, dintre care 23 noi față de 0.9.11).
  py -3 -m unittest test_adaptive_0912 test_recovery_0911 test_acceptance_20 test_coordinator_decision_update test_v09.TestOrchestratorAndBridge.test_local_bridge_http_roundtrip -q
  node --test test_adaptive_0912_browser.cjs test_recovery_0911_browser.cjs test_r3_browser_bridge.cjs test_coordinator_decision_browser.cjs
  node --check browser_bridge/content.js
  py -3 -m py_compile nexus_orchestrator.py nexus_recovery.py
Teste cu baze temporare, bridge HTTP local și DOM simulat. Nu este o calificare integrală Windows/Brave/Chrome; PySide6 nu este disponibil în mediul de testare. Nu au fost rulate Codex/Ollama sau agenți reali. Nu garantează interpretarea tuturor versiunilor viitoare ale DOM și nici progresul când serviciul este indisponibil, tabul este suspendat complet sau operatorul trebuie să confirme o acțiune.

DECIZII ȘI LIMITĂ
Patch-ul nu modifică modelele, reasoning, permisiunile, repository-ul NAZERA, sandbox-ul sau autoritatea Coordonatorului. Nu implementează analiză vizuală a pixelilor, ci semnale DOM. Pragurile, numărul de candidați și limitele de reconciliere sunt alegeri conservatoare pentru a evita duplicatele. Misiuni vechi fără proveniență 0.9.12 pot necesita recuperare manuală, în loc de acceptare automată. Nu este necesară migrarea manuală a bazei; se folosește tabelul settings existent. Un rezultat capturat nu certifică faptul că misiunea a fost executată corect.

ROLLBACK
Oprește NEXUS și restaurează fișierele din copia de siguranță; reîncarcă extensia. Nu șterge setările și rapoartele de recovery create în baza de date.
