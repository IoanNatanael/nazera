# NAZERA — Lessons Index

Revizia 0.8 | 14 decembrie 2026 | M-090 aprobat; M-091 reconciliat

## Documente

| ID | Titlu | Revizie / stare | Referință |
|---|---|---|---|
| LL-001 | Reality, Operational Intelligence & Architectural Complexity | 1.1 — referință permanentă indicată de operator | NAZERA-LL-001-Rev1.1(2).md, 12 decembrie 2026, consultat integral din Biblioteca proiectului/utilizatorului |
| LL-002 | Operational Lessons — continuare | 0.8 — actualizare documentară aprobată | LL-002-Rev0.8.md (precedente: history/LL-002-Rev0.1.md–Rev0.7.md) |

LL-001 Rev. 1.1 este păstrat ca sursă, fără modificare. LL-002-A extinde operațional LL-001-L/P14; nu introduce un principiu nou și nu înlocuiește textul sursă.

## Principii preluate din LL-001 Rev. 1.1

| ID | Principiu | Aplicare pe scurt |
|---|---|---|
| P1 | Outcome over Architecture | Rezultatul practic înaintea sofisticării. |
| P2 | Simplicity before Expansion | Simplificare înaintea mecanismelor noi. |
| P3 | Safety with Progress | Protecție și progres legitim controlat. |
| P4 | Recoverability by Design | Recuperare proiectată de la început. |
| P5 | Evidence over Assumption | Dovezi, incertitudine explicită. |
| P6 | Verification of Effects | Verifică efectul, nu doar execuția. |
| P7 | Bounded Intelligence | AI unde aduce valoare, în limite aprobate. |
| P8 | Human Intervention as a Cost | Intervențiile repetitive sunt cost operațional. |
| P9 | Complexity Budget | Justifică integrarea, mentenanța, testarea și utilizarea. |
| P10 | Real Environment Qualification | Acceptare operațională bazată pe dovezi reale. |
| P11 | Security without False Confidence | Evaluează atât protecția, cât și blocarea inutilă. |
| P12 | One Source of Truth | Bază comună identificabilă și verificabilă. |
| P13 | Resolution over Diagnosis | Rezolvare verificată și reluare legitimă, nu doar diagnostic. |
| P14 | End-to-End Delivery Integrity | Dovezi distincte pe traseul artefactului; acceptarea tehnică separată. |

## Index tematic LL-001

| Lecție | Temă |
|---|---|
| LL-001-A | Simulare versus mediu real |
| LL-001-B | Protecții care împiedică progresul legitim |
| LL-001-C | Recuperare incompletă după repornire |
| LL-001-D | Lipsa observațiilor versus defecțiune |
| LL-001-E | AI local versus inteligență operațională |
| LL-001-F | Verificarea efectului recuperării |
| LL-001-G | Ipoteze despre sistemul de operare |
| LL-001-H | Integrarea dezvoltării paralele |
| LL-001-I | Povara interfeței tehnice |
| LL-001-J | Limitele numărului de teste PASS |
| LL-001-K | Rezolvarea operațională |
| LL-001-L | Integritatea de la producător la destinatar |
| LL-002-A | Continuare practică a LL-001-L/P14; dovezi de transfer și recuperare |

La fiecare incident ulterior: caută o lecție existentă, adaugă dovezi și referințe. Creează o lecție/principiu distinct numai dacă există o concluzie distinctă justificată. Riscurile NAZERA nu sunt defecte confirmate prin simpla analogie cu NEXUS.

## Completări LL-002 (Rev. 0.7)

| Lecție | Temă | Relație cu LL-001 |
|---|---|---|
| LL-002-M | Comportamentul real al API-urilor externe | A, D, G; P5, P10 |
| LL-002-N | Recuperare artefact fără repetarea misiunii | C, L; P4, P14; LL-002-A |
| LL-002-O | Regresii comparate în același mediu | A, J, secțiunea 5; P1, P5, P10 |
| LL-002-P | Eficiență energetică, termică și computațională | E, secțiunea 5; P1, P7, P9 |
| LL-002-Q (provizoriu) | Separarea percepției de raționament | E, D, G; P2, P5, P7, P9, P10 |
| LL-002-R (provizoriu) | Actualitatea deciziilor și reconcilierea blocajelor | B, C, D, F, K; P3, P4, P5, P6, P11, P13 |
| LL-002-S (provizoriu) | Autoritate declarată versus capacitate efectivă | A, E, G, K; P2, P5, P7, P9, P10, P13 |

| LL-002-T (provizoriu) | Model vs. Agent Runtime | A, E, G, J; P1, P5, P7, P10; LL-002-S |
| LL-002-U (provizoriu) | Execution Budget | B, E, K; P3, P7, P9, P11, P13 |
| LL-002-V (provizoriu) | Adaptive Persistence | B, C, F, K; P3, P4, P5, P6, P7, P13 |
| LL-002-W (provizoriu) | Evidence Quality | A, F, J, L; P5, P6, P10, P12, P14 |
| LL-002-X (provizoriu) | Alternative Executors | B, C, E, K; P3, P4, P7, P9, P10, P13 |

| LL-002-Y (provizoriu) | Integrate Before Rebuilding | E, H, secțiunile 2/6; P1, P2, P5, P9, P10, P12 |

| LL-002-Z (provizoriu) | Instructions Are Not Enforcement | B, E, F, J; P3, P5, P6, P7, P9, P10, P11; LL-002-S/U/V |

B–L nu sunt documentate în copia disponibilă a LL-002; nu se completează prin presupuneri. M–Z au fost consemnate inițial din mesajele operatorului. M-090 atașează dovezi individuale pentru lecțiile de mai jos; validarea generală a controalelor comparative rămâne neconfirmată. P1–P14 rămân neschimbate.

## Legături probatorii M-090 / M-091

| Incident | Lecții existente | Stare după M-091 |
|---|---|---|
| INC-001 | A, N, W | RESOLVED pentru M-072 |
| INC-002 | R, V, N | OPEN |
| INC-003 | O, W | RESOLVED pe candidatul calificat M-091 |
| INC-004 | M, O, W | RESOLVED pe candidatul calificat M-091 |
| INC-005 | M, P, S, U, Z | OPEN — protecție main inactivă; cost satisfăcut numai pentru CI autorizat M-091 |

[M-090 report](https://github.com/IoanNatanael/nazera/issues/36#issuecomment-7681593210) · [M-090 documentary approval](https://github.com/IoanNatanael/nazera/issues/36#issuecomment-7681630939) · [M-091 executor report](https://github.com/IoanNatanael/nazera/issues/37#issuecomment-7681726163) · [M-091 final disposition](https://github.com/IoanNatanael/nazera/issues/37#issuecomment-7681822959). Detalii în INCIDENT_REGISTER.md și LL-002-Rev0.8.md. 15 lecții (A, M–Z), fără completarea B–L.

## Istoric

- 0.1 — 2026-12-12: index inițial, P1–P14 și relația LL-002-A cu LL-001-L.

- 0.2 — 2026-12-12: indexarea completărilor M–Q (Q provizoriu).

- 0.3 — 2026-12-12: indexarea LL-002-R (provizoriu).

- 0.4 — 2026-12-12: indexarea LL-002-S (provizoriu).

- 0.5 — 2026-12-12: indexarea completărilor LL-002-T–X (provizorii).

- 0.6 — 2026-12-12: indexarea LL-002-Y (provizoriu).

- 0.7 — 2026-12-12: indexarea LL-002-Z (provizoriu).

- 0.8 — 2026-12-14: M-090 — completări probatorii și preventive; fără lecții noi. Stări M-091 reconciliate.

## Index probator NZ-224 — Rev. 0.9, 23.12.2026
LL-002-Rev0.9.md consolidează cele 15 lecții existente; Rev0.8 conservată. INC-006 contracte S/T/R/Z/V; INC-007 integritate S/T/Z; INC-008 transport A/N/R/W; INC-009 harness O/W. Dosare și surse în INCIDENT_REGISTER.md Rev.0.3; recomandări PCR-002/003/004/006 actualizate probator, PROPOSED. Fără schimbări P1–P14 sau alocări B–L. NZ193 persistat o singură dată ca episod, nu lecție nouă.

## Index NZ-238 — Rev. 0.10, 23.12.2026
LL-002-Rev0.10.md extinde A/M–Z existente (15 lecții, P1–P14 neschimbate). INC-006 refresh/rol/capabilitate; INC-007 referință fără cauză nouă; INC-008 dovadă livrare; INC-009 corpus/schema. Relocarea Git este probă pozitivă transversală M/N/W, nu incident nou. Registru Rev0.4, recomandări Rev0.10 PROPOSED. Reviziile anterioare conservate.

## Index NZ-249 — Rev. 0.11, 24.12.2026
LL-002-Rev0.11.md completează lecțiile existente fără ID-uri noi: INC-008 raport stale-authority și recuperare fără ACK (A/N/R/W), INC-009 pilot REAL cu acoperire parțială și comparație confundată de deadline (O/P/S/T/W), NZ246 contribuție punctuală Qwen confirmată static (S/T/W) fără incident nou. Registrul Rev.0.5, recomandările Rev.0.11 PROPOSED; 14 principii, 15 lecții și 9 incidente conservate. Istoricul Rev.0.10 rămâne accesibil.

## Index NZ-260 — Rev. 0.12, 24.12.2026
LL-002-Rev0.12.md: INC-009 compatibilitate cumulativă Q04 și faza erorii (O/W), INC-006 probă de reprezentabilitate fresh grant (R/S/T/Z). Registru Rev0.6; recomandări Rev0.12 PROPOSED. 14 principii, 15 lecții, 9 incidente neschimbate; istoricul conservat.

## Index NZ-270 — Rev. 0.13, 24.12.2026
LL-002-Rev0.13.md: INC-008 recuperare exactă NZ262 fără replay/ACK; INC-009 eligibilitate reală distinctă de reprezentabilitate, oracole independente NZ267 și calificare cumulativă NZ268 HOLD. Registru Rev0.7; recomandări Rev0.13 PROPOSED. 14 principii, 15 lecții, 9 incidente conservate.

## Index NZ-277 — Rev. 0.14, 24.12.2026
LL-002-Rev0.14.md: INC-007 timeout Windows UNCERTAIN și cleanup neconfirmat; INC-006 broker GIT pre-effect BLOCKED; INC-009 inventar Q0 distinct de calificare. INC-008 OPEN neschimbat. Registru Rev0.8, recomandări Rev0.14 PROPOSED; 14 principii, 15 lecții, 9 incidente conservate.

## Index NZ-295 — Rev. 0.15, 24.12.2026
LL-002-Rev0.15.md: INC-007 readiness/model/cap local și tentative vs rezervări; INC-008 supersedes live fără rescriere UNCERTAIN; INC-009 progres engineering scoped NZ290/291/293. Registru Rev0.9, recomandări Rev0.15 PROPOSED; 14 principii, 15 lecții, 9 incidente conservate.
