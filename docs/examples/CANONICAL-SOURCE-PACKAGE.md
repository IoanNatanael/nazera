# NZ691 — Reconstruirea pachetului portabil din Git local

Dacă mediul cloud se resetează, pachetul sursă poate fi reconstruit printr-o
singură comandă din commitul exact deja disponibil local. Nu este necesar
un checkout activ al acelui commit și nu este citit HEAD. Se cer separat
commit-ul și tree-ul obținute independent înainte de execuție.

## O comandă

Linux non-root, CPython 3.12–3.14, Git local deja instalat. Repository-ul
trebuie să fie cel public/sintetic explicit autorizat, pe filesystem local
staționar, cu obiectele commitului integral disponibile. Nu folosi repository
privat sau necunoscut, store alternativ ori checkout cu worktree legat.
Acest utilitar nu descoperă repository-uri, nu verifică remotes și nu
descarcă obiecte lipsă.

```sh
python -I -S -B /cale/verificator/tools/operator_rehearsal/build_canonical_source_package.py --repo /cale/checkout-public --commit 2011e5aa68374716b817fa1da3c8ed940a96490f --tree 1234851e889b669aa2c8d6cafaef586cb38cb622 --output /cale/locala/NAZERA-package-864 --public-or-synthetic
```

Folderul de ieșire trebuie să fie nou (inexistent), separat de checkout,
cu părinte local deținut de utilizator și fără drepturi de scriere pentru
alții. Nu înlocui vechiul pachet sau vechea instalare. Prefixul și hashurile
din exemplu sunt ale exactului snapshot testat; pentru altă versiune se
folosesc pinii independenți ai acelei versiuni, nu HEAD dedus automat.

Rezultat exit 0 `CANONICAL_PACKAGE_CREATED`: două fișiere private,
`NAZERA-source-preview.zip` și `NAZERA-source-manifest.json`. JSON-ul
afișează SHA-256 ale ambelor. Distribuie digestul manifestului
separat printr-un canal de încredere înainte de folosirea NZ666;
un digest generat din același manifest nu este semnătură a editorului.
În caz de eroare, exit 3; un folder parțial poate rămâne, nu se șterge
automat, nu se scrie peste el. `HOLD_OUTPUT_CREATION_UNCONFIRMED_NO_RETRY`
înseamnă că a fost începută crearea exclusivă, dar rezultatul nu a fost
confirmat (inclusiv întrerupere imediat după mkdir). Folderul poate exista
chiar gol; nu deduce proprietatea și nu relansa peste aceeași cale.
`HOLD_PARTIAL_OUTPUT_RETAINED` înseamnă creare confirmată și ulterior
eșec; `HOLD_NO_OUTPUT_CREATED` nu înseamnă că un folder concurent sau
preexistent poate fi șters. O nouă încercare explicită folosește un alt
folder absent. Fără atomicitate garantată în caz de crash.

## Ce verifică

Se folosește un Git metadata dir nou minimal, fără config/refs/hooks/
worktree din repo-ul sursă, doar obiectele Git locale. Git are protocoalele
remote dezactivate, global/system config și credențialele nefolosite;
nu este o dovadă de sandbox OS pentru Git. Se recalculează SHA-1 al
commitului, tree-ului și al fiecărui blob și subtree din octeții raw.
Se refuză obiect lipsă/corupt, moduri non-regular (symlink/submodule),
nume necanonice, traversal, rezervate, duplicate/case collision și
depășirea limitelor. Inventarul este verificat cu parserul NZ613, ZIP-ul
cu framing-ul/ratios/digesturile NZ666 înainte de publicarea locală.
Fișierele prea compresibile sunt păstrate STORED pentru a nu depăși
limita de raport NZ666. Timestamp ZIP determinist; reproducibilitatea
byte-for-byte între versiuni diferite de Python/zlib nu este promisă.

## Dovadă actuală

Commit `2011e5aa68374716b817fa1da3c8ed940a96490f`, tree
`1234851e889b669aa2c8d6cafaef586cb38cb622`:
864 fișiere, 12.744.579 B sursă, ZIP 4.303.706 B.

- Manifest SHA-256: `146f5df2d8e78fbc8cde84d99f70457444695b887398b4344f301f03c34516a6`
- ZIP SHA-256: `232fe056ef8005038034f0e2ee79ce7c728fdb944920e4090250395ed98c0133`

Ambii digesturi coincid exact cu pachetul independent produs anterior
în același mediu. Staging NZ666 efectiv 864/864, readback NZ613 MATCH.
Windows nativ, instalarea dependențelor și startup-ul necalificate.
START rămâne HOLD; fără network, push, model, date reale sau plată.
