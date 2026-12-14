NEXUS v0.12.0 — NX-E6 / Read-only provider readiness review
Cumulativ CCO-01–08 + NX-E1–E6. Se păstrează identic toate intrările NX-E5.

Scop: un raport consultativ de calificare, nu un selector operațional. Reutilizează evaluarea statică NX-E5, detectarea locală NX-E1 și estimarea declarativă de cotă NX-E1. Niciun furnizor nou nu este activat. Nu lansează executanți, nu transmite date, nu scrie în registrul operațional și nu schimbă configurarea.

Utilizare în rădăcina NEXUS, cu Python 3 (căile de mai jos sunt exemple fictive):
  py -3 nexus_provider_readiness.py
  py -3 nexus_provider_readiness.py --remaining 500 --reserve 100 --calls-per-mission 20 --submission gemini gemini_response.json --submission opencode opencode_fixture.json

Raportul conține toți cei șapte candidați. Pentru fișierele sintetice furnizate explicit, reface evaluarea NX-E5. STATIC_PASS este un rezultat static punctual, NOT_SUBMITTED înseamnă fără răspuns, STATIC_NOT_PASSED include lipsa fișierului, intrări invalide și rezultate incomplete. SHARED_RESPONSE indică același SHA-256 al răspunsului brut sub etichete diferite, nu dovedește copierea sau proveniența; nici hashurile diferite nu dovedesc independența. Scorurile rămân afișate. KEY_PRESENT/BINARY_PRESENT înseamnă numai detectarea locală a cheii Gemini în mediu și a executabilului OpenCode pe PATH, fără afișarea cheii/căii. Restul furnizorilor nu sunt verificați ca disponibilitate. Capacitatea declarată Gemini este o estimare de planificare, nu cotă verificată sau soldul registrului NX-E4. Rezerva implicită este zero numai pentru estimare; indică explicit rezerva NAZERA pentru o estimare utilă. Nu autorizează apeluri. Nu produce clasament sau recomandare de lansare. Exit 0 înseamnă că raportul a fost produs, nu că un executant a fost calificat.

Limitări: proveniența, runtime, facturarea, izolarea și permisiunile rămân nevalidate. Codex existent nu este dezactivat; raportul privește exclusiv dovezile noii campanii. NX-E6 este parțial realizat (review consultativ, CLI fără integrare în router/UI). NX-E7 necesită demonstrație reală controlată cu un executant independent. Nu declara continuitatea fără Codex demonstrată. Următorul pas util este calificarea reală Gemini/OpenCode cu fixture sintetic, după confirmarea costului și a permisiunilor. CCO-09 și reconcilierea rapoartelor reale rămân deschise.

Instalare: închide NEXUS, oprește Autopilot și fă backup. Verifică manifestul NX_E6_MANIFEST.json, extrage în rădăcina sursei doar dacă hashurile corespund bazei sau versiunii anterioare; conservă modificările locale. Manifestele precedente sunt istorice. Nicio modificare Browser Bridge, niciun reload Brave necesar. Arhiva rămâne privată.

Validare: 12 teste noi, 140/140 teste selectate PASS în Linux, CLI smoke PASS. Nu au fost efectuate apeluri API reale, nu a fost instalat OpenCode și nu a fost validată interfața Windows. Fără credite externe.
