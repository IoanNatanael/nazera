NEXUS v0.12.0 — NX-E5 / Offline provider comparison
Cumulativ CCO-01–08 + NX-E1–E5. Toate intrările NX-E4 conservate identic.

Scop: evaluarea manuală a răspunsurilor la același fixture sintetic NX-E2, fără apeluri API, fără execuție de cod candidat, fără selecție operațională. Reutilizează evaluatorul Gemini și grade() existente. Nu adaugă un launcher, un agent sau o integrare de rețea.

Inventar din sursa de bază: test_nemotron_executor.py testează profilul NVIDIA prin launcherul existent bazat pe Codex și refuzul fallback-ului la eșec. Testul sursă verifică și un gate explicit de transfer de date. Aceasta este dovadă a integrării existente în cod, nu dovadă că Nemotron funcționează acum sau este independent de Codex. Nu modificăm această integrare.

Utilizare offline, după obținerea manuală și autorizată a unor răspunsuri la exact același fixture sintetic (vezi qualification/nx_e2/input/TASK.txt și aml/gemini_fixture.py, FIXTURE_PROMPT). Nu furniza chei API sau cod privat în fișierele de comparație. Exemple de căi fictive:
  py -3 nexus_provider_compare.py --submission nvidia nvidia_response.json --submission groq groq_response.json --submission openrouter openrouter_response.json
  py -3 nexus_provider_compare.py --submission gemini gemini_response.json --submission opencode opencode_fixture.json --submission ollama ollama_fixture.json

Formate acceptate: Gemini — corp JSON generateContent complet; NVIDIA/Groq/OpenRouter — corp JSON Chat Completions standard, o singură alegere text, finish_reason=stop; Codex/OpenCode/Ollama — răspunsul final în JSON-ul fixture-ului, nu loguri CLI. Formatele sunt contracte locale de import; nu s-a verificat compatibilitatea endpointurilor reale. Datele sunt citite din fișierele indicate explicit, maxim 64 KiB fiecare. Nu se caută sau deschid fișiere de configurare/chei, nu se salvează rezultate automat. Returnează exit 0 numai dacă toate intrările trec criteriile statice; altfel exit 1 sau 2 la utilizare incorectă. Un PASS nu demonstrează performanță generală, proveniența răspunsului, costul sau execuția reală. Etichetele furnizorilor sunt declarate de operator; tokenii sunt doar valori raportate în răspuns. Nu comparăm timpii, nu atribuim un clasament automat și nu promovăm executanții. Formatele neacceptate, răspunsurile incomplete și tool calls sunt respinse. Nu se execută sursa propusă.

Instalare: oprește Autopilot, închide NEXUS, salvează backup. Compară hashurile NX_E5_MANIFEST.json, extrage în rădăcina aplicației. Nu suprascrie schimbări locale neprevăzute. Nu necesită reload Brave. Nu modifică orchestratorul, baza operațională sau setările. Manifestele precedente sunt istorice; NX_E5_MANIFEST.json este manifestul curent.

Validare: 12 teste noi, 128 teste selectate PASS în Linux; numai răspunsuri simulate, fără rețea sau API real, fără Qt/Windows. NX-E5 oferă comparație offline, nu calificare operațională NVIDIA/Groq/OpenRouter. Nu am instalat OpenCode. NX-E3, NX-E4 operațional, NX-E6, NX-E7 și CCO-09 rămân deschise. NEXUS rămâne privat.
