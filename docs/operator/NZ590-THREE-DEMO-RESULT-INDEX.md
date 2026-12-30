# NZ590 — Index operator: trei demonstrații offline și rezultat PUMP selectat

**Index static, numai citire.** Bază publică `IoanNatanael/nazera`:
commit `c4b4bc01c85ae6fc74f1374154381ece91553636`,
tree `7a876844d0c00d5da3dbcd3571ef9869caef685c`.
Rezultatele de mai jos provin din rapoartele deja livrate; NZ590 nu a rulat
utilitare, teste, simulări ori NAZERA și nu acordă drept de execuție.

## Alege ce vrei să verifici

| Domeniu | Primul document (local) | Ce vei găsi |
|---|---|---|
| Software NZ530 | [Dovada CLI](../examples/nz530-portable-software-cli/README.md) | Validator fix de inventar CSV; acceptare, invalidare și refuz observate. |
| Research NZ532 | [Raport G3-PLC](../examples/nz532-g3-plc-reference/report.md) | Referință documentară, clauze și plan de experiment, nu experiment efectuat. |
| Engineering NZ533 | [Raport hidraulic](../examples/nz533-pump-engineering/report.md) | Curba necesarului instalației ipotetice, tabel și sensibilitate. |
| PUMP NZ538 (extensie a domeniului engineering, nu a patra demonstrație autonomă) | [Captura istorică A/B](../examples/nz538-selected-pump/README.md) | Două rezultate distincte, patru fișiere returnate per caz, cu verificare. |

## 1. Software — NZ530

- Intrări livrate: [valid.csv](../examples/nz530-portable-software-cli/valid.csv) (A1,0 și B_2,9999), [invalid.csv](../examples/nz530-portable-software-cli/invalid.csv) (A1,01). Antet exact `item_id,quantity`, ASCII/LF inclusiv LF final, fără CRLF/BOM/ghilimele/spații/escape; 1–32 rânduri, max. 4096 B, ID unic 1–16 caractere cu A–Z inițial și apoi A–Z/0–9/underscore, cantitate canonică 0–9999 fără zero inițial (exceptând 0).
- Sursa exactă: [validator.py](../examples/nz521-selected-software/validator.py), testele [test_validator.py](../examples/nz521-selected-software/test_validator.py), [verification.json](../examples/nz521-selected-software/verification.json). Manifestul NZ521 consemnează `CLI_EXECUTION_NOT_RUN` pentru etapa sa; dovada ulterioară NZ530 nu îi schimbă istoricul.
- Referință pentru o utilizare separată, autorizată, pe o copie locală de încredere, din rădăcina repository-ului, Python 3.10+ fără pachete externe:

```sh
python -I -S -B docs/examples/nz521-selected-software/validator.py docs/examples/nz530-portable-software-cli/valid.csv
```

  Rezultat observat `VALID rows=2`, exit 0. Înlocuiește doar ultimul argument cu `docs/examples/nz530-portable-software-cli/invalid.csv`: `INVALID QUANTITY`, exit 2. Cale/argument/I/O refuzat: `REFUSED`, exit 3. Niciun fișier de ieșire; intrarea nu se modifică.
- Dovadă istorică: `GO_PORTABLE_SOFTWARE_CLI_SYNTHETIC_LINUX_ONLY`, 23/23 invocări CLI și 20/20 teste unitare reale, pe Linux CPython 3.12.16, cu fixture read-only, seccomp și oracol independent; stdout/exit, hashuri și snapshoturi înainte/după în [raportul NZ530](../examples/nz530-portable-software-cli/README.md).
- Rămâne necalificat: Windows/native, filesystem ostil/race-uri, software arbitrar sau generat, date client și lansare/inferență NAZERA. [Documentul mai vechi software-csv-validator](../examples/software-csv-validator/README.md) nu este dovada rulării CLI NZ530.

## 2. Research — NZ532

- Rezultat: [report.md](../examples/nz532-g3-plc-reference/report.md) și [sources.json](../examples/nz532-g3-plc-reference/sources.json) (18 elemente E01–E18, nu 18 experimente). Citește local, ca text; nu există runner/CLI, set de trasee sau comandă de simulare livrată în acest exemplu.
- Întrebarea: ce robustețe oferă deja G3-PLC narrowband și ce poate adăuga diagnosticul offline? Raportul separă mecanismele PHY/MAC/rutare (inclusiv Hybrid condiționat) de inferențele diagnostice.
- Dovadă: surse publice primare consultate 2026-12-29 UTC, clauze G.9903 08/2017 și Amd.2 03/2023; catalogul JSON distinge cerințe normative, metadate, rezumate și afirmații Alliance. Localizatorii indică secțiunea/pagina.
- `PUBLIC-SOURCE DESK RESEARCH VERIFIED / EMPIRICAL CLAIM UNCONFIRMED / PLANNED NOT_RUN`. Amd.3 și Cor.2 (2026) nu au text integral calificat; niciun rezultat măsurat sau procent de îmbunătățire. Planul A/B, inclusiv propunerea a minimum 30 de perechi independente per regim, este viitor; lipsesc simulatorul calificat, traseele/seed-urile, etichetele independente, evaluarea și intervalele de încredere. Un diagnostic offline al acelorași loguri nu schimbă retrospectiv livrarea cadrelor. Nicio rețea sau echipament real.

## 3. Engineering — NZ533

- Artefacte: [README.md](../examples/nz533-pump-engineering/README.md) (comenzi, limite, loguri și SHA-256), [pump_curve.py](../examples/nz533-pump-engineering/pump_curve.py), [test_pump_curve.py](../examples/nz533-pump-engineering/test_pump_curve.py), [curve.csv](../examples/nz533-pump-engineering/curve.csv), `docs/examples/nz533-pump-engineering/curve.svg` (grafic, fără embed aici), [report.md](../examples/nz533-pump-engineering/report.md).
- Ipoteze: transfer de apă staționar între rezervoare mari deschise, presiuni egale și viteze neglijabile la suprafețe; Hstatic=8 m, D=0.025 m (diametru interior), L=30 m, f Darcy=0.025, ΣK=5, η=0.65, ρ=998 kg/m³, g=9.81 m/s², Qmax=2 m³/h, 5 puncte. Parametri constanți, nemăsurați.
- Referință standalone, din rădăcina repository-ului, Python 3.10+ fără pachete externe:

```sh
python -I -S -B docs/examples/nz533-pump-engineering/pump_curve.py csv
```

  Ieșire stdout CSV (antet + 5 rânduri), exit 0; modurile `svg` și `report` produc text la stdout. Parametrii/limitele și comanda de test sunt în README; argumentele invalide dau exit 2, stdout gol, stderr `REFUSED: invalid arguments`. Nu scrie fișiere; dacă alegi redirecționare, folosește un fișier nou separat, niciodată artefactele publicate.
- La Q=2 m³/h: H=10.2849896312 m, Ph=55.9410871032 W, Pshaft=86.063210928 W. Dovadă istorică `GO_PORTABLE_PUMP_ENGINEERING_SYNTHETIC_LINUX_ONLY`: 18 teste unitare, 17 invocări CLI (7 succes/10 refuzuri), 1 preflight, 3/3 regenerări byte-for-byte; comparație cu ecuație independentă și cinci valori literale, abatere absolută CSV sub 1e-9, sensibilitate 2×3. Linux CPython 3.12.16, sursă read-only; nu validare Windows.
- `MODEL_ASSUMPTIONS_NOT_MEASURED`: H este necesarul instalației, nu curba pompei; Pshaft este putere la arbore, nu consum electric. Lipsesc caracteristicile reale H-Q/η-Q/NPSHr, NPSHa, măsurătorile, transienții, motorul/controlul și dimensionarea electrică. Nicio selecție sau achiziție de echipament.

## 4. PUMP selectat — NZ538 (istoric, nu relansare)

[Raportul exact NZ538](../architecture/NZ538-PUMP-HISTORICAL.md) descrie două fixture-uri distincte B→C: publicare protejată o dată, apoi citire istorică separată fără producător, cu verificare a inventarului de șase fișiere, ancorelor, permisiunii și oracol independent. Capturile locale au numai cele patru fișiere efectiv returnate per caz:

| Caz | Raport | Date | Grafic (cale, nu embed) | Manifest |
|---|---|---|---|---|
| A | [a/report.md](../examples/nz538-selected-pump/a/report.md) | [a/curve.csv](../examples/nz538-selected-pump/a/curve.csv) | `docs/examples/nz538-selected-pump/a/curve.svg` | [a/verification.json](../examples/nz538-selected-pump/a/verification.json) |
| B | [b/report.md](../examples/nz538-selected-pump/b/report.md) | [b/curve.csv](../examples/nz538-selected-pump/b/curve.csv) | `docs/examples/nz538-selected-pump/b/curve.svg` | [b/verification.json](../examples/nz538-selected-pump/b/verification.json) |

Aceleași ipoteze NZ533, doar D diferă; Qmax=2 m³/h, 5 puncte în ambele cazuri.
Valorile ultimului rând coincid cu manifestele respective:

| Caz | D (mm) | H (m) | Ph (W) | Pshaft (W) | Octeți returnați |
|---|---:|---:|---:|---:|---:|
| A | 25 | 10.2849896312 | 55.9410871032 | 86.063210928 | 10358 |
| B | 32 | 8.69162028856 | 47.2745919115 | 72.7301414023 | 10378 |

- Raportul consemnează 44/44 PASS în campania finală delimitată: 22 C, 10 B anterioare, 6 F01/READY, 3 RESEARCH și 3 SOFTWARE istorice. În fiecare pozitiv A/B: terminal 7 evenimente, 1 receipt succeeded, step1/tool1/local0/cloud0, grant revocat, activity eliberată; `action.json` și `result.txt` verificate, nu exportate. Manifestele au `measured:false`, `operational_authority:false`; toleranțe abs 1e-9/rel 1e-10 și hashurile CSV/SVG/raport. Cazul A are aceleași blob-uri CSV/SVG/raport ca NZ533, dar proveniența declarată este citirea C efectivă, nu reutilizarea capturilor NZ533.
- Nu există comandă portabilă de relansare pentru această captură. Comanda NZ533 e doar calculatorul autonom, nu recreează permisul, receipt-ul sau dovada C. Citește local raportul/CSV/JSON ca date; SVG istoric rămâne octeți verificați structural, fără afișare inline, export generic sau autoritate HTTP/UI dedusă din NZ538.
- `GO_SYNTHETIC_PARAMETERIZED_PUMP_HISTORICAL / PAUSED_NO_FURTHER_DISPATCH` pentru etapa NZ538; nu califică profil real, wire/UI, START/native sau recovery/replay. Nu deduce starea actuală a produsului din acest raport istoric; etapele ulterioare au contracte separate. Limitele fizice NZ533 rămân valabile.

## Verificare fără rulare și limite comune

1. Citește raportul și fișierele din commitul fixat; compară hashurile publicate cu octeții originali (fără conversie LF/CRLF sau recodare). NZ532 are catalog de surse, nu un manifest de rulare; NZ530/NZ533 au hashurile în README, NZ538 în manifest și raportul istoric.
2. Compară rezultatul cu intrarea/ipotezele și unitățile, păstrând artefactele originale intacte. Comenzile de mai sus sunt referințe, nu comenzi executate în NZ590; `-I -S -B` nu reproduce izolarea kernel a campaniilor istorice.
3. Nu transforma rezultatele offline delimitate în succes real de client, certificare, permisiune de execuție sau promovare. Lipsurile rămân deschise.

**Free-only · Restricted · Learning OFF · Decision2 OFF · Capture OFF · B467 HOLD · I6 UNKNOWN/HOLD NO_REPLAY.** Fără client, API/model, credențiale, native/live, CI, merge/main sau plată. Numai index documentar.
