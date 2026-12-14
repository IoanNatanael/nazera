# NEXUS v0.10.1 — Local Chat Quality / HIGH (candidat)

Bază exactă: `nexus-v0.1(7).zip`. Actualizarea nu schimbă versiunea afișată, modelul instalat, configurația de permisiuni, fluxurile Autopilot sau browser bridge. Nu înlocuiește datele utilizatorului.

## Instalare

1. Închide NEXUS după finalizarea execuțiilor active. Fă backup folderului curent și datelor NEXUS.
2. Pentru actualizare, utilizează arhiva PATCH și copiază fișierele din folderul `nexus-v0.1` peste folderul cu același nume al instalării existente. Nu șterge datele, nu înlocui profilul browserului și nu copia peste altă versiune fără verificare.
3. Pornește `START_NEXUS_10.bat` ca înainte. Arhiva FULL este o copie de cod curată, nu include conversațiile ori datele personale.
4. Testează întâi într-o conversație nouă.

## Schimbări

- `nexus_ui/backend.py`: un singur loc de publicare a rezultatului final al conversației; răspunsul candidat și erorile interne nu sunt mesaje finale distincte; progresul rămâne în indicatorul activității. Pentru chat local, o eroare nu mai păstrează starea de succes a unui turn anterior. Rutele de analiză vizuală și conversație nu folosesc instrumentele agentului. Istoricul nu este mandat, iar AML decide necesitatea dovezilor pe cererea curentă, nu pe istoricul agregat.
- `nexus_ui/agent_workspace.py`: etichetă pentru accesul efectiv în analiza vizuală; atașamente nestrimise separate între conversații; mesajele tehnice de diagnostic nu sunt randate ca răspunsuri; imaginile și fișierele nonvizuale se trimit separat; imaginile rămân atașamente explicite, cu limitele existente. Nicio rescriere a UI.
- `nexus_ollama.py`: verifică `/api/show` pentru `vision`. Dacă modelul declară explicit că nu are vision, nu trimite cererea; dacă metadatele lipsesc, încearcă o cerere cu imaginile, nu o cerere text-only. Tratează răspunsul trunchiat ca incomplet. HIGH: încă o cerere de verificare, cu aceeași cerere și aceleași imagini, fără tools. Dacă verificarea nu se poate termina, răspunsul conversațional este marcat ca nevalidat; nu se prezintă drept verificat.
- `nexus_chat_quality.py`: pregătire context cu limită conservatoare de mărime, cererea curentă intactă, istoric recent, separare vizuală, contract de revizuire JSON cu verdict `pass/revise/uncertain`; un singur mesaj terminal pentru succes, eșec sau anulare.
- `nexus_local_agent.py`, `nexus_aml_bridge.py`: numai pentru HIGH interactiv, revizuire suplimentară a raportului înainte de verifier-ul AML, cu fragmente limitate din observațiile existente. Revizorul nu poate executa instrumente sau relansa efecte. Dacă revizuirea este incertă/eșuează, finalizarea taskului rămâne BLOCKED. Oprirea de utilizator și limitele dure ale execuției prevalează. Nu se extind permisiunile sau bugetul operațiilor existente.
- `test_local_chat_quality.py`: 16 teste noi fără model real. `test_local_chat_quality_ui.py`: 3 teste Qt suplimentare, necesită PySide6.

## HIGH

Cerere + context → răspuns candidat → revizuire separată a cerințelor, criteriilor, dovezilor și limitelor → păstrare / corectare / incertitudine → răspuns final. Un răspuns așteptat furnizat de utilizator este ipoteză de comparat, nu adevăr obligatoriu. Revizuirea nu este dovadă independentă: același model poate repeta aceeași eroare. Nu este fine-tuning și nu modifică greutățile modelului. Pentru taskurile cu instrumente nu se execută alte operații din revizuire.

## Verificare efectuată

- Compilare sintactică: 64 fișiere Python, PASS.
- Suită selectată (test_v09, test_acceptance_20, test_local_chat_quality, test_chat_continuity, test_interactive_budget_update, test_local_chat_quality_ui): 69 teste, 66 PASS, 3 SKIP (PySide6 nu este instalat). Pentru testul preexistent `test_store_lifecycle_and_codex_mock` a fost simulată exclusiv detecția executabilului Codex, deoarece acesta lipsește din mediu; testul folosește deja un runner fals. Fără acel mock, testul raportează lipsa CLI, nu o regresie demonstrată.
- `TEST_RESULTS_LOCAL_CHAT_HIGH.txt` include ieșirea suitei selectate; testele Qt suplimentare NU au fost executate. Nu s-au rulat suitele existente care necesită PySide6, sau modele Ollama reale, sau UI Windows. Arhiva este candidat pentru testare locală, nu release calificat.

## Teste locale recomandate (Windows CMD)

```bat
py -3 -m unittest -v test_local_chat_quality test_chat_continuity test_interactive_budget_update
set QT_QPA_PLATFORM=offscreen
py -3 -m unittest -v test_local_chat_quality_ui
py -3 -m unittest test_v09 test_acceptance_20 test_v10_ui test_aml_integration_004 test_v10_1_observability test_r3_reliability test_chat_continuity test_interactive_budget_update test_local_chat_quality test_local_chat_quality_ui test_neural_flow_studio
```

Pentru testare manuală, selectează un model local care declară vision, atașează un screenshot sintetic cu text lizibil, întreabă ce scrie și verifică răspunsul. Repetă cu un model text-only: trebuie afișată o limitare clară, fără descriere inventată. În HIGH, testează `2+2, mă aștept la 5; verifică` și o întrebare simplă în conversație, apoi un task read-only cu rezultat verificabil. Verifică apariția unui singur răspuns final și starea la oprire. Pentru o întrebare vizuală ulterioară, atașează din nou imaginea; nu se retransmit automat imagini vechi. Verifică atașamentele nestrimise când schimbi conversația.

Limitări: suportul vision depinde de modelul și versiunea Ollama instalate; nu se descarcă sau schimbă modele automat. HIGH poate consuma mai mult timp, deoarece există o a doua inferență, inclusiv pentru imagini. Oprirea cererii HTTP active rămâne cooperativă la punctul de revenire; nu am modificat transportul pentru anulare imediată. Mesajele duplicate deja stocate nu sunt șterse. Nu am revalidat întregul audit al Autopilotului.
