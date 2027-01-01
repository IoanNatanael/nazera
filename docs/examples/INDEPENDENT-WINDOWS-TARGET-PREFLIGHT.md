# NZ718 — Preflight Windows pentru distribuții viitoare (fără pornire)

Verificatorul nou reutilizează măsurările read-only NZ656, verificarea
inventarului NZ613 și îndrumarea NZ695. Nu modifică pinii istorici sau START.
Poate verifica o distribuție ulterioară fără să modifice codul verificatorului;
**cele trei valori de încredere trebuie furnizate independent la fiecare versiune**.
Nu deduce aprobarea din HEAD, ZIP sau manifestul primit.

## Comanda pe laptop

Sunt necesare două directoare separate: verificatorul revizuit și dependențele
istorice exacte (păstrate într-un director sursă de încredere, fără cache Python),
respectiv sursa extrasă/staged a versiunii ce trebuie verificată. Manifestul este
extern ambelor directoare. Folosește CPython 3.12–3.14, CMD interactiv normal,
nu Run as administrator, fără `RSA_DATA`, nu un profil real. Staging-ul automat
NZ666 rămâne necalificat nativ pe Windows; dacă există deja un director sursă
extras separat, această comandă îl citește, nu extrage și nu instalează nimic.

```bat
py -3 -I -S -B "C:\VERIFICATOR\tools\operator_rehearsal\independent_windows_target_preflight.py" --distribution "C:\NAZERA-SOURCE" --manifest "C:\NAZERA-MANIFEST\NAZERA-source-manifest.json" --commit 48a4dee604f637e184efd5ad99cc55ea3fb3e9cb --tree 99847a2ec4da2741c72c0c5def3f25f655ea743a --manifest-sha256 2ab0fd9de16db2cc3990746c96448154c42c742208ccdcf4c0511a1b1324d1d6
```

Acesta este **exemplul exact măsurat** (914 fișiere), nu un pin permanent al
versiunii celei mai recente. Pentru pachetul ulterior, înlocuiește cei trei
pini cu valorile exacte confirmate separat de coordonator/editor și căile cu
locațiile reale. Nu modifica pinii istorici ai verificatorului; dacă sursa lui
locală diferă, folosește copia revizuită exactă, separată de produs.

Rezultatul este un singur JSON. **Exit 3** este intenționat inclusiv în caz de
MATCH: `status=HOLD_CURRENT_START`, `rc3=HOLD_NO_LIVE_QUALIFICATION`,
`operational_authority=false`, `listener=NOT_CREATED`.

Câmpul `next` distinge blocajul real (NZ744): dacă fișierele verificatorului
lipsesc sau sunt modificate, folosește o copie nouă exactă, fără cache; dacă
mediul de verificare are `RSA_DATA`, rulează într-un proces separat fără
acel override, fără să modifici profilul real. Folosește un CPython deja
instalat și de încredere, nu un alias al Microsoft Store / WindowsApps.
Un hash sau tree nepotrivit înseamnă obținerea din nou a distribuției și
pinilor independenți, nu copierea digestului găsit în pachet. Inventarul
nepotrivit cere extragere nouă, fără suprascriere. Niciun `next` nu acordă
permisiunea de pornire sau nu modifică criteriile de verificare.

## Ce verifică efectiv

- SHA-256 independent al manifestului, schema/metadata commit și tree
  comparate cu valorile independente și toate numele, dimensiunile și
  digests SHA-256 ale fișierelor. Inventarul suplimentar/lipsă, symlink,
  reparse, hardlink, case collision, traversal sau modificări sunt refuzate
  prin NZ613. Manifestul este extern și verificatorul nu importă cod din
  distribuție. Pinii dovedesc egalitate, nu semnătură/proveniență: tree-ul din
  manifest este comparat cu valoarea independentă, nu reconstruit dintr-un
  director fără metadatele modurilor Git.
- Pe Windows, lexical se exclud profilele reale înainte de citirea sursei.
  Se reutilizează numai observațiile existente NZ656 — TokenElevation,
  console handles, DACL/owner pe **directorul sursă** (nu profil nou) și
  snapshot TCP numeric 8773 prin netstat.exe din System32; niciun connect,
  listener, DNS sau modificare de sistem. Se verifică din nou sursa după
  observații. Un port ocupat rămâne HOLD, fără terminare automată.
- Pe Linux: `windows_target=NOT_RUN_WINDOWS_NATIVE_TARGET_REQUIRED`.
  Un rezultat pozitiv al sursei nu este dovadă Win32. Nici testele sintetice
  ale formei comenzii/auditului nu sunt calificare Windows.

## Dovadă Linux actuală

Commit `48a4dee604f637e184efd5ad99cc55ea3fb3e9cb`, tree
`99847a2ec4da2741c72c0c5def3f25f655ea743a`:
914 fișiere, 13.086.892 B sursă. Pachetul NZ691 a fost construit local din
commitul explicit; manifestul a fost regenerat independent din octeții
`git archive`, cu aceeași reprezentare canonică, și a coincis byte-for-byte.

- Manifest SHA-256 `2ab0fd9de16db2cc3990746c96448154c42c742208ccdcf4c0511a1b1324d1d6`
- ZIP SHA-256 `157dee902d81470dc851bda74bdb76f1c4f6e52cbca921028a45235373533d94`

NZ666 staging efectiv 914/914 și noul CLI `MATCH_INDEPENDENT_PINNED_SOURCE`,
914 fișiere, exit 3, Windows NOT_RUN. Fără profil real, model, chei, plată sau
startup. Următoarea acțiune este doar măsurarea Windows pe laptop; chiar dacă
este pozitivă, profilul privat nou, lock-urile, izolarea fără egress,
loopback, browserul curat, pairing, STOP persistent/ledger și consimțământul
live necesită calificare și aprobare separată.
