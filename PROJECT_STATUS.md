# Starea proiectului — predare între agenți

**Ultima actualizare: 3 decembrie 2026.**

| Element | Stare |
|---|---|
| Repository | Privat, IoanNatanael/nazera |
| Versiune stabilă | v0.11.0, commit 8773eb68e5a3304966be845ce15c1348c2153fc7; tag publicat |
| Versiune în lucru | v0.12.0 Engineering Execution Engine |
| Ramură | feature/engineering-execution-engine |
| PR | [#4](https://github.com/IoanNatanael/nazera/pull/4), draft, neintegrat |
| Ultimul commit de cod validat parțial | 719b12c9196defc9f3db36c04039a92eff3dddda |
| Suită de benchmarkuri | engineering-advanced-2.1; 12 domenii |
| Istoric confirmat ultima dată | 24 rezultate din engineering-advanced-2.0, păstrate la v0.11.0 |
| Următoarea etapă | v0.13.0 după acceptarea v0.12.0 |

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
5. Începe v0.13.0 pe ramură separată.

Comenzile sunt în [CODEX_RUNBOOK.md](CODEX_RUNBOOK.md). Rezultatele și limitele în [VALIDATION.md](VALIDATION.md) și [KNOWN_ISSUES.md](KNOWN_ISSUES.md).

## Predare rapidă

Citește AGENTS.md, PROJECT_STATUS.md, ARCHITECTURE.md, ROADMAP.md, VALIDATION.md, apoi fișierele relevante și PR-ul activ. Identifică modificările locale înainte de editare. Nu restaura o versiune veche, nu porni automat campanii AI, nu inventa rezultate. Terminal implicit Windows: CMD, nu PowerShell. Director permanent: %USERPROFILE%\Desktop\NAZERA; profil %LOCALAPPDATA%\NAZERA. Cheile, bazele de date și artefactele brute nu se publică.
