# NEBS — index canonic de conservare (M-142)

Data: 15.12.2026. Mandat: [Issue #89](https://github.com/IoanNatanael/nazera/issues/89). Baza documentară: `220702cd44cf83c2ebd793cc02ceeffa1fbcaa8a` (handoff Rev3.0). Branch: `docs/nebs-frameworks`. Numai documentație; Learning OFF · Restricted · Free-only · GitHub-only.

## Documente și proveniență

| Document | Sursă exactă | Statut |
|---|---|---|
| [Learning-Performance-Evaluation-Framework-Rev1.0.txt](Learning-Performance-Evaluation-Framework-Rev1.0.txt) | Text lipit(20261204-212004).txt; file_00000000fa6882109156300e1ae3f4cc; 988 linii; Architecture I | Rev1.0, aprobat conceptual; header original de propunere păstrat |
| [Resource-Efficient-Evaluation-Framework-Rev1.1.txt](Resource-Efficient-Evaluation-Framework-Rev1.1.txt) | Text lipit(20261204-213147).txt; file_00000000a3588210bc2ab823f3296a72; 747 linii; Architecture I | Rev1.1, aprobat conceptual; redimensionare, nu înlocuirea metodologiei |
| [M141-preregistration.md](M141-preregistration.md) | [M-141, Issue #88, comentariu 7729222794](https://github.com/IoanNatanael/nazera/issues/88#issuecomment-7729222794) | PROPOSED / ACCEPTED_DOCUMENTARY; toate verificările experimentale NOT_RUN |

Decizia Project Control: [comentariu 7729259821](https://github.com/IoanNatanael/nazera/issues/88#issuecomment-7729259821), ACCEPTED_DOCUMENTARY / PREREGISTRATION_PROPOSED. Acceptarea dosarului, a matricei A/B/C/D, celor șapte domenii și dimensionării 70/476/2730 nu aprobă execuția. CP05 MAT-L1 este calibrare publică, nu blind, nu inclusă în Minimal. M079 integral rămâne lipsă; M137 HOLD_EXECUTION_ROUTE, M130 NOT_RUN, M140 CANCELLED_BY_OPERATOR. Nu reexecuta CP05 fără necesitate demonstrată.

## Manifest de conservare

SHA-256 reprezintă octeții UTF-8 efectiv trimiși către GitHub, calculați din textul extras, nu digesturile fișierelor atașate inițiale. Git blob este identitatea obiectului returnată de GitHub. Fiecare conținut a fost recitit prin blob și comparat exact cu textul sursă înaintea construirii tree-ului.

| Cale relativă | Octeți UTF-8 | Linii (split LF) | Git blob SHA | SHA-256 |
|---|---:|---:|---|---|
| Learning-Performance-Evaluation-Framework-Rev1.0.txt | 50692 | 988 | `0261a408e24a45410e5f73aa02c09c444aa01907` | `5659353b14c8d9414fcb8240734dae8b6e6c27e9153f2042b9cf3da54391d4e4` |
| Resource-Efficient-Evaluation-Framework-Rev1.1.txt | 34676 | 747 | `79a9282e4ab0efa81a264b1c36bb0239639b53a9` | `0ca1ad812f8dadd8c9e0f386911d04383e73d84571acf7fa3188ade438eae12a` |
| M141-preregistration.md | 32902 | 147 | `c8a1cf03872dfc567e3563a97ec27de0419f8e5b` | `59a50383312017008eefd3ecb5affa16dba4263243a2f1a8dbfa79fc962d64a8` |

Metodă: N1/N2 citite integral prin acces textual la fișierele originale din context, câte un singur șir, fără reconstrucție din rezumat. M141 este exact corpul comentariului GitHub. Nu s-au aplicat rescrieri, corecturi, unescape HTML/Markdown, trim sau newline adăugat; conținutul textual primit a fost codificat UTF-8. CRLF/terminator LF observat: Learning-Performance-Evaluation-Framework-Rev1.0.txt: CRLF=0, final LF=false; Resource-Efficient-Evaluation-Framework-Rev1.1.txt: CRLF=0, final LF=false; M141-preregistration.md: CRLF=0, final LF=false. Accesul textual nu demonstrează BOM, encoding ori octeții atașamentului inițial înainte de extracție; **nu pretindem identitate byte-for-byte cu atașamentele inițiale**. Text integral și identitate Git verificabile independent după publicare. README este un index nou, nu parte din originale; propriile identități sunt în raportul Issue #89, nu în manifestul circular.

## Utilizare și limite

Pornește din Rev1.0 (metodologia, A/B/C/D, domenii, baseline, KPI/LPG), Rev1.1 (costuri, campanii, factorial separat, blind), apoi M141 (concretizarea pilotului). Păstrează formulările și istoricul; eventuale corecții sau noi revizii se adaugă separat, numai cu aprobare explicită. Exemplele ilustrative și tarifele istorice nu sunt rezultate sau autorizare de plată. Nu anticipa acceptarea v0.13.1: P2 HOLD, SECURITY F01/F02, P3/P4/I5/I6 și gate-urile aplicabile rămân condiții; B03 OFF PASS, B04 LIMITED ACCEPTANCE, EIG NOT ACCEPTED, OBSERVE/SHADOW/ACTIVE NO-GO. B/C/D, baseline contemporan, custodie blind, oracole, bugete/praguri și mandat de pilot sunt restante. Nu se includ seturi blind, seed-uri rezervate, soluții rezervate, credențiale sau date sensibile. Singurele căi adăugate sunt cele trei documente și acest README. Nu există PR/merge/release sau activare autorizată prin acest index.
