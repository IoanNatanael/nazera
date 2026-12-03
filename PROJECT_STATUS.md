# Starea proiectului — predare între agenți

**Ultima actualizare: 3 decembrie 2026.**

| Element | Stare |
|---|---|
| Repository | Public, IoanNatanael/nazera; fără licență permisivă selectată |
| Versiune stabilă | v0.12.1, tag adnotat și publicat la `dd4fafe`. v0.12.0 este publicată la `b4744b7`. |
| Candidat tehnic | v0.12.2 Learning Readiness, verificat pe profiluri temporare. Dovezi în [VALIDATION.md](VALIDATION.md). |
| Versiune următoare | v0.13.0 Continuous Learning Engine, planificată după Learning Readiness |
| Ramuri | main stabilă; ramurile istorice feature/engineering-execution-engine și feature/public-quality-infrastructure integrate |
| PR integrate | [#4](https://github.com/IoanNatanael/nazera/pull/4) la `b4744b7`, [#5](https://github.com/IoanNatanael/nazera/pull/5) la `dd4fafe` și [#6](https://github.com/IoanNatanael/nazera/pull/6) la `995f06f` |
| Ultimul commit v0.12.0 cu probe native | 719b12c9196defc9f3db36c04039a92eff3dddda |
| CI v0.12.1 | Toate cele cinci joburi au trecut pe [commitul de release](https://github.com/IoanNatanael/nazera/actions/runs/47001976744) și [după PR #6](https://github.com/IoanNatanael/nazera/actions/runs/47003327604). |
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

Prima iterație propusă pentru v0.13.0 acoperă schema SQLite versionată și extracția offline de experiențe cu proveniență. Acceptarea cere migrarea nedistructivă a profilurilor sintetice v0.12.1 și v0.12.2, păstrarea referințelor la dovezi, extracție idempotentă și recuperare după întrerupere. Rezultatele incerte rămân în audit, excluse din promovarea lecțiilor. Rutarea adaptivă urmează după validarea lecțiilor. Criteriile etapei complete sunt în [ROADMAP.md](ROADMAP.md).

Dovezile și limitele sunt în [VALIDATION.md](VALIDATION.md) și [KNOWN_ISSUES.md).

## Predare rapidă

Citește AGENTS.md, PROJECT_STATUS.md, ARCHITECTURE.md, ROADMAP.md, VALIDATION.md, apoi fișierele relevante și PR-ul activ. Identifică modificările locale înainte de editare. Nu restaura o versiune veche, nu porni automat campanii AI, nu inventa rezultate. Terminal implicit Windows: CMD, nu PowerShell. Director permanent: %USERPROFILE%\Desktop\NAZERA; profil %LOCALAPPDATA%\NAZERA. Cheile, bazele de date și artefactele brute nu se publică.
