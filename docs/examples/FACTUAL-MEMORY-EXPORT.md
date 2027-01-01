# Backup local al memoriei factuale · fixture NZ660

Doar export demonstrativ din SQLite temporar, nu din profilul
NAZERA obișnuit. Nu pornește produsul, nu accesează conturi,
secrete, proiecte reale sau furnizori AI.

Din rădăcina distribuției verificate:

```sh
python -I -S -B tools/operator_rehearsal/factual_memory_export_demo.py --preview
```

Arată numai numărul de fapte active și tombstone-uri, dimensiunea,
SHA-256 și numele fix de fișier. După aprobare explicită a acestui
exemplu sintetic:

```sh
python -I -S -B tools/operator_rehearsal/factual_memory_export_demo.py --confirm-fixture-export > factual-memory.json
```

Exemplul fixează aceleași date sintetice și reproduce preview-ul în
memorie, apoi confirmă distinct exportul. JSON-ul este autonom și
poate fi deschis în Explorer/editor. Conține numai proiectul selectat,
revizia și valoarea faptului curent, plus tombstone-ul fără literal
șters. Proiectul vecin, memoria personală, candidații pending și
vectorii nu sunt incluși. Nu este arhivă completă de proiect.

Adaptorul intern `factual_memory_export_fixture.py` necesită un
proprietar fixture independent care aprobă preview-ul, observă
selectarea actuală și emite consimțământ separat pentru export.
Se verifică aceeași conexiune, proiect, generație, sesiune și stare
STOP, digestul previzualizat și două citiri concordante. Fișierul
nu este scris de adaptor; el returnează exact octeții canonici,
fără trunchiere sau cale arbitrară. Schema, volumele, reviziile,
proveniența, tombstone-urile și markerii de secrete ai fixture-ului
sunt verificate; nu există scanare a unui registru real de credențiale.
Permisele sunt de unică folosință în sesiunea cooperantă.

**Restaurare: HOLD.** Un export vechi poate omite tombstone-uri
create ulterior sau conține revizii depășite. Un fișier valid și un
SHA-256 corect nu dovedesc că restaurarea respectă ultima stare.
Până la calificarea unei evidențe independente și persistente a
reviziilor/tombstone-urilor, nu importăm, nu suprascriem și nu
reactivăm o identitate uitată. Acesta nu este încă un backup cu
garanție de recuperare.

Teste:

```sh
python -B -m unittest discover -s tests -p test_factual_memory_export_fixture.py -v
```
