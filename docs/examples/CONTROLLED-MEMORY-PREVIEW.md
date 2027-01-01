# Memorie proiect · preview interactiv (NZ658)

Acest preview folosește aceeași sesiune de proiecte sintetice protejate
ca preview-ul local NZ652, cu SQLite temporar și două note realmente
adăugate prin append protejat, receipted source și pin fixture. Nu
pornește aplicația normală și nu accesează profilul utilizatorului.
Fără AI, servicii, chei API sau autoritate operațională.

În Linux POSIX, utilizator obișnuit, din rădăcina distribuției verificate:

```sh
python -I -S -B tools/operator_rehearsal/controlled_memory_preview.py --walkthrough
```

Pentru a naviga personal în terminal:

```sh
python -I -S -B tools/operator_rehearsal/controlled_memory_preview.py --preview
```

**Meniu:**
- `i` inspectează memoria proiectului selectat.
- `c` propune corecția din Atlas (roșie/aurii → albastră/argintii).
- `f` propune uitarea logică a faptului selectat în Atlas.
- `y` confirmă operația exactă propusă; `n` anulează.
- `p` schimbă proiectul Atlas/Lumen; memoria Lumen rămâne separată.
- `r` închide și redeschide SQLite; vezi efectul recitit.
- `s` STOP în fixture, fără reluare; `q` închide.

Nu sunt acceptate texte sau căi proprii, numai acțiuni fixe pe exemplele
sintetice. Corecția modifică revizia **înregistrării de memorie**, nu
mesajul din conversație. Uitarea logică elimină literalul din memoria
activă și împiedică reapariția aceleiași identități; nu șterge nota din
istoric, nu asigură ștergerea fizică și nu rescrie backup-uri.

Rezultatul `SAVED_VERIFIED` apare numai după tranzacția SQLite reală
și recitirea exactă. În caz de rezultat ambiguu se afișează
`UNCERTAIN`: nu repetăm operația. Confirmarea este invalidată la schimbare
de proiect, generație, redeschidere, STOP sau modificare a reviziei.
Toată baza de date este temporară și este eliminată la închidere.

Test:

```sh
python -B -m unittest discover -s tests -p test_controlled_memory_preview.py -v
```

Testele folosesc store-ul protejat real al fixture-ului, dar nu califică
izolarea nativă, STOP persistent ori managerul live NAZERA.
