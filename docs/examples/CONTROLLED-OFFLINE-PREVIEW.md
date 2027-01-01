# NAZERA — Preview local, offline (NZ650–652)

Acest candidat permite o probă controlată, fără NEXUS, cu date sintetice fixe.
Nu este instalatorul NAZERA și nu pornește produsul actual. `START.bat` și
`app.py` păstrează `HOLD_CURRENT_START`. Fără AI, servicii, chei API sau
acces la proiecte reale; nu se modifică profilul obișnuit. Learning OFF,
Restricted, Free-only.

## 1. Parcurgere locală (Linux POSIX, utilizator obișnuit)

Din rădăcina distribuției verificate, cu CPython 3.12:

```sh
python -I -S -B tools/operator_rehearsal/controlled_project_preview.py --walkthrough
```

Rezultat așteptat: două proiecte separate (Atlas și Lumen), creare de
conversație, ciornă și notă recitite din store-ul fixture real, fișierul
`date-demo.txt` cu valoare 12 V în Atlas și 24 V în Lumen, apoi STOP
refuză o nouă scriere. Ultima linie:
`PASS_PREVIEW_OFFLINE | TEMP_REMOVED | OPERATIONAL_AUTHORITY_FALSE`.

Pentru a naviga personal prin meniul demonstrativ, într-un terminal POSIX:

```sh
python -I -S -B tools/operator_rehearsal/controlled_project_preview.py --preview
```

Nu introduce date personale: meniul acceptă doar acțiuni fixe și nu
păstrează datele demonstrative. Nicio opțiune de reluare după STOP.

## 2. Memoria factuală (probă separată, fără interfață live)

```sh
python -I -S -B tools/operator_rehearsal/factual_memory_rehearsal.py
```

Simulează trecerea a trei zile și redeschide baza SQLite: fragmentul de
test `mașină roșie cu jante aurii` rămâne exact. O propunere automată este
separată de un fapt confirmat; corecția și ștergerea înlocuiesc revizia
anterioară, fără reapariția ei. STOP și modul OFF refuză operația.

NZ650–651 adaugă și un controller ⭐ pentru selectarea literală a textului,
confirmare distinctă și rezultat real din adaptorul protejat. Testul
`test_project_factual_pin_ui_roundtrip.py` trimite, prin stdin/stdout
exclusiv în fixture, sursa confirmată către controllerul JavaScript,
primește cererea de pin, apoi verifică salvarea și recitirea în SQLite.
Controllerul **nu este încă încărcat în interfața live**; nu există
endpoint HTTP sau listener nou. Nu dovedește recuperare semantică prin
model, consimțământ nativ sau persistență fizică în Windows.

## 3. Cele trei exemple deja livrate

```sh
python -I -S -B tools/operator_rehearsal/verify_demo_examples.py
```

Rezultate așteptate: software (validator CSV valid/invalid), inginerie
(curba pompei și trei artefacte reproduse identic), cercetare
(integritate citări 17/18, corecție în memorie 18/18). Nu sunt proiecte
reale de client, validare experimentală sau verificare live a surselor.

## 4. Ce rămâne până la prima utilizare reală

- Calificarea pornirii restrictive actuale, fără ocolirea gate-ului.
- Conectarea interfeței reale și a memoriei la fluxul Directorului, cu
  autoritate și consimțământ distincte.
- Verificările Windows native pe profil nou, izolare și STOP.
- Model local/API strict gratuit calificat și cele trei proiecte reale.

Rezultatele fixture nu autorizează activarea produsului și nu trebuie
tratate ca dovadă de securitate nativă sau de funcționare a unui AI.
