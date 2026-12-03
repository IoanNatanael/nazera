# Starea proiectului — predare între agenți

**Ultima actualizare: 3 decembrie 2026.**

| Element | Stare |
|---|---|
| Repository | Public, IoanNatanael/nazera; fără licență permisivă selectată |
| Versiune stabilă | [v0.12.2 Learning Readiness](https://github.com/IoanNatanael/nazera/tree/v0.12.2), tag adnotat și publicat pe commitul de integrare `0124eb7`. Tagurile precedente indică `dd4fafe` pentru v0.12.1 și `b4744b7` pentru v0.12.0. |
| Versiune următoare | v0.12.3 Experience Integrity & Observability, candidat pentru acceptare |
| Ramuri | `main` este ramura stabilă. `feature/learning-readiness` a fost integrată prin PR. |
| PR de release | [#8](https://github.com/IoanNatanael/nazera/pull/8), integrat în `main` la `0124eb7` |
| Ultimul commit v0.12.0 cu probe native | 719b12c9196defc9f3db36c04039a92eff3dddda |
| CI v0.12.2 | Toate cele cinci joburi au trecut după integrare la `0124eb7`. [Rularea CI pe main](https://github.com/IoanNatanael/nazera/actions/runs/47006284325) |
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

Acceptarea v0.12.3 cere CI Windows și Linux verde, cauze tipizate verificate, checkpoint și jurnal atomice, restaurarea profilurilor sintetice v0.12.1 și v0.12.2 și excluderea rezultatelor incerte din dovezile de succes. După acceptare, prima iterație v0.13.0 consumă datele prin `ExperienceReader` și verifică extracția idempotentă pe profiluri sintetice. Criteriile sunt în [ROADMAP.md](ROADMAP.md).

Dovezile și limitele sunt în [VALIDATION.md](VALIDATION.md) și [KNOWN_ISSUES.md).

## Predare rapidă

Citește AGENTS.md, PROJECT_STATUS.md, ARCHITECTURE.md, ROADMAP.md, VALIDATION.md, apoi fișierele relevante și PR-ul activ. Identifică modificările locale înainte de editare. Nu restaura o versiune veche, nu porni automat campanii AI, nu inventa rezultate. Terminal implicit Windows: CMD, nu PowerShell. Director permanent: %USERPROFILE%\Desktop\NAZERA; profil %LOCALAPPDATA%\NAZERA. Cheile, bazele de date și artefactele brute nu se publică.
