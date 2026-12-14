NEXUS — Browser Bridge 0.9.22 (ChatGPT 2026 DOM + Bară Mobilă & Collapsible)

INSTALARE (Windows)
1. Oprește Autopilot și închide NEXUS.
2. Fă backup directorului nexus-v0.1 (nu conține baze de date; datele tale din %LOCALAPPDATA%\NEXUS rămân neatinse).
3. Extrage arhiva NEXUS_0.9.22_DOM_UI_Recovery_PATCH.zip direct peste folderul nexus-v0.1 (cu suprascriere).
4. În Brave/Chrome: deschide brave://extensions (sau chrome://extensions) și apasă Reload pe extensia NEXUS. Verifică versiunea 0.9.22.
5. Reîncarcă (F5) taburile ChatGPT înregistrate. Bara NEXUS trebuie să apară sus-dreapta, compactă, cu versiunea 0.9.22.
6. Pornește START_NEXUS_10.bat.

CE REZOLVĂ
1. Compatibilitate completă cu noul DOM ChatGPT (2026) păstrând compatibilitatea legacy:
   - Detectează mesajele user/assistant prin data-chatgpt-search-unit-key, data-accepted-prompt-id, data-chatgpt-assistant-response, data-final-response și data-response-body.
   - Elimină prefixul „ChatGPT a spus:” / „ChatGPT said:” la extragerea răspunsului.
   - Detectează corect butoanele Copiază / Copy și Feedback din bara div[data-markdown-copy="exclude"] (fără fals-negativ pe display: contents).
   - Detectează butonul Send și după type="submit" + fereastră extinsă 8s pentru upload atașamente + curățare draft dacă Send nu a plecat.
2. Bară NEXUS compactă, mobilă și retractabilă:
   - Mutată implicit sus-dreapta (top: 10px, right: 64px) — nu mai acoperă niciodată căsuța în care scrii.
   - Poate fi trasă cu mouse-ul oriunde pe ecran (poziția se salvează automat în localStorage; dublu-click pe ⠿ resetează poziția).
   - Buton − / + pentru restrângere într-un pill minuscul și trunchiere text cu tooltip la hover.
3. Anti-sleep pentru taburile de fundal în Brave:
   - background.js + permisiunea alarms în manifest.json trimit NEXUS_WAKE_POLL la fiecare 30s către taburile chatgpt.com.
4. Comandă explicită în Brain Direct:
   - Operatorul poate scrie „întreabă coordonatorul” / „poți trimite mesaj către coordonator...” pentru a pune în coadă o verificare către tabul COORDONATOR (doar când Autopilot este activ; modelul local rămâne consultativ).

VALIDARE
- 133/133 teste Python PASS (inclusiv 4 noi în test_update_0922.py).
- Verificare lexicală și de echilibru sintactic JS PASS pentru content.js, background.js și test_dom_0922_browser.cjs.
- Notă: Node.js și PySide6 nu au fost disponibile în mediul de împachetare; testele browser Node (test_dom_0922_browser.cjs) se pot rula local cu:
  node --test test_dom_0922_browser.cjs test_adaptive_0912_browser.cjs test_recovery_0911_browser.cjs test_r3_browser_bridge.cjs test_coordinator_decision_browser.cjs
