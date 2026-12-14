NEXUS — Update Agent Local / Reasoning & Clipboard

INSTALARE
1. Oprește NEXUS complet (inclusiv execuțiile locale active).
2. Fă backup celor patru fișiere originale enumerate mai jos.
3. Extrage arhiva DIRECT peste folderul aplicației NEXUS din care rulezi START_NEXUS_10.bat, cu suprascriere. Păstrează structura nexus_ui/. Nu crea un folder NEXUS imbricat.
4. Pornește NEXUS normal. Nu există migrare de baze de date sau modificări ale setărilor persistente.

MODIFICĂRI
- Agent local manual cu instrumente: Off 10, Low 15, Medium 30, High 50 pași. Ultimul pas este rezervat raportului final. Bugetul nu este un număr de tokeni. Mandatele Autopilot păstrează implicit 15 pași.
- Funcționează și când operatorul selectează Acces complet PC. Drepturile existente rămân separate de reasoning. Bugetul suplimentar permite analiză read-only în workspace; apelurile cu efecte (inclusiv shell/scriere) și cele din afara workspace-ului rămân limitate cumulativ la 14 per cerere. Nu există reluare sau escaladare automată. Dacă ai nevoie să inspectezi un proiect mai mare, alege directorul proiectului ca workspace.
- Cerințe clare de finalizare, ultimul pas doar done, status explicit la limita de pași, conservarea observațiilor dacă agentul nu termină. Fără declarare de succes în caz de blocaj. În chat este afișat și rezultatul parțial disponibil.
- Ctrl+V pentru imagini din clipboard în composerul PySide6, cu chip de atașament; deduplicare în același mesaj. Imaginile sunt salvate ca artefacte verificate și sunt transmise modelului Ollama selectat ca input vizual la Send. Maximum 4 imagini, 10 MB total după redimensionare, latura maximă 1600 px. Modelul trebuie să suporte imagini. Nu se trimit automat imagini vechi din istoric.
- Interfața Tk legacy nu este modificată.

FIȘIERE DE ÎNLOCUIT
nexus_local_agent.py
nexus_aml_bridge.py
nexus_ui/backend.py
nexus_ui/agent_workspace.py

VALIDARE
31/31 teste offline PASS: test_acceptance_20 (24) + test_interactive_budget_update (7). Testele noi folosesc răspunsuri Ollama simulate și fișiere temporare; fără comenzi shell reale, acces extern sau execuții autonome. Python compile PASS pentru toate cele patru fișiere modificate.
Testele UI/AML cu PySide6 și validarea reală Windows/Ollama/clipboard nu au putut fi efectuate în mediul de lucru (PySide6 nu este instalat). Din rularea mai largă, test_v09 are un test blocat de lipsa Codex CLI. Nu se pretinde acceptarea completă a aplicației.

TEST OPȚIONAL LOCAL
py -3 -m unittest test_interactive_budget_update test_acceptance_20 -q

REVENIRE: oprește aplicația și restaurează cele patru fișiere din backup. Fișierul de test și acest README pot fi eliminate.
