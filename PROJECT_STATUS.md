## Q4 — Infrastructure Safety Gate Restricted (candidate-only checkpoint, 7 December 2026)

Candidate `8ed42fc7ca2e89412fd25c4b9b386909969cc0bb`, Draft PR #22; exact CI run [47908549684](https://github.com/IoanNatanael/nazera/actions/runs/47908549684) passed 5/5, including Gitleaks history. Project Control accepted RES-01–04.1, the synthetic external Q1-18 path and corrected negative TLS control for Restricted. This is not a merge or release; stable `main` remains v0.12.3 at its verified current SHA until PR integration.

See [Q4 final evidence reconciliation](docs/qualification-q4-final.md) for the Q0–Q4 matrix, architect/audit record limitations, Q1/R1/R2 and RES history, contract preservation, and integration route.

Integration dependency: PR #20 is a Draft to `main` at `5579b84eee04edb3e154505eb7e7255cd7772f45`; PR #22 is based on that branch. Integrate #20 first, then retarget #22 to `main` and rerun required checks on the updated base. PR #19 remains an earlier overlapping Draft; retain pending Project Control disposition. Branch-protection state was not readable in this checkpoint and must be verified before merge.

Restricted status: Python Lab, native simulator templates, OpenFOAM, native POSIX, Codex/Claude CLI, Docker/Q3 runtime and epistemic promotion remain disabled or unqualified. Shared Experience Contract 1.0 files are unchanged from v0.12.3. No Learning Engine integration is authorized by this checkpoint.

**Recommendation:** GO conditionally for Restricted integration on the pinned candidate after dependency/base/CI checks; NO-GO for release or activation of Q2/Q3/learning capabilities. This checkpoint is documentation-only.

# Starea proiectului — predare între agenți

**Ultima actualizare: 3 decembrie 2026.**

| Element | Stare |
|---|---|
| Repository | Public, IoanNatanael/nazera; fără licență permisivă selectată |
| Versiune stabilă | [v0.12.3 Experience Integrity & Observability](https://github.com/IoanNatanael/nazera/tree/v0.12.3), tag adnotat și publicat pe commitul de integrare `2defa68`. |
| Versiune următoare | v0.13.0 Continuous Learning Engine, integrare separată planificată |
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

Prima iterație v0.13.0 adaptează formatul `ExperienceReader` la interfața din Core Iteration 2. Acceptarea cere compatibilitate testată cu validatorul consumatorului, cursor și efecte salvate atomic, procesare idempotentă pe revizii și dovezi cu proveniență și acces verificate. Criteriile sunt în [ROADMAP.md](ROADMAP.md).

Dovezile și limitele sunt în [VALIDATION.md](VALIDATION.md) și [KNOWN_ISSUES.md).

## Predare rapidă

Citește AGENTS.md, PROJECT_STATUS.md, ARCHITECTURE.md, ROADMAP.md, VALIDATION.md, apoi fișierele relevante și PR-ul activ. Identifică modificările locale înainte de editare. Nu restaura o versiune veche, nu porni automat campanii AI, nu inventa rezultate. Terminal implicit Windows: CMD, nu PowerShell. Director permanent: %USERPROFILE%\Desktop\NAZERA; profil %LOCALAPPDATA%\NAZERA. Cheile, bazele de date și artefactele brute nu se publică.
