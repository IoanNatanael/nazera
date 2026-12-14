NEXUS v0.11.2 — Stabilization R1 (DELTA PATCH)
Bază: patch-ul Gemini NEXUS_v0.11.2_Complete_UX_and_Brain_PATCH.zip, peste sursa nexus-v0.1(20261213-190949).zip.

INSTALARE
1. Oprește Autopilot și închide NEXUS. Nu relansa misiuni pentru testare.
2. Fă backup fișierelor din MANIFEST_STABILIZATION_R1.json. Verifică expected_previous_sha256 pentru fiecare înainte de suprascriere; dacă există diferențe neexplicate, nu suprascrie orbește, cere compararea delta.
3. Extrage ZIP direct în rădăcina nexus-v0.1 (peste v0.11.2). Nu se instalează peste o versiune mai veche fără patch-ul Gemini.
4. Execută testele locale relevante cu interpretorul Python al aplicației (comanda de mai jos). Verifică vizual Windows/Qt înainte de a porni Autopilot.
5. Browser Bridge nu a fost modificat. Nu este necesară reîncărcarea extensiei din cauza acestui delta.

MODIFICĂRI
- REPORT_ACK: ACK acceptat local / respins / neconfirmat; REPORTED este stare în registru, nu acceptare tehnică. BRIDGE_DISPATCH și DISPATCHED sunt pregătire, nu livrare; CANCELLED este anulare, nu finalizare/raportare.
- Brain Direct: parserul existent rămâne primul. Fallback model local numai dacă Ollama este furnizorul activ, AML activ și modelul disponibil. Clasifică solicitarea explicită pentru un singur ID în STOP/PAUSE/RESUME; JSON strict, fără payload, fără execuție directă. Modelul nu poate genera mandate, schimba furnizori, permisiuni ori mesaje către Coordonator. În Codex, regula metadata-only existentă rămâne; clasificarea liberă în cloud nu a fost activată. Când modelul local este ocupat, fallback-ul poate fi indisponibil. Nu s-au rulat inferențe reale.
- Confirmare naturală: identitate exactă, revizie, attempt/token, context, text integral, expirare 60 s; propunerea este invalidată dacă acestea se schimbă. Solicitările compuse au rezultate separate; dacă prima acțiune este refuzată, a doua nu este trimisă automat. ACCEPTAT înseamnă solicitare acceptată, nu efect final confirmat.
- Setări: salvarea păstrează combinațiile existente primary_provider/codex_mode, sandbox, workspace, fallback și autorizările cloud/Nemotron dacă operatorul nu le editează explicit. Configurațiile nealiniate sunt afișate ca existente, fără normalizare implicită; editările concurente sunt detectate. Nu se extind permisiuni.
- GitHub-only NAZERA: actualizare protocoale, continuitate și prompturi pentru încercări NOI, inclusiv executanți locali. Politica este versionată la dispatch în settings; prompturile istorice rămân identice pentru reconciliere. Respectarea accesului, publicării și preluării GitHub nu este verificată automat de acest patch. Nu s-au modificat porțile ArtifactStore sau regulile de recuperare. Mandatele istorice care cer ZIP-uri locale necesită revizuire explicită, nu rescriere automată. Excepția ZIP pentru dezvoltarea NEXUS rămâne.

TESTE EFECTIV EXECUTATE
python -m unittest test_brain_stream_overhaul test_ux_and_brain_interventions test_brain_actions test_brain_operational test_brain_readability test_coordinator_decision_update test_stabilization_v0112 test_adaptive_0912 test_recovery_0911 test_chat_continuity -q
123/123 PASS (19 noi + 104 existente), inclusiv teste cu SQLite temporar și simulări locale. Sintaxa celor 9 fișiere Python din delta: PASS. PySide6 nu există în mediul de test; verificarea UI Qt pe Windows, inferența reală și fluxul GitHub cap-coadă rămân necalificate.

LIMITĂRI: patch de stabilizare, nu release acceptat operațional. Nu există verificare live Brave/Qt sau GitHub; nu s-au efectuat push-uri ori schimbări la instalarea operatorului. Nu este inclusă baza de date, nici date de runtime, nici sursa Browser Bridge.
