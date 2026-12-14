NEXUS v0.12.0 — NX-E3 / Gemini synthetic coding qualification

Patch cumulativ peste NX-E2, incluzând CCO-01–08 și NX-E1.
Nu activează un executant operațional. Nu schimbă Browser Bridge, rutarea,
permisiunile, furnizorul activ sau datele NAZERA.

Instalare: oprește Autopilot, închide NEXUS, fă backup și verifică manifestul
NX_E3_MANIFEST.json. Manifestele precedente sunt istorice; NX-E3 îl înlocuiește
pe nexus_provider_probe.py. Verifică hashul original din previous_sha256
înainte de suprascriere; nu suprascrie modificări locale neprevăzute.
Nu necesită reload în Brave.

Probă manuală (opțional, nu se lansează automat):
  1. Verifică în Google AI Studio modelul disponibil, proiectul fără billing și
     cota efectivă rămasă, inclusiv consumul NAZERA. Valorile din CLI sunt
     declarații ale operatorului, nu verificări de facturare sau cotă la Google.
  2. Cheia trebuie să existe deja în mediul local GEMINI_API_KEY; nu o salva în
     fișiere, prompturi sau loguri. Nu folosi cheia unui proiect cu billing activ.
  3. Din rădăcina aplicației, vezi opțiunile:
       py -3 nexus_provider_probe.py --help
     Exemplu strict ilustrativ, NUMAI dacă modelul și cotele sunt confirmate:
       py -3 nexus_provider_probe.py --probe --coding-fixture --model gemini-3.5-flash-lite --confirm-free-project --remaining 40 --reserve 10
     Înlocuiește valorile 40 și 10 cu cota reală și rezerva dorită.
     Execută o singură dată. Nu relansa automat la eroare sau rezultat incomplet.

Se transmite numai fixture-ul aritmetic sintetic fix NX-E2. Nu se citesc
fișierele proiectului, nu se configurează instrumente și nu se execută
codul propus. Se efectuează maximum un apel pe invocare autorizată, cu timeout
30 s și limită de răspuns 65.536 bytes. Limita cerută pentru output este
4.096 tokeni. Fără retry sau fallback. Datele de cotă trebuie revalidate de
operator înainte de fiecare probă; nu există contor comun persistent în NX-E3.

Rezultate: CODING_FIXTURE_STATIC_PASS / FAIL (scor 0–5),
CODING_RESPONSE_INCOMPLETE / INVALID, erori de transport/cotă/autorizare.
Sunt afișate numai scorul, hashurile, durata și contorii de tokeni raportați de
API dacă există; aceștia nu reprezintă o măsurătoare independentă. Nu se
afișează răspunsul brut, cheia sau codul generat. Un PASS nu demonstrează
proveniența, izolarea sistemului de operare, execuția codului, calificarea
operațională, facturarea gratuită sau performanța generală a modelului.
Denumirile modelelor sunt cele moștenite din NX-E1; disponibilitatea lor
pentru contul operatorului nu a fost verificată în acest increment.

Validare locală fără rețea:
  py -3 -m unittest -v test_gemini_fixture test_provider_qualification test_executor_fixture
Rezultate Linux: 12 teste noi PASS, 37 teste în suita furnizorului PASS,
102 teste în suita selectată combinată PASS. Qt/Windows, OpenCode și API real
nu au fost testate. Nu s-au rulat misiuni NAZERA.
