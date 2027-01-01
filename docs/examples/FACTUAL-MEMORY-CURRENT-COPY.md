# Verificare backup și copiere curentă · NZ665

**Restaurare după pierderea sursei: HOLD.** Store-ul actual nu are
checkpoint independent, durabil, actualizat atomic cu fiecare scriere.
Un export vechi poate omite tombstone-uri ulterioare sau revizii mai noi;
nu este suficient un JSON valid sau un hash corect.

Adaptorul oferă numai un traseu controlat, sintetic, în care originalul
SQLite independent este încă disponibil într-un fixture file-backed din
`/tmp`. Acesta verifică inventarul curent al sursei (identități, hashuri
canonice, revizii și status), separat de JSON-ul propus. Versiunea martorului
este observată de proprietarul cooperant, nu stabilită de backup.
Compară întregul export și verifică ținta SQLite in-memory, complet goală.
Potrivirea produce `MATCHES_CURRENT_FIXTURE_RESTORE_HOLD`, fără scriere.

Prin **aprobare explicită separată**, poate copia acea stare curentă într-o
țintă temporară goală, în aceeași sesiune de probă; nu este recuperare după
pierderea originalului. Scrierea este atomică, verificată înainte și după
commit, cu tombstone-uri păstrate exact, fără literal vechi. STOP înainte
de commit produce rollback, iar o stare ambiguă după posibilul commit
produce UNCERTAIN și nicio repetare. Ținta temporară este eliminată
la închiderea probelor, nu înlocuiește profilul NAZERA.

Din rădăcina distribuției verificate, POSIX:

```sh
python -I -S -B tools/operator_rehearsal/factual_memory_current_copy_demo.py --check
python -I -S -B tools/operator_rehearsal/factual_memory_current_copy_demo.py --confirm-current-copy
```

A doua comandă este autorizarea explicită a copierii exemplului sintetic.
Nu acceptă fișiere sau căi proprii, nu pornește produsul, nu accesează
conturi, profilul obișnuit, rețeaua sau AI.

Test:

```sh
python -B -m unittest discover -s tests -p test_factual_memory_restore_gate_fixture.py -v
```
