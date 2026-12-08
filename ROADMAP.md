# Roadmap NAZERA

Acesta este planul de dezvoltare, nu o promisiune de funcționalități deja existente. Starea curentă și dovezile se află în [PROJECT_STATUS.md](PROJECT_STATUS.md) și [VALIDATION.md](VALIDATION.md).

## Current v0.13.0 disposition — 8 December 2026

Project Control accepts B03 OFF and B04 only for distribution of inactive CLE integration at `bf76812181b5f6520b9c048dba3d76a63da2926e` (Draft PR #26, CI 48146310528 5/5). This does not accept the integral EIG or authorize OBSERVE/SHADOW/ACTIVE. Publication still needs separately authorized identity change from 0.12.4 and the [publication gates](docs/v0.13.0-publication-proposal.md). Preserve [residuals F3-01–12](docs/v0.13.0-residual-register.md) and [normative evidence](docs/v0.13.0-evidence-manifest.md); no duplicate qualifications, CP06 or Iteration 4 justified by this decision. B0/B1 reference tags verified; B2 candidate pinned, final baseline release reference/environment pending. No new roadmap implementation authorized.

Next conditional stages: v0.13.1 resource management/procedural or metacognitive adaptation only under new mandate and applicable safety gates; v0.13.2 Learning Performance/NEBS evaluation (not executed; control B2 and experimental modes on same qualified runtime); v0.13.3 bounded autonomous study only after its own prerequisites. Earlier v0.13.0 design proposals below are historical plans, not proof of implementation or permission to activate. In particular, the qualified synthetic exact-use path is one exact candidate/one lesson, not general 3–5 lesson retrieval or adaptive routing.

| Versiune | Etapă | Stare la 8 decembrie 2026 |
|---|---|---|
| v0.10.0 | Engineering Tool Ecosystem | Integrată; catalog, Python Lab, memorie semantică, date și specialiști |
| v0.10.1 | Identity & Foundation | Integrată; NAZERA/NAZENT și profil persistent |
| v0.10.2 | Benchmark Reliability | Integrată; Engineering Advanced 2.1, separarea livrării de scor |
| v0.11.0 | Autonomous Agent Engine | Integrată; buclă și recuperare validate offline |
| v0.12.0 | Engineering Execution Engine | Integrată prin PR #4, b4744b7; 182/182 teste pe HEAD #4, 8/8 probe native pe candidatul descendent |
| v0.12.1 | Public Repository & Quality Infrastructure | Integrată prin PR #5 la `dd4fafe`, tag verificat, CI verde pe release, protecția main și setările de securitate active |
| v0.12.2 | Learning Readiness | Acceptată, integrată prin [PR #8](https://github.com/IoanNatanael/nazera/pull/8) și publicată ca tag adnotat la `0124eb7`. CI după integrare a trecut pe toate cele trei configurații, cu Gitleaks și `Quality gate`. |
| v0.12.3 | Experience Integrity & Observability | Acceptată prin [PR #12](https://github.com/IoanNatanael/nazera/pull/12) și publicată la `2defa68`. CI pe main a trecut. |
| v0.12.4 | Infrastructure Safety Gate — Restricted | Integrată; tag verificat la `c62dafaa` (B1). |
| v0.13.0 | Continuous Learning Engine | Candidat OFF calificat, B04 limitat, EIG integral neacceptat; publicare în așteptare. |
| v0.13.1 | Resource management / procedural adaptation | Planificată, condiționată. |
| v0.13.2 | Learning Performance / NEBS | Planificată, nicio campanie integrală executată. |
| v0.13.3 | Bounded autonomous study | Planificată, condiționată. |
| v0.14.0 | Advanced Research Engine | Planificată |
| v0.15.0 | Independent Scientific Validation | Planificată |
| v1.0.0 | NAZENT | Țintă; agent inginer autonom validat în misiuni delimitate |

## v0.13.0 — Continuous Learning Engine (propunere istorică de implementare)

Fundație existentă: jurnal tranzacțional, rezultate de acțiuni, artefacte cu SHA-256, memorie semantică locală și profile de competență. Nu există încă învățare automată din misiuni.

1. Experiențe: extragere idempotentă a episoadelor din jurnalul misiunii; referințe la acțiuni, rezultate, context și versiuni.
2. Lecții: problemă, cauză, soluție, condiții de aplicare, dovezi, proveniență și încredere; stări candidate/validated/obsolete. Nicio promovare doar pentru că un model a afirmat ceva.
3. Statistici de rutare: succes, livrare, latență, cost/cotă și rol, per endpoint și versiune; fără amestec între eșecuri API și competență.
4. Recuperare semantică: textul brut este sursa canonică, embeddingul este index regenerabil; păstrează identitatea modelului de embedding, scopul și versiunea. Injectează maximum 3–5 lecții relevante validate ca date neîncrezute, nu instrucțiuni privilegiate.
5. Proceduri reutilizabile: numai acțiuni și permisiuni existente; validare înainte de reutilizare, fără comenzi arbitrare, autoextinderea accesului sau modificarea ponderilor LLM.
6. UI și audit: vizualizare, aprobare, revocare, învechire, surse și export local.

Criterii propuse de acceptare: teste offline, migrare nedistructivă, extracție idempotentă, excluderea lecțiilor neverificate/obsolete, recuperare după restart, rezistență la instrucțiuni ostile din memorie, comparații pe misiuni reproductibile cu memorie off/on. Măsurăm succesul, numărul de pași, tokenii și apelurile; nu pretindem îmbunătățire fără măsurători. Pilot live autorizat separat.

## v0.14.0 — Advanced Research Engine

Căutare bibliografică și date din surse relevante, inclusiv documente integrale când accesul este autorizat; proveniență, citări, extragere, contradicții, reproducibilitate. Extinderea instrumentelor și automatizarea pipeline-urilor cu scheme validate. Necesită verificarea actuală a serviciilor externe și permisiunilor.

## v0.15.0 — Independent Scientific Validation

Verificări de unități, ipoteze, condiții la limită, echilibru, convergență, sensibilitate și incertitudine; referințe calculate independent și evaluare adversarială. Extinderea șabloanelor și verificarea pipeline-urilor între simulatoare. Review AI este doar o parte a validării.

## v1.0.0 — Criterii de lansare propuse

- Misiuni reale, multi-etapă, de dificultate și domeniu diferite, executate cu modele reale.
- Rezultate reproductibile și verificabile, abțineri corecte, bugete respectate, recuperare după întreruperi.
- Învățare demonstrată prin comparații controlate; nicio degradare neacceptabilă de siguranță.
- Instalare, actualizare, backup și revenire validate; documentație și teste actualizate.

Benchmarkul Expert (inclusiv astrofizică computațională) rămâne o direcție propusă, separată de E01–E12. Nu schimbăm suita înghețată fără versionare. Generatorul, auditorul și evaluatorul numeric trebuie să fie separați.

## v0.12.1 — criterii de acceptare

CI a trecut pe Windows și Linux, inclusiv scanarea istoricului. GitHub impune PR și `Quality gate` pe main, cu ramuri la zi. Tagurile și setările de securitate au fost confirmate. Candidatul Docker a trecut verificarea celor 23 de versiuni și cele patru probe funcționale raportate. Diagnosticul direct al laboratorului de producție a trecut pe imaginea validată. Dovezile sunt în [VALIDATION.md](VALIDATION.md).

## Prima iterație recomandată pentru v0.13.0

Conectează extractorul la `ExperienceReader` printr-un adaptor pentru Core Iteration 2. Acceptarea primei iterații cere pagini validate de consumator, salvarea atomică a cursorului și a rezultatelor, reluare fără duplicate pe perechea ID–revizie, referințe verificabile la dovezi și excluderea rezultatelor incerte sau istorice incomplete din promovare. CI trebuie să treacă offline. Promovarea lecțiilor și comparația controlată memorie pornită/oprită urmează în iterații ulterioare.

CLE-I1 packages the recovered Core with the product still OFF; it does not satisfy or authorize this host-adapter milestone. Keep the reader disconnected until Project Control separately authorizes that integration.

## CLE cumulative integration CP03 — Draft candidate

Review the cumulative CP03 candidate within the [validated OFF scope](docs/cle-cp03-validation.md). Later qualification requires real guarded Core admission, revocation propagation, reservation linkage and ST-33/T20 evidence under a separate mandate.

## CLE CP04 — synthetic qualification candidate

CP04 delivers the guarded synthetic CLE-I4 path for review. ST-33/T20 and external qualification remain separate. See [CP04 scope and evidence](docs/cle-cp04-validation.md).

## CLE CP05 — functional qualification candidate

CP05 functional evidence is available for Draft review. Independent SECURITY, SEC-002 and broader ST-33 acceptance are tracked separately. See [the CP05 matrix](docs/cle-cp05-validation.md).
