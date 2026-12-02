# Registru de validare

Rezultatele disting execuțiile locale comunicate de utilizator de rulările CI efective verificate în GitHub Actions. Nu reprezintă execuții efectuate în chat. Nu stocăm aici baze de date, loguri brute sau chei.

## v0.12.0 — validare în curs

Surse: [PR #4](https://github.com/IoanNatanael/nazera/pull/4), [prima rulare și corecții](https://github.com/IoanNatanael/nazera/pull/4#issuecomment-7361316988), [rerulare țintită](https://github.com/IoanNatanael/nazera/pull/4#issuecomment-7361351428).

| Verificare | Commit | Rezultat |
|---|---|---|
| Suită Python izolată | e73ba6f | 181/181 trecute |
| Node syntax și Gitleaks | e73ba6f | Trecute, zero secrete detectate |
| Detecție | e73ba6f | 7/7 |
| Probe native inițiale | e73ba6f | 6/8 trecute |
| RC prin motor autonom, director scriptat | e73ba6f | 5/5, zero inferențe |
| OpenModelica și OpenFOAM după corecții | 719b12c | 2/2 trecute |
| Suită Python finală | HEAD candidat | 182 așteptate, pendinte |
| Node/Gitleaks final | HEAD candidat | Pendinte |
| Pornire, UI și date permanente | HEAD candidat | Pendinte |
| Director AI real | — | Neexecutat; pilot separat |

### Probe native reușite (două rulări, nu o singură rulare completă pe același SHA)

| Șablon | Durată s | Verificare |
|---|---:|---|
| cad_box | 2.501 | Geometrie, volum, arie, solid, export |
| mesh_rectangle | 0.337 | Arie, triunghiuri, calitate |
| axial_bar | 0.181 | Deplasare și reacțiune |
| bar_mesh_fem | 0.885 | Două meshuri, echilibru, diferență de deplasare |
| rc_charge | 0.136 | Tensiuni la tau și 5 tau |
| first_order_decay | 19.229 | 4/4, final 0.3678794404163816 vs 0.36787944117144233 |
| volume_integral | 2.609 | Volum, integrală, celule |
| diffusion_1d | 5.007 | 2/2, 4 celule, eroare profil 0 K la precizia raportată |

30/30 verificări numerice pe cele opt probe reușite, durată cumulată 30.885 s. Pipeline-ul barei a obținut 0.0025 mm și reacțiune -1000 N la precizia afișată. OpenModelica: eroare maximă de traiectorie 4.20956969282571e-9. Aceste rezultate sunt pentru parametrii sintetici impliciți, nu pentru toate valorile admise.

Problemele inițiale: OpenModelica resource (subcauza exactă neconfirmată), OpenFOAM entrypoint absent. Corecțiile sunt în 719b12c. Diagnosticele native rămân în profilul local engineering-diagnostics/.

## Versiuni precedente

| Versiune | Dovezi de acceptare raportate |
|---|---|
| v0.10.0 | 103 teste Windows, 8/8 probe de funcționare a instrumentelor |
| v0.10.1 | 120/120 teste, Gitleaks zero, server/profil și migrare verificate |
| v0.10.2 | 131/131 teste, 4/4 probe Docker; E01 corect 32/32, control OFF 4/32; E10 corect 20/20, control reject 10/20; 24 rezultate vechi păstrate |
| v0.11.0 | 150/150 teste, 8/8 selftest offline, demo UI (3 decizii, 2 instrumente, 0 inferențe), profil și 24 rezultate păstrate |

PR-uri: [#1](https://github.com/IoanNatanael/nazera/pull/1), [#2](https://github.com/IoanNatanael/nazera/pull/2), [#3](https://github.com/IoanNatanael/nazera/pull/3).

## Reguli de acceptare

Înregistrează SHA, mediu, comandă, rezultat, eventuale eșecuri și limite. Nu număra testele adăugate ca trecute înainte de execuție. Distinge teste simulate, procese reale, pilot AI și validare fizică. Zero secrete detectate nu înseamnă audit exhaustiv. Folosește profil temporar în testele software; nu porni inferențe fără autorizare. Actualizează statusul și PR-ul înainte de merge/tag.

## v0.12.1 — candidat

Baza este candidatul v0.12.0 (PR #4), încă neintegrat. [PR #5](https://github.com/IoanNatanael/nazera/pull/5) este dependent de acesta.

CI efectiv la 373e292, [run 46994817602](https://github.com/IoanNatanael/nazera/actions/runs/46994817602): Windows Python 3.12 și 3.14: 189/189 fiecare; Ubuntu Python 3.12: 185 trecute și 4 skip-uri Windows-only; selftest autonom 8/8 pe fiecare, Node, documentație și Quality gate PASS. Gitleaks 26 commituri, zero secrete detectate. Înainte de publicare, utilizatorul a raportat scanare --all: 24 commituri, zero secrete; 14 comentarii și 11 documente verificate separat.

Inventar local raportat pe 3 decembrie 2026: nazera-lab:0.5, Linux/amd64, Python 3.12.16, 23 distribuții; versiunile sunt în lab/requirements.lock. Captura locală în fișier, digestul bazei, buildul și acceptarea candidatului rămân pendinte. Nu am schimbat imaginea de producție. Nu s-au rulat inferențe sau benchmarkuri private.
