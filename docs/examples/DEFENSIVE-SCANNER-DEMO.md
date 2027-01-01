# NZ672 — Security Lab: probă defensivă reală, offline, cu date sintetice

Acest exemplu execută efectiv **Gitleaks 8.30.1**, deja disponibil local,
pe două directoare aruncabile generate de utilitar. Nu accesează un
repository real, Git history, credențiale, alte fișiere ale utilizatorului,
modele, API-uri sau servicii. Fără instalare sau plată.

## O comandă (Linux non-root, fără schimbări de sistem)

```sh
python -I -S -B tools/operator_rehearsal/defensive_scanner_demo.py --scanner /cale/locala/gitleaks
```

Trebuie să existe deja binarul Linux de exact 21.958.840 B, SHA-256
`88f91962aa2f93ac6ab281d553b9e125f5197bbbce38f9f2437f7299c32e5509`.
Se verifică octeții înainte de executare; orice alt binar este refuzat.
Nu se descarcă nimic. Linux neprivilegiat cu namespace de rețea tranzitorie
disponibilă este necesar. Fără fallback dacă izolarea e indisponibilă.

Rezultat așteptat, observat efectiv:

| Exemplu sintetic | Octeți scanați | Exit scanner | Finding-uri |
|---|---:|---:|---:|
| Nota curată | 33 | 0 | 0 |
| Marker fals, inofensiv | 39 | 23 (configurat exact) | 1 |

Regula locală unică este intenționat un marker de test, nu o cheie API.
SHA-256 configurație:
`63b9f08b19bb87f655ff1673274294075002c9281d5813ece785bfb208bf4700`.
Logul real confirmă regula activată și numărul complet de octeți al fiecărui
fișier. Raportul real este verificat înainte de proiecție; rezultatul
public conține doar numărul de finding-uri, aliasul local R0001, statusul
redactării și durata. Nu exportă raportul brut, fingerprint, căi, match,
text, token sau log.

Înainte și după fiecare scanare copilul verifică namespace distinctă,
același UID neprivilegiat, zero capabilități efective, no-new-privs,
numai interfața lo, fără rute externe, contoare zero. Nu se configurează
rețeaua, nu se deschide port, nu se transmite trafic. Aceste observații
sunt limitate la copilul tranzitoriu și nu sunt calificarea izolării
filesystemului față de procese ostile cu același UID sau a arborelui fizic
de procese. Limite de timp, CPU, raport și descriptori; datele sintetice
sunt șterse explicit numai după verificările pozitive. Pe eroare/incertitudine
folderul privat sintetic poate rămâne pentru inspecție; fără reluare
automată și fără export de loguri.

## Ce nu califică

- Reguli Gitleaks implicite, history complet, repo real, SAST, DAST sau
  dependințe: NOT_RUN.
- NZ404/NZ396/NZ380 rămân gate/adaptor sintetic, cu pin Windows diferit,
  scope GIT_HISTORY și autorități/coverage/efective rules independente.
  Nu se transformă rezultatul Linux de mai sus în recepție operațională.
- Dezvoltarea următoare necesită calificare independentă a provenienței
  binarului/rulelor de producție, acoperirii Git complete, izolării,
  deadline/STOP și terminării/cleanup-ului. Nu se extinde la repository
  real prin simpla schimbare a argumentelor.

`PASS_ACTUAL_SYNTHETIC_SCANNER` înseamnă doar că această probă reală
controlată a reușit. `operational_authority=false`, production gate HOLD.
