# Roadmap NAZERA

Acesta este planul de dezvoltare, nu o promisiune de funcționalități deja existente. Starea curentă și dovezile se află în [PROJECT_STATUS.md](PROJECT_STATUS.md) și [VALIDATION.md](VALIDATION.md).

| Versiune | Etapă | Stare la 3 decembrie 2026 |
|---|---|---|
| v0.10.0 | Engineering Tool Ecosystem | Integrată; catalog, Python Lab, memorie semantică, date și specialiști |
| v0.10.1 | Identity & Foundation | Integrată; NAZERA/NAZENT și profil persistent |
| v0.10.2 | Benchmark Reliability | Integrată; Engineering Advanced 2.1, separarea livrării de scor |
| v0.11.0 | Autonomous Agent Engine | Integrată; buclă și recuperare validate offline |
| v0.12.0 | Engineering Execution Engine | Implementată în PR #4; 8/8 probe native pe două rulări; integrare finală în așteptare |
| v0.12.1 | Public Repository & Quality Infrastructure | Candidat dependent de v0.12.0; CI, securitate, documentație, inventar/lock lab și guvernanță benchmark |
| v0.13.0 | Continuous Learning Engine | Următoarea etapă după v0.12.1, propusă |
| v0.14.0 | Advanced Research Engine | Planificată |
| v0.15.0 | Independent Scientific Validation | Planificată |
| v1.0.0 | NAZENT | Țintă; agent inginer autonom validat în misiuni delimitate |

## v0.13.0 — Continuous Learning Engine (propunere de implementare)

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

CI trece pe Windows și Linux, scanarea istoricului trece, documentația este lizibilă și statusul public corect. Protecția main se configurează după existența check-ului. Capturăm versiuni reale ale imaginii locale, fără a înlocui producția; buildul candidat și probele rămân verificări separate, iar hashurile de wheels/SBOM sunt extensii viitoare. Suita existentă este public-regression; repo privat și evaluări blind noi se dezvoltă separat. Migrarea SQLite versionată complet se proiectează la v0.13.0.
