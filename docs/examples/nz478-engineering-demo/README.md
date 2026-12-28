# Exemplu ingineresc portabil: atmosferă ISA și energie eoliană presupusă

**Livrabil sintetic, offline, nerevizuit științific.** Exemplul a fost produs de traseul existent NAZERA de calcul ISA și raport cu dovezi, într-un fixture izolat. Nu este o simulare fizică a unei turbine.

## Fișiere de deschis

- [parameters.json](parameters.json): datele de intrare reale ale calculului.
- [wind.csv](wind.csv): cele trei rânduri generate de producător; poate fi deschis într-o foaie de calcul.
- [report.md](report.md): raportul real rezultat din acțiunea de finalizare, cu referințe la dovezi și unități.
- [verification.json](verification.json): dimensiuni, SHA-256, referințe numerice independente, abateri observate și metadate ale recepțiilor sintetice.

Primele trei sunt exact octeții returnați de `ae.download` din **aceeași execuție reușită**, nu fișiere alcătuite manual. JSON-ul de verificare consemnează observațiile acelei execuții. Identificatorii aleatori și căile relative `steps/…` din raport aparțin exclusiv fixture-ului; fișierele auxiliare action.json/result.txt au fost verificate în fixture, dar nu sunt incluse în exemplarul portabil. Manifestul nu înlocuiește registrul de autoritate al execuției, care nu este livrat.

## Cazul și rezultatele

Ipoteze: atmosferă ISA standard, altitudine geopotențială (nu înălțime deasupra solului), viteze de vânt **presupuse** 5/7/9 m/s, arie A=10 m² și coeficient Cp=0,4. Formula folosită de producător pentru puterea brută este P=½ρ A Cp v³ / 1000, în kW. Datele nu provin de la senzori.

| Altitudine (m) | Vânt presupus (m/s) | T (K) | Presiune (Pa) | Densitate (kg/m³) | Putere brută (kW) |
|---:|---:|---:|---:|---:|---:|
| 0 | 5 | 288,15 | 101325,00 | 1,22500 | 0,30625 |
| 1000 | 7 | 281,65 | 89874,56 | 1,11164 | 0,76259 |
| 2000 | 9 | 275,15 | 79495,20 | 1,00649 | 1,46746 |

Aceste valori sunt rotunjite pentru citire; CSV-ul și raportul păstrează cifrele exacte generate.

1. Densitatea scade în model, de la circa 1,225 la 1,006 kg/m³ între scenariile 0 și 2000 m.
2. Puterea brută calculată crește de la circa 0,306 la 1,467 kW **deoarece ipoteza schimbă și viteza vântului**, iar formula depinde de cubul vitezei. Nu rezultă că amplasarea la o altitudine mai mare este avantajoasă în practică.
3. Cele trei rânduri se încadrează în toleranțele literale independente: T 0,02 K, p 1 Pa, ρ 0,00002 kg/m³, P 0,0001 kW. Abaterile maxime observate: 0 K; circa 0,00292 Pa; 0,00000251 kg/m³; 0,00000325 kW. Aceasta este concordanță numerică, nu validare experimentală.

**Limitări:** MODEL_ASSUMPTIONS_NOT_MEASURED, status terminal completed_unreviewed, review UNCONFIRMED. Nu sunt recomandări de turbină/amplasament, predicții de producție sau control fizic. Fără pierderi reale, date eoliene măsurate, confirmare de performanță, verificare Windows, demo UI ori calificare completă de produs. Titlul/obiectivul implicit al produsului menționează recuperarea după eroare; concluzia reală precizează că aici s-au efectuat numai calculul ISA și raportul selectat, nu recuperarea. Zero apeluri locale/cloud și fără model.

## Dovada execuției

Parent exact `3d732831f3d38630e79a98e6d0d8827804568f09`, branch `candidate/nz478-engineering-demo-delivery`. Numai șase adăugări: acest README, cele patru fișiere de mai sus și testul. Codul și testele originale nu sunt modificate. Citite recenziile statice NZ448/NZ447, folosite traseul original NZ448 și helper-ele de provenance/finish. Setup-ul original pornește numai misiunea sintetică izolată; aceasta a fost închisă nefolosită înainte de o misiune distinctă demo cu zero bugete de model, fără capabilități de rețea sau lab. Nu a fost apelat ae.start/run_loop/demo_decide. Doar acțiunea deterministă ISA și finish, cu grant/registru **exclusiv sintetic**, captură, manifest și recepțiile originale. Stubs originale de servicii, export și is_stopped sunt limitări ale fixture-ului deja existent, nu dovadă de securitate sau de autoritate reală.

Testul [test_engineering_demo_delivery.py](../../../tests/test_engineering_demo_delivery.py) verifică originalul producer, selected finish, actual terminal status, toate identitățile folder/fișier și hashurile recepțiilor, plus egalitatea exactă cu actual ae.download. După capturarea exemplarului, modificarea de aceeași lungime a CSV-ului sintetic a fost refuzată atât la descărcarea dovezii cât și la descărcarea raportului dependent. Verificarea portabilă din proces separat citește numai numele fixe, compară hashuri/dimensiuni, metadate, rânduri și toleranțe și refuză CSV/raport alterat, hash fals și cale arbitrară. Ea nu recreează sau pretinde o recepție vie. În mod normal testul nu scrie în exemplarul publicat; copierea octeților deja verificați se face doar prin flagul explicit al harness-ului autorizat, exclusiv în locația fixă, fără suprascriere.

### Evidență tehnică și rezultate brute

Dot Cloud (nu Azure), CPython 3.12.16/SQLite 3.55.0, uid1000, umask0077, env-i, -I -S -B, 60s/proces, CPU50/55s, AS512MiB/file16MiB. Audit înainte de importul produsului: interzice socket/DNS, procese, ctypes, importuri provider/credențiale, SQLite în afara singurului studio.sqlite temporar, scrieri externe și link-uri în afara fixture-ului; permite citirea exactă a sursei/stdlib și, numai în modul explicit capture, crearea exclusivă a celor patru fișiere fixe. Nu reprezintă un sandbox OS/SQL nativ. Niciun furnizor, profil activ, download extern, plată sau proces de model. 21 fișiere originale staged verificate Git și SHA256 identice după execuție. Test original NZ448 blob `6895c2e2d65949f6975d5b1828d100ad7f66afa8`; producător `c9c9547b77920ac7e6001852b409f1fac7e72311`; engine `9bef5f716de6abac965ff216acaeb67c1864f96b`. Test nou `4cee2dbd46c0e89f7a42e1483728162dfef67f97` SHA256 `5eb8f0064042107e4a898ae15d2ee178a2cbf16df233615dae08c792c5135968`. Harness final SHA256 `0b0fdfd96b4e59033d0f06839871a871050e3f928859be78a5fbaf57f885b453`.

| Rulare efectivă | Rezultat | Raw SHA256 |
|---|---|---|
| Prima pregătire | exit1, înainte de încărcarea testului: ModuleNotFoundError: No module named 'stop_signal' | `106bbb915d564bc316ba084305a7add181c1f98208f8a805d9aa2b4641aa5091` |
| A doua pregătire | exit1, 0 PASS/1 ERROR, audit1: mkdir ancestor existent blocat de guard înainte de livrare | `64e91672427b9c95e38901c1c1954fd8ca02766d1870941d08d7fcc80162675e` |
| Fresh capture final | 1/1 PASS, zero audit/FAIL/ERROR/SKIP, exit0 | `c8ad682956a79c2f8f0188ca233779aaa27e0a0d35fa0217499be8d2ca5de3cc` |
| Verificare portabilă separată | 1/1 PASS, zero audit/FAIL/ERROR/SKIP, exit0 | `70ad82292656e8deba4e64998ad9da7e6e8cc36e46c2c1b5f346a1f1aa5c77c9` |

Primele două au fost blocaje de staging/harness înainte de livrare, nu rezultate științifice. Dependența omisă a fost staged exact; guard-ul a returnat exclusiv EEXIST pentru strămoșii deja existenți ai rădăcinii fixture, fără mkdir în exterior. Cleanup înregistrat înainte de setUp. Nicio ajustare de produs sau a oracolului numeric, niciun exemplar generat în încercările blocate. Logurile brute de eroare au fost capturate cu digesturile de mai sus; căile absolute ale mediului de execuție nu sunt reproduse în documentul public. Logurile brute ale celor două execuții finale urmează.


### capture-third (exit0)

```text
Python 3.12.16 SQLite 3.55.0 uid 1000 mode capture
test_fresh_actual_receipt_backed_demo_delivery (test_engineering_demo_delivery.DeliveryTests.test_fresh_actual_receipt_backed_demo_delivery) ... ok

----------------------------------------------------------------------
Ran 1 test in 0.189s

OK
AUDIT_DENIALS 0 []
```

### verify (exit0)

```text
Python 3.12.16 SQLite 3.55.0 uid 1000 mode verify
test_portable_sample_independent_bytes_and_negative_tamper (test_engineering_demo_delivery.DeliveryTests.test_portable_sample_independent_bytes_and_negative_tamper) ... ok

----------------------------------------------------------------------
Ran 1 test in 0.003s

OK
AUDIT_DENIALS 0 []
```

Learning OFF, Restricted, Free-only, Decision2 OFF. B467 HOLD, I6 UNKNOWN/HOLD/no replay. No native/live/demo activation, repin, merge/main/CI or payment.
