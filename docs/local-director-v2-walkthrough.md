# Director LOCAL V2: probă offline în consolă

Dintr-un checkout de încredere, cu Python 3.12+ pe POSIX, ca utilizator ne-root:

```bash
python -I -S -B tools/operator_rehearsal/local_director_v2_walkthrough.py --walkthrough
```

O comandă rulează lanțul V2 real din fixture: contextul selectat cu memorie semantică și reutilizarea dovezilor, cererea exactă pregătită (NOT_SENT), validarea unui răspuns sintetic independent și contabilizarea atomică în SQLite separat. Evaluatorul pur calculează **2+2 = 4.0**. Corpul brut al cererii și răspunsului nu este afișat.

În exemplul de succes, registrul sintetic arată Director local=1, cloud=0, calcul=1, 32768 tokeni rezervați și 2042 tokeni declarați de fixture, nu de un model real. Grantul sintetic este revocat; starea protejată V1 rămâne READY. Două fixture-uri suplimentare exercită UNCERTAIN și STOP/rollback, fără reluare.

Marcaj final așteptat:

```text
PASS_LOCAL_DIRECTOR_V2 | SQLITE_MEMORY_CLOSED | TEMP_REMOVED | OPERATIONAL_AUTHORITY_FALSE | HOLD_CURRENT_START
```

Dacă oricare verificare eșuează, comanda se oprește cu `HOLD_LOCAL_DIRECTOR_V2`, fără marcaj PASS și fără diagnostic privat.

## Ce nu dovedește

Nu se pornește produsul, nu se transmite cererea, nu se rulează un model sau un instrument operațional și nu se accesează conturi, chei API ori proiecte reale. Chitanța este numai pentru contabilizare sintetică în SQLite de unică folosință. O politică V2 protejată, calificarea transportului/răspunsului, bugetului/STOP și a modelului/platformei native sunt necesare înainte de runtime. Fixture-ul POSIX nu reprezintă un instalator sau calificare Windows.
