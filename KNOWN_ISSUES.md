## Current v0.13.0 residual disposition — OFF only (8 December 2026)

Project Control: B03 Security Release Gate OFF PASS, B04 limited acceptance for distributing inactive integration, EIG integral NOT ACCEPTED; OBSERVE/SHADOW/ACTIVE NO-GO. Candidate `bf76812181b5f6520b9c048dba3d76a63da2926e` is not merged/released. See the [complete F3-01–12 register](docs/v0.13.0-residual-register.md) and [normative evidence manifest](docs/v0.13.0-evidence-manifest.md). F3-12 is satisfied within OFF scope after R1/R2; F3-01–11 retain their documented PARTIAL, NQ, equivalence-unconfirmed or bounded-limitation dispositions. These are not 11 newly demonstrated defects. No complete EIG, SEC-002 or generalized activation claim.

Publication-specific blocker: executable identity remains v0.12.4; change requires separate authorization and fresh required checks. Gitleaks staged/history and branch-protection verification remain mandatory before public operations. B0/B1 tags preserved, B2 code candidate pinned but final release identity and complete benchmark/environment record not yet established. No automatic migration/adoption/replay of inconsistent Learning stores. Restricted, disabled Q2/Q3/Python Lab and other unqualified paths remain unchanged. No general distributed atomicity, hard latency bound, in-memory attestation or same-user OS sandbox.

The historical issues below are retained at their original checkpoint. Earlier statements that the v0.12.4 tag was pending are superseded by the verified v0.12.4 ref at `c62dafaa`; do not reinterpret old qualification limitations as closed by this documentary preparation.

---

## Current main status - Restricted integration (7 December 2026)

`main` contains the accepted Restricted candidate at merge commit `e4e553d39c0799aa33bfd3ad9df7c45e9abc6f7f` (candidate parent `8ed42fc7ca2e89412fd25c4b9b386909969cc0bb`). Project Control accepted the gate within its documented scope. Q2 native tools and Q3 Docker/network operation remain **not qualified and disabled**; Python Lab, native POSIX, Codex/Claude CLI, unqualified evaluators and epistemic promotion remain disabled. Synthetic checks do not establish native solver or live daemon behavior.

The earlier candidate-only caveats below are retained as evidence history. The integration does not erase their scope limits: same-user OS containment is not provided; synthetic Q1-18 is not a commercial-provider test; failed-handshake peer identity was not independently captured; and Q2/Q3 remain untested. The initial framing harness reason-code mismatch was a denial, not evidence that excessive framing was accepted.

No `v0.12.4` tag/release has been issued. `identity.py` on `main` still declares `0.12.3`, and repository release procedure requires matching the tag to that identity. Updating the executable identity is outside this documentation-only change.

---

## Candidate-only Restricted gate limitations (2026-12-07)

These items apply to candidate `8ed42fc7ca2e89412fd25c4b9b386909969cc0bb`; they do not mean the candidate is merged into stable `main`.

- Q2 native solver execution and Q3 live Docker/network isolation remain **not qualified** and must remain disabled. Provenance/inventory and offline evaluator fixtures do not establish native or daemon behavior.
- Synthetic Q1-18 used a controlled HTTPS observer, not a commercial provider. The corrected negative TLS control was accepted, but the failed-handshake peer identity was not independently captured and the trust chain behind the earlier invalid negative remains unknown.
- The initial independent framing harness recorded a refusal with `response_framing_denied` where it expected `response_framing_limit`. This was a rejection, not acceptance of excessive framing; the final suite tests fail-closed rejection and Project Control accepted RES-04.1.
- The process policy is not OS containment against hostile code running as the same user. Historical grants/approval records are preserved; the current Restricted policy must continue to be captured at process startup and checked at final boundaries.
- The effective protection configuration for `main` could not be queried (GitHub API 403); verify it through an authorized maintainer before merge.

# Limitări și probleme cunoscute

## CLE-I1 scope limits

Learning Core is included and testable, but product runtime integration remains OFF by non-activation. Synthetic tests do not establish host scheduling, persistent profile migration/backup, real evidence access, promotion safety or useful learning outcomes. The bounded reference validators cover only exact arithmetic and an ideal steady-state DC resistor; they do not establish general scientific validity. Do not enable a product reader, ACTIVE experiment, promotion or retrieval without a separately authorized host adapter and its qualification.

## Corrective candidate RES-04.1

The local Ollama inventory reader rejects chunk extensions and responses with more than 64 KiB of chunk framing overhead, even when otherwise valid. These are deliberate fail-closed compatibility limits; body size remains capped at 1 MiB. Ollama documents `/api/tags` JSON contents, not a required transfer framing, so chunked support remains enabled for servers that choose it.

## Corrective candidate RES-03 / RES-04

- The common authority blocks Restricted simulation leases before reservation and preserves prior grant/approval records. This remains an application-level control, not OS isolation against malicious same-user code. Native runtime qualification remains out of scope.
- Local inventory now rejects responses whose completeness cannot be proven from Content-Length or complete chunked framing. Such a failure omits the local inventory entry rather than using partial data; other transports are unchanged.

## Corrective candidate RES-01 / RES-02

- Restricted simulator policy is now enforced for the process lifetime, but it does not replace OS isolation or defend against malicious same-user code. Solver and Docker runtime qualification remain separate blockers.
- Incomplete local inventory responses are discarded. The local provider may therefore be absent from a capacity view after a transport interruption; no partial model list is accepted.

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


Corrective restrictions: anchors are local integrity expectations, not externally authenticated rollback protection. A crash between anchor and DB commit intentionally locks out authority pending explicit reconciliation. Coordinated rollback/loss of all state and anchors is not detected by local digest alone. Full backup/restore and migration of production or intermediate draft profiles are unqualified. Exact known-secret scan cannot certify arbitrary encodings or opaque compound data; solver scratch may contain raw tool output before publication. Native stdout is bounded in RAM and incomplete/unsafe logs withheld. Historical data is not retroactively cleaned. No claim of remote effect cancellation or exact cross-DB reconciliation. Stop marker and watchdog work outside HTTP, but launch/stop timing, target process cleanup and Docker staging/volume lifecycle require independent qualification. Same-user native code and noncooperating processes are not sandboxed. Classic legacy outputs without receipts are unavailable as trusted context/downloads. AUD-I-09/10 and ST-40 remain blocked before activation.


## Corrective implementation handoff — 2026-12-05

Code target `97103b5702f2203b635df2f0ce51d20e40705be1` — [CI PR 47448701713](https://github.com/IoanNatanael/nazera/actions/runs/47448701713); All five PR jobs verified PASS on this exact code SHA. The documentation-only descendant is not a new code target.

The prior code checkpoint `7239aaae0ba464f5cb0f057711d33bc35e410825` passed both push/PR CI (47447894090, 47447900047); 292 tests on both Windows configurations, 287 passed + 5 skipped on Ubuntu, autonomous selftest 8/8. Corrective commits after the original audit: 69dc0c2, 945aedb, cdf9771, ee3e502, 63d7eb4, a2ef60b, 1f827da, a85b496, c34df27, 7239aaa, b7874a8 and 97103b5. Intermediate CI failures were conservatively retained, including the old lab fixture expecting paths instead of bytes and the old over-limit log fixture expecting a truncated file instead of withholding. No force push.

See the [AUD-I-01–10 and ST-01–44 matrix](docs/infrastructure-compliance-v0.12.4.md) and [isolated CMD runbook](docs/hardening-local-qualification.md). NO-GO for merge, release, integral runtime qualification and Learning integration. Restricted re-audit only. Python Lab production, OpenFOAM, POSIX native, Codex/Claude CLI, opaque binary exports and lesson promotion remain blocked. Core Iteration 3 remains separate. No personal profile or actual inference accessed.

## CLE cumulative integration CP03 — Draft candidate

EIR-01–03 remain open for the real guarded Core admission, propagation and restart path. The current evidence does not establish a hard latency bound, cross-database atomicity or ST-33/T20 acceptance. See [CP03 validation](docs/cle-cp03-validation.md).

## CLE CP04 — synthetic qualification candidate

CP04 reauthorizes only an opted-in, intact temporary profile. Split-commit uncertainty requires reconciliation. The tests establish neither cross-database atomicity nor a hard latency bound. See [CP04 limitations](docs/cle-cp04-validation.md).

## CLE CP05 — functional qualification candidate

CP05 measures pinned source and module origins. It does not attest memory contents. The authority and Core stores have separate commit boundaries and keep uncertainty quarantined where needed. See [CP05 evidence and limits](docs/cle-cp05-validation.md).
