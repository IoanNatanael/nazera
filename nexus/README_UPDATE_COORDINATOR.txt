NEXUS — Coordinator Decision Update (browser bridge 0.9.21)

Bază: arhiva furnizată nexus-v0.1(6).zip.
Instalare:
1. Oprește Autopilot și închide NEXUS.
2. Fă backup folderului original. Extrage acest ZIP direct peste conținutul
   folderului NEXUS, cu suprascriere; nu crea un director imbricat suplimentar.
3. Repornește NEXUS. În Brave, deschide brave://extensions și reîncarcă
   extensia locală NEXUS (dacă nu este reîncărcată automat). Reîmprospătează
   taburile ChatGPT. Bara extensiei trebuie să arate NEXUS 0.9.21.
4. Folosește Trimite → NEXUS pe mesajul final al Coordonatorului.

Comportament:
- Păstrează status, motiv și referințele pending_missions din JSON.
- Distinge WAITING, BLOCKED, STANDBY, RESUME_EXISTING_WORK, UNCERTAIN,
  ROADMAP_COMPLET și recepția de mandate noi.
- Arată numărul de misiuni noi efectiv adăugate, nu doar extrase, și
  misiunile deja înregistrate. Verifică dacă ID-urile pending există local.
- Nu importă automat pending_missions drept mandate noi și nu retransmite
  automat misiuni existente.
- Nu declară roadmapul complet din simpla apariție a cuvântului ROADMAP_COMPLET
  în motiv sau text. Acceptă confirmarea explicită, cu verificarea contradicțiilor.
- Pentru JSON cu zero mandate nu lansează o nouă verificare automată doar
  din cauza listei goale. Mecanismele existente de raportare rămân.
- La prima pornire Autopilot în stare goală, fără o decizie recepționată,
  trimite o singură întrebare către Coordonator prin canalul existent. Un
  răspuns explicit WAITING/STANDBY nu declanșează întrebări repetate.
- Detectarea răspunsului curent ignoră nodurile ascunse și recunoaște
  containerele de asistent folosite de ChatGPT când lipsește atributul rolului.
- JSON-ul de decizie cu `pending_missions`, dar fără `missions`, este citit
  determinist: referințele rămân doar referințe, iar ID-urile lipsă sunt afișate.
- Bara arată recepția și starea; motivul este disponibil la hover când există.
- La pornirea Autopilot, așteaptă până la 75 de secunde ca taburile mapate să
  se conecteze și pornește mai devreme dacă toate sunt gata. La expirare,
  pornește cu rolurile disponibile și afișează un avertisment cu cele offline;
  dacă puntea browser nu este disponibilă, nu așteaptă.
- Modificări limitate la inițierea întrebării către Coordonator, parser,
  recepție, afișarea deciziilor și recunoașterea butonului de trimitere
  ChatGPT. Nu se extind permisiunile sau mecanismele de execuție. Nu se copiază
  baze de date, date personale, atașamente, chei sau configurații ale utilizatorului.

Validare anterioară: 15 teste Python focalizate (inclusiv HTTP localhost cu execuția
background dezactivată) și 7 teste JavaScript offline (4 noi + 3 existente)
au trecut. Regresia extinsă a întâmpinat lipsa Codex CLI și PySide6;
Brave/Windows și Ollama live nu au fost validate. Nu se pretinde
calificare completă a capturii browserului sau a execuției reale.
Validare readiness: cele două teste noi au trecut (tab conectat cu întârziere
și pornire cu conectivitate parțială după timeout). În suita observability,
un test existent pentru HTTP localhost a expirat; restul de șapte au trecut.
