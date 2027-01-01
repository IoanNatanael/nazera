# NZ656 — Verificarea țintei Windows, fără pornire

Acest instrument măsoară condiții reale, dar **nu pornește NAZERA**.
`START.bat`, gate-ul NZ609, lansatorul istoric NZ390 și R1/R2 rămân
neschimbate. Restricted, Free-only, Learning OFF; nicio plată, cheie,
cont, profil real, model, conexiune, listener sau modificare de sistem.

## Comandă pentru laptop (CMD, fără Run as administrator)

Sunt necesare două directoare separate: verificatorul NZ656 cu dependențele
sale sursă, respectiv distribuția exactă anterioară cu cele 782 de fișiere
și manifestul aferent. Nu copia verificatorul în distribuția verificată:
fișierele suplimentare ar invalida inventarul.

```bat
py -3 -I -S -B "C:\VERIFICATOR\tools\operator_rehearsal\current_windows_target_preflight.py" --distribution "C:\NAZERA-SOURCE" --manifest "C:\NAZERA-MANIFEST\NAZERA-source-manifest.json"
```

Înlocuiește doar cele trei căi de mai sus cu locațiile reale, nu hashurile
din cod. Python CPython 3.12–3.14 este necesar. Folosește un CMD obișnuit,
nu PowerShell redirecționat, nu administrator și fără `RSA_DATA`.
Mesajul este un singur JSON fără SID-uri, căi private sau conținut de profil;
exit code **3** este intenționat (HOLD), chiar dacă toate măsurările reușesc.

Pachetul verificat, nu o repinare a lansatorului:

- commit: `b691e04f6e85c9a7f70d074e597740ed6cf921f6`
- tree: `7fd852111878bf3f36960221820f644ee8e33ec8`
- manifest SHA-256: `a0979cc466dd221d8787a39ce10f0ccc60f5cdffad3a315d80652fc37dc8871a`
- inventar: 782 fișiere. Semnătura/proveniența externă nu este dovedită de hash.

## Ce putem observa pe Windows

- TokenElevation al procesului, fără modificare de privilegii; procesul
  elevat este refuzat înainte de celelalte probe.
- Console handles reale pentru stdin/stdout/stderr, reutilizând
  `native.console_pair`.
- Handle temporar read-only pe **directorul sursă**, identitate stabilă și
  comparația strictă a DACL/owner prin `native.locked/private`. DACL-ul
  sursei nu este dovada unui viitor profil privat.
- Snapshot numeric TCP 8773 prin `netstat.exe -an`, selectat numai în
  directorul real Windows System32. Nu deschide port, nu face DNS, nu se
  conectează la niciun serviciu.

Fără rezultat nativ Windows în cloud Linux. Aici au fost măsurate efectiv
782/782 fișiere și cele șapte surse locale fixate; verificatorul loghează
`NOT_RUN_WINDOWS_NATIVE_TARGET_REQUIRED`. Testele ABI cu intrări sintetice
nu sunt calificare Win32.

## De la verificare la prima sesiune reală

1. Rulează comanda de mai sus pe laptop pentru a stabili dacă prerechizitele
   native sunt realmente disponibile. Nu porni produsul.
2. Separat, califică exactă distribuție viitoare cu ciclu de viață revizuit,
   proprietar independent, profil nou privat fără suprapunere, lock-uri
   menținute, izolare fără egress verificată și loopback funcțional.
3. R2 Linux rămâne separat: NZ653 a observat o namespace tranzitorie cu
   numai lo, fără adresă loopback configurată, apoi procesul a ieșit. Este
   necesar un mediu reutilizabil, browser curat care rulează în aceeași
   namespace verificată și aprobare explicită. Nu se configurează acum
   namespace-ul sau browserul. Un launcher fără binar browser nu este dovadă.
4. Contractul NZ568/NZ570 cere clasificare înainte de bind, fără fallback
   ordinary. În codul actual `project_file_import_rehearsal.register`
   construiește exact `Server` socketless, iar `_structural_locked`
   acceptă numai acel tip; `app.LocalServer.__init__` și `app._serve`
   refuză R2. Următoarea implementare revizuită trebuie să creeze un port
   distinct R2, typed și closed-default, păstrând R1 byte/behavior parity,
   actual Handler și gardurile originale. Nu substitui tipuri/marker,
   nu relaxa gate-ul și nu porni watcher-ul ordinary. Reutilizează pairing,
   importul protejat, SRI/CSP, STOP și shutdown R1 fără replay; verifică
   separat închidere listener și persistența STOP/ledger când există dovadă.
5. Numai după aprobarea exactă și observații reale: pairing manual,
   import A/B fiecare pe profil nou, STOP și închidere; nicio promisiune
   de rulare autonomă sau activare înaintea lor.

Acest instrument nu creează probe, grant-uri, profile sau sesiuni live;
`HOLD_CURRENT_START` rămâne explicit.
