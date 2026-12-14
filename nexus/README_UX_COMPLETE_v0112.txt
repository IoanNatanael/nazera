NEXUS v0.11.2 — Complete UX & Natural Interventions Overhaul (Etapele 1–4)

Bază: nexus-v0.1.zip (Bridge 0.9.22.1, AutoSync 0.9.23, Popup Fix 0.9.24, Final Operational Self-Heal).
Include cumulativ și revizuirea Conversație Live (BrainStream Chat Overhaul).
Nu modifică browser_bridge/ (extensia Brave nu necesită Reload) și nu conține baze de date sau date personale.

CE INCLUDE ACEST PATCH COMPLET (ETAPELE 1–4)
1. Etapa 1 — Setări simplificate în 4 secțiuni clare (nexus_ui/settings_page.py + nexus_ui/topbar.py):
   - Înlocuiește cele 11 taburi fragmentate cu 4 secțiuni: „Creier & Executanți”, „Echipa AI & Browser”, „Workspace & Permisiuni”, „Avansat & Sistem”.
   - Un singur selector pentru executantul principal („Codex CLI — Principal”, „Ollama Local — Principal”, „Doar Ollama Local”) care sincronizează automat primary_provider și codex_mode.
   - Scurtătură directă în meniul TopBar (··· -> „Schimbă executantul (Codex / Ollama)…”).
   - Selector clar pentru permisiuni PC („Acces complet PC — full-pc” vs „Doar folderul proiectului”).

2. Etapa 2 — Eliminarea paginii „Misiuni” + Centru Operațional unificat + Panou Acționabil (nexus_ui/main_window.py + nexus_ui/overview_page.py + nexus_ui/components.py + nexus_ui/ops_helpers.py):
   - Scoate pagina redundantă „Misiuni” din bara laterală (rămân 3 ecrane: Centru Operațional, Agent local, Brain Interface + Setări). Păstrează alias intern de compatibilitate pentru codul/testele existente.
   - Centru Operațional include acum „+ Mandat nou”, căutare, filtre Stare/Agent, acțiuni batch și link Neural Flow.
   - Panou „De rezolvat acum” sus (vizibil când există probleme): listează clicabil fiecare răspuns tardiv conservat și fiecare misiune în UNCERTAIN / BLOCKED / FAILED cu eroarea reală.
   - Inspector inline pentru Răspuns Tardiv: rezumat JSON + text integral + 4 butoane („✓ Importă ca decizie”, „Ignoră și curăță alerta”, „🌐 Deschide Coordonator”, „Copiază textul”).
   - Inspector de Misiune îmbunătățit: la erori deschide direct tabul Diagnostic cu pachet complet (cauză, ultimul tool/pas, ultimele 10 evenimente) + butoanele „Explică eroarea” (trimite direct la Brain Direct), „Escaladează” și „Copiază diag.”.

3. Etapa 3 — Intervenții în limbaj natural în Brain Direct (aml/brain_intent.py + aml/operator_commands.py + nexus_orchestrator.py + nexus_ui/backend.py + nexus_ui/brain_stream.py):
   - Repară bug-ul comenzilor STOP / PAUZĂ / REIA din chat pe misiunile locale lansate de Autopilot.
   - Comenzi directe noi: „schimbă pe codex”, „schimbă pe ollama”, „intervine M-xxx: <instrucțiune>”, „spune coordonatorului: <mesaj>”.
   - Router de intenții în limbaj natural (aml/brain_intent.py) cu card inline de confirmare cu 1 click („✓ Execută acum” / „Întreabă AML în schimb” / „Anulează”): înțelege fraze naturale precum „Lasă M-080 în pace și spune-i coordonatorului să verifice testele”, „Oprește ce face la M-101 și verifică README.md”, „Schimbă din ollama în codex” sau „Oprește-l pe Worker GPT 1”. Întrebările simple („de ce…?”, „ce face…?”) și negațiile („nu opri…”) merg direct la AML.
   - Flux cronologic tip chat în Conversație Live (bule stilizate pe rol, narațiune deterministă 0 VRAM, pași locali vizibili implicit, fără spam de taburi idle).

4. Etapa 4 — Validare automată:
   - 153/153 teste Python non-GUI PASS (inclusiv 7 teste noi în test_ux_and_brain_interventions.py + 4 în test_brain_stream_overhaul.py + toate suitele de regresie).
   - Compilare sintactică verificată pentru toate fișierele incluse.
   - Notă: PySide6 nu este disponibil în mediul de împachetare; pe Windows poți confirma și suitele GUI cu:
     py -3 -m unittest test_ux_and_brain_interventions.py test_brain_stream_overhaul.py test_brain_ui.py test_v10_ui.py

INSTALARE (Windows)
1. Oprește Autopilot și închide NEXUS.
2. Fă backup directorului nexus-v0.1.
3. Extrage NEXUS_v0.11.2_Complete_UX_and_Brain_PATCH.zip DIRECT în folderul nexus-v0.1 și acceptă suprascrierea fișierelor.
4. Pornește START_NEXUS_10.bat. (Nu este necesar Reload pe extensia Brave.)
