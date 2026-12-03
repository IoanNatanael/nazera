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
| Suită Python finală | ca0ef81 | 182/182 trecute, Windows, profil temporar |
| Node/Gitleaks final | ca0ef81 / e301d46 | Node PASS local; Gitleaks PASS în CI descendent |
| Pornire, UI și date permanente | dc6b142 (v0.12.1) | Verificare vizuală pe candidatul descendent |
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

Baza a fost candidatul v0.12.0 (PR #4). [PR #5](https://github.com/IoanNatanael/nazera/pull/5) a fost dezvoltat dependent de acesta; ambele sunt acum integrate în main.

CI efectiv la 373e292, [run 46994817602](https://github.com/IoanNatanael/nazera/actions/runs/46994817602): Windows Python 3.12 și 3.14: 189/189 fiecare; Ubuntu Python 3.12: 185 trecute și 4 skip-uri Windows-only; selftest autonom 8/8 pe fiecare, Node, documentație și Quality gate PASS. Gitleaks 26 commituri, zero secrete detectate. Înainte de publicare, utilizatorul a raportat scanare --all: 24 commituri, zero secrete; 14 comentarii și 11 documente verificate separat.

Inventar local raportat pe 3 decembrie 2026: nazera-lab:0.5, Linux/amd64, Python 3.12.16, 23 distribuții; versiunile sunt în lab/requirements.lock. Captura locală, digestul bazei, buildul și probele funcționale au fost raportate ulterior; vezi secțiunea următoare. Nu am schimbat imaginea de producție. Nu s-au rulat inferențe sau benchmarkuri private.


### Validare locală suplimentară — 3 decembrie 2026

Rezultate comunicate de maintainer, nu execuții din chat. SHA testat confirmat prin git rev-parse HEAD: `4ba5e7de91f1f8fde3b1cd6dee78f2c1907ab054`, ramura `feature/public-quality-infrastructure`, working tree curat. CI verificat direct: [PR run 46995962399](https://github.com/IoanNatanael/nazera/actions/runs/46995962399) și [push run 46995956429](https://github.com/IoanNatanael/nazera/actions/runs/46995956429), ambele success.

- Captura locală existentă: MATCH cu inventarul imaginii active.
- Buildx history: build `9hdki1omj5bq7qaspv95c9ukn`, 2 decembrie 2026, material Python linux/amd64 `python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016`. Atestarea SLSA raportată nu a fost verificată independent.
- Imagine existentă `nazera-lab:0.5`: `sha256:65209dd7168bb161ec8319b5423a50ac76b951f56fb2822394e7c940d8c82224`.
- Pull explicit al bazei după digest, build candidat și verify --execute: PASS, Python 3.12.16, 23/23 distribuții identice. Candidat `nazera-lab:0.5-locked-candidate`: `sha256:3f837c7541aca9bb59808d9b48a81f1126614c984a6fde305c285fc441f966aa`, status version_match_not_acceptance.
- `py -3 -B -X utf8 benchmark_selftest.py --execute --candidate`: diagnostic științific PASS, 4/4 probe Docker, E01 32/32 referință și 4/32 control OFF; E10 20/20 referință și 10/20 control reject; scoruri așteptate 100, 12.5, 70, 55.
- `py -3 -B -X utf8 engineering_selftest.py --execute --agent --keep`: 8/8 probe native în aceeași rulare, 30/30 metrici; sumă durate probe 38.252 s. Agent RC: 5/5 verificări, completed_unreviewed, 0 apeluri model, 2 rezervări director scriptat. Probele native utilizează executabile locale și OpenFOAM separat, nu imaginea Python candidată.

Aceste rezultate susțin echivalența versiunilor și funcționalitatea testată, nu reproducerea binară, validarea fizică sau pilotul AI live. Imaginea de producție nu este promovată. Protecția main rămâne de confirmat; integrarea este documentată mai jos.

### Verificare UI și persistență — 3 decembrie 2026

Maintainerul a raportat pornirea aplicației v0.12.1 după actualizarea la commitul documentar dc6b142. Captura UI arată serverul local, qwen3:4b disponibil și navigația. Catalogul afișează toate cele 8 șabloane detectate (detecția UI nu echivalează cu execuția). Lista Intelligence Lab păstrează 24/24 înregistrări istorice ale suitei engineering-advanced-2.0, inclusiv încercări nereușite; furnizorii configurați anterior sunt vizibili conform confirmării maintainerului. Nu s-au verificat cheile prin apeluri API și nu s-a comparat integral baza de date cu un backup. [CI PR](https://github.com/IoanNatanael/nazera/actions/runs/46999268449) și [CI push](https://github.com/IoanNatanael/nazera/actions/runs/46999258463) pe dc6b142: success, verificat în GitHub.

### Regresie separată PR #4 — 3 decembrie 2026

Maintainerul a raportat 182/182 teste Python în 14.412 s și Node syntax PASS, într-un worktree detached la `ca0ef819253b36bcc049981fafde50badb94ee8d`, cu profil temporar. Traceback-ul Artefact indisponibil este compatibil cu testul HTTP care cere intenționat ../secret.txt și verifică HTTP 400; suita a terminat OK. CI descendent pe e301d46: [PR](https://github.com/IoanNatanael/nazera/actions/runs/47000942661), [push](https://github.com/IoanNatanael/nazera/actions/runs/47000935504), success; Gitleaks history, toate joburile offline și Quality gate verificate success. Workflow-ul nu există pe HEAD #4, iar scanarea istoriei descendentului nu este o rulare CI separată pe #4. Probele native și UI sunt documentate pe candidatul descendent, nu rerulate în worktree.

### Integrare finală — 3 decembrie 2026

PR #4 merged la b4744b7f0cf36711f0c6e73d91f0a5028652b05c. PR #5 retarget către main, [CI 47001377837](https://github.com/IoanNatanael/nazera/actions/runs/47001377837) toate cele 5 joburi success, apoi merged la dd4fafe09a29004cac9b8ec1f92aa9fac53ae22a. [CI post-merge 47001976744](https://github.com/IoanNatanael/nazera/actions/runs/47001976744) success verificat direct. Maintainerul a raportat copia locală main curată și sincronizată cu dd4fafe. Nu s-au rulat noi simulări sau inferențe după merge. Protecția main și tagurile rămân operațiuni administrative pendinte la acest checkpoint.
