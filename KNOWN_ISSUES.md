# Limitări și probleme cunoscute

Stare la 3 decembrie 2026, candidat v0.12.0. Vezi VALIDATION.md pentru dovezi și ROADMAP.md pentru direcții.

| ID | Stare | Problemă / acțiune |
|---|---|---|
| ENG-001 | Corectată, retestată | OpenModelica: resource; limită de compilare 768 MiB / 15000 fișiere și diagnostic. Cauza exactă inițială nu a fost stabilită; proba a trecut. |
| ENG-002 | Corectată, retestată | OpenFOAM: /openfoam/bash inexistent; entrypoint implicit al imaginii, restricțiile Docker păstrate. Proba a trecut. |
| ENG-003 | Limitare | Șabloane finite; nu există CAD/FEM/CFD arbitrar, import STEP general sau Navier–Stokes. Extindere cu contracte și verificări. |
| ENG-004 | Limitare | Procesele native nu sunt sandbox; limitele de disc și oprirea sunt best effort; digestul executabilului nu acoperă toate bibliotecile. |
| AG-001 | Limitare | Buclă serială, obiective de maximum 5000 caractere; fără paralelism adaptiv. |
| AG-002 | Limitare | Pauza este cooperativă, termenul nu este întrerupere hard; nu relua operațiuni incerte fără verificare. Fingerprintul nu detectează reformulări echivalente. |
| AG-003 | Nevalidat live | Directorul real, delegarea și review cloud nu au trecut încă o campanie reală controlată. Demo și teste scriptate nu măsoară inteligența. |
| BENCH-001 | În așteptare | Suita 2.1 nu are încă profiluri live confirmate la ultimul checkpoint. Cele 24 rezultate 2.0 sunt arhivate, nu clasament nou. |
| MEM-001 | Planificat | Memoria semantică nu învață încă automat din experiențe; v0.13.0. |
| RES-001 | Limitare | Crossref metadata și NASA POWER suprafață; nu sunt acces general la literatură ori date eoliene de altitudine. |
| VAL-001 | Limitare | Verificarea unui șablon și review AI nu certifică validitatea științifică a unei misiuni. |
| UI-001 | Parțial remediată | Titlul demo, permisiunile și tabelele structurate îmbunătățite în v0.12; verificarea UI finală este pendinte. Istoricul autonom în sidebar și gruparea jurnalului rămân propuneri. |
| HTTP-001 | Necritic | Traceback pentru respingerea așteptată a unui artefact neautorizat observat la v0.11; accesul este blocat și testul a trecut. Curăță logarea fără a relaxa protecția. |

Nu trata aceste limitări ca erori demonstrate în toate situațiile; unele sunt restricții de proiectare sau teste încă neefectuate. Nu închide o problemă fără dovezi de remediere.

## Infrastructură publică v0.12.1

- CI-001: Quality gate PASS la 373e292; protecția main necesită configurare de maintainer și verificarea noului HEAD.
- LAB-001: inventarul real a fost raportat și versiunile înregistrate; captura locală, digestul bazei și buildul candidatului sunt pendinte; producția rămâne intactă. Pin-urile de versiune nu echivalează cu hashuri de wheels sau reproducibilitate binară.
- BENCH-002: suita E01–E12 este publică, posibil contaminată. Repo privat și teste blind noi sunt pendinte; nu reutiliza referințele publicate drept secrete.
- DB-001: checkpoint autonom are SCHEMA=1, dar migrarea complet versionată a bazelor rămâne pentru v0.13.
- SEC-001: verifică activarea raportării private și a regulilor GitHub. Scanarea nu garantează absența tuturor secretelor.
