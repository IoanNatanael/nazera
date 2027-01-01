# NZ723 — Un ZIP pentru verificarea Windows, fără instalare

Acesta împachetează o distribuție sursă verificată și verificatorul NZ718
într-un singur ZIP. **Nu este installer, nu pornește produsul, nu modifică
START și nu ridică RC3 din HOLD.** Builder-ul rulează pe Linux non-root,
offline, CPython 3.12–3.14 cu `-I -S -B`.

## Construirea pachetului, în cloud

Se pornește de la ZIP-ul sursă canonic NZ691 deja disponibil și manifestul
extern, plus cei trei pini confirmați independent pentru versiunea viitoare.
Directorul verificatorului trebuie să conțină exact NZ718 și cele nouă
fișiere de implementare/date istorice fixate în builder, nu un checkout
modificat arbitrar. Nu se includ întregul checkout verificator sau date de
profil. Folderul părinte al ieșirii trebuie să fie local, deținut de utilizator
și fără scriere pentru alții; fișierul ZIP de ieșire nu trebuie să existe.

```sh
python -I -S -B /cale/verificator/tools/operator_rehearsal/build_windows_preflight_bundle.py --archive /cale/pachet/NAZERA-source-preview.zip --manifest /cale/pachet/NAZERA-source-manifest.json --commit 48a4dee604f637e184efd5ad99cc55ea3fb3e9cb --tree 99847a2ec4da2741c72c0c5def3f25f655ea743a --manifest-sha256 2ab0fd9de16db2cc3990746c96448154c42c742208ccdcf4c0511a1b1324d1d6 --verifier-root /cale/verificator --output /cale/iesire/NAZERA-Windows-Preflight.zip
```

Exemplul fixează versiunea măsurată; pentru altă distribuție se schimbă
explicit cei trei pini confirmați, nu codul istoric. Builder-ul reutilizează
NZ666 pentru framing ZIP, inventar exact, moduri, limite și digesturi;
NZ613 pentru manifest, căi și obiecte regulate. Verifică toate fișierele
înainte de creare, apoi verifică ZIP-ul nou și îl recitește. Nu scrie peste
ieșiri existente, nu adoptă symlink/hardlink și nu face ștergere automată
la eșec. Fără promisiune de atomicitate la crash sau semnătură a editorului.
SHA-256 al ZIP-ului rezultat se comunică separat utilizatorului.

`HOLD_OUTPUT_CREATION_UNCONFIRMED_NO_RETRY` indică o încercare de
creare exclusivă fără rezultat confirmat (de exemplu, întrerupere când
fișierul ZIP a fost creat, înaintea confirmării în cod). Poate exista un
fișier gol; nu este un pachet valid, nu presupune proprietatea lui.
`HOLD_PARTIAL_OUTPUT_RETAINED` indică o creare confirmată urmată de eșec.
`HOLD_NO_OUTPUT_CREATED` nu autorizează ștergerea unui fișier preexistent
sau creat concurent. Nu suprascrie și nu relua automat; păstrează calea,
iar o încercare explicită ulterioară folosește un alt fișier absent.

## Pe laptop

Extrage ZIP-ul verificat într-un director nou, separat de profilul real.
Conținutul este separat:

- `source/` — toate fișierele sursă, exact, inclusiv fișierele istorice de
  startup **ca date**; nu le executa.
- `verifier/` — cele 10 fișiere verificate necesare NZ718; nu lansează
  niciun fișier istoric.
- `NAZERA-source-manifest.json`, `CITESTE-VERIFICARE.txt` și
  `VERIFICA-NAZERA.cmd` — manifestul extern ambelor directoare,
  instrucțiuni și comanda read-only cu pinii integrați.

Comandă din CMD normal, folosind **calea absolută a unui CPython deja
instalat, de încredere** (nu administrator):

```bat
C:\NZ-VERIFICARE\VERIFICA-NAZERA.cmd "C:\Python313\python.exe"
```

Înlocuiește căile cu cele reale. Wrapper-ul cere explicit python.exe
existent, nu caută `py`/PATH și nu instalează Python. Căile către verifier,
source și manifest sunt citate relativ la directorul CMD; delayed expansion
este dezactivată. Nu folosi RSA_DATA și nu muta conținut între directoare.
Exit 3 înseamnă intenționat HOLD, chiar dacă fișierele sunt MATCH.

## Dovadă actuală

Pentru commitul `48a4dee604f637e184efd5ad99cc55ea3fb3e9cb`, tree
`99847a2ec4da2741c72c0c5def3f25f655ea743a` și manifestul de mai sus,
ZIP-ul a fost construit efectiv: **914 source + 10 verifier + 3 root = 927
fișiere**, 4.564.017 B, SHA-256
`2763c49468020a0a948d4bf48ff712996e32fa80420c27b9611c05353046ff2b`.

Extragerea într-un director Linux nou și executarea scriptului inclus, cu
pini expliciți, au confirmat MATCH 914/914, exit 3, Windows NOT_RUN,
RC3 HOLD. Testele de structură CMD sunt statice, nu calificare Windows.
Fără profil real, listener, conectare, model, chei, plată sau instalare.
Următorul pas rămâne măsurarea Windows pe laptop, apoi calificare separată
pentru profil nou/lock-uri, izolare fără egress, browser, pairing și STOP.
