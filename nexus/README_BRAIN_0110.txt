NEXUS v0.11.0 — Unified Intelligence / RC1 (DEV4)
PATCH CUMULATIV; candidatul pentru instalare și calificare locală, NU release stabil calificat.
Bază: nexus-v0.1(9).zip (include intervenția Codex 0.9.13) + dezvoltările DEV1–DEV4.
Browser Bridge: 0.9.16.

CE INCLUDE
- Brain Interface, Conversație Live + Neural Flow, inspector contextual, consolă tehnică, istoric persistent, semnale browser, fragment vizibil parțial opțional.
- AML Operational Intelligence: OBSERVE, WAIT, INSPECT, REVIEW_WITH_OPERATOR, RECHECK, FLAG_REVIEW, ESCALATE_REVIEW. Contract JSON închis, verificarea versiunii țintei și a prospețimii observațiilor. Modelul nu autorizează acțiuni externe arbitrare, nu aprobă mandate și nu modifică permisiunile. Learning OFF.
- Analiză automată AML, opțională și persistentă (OFF implicit), funcționează inclusiv când Brain Stream nu este vizibil. Fără inferență periodică în stare sănătoasă; maximum o solicitare la 120s în regimul automat și doar la incidente noi. Analiza poate amâna temporar lansarea locală pentru a evita inferențe concurente; bridge-ul și supervizarea deterministă rămân independente.
- Supervizorul poate pregăti rapoarte de incidente eligibile chiar când o execuție locală este în curs. Rapoartele fără progres sunt conservate, nu confirmate și nu retransmise orb; un incident nu blochează toate misiunile. Rapoartele reale vechi fără intent pot fi conservate după 180s fără observații; semnalele active prelungesc intervalul.
- Escaladare AML: prioritizează raportarea existentă a incidentelor; fără text generat de model în mandatul nou. Dacă raportul a fost deja conservat, numai operatorul poate autoriza o notificare separată de verificare, o dată per versiune. Răspunsul acesteia se păstrează local, nu importă mandate și nu confirmă vechiul raport.
- Control individual: pauză/eliberare coadă, stop cooperativ local, stop al generării ChatGPT pentru o încercare identificată exact și autorizată explicit în desktop. Permis unic 40s, verificări înainte/după obținerea permisului, buton unic și vizibil, fără dialog activ, prompt și ID exacte. Se înscrie o barieră persistentă UNCERTAIN înainte de click; un răspuns întrerupt nu poate deveni automat rezultat complet. Dispariția semnalului Stop nu dovedește anularea efectelor deja produse. Dacă lipsesc dovezile, se refuză acțiunea și se poate deschide chatul manual. Nu este necesară oprirea Autopilotului global.
- Brain Direct: întrebări către AML plus comenzi explicite precum „stop M-047”, „pauză M-047”, „reia M-047”, „escaladează M-045”, „inspectează M-045”. Acțiunile care modifică stări cer confirmare în UI; un text ambiguu nu devine comandă executabilă.
- Text live = fragmente de răspuns vizibil eșantionate la aproximativ 3s pentru încercarea activă a unui worker browser, opțional și temporar. Nu este un stream token cu token, nu este rezultatul final și nu intră în contextul AML. Validarea în Brave este restantă.

INSTALARE (după backup, ideal pe o copie de calificare)
1. Oprește Autopilot și închide NEXUS complet. Păstrează copii ale aplicației și directorului real de date (verifică profilul activ, inclusiv LOCALAPPDATA dacă este cazul).
2. Extrage acest ZIP peste rădăcina nexus-v0.1. Nu extrage peste directorul de date.
3. În brave://extensions apasă Reload pe extensia NEXUS, verifică 0.9.16, reîncarcă taburile asociate.
4. Pornește START_NEXUS_10.bat; păstrează Autopilot OFF până la verificările din QUALIFICATION_RC1.txt.
5. Nu șterge DB, sessionStorage sau evidențele de livrare pentru a forța o deblocare. Patch-ul nu include DB/configurații personale. Setările noi sunt create la folosire în tabela existentă settings.

VALIDARE ȘI LIMITĂRI
- 131 teste Python PASS, 3 Qt SKIP (134 descoperite în suitele enumerate în VALIDATION_BRAIN_0110.txt), 35 teste JavaScript PASS. Total PASS 166, excluzând SKIP. Testele folosesc baze temporare și DOM/HTTP simulate. Nu a fost executată nicio misiune reală.
- Testele Qt complete, Brave/Windows, Ollama și consumul real de resurse nu au fost calificate; test_aml_integration_004 nu a putut fi importat fără PySide6. Cauza exactă a unui HTTP 400 anterior send_intent rămâne neconfirmată pe calculatorul operatorului.
- Stop este o cerere unică de oprire a generării, nu un rollback al fișierelor sau operațiunilor agentului. Taburile suspendate complet, UI modificat sau semnale incomplete pot necesita intervenție manuală.
- NEXUS RC1 finalizează implementarea funcțiilor în limitele de mai sus; nu certifică fiabilitatea în condiții reale. Consultă QUALIFICATION_RC1.txt înainte de activarea pe proiectul real.
