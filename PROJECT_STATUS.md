# Stare candidat NAZERA — 1 ianuarie 2027 (NZ740–742)

**Atenție:** aceasta este starea celui mai recent candidat de lucru verificat,
nu o lansare. `main` a fost verificat de coordonator la
`166dfeea9a2bbfbe0b26fbb65b8369c19e847859`. Lotul neintegrat
`candidate/nz740-741-production-prerequisites` are commitul
`274e40b6a007c8d428b0f9d02948bc96f41d21c5`, tree
`b8f8910b250d4d61d49f03c2bca88c2ba34a3277`; verificarea coordonatorului a
confirmat 952/952 fișiere sursă în staging. Față de părintele
`c3094209c9bd6b0caba8cf3b93d7b23e17f47775`, sunt adăugate numai două
documente de arhitectură. Acest checkpoint nu schimbă starea `main`,
versiunea, permisiunile sau calificarea nativă.

| Domeniu | Ce există / ce rămâne de calificat |
|---|---|
| Nucleu și STOP | Verificări Restricted offline; pornirea Windows nativă rămâne **NOT_RUN**, START **HOLD**. [Pachet de verificare read-only](docs/examples/WINDOWS-READ-ONLY-PREFLIGHT-BUNDLE.md), nu instalator. |
| Director și bugete | Fluxuri locale/sintetice și estimări delimitate; NZ737 corectează acceptarea răspunsurilor LOCAL malformate sau incomplete ([regresii](tests/test_local_director_response_protocol.py)). Apelul real al modelului și integrarea operațională nu au fost calificate; Free-only rămâne obligatoriu. |
| Proiecte, memorie și abilități | Fapte, analogii semantice, stea, reutilizarea dovezilor, corecția explicită și propuneri pending au dovezi offline. [Proba completă de memorie](docs/examples/COMPLETE-MEMORY-TRIAL.md) a trecut 4/4 pe părintele exact. [Dashboardul offline](docs/examples/OFFLINE-OPERATOR-DASHBOARD.md) nu este runtime. |
| Cercetare, inginerie, software | Trei familii de exemple offline există; [fișa de intake](docs/examples/REAL-PROJECT-INTAKE.md) documentează ce lipsește pentru proiecte reale. Validare end-to-end pe proiecte reale: **0/3**. |
| Învățare validată | Learning OFF; nicio calificare nouă pentru OBSERVE, SHADOW sau ACTIVE. |
| Produs utilizabil | Owner-ul nativ de proiect și ancora de integritate a metadata de producție rămân HOLD ([NZ740](docs/architecture/NZ740-PRODUCTION-METADATA-ANCHOR-REVIEW.md), [NZ741](docs/architecture/NZ741-PRODUCTION-PROJECT-NATIVE-OWNER.md)). Instalarea, backup/revenire și cele trei proiecte reale nu sunt validate integral. |

**Dovezi delimitate:** coordonatorul a raportat pe părintele exact 26/26
teste țintite și proba de memorie efectivă 4/4; nu s-au repetat testele
pentru cele două documente adăugate. [Campania Python Restricted anterioară](docs/examples/PYTHON-RESTRICTED-SUITE-HEALTH.md)
a înregistrat 1.296 PASS / 1.473 metode măsurate, 159 eșecuri/erori
(inclusiv părinți de subteste), 18 skip și 165 din 264 module nerulate.
Remedierile și verificările țintite ulterioare nu reprezintă un nou rezultat
integral; **nu declarăm full-suite PASS** sau produs pregătit de lansare.

**Următorul pas practic:** când laptopul țintă este disponibil, verificarea
read-only pe Windows a distribuției exacte cu Python-ul local deja instalat
(fără START, administrator ori profil real). Rezultat pozitiv = dovadă
pentru prerechizitele măsurate, nu autorizație de rulare. Calificarea
owner-ului nativ și ancorei de producție rămâne separată; între timp,
operatorul poate alege primul proiect real și completa fișa de intake.
Nu sunt autorizate prin acest status activarea, inferența reală, plățile,
merge-ul, CI sau publicarea unei versiuni.

---

**Arhivă istorică:** toate secțiunile de mai jos (inclusiv formulările de
stare „Current” din 8 decembrie) rămân neschimbate și se interpretează la
data lor, nu ca stare curentă a candidatului de mai sus.

## Current release-preparation checkpoint — v0.13.0 CLE integrated OFF (8 December 2026)

**Current source of truth:** stable release reference `v0.12.4` / `main` at `c62dafaa14fb514b3ef43d9aad397da3e9321bc6`; [Draft PR #26](https://github.com/IoanNatanael/nazera/pull/26), `feature/cle-host-adapter`, exact qualified head `bf76812181b5f6520b9c048dba3d76a63da2926e`, unmerged. [CI 48146310528](https://github.com/IoanNatanael/nazera/actions/runs/48146310528) passed all 5 jobs. The earlier failed run 48144431848 is retained; R2 corrected OFF-R01 volatile test state isolation, not product code. The comparison from `6c9c81c391f5b55925d522367bce857d8c38e546` contains only the OFF boundary test and its documentation.

| Decision / mode | Current disposition |
|---|---|
| Infrastructure Safety Gate | Restricted; existing scope and prohibitions conserved |
| B03 Security Release Gate OFF | PASS — Project Control |
| B04 | Limited acceptance for distribution of inactive integration |
| Epistemic Integrity Gate integral | NOT ACCEPTED |
| Product Learning | OFF; OBSERVE, SHADOW, ACTIVE NO-GO |
| Publication | HOLD pending Gitleaks, final candidate CI, approved merge and final main CI |

CP01–05 are preserved with their scoped functional evidence; B01 18/18 and B02 3/3 accepted independently as reported, EXT-03 exact DC path accepted, EXT-06 reconciled. Functional T20/ST-33 does not establish improved intelligence or integral adversarial qualification. EIG-06 records zero unjustified promotions in at least 27 documented cases, not the complete corpus. The 12 residual positions remain explicit. No qualification campaigns were repeated here; private raw evidence was not accessed.

Read [normative evidence manifest](docs/v0.13.0-evidence-manifest.md), [F3 residual register](docs/v0.13.0-residual-register.md), [release notes (draft)](docs/v0.13.0-release-notes.md), [publication proposal](docs/v0.13.0-publication-proposal.md). These are the current release-preparation records. B0 historical `v0.12.3` and B1 Infrastructure `v0.12.4` refs verified; B2 Learning OFF candidate pinned, final main identity and complete experimental environment remain to be recorded. No NEBS or live evaluation.

**Publication gate:** The separately authorized candidate identity is `VERSION = "0.13.0"` and `RELEASE = "Continuous Learning Engine — OFF Integration"`. The tag must match the verified executable identity; staged and intended-history Gitleaks and final candidate CI are required before publication. No merge, tag or release executed. Do not initialize a Learning envelope or activate experimental capabilities in product. Q2/Q3, Python Lab and other unqualified paths remain restricted.

---

Historical checkpoints below are retained as evidence at their original dates; their then-current release, branch, pending gate and next-step statements do not override the current disposition above. In particular, the prior v0.12.4 identity/tag blocker was subsequently resolved at `c62dafaa`; the v0.13.0 identity change was separately authorized for this candidate.

## Final Restricted integration checkpoint (7 December 2026)

**Verified in GitHub:** PR #22 candidate `8ed42fc7ca2e89412fd25c4b9b386909969cc0bb` is integrated into `main` by merge commit `e4e553d39c0799aa33bfd3ad9df7c45e9abc6f7f`. Its tree is `9831fb2975f0dc0d3877f5e2e59277094e6b74f6`, identical to the authorized candidate tree. PR CI run [47923994644](https://github.com/IoanNatanael/nazera/actions/runs/47923994644) and post-merge main CI run [47926846280](https://github.com/IoanNatanael/nazera/actions/runs/47926846280) each passed all 5 jobs. The four Shared Experience Contract 1.0 producer/document blobs remain unchanged from v0.12.3.

**Accepted/reported by Project Control:** Infrastructure Safety Gate - Restricted is accepted for the qualified scope, including RES-01 through RES-04.1 and the accepted synthetic Q1 evidence. Project Control also reports that main protection was independently checked and active; this session could not read the protection endpoint (HTTP 403). This acceptance does not qualify Q2 or Q3.

**Restricted scope:** Q2 native simulators, OpenFOAM, Docker/Q3 runtime, Python Lab, native POSIX execution, Codex/Claude CLI adapters, unqualified evaluators, epistemic promotion and Learning Engine remain disabled or unqualified. Historical grant and approval records remain preserved. No Q2/Q3 tests or tools were run for this reconciliation.

**Release status:** No `v0.12.4` tag or release has been published. Repository release rules require the tag to match `identity.py`; `main` still declares `VERSION = 0.12.3`. Updating that executable file is outside this documentation-only authorization, so release is blocked until a separately authorized version-identity change and its required checks are completed. Do not start v0.13.0.

---

## Q4 — Infrastructure Safety Gate Restricted (candidate-only checkpoint, 7 December 2026)

Candidate `8ed42fc7ca2e89412fd25c4b9b386909969cc0bb`, Draft PR #22; exact CI run [47908549684](https://github.com/IoanNatanael/nazera/actions/runs/47908549684) passed 5/5, including Gitleaks history. Project Control accepted RES-01–04.1, the synthetic external Q1-18 path and corrected negative TLS control for Restricted. This is not a merge or release; stable `main` remains v0.12.3 at its verified current SHA until PR integration.

See [Q4 final evidence reconciliation](docs/qualification-q4-final.md) for the Q0–Q4 matrix, architect/audit record limitations, Q1/R1/R2 and RES history, contract preservation, and integration route.

Integration dependency: PR #20 is a Draft to `main` at `5579b84eee04edb3e154505eb7e7255cd7772f45`; PR #22 is based on that branch. Integrate #20 first, then retarget #22 to `main` and rerun required checks on the updated base. PR #19 remains an earlier overlapping Draft; retain pending Project Control disposition. Branch-protection state was not readable in this checkpoint and must be verified before merge.

Restricted status: Python Lab, native simulator templates, OpenFOAM, native POSIX, Codex/Claude CLI, Docker/Q3 runtime and epistemic promotion remain disabled or unqualified. Shared Experience Contract 1.0 files are unchanged from v0.12.3. No Learning Engine integration is authorized by this checkpoint.

**Recommendation:** GO conditionally for Restricted integration on the pinned candidate after dependency/base/CI checks; NO-GO for release or activation of Q2/Q3/learning capabilities. This checkpoint is documentation-only.

# Starea proiectului — predare între agenți

## CLE-I0 / CLE-I1 — Continuous Learning Engine, OFF (8 December 2026)

Branch `feature/continuous-learning-engine` is based exactly on authorized `main` baseline `c62dafaa14fb514b3ef43d9aad397da3e9321bc6`; annotated stable tag `v0.12.4` resolves to the same commit. The original Core Iteration 3 archive is verified at 65,072 bytes / SHA-256 `d9487a27ed989e401c6bad6fdb39c05f2577efd1f37308616000ff86a9f4faa3`, with 19 inventory entries and SQLite schema 3. See [baseline manifest](docs/learning-core-baseline-manifest.json) and [continuity checkpoint](docs/learning-core-continuity.md).

The archive's historic result (82 passed + 1 skip) and the later independent report (83/83 on Windows and Linux) are recorded separately. This session re-executed the archived Core suite: 83/83 on a temporary profile with the pinned v0.12.3 producer, then 86/86 on the v0.12.4 branch including three OFF/contract boundary checks. Full product offline CI passed 458 tests (457 passed, 1 skipped) plus autonomous acceptance 8/8. Shared Experience Contract 1.0 file blobs match the v0.12.3 tag.

Core is packaged but not imported by any product runtime entrypoint; no host constructs the reader or Learning Engine. Product behavior remains OFF. No operational journal, profile, identity/version, security boundary or Learning Core implementation was modified. Draft PR only; no merge or release. GO for review of this OFF-only packaging candidate; Draft PR #25 and Quality gate run [47941043767](https://github.com/IoanNatanael/nazera/actions/runs/47941043767) passed 5/5, including Gitleaks history; NO-GO for host activation, ACTIVE product mode, learning retrieval, promotion, Learning Host Adapter, merge or release in this mandate.

## Corrective candidate — RES-04.1 (2026-12-07)

Separate corrective candidate based exactly on PR #20 head `5579b84eee04edb3e154505eb7e7255cd7772f45`; PR #20 and accepted RES-03 are unchanged. `secure_http.local_inventory()` validates raw chunk sizes, mandatory CRLF after each chunk, the zero chunk, complete trailer lines and final empty trailer line before JSON parsing. Chunked support remains for Ollama compatibility because `/api/tags` does not contractually require `Content-Length`. Inventory data is capped at 1 MiB and framing overhead at 64 KiB. Full offline CI: 371 tests (370 passed, 1 skipped), autonomous acceptance 8/8. See [VALIDATION.md](VALIDATION.md).

## Corrective candidate — RES-03 / RES-04 (2026-12-07)

Separate candidate based on `a61a53fc490cdb5548c59e3c5f2d2e09106166f4`; PR #19 is preserved. RES-03 pins Restricted policy in the common authority and refuses simulation before lease reservation, including operator/CLI paths, without rewriting historical records. RES-04 validates local inventory HTTP framing and received length before JSON parsing; incomplete, contradictory, unframed and oversized responses fail closed. Independent-process policy tests and real loopback HTTP tests are included. Full offline CI: 369 tests (368 passed, 1 skipped), autonomous checks 8/8. See [VALIDATION.md](VALIDATION.md). No simulator, Docker, provider, merge or release executed.

## Corrective candidate — RES-01 / RES-02 (2026-12-07)

Separate draft candidate based on `fad1e3b2921a3862a772b0aff32eadf2731fac6a`; PR #18 is preserved and unchanged. Restricted simulator policy is captured once at process startup and fails closed by default. `NAZERA_SESSION_POLICY=standard` selects a non-Restricted session only when present before process start; changing the environment or approval registry after startup cannot relax an active Restricted session. This is an application policy, not OS isolation. `capacity.inventory()` discards incomplete local inventory responses. Local offline validation: 363 tests run (362 passed, 1 skipped); autonomous checks 8/8. No Docker, simulator, provider, merge or release executed. See [VALIDATION.md](VALIDATION.md) for run details.

**Ultima actualizare: 5 decembrie 2026 — ramura de hardening; versiunea stabilă neschimbată.**

| Element | Stare |
|---|---|
| Repository | Public, IoanNatanael/nazera; fără licență permisivă selectată |
| Versiune stabilă | [v0.12.3 Experience Integrity & Observability](https://github.com/IoanNatanael/nazera/tree/v0.12.3), tag adnotat și publicat pe commitul de integrare `2defa68`. |
| Versiune următoare | v0.12.4 Infrastructure Hardening — audit separat înainte de v0.13.0 |
| Ramuri | `main` este ramura stabilă. `feature/experience-journal` a fost integrată prin PR. |
| PR de release | [#12](https://github.com/IoanNatanael/nazera/pull/12), integrat în `main` la `2defa68` |
| Ultimul commit v0.12.0 cu probe native | 719b12c9196defc9f3db36c04039a92eff3dddda |
| CI v0.12.3 | Toate cele cinci joburi au trecut după integrare la `2defa68`. [Rularea CI pe main](https://github.com/IoanNatanael/nazera/actions/runs/47077690675) |
| Protecție main | PR obligatoriu, `Quality gate` de la GitHub Actions și ramuri la zi, inclusiv pentru administratori. Zero aprobări obligatorii. Force push și ștergerea ramurii sunt blocate. |
| Securitate GitHub | Raportare privată, alerte și actualizări de securitate Dependabot, scanare de secrete și push protection active, confirmate prin API. |
| Suită de benchmarkuri | engineering-advanced-2.1; 12 teste publice de regresie, nu blind |
| Istoric confirmat ultima dată | 24/24 rezultate `engineering-advanced-2.0` în profilul NAZERA, verificate în SQLite în mod read-only. |

Verifică HEAD și starea PR înainte de a lucra; această pagină descrie un checkpoint, nu înlocuiește Git.

## Ce funcționează

- Profil persistent NAZERA și protecție DPAPI pe Windows; migrarea anterioară verificată.
- Orchestrare clasică, Python Lab Docker, furnizori externi și catalog local, cote și benchmarkuri versionate.
- Motor autonom serial, director local sau cloud autorizat, checkpoint SQLite, buget, dovezi, review și raport. Demo offline și recuperare validate la v0.11.0.
- v0.12.0: acțiune simulate și opt șabloane pentru șapte simulatoare native/Docker; toate au trecut într-o singură rulare pe candidatul v0.12.1, 30/30 metrici. RC a trecut și prin motorul autonom cu director scriptat.
- Memorie semantică locală existentă (EmbeddingGemma); nu este încă motor de învățare din experiență.

## Următoarea etapă recomandată

Prima iterație v0.13.0 adaptează formatul `ExperienceReader` la interfața din Core Iteration 3. Acceptarea cere compatibilitate testată cu validatorul consumatorului, cursor și efecte salvate atomic, procesare idempotentă pe revizii și dovezi cu proveniență și acces verificate. Criteriile sunt în [ROADMAP.md](ROADMAP.md).

Dovezile și limitele sunt în [VALIDATION.md](VALIDATION.md) și [KNOWN_ISSUES.md).

## Predare rapidă

Citește AGENTS.md, PROJECT_STATUS.md, ARCHITECTURE.md, ROADMAP.md, VALIDATION.md, apoi fișierele relevante și PR-ul activ. Identifică modificările locale înainte de editare. Nu restaura o versiune veche, nu porni automat campanii AI, nu inventa rezultate. Terminal implicit Windows: CMD, nu PowerShell. Director permanent: %USERPROFILE%\Desktop\NAZERA; profil %LOCALAPPDATA%\NAZERA. Cheile, bazele de date și artefactele brute nu se publică.



## Corrective implementation handoff — 2026-12-05

Code target `97103b5702f2203b635df2f0ce51d20e40705be1` — [CI PR 47448701713](https://github.com/IoanNatanael/nazera/actions/runs/47448701713); All five PR jobs verified PASS on this exact code SHA. The documentation-only descendant is not a new code target.

The prior code checkpoint `7239aaae0ba464f5cb0f057711d33bc35e410825` passed both push/PR CI (47447894090, 47447900047); 292 tests on both Windows configurations, 287 passed + 5 skipped on Ubuntu, autonomous selftest 8/8. Corrective commits after the original audit: 69dc0c2, 945aedb, cdf9771, ee3e502, 63d7eb4, a2ef60b, 1f827da, a85b496, c34df27, 7239aaa, b7874a8 and 97103b5. Intermediate CI failures were conservatively retained, including the old lab fixture expecting paths instead of bytes and the old over-limit log fixture expecting a truncated file instead of withholding. No force push.

See the [AUD-I-01–10 and ST-01–44 matrix](docs/infrastructure-compliance-v0.12.4.md) and [isolated CMD runbook](docs/hardening-local-qualification.md). NO-GO for merge, release, integral runtime qualification and Learning integration. Restricted re-audit only. Python Lab production, OpenFOAM, POSIX native, Codex/Claude CLI, opaque binary exports and lesson promotion remain blocked. Core Iteration 3 remains separate. No personal profile or actual inference accessed.

## CLE cumulative integration CP03 — Draft candidate

The cumulative candidate starts from Draft PR #25 at `bf6d369644ca9bf98db0dbe5349542a062b5ea77`. The two archives, combined OFF tests, exact Worker I engine and real authority ledger are covered in [the CP03 validation matrix](docs/cle-cp03-validation.md). The candidate is for Draft review in its OFF scope. EIR-01–03 remain open.

## CLE CP04 — synthetic qualification candidate

CP04 extends the CP03 checkpoint in Draft PR #26. The integrated temporary harness exercises the real admission and Learning Gate path. Product default remains OFF. See the [CP04 validation matrix](docs/cle-cp04-validation.md).

## CLE CP05 — functional qualification candidate

CP05 extends CP04 in Draft PR #26. The fixed consumer and the real authority are qualified on the temporary synthetic path. Product default is OFF. See the [CP05 matrix](docs/cle-cp05-validation.md).
