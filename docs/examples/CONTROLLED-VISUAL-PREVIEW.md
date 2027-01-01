# Preview vizual NAZERA · NZ654

Preview static, separat de produs. Deschizi fișierul HTML în browser
fără server și fără cont. **Nu este NAZERA pornită:** START rămâne HOLD,
nu există AI, conexiune, persistență sau autoritate operațională.

Din rădăcina distribuției verificate, pe Linux POSIX, utilizator
obișnuit, cu Python 3.12:

```sh
python -I -S -B tools/operator_rehearsal/controlled_project_visual_preview.py > nazera-preview.html
```

Dacă rezultatul comenzii este zero, deschide `nazera-preview.html`.
Fișierul este autonom; poate fi deschis inclusiv pe Windows după copiere.
Nu deschide produsul normal sau `START.bat` pentru această probă.

1. Selectează **Atlas** și **Lumen**, apoi **Jurnal demo** și **Plan demo**.
   Istoricul și reviziile sunt rezultate sintetice citite din store-ul
   fixture protejat, nu răspunsuri AI inventate.
2. Selectează `date-demo.txt` în fiecare proiect: 12 V în Atlas și 24 V
   în Lumen. Sunt valori demonstrative citite prin adaptorul de fișiere
   verificat înainte ca fixture-ul să fie închis.
3. În Atlas / Jurnal demo, selectează fragmentul `mașină roșie cu jante aurii`
   și apasă ⭐. Nota provine dintr-un append protejat și sursa individuală
   verificată; celelalte mesaje au numai secvență și literal.
   **Confirmă selecția (fără salvare)** va afișa HOLD. Nu există un
   adaptor independent de scriere în browserul static.
4. Schimbarea conversației, reîncărcarea selecției sau ascunderea paginii
   anulează confirmarea neefectuată. STOP în această pagină blochează
   selecții, istoricul și fișierele afișate. Nu este STOP nativ persistent.

Toate datele din fișier sunt exemple sintetice exportate după citire.
Separarea afișajului nu înseamnă izolare de securitate a unui fișier
static: ambele proiecte de exemplu sunt în HTML. Nu introduce date
personale. Fișierul nu solicită acces la disc, nu persistă date și nu
încarcă resurse externe.

Test de regresie (Node 24):

```sh
node --test tests/test_controlled_project_visual_preview.cjs
```

Testul generează HTML din protecția fixture reală și execută scriptul
exact emis într-un DOM simulat. Nu este o calificare a browserului
Windows, a salvării reale sau a runtime-ului NAZERA.
