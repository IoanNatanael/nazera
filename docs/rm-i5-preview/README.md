# RM-I5 — Interactive Design Preview (M-143)
**PROTOTIP / DATE SINTETICE · DESIGN_PREVIEW · M-119 PROPOSED_NOT_APPROVED / ADOPTION_PENDING.**
Nu este implementarea I5 și nu este un contract runtime.

## Deschidere locală (ulterior, de către operator)
Descarcă **numai** `index.html` din această ramură (GitHub: deschide fișierul, Download raw file / Save as). Deschide fișierul salvat în browser, inclusiv prin file://. Nu este necesar server, Python, npm, cont, internet sau acces la aplicația NAZERA. GitHub afișează sursa, nu execută HTML-ul. Nu utiliza servicii externe de previzualizare pentru repository-ul privat. JavaScript local trebuie permis. Fișierul include CSS și JS inline; fără biblioteci, resurse remote sau alte fișiere. Politica CSP interzice conexiunile, formularele, obiectele și resursele externe. Aceasta este o măsură suplimentară de izolare a mockup-ului, nu o certificare de securitate.

## Ce inspectezi
- Shell inspirat de P1: sidebar, misiuni, configurare agenți și cote, furnizori, status global și Oprire de urgență dezactivată.
- Alege un scenariu predefinit în zona „Scenariu demonstrativ”. Navighează între cele trei destinații locale. Extinde detalii rutare, candidați și cote. Nu există control pentru executare, fallback, rearm sau autorizare.
- Eticheta PROTOTIP / DATE SINTETICE rămâne vizibilă; informațiile de resurse și evenimente sunt complet fictive. Toate identitățile, timestampurile, cifrele, tarifele, aprobările și referințele sunt exemple; nu reprezintă un schema payload rm/1.0/router/1.0 și nu constituie dovadă operațională. Nu există calcul din timpul real, provider calls, fetch, storage, mutare de cote, formulare, dispatch sau grant. Selectarea scenariului schimbă doar DOM-ul local; nu rerankează candidați.

## Scenarii și mapare la M-119 (toate NOT_RUN)
| Scenariu | Ce trebuie să poată inspecta operatorul | Criterii vizuale propuse |
|---|---|---|
| Recomandat | SELECTED informativ, autoritate/efect neconfirmate; două alternative cu cotă comună; candidat exclus fără scor | C01–C09 |
| Efect confirmat (demo) | Recomandare, admitere, efect și identitate separate, toate fictive | C02, C04, C14 |
| Blocat · cotă | BLOCKED, contor comun epuizat, zero cunoscut, niciun candidat eligibil | C03, C05, C06, C08 |
| Fără candidat | Inventar explicit complet și gol, global valid; NO_CANDIDATE | C03 |
| Surse neconfirmate | ProjectionRefused fără RoutePlan; UNKNOWN, fără zero inventat | C03, C04, C06, C07 |
| Expirat | SELECTED istoric, as_of exact la valid_until; date istorice, gratuitate actuală neconfirmată | C03, C04, C07 |
| Efect incert | Efect remote neconfirmat, rezervare incertă vizibilă; fallback indisponibil | C02, C06, C10 (numai prezentare) |
| Fără efect dovedit | Refuz înainte de transport și dovadă fictivă pozitivă; fallback tot indisponibil | C10 (numai prezentare) |
| Stop / revocare | Stop fictiv confirmat, efect remote incert, fără control activ | C12 (numai prezentare) |
| Deadline expirat | BLOCKED global chiar cu inventar gol | C03, C12 (numai prezentare) |
| Contract invalid | ContractError înainte de RoutingRequest; niciun RoutePlan fabricat | C03 |
Toate scenariile: C01, C09, C14 ca intenție de prezentare. C11 și C13 nu sunt implementate; legăturile efective, persistența și autoritatea rămân PENDING_DEPENDENCY. Nu se pretinde acoperire completă a scenariilor de calificare M-119: de exemplu nu se califică autentificarea, manipularea DOM, concurența, expirarea în timp real, stop/revoke, efectele și recuperarea. Aprobările din fixture nu sunt aprobări reale. Nu se face mapare la criteriile DS-RM-001/M-011/RM-UX/RM-V lipsă.

## Surse și delimitare
- [M-143 / Issue #90](https://github.com/IoanNatanael/nazera/issues/90).
- [M-119 Rev0.1](https://github.com/IoanNatanael/nazera/issues/66#issuecomment-7718499225) și [ACCEPTED_DOCUMENTARY / ADOPTION_PENDING](https://github.com/IoanNatanael/nazera/issues/66#issuecomment-7718565570).
- P1 exact `19d7b4f79cf13f4ab8be0cb343814e5c5fc59d69`, tree `9ab4e4dc65170a86ba1590ef1bb8eb8df8229c80`; referințe vizuale [index.html](https://github.com/IoanNatanael/nazera/blob/19d7b4f79cf13f4ab8be0cb343814e5c5fc59d69/static/index.html), [style.css](https://github.com/IoanNatanael/nazera/blob/19d7b4f79cf13f4ab8be0cb343814e5c5fc59d69/static/style.css), [ui.js](https://github.com/IoanNatanael/nazera/blob/19d7b4f79cf13f4ab8be0cb343814e5c5fc59d69/static/ui.js). Paletă Graphite & Mint păstrată; shell reinterpretat compact, fără dashboard nou, cu detalii expandabile și layout mobile-first. Nu este copie pixel-perfect.
- [quality.yml](https://github.com/IoanNatanael/nazera/blob/19d7b4f79cf13f4ab8be0cb343814e5c5fc59d69/.github/workflows/quality.yml): push main/feature/**, PR spre main/feature/**, workflow_dispatch; branch docs/rm-i5-mock-preview nu este în filtrele push. Fără PR/dispatch.
- Verificări runtime, vizuale, tastatură, contrast, responsive și teste: **NOT_RUN**, conform mandatului. Nu există capturi validate. Inspecția sursei și conservarea arborelui sunt distincte de aceste verificări. Fără CI, Docker, Computer Use, Codex/OpenCode sau apeluri provider. Learning OFF, Restricted, Free-only, GitHub-only.

## Decizii operator încă neaprobate
1. Adoptarea exactă Rev0.1 M119-C01–C14 ca înlocuitor normativ (sau amendare/respingere).
2. Politica inițială propusă: maximum o alternativă, mediată de operator, cu dovadă pozitivă de lipsă a efectului anterior și autorizare/contabilizare separată. Nu există fallback după efect incert, parțial sau finalizat.
3. Domeniul UI: reutilizare detalii misiune/sarcină și resurse/cote existente, fără dashboard suplimentar sau redesign DS.
M-119 ADOPTION_PENDING; P2 HOLD; F01/F02 OPEN; P3/P4 restante; RM-I5 BLOCKED normativ. Nicio decizie normativă/operativă implicită din această demonstrație. M130 NOT_RUN; M137 HOLD_EXECUTION_ROUTE; M140 CANCELLED_BY_OPERATOR. 
