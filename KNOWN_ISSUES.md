## Candidate-only Restricted gate limitations (2026-12-07)

These items apply to candidate `8ed42fc7ca2e89412fd25c4b9b386909969cc0bb`; they do not mean the candidate is merged into stable `main`.

- Q2 native solver execution and Q3 live Docker/network isolation remain **not qualified** and must remain disabled. Provenance/inventory and offline evaluator fixtures do not establish native or daemon behavior.
- Synthetic Q1-18 used a controlled HTTPS observer, not a commercial provider. The corrected negative TLS control was accepted, but the failed-handshake peer identity was not independently captured and the trust chain behind the earlier invalid negative remains unknown.
- The initial independent framing harness recorded a refusal with `response_framing_denied` where it expected `response_framing_limit`. This was a rejection, not acceptance of excessive framing; the final suite tests fail-closed rejection and Project Control accepted RES-04.1.
- The process policy is not OS containment against hostile code running as the same user. Historical grants/approval records are preserved; the current Restricted policy must continue to be captured at process startup and checked at final boundaries.
- The effective protection configuration for `main` could not be queried (GitHub API 403); verify it through an authorized maintainer before merge.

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
