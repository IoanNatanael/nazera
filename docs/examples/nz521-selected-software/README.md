# Validator CSV pentru inventar (software de exemplu)

Validator offline, Python 3.10+ fără pachete externe. Verifică **doar** schema
fixă `item_id,quantity`, nu CSV arbitrar. Nu modifică fișierul, nu accesează
conturi și nu trimite date. Funcția pură a fost testată cu vectori sintetici
independenți; execuția CLI și portabilitatea nu au fost testate în această
etapă. Acest exemplar este o sursă verificată în fixture sintetică NAZERA; CLI nu a fost rulat.

## Exemplu valid

Salvează manual un fișier text ASCII `inventar.csv` cu LF, inclusiv LF după
ultima linie:

```csv
item_id,quantity
A1,0
B_2,9999
```

- Antetul trebuie să fie exact; 1–32 rânduri de date, maximum 4096 octeți.
- Identificatorul începe cu A–Z, continuă numai cu A–Z, 0–9 sau underscore,
  lungime totală 1–16, unic.
- Cantitatea este între 0 și 9999, strict cifre, fără zerouri inițiale (cu
  excepția lui 0). Fără ghilimele, escape, spații, CRLF, BOM, NUL sau alte
  caractere de control decât LF.

Exemplu invalid: `A1,01` (cantitate necanonică), `A1,1,2` (trei câmpuri)
sau două linii cu același identificator. Validatorul returnează prima eroare
conform ordinii documentate, fără să afișeze valorile din fișier.

## Utilizare propusă a CLI (NOT_RUN)

Din directorul în care se află sursa verificată:

```sh
python validator.py inventar.csv
```

Comanda este documentată pentru o calificare viitoare; **nu a fost rulată**
în această etapă. După calificare, rezultatul așteptat pentru exemplul valid
este `VALID rows=2` (exit 0). Pentru date invalide: `INVALID QUANTITY`
sau alt cod fix (exit 2). Pentru cale/argument/I/O refuzat: `REFUSED`
(exit 3). Nu afișează calea sau conținutul și nu produce fișiere.

CLI cere explicit un fișier local obișnuit, fără link final/reparse detectabil,
cu citire de cel mult 4097 octeți. Nu pretinde protecție exhaustivă împotriva
filesystem ostil, montărilor partajate sau concurenței externe. Nu reprezintă
validare Windows/nativă, autorizare de execuție, import de date client, sau
dovadă că un program generat a fost executat.
