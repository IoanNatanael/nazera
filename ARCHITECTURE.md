# Arhitectura tehnică

Descrierea componentelor din v0.12.x. Componentele propuse sunt în [ROADMAP.md](ROADMAP.md).

## Fluxuri

```mermaid
flowchart TD
 U[Utilizator / UI locală] --> H[app.py / HTTP localhost]
 H --> C[engine.py / DAG clasic]
 H --> A[autonomous_engine.py / buclă serială]
 A --> D[Director AI autorizat]
 D --> A
 A --> V[Validare decizie și rezervare buget]
 V --> T[autonomous_tools.py / adaptoare]
 T --> L[Python Lab / Docker]
 T --> R[ISA / Crossref / NASA POWER]
 T --> P[Specialiști AI / review]
 T --> S[engineering_execution.py]
 S --> N[Șabloane numerice / runtime]
 N --> X[Simulatoare native sau OpenFOAM Docker]
 X --> S
 S --> T
 T --> J[Checkpoint / evenimente / dovezi]
 J --> A
 J --> F[Raport sau abținere]
```

## Harta codului

| Componentă | Fișiere | Responsabilitate |
|---|---|---|
| Identitate și profil | identity.py, storage_paths.py, credentials.py | Versiune, alegere imuabilă a profilului per sesiune, credențiale locale |
| Interfață și API | app.py, static/index.html, static/ui.js, static/style.css | Server local, protecții HTTP, UI și operații explicite |
| Flux clasic | engine.py | Misiuni DAG, planificare, execuție și rezultate vechi |
| Motor autonom | autonomous_engine.py | Decizie, validare, rezervare, execuție, checkpoint, replanificare |
| Capabilități | autonomous_tools.py | Aritmetică restrânsă, ISA, date, bibliografie, Python, delegare, review, simulate |
| Simulatoare | engineering_specs.py, engineering_models.py, engineering_runtime.py, engineering_execution.py | Scheme numerice, șabloane, procese, parsare și referințe analitice |
| Laborator izolat | python_lab.py, lab/Dockerfile, lab/runner.py | Cod candidat în Docker, teste și artefacte |
| Modele și cote | gemini_api.py, external_providers.py, quotas.py, model_registry.py, tool_ecosystem.py | Rute și cote, catalog, competențe aprobate, adaptoare |
| Benchmark | engineering_suite.py, intelligence_lab.py, benchmark_policy.py, capacity.py | Suită versionată, evaluare, livrare, bugete, reluare |
| Cercetare și memorie | research_tools.py, data_engine.py, semantic_memory.py, specialist_tools.py | Surse publice, proveniență, embeddinguri și operații specializate |

## Persistență

Profilul activ este fixat la începutul sesiunii. %LOCALAPPDATA%\NAZERA conține spațiile workspace, providers, intelligence, semantic și datele auxiliare. RSA_DATA permite un profil complet izolat. Nu copia SQLite în timp ce procesele sunt active; urmează CONTRIBUTING.md.

- workspace/studio.sqlite: misiuni clasice, agent_missions și agent_events; actualizare checkpoint/eveniment în tranzacție.
- workspace/quota.sqlite: rezerve, consum și cooldown.
- providers/providers.sqlite: date furnizori; credențiale protejate local.
- intelligence/benchmarks.sqlite: rezultate pe suite și configurații; profile aprobate separate de rezultate brute.
- semantic/memory.sqlite: fragmente, vectori, sursă, scope și spațiu de embedding; indexul nu este încă motor de lecții.
- workspace/autonomous/<id>/steps/<id>/: specificații, artefacte, loguri și rapoarte; manifest cu SHA-256; diagnostics separate de evidence.

## Contract autonom

Directorul propune o acțiune JSON. Motorul verifică schema, permisiunile, dovezile și bugetul înainte de dispatch. Acțiunile și consumul se înregistrează; operațiunile neconfirmate nu se reexecută identic la restart. Pauza este cooperativă. Raportul cu review distinct nu este certificare științifică. Cloud, instrumente publice, laboratorul și simulatoarele sunt permisiuni explicite. Nicio inferență la simpla deschidere a interfeței.

## Frontiera de execuție inginerească

### Restricted session policy

`restricted_policy.py` captures `NAZERA_SESSION_POLICY` once at process startup; `execution_authority.py` pins that value when the common authority initializes, before grants or leases can be created. Missing or unknown values select Restricted; only the explicit startup value `standard` selects the existing non-Restricted behavior. No UI, HTTP API, mission field, environment edit or approval-registry edit can change the captured policy during that process lifetime. In Restricted, simulate is hidden from the director context, excluded from reconstructed effective grants and denied by the common request factory before any lease reservation, including the operator/CLI path. Decision validation, durable admission, action dispatch, engineering execution and the native runner remain independent final checks. Existing historical grant and executable-approval records remain unchanged and do not override the policy. This application-level deny rule is not an operating-system sandbox and does not contain malicious same-user processes.

`capacity.inventory()` discards an interrupted local HTTP inventory response, including `IncompleteRead.partial`, and continues without the local inventory. `secure_http.local_inventory()` requires a single valid `Content-Length` or strictly complete `Transfer-Encoding: chunked` framing before JSON parsing; chunk sizes, data separators, zero terminator and trailers are checked from raw response bytes. Ambiguous, incomplete, unframed or over-1-MiB bodies fail closed; chunk framing overhead is capped at 64 KiB. Chunk extensions are rejected. Other transport paths are unchanged.

simulate acceptă model și parameters. Parametrii sunt numere cu unități în cheie, intervale și valori implicite. Nicio cale, macro, comandă ori sursă arbitrară de model în simulatoarele native. engineering_runtime lansează executabile fixe cu shell=False, mediu filtrat, director temporar, timeout și limite monitorizate. Nativele nu sunt un sandbox. OpenFOAM folosește imaginea locală identificată prin digest, Docker local fără rețea, fără pull și fără montare host.

Rezultatul trece verificările analitice înainte de a deveni dovadă. La eșec, logurile și engineering.json rămân diagnostice. Hashurile verifică integritatea, nu validitatea științifică. Vezi README pentru cele opt șabloane.

## Contracte introduse în v0.12.2

- Checkpointul și jurnalul salvează în aceeași tranzacție fiecare rezultat `unknown`, cu fază, pas, rută, cauză și referință `started_event_seq`. Pentru o acțiune, checkpointul păstrează și ID-ul, fingerprintul și ID-urile dovezilor. Argumentele complete rămân în evenimentul local `action_started`.
- Recuperarea păstrează schema 1 și corelează checkpointurile vechi cu evenimentele de pornire existente. Reluarea după restart cere confirmare, păstrează bugetul rezervat și blochează același fingerprint. Un rezultat necunoscut rămâne în audit fără a deveni dovadă de succes sau eșec.
- Adaptorul de simulări citește artefactele din descriptorul deschis de aplicație. Linux traversează intrările relativ la descriptori de director, fără symlinkuri. Windows verifică atributele și calea finală ale handle-ului deschis. Publicarea mută lotul pregătit în directorul final după ce au trecut toate verificările de dimensiune și integritate.
- Python Lab folosește un singur image ID și endpoint Docker local pentru containerul de intrare și cel de execuție. `execution.json` păstrează `image_id`. Vezi [configurarea ID-ului aprobat](LAB_REPRODUCIBILITY.md).

## Contractul experiențelor în v0.12.3

`autonomous_engine.py` salvează evenimentele și checkpointul într-o singură tranzacție SQLite. Pornirea păstrează bugetele, permisiunile, identitățile cunoscute și referințele disponibile directorului după limitarea contextului. Rezultatul consemnează consumul măsurat, cauzele, datele numerice permise și amprentele artefactelor. Obiectivul original rămâne în profilul misiunii cu acces restricționat. Cititorul operează pe câmpurile filtrate și referințe.

`ExperienceReader(path_to_studio_sqlite)` citește în mod read-only. `read_after(cursor, limit)` returnează un dicționar cu `experiences` și `next_cursor`. Cursorul este opac și legat de sursă. `get_experience(experience_id, revision=None)` întoarce revizia exactă când este cerută și ultima revizie când argumentul este omis. `get_evidence(evidence_id, revision=1)` suportă revizia unică a dovezii. ID-ul experienței se bazează pe evenimentul de pornire când acesta poate fi identificat. Dovezile exportate au clasa `metadata_only`. [Contractul dovezilor](docs/experience-evidence.md)

Motorul emite revizia 1 la finalizarea experienței. Codul intern autorizat poate adăuga o corecție de telemetrie în `agent_events`, prin `append_usage_revision`. Corecția păstrează ID-ul, evenimentul terminal, rezultatul și dovezile. Reviziile sunt consecutive. O reîncercare identică returnează secvența existentă, iar o corecție conflictuală este respinsă. `read_after` ordonează inclusiv corecțiile după secvența de jurnal. Consumatorul salvează cursorul atomic cu efectele asociate perechii `(experience_id, revision)`.

Arhiva Worker GPT I, Core Iteration 2, cere o adaptare de format pentru v0.13.0. Consumatorul așteaptă un obiect `Page`, schema `nazera.experience/1.0`, ID-uri și enumerări normalizate și închiderea referințelor la dovezi. Acest adaptor este o sarcină de integrare a consumatorului. Cititorul de release păstrează formatul operațional și accesul `metadata_only`.

Stările operaționale sunt `succeeded`, `failed`, `unknown` și `cancelled`. Starea epistemică se înregistrează independent. Experiențele istorice cu informații insuficiente sunt `legacy` și `incomplete`. Când un rezultat istoric `action_failed` coexistă cu `uncertain` pentru aceeași acțiune, cititorul emite un singur rezultat `unknown`.

La prima deschidere prin motor, tabela aditivă `agent_journal_meta` primește identitatea sursei și versiunea contractului. Înainte de actualizare, oprește aplicația și păstrează un backup verificat conform [CONTRIBUTING.md](CONTRIBUTING.md). Include întregul `studio.sqlite` în backup pentru a păstra ID-urile și cursoarele. După o restaurare, verifică integritatea SQLite și identitatea sursei înainte de a relua citirea.

## Extindere viitoare

### CLE-I1 — packaged Core, product OFF

The original Learning Core Iteration 3 package is present under `learning_core/`, with its SQLite schema 3 and tests. No production module imports or constructs it, and no ExperienceReader is connected to active processing. The engine's default mode is `OFF`; OFF performs no journal read or Learning budget consumption. The product agent cannot extract, validate, promote or retrieve lessons. The original operational journal and its Shared Experience Contract 1.0 projection remain unchanged. See [continuity checkpoint](docs/learning-core-continuity.md) and [baseline manifest](docs/learning-core-baseline-manifest.json).

Host scheduling, budgets, evidence eligibility, promotion, agent retrieval, migration/backup and any ACTIVE product operation remain separate authorization and qualification work.

## Infrastructură v0.12.1

ci_check.py rulează testele în profil temporar și selftest autonom separat; .github/workflows/quality.yml orchestrează verificările fără chei, cu Quality gate. lab_reproducibility.py capturează distribuțiile din imaginea locală și construiește doar o imagine candidat; Dockerfile-ul și imaginea implicită nu se schimbă. API-ul de benchmark etichetează suita publică; nu există încă evaluator privat integrat. Vezi SECURITY.md, BENCHMARKS.md și LAB_REPRODUCIBILITY.md.


## v0.12.4 restricted audit candidate

The common execution ledger joins the operational transaction before dispatch. Provider-specific quota rows carry a unique execution link; transport requires the persisted receipt. First-byte and subsequent socket writes recheck the grant under a host launch fence. An uncertain effect identity blocks exact replay across sessions without claiming semantic deduplication. Trusted configuration and activity (including a future SHADOW slot) are mutually exclusive. No Learning code, promotion authority or ExperienceReader changes. Candidate Python Lab is denied pending independent Docker/evaluator qualification. Trusted native Windows execution uses a fixed command contract, explicit executable identity and Job Object containment, not OS-level isolation from a malicious same-user executable. See [hardening implementation](docs/infrastructure-hardening-v0.12.4.md).


Corrective boundary: cooperating hosts own one canonical profile/workspace for process lifetime. Local SQLite security and quota anchors are written before authority commits; mismatches deny rather than reset. Provider receipt checks refer to actual linked quota rows. Recheck reconstructs consumed request binding; HTTP transport checks actual wire effect. Independent stop marker is observed at dispatch and by a host watchdog; already delivered effects remain uncertain. Classic task artifacts are published from bounded checked bytes and carry digest receipts; native logs are checked before publication. Separate operational and epistemic authority, Core Iteration 3 not integrated.


## Corrective implementation handoff — 2026-12-05

Code target `97103b5702f2203b635df2f0ce51d20e40705be1` — [CI PR 47448701713](https://github.com/IoanNatanael/nazera/actions/runs/47448701713); All five PR jobs verified PASS on this exact code SHA. The documentation-only descendant is not a new code target.

The prior code checkpoint `7239aaae0ba464f5cb0f057711d33bc35e410825` passed both push/PR CI (47447894090, 47447900047); 292 tests on both Windows configurations, 287 passed + 5 skipped on Ubuntu, autonomous selftest 8/8. Corrective commits after the original audit: 69dc0c2, 945aedb, cdf9771, ee3e502, 63d7eb4, a2ef60b, 1f827da, a85b496, c34df27, 7239aaa, b7874a8 and 97103b5. Intermediate CI failures were conservatively retained, including the old lab fixture expecting paths instead of bytes and the old over-limit log fixture expecting a truncated file instead of withholding. No force push.

See the [AUD-I-01–10 and ST-01–44 matrix](docs/infrastructure-compliance-v0.12.4.md) and [isolated CMD runbook](docs/hardening-local-qualification.md). NO-GO for merge, release, integral runtime qualification and Learning integration. Restricted re-audit only. Python Lab production, OpenFOAM, POSIX native, Codex/Claude CLI, opaque binary exports and lesson promotion remain blocked. Core Iteration 3 remains separate. No personal profile or actual inference accessed.

## CLE cumulative integration CP03 — Draft candidate

Runtime stays OFF by default. The private status route reports volatile state. Trusted local OBSERVE and the explicit admission interfaces share the existing authority ledger and its integrity anchor. The Worker I extension remains responsible for epistemic evaluation. See [CP03 validation](docs/cle-cp03-validation.md).

## CLE CP04 — synthetic qualification candidate

The synthetic harness anchors the SHADOW store and binds Core reservations to the common authority. GuardedStore requires journal history within protected reads and writes. Optional process reauthorization is explicit and bound to the existing temporary profile and manifest. See [CP04](docs/cle-cp04-validation.md).

## CLE CP05 — functional qualification candidate

CP05 binds one exact lesson and an immutable application context to separate retrieval and consumption rechecks. A historical result confers no authority. The fixed consumer runs under a distinct existing execution lease in the synthetic harness. See [CP05 qualification](docs/cle-cp05-validation.md).
