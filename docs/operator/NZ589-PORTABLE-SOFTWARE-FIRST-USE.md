# NZ589 — Prima utilizare a validatorului CSV portabil (operator)

**RUNBOOK / STATIC_REVIEW_ONLY / WINDOWS_NOT_RUN / NZ589_EXECUTION_NOT_RUN.**
Free-only · Restricted · Learning OFF · Decision2 OFF · Capture OFF.
B467 HOLD · I6 UNKNOWN/HOLD NO_REPLAY.

## 1. Ce primești și ce pregătești

Un utilitar Python standalone care verifică strict CSV-ul sintetic de inventar
`item_id,quantity`. Nu lansează NAZERA, nu generează software prin model,
nu instalează nimic, nu cere conturi, nu repară CSV-ul și nu exportă rezultate.
Mesajul apare numai în terminal. `VALID` înseamnă conformitate cu schema
fixă, nu verificarea realității inventarului sau aprobarea unei misiuni.

- Bază publică: `IoanNatanael/nazera` commit
  `c4b4bc01c85ae6fc74f1374154381ece91553636`, tree
  `7a876844d0c00d5da3dbcd3571ef9869caef685c`.
- Ai nevoie de CPython 3.10+ deja instalat local, verificat de tine, cu
  biblioteca standard. Nu folosi un alias de instalare/Store, interpretor
  necunoscut, pip sau elevare admin. Dacă lipsește, STOP.
- Lucrează offline, într-un director local privat, controlat de operator,
  separat de profilul NAZERA, fără alte procese care modifică fișierele.
  Nu folosi date reale/client, mount partajat, UNC, linkuri, junction/reparse,
  căi de dispozitiv, URI sau directoare sincronizate. Nu copia credențiale.
- Pornește din rădăcina copiei exacte a repository-ului (sau a unui staging
  separat care păstrează cele două subdirectoare și cele șase fișiere de mai
  jos). Nu folosi `main` ca referință flotantă. Păstrează originalele separat
  și neatinse. Verifică octeții înainte de orice rulare; Windows checkout
  poate converti LF în CRLF. Dacă pin-urile diferă, STOP: obține o copie
  exactă a bloburilor în staging nou, nu rescrie originalul ca să treacă testul.
- Comenzile de mai jos sunt pentru o viitoare probă explicit aleasă de
  operator; nu au fost executate în NZ589. Nu pornesc serviciul/runtime-ul
  NAZERA. Dacă nu ai autorizarea probei izolate, rămâi la verificarea statică.

## 2. Integritate înainte de prima comandă

Din rădăcina staging-ului, calculează SHA-256 independent de utilitar.

**Windows PowerShell** (CPython local, fără administrator):

```powershell
$files = @(
  'docs/examples/nz521-selected-software/validator.py'
  'docs/examples/nz521-selected-software/test_validator.py'
  'docs/examples/nz521-selected-software/README.md'
  'docs/examples/nz521-selected-software/verification.json'
  'docs/examples/nz530-portable-software-cli/valid.csv'
  'docs/examples/nz530-portable-software-cli/invalid.csv'
)
Get-FileHash -Algorithm SHA256 -LiteralPath $files | Format-List Path,Hash
```

**Linux** (shell):

```sh
sha256sum docs/examples/nz521-selected-software/{validator.py,test_validator.py,README.md,verification.json} docs/examples/nz530-portable-software-cli/{valid.csv,invalid.csv}
```

Comanda Linux de hash folosește Bash (expansiune cu acolade).
Compară toate valorile, nu doar primele caractere (majuscule/minuscule în
reprezentarea hex sunt echivalente). Mărimea este în octeți.

| Cale relativă | Octeți | SHA-256 așteptat |
|---|---:|---|
| `docs/examples/nz521-selected-software/README.md` | 2135 | `24c4be5bce1f2eda974971a6aafb61aabb6b61be710a7bff15965b018c14cd8c` |
| `docs/examples/nz521-selected-software/test_validator.py` | 6415 | `487974f6a4dd333cbf9a9c44c5e925aabfe40e1bfb51c26be76ef69aa3ab2d12` |
| `docs/examples/nz521-selected-software/validator.py` | 5653 | `4b2b5798be45b379679009491395737a2803233b0422a630f181155fed3400ae` |
| `docs/examples/nz521-selected-software/verification.json` | 1245 | `4ce7517f2ecb8a301e09a57357b8408953c70a6dcd3c20043c810c614e8a01cc` |
| `docs/examples/nz530-portable-software-cli/invalid.csv` | 23 | `f0ab1a68a94ad9c88a86d466a997f6d8e710752f3f5565240ecf8af6e84e5223` |
| `docs/examples/nz530-portable-software-cli/valid.csv` | 31 | `8ffdeb71af8a604bfcb0fd41739ab401584240f0fa24295954a397265f49be9f` |

Cele șase valori au fost recalculate static în NZ589 din conținutul Git
base64 al commitului fix, cu lungimile și bloburile potrivite arborelui;
coincid cu tabelul de integritate NZ530. Nu sunt rezultate de execuție.

## 3. Prima comandă, fără instalare

Deschide terminalul în rădăcina descrisă mai sus. Folosește doar executabilul
Python local verificat (`python.exe` pe Windows, `python3` pe Linux;
dacă numele nu indică acel interpretor, folosește calea absolută verificată
sau STOP). Fiecare comandă CLI primește exact o cale explicită de fișier.

**Windows PowerShell — exemplul valid, o comandă:**

```powershell
python.exe -I -S -B docs/examples/nz521-selected-software/validator.py docs/examples/nz530-portable-software-cli/valid.csv
```

Imediat după, `$LASTEXITCODE` trebuie să fie `0`.

**Linux — exemplul valid, o comandă:**

```sh
python3 -I -S -B docs/examples/nz521-selected-software/validator.py docs/examples/nz530-portable-software-cli/valid.csv
```

Imediat după, `echo $?` trebuie să afișeze `0`.

Pe ambele platforme, stdout așteptat este o singură linie:

```text
VALID rows=2
```

Pentru testul negativ, repetă aceeași comandă o singură dată, înlocuind
doar `valid.csv` cu `invalid.csv` în ultimul argument. Așteptat:

```text
INVALID QUANTITY
```

Exit `2` este succesul **testului negativ**, nu un fișier valid.
Opțional, pentru refuz de utilizare sigur, omite complet ultimul argument:
`REFUSED`, exit `3` (nu deschide un fișier). Nu utiliza `--help`:
nu există parser de opțiuni/ajutor; un singur argument este tratat drept
cale. Nu încerca adrese de rețea sau fișiere speciale.

| Intrare sintetică | Rezultat așteptat | Exit |
|---|---|---:|
| `valid.csv` | `VALID rows=2` | 0 |
| `invalid.csv` | `INVALID QUANTITY` | 2 |
| Fără argument de intrare | `REFUSED` | 3 |

Nu există fișier de ieșire, raport JSON, salvare automată sau istoric de
execuție al utilitarului. Mesajele CLI fixe nu reflectă calea sau valorile.
Un traceback, cod neașteptat, mesaj suplimentar, lipsa unui rezultat sau
stare necunoscută nu reprezintă un PASS: oprește proba.

## 4. Verificare independentă, fără a încrede verdictul utilitarului

Deschide **copiile** CSV numai pentru citire (editor text, fără salvare/Excel).
Conținutul așteptat al celor două fișiere, inclusiv LF după ultima linie:

Valid (31 octeți):
```csv
item_id,quantity
A1,0
B_2,9999
```

Invalid (23 octeți):
```csv
item_id,quantity
A1,01
```

Numără manual cele două rânduri distincte din primul fișier: 0 și 9999 sunt
limitele permise. În al doilea, `01` are zero inițial și nu este forma
canonică. Oracle-ul extern de mai sus nu se deduce din stdout. Schema:
ASCII, LF final, antet exact, 1–32 rânduri, max 4096 octeți, două câmpuri pe
rând, ID unic 1–16 caractere cu A–Z inițial apoi A–Z/0–9/underscore,
cantitate 0–9999 doar cifre, fără zero inițial (exceptând 0). Fără BOM,
CRLF, spații, ghilimele, escape, caractere de control sau linii goale.

Ordinea primei erori în funcția pură este INPUT_TYPE, SIZE, ENCODING,
FRAMING, HEADER, ROW_COUNT, apoi pe fiecare rând FIELD_COUNT, ITEM_ID,
QUANTITY, DUPLICATE_ID. Nu există corectare sau normalizare. La nivel CLI,
cale/argument/I/O refuzat produce `REFUSED`, nu o eroare de schemă.
Sursa verifică fișierul regulat, link/reparse final detectabil, descriptorul
și calea prin snapshot, citește cel mult 4097 octeți și închide descriptorul.
Nu este garanție de filesystem ostil, mount/race, sandbox sau autoritate
de project root. `-I -S -B` reduce influența mediului Python și evită
scrierea cache-ului de bytecode, nu este izolare de securitate la nivel OS.

Pentru probă suplimentară numai offline, în staging privat cu **cele șase
fișiere exacte** și cu aprobarea operatorului, testele unitare livrate au
oracole literale (V01–V14 plus șase corpuri de test pentru limite,
prioritate, tipuri, framing și rezultate imutabile/ne-reflectante).
Comandă opțională Linux (Bash); pe Windows PowerShell înlocuiește
`python3` cu `python.exe` local verificat, păstrând restul exact:

```sh
python3 -I -S -B -c "import sys, unittest; from pathlib import Path; sys.path.insert(0, str(Path.cwd() / 'docs/examples/nz521-selected-software')); import test_validator; r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(test_validator.SoftwareCsvValidatorTests)); sys.exit(0 if r.wasSuccessful() and r.testsRun == 20 and not r.skipped else 1)"
```

Așteptat: 20 teste, OK, exit 0, zero skip. Este o comandă propusă pentru
operator (nu același harness cu NZ530, nu a fost executată în NZ589).
Testele rulează funcția pură, nu înlocuiesc probele CLI sau verificarea
platformei și nu acordă acces la runtime.

## 5. Păstrarea datelor și decizia de închidere

1. Înainte de probă, notează inventarul staging-ului și mărimile celor șase
   fișiere (în staging minimal trebuie să fie doar acele șase). Nu scrie
   loguri în directorul original/fixture. Păstrează originalele și o copie
   locală separată a pin-urilor.
2. După **fiecare** invocare, repetă comanda SHA-256 de la §2; toate valorile
   trebuie să fie identice cu cele inițiale și cu pin-urile. Compară și
   inventarul de fișiere, mărimile și absența `__pycache__`/fișierelor noi
   față de snapshot-ul inițial. Hash-ul nu atestă că metadatele (de ex. atime)
   au rămas neschimbate și nu dovedește absența unei scrieri tranzitorii.
3. Notează separat, manual, platforma, versiunea Python, commit/tree,
   rezultatul stdout, exit și egalitatea hash/inventar înainte/după. Fără
   CAPTURE, încărcare de fișiere sau date client. La abatere, întrerupe,
   păstrează copia pentru diagnostic, nu suprascrie originalul, nu promova
   rezultat vechi și nu reîncerca automat.
4. Numai dacă toate verificările explicite ale probei locale coincid:
   `FIRST_USE_SYNTHETIC_LOCAL_MATCH` (etichetă manuală de checklist,
   nu status emis de produs). Altfel `HOLD` / neexecutat `NOT_RUN`.
   Închide terminalul; nu există serviciu pornit sau stare de reluat.
   Nu este calificare Windows, autorizare de livrare selected sau release.

## 6. Dovezi și limite istorice

- [NZ530 — calificare CLI Linux](../examples/nz530-portable-software-cli/README.md)
  (blob `f710fb163bb6d2cf62b66c0019791d98074e939a`): documentează
  23/23 CLI directe și 20/20 teste livrate efectiv pe Linux CPython 3.12.16,
  cu izolarea explicit descrisă acolo, zero schimbări/fișiere suplimentare;
  EX_VALID/EX_INVALID/R01 corespund tabelului din §3. Dovada nu se extinde
  la Windows, filesystem ostil sau la un mediu local neizolat.
- [Sursa standalone](../examples/nz521-selected-software/validator.py)
  blob `794401b520215130cbb1d70a32b6fde648075784` (L9–11, L39–90,
  L92–134, L137–160); identic cu [sursa trusted root](../../software_csv_validator.py).
  [Testele standalone](../examples/nz521-selected-software/test_validator.py)
  blob `d5a770cc42c1ef8d1b45b9efb57d5e942314aca3` (L5, L39–150);
  [testele pure root](../../tests/test_software_csv_validator.py) blob
  `50df6d4b9ac02010a5ba86426e5c83b0584be3c7` au importul din modulul root.
  Nu importa root/runtime pentru prima probă: folosim exact exemplarul
  standalone NZ521 calificat în NZ530.
- [Software CSV validator README](../examples/software-csv-validator/README.md)
  blob `13ee577fb540542e6d1137350a09794faf702704` și
  [contractul pure-core](../architecture/SOFTWARE-CSV-VALIDATOR.md) blob
  `0b55a0f78133c80b853fc86ad7a49f177185b605` documentează 20/20 pure,
  CLI_EXECUTION_NOT_RUN la acea etapă. [Manifestul NZ521](../examples/nz521-selected-software/verification.json)
  păstrează același CLI_EXECUTION_NOT_RUN istoric; NZ530 adaugă dovadă
  ulterioară Linux, fără rescrierea manifestului/exemplelor.
- NZ589 verifică static că toate căile și argumentele corespund arborelui
  exact și sursei. Nu execută nici CLI/ajutor, nici teste, nici runtime,
  nu lansează model/API, nu folosește date client, chei, native/live/CI,
  merge/main sau plată. Numai documentație; nicio modificare produs/core,
  exemple, politici sau stări HOLD.
