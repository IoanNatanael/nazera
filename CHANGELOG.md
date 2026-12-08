## v0.13.0 — Continuous Learning Engine, inactive integration (release preparation; not published)

- Preserve Core Iteration 3 / SQLite 3 and Shared Experience Contract 1.0; CP01–05 host/evidence/admission and bounded exact-use experimental integration with common authority, guarded profiles, revocation and conservative accounting/recovery. Product remains OFF and Restricted.
- Functional T20/ST-33, ET01–15 and HT01–18 scoped evidence; B01 18/18, B02 3/3 and EXT-03 accepted as reported; EXT-06 reconciled. No integral epistemic or performance claim.
- B03-F1/F2/F3 and F2-R1/R2 preserved. Initial CI 48144431848 failed; R2 isolated OFF-R01 volatile state, final candidate `bf76812181b5f6520b9c048dba3d76a63da2926e` passed CI 48146310528 5/5. AST negative control count corrected from 19 to 20 without altering tests.
- Project Control accepts B03 OFF and B04 inactive distribution only. EIG integral NOT ACCEPTED; OBSERVE/SHADOW/ACTIVE NO-GO. [Release notes](docs/v0.13.0-release-notes.md), [manifest](docs/v0.13.0-evidence-manifest.md), [residuals](docs/v0.13.0-residual-register.md).
- Publication remains pending: candidate executable identity is 0.13.0 / Continuous Learning Engine — OFF Integration after the separately authorized identity change; Gitleaks and final reviewed CI are required. No merge/tag/release here. Historical entries below retain original checkpoint status.

## v0.12.4 Restricted - integrated; tag and release pending (7 December 2026)

The Restricted infrastructure candidate `8ed42fc7ca2e89412fd25c4b9b386909969cc0bb` was integrated into `main` by merge commit `e4e553d39c0799aa33bfd3ad9df7c45e9abc6f7f`. CI passed 5/5 on the retargeted PR run [47923994644](https://github.com/IoanNatanael/nazera/actions/runs/47923994644) and on `main` after integration [47926846280](https://github.com/IoanNatanael/nazera/actions/runs/47926846280). Project Control accepted Infrastructure Safety Gate - Restricted for the qualified scope.

This entry records integration, not a published release. Q2/Q3, Python Lab, unqualified native/CLI capabilities and Learning Engine remain disabled. No tag or release is published because the existing version identity in `identity.py` remains `0.12.3`; changing it is an executable change outside this documentation-only reconciliation.

---

## Q4 evidence reconciliation — document-only checkpoint (2026-12-07)

- Added a candidate-bound Q0–Q4 Restricted evidence matrix for `8ed42fc7ca2e89412fd25c4b9b386909969cc0bb`, reconciling accepted RES reports, synthetic Q1-18/TLS evidence and the remaining Q2/Q3 restrictions.
- Verified Shared Experience Contract 1.0 producer/document blobs match the v0.12.3 tag. No product files, security boundaries, main branch or release tag changed.
- Recommended staged integration of PR #20 then PR #22; Q2/Q3 and Learning remain disabled until separate gates.

# Changelog NAZERA

## v0.13.0 CLE-I1 — Core packaged OFF (Draft; not released)

- Recover and verify the original Learning Core Iteration 3 archive and include its Core package, original tests and historical documentation without semantic edits to Core source.
- Keep product runtime disconnected from Learning Core. No import, reader, Learning database, extraction, validation, promotion or retrieval is wired into the agent; Core itself defaults to OFF.
- Draft PR #25 is based on `c62dafaa14fb514b3ef43d9aad397da3e9321bc6`; CI Quality gate run `47941043767` passed 5/5, and Gitleaks found no issues in the index or 107-commit history. No merge or release.
- Mechanically update release-reader test source pins to exact v0.12.4 Restricted baseline. Preserve Shared Experience Contract 1.0 files and operational journal behavior.
- Add baseline manifest, continuity record and OFF/contract boundary regressions. No version identity change, profile migration, merge or release.

## Corrective candidate — RES-04.1 (not released)

- Strictly validate Ollama inventory chunked framing before JSON parsing, including chunk separators, zero terminator and complete trailers.
- Preserve chunked compatibility because Ollama does not contractually require Content-Length; impose a 64 KiB framing-overhead bound and retain the 1 MiB body bound.
- Add real loopback regressions for malformed and complete chunked framing.

Rezumat al etapelor documentate în README și istoricul Git. Nu este o listă exhaustivă a fiecărui commit. Versiunile candidate sunt separate de cele integrate.

## Corrective candidate — RES-03 / RES-04 (not released)

- Pin the Restricted policy in the common execution authority and reject `simulate` before lease reservation, including operator/CLI sessions.
- Remove `simulate` from reconstructed effective grants during Restricted sessions while preserving persisted historical grant and native approval records.
- Validate local inventory response framing and received length before parsing JSON; refuse incomplete, contradictory, unframed or oversized bodies.
- Offline CI: 369 tests (368 passed, 1 skipped); autonomous acceptance 8/8. Synthetic process-level and real loopback tests confirm no simulation reservations or native launches, preserve positive controls, and reject truncated/invalid inventory responses.

## Corrective candidate — RES-01 / RES-02 (not released)

- Captured Restricted-session policy at process startup, fail-closed by default. Simulator requests are denied at decision/admission and execution adapters; mission flags and executable-registry edits cannot re-enable them in-session. This does not replace operating-system isolation.
- `capacity.inventory()` now treats `http.client.IncompleteRead` as an invalid whole response and discards its partial bytes.
- Offline validation on the separate candidate: 363 tests run (362 passed, 1 skipped); autonomous acceptance 8/8. No native solver, Docker, provider, merge or release run.

## v0.12.3 — Experience Integrity & Observability

Integrată prin [PR #12](https://github.com/IoanNatanael/nazera/pull/12) și publicată ca [tag adnotat v0.12.3](https://github.com/IoanNatanael/nazera/tree/v0.12.3) la `2defa68`. Toate cele cinci joburi [CI pe main](https://github.com/IoanNatanael/nazera/actions/runs/47077690675) au trecut după integrare.

- Jurnalul autonom distinge cauzele furnizorului, transportului, cotelor, contractului decizional, calculului și verificării. Erorile ambigue păstrează certitudinea și, când sunt disponibile, mai multe cauze.
- Pornirea și rezultatul includ contextul decizional filtrat, versiuni, referințe la dovezi și consumul observat. Cititorul local `ExperienceReader` 1.0 expune starea operațională și starea epistemică separat.
- Jurnalul își păstrează identitatea la backup și restaurare. Evenimentele istorice rămân intacte și sunt marcate ca incomplete la citire. Recuperarea unei acțiuni incerte păstrează rezultatul necunoscut.
- Corecțiile de telemetrie se adaugă ca revizii consecutive și pot fi reluate de la un cursor anterior. Reîncercarea identică păstrează același eveniment.
- Proveniența observată a dovezilor include dependențe și limitele fragmentelor primite de reviewer. Reutilizarea textuală detectată exclude familia producătorului din selecția reviewerului. [Contractul dovezilor](docs/experience-evidence.md)

## v0.12.2 — Learning Readiness

Integrată prin [PR #8](https://github.com/IoanNatanael/nazera/pull/8) și publicată ca [tag adnotat v0.12.2](https://github.com/IoanNatanael/nazera/tree/v0.12.2) la `0124eb7`. Toate cele cinci joburi [CI pe main](https://github.com/IoanNatanael/nazera/actions/runs/47006284325) au trecut după integrare.

- Checkpointuri recuperabile pentru decizii și acțiuni cu rezultat necunoscut, corelate cu jurnalul SQLite.
- Publicare de artefacte prin descriptori verificați, limite pe lot și manifest SHA-256 pe Windows și Linux.
- Identitatea imaginii Python Lab fixată pe execuție, cu opțiune pentru un ID aprobat și proveniență în `execution.json`.
- Descărcări HTTP cu nume UTF-8 codificate și politică CSP izolată. Auditul țintit a verificat afișarea textuală și tokenul de sesiune.
- Regresii offline pentru recuperare, fișiere, Docker, HTTP și limitele numerice. Dovezile sunt în [VALIDATION.md](VALIDATION.md).

## v0.12.1 — Public Repository & Quality Infrastructure

Integrată prin [PR #5](https://github.com/IoanNatanael/nazera/pull/5) și publicată ca tag adnotat la `dd4fafe`. [PR #6](https://github.com/IoanNatanael/nazera/pull/6) a actualizat starea după integrare.

- CI Windows/Linux cu Quality gate, acțiuni pin-uite și Gitleaks verificat prin SHA-256; reguli read-only, fără inferențe.
- README concis în engleză, istoric arhivat, SECURITY.md, BENCHMARKS.md și LAB_REPRODUCIBILITY.md.
- Inventar raportat de 23 de distribuții, CPython 3.12.16, Linux/amd64 și referință în `lab/requirements.lock`. Candidatul Docker a trecut verificarea 23/23 a versiunilor și 4/4 probe funcționale raportate. Diagnosticul laboratorului de producție a trecut separat.
- Etichetare public-regression în API, export JSON/Markdown și UI; evaluări blind viitoare separate.
- 7 teste offline noi. CI a trecut pe toate cele trei configurații, cu 4 teste specifice Windows omise pe Linux. Verificarea UI și a catalogului a fost raportată, iar cele 24 de înregistrări istorice au fost confirmate direct în SQLite.
- Protecția main impune PR și `Quality gate` de la GitHub Actions. Raportarea privată, Dependabot și protecțiile pentru secrete au fost activate și verificate.

## v0.12.0 — Engineering Execution Engine

Integrată prin [PR #4](https://github.com/IoanNatanael/nazera/pull/4) și publicată ca tag adnotat la `b4744b7`.

- Acțiune simulate în motorul autonom; opt șabloane, șapte simulatoare.
- Transfer Gmsh → CalculiX cu două discretizări și verificarea volumului, deplasării și echilibrului.
- Intrări numerice validate, runtime fără shell arbitrar, limite de proces și log, manifest și identitatea executabilului.
- Rezultate structurate, catalog detectat/neprobat, diagnostice separate, permisiuni lizibile.
- Harness nativ și test RC prin motorul autonom cu director scriptat.
- Corecții OpenModelica (scratch specific compilării, diagnostic detaliat) și OpenFOAM (entrypoint implicit al imaginii).
- Documentație centralizată, runbook CMD și predare între agenți.
- Regresia pe ultimul commit al PR-ului #4, `ca0ef81`, a trecut 182/182 teste Windows. Cele opt probe native au trecut în două rulări și apoi împreună pe candidatul v0.12.1. Dovezile sunt în [VALIDATION.md](VALIDATION.md).

## v0.11.0 — Autonomous Agent Engine

- Buclă autonomă serială separată de DAG; director local/auto/cloud explicit.
- Permisiuni și rezervări persistente; pauză, restart, acțiuni incerte fără replay identic.
- Jurnal SQLite, dovezi cu hash, review distinct și raport/abținere.
- UI NAZENT · Autonom, demo offline, monitorizare și descărcări.
- Validare offline: 150 teste, 8/8 selftest, demo UI, 24 rezultate istorice păstrate.

## v0.10.2 — Benchmark Reliability

- Engineering Advanced 2.1; E01 clarificat și echilibrat (32 cazuri); E10 cod verificat (20 cazuri).
- Livrare, trunchiere, format și scor separate; bugete și timeouturi adaptate; reluare limitată.
- Reevaluare Docker fără regenerare/duplicare; rezultate istorice păstrate, profiluri separate.
- Validare: 131 teste și 4/4 probe Docker, 24 rezultate păstrate.

## v0.10.1 — Identity & Foundation

- NAZERA/NAZENT, identitate centralizată, rebranding UI, repository și profil permanent.
- Migrare cu backup, selecție de profil fixă per sesiune, verificare și recuperare sigură.
- Validare finală: 120 teste; profil, credențiale, rezultate istorice și server verificate.

## v0.10.0 — Engineering Tool Ecosystem

- Catalog multi-provider, specialiști NVIDIA experimentali, memorie semantică locală, NASA POWER cu manifest.
- Integrare multi-provider în fluxul clasic; detecția simulatoarelor înainte de adaptoarele v0.12.
- Validare Windows raportată: 103 teste; opt probe externe de instalare/funcționare.

## v0.3–v0.9 — fundația Research Studio AI

- Router multiagent, cote, persistență, ISA/Crossref, review; DPAPI.
- Python Lab Docker, catalog, evaluări Engineering Advanced și Capacity Engine.
- Extindere Groq, NVIDIA, OpenRouter, Cohere și Cloudflare; rezultate de benchmark persistente și aprobări.

Pentru detaliile istorice consultă README, tagurile și PR-urile. Starea curentă nu se deduce din exemplele istorice.

## v0.12.4 — restricted audit candidate, not qualified for release

[Draft PR #14](https://github.com/IoanNatanael/nazera/pull/14). Code checkpoint `6ce9db00b39593196a54a5dc92abb036aa6e1569` passed [CI run 47437930194](https://github.com/IoanNatanael/nazera/actions/runs/47437930194) on all five jobs. Subsequent code checkpoint `49725ce3631786c5079c3ee395758d7e0c72a260` is the proposed audit target; its CI must be checked separately. No merge, tag, release, rebrand, persistent profile access or Learning integration. See the [implementation checkpoints](docs/infrastructure-hardening-v0.12.4.md), [compliance matrix](docs/infrastructure-compliance-v0.12.4.md) and [isolated local qualification runbook](docs/hardening-local-qualification.md). Independent audit and target-runtime verification are required. The Python Lab production path, OpenFOAM, POSIX native solver launches, Codex/Claude CLI and opaque binary downloads remain blocked. 

- Transport HTTP cu reverificare la scriere, fără redirect/proxy implicit, limite de răspuns și cote corelate cu execuția.
- Identitate de efect incertă persistentă; rezervare unică și refuzul replay-ului identic inclusiv într-o misiune nouă.
- Comenzi native fixe, aprobări explicite și Windows Job Objects. Proba nativă efectivă rămâne locală.
- Export textual filtrat, citire prin descriptor, snapshot de intrări și API autentificat cu limite de admitere.
- Oprire de urgență independentă de model, mutații operator serializate, regresii și probe locale explicite. Ctrl+C în server activează oprirea persistentă.


## Corrective implementation handoff — 2026-12-05

Code target `97103b5702f2203b635df2f0ce51d20e40705be1` — [CI PR 47448701713](https://github.com/IoanNatanael/nazera/actions/runs/47448701713); All five PR jobs verified PASS on this exact code SHA. The documentation-only descendant is not a new code target.

The prior code checkpoint `7239aaae0ba464f5cb0f057711d33bc35e410825` passed both push/PR CI (47447894090, 47447900047); 292 tests on both Windows configurations, 287 passed + 5 skipped on Ubuntu, autonomous selftest 8/8. Corrective commits after the original audit: 69dc0c2, 945aedb, cdf9771, ee3e502, 63d7eb4, a2ef60b, 1f827da, a85b496, c34df27, 7239aaa, b7874a8 and 97103b5. Intermediate CI failures were conservatively retained, including the old lab fixture expecting paths instead of bytes and the old over-limit log fixture expecting a truncated file instead of withholding. No force push.

See the [AUD-I-01–10 and ST-01–44 matrix](docs/infrastructure-compliance-v0.12.4.md) and [isolated CMD runbook](docs/hardening-local-qualification.md). NO-GO for merge, release, integral runtime qualification and Learning integration. Restricted re-audit only. Python Lab production, OpenFOAM, POSIX native, Codex/Claude CLI, opaque binary exports and lesson promotion remain blocked. Core Iteration 3 remains separate. No personal profile or actual inference accessed.

## CLE cumulative integration CP03 — Draft candidate

Combined the verified Boundary-01 and Host GEN2 CP03 deltas. Preserved the product OFF default and added an integration check for the shared anchor over request receipts and observation tombstones. See [CP03 validation](docs/cle-cp03-validation.md).

## CLE CP04 — synthetic qualification candidate

Combined the CP04 epistemic and Host deltas on CP03, pinned the reconciled OFF guard and added explicit synthetic restart reauthorization. See [CP04](docs/cle-cp04-validation.md).

## CLE CP05 — functional qualification candidate

Integrated CP05 exact use, the temporary ACTIVE manifest and deterministic consumer. Added qualification of the real dispatch, accounting and restart path with the product OFF. See [CP05](docs/cle-cp05-validation.md).
