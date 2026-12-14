NEXUS v0.11.2 + R1 — Live Control & Static UI

Instalare: oprește Autopilot, închide NEXUS, fă backup și verifică hashurile fișierelor din manifest. Extrage peste Stabilization R1 (include și schimbările UI Responsiveness). Nu înlocui fișiere care au modificări ulterioare necunoscute. Pornește cu Autopilot oprit. Browser Bridge nu se schimbă.

- Brain Interface: un singur câmp către NEXUS; solicitările despre raportare consultă registrul local și dovezile de livrare. Nu retransmit rapoarte amânate și nu modifică starea lor. Acțiunile existente rămân separate, autorizate conform regulilor existente. Mesajele libere sunt interpretate local dacă politica permite; dacă Codex este principal și fallback-ul local este interzis (inclusiv noaptea), NEXUS afișează blocajul, nu trimite textul brut în cloud. Analiza automată cloud rămâne metadata-only.
- Scroll: o crestătură a rotiței = 44 pixeli logici; touchpad folosește pixelDelta. Carduri cu înălțime recalculată la lățimea reală, previzualizare compactă, text integral în Detalii. Inspectorul se deschide la dublu click sau Detalii.
- Neural Flow: fără timer/puncte animate; poziții stabile în sesiune, mutarea manuală rămâne salvată. Resetarea explicită a layoutului este păstrată.
- Istoric: meniul ⋯ al composerului permite curățarea fluxului, restaurare, ascundere selectivă și ștergerea conversației locale Brain Direct. Meniul ⋯ pe mesajele istorice permite ascunderea lor din flux. Ascunderea persistă în preferințe; evenimentele de audit și misiunile rămân intacte. Stările live rămân vizibile. Ascunderea unei conversații istorice se bazează pe conținut/rol; dacă textul salvat anterior diferă, acel mesaj poate reapărea după restart.

Validare locală în sandbox: 57 PASS + 1 SKIP (PySide6 absent), în șase suite selectate. Compilare Python OK. Testul nou Qt, testul cloud-first Qt modificat și randarea Windows nu au fost executate. Niciun apel real AI, browser sau misiune. Nu este calificare operațională completă.

Comanda pentru testele selectate (din rădăcina NEXUS):
python -m unittest test_r1_ui_control test_r1_feed_presentation test_stabilization_v0112 test_brain_stream_overhaul test_brain_session test_brain_readability
