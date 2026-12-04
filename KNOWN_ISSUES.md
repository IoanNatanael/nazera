# Limitări și probleme cunoscute

Stare la 3 decembrie 2026, versiunea stabilă v0.12.3. Vezi [VALIDATION.md](VALIDATION.md) pentru dovezi și [ROADMAP.md](ROADMAP.md) pentru direcții.

| ID | Stare | Problemă / acțiune |
|---|---|---|
| ENG-001 | Corectată, retestată | OpenModelica: resource; limită de compilare 768 MiB / 15000 fișiere și diagnostic. Cauza exactă inițială nu a fost stabilită; proba a trecut. |
| ENG-002 | Corectată, retestată | OpenFOAM: /openfoam/bash inexistent; entrypoint implicit al imaginii, restricțiile Docker păstrate. Proba a trecut. |
| ENG-003 | Limitare | Șabloane finite; nu există CAD/FEM/CFD arbitrar, import STEP general sau Navier–Stokes. Extindere cu contracte și verificări. |
| ENG-004 | Limitare | Procesele native nu sunt sandbox; limitele de disc și oprirea sunt best effort; digestul executabilului nu acoperă toate bibliotecile. |
| AG-001 | Limitare | Buclă serială, obiective de maximum 5000 caractere; fără paralelism adaptiv. |
| AG-002 | Limitare | Pauza este cooperativă, termenul nu este întrerupere hard; nu relua operațiuni incerte fără verificare. Fingerprintul nu detectează reformulări echivalente. |
| AG-004 | Compatibilitate | Experiențele vechi cu context insuficient apar ca `legacy` și `incomplete`. Dacă `action_failed` și `uncertain` coexistă pentru același ID, cititorul păstrează rezultatul `unknown`. |
| AG-003 | Nevalidat live | Directorul real, delegarea și review cloud nu au trecut încă o campanie reală controlată. Demo și teste scriptate nu măsoară inteligența. |
| BENCH-001 | În așteptare | Suita 2.1 nu are încă profiluri live confirmate la ultimul checkpoint. Cele 24 rezultate 2.0 sunt arhivate, nu clasament nou. |
| MEM-001 | Planificat | Memoria semantică nu învață încă automat din experiențe; v0.13.0. |
| RES-001 | Limitare | Crossref metadata și NASA POWER suprafață; nu sunt acces general la literatură ori date eoliene de altitudine. |
| VAL-001 | Limitare | Verificarea unui șablon și review AI nu certifică validitatea științifică a unei misiuni. |
| UI-001 | Parțial remediată | Titlul demo, permisiunile și tabelele structurate au fost îmbunătățite în v0.12. Pornirea și catalogul UI au fost confirmate de maintainer. Istoricul autonom în sidebar și gruparea jurnalului rămân propuneri. |
| HTTP-001 | Necritic | Traceback pentru respingerea așteptată a unui artefact neautorizat observat la v0.11; accesul este blocat și testul a trecut. Curăță logarea fără a relaxa protecția. |

Nu trata aceste limitări ca erori demonstrate în toate situațiile; unele sunt restricții de proiectare sau teste încă neefectuate. Nu închide o problemă fără dovezi de remediere.

## Infrastructură publică v0.12.1

- **CI-001 — închisă.** Protecția main și sursa GitHub Actions pentru `Quality gate` au fost confirmate prin API. PR #6 a fost integrat sub regulă.
- **LAB-001 — parțial remediată.** Captura, digestul bazei și buildul candidat au fost raportate. Inventarul 23/23 și cele 4/4 probe funcționale au trecut pe candidat. Pentru reproducere binară rămân de documentat proveniența și hashurile pachetelor wheel și SBOM-ul.
- BENCH-002: suita E01–E12 este publică, posibil contaminată. Repo privat și teste blind noi sunt pendinte; nu reutiliza referințele publicate drept secrete.
- DB-001: v0.12.3 adaugă identitatea și versiunea jurnalului în `studio.sqlite`. Migrarea generală a bazelor rămâne în afara acestei livrări.
- **SEC-001 — închisă pentru configurare.** Raportarea privată, Dependabot, scanarea de secrete și push protection au fost confirmate prin API. Acoperirea detectării este limitată la formatele și istoricul scanat.

## Limite la v0.12.2

- Publicarea verifică fișierul deschis și limitele lui. Procesele native rulează cu drepturile utilizatorului local, iar integritatea directorului de destinație depinde de contul gazdă.
- Fixarea la un ID Docker protejează identitatea imaginii pe durata execuției. Evaluarea vulnerabilităților depinde de proveniența imaginii, dependențe și daemon.
- Auditul HTTP acoperă interfața locală și descărcările aplicației. Deschiderea fișierelor salvate în programe externe ține de frontiera acelor programe.

## Limite la v0.12.3

- Cititorul publică revizii pentru corecții de telemetrie pe același ID. Adaptarea formatului v0.12.3 la obiectul `Page` și schema strictă din Core Iteration 2 face parte din integrarea v0.13.0.

## v0.12.4 — restricted audit candidate, not qualified for release

[Draft PR #14](https://github.com/IoanNatanael/nazera/pull/14). Code checkpoint `6ce9db00b39593196a54a5dc92abb036aa6e1569` passed [CI run 47437930194](https://github.com/IoanNatanael/nazera/actions/runs/47437930194) on all five jobs. Subsequent code checkpoint `49725ce3631786c5079c3ee395758d7e0c72a260` is the proposed audit target; its CI must be checked separately. No merge, tag, release, rebrand, persistent profile access or Learning integration. See the [implementation checkpoints](docs/infrastructure-hardening-v0.12.4.md), [compliance matrix](docs/infrastructure-compliance-v0.12.4.md) and [isolated local qualification runbook](docs/hardening-local-qualification.md). Independent audit and target-runtime verification are required. The Python Lab production path, OpenFOAM, POSIX native solver launches, Codex/Claude CLI and opaque binary downloads remain blocked. 

- **Release blockers:** independent audit (including positive controls and mutations), local solver/Job Object acceptance, Docker daemon/volume cleanup and protected evaluator isolation, complete routing-write and credential-flow review, and full backup/restore rehearsal across the related databases. ST-33 is reserved for v0.13.0.
- External effects after first send cannot be recalled. Reservations remain charged in uncertainty; no automatic reconciliation or semantic deduplication. Separate provider DB and common ledger are linked conservatively, not an atomic distributed transaction.
- Native trusted executables are not a sandbox against malicious binaries, DLLs or other processes of the same OS user. Windows only with explicit identity approval. Unsupported paths are denied. Docker image identity alone is not qualification; fixed diagnostic probe is not permission to run arbitrary candidates.
- Text exports reject exact known values and supported representations; unknown credentials, arbitrary encodings, compound formats and semantic sensitive-data detection are not certified. Opaque downloads disabled. HTTP concurrency bounded; local untrusted clients can still cause denial of service; Ctrl+C latches emergency stop. Cross-process host/CLI fencing and independent cancellation coverage need audit.
- Additive schema changes in this draft are not an upgrade path for intermediate development DBs. Use fresh synthetic profiles. Do not repair, reset stop, migrate or overwrite production data without separate approval.
