NEXUS — FINAL OPERATIONAL UPDATE / Self-Healing
Bază exactă: nexus-v0.1(20261211-224116).zip (Bridge 0.9.22, AutoSync 0.9.23, Popup Fix 0.9.24).
Candidat final pentru calificare; feature freeze după validarea locală.

INSTALARE
1. Oprește Autopilot, închide NEXUS, salvează backup al aplicației și datelor active.
2. Verifică hashurile fișierelor de bază în MANIFEST_FINAL_OPERATIONAL.json. Dacă există modificări ulterioare Codex, fuzionează selectiv în loc de suprascriere oarbă.
3. Extrage direct în folderul cu START_NEXUS_10.bat; fără folder exterior. Nu instalezi separat cele două patch-uri Self-Healing anterioare.
4. Pornește NEXUS. Nu este necesar reload al extensiei. Testează cu Autopilot OFF înaintea oricărei activări supravegheate.
5. În Brain Direct scrie «stare auto-reparare» pentru diagnostic fără inferență, inclusiv vechimea observațiilor browserului.

INTEGRAT
- Watchdog local, verificare periodică ~15 s; pornire Ollama numai când Autopilot este activ, nu există execuții locale cunoscute și absența procesului și refuzul conexiunii sunt confirmate. Fără kill/unload. Verificare HTTP după intervenție.
- Buget persistent: maximum 2 încercări într-o fereastră de 10 minute, minimum 60 s între încercări și maximum 2 încercări per incident continuu. Nici repornirea aplicației, nici trecerea timpului nu deblochează un incident epuizat fără o verificare HTTP reușită.
- Stări și explicații în Brain Interface, diagnostic tipizat disponibil AML; fără noi drepturi de acțiune pentru model.
- Din propunerea Gemini se păstrează conceptul de monitorizare, buget per incident și comanda de stare; nu se importă automatizările browserului sau comenzi de restart forțat. Taburile fără heartbeat sunt semnalizate, nu reîncărcate/redeschise automat; operatorul verifică manual generarea. Nu se retrimit misiuni și nu se schimbă DOM-ul, bridge-ul, motorul sau permisiunile. Nu este implementată izolarea automată sau realocarea misiunilor prin noul watchdog.
- Nu conține DB, date personale sau configurații. Cheia self_heal_v1 este scrisă normal de aplicație la runtime. Pornirea Ollama necesită psutil; dacă starea proceselor este necunoscută nu se intervine.

VALIDARE
- 107 teste Python selectate PASS; după adăugarea a 3 teste noi, suita watchdog 16/16 PASS (110 teste distincte în total).
- 46 teste JavaScript existente PASS; sintaxă Python verificată.
- Browser Bridge (content.js/background.js/manifest.json), nexus_orchestrator.py și agent_status_bar.py identice byte cu baza.
- Nu s-au rulat Windows/Brave/PySide6/Ollama reale. Testele watchdog sunt simulate; nu confirmă funcționarea în producție. Nu activa Autopilot nesupravegheat înaintea calificării locale.
