# NZ695 — Verificarea read-only pe laptop, pachetul curent (887 fișiere)

Acest verificator este pentru **exact** pachetul distribuit anterior:
commit `75ac309f53a69908c18d38d58687d376f6ddc1a7`, tree
`73fce1a83fed0ac1eece6056330a6d28ef8686a3`, manifest SHA-256
`e43123921cd894b9a7cfd2f4938b260946a4cbf636243e535984a58f8bbb08da`.
În cloud Linux au fost verificate efectiv **887/887 fișiere** prin NZ613.
Verificatorul nativ NZ656 rămâne byte-identic, cu pinii istorici separați.
NZ695 reutilizează numai măsurările sale read-only, nu lansatorul.

## O comandă pe laptop, în CMD normal (nu administrator)

Descarcă/extrage separat pachetul exact de 887 fișiere și manifestul extern.
Verificatorul NZ695 și dependențele sale trebuie să fie într-un alt director.
Nu copia fișiere suplimentare în pachetul verificat, altfel inventarul exact
este refuzat. Folosește CPython 3.12–3.14; fără `RSA_DATA`, fără profil
real, fără pornire și fără configurări.

```bat
py -3 -I -S -B "C:\VERIFICATOR\tools\operator_rehearsal\current_windows_preflight_nz695.py" --distribution "C:\NAZERA-SOURCE-887" --manifest "C:\NAZERA-MANIFEST\NAZERA-source-manifest.json"
```

Schimbă numai cele trei căi. Hashurile exacte sunt deja în cod; nu folosi
un pachet mai vechi, nu deriva pinii din HEAD, nu repina automat. JSON-ul
de ieșire nu conține căi private, nume, SID-uri, secrete sau loguri.
Exit **3** este intenționat chiar dacă toate măsurările read-only reușesc:
`HOLD_CURRENT_START`, `operational_authority=false`.

## Rezultat și următorul pas

Verificatorul reutilizează exact NZ656: token de proces non-elevated,
console handles stdin/stdout/stderr, handle read-only pe **directorul
sursă** și comparația DACL/owner (nu dovadă de profil nou privat), snapshot
numeric TCP 8773 din netstat Windows fără conexiuni/DNS. Reface verificarea
integrală a pachetului după probele native. Dacă portul este ocupat, nu
închide niciun proces automat. Mesajul indică precis următorul blocaj.

În Linux, rezultatul efectiv este `MATCH_PINNED_887_FILES` și
`NOT_RUN_WINDOWS_NATIVE_TARGET_REQUIRED`. Măsurătorile Windows din teste
sunt simulate, nu calificare Win32.

Chiar dacă verificarea laptopului este pozitivă, nu au fost create profil
nou, lock-uri native, sesiune live, listener sau browser; izolarea/no-egress,
loopback, pairing, STOP persistent/ledger, închiderea și consimțământul
live rămân de calificat într-o etapă separată cu aprobare explicită.
R2 are acum pre-bind typed și gard socketless de clasificare, fără
autoritate live. START.bat, app.py, R1 și pinii lor sunt nemodificați.
Fără furnizor, chei, plată sau acces la profil real.
