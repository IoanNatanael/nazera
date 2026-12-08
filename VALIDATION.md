## v0.13.0 — release identity pin correction (9 December 2026)

At candidate `ff56ce945faa27fbb101bb293a522ac42fb3e7c5`, [CI 48172720874](https://github.com/IoanNatanael/nazera/actions/runs/48172720874) failed all three offline jobs and Quality gate; Gitleaks history passed. The two affected suites rejected the authorized v0.13.0 `identity.py` because their historical v0.12.4 blob pin was applied to the current checkout. Each suite reported the same identity mismatch; this was a test-source qualification error, not evidence that the product had changed beyond the authorized identity lines.

The focused correction retains the historical identity blob `6eb5fefb24130243f93d1a164efe37088e374a52` for a selected v0.12.4 source and pins the current candidate identity to `e0293de7b9f44ac65fd6b5ebb2701997e57a60b6`. The release-reader suite also requires each loaded module to come from the selected source directory. Pins for the journal, evidence, Learning Core and autonomous demo remain unchanged; neither arbitrary versions nor calculated-at-runtime pins are accepted. Git confirms the historical blob at `c62dafaa14fb514b3ef43d9aad397da3e9321bc6:identity.py` and the candidate blob at the authorized v0.13.0 identity.

Local verification: affected suites **42/42 PASS**; full offline suite **690 run, 668 PASS, 22 existing SKIP**, followed by autonomous acceptance **8/8 PASS**. These are local results with a temporary synthetic profile, not a new experimental qualification.

---

## v0.13.0 — final OFF qualification reconciliation (8 December 2026)

Exact qualified head `bf76812181b5f6520b9c048dba3d76a63da2926e`, Draft PR #26. Read-only GitHub source/diff/job inspection and report reconciliation only; no suite rerun. [Normative manifest](docs/v0.13.0-evidence-manifest.md) preserves CP01–05, B01/B02, EXT-03/06, B03-F1/F2/F3 and F2-R1/R2 and the individual N01–N27 negative cases; [F3 residual register](docs/v0.13.0-residual-register.md) records all remaining obligations.

| Evidence | Disposition |
|---|---|
| CP05 local pin-qualified suite | 683 PASS + 4 SKIP / 687; HT01–18 included; standard CI omits 18 HT without explicit pins (historical report) |
| B01 / B02 | 18/18 + 3/3 independent accepted, not re-executed; post-finalize exact equivalence unconfirmed |
| EXT-03 / EXT-06 | DC end-to-end accepted in reported domain; seven checks are not seven independent confirmations |
| EIG-06 | 0 unjustified promotions / minimum 27 documented cases, no extrapolation; PARTIAL |
| EIG-09 / SEC2-T05 / LC-MUT-01–03 | PARTIAL / PARTIAL / NQ respectively; no new execution evidence |
| R1 CI [48144431848](https://github.com/IoanNatanael/nazera/actions/runs/48144431848) | Gitleaks PASS; all three offline jobs and Quality gate FAIL at `10401ddff16801944f49f816dc05cd1c06cfbf0b` |
| R2 local reported | OFF 9/9; 668 PASS + 22 SKIP / 690; autonomous 8/8; docs and diff check PASS |
| R2 CI [48146310528](https://github.com/IoanNatanael/nazera/actions/runs/48146310528) | 5/5 PASS verified via GitHub jobs at final candidate |

R2 isolates/restores prior `_STATUS` under lock and tests legitimate historical metadata using the real HTTP status path. OFF-R02 lists **20** negative synthetic AST cases in one test method; 19 in the initial R1 prose was a document-count error, not another qualification or additional negative candidate. OFF-R03 verifies real classic/autonomous demos with Restricted, no Learning store/envelope and preserved common authority. See [R1/R2 source report](docs/b03-f2-r1-off-qualification.md).

B03 Security Release Gate OFF PASS; B04 limited to inactive distribution by Project Control. EIG integral NOT ACCEPTED; OBSERVE/SHADOW/ACTIVE NO-GO. OFF/Restricted safety must remain unchanged. The four Contract 1.0 blobs match the continuity manifest; store source declares SQLite schema 3. B0/B1 Git identities verified, B2 candidate preserved; no raw private baseline/benchmark result or full environment verified. Final publication requires current identity, reviewed exact descendant, local Gitleaks pre-publication and required CI as detailed in [publication proposal](docs/v0.13.0-publication-proposal.md). The older checkpoints below are historical, not current gate dispositions.

---

## CLE-I0 / CLE-I1 — Core Iteration 3 packaged OFF (8 December 2026)

- Authorized base verified: `main` and annotated `v0.12.4` both resolve to `c62dafaa14fb514b3ef43d9aad397da3e9321bc6`; `identity.py` declares 0.12.4 Restricted. The four Shared Experience Contract 1.0 files have unchanged Git blob IDs relative to tag v0.12.3.
- Original Core archive verified: 65,072 bytes, SHA-256 `d9487a27ed989e401c6bad6fdb39c05f2577efd1f37308616000ff86a9f4faa3`, 19 files, declared SQLite schema 3. Complete per-file identities are in [the baseline manifest](docs/learning-core-baseline-manifest.json).
- Historical archive `test-results.txt`: 82 passed + 1 skipped. Later independent `audit-report.txt`: 83/83 on Windows and Linux. These are separate recorded results.
- Current-session I0 re-execution of the original archive tests with the pinned full v0.12.3 producer and temporary synthetic storage: 83 passed, 0 skipped, 0 failed. Network and external process creation were denied by the runner.
- I1 re-execution on this v0.12.4 branch: archived Core plus OFF boundary regressions, 86 passed, 0 skipped, 0 failed. Release-reader test pins were mechanically advanced to exact v0.12.4 source, including the Restricted autonomous engine and storage fixture; Core implementation remained unchanged.
- Full v0.12.4 offline CI: 458 tests run (457 passed, 1 skipped), autonomous acceptance 8/8. No provider, external inference, simulator, Docker, Python Lab or persistent user profile was used. Synthetic Core unit tests exercise the Core's explicit gated mode logic; no product ACTIVE capability is wired or enabled.
- Product runtime entrypoints have no Learning Core imports. `LearningEngine` defaults to OFF. The operational ExperienceReader, journal and Shared Experience Contract are not modified or connected to active processing.
- Gitleaks on the staged index: no findings. Gitleaks history scan: 107 commits, no findings. Final docs-only validation: passed. GitHub PR #25 Quality gate run [47941043767](https://github.com/IoanNatanael/nazera/actions/runs/47941043767): 5/5 PASS across Ubuntu 24.04/Python 3.12, Windows 2025/Python 3.12 and 3.14, Gitleaks history and Quality gate. No merge or release.

## Final Restricted integration and validation reconciliation (7 December 2026)

- Candidate `8ed42fc7ca2e89412fd25c4b9b386909969cc0bb` is the second parent of merge commit `e4e553d39c0799aa33bfd3ad9df7c45e9abc6f7f`; resulting tree `9831fb2975f0dc0d3877f5e2e59277094e6b74f6` matches the candidate tree.
- Fresh PR CI [47923994644](https://github.com/IoanNatanael/nazera/actions/runs/47923994644): 5/5 PASS. Post-merge `main` CI [47926846280](https://github.com/IoanNatanael/nazera/actions/runs/47926846280): 5/5 PASS, including Gitleaks history, offline Ubuntu 24.04/Python 3.12, Windows 2025/Python 3.12 and 3.14, and Quality gate.
- Project Control formally accepted Infrastructure Safety Gate - Restricted for the qualified scope. This is an administrative acceptance, not a new practical test campaign. Q0/Q1 evidence and Q4 limitations remain as recorded below and in [the Q4 dossier](docs/qualification-q4-final.md).
- Shared Experience Contract 1.0 is preserved; no Learning Engine was integrated. Q2/Q3 remain NOT TESTED/BLOCKED and disabled. No simulators, Docker, inference or personal profile were used in this reconciliation.
- The documentation-only PR must pass its own local Gitleaks staged/index and intended-history scans plus GitHub CI before merge. No practical tests are repeated here.
- No v0.12.4 tag/release has been published: `identity.py` still declares `0.12.3`, while repository release rules require tag/version identity agreement. Updating that executable file is outside this documentation-only authorization.

---

## Q4 final evidence reconciliation — candidate 8ed42fc (2026-12-07)

Classification: GitHub identity, PR dependency and CI run were verified read-only; the current Project Control acceptance of RES-01–04.1, external synthetic Q1-18 and corrected TLS negative is reported from the active mandate. No practical campaigns were rerun.

- Exact candidate: `8ed42fc7ca2e89412fd25c4b9b386909969cc0bb`, Draft PR #22. Exact workflow run [47908549684](https://github.com/IoanNatanael/nazera/actions/runs/47908549684) succeeded 5/5 (Windows Python 3.12/3.14, Ubuntu Python 3.12, Gitleaks history, Quality gate).
- PR #15 evidence reconciled: comments [7492849670](https://github.com/IoanNatanael/nazera/pull/15#issuecomment-7492849670), [7494901373](https://github.com/IoanNatanael/nazera/pull/15#issuecomment-7494901373), [7495668155](https://github.com/IoanNatanael/nazera/pull/15#issuecomment-7495668155), [7496254926](https://github.com/IoanNatanael/nazera/pull/15#issuecomment-7496254926); earlier SHA-bound R2 and RES reports are retained in the Q4 dossier.
- Four Shared Experience Contract 1.0 producer/document blobs (`experience_journal.py`, `experience_errors.py`, `evidence_integrity.py`, `docs/experience-evidence.md`) have the same Git blob SHA at v0.12.3 and the final candidate.
- Q0 synthetic Windows Sandbox: PASS within the recorded scope. Q1 process/receipt controls: accepted scoped synthetic evidence, including Q1-18 external synthetic and corrected TLS negative per Project Control. Q2 native binaries: not executed. Q3 operational Docker/network isolation: blocked/not tested; historic offline evaluator results do not qualify a live daemon.
- Final Restricted disposition is conditional GO for integration with unqualified capabilities disabled; NO-GO for release/activation. See [Q4 matrix](docs/qualification-q4-final.md).
- No local index/history scan was possible in the remote-only checkpoint. Candidate PR CI's Gitleaks history job passed; the new docs-only branch requires its own CI/Gitleaks run before merge.

# Registru de validare

## RES-04.1 accounting correction (2026-12-07)

Separated chunk payload accounting from the 64 KiB framing-overhead counter. Real loopback controls accept valid chunked JSON bodies of 128 KiB and exactly 1 MiB, reject a 1 MiB + 1 byte body while framing stays small, and independently reject a 14 KiB body whose chunk delimiters exceed 64 KiB. Existing strict-CRLF, zero-terminator and trailer regressions remain passing. Full offline CI: 372 tests (371 passed, 1 skipped), autonomous acceptance 8/8. Local Gitleaks history scan passed with no leaks.

## Corrective candidate — RES-04.1 (2026-12-07)

Based exactly on PR #20 candidate `5579b84eee04edb3e154505eb7e7255cd7772f45`; RES-03 is unchanged. The Ollama `/api/tags` documentation promises a single JSON object but does not specify `Content-Length`; its official Go client reads a response body as a stream. Content-Length-only handling would impose an undocumented compatibility restriction. Chunked support is retained with a narrowly scoped raw framing reader that verifies each hexadecimal size line, exact CRLF chunk separator, zero terminator, syntactically valid complete trailer lines and mandatory final empty line before passing decoded bytes to JSON. Chunk extensions are rejected (fail-closed); valid trailers are accepted. Body limit remains 1 MiB; framing overhead is capped at 64 KiB. These limits can reject unusually fragmented but otherwise valid responses.

Real loopback regressions cover missing final trailer CRLF, interrupted trailer, bad chunk separator, absent zero terminator, valid complete chunked response and the 1 MiB boundary. Full offline CI passed: 371 tests (370 passed, 1 skipped), autonomous acceptance 8/8.

## Corrective candidate — RES-03 / RES-04 (2026-12-07)

Base: `a61a53fc490cdb5548c59e3c5f2d2e09106166f4`; separate branch `corrective/restricted-policy-res-03`; PR #19 preserved. `py -3 -B -X utf8 ci_check.py` passed offline with temporary storage and `NAZERA_SESSION_POLICY=standard`: **369 tests run (368 passed, 1 skipped)**; autonomous acceptance **8/8**. The unittest suite took **77.165 seconds**. Targeted process policy tests: **7/7**; loopback HTTP completeness: **5/5**; previous Q1 transport and regression tests: **10/10** and residual safety: **15/15**.

The new process-level probe uses the real policy in separate Restricted-default, unknown-policy, Standard-fixture and Restricted-consumer processes. It creates a synthetic pre-existing grant and exact valid synthetic executable approval, changes the policy environment and adds the approval only after Restricted authority initialization, and verifies the persisted historical grant capability field is unchanged. Restricted reconstruction omits `simulate`; request creation, operator session/CLI, operator leaf, autonomous admission, tool dispatch, engineering execution and the native runner all refuse simulation without adding execution rows. Spies confirm neither `subprocess.Popen` nor `managed_process.start_windows` is called. A positive Restricted `calculate` and Standard synthetic controls pass.

RES-04 adds five TCP loopback tests that send raw HTTP response framing to the real `local_inventory()` HTTP client while asserting it still requests the fixed endpoint and uses an empty proxy configuration. Complete Content-Length and chunked responses pass, including the exact 1 MiB boundary. A valid JSON body with a larger declared Content-Length is rejected and `capacity.inventory()` drops it. Premature close, missing or malformed framing, duplicate/contradictory headers, incomplete chunks, and both Content-Length and chunked bodies above 1 MiB fail closed. Existing redirect, proxy-exclusion and `IncompleteRead` handling tests remain passing. No simulator, Docker, provider, inference or personal profile was used.

`git diff --check` and documentation links passed after the documentation update. GitHub Actions PR run `47893526531` passed all five jobs: Windows Python 3.12, Windows Python 3.14, Ubuntu Python 3.12, Gitleaks history, and Quality gate. Local Gitleaks 8.30.1 passed on the staged index and candidate commit range. Application policy is not OS isolation.

## Corrective candidate — RES-01 / RES-02 (2026-12-07)

Base: `fad1e3b2921a3862a772b0aff32eadf2731fac6a`; separate branch `corrective/restricted-policy-res-01-res-02`; no changes to PR #18. Offline `python -B -X utf8 ci_check.py` used the runner's temporary RSA_DATA profile, blank Gemini credential, and explicit `NAZERA_SESSION_POLICY=standard` for existing positive compatibility tests. Result: **363 tests run (362 passed, 1 skipped)**; autonomous offline acceptance **8/8**. The unittest runner reported 80.817 seconds; the complete command including autonomous checks took **84.113 seconds**.

Targeted tests: `test_restricted_policy.py` **6/6** (1.575 seconds) and `test_capacity.py` **13/13** (0.937 seconds). RES-01 checks all seven native templates plus the separate OpenFOAM template without launching them, ten canonical native command variants denied before process launch, startup policy snapshot and fail-closed unknown values, approval-registry mutation during Restricted, API/missions/existing-grant bypass attempts, and a positive non-simulator calculation. RES-02 checks `IncompleteRead` partial-body discard and a complete local inventory positive control. No Docker, simulator, provider, or inference was run.

Shared Experience Contract 1.0 files (`experience_journal.py`, `evidence_integrity.py`, `docs/experience-evidence.md`) are unchanged from the base. This is local validation only; GitHub CI and Gitleaks history scan are pending until publication. Application policy does not prove OS isolation.

Registrul precizează sursa fiecărei dovezi, fie verificare locală directă, rezultat raportat de maintainer sau rulare GitHub Actions verificată.

## v0.12.3 — Experience Integrity & Observability

PR #12 a trecut `Quality gate` pe candidatul final `d0536de` și a fost integrat la `2defa6805b9d2243957f5792107cf2bccf383d24`. Toate cele cinci joburi de pe main au trecut. Tagul adnotat `v0.12.3` indică același commit local și pe GitHub. [CI PR](https://github.com/IoanNatanael/nazera/actions/runs/47076489771) · [CI main](https://github.com/IoanNatanael/nazera/actions/runs/47077690675)

### Audit Claude și verificări Worker 1

| Constatare | Verificare și rezultat |
|---|---|
| P1 — pierderea cauzei | Cele două scripturi Claude pentru taxonomia erorilor au confirmat pe `b6a8c89` pierderea diferenței între HTTP 429, HTTP 500 și timeout. Limita locală și corpul HTTP ne-JSON erau tratate ca decizii invalide. Testele cu mock-uri verifică separat aceste cazuri, formatarea efectiv invalidă și încălcarea contractului. |
| P3 — context incomplet | Inspectarea schemei și a evenimentelor vechi a confirmat absența snapshotului pentru director și a referințelor la rezultatul acțiunii. Testele verifică proiecția stabilă după actualizarea checkpointului, rollback atomic, rezultat necunoscut după întrerupere și omiterea textului sensibil. |
| P6 — persistență | Profiluri create de codul publicat v0.12.1 și v0.12.2, cu câte cinci baze SQLite. Verificarea de integritate a trecut la 5/5 în fiecare profil. Inițializarea a păstrat 23, respectiv 22 de evenimente istorice identice. Copiile SQLite restaurate au păstrat identitatea, proiecția și recuperarea. |

Verificările au folosit profiluri temporare și date sintetice, iar cazurile furnizorilor au folosit mock-uri.

### Candidat integrat

- Windows Python 3.13 și Ubuntu WSL Python 3.14 au rulat câte 224 de teste. Pe Windows au trecut 223, cu 1 omis, iar pe Ubuntu au trecut 220, cu 4 omise. Selftestul autonom a trecut 8/8 pe ambele.
- Proba Claude P2 a încheiat misiunea cu `inconclusive` și fără review. Graful a identificat ambii producători. Testul integrat verifică faptul că ruta din aceeași familie este exclusă înainte de apel și că metadatele review-ului eligibil se recitesc din SQLite. [Contractul dovezilor](docs/experience-evidence.md)
- Prima rulare Windows a întâlnit `WinError 10053` în testul HTTP local pentru un POST fără autorizare. Suita completă a trecut la reluare.

### Verificare pentru acceptarea release-ului

- Testul de revizie pornește de la cursorul salvat după revizia 1, citește reviziile 2 și 3 în ordine după redeschidere și verifică istoricul prin căutare după revizie. O reîncercare identică păstrează aceeași secvență, iar o revizie conflictuală sau neconsecutivă este respinsă. Cazul testat păstrează rezultatul `unknown`.
- Compararea cu validatorul din arhiva Worker GPT I, Core Iteration 2, a confirmat diferența de format dintre dicționarul producătorului și obiectul `Page` al consumatorului. Adaptorul de normalizare și furnizarea ansamblului de dovezi referite rămân pentru integrarea v0.13.0.
- Suita completă a rulat 225 de teste pe fiecare platformă. Windows Python 3.13 a avut 224 trecute și 1 omis, iar Ubuntu WSL Python 3.14 a avut 221 trecute și 4 omise. Selftestul autonom a trecut 8/8 pe ambele.

## v0.12.2 — Learning Readiness

### Acceptare finală

PR-ul #8 a fost integrat la `0124eb7b070873e9a819784764b9fa02dfc0f70d`. Tagul adnotat `v0.12.2`, verificat local și pe GitHub, indică acest commit. Versiunea din `identity.py` este `0.12.2`. [PR #8](https://github.com/IoanNatanael/nazera/pull/8) · [Tag v0.12.2](https://github.com/IoanNatanael/nazera/tree/v0.12.2)

Cele cinci joburi de mai jos au trecut după integrare. [GitHub Actions pe main la 0124eb7](https://github.com/IoanNatanael/nazera/actions/runs/47006284325)

- Ubuntu 24.04 cu Python 3.12
- Windows Server 2025 cu Python 3.12
- Windows Server 2025 cu Python 3.14
- Gitleaks pe istoricul Git
- `Quality gate`, obligatoriu pe `main`

### Verificări locale înainte de integrare

Verificări locale directe pe ramura `feature/learning-readiness`, sincronizată cu `main` la `132c1f2`. Toate datele de test au fost sintetice, pe profiluri temporare.

| Probă | Rezultat |
|---|---|
| `ci_check.py`, Windows Python 3.13 | 199 trecute, 1 skip din cauza privilegiului pentru symlink de fișier. Testul Windows cu junction a trecut. Selftest autonom 8/8. |
| `ci_check.py`, Ubuntu WSL Python 3.14 | 196 trecute, 4 skip-uri Windows-only. Selftest autonom 8/8. |
| Recuperare între două procese, fără inferență | PASS. Al doilea proces a corelat rezultatul necunoscut cu evenimentul de pornire. Reluarea a cerut confirmare, a păstrat bugetul și a respins același fingerprint. |
| `engineering_selftest.py --execute --agent`, Windows | 8/8 șabloane, 30/30 verificări numerice. Proba RC a trecut 5/5 verificări prin motorul autonom cu director scriptat. |
| `python_lab.diagnostic()`, Docker Desktop | PASS NumPy/SciPy, cu `NAZERA_LAB_IMAGE_ID` setat la ID-ul aprobat. Rezultatul a raportat același ID. Tagul local a indicat imaginea verificată înainte și după probă. |
| HTTP și JavaScript | Descărcarea a returnat fișierul cu nume UTF-8, MIME binar, sandbox CSP și `nosniff`. Verificarea sintaxei JavaScript a trecut. |

Auditul a confirmat comparația existentă a cotelor, limita de 16.000 de caractere, comparația dintre cele două meshuri și limita de deformație de 0,5%. În fluxurile UI examinate, rezultatele sunt afișate prin text sau atribute DOM, iar tokenul protejează mutațiile. Modificările HTTP tratează numele și conținutul descărcărilor. Testele au folosit zero apeluri de inferență.

Prima rulare GitHub Actions pe Windows a identificat aliasurile DOS 8.3 în calea temporară a runnerului. Corecția extinde aliasul la forma lungă înainte de a compara calea cu cea a handle-ului deschis. Protecțiile pentru symlinkuri și reparse points se verifică în aceeași suită.

## v0.12.0 — validare de release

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

## v0.12.1 — validare de release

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

Aceste rezultate acoperă echivalența versiunilor și funcționalitatea probelor. Reproducerea binară, validarea fizică și pilotul AI live rămân verificări viitoare. Candidatul Docker a rămas în tagul dedicat.

### Verificare UI și persistență — 3 decembrie 2026

Maintainerul a raportat pornirea aplicației v0.12.1 după actualizarea la commitul documentar dc6b142. Captura UI arată serverul local, qwen3:4b disponibil și navigația. Catalogul afișează toate cele 8 șabloane detectate (detecția UI nu echivalează cu execuția). Lista Intelligence Lab păstrează 24/24 înregistrări istorice ale suitei engineering-advanced-2.0, inclusiv încercări nereușite; furnizorii configurați anterior sunt vizibili conform confirmării maintainerului. Nu s-au verificat cheile prin apeluri API și nu s-a comparat integral baza de date cu un backup. [CI PR](https://github.com/IoanNatanael/nazera/actions/runs/46999268449) și [CI push](https://github.com/IoanNatanael/nazera/actions/runs/46999258463) pe dc6b142: success, verificat în GitHub.

### Regresie separată PR #4 — 3 decembrie 2026

Maintainerul a raportat 182/182 teste Python în 14.412 s și Node syntax PASS, într-un worktree detached la `ca0ef819253b36bcc049981fafde50badb94ee8d`, cu profil temporar. Traceback-ul Artefact indisponibil este compatibil cu testul HTTP care cere intenționat ../secret.txt și verifică HTTP 400; suita a terminat OK. CI descendent pe e301d46: [PR](https://github.com/IoanNatanael/nazera/actions/runs/47000942661), [push](https://github.com/IoanNatanael/nazera/actions/runs/47000935504), success; Gitleaks history, toate joburile offline și Quality gate verificate success. Workflow-ul nu există pe HEAD #4, iar scanarea istoriei descendentului nu este o rulare CI separată pe #4. Probele native și UI sunt documentate pe candidatul descendent, nu rerulate în worktree.

### Integrare finală — 3 decembrie 2026

PR #4 a fost integrat la `b4744b7f0cf36711f0c6e73d91f0a5028652b05c`. PR #5 a trecut toate cele cinci joburi înainte de integrare și a intrat în main la `dd4fafe09a29004cac9b8ec1f92aa9fac53ae22a`. Am confirmat prin API cele cinci joburi trecute pe commitul de release. [CI PR #5](https://github.com/IoanNatanael/nazera/actions/runs/47001377837), [CI post-merge](https://github.com/IoanNatanael/nazera/actions/runs/47001976744).

### Acceptare administrativă și verificări directe — 3 decembrie 2026

| Verificare | Rezultat |
|---|---|
| Taguri Git | `v0.12.0` → `b4744b7` și `v0.12.1` → `dd4fafe`. Obiectele adnotate și commiturile țintă coincid local și pe GitHub. |
| Protecție main | REST a confirmat PR obligatoriu, `Quality gate` de la GitHub Actions (app 15368), ramuri la zi și aplicarea regulii administratorilor. Zero aprobări obligatorii, fără Code Owner, bypass configurat, force push sau ștergere. |
| Securitate GitHub | REST a confirmat raportare privată, alerte și actualizări de securitate Dependabot, scanare de secrete și push protection pentru secrete. |
| PR #6 | Integrat sub protecția main la `995f06f`. Toate cele cinci joburi, inclusiv Gitleaks și `Quality gate`, au trecut înainte și după integrare. |
| Profil permanent | Verificare SQLite în mod read-only. `quick_check` a trecut, iar suita istorică `engineering-advanced-2.0` conține 24/24 înregistrări. |
| Laborator de producție | ID-urile imaginii de producție și ale candidatului coincid cu cele consemnate. Diagnosticul științific NumPy/SciPy a trecut pe `nazera-lab:0.5`, cu ambii pași la cod de ieșire 0. |

[CI PR #6](https://github.com/IoanNatanael/nazera/actions/runs/47002290916), [CI main după PR #6](https://github.com/IoanNatanael/nazera/actions/runs/47003327604).

## v0.12.4 — restricted audit candidate, not qualified for release

[Draft PR #14](https://github.com/IoanNatanael/nazera/pull/14). Code checkpoint `6ce9db00b39593196a54a5dc92abb036aa6e1569` passed [CI run 47437930194](https://github.com/IoanNatanael/nazera/actions/runs/47437930194) on all five jobs. Subsequent code checkpoint `49725ce3631786c5079c3ee395758d7e0c72a260` is the proposed audit target; its CI must be checked separately. No merge, tag, release, rebrand, persistent profile access or Learning integration. See the [implementation checkpoints](docs/infrastructure-hardening-v0.12.4.md), [compliance matrix](docs/infrastructure-compliance-v0.12.4.md) and [isolated local qualification runbook](docs/hardening-local-qualification.md). Independent audit and target-runtime verification are required. The Python Lab production path, OpenFOAM, POSIX native solver launches, Codex/Claude CLI and opaque binary downloads remain blocked. 

### Evidence classification

| Checkpoint | GitHub Actions | Evidence |
|---|---|---|
| e06eb925 | [47429769500](https://github.com/IoanNatanael/nazera/actions/runs/47429769500) | Accepted prior checkpoint, green |
| e3e3acd | [47435587888](https://github.com/IoanNatanael/nazera/actions/runs/47435587888) | 5/5, quota linkage and replay tests |
| 234b46f | [47435835841](https://github.com/IoanNatanael/nazera/actions/runs/47435835841) | 5/5, transport guard with synthetic socket |
| 6fccc46 | [47436365932](https://github.com/IoanNatanael/nazera/actions/runs/47436365932) | 5/5, export guard |
| 74ce169 | [47436631497](https://github.com/IoanNatanael/nazera/actions/runs/47436631497) | 5/5, artifact snapshot |
| 83a6caf | [47437246475](https://github.com/IoanNatanael/nazera/actions/runs/47437246475) | FAIL Windows 3.14 overload probe (TCP close race), superseded |
| eb7f03a | [47437680142](https://github.com/IoanNatanael/nazera/actions/runs/47437680142) | 5/5 after fix; positive text-download control |
| 6ce9db0 | [47437930194](https://github.com/IoanNatanael/nazera/actions/runs/47437930194) | 5/5, actual Gemini adapter with simulated timeout, disabled candidate lab |

Windows CI Job Object fixture exercises real Windows processes, not the installed engineering solvers. Network failures are synthetic; no provider charged. Docker selftest has not been executed. No independent audit, target machine, or persistent profile checks performed.


The corrective regressions include real cooperating-profile subprocess exclusion, actual loopback overload/stop, POSIX symlinks/Windows junctions, provider process-exit fault injection, exact snapshot receipts and synthetic native stdout/artifact positive and negative controls. These are not real solver or Docker isolation tests. No complete mutation or 100-repeat campaign was executed by Worker GPT II.


## Corrective implementation handoff — 2026-12-05

Code target `97103b5702f2203b635df2f0ce51d20e40705be1` — [CI PR 47448701713](https://github.com/IoanNatanael/nazera/actions/runs/47448701713); All five PR jobs verified PASS on this exact code SHA. The documentation-only descendant is not a new code target.

The prior code checkpoint `7239aaae0ba464f5cb0f057711d33bc35e410825` passed both push/PR CI (47447894090, 47447900047); 292 tests on both Windows configurations, 287 passed + 5 skipped on Ubuntu, autonomous selftest 8/8. Corrective commits after the original audit: 69dc0c2, 945aedb, cdf9771, ee3e502, 63d7eb4, a2ef60b, 1f827da, a85b496, c34df27, 7239aaa, b7874a8 and 97103b5. Intermediate CI failures were conservatively retained, including the old lab fixture expecting paths instead of bytes and the old over-limit log fixture expecting a truncated file instead of withholding. No force push.

See the [AUD-I-01–10 and ST-01–44 matrix](docs/infrastructure-compliance-v0.12.4.md) and [isolated CMD runbook](docs/hardening-local-qualification.md). NO-GO for merge, release, integral runtime qualification and Learning integration. Restricted re-audit only. Python Lab production, OpenFOAM, POSIX native, Codex/Claude CLI, opaque binary exports and lesson promotion remain blocked. Core Iteration 3 remains separate. No personal profile or actual inference accessed.

## CLE cumulative integration CP03 — Draft candidate

The [CP03 validation matrix](docs/cle-cp03-validation.md) records input hashes, test counts, local corrections, observed common-ledger integrity and the remaining AdmissionPort, EIR and Host contract evidence.

## CLE CP04 — synthetic qualification candidate

The [CP04 matrix](docs/cle-cp04-validation.md) records authorized artifact hashes, integrated and component evidence, and the remaining operational qualifications.

## CLE CP05 — functional qualification candidate

The [CP05 matrix](docs/cle-cp05-validation.md) records artifact identity, ET01–15, HT01–18, T20, the available ST-33 controls and the remaining independent qualifications.
