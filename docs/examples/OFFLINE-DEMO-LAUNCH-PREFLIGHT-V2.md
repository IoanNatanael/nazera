# Preflight separat D v2 — numai sursa, START HOLD

Copia verificatorului trebuie obținută și pin-uită independent, în alt
director decât distribuția și manifestul extern. Nu executa fișiere
din source. Cu CPython 3.12–3.14 existent, cale absolută, -I -S -B:

```text
"C:\Python313\python.exe" -I -S -B "C:\verifier\tools\restricted_demo\run_demo_v2.py" --check --distribution "C:\source" --manifest "C:\source-manifest.json" --commit <SHA40> --tree <SHA40> --manifest-sha256 <SHA256>
```

Copia conține intrarea independentă și doar cele trei dependențe pin-uite:
`tools/operator_rehearsal/current_install_preflight_v2.py`,
`tools/restricted_demo/launch_receipt_v2.py`, `retained_owner_v2.py`.
Intrarea verifică SHA-256 al dependențelor și execută exact acele bytes de
verificator, nu codul din distribuție. Pinii commit/tree/manifest trebuie
comunicați separat de coordonator/editor; nici manifestul, nici această
intrare nu se auto-aprobă. Egalitatea la pinii furnizați nu demonstrează
autenticitatea, semnătura Git, izolarea sau autorizarea.

`--check` exit 0 înseamnă inventar/hash complet măsurat de două ori, cu
identitatea owner-ului și a manifestului stabilă. Orice diferență,
traversare, reparse/link, fișier suplimentar, înlocuire sau pin străin este
HOLD (exit 3). Nu accesează profiluri reale; pe Windows exclude lexical
profilurile cunoscute înainte de inventar. Este un verificator pentru arbori
locali de încredere, quiescent, nu sandbox sau protecție de toate cursele OS.

`--rehearse` este explicit dar rămâne HOLD după verificarea sursei: issuer-ul
NZ841 este hard-disabled, iar `_confirm_once` istoric încă folosește
`sys.stdin.readline()`. Nu se modifică `app.py`, R2, `run_demo.py` sau arm;
nu se creează niciun profil, nu se importă produsul și nu se deschide port.

Noul port intern de consimțământ utilizează provocarea NZ841 one-use,
colectare ASCII limitată, termen monoton, polling Windows readiness
(`GetConsoleMode`, `GetNumberOfConsoleInputEvents`, `kbhit/getwch`) și
reobservare exactă a aceluiași owner după introducere. Fără readline/thread
daemon; input invalid, expirare sau schimbarea sursei otrăvesc owner-ul.
Pollingul presupune o consolă exclusivă, fără alt cititor; race-ul nativ
readiness/getwch trebuie calificat fizic. Nicio dovadă de liveness Windows
nu este încă emisă.

Următorul pas separat: verificare nativă non-elevated, consolă exclusivă
cu deadline și handle stabil, mediu proaspăt SystemRoot/RSA_DATA numai,
plan/reserve/fresh_profile istorice pe director nou (niciodată adoptat),
integrat cu owner-ul NZ841 și reobservarea sursei înainte/după consimțământ.
Calificarea trebuie să înlocuiască explicit portul readline al issuer-ului,
nu să îl ocolească. Fără profil, listener, model, chei, plată sau START până
la mandatul și probele native separate.
