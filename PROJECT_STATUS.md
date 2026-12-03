# Starea proiectului — predare între agenți

**Ultima actualizare: 3 decembrie 2026.**

| Element | Stare |
|---|---|
| Repository | Public, IoanNatanael/nazera; fără licență permisivă selectată |
| Versiune stabilă | v0.12.1, merge dd4fafe09a29004cac9b8ec1f92aa9fac53ae22a; CI main PASS; tag de verificat/publicat |
| Versiune în lucru | v0.13.0 Continuous Learning Engine — planificare, implementarea nu a început |
| Ramuri | main stabilă; ramurile istorice feature/engineering-execution-engine și feature/public-quality-infrastructure integrate |
| PR | [#4](https://github.com/IoanNatanael/nazera/pull/4), [#5](https://github.com/IoanNatanael/nazera/pull/5), integrate în main: b4744b7 și dd4fafe |
| Ultimul commit v0.12.0 cu probe native | 719b12c9196defc9f3db36c04039a92eff3dddda |
| CI v0.12.1 | dd4fafe — CI main PASS (run 47001976744); matricea validată anterior: 189 teste Windows, 185 + 4 skip Linux |
| Suită de benchmarkuri | engineering-advanced-2.1; 12 teste publice de regresie, nu blind |
| Istoric confirmat ultima dată | 24 rezultate din engineering-advanced-2.0, vizibile și la v0.12.1 |
| Următoarea etapă | v0.13.0 după închiderea administrativă a versiunilor: protecție main și taguri |

Verifică HEAD și starea PR înainte de a lucra; această pagină descrie un checkpoint, nu înlocuiește Git.

## Ce funcționează

- Profil persistent NAZERA și protecție DPAPI pe Windows; migrarea anterioară verificată.
- Orchestrare clasică, Python Lab Docker, furnizori externi și catalog local, cote și benchmarkuri versionate.
- Motor autonom serial, director local sau cloud autorizat, checkpoint SQLite, buget, dovezi, review și raport. Demo offline și recuperare validate la v0.11.0.
- v0.12.0: acțiune simulate și opt șabloane pentru șapte simulatoare native/Docker; toate au trecut într-o singură rulare pe candidatul v0.12.1, 30/30 metrici. RC a trecut și prin motorul autonom cu director scriptat.
- Memorie semantică locală existentă (EmbeddingGemma); nu este încă motor de învățare din experiență.

## Ce trebuie făcut imediat

1. Confirmă protecția main: PR și Quality gate obligatoriu, fără force push; setarea administrativă este încă pendinte.
2. Verifică și publică tagurile adnotate v0.12.0 la b4744b7 și v0.12.1 la dd4fafe, fără suprascrierea tagurilor existente.
3. Păstrează laboratorul de producție intact. Candidatul a trecut inventarul și probele funcționale, nu reproducerea binară sau validarea fizică.
4. Începe v0.13.0 pe ramură separată: migrare SQLite versionată, memorie de experiență cu proveniență și validare, apoi rutare adaptivă și măsurarea progresului. Nicio inferență sau promovare automată fără condițiile de acceptare.

Dovezi și limite: [VALIDATION.md](VALIDATION.md), [KNOWN_ISSUES.md](KNOWN_ISSUES.md). Evaluarea blind privată și pilotul AI live rămân separate.

## Predare rapidă

Citește AGENTS.md, PROJECT_STATUS.md, ARCHITECTURE.md, ROADMAP.md, VALIDATION.md, apoi fișierele relevante și PR-ul activ. Identifică modificările locale înainte de editare. Nu restaura o versiune veche, nu porni automat campanii AI, nu inventa rezultate. Terminal implicit Windows: CMD, nu PowerShell. Director permanent: %USERPROFILE%\Desktop\NAZERA; profil %LOCALAPPDATA%\NAZERA. Cheile, bazele de date și artefactele brute nu se publică.
