NEXUS v0.12.0 — NX-E4 / Local qualification budget
Patch cumulativ CCO-01–08 + NX-E1–E4. Înlocuiește instrucțiunile de probă din NX-E1/NX-E3. Manifestele precedente sunt istorice.

Instalare: oprește Autopilot, închide NEXUS, fă backup și compară hashurile din NX_E4_MANIFEST.json. Extrage în rădăcina aplicației. Nu suprascrie schimbări locale neprevăzute. Nu necesită reload Brave. Nu modifică orchestratorul, permisiunile existente, executantul principal sau bazele de date operaționale.

NX-E4 aplică un buget persistent numai probelor Gemini sintetice manuale, comun celor două modele candidate. Nu califică și nu activează un executant real. Nicio comandă externă nu este lansată automat.

1. Verifică manual în AI Studio că proiectul cheii este pe Free Tier, fără billing activ, și că modelul este disponibil. Verifică cota actuală rămasă, inclusiv utilizarea NAZERA. Confirmă că transferul datelor sintetice este autorizat. Nu transmite cheia în chat, fișiere sau loguri; cheia trebuie să existe deja în mediul local GEMINI_API_KEY.
2. Autorizează explicit un lot de probe. Exemplu STRICT ilustrativ, înlocuiește valorile cu datele reale:
   py -3 nexus_provider_probe.py --budget-init --confirm-free-project --remaining 40 --reserve 10 --budget-limit 2
   Aceasta NU efectuează apel API. Lotul local are maximum 20 încercări și expiră după o oră. Nu poate fi reinițializat în timpul ferestrei, inclusiv după epuizare. După expirare, un lot nou necesită autorizare manuală și verificarea actualizată a cotei.
3. Verifică starea locală (fără apel API):
   py -3 nexus_provider_probe.py --budget-status
   Sau Setări > Creier & Executanți > Alternative > Verifică local.
4. Opțional, pentru o singură probă sintetică, după reverificarea cotei actuale și a proiectului gratuit:
   py -3 nexus_provider_probe.py --probe --coding-fixture --model gemini-3.5-flash-lite --confirm-free-project --remaining 40 --reserve 10
   Înlocuiește valorile cu cele reale. Fără retry sau fallback. Fiecare încercare rezervă atomic o unitate înainte de apel. Eșecurile și răspunsurile incerte consumă unitatea; nu se fac rambursări locale. O cotă declarată mai mică poate reduce permanent limita lotului. Rezerva acceptată nu poate scădea în lot. Fără registru, cu registru corupt, buget expirat sau epuizat, proba este blocată.

Registru: aml-data/provider_probe_budget.sqlite3 sub directorul de date utilizator NEXUS (implicit %LOCALAPPDATA%/NEXUS pe Windows; respectă NEXUS_USER_DATA_DIR). Se creează la autorizare, în afara sursei. Nu conține chei, prompturi sau cod privat. Păstrează loturile anterioare; nu șterge registrul pentru a relua probele. Nu este rezistent la intervenția directă asupra fișierului sau ceasului sistemului. Nu este o limită globală a contului: nu măsoară consumul altor aplicații, tokenii sau factura, nu validează apartenența cheii la un proiect și nu împiedică apeluri directe făcute prin alte programe. Folosește numai valori verificate de operator. Limita locală reprezintă o protecție suplimentară, nu garanția gratuității.

Permisiuni: probele rămân strict pe fixture-uri sintetice fixe; fără instrumente, acces la workspace, shell, Git, OpenCode, execuția codului generat sau trimiterea sursei private. Nu am relaxat permisiunile existente. Calificarea OpenCode, izolarea la nivel OS, controlul cotelor pe executanți operaționali și costurile reale rămân nevalidate.

Validare: 14 teste noi; 116 teste în suita combinată, toate PASS în Linux. Toate apelurile simulate; fără rețea, fără misiuni NAZERA, fără API real, fără Qt/Windows. CCO-09 și reconcilierea rapoartelor reale rămân deschise. NEXUS privat/local.
