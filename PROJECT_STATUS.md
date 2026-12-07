# Starea proiectului — predare între agenți

## Corrective candidate — RES-04.1 (2026-12-07)

Separate corrective candidate based on PR #20 head `5579b84eee04edb3e154505eb7e7255cd7772f45`; PR #20 and accepted RES-03 are unchanged. `secure_http.local_inventory()` validates raw chunk sizes, mandatory CRLF after each chunk, the zero chunk, complete trailer lines and the final empty trailer line before JSON parsing. Chunked support remains for Ollama compatibility because its `/api/tags` contract guarantees a JSON object but does not guarantee `Content-Length`. Inventory data is capped at 1 MiB and framing overhead at 64 KiB. Full offline CI: 371 tests (370 passed, 1 skipped), autonomous acceptance 8/8. See [VALIDATION.md](VALIDATION.md).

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
