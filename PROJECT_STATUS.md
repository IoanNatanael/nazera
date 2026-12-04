# Starea proiectului — predare între agenți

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

Prima iterație v0.13.0 adaptează formatul `ExperienceReader` la interfața din Core Iteration 2. Acceptarea cere compatibilitate testată cu validatorul consumatorului, cursor și efecte salvate atomic, procesare idempotentă pe revizii și dovezi cu proveniență și acces verificate. Criteriile sunt în [ROADMAP.md](ROADMAP.md).

Dovezile și limitele sunt în [VALIDATION.md](VALIDATION.md) și [KNOWN_ISSUES.md).

## Predare rapidă

Citește AGENTS.md, PROJECT_STATUS.md, ARCHITECTURE.md, ROADMAP.md, VALIDATION.md, apoi fișierele relevante și PR-ul activ. Identifică modificările locale înainte de editare. Nu restaura o versiune veche, nu porni automat campanii AI, nu inventa rezultate. Terminal implicit Windows: CMD, nu PowerShell. Director permanent: %USERPROFILE%\Desktop\NAZERA; profil %LOCALAPPDATA%\NAZERA. Cheile, bazele de date și artefactele brute nu se publică.

## v0.12.4 — restricted audit candidate, not qualified for release

[Draft PR #14](https://github.com/IoanNatanael/nazera/pull/14). Code checkpoint `6ce9db00b39593196a54a5dc92abb036aa6e1569` passed [CI run 47437930194](https://github.com/IoanNatanael/nazera/actions/runs/47437930194) on all five jobs. Subsequent code checkpoint `49725ce3631786c5079c3ee395758d7e0c72a260` is the proposed audit target; its CI must be checked separately. No merge, tag, release, rebrand, persistent profile access or Learning integration. See the [implementation checkpoints](docs/infrastructure-hardening-v0.12.4.md), [compliance matrix](docs/infrastructure-compliance-v0.12.4.md) and [isolated local qualification runbook](docs/hardening-local-qualification.md). Independent audit and target-runtime verification are required. The Python Lab production path, OpenFOAM, POSIX native solver launches, Codex/Claude CLI and opaque binary downloads remain blocked. 
