# Starea proiectului — predare între agenți

**Ultima actualizare: 3 decembrie 2026.**

| Element | Stare |
|---|---|
| Repository | Public, IoanNatanael/nazera; fără licență permisivă selectată |
| Versiune stabilă | v0.11.0, commit 8773eb68e5a3304966be845ce15c1348c2153fc7; tag publicat |
| Versiune în lucru | v0.12.0 Engineering Execution Engine (PR #4) + v0.12.1 Public Repository & Quality Infrastructure (ramură dependentă) |
| Ramuri | feature/engineering-execution-engine; feature/public-quality-infrastructure |
| PR | [#4](https://github.com/IoanNatanael/nazera/pull/4), [#5](https://github.com/IoanNatanael/nazera/pull/5), draft, neintegrate |
| Ultimul commit v0.12.0 cu probe native | 719b12c9196defc9f3db36c04039a92eff3dddda |
| CI v0.12.1 | 373e292 — Quality gate PASS; 189 teste Windows, 185 + 4 skip Linux |
| Suită de benchmarkuri | engineering-advanced-2.1; 12 teste publice de regresie, nu blind |
| Istoric confirmat ultima dată | 24 rezultate din engineering-advanced-2.0, păstrate la v0.11.0 |
| Următoarea etapă | v0.13.0 după acceptarea v0.12.0 și v0.12.1 |

Verifică HEAD și starea PR înainte de a lucra; această pagină descrie un checkpoint, nu înlocuiește Git.

## Ce funcționează

- Profil persistent NAZERA și protecție DPAPI pe Windows; migrarea anterioară verificată.
- Orchestrare clasică, Python Lab Docker, furnizori externi și catalog local, cote și benchmarkuri versionate.
- Motor autonom serial, director local sau cloud autorizat, checkpoint SQLite, buget, dovezi, review și raport. Demo offline și recuperare validate la v0.11.0.
- v0.12.0: acțiune simulate și opt șabloane pentru șapte simulatoare native/Docker; toate au trecut pe parcursul a două rulări pe Windows. RC a trecut și prin motorul autonom cu director scriptat.
- Memorie semantică locală existentă (EmbeddingGemma); nu este încă motor de învățare din experiență.

## Ce trebuie făcut imediat

1. Confirmă că ramura locală conține commitul 719b12c și actualizarea de documentație curentă.
2. Rulează integral suita Python pe profil temporar: **182 teste așteptate**, nu încă confirmate la acest checkpoint. Node syntax check și Gitleaks pe noul HEAD.
3. Verifică pornirea v0.12.0, catalogul UI, profilul permanent și cele 24 de rezultate istorice (sau numărul actual justificat). Nu porni inferențe.
4. Documentează rezultatele în PR #4 și actualizează acest status. Integrează numai după verificările finale; publică tagul de pe commitul main verificat.
5. După #4, retargetează PR #5 către main. CI a trecut la 373e292, iar inventarul existent a fost raportat (23 distribuții, Python 3.12.16); verifică noul HEAD și UI/profil. Salvează captura locală și identifică baza oficială prin digest înaintea unui build candidat aprobat. Nu promova automat imaginea. Configurează Quality gate în Settings. Private benchmark repo și testele blind rămân de creat separat.
6. Începe v0.13.0 pe ramură separată.

Comenzile sunt în [CODEX_RUNBOOK.md](CODEX_RUNBOOK.md). Rezultatele și limitele în [VALIDATION.md](VALIDATION.md) și [KNOWN_ISSUES.md](KNOWN_ISSUES.md).

## Predare rapidă

Citește AGENTS.md, PROJECT_STATUS.md, ARCHITECTURE.md, ROADMAP.md, VALIDATION.md, apoi fișierele relevante și PR-ul activ. Identifică modificările locale înainte de editare. Nu restaura o versiune veche, nu porni automat campanii AI, nu inventa rezultate. Terminal implicit Windows: CMD, nu PowerShell. Director permanent: %USERPROFILE%\Desktop\NAZERA; profil %LOCALAPPDATA%\NAZERA. Cheile, bazele de date și artefactele brute nu se publică.
