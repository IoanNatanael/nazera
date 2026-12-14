NEXUS v0.11.0 RC2 — Unified Intelligence + NICE 1.2
Actualizare cumulativă, cod sursă, pentru calificare locală supravegheată.

BAZĂ ȘI FUZIUNE
- nexus-v0.1(9).zip + NEXUS_0.11.0_RC1_Unified_Intelligence.zip: bază operațională.
- NEXUS-NICE-1.2-full(1).zip: îmbunătățirile Local Agent / Ollama.
- Browser Bridge rămâne 0.9.16, identic cu RC1. Nu s-au importat versiunile
  mai vechi ale browser bridge, parserului Coordonator, recuperării, raportării,
  protecției de transmitere sau reconectării browserului din ramura NICE.
- Fuziune selectivă: nexus_aml_bridge.py, nexus_ollama.py,
  nexus_orchestrator.py, nexus_ui/backend.py. Se păstrează funcțiile RC1 și se
  adaugă numai modificările NICE de chat local, memorie, feedback și workspace.
- Consola RC1 a fost păstrată: schimbarea NICE din update_diagnostic utiliza
  variabila expanded nedefinită în acel context. Testul worker HTTP RC1 a fost
  păstrat; versiunea NICE nu furniza attempt_id și conversation_url.
- Modelele existente nu sunt schimbate/descărcate, Learning rămâne OFF.
  Cele două moduri folosesc același AML și același lock de inferență Ollama.

CE POȚI TESTA
1. Brain Interface: flux live, Neural Flow, inspector, decizii, recuperare,
   pauză/stop individual, escaladare, analiză AML opt-in (OFF implicit).
2. Agent local: un răspuns terminal, HIGH cu verificări limitate, aritmetică
   deterministă, profil/adaptare model, context și memorie explicită per chat,
   feedback per răspuns, planificare, JSON, documente și analiză imagini/capturi.
3. Workspace protejat: citire, previzualizare și modificări limitate ale unor
   fișiere text numai după confirmare manuală, backup și restaurare.
   Fără a extinde permisiunile agentului local sau a transfera acestea în AML
   operațional; modurile vechi full-PC/workspace-write din chat sunt tratate ca
   previzualizare protejată. Nu este sandbox OS și nu este autonomie PC calificată.
4. Model advice și benchmark sintetic; feedbackul nu este antrenare automată.

INSTALARE PE COPIE (recomandat)
1. Închide NEXUS și oprește Autopilot. Fă backup codului și profilului activ de
   date, de regulă %LOCALAPPDATA%\NEXUS (sau NEXUS_USER_DATA_DIR).
2. ZIP conține wrapper-ul nexus-v0.1. Copiază CONȚINUTUL acestuia peste rădăcina
   instalării, nu crea nexus-v0.1\nexus-v0.1. Nu șterge fișierele existente.
   Config/aml conține aceleași fișiere implicite în ambele arhive; dacă ai
   configurat local acele politici/profiluri, păstrează configurația locală.
   Nicio bază, jurnal personal, profil browser, mapare de echipă sau artefact
   de continuitate nu este inclus. Nu înlocui datele utilizatorului.
3. Dependențe: python -m pip install -r requirements.txt
   Opțional pentru PDF: python -m pip install -r requirements-desktop.txt
4. Reload la extensia Brave (brave://extensions), verifică 0.9.16 și reîncarcă
   taburile asociate. Rulează START_NEXUS_10.bat. Menține Autopilot OFF la pilot.
5. Store creează automat tabelele local_chat_memory și local_chat_feedback
   dacă lipsesc. Nu sunt necesare editări SQL manuale. Testul migrării folosește
   exclusiv o bază temporară. Backup înainte de deschiderea bazei reale.

VALIDARE ACTUALĂ RC2
- NICE selected offline: 316 descoperite, 288 PASS, 28 SKIP, 0 FAIL/ERROR.
  A fost simulat doar discovery Codex pentru testul cu runner fictiv.
- RC1 suites distincte: 91 descoperite, 88 PASS, 3 SKIP, 0 FAIL/ERROR.
- Integrare RC2: 4/4 PASS (migrare, lock partajat, izolare chat, parser).
- JavaScript: 35/35 PASS.
- Total distinct: 415 PASS, 31 SKIP. Python: 380 PASS; JS: 35 PASS.
- Testele Qt complete, Ollama live, Windows și Brave nu au fost calificate.
  Testele locale rămân de rulat cu date sintetice și proiecte de test.
- Rapoartele originale RC1/NICE sunt documente istorice, nu validări RC2.
  Vezi VALIDATION_RC2_NICE.txt și QUALIFICATION_RC2_NICE.txt.
