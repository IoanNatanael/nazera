# NZ587 — Revizuirea arhivei istorice și prima navigare la rezultat

**DESIGN ONLY / propunere pentru revizuire, nu implementare.** Baseline public `IoanNatanael/nazera` commit `c4b4bc01c85ae6fc74f1374154381ece91553636`, tree `7a876844d0c00d5da3dbcd3571ef9869caef685c` (NZ584). Un singur document adăugat; nicio schimbare de produs sau autoritate.

## 1. Continuitate și decizie de design

| Referință citită la baseline | Blob | Decizie păstrată |
|---|---|---|
| docs/design/NZ366-PROJECT-CONVERSATION-UX.md | 8f46828579a74b74c49bb05ce1b144beea84ad29 | Graphite/Mint, rail stânga, conversație/rezultat central, activitate compactă, STOP vizibil, identitate explicită, fără fallback. |
| docs/architecture/NZ558-SELECTED-FILE-TREE-UI.md | d554add265cda69fad4e4519a0e123ba4472b632 | Rail incremental, metadate literale, acțiuni explicite, golire la pierderea contextului. |
| docs/architecture/NZ561-SELECTED-FILE-TEXT-PREVIEW-UI.md | 3ebf6a8ff3ec78b97bd1fdd56ffb31f0e63c46e4 | Citire separată, fără interpretare Markdown/HTML, fără prefetch/cache/retry; HOLD neutru. |
| docs/architecture/NZ567-SELECTED-FILE-IMPORT-UI.md | cf56a05d13479f845031a0744ab10d2b61c69d35 | Prezentare host-only izolată, control vizibil, niciun grant implicit; NU reutilizăm importul. |
| tools/operator_rehearsal/archive_review.py | 7630b35e86ef5a525e0aa9f5045e18bc92aa14c2 | Contractul efectiv HistoricalView, ReviewReply, ArchiveReview.command și open_review. |
| docs/architecture/DETACHED-ARCHIVE-REVIEW.md | 335cb559c5212bbb9c6cb723c05df52219548929 | NZ584 este detached; generated fixture verificat, retained external review încă HOLD. |
| project_archive_shelf.py | 0c5c86bef86b3573d7397e112a2cb65ee0015345 | Sursa celor patru nume fixe și a verificărilor de owner/permit/latch. |
| static/index.html | 73d740fe3560aa8bb75425f4b1ac5df08aaedd00 | Rail #project-sidebar / #project-file-tree-panel, centru #project-workspace și header #emergency-stop existau; nu le modificăm. |

Problema de primă utilizare: operatorul trebuie să afle mai întâi **ce rezultat are**, apoi din ce arhivă provine și ce poate consulta, fără să confunde o copie istorică cu o conversație sau misiune reluată. Nu proiectăm o nouă aplicație, un Explorer, un al doilea controller ori un flux de restaurare. Propunem numai o prezentare detached, privată, cu aceeași ierarhie vizuală NZ366 (rail îngust, centru flexibil, detalii compacte, STOP în header). Nu conectăm această prezentare la shell-ul live, marker-ele P/C, rail-ul real de fișiere sau STOP-ul global existent. Nu există un nou tab de produs disponibil în baseline.

## 2. Stare actuală versus propunere

| Actual la NZ584 (contract Python, nu UI grafic) | Propunere NZ587 (copy și poziționare) |
|---|---|
| `main()` afișează HOLD_ARCHIVE și exit 3; `open_review(owner,permit)` poate întoarce None, fără citire la construcție. | Panou inițial gol: „Rezultat indisponibil. Este necesară o arhivă privată aprobată independent.” Fără buton de acordare acces, selector, listă de arhive sau date de exemplu. |
| Hostul de încredere deține exact owner + ReaderPermit; `OPEN` explicit întoarce view valid sau HOLD. | Numai pentru instanța detached aprobată deja de host: „Deschide rezultatul istoric” (OPEN), nu „Deschide fișier” și nu „Restaurează proiect”. |
| `OPEN` / `RESULT` întorc `HISTORICAL_SYNTHETIC_RESULT_ONLY` cu HistoricalView; datele sunt verificate proaspăt. | Centrul arată întâi rezultatul la debit maxim; identitate, limitări, parametri și metadate după aceea. „Vezi rezultatul” (RESULT) este explicit, nu încărcare automată. |
| `READ` acceptă exclusiv unul dintre shelf.NAMES[1:] și la succes întoarce `MEMBER_READ_ONLY`, member + original body, niciun view. | Patru rânduri din view cu acțiune „Citește separat”; după READ, ecran distinct de confirmare a citirii, nu un panou cu vechiul rezultat. |
| `STOP` întoarce `STOP_REQUESTED`, local_stop true; `CLOSE` întoarce CLOSED; HOLD nu conține view/member/body. | STOP local rămâne accesibil în orice sesiune; atât STOP, CLOSE, HOLD cât și pierderea contextului golesc zona de date. Nicio promisiune de terminare/persistență. |

Nu inventăm o stare backend „loading”; „Se verifică arhiva…” este exclusiv o stare tranzitorie de prezentare, fără date. Niciun badge „aprobat”, „live”, „salvat”, „restaurat” sau „măsurat”.

## 3. Wireframe compact (doar conceptual; parantezele unghiulare sunt câmpuri)

```text
 NAZERA / Arhivă istorică     Restricted · Free-only     [STOP local]
 ┌─────────────────────┬───────────────────────────────────────────┐
 │ Consultare privată  │ Rezultat istoric sintetic                  │
 │ Atlas               │ Atlas / Same name                         │
 │ Same name           │ Istoric conversație: NEEXPORTAT           │
 │                     │ (NOT_EXPORTED)                            │
 │ [Vezi rezultatul]   │ Date de model, NU măsurători (measured=false)│
 │                     │ Autoritate operațională: NU               │
 │ Atașamente (4)      │                                           │
 │ curve.csv    [Citește]│ Rezultate la debitul maxim                │
 │ curve.svg    [Citește]│ Înălțime totală       <valoare> m          │
 │ report.md    [Citește]│ Putere hidraulică     <valoare> W          │
 │ verification.json    │ Putere la arbore      <valoare> W          │
 │             [Citește]│                                           │
 │                     │ Parametri verificați                      │
 │ [Închide]           │ <9 valori / unități din view>               │
 │                     │ Stare istorică: PAUSED_NO_FURTHER_DISPATCH │
 │                     │ 7 evenimente / 1 receipt · pași 1 / tool 1│
 │                     │ modele locale 0 / cloud 0                 │
 │                     │ 6 capturate la origine / 4 disponibile    │
 │                     │ Rețetă / instrument / SHA arhivă           │
 │                     │ Terminal separat: terminal.json · metadate│
 └─────────────────────┴───────────────────────────────────────────┘
```

Wireframe-ul arată **numai starea cu view pozitiv curent**; nu este conținut inițial, fixture de date sau rezultat de test. Numele de proiect/conversație și lista se golesc împreună cu view. Nu sunt linkuri către proiect/conversație live. „Vezi rezultatul” poate reapărea ca acțiune neutră după o citire reușită, doar pentru aceeași sesiune deschisă și curentă; nu afișează identitatea veche prin cache.

Păstrăm Graphite/Mint, tipografia, butoanele quiet/primary, separatoare discrete și ritmul NZ366. Prioritate vizuală pentru valori și unități, nu pentru ornament. Fără a treia coloană nouă: starea/usage/evidence compact sub rezultat, nu un panou de execuție. La lățime mică, aceeași ordine semantică într-o singură coloană, numele lungi se împachetează, STOP rămâne accesibil, fără scroll orizontal de pagină. Contrast, focus vizibil, tastatură, status anunțat, text și nu doar culoare pentru HOLD/STOP; la golire focus pe status sau STOP/Închide, niciodată pe un rând detașat. Acestea sunt criterii viitoare, nu măsurători vizuale.

## 4. Conținutul rezultatului, fără recomputare

Sursa unică este `reply.view` din comanda curentă pozitivă, nu fișiere vechi, date așteptate A/B, text de conversație, presupuneri ale utilizatorului sau calcul în prezentare. Folosim câmpurile HistoricalView, inclusiv `parameters`, `last`, `used`, `terminal`, `attachments`, și/sau metoda inertă `plain_text()`. Valorile zecimale verificate sunt stringuri; nu rotunjim, nu schimbăm scările și nu adăugăm unități la mărimile adimensionale.

- Titlu + proiect/conversație: din view; Atlas / Same name sunt valorile acceptate de contract, nu chei de acces. `history=NOT_EXPORTED` = „Istoric conversație neexportat”, NU „istoric gol”.
- `measured=false`, `operational_authority=false`, `execution=PAUSED_NO_FURTHER_DISPATCH`: afișate lângă rezultat ca limite istorice; PAUSED nu este statusul unui runtime actual sau o invitație la Resume.
- `last`: Înălțime totală (m), Putere hidraulică (W), Putere la arbore (W), toate la debitul maxim; nici grafic activ, extrapolare, recomandare echipament ori simulare nouă.
- `parameters` în ordinea contractului: Înălțime statică (m), Diametru interior (m), Lungime conductă (m), Factor de frecare Darcy (fără unitate), Sumă coeficienți K (fără unitate), Randament (fracție, nu %), Densitate (kg/m³), Debit maxim (m³/h), Puncte calculate (număr).
- `recipe`, `tool_label`, `package_label`: PUMP_SYSTEM_DEMAND_V1, calculator cerere pompă / prefix SHA-256 și prefix SHA-256 arhivă deja proiectate. Prefixul este etichetă, nu dovadă de custodie sau identificator de grant.
- `events` 7 / `receipts` 1; `used` pași 1, instrumente 1, modele locale 0, cloud 0. „Utilizare sintetică la origine”, nu buget disponibil, cost efectiv sau contor live. `captured_files` 6 la origine, `len(attachments)` 4 disponibile; nu promitem acces la celelalte fișiere.
- `terminal`: terminal.json separat, nume/dimensiune (eventual digest în detalii metadate); fără READ pentru terminal. `attachments` exact, în ordinea verificată: curve.csv, curve.svg, report.md, verification.json; nume și dimensiune în octeți din member, digest la confirmarea citirii. Nu listăm manifestul, nu extindem numele și nu oferim „alte fișiere”.

## 5. Prima utilizare și tranziții fail-closed

| Pas / stare de UI propusă | Operație existentă / condiție | Conținut și control |
|---|---|---|
| INDISPONIBIL (implicit) | Fără owner și permit exact / None | Numai mesaj HOLD; fără date sau acțiuni de acces. |
| GATA (host detached aprobat) | Hostul a furnizat instanță reală; nicio citire | Buton explicit OPEN. Nicio identitate, valoare sau rând înainte de răspuns. |
| SE VERIFICĂ | Click OPEN/RESULT/READ, o singură comandă; fără paralelism | Golește view/member/body vechi înainte de dispatch, status și STOP/Închide accesibile; nu afișa schelet cu valori. |
| REZULTAT ISTORIC | OPEN/RESULT pozitiv, scope actual, view prezent și numai view | Wireframe-ul de mai sus. RESULT pe click verifică din nou; nu folosește snapshot anterior. READ numai de pe rândurile curente, cu nume fix. |
| ATAȘAMENT CITIT | READ pozitiv, member + body, view=None, aceeași sesiune | Golește complet rezultatul și rail-ul anterior. Afișează doar „Atașament istoric verificat”, numele, octeții și digestul membrului curent. Body original rămâne separat la hostul de încredere; nu este afișat sau transferat în această primă prezentare. „Vezi rezultatul” = RESULT explicit proaspăt, nu Back din cache. |
| HOLD / context necunoscut | HOLD_ARCHIVE, răspuns incoerent/lipsă, eroare, expirare, owner drift, pierdere necunoscută | „Rezultat indisponibil.” Golește toate datele; nu păstra vechile rânduri, titlu, body, succes sau eroare brută. Dezactivează operațiile de date pentru prezentarea curentă; nu presupune că orice HOLD a setat latch-ul backend. Nicio reîncercare/reset. |
| STOP SOLICITAT | STOP explicit; latch-ul real al shelf-ului întâi, zero I/O/owner | Invalidează imediat prezentarea și respinge rezultatul în zbor; „STOP local solicitat. Rezultatul nu mai este disponibil.” numai pe confirmarea STOP_REQUESTED. Persistență / terminare: NOT_CLAIMED. La eșec: HOLD, fără confirmare falsă. |
| ÎNCHIS | CLOSE explicit | Golește tot, „Sesiune locală închisă.” numai pe CLOSED. Nu este cleanup al runtime-ului. Nicio redeschidere a instanței. |

Clickurile sunt numai intenții de prezentare; autoritatea vine exclusiv din owner + ReaderPermit reale, exact cum cere open_review. Fiecare intenție admisă cheamă o singură ArchiveReview.command cu OPEN/RESULT/READ(name fix)/STOP/CLOSE; nu cheamă direct shelf, nu creează permit, nu acceptă bytes/digest/path de la utilizator. STOP/CLOSE nu așteaptă comanda obișnuită. Înlocuiește snapshot-ul cu fiecare `reply.view` (None înseamnă gol); pentru READ, nu combina cu snapshot-ul precedent.

Prezentarea propusă trebuie să invalideze și să golească orice date/bytes la STOP/CLOSE, expirare, pierdere de owner/context, revocare cunoscută/necunoscută, schimb de instanță, ascundere sau ieșire; niciun răspuns tardiv (pozitiv sau negativ) nu poate repopula sesiunea invalidată. Fără cache, polling, prefetch, refresh implicit, retry, replay sau reset. Tratează eventualul HOLD după o suprapunere ca pierdere de încredere a prezentării. Un host real ar trebui să dovedească o graniță curentă de prezentare și semnal de invalidare; NZ584 nu oferă un getter de status continuu sau abonament la owner drift/expiry. Dacă aceste condiții nu pot fi observate sigur, **HOLD**, nu afișare persistentă speculativă; nu adăugăm aici un mecanism de observare sau read periodic. Nu promitem revocarea copiilor imuabile deja livrate unui host și nici atomicitate de livrare în afara procesului. STOP-ul local nu este STOP-ul global al produsului.

## 6. Incrementul minim și criterii de acceptare ulterioare

Designul recomandă o singură prezentare read-only, rezultatul primul și patru acțiuni explicite de atașament; reutilizare vizuală, NU integrare sau reutilizare a rutelor de proiect/preview/import. Pentru acest increment nu există preview de body: nici SVG inline/imagine, HTML, Markdown activ, editor, link, download, export, clipboard, conversie, extragere în fișier, generic picker/drag-drop sau selectare path. Conservă bytes originali separat conform NZ584, fără a înlocui cu bytes sintetici sau reserializa în scop de delivery. Orice viitoare redare literală limitată a unui body cere contract și review separat. Rezultatul central este util fără citirea niciunui atașament.

Criterii viitoare (neexecutate aici):
1. Default fără owner/permit și acces direct CLI: numai HOLD, zero date și zero autoritate. Cu host valid: OPEN explicit, fără prefetch; exact view verified, cele 9+3 valori/unități, limitele și contoarele.
2. Două pachete cu același Atlas/Same name rămân distincte prin permit/pin reale, nu prin nume; nici A în B, nici valori așteptate hardcodate. Fresh RESULT reflectă numai reply-ul real.
3. Patru și numai patru rânduri; terminal separat; READ unul câte unul, view=None, body byte-identic la host, fără render/extract. Nume necunoscut/terminal/path/READ anterior OPEN → HOLD, fără date.
4. STOP în zbor, CLOSE, expirare, owner drift, context pierdut/necunoscut și răspuns tardiv: golire, niciun view/body vechi, fără retry/reset. STOP latch-first, no I/O/owner, persistence/termination NOT_CLAIMED; testarea hostului trebuie să probeze invalidarea prezentării, nu doar refuzul următorului read.
5. Tab/focus, copy românesc, nume lungi, unități lizibile, ecran îngust și STOP accesibil; fără navigare live, input de cale, grant ori affordance de rulare/restaurare.
6. Verificarea independentă pe material autorizat separat rămâne necesară; nu substituim probe de fixture sau wireframe pentru o citire reală retained ori teste de browser/native.

## 7. Gates și limite

Free-only / Restricted / Learning OFF / Decision2 OFF / Capture OFF; I6 UNKNOWN/HOLD NO_REPLAY; B467 HOLD; selected journal projection, CLE admission și promotion/use rămân HOLD. Păstrăm NZ584 `HOLD_RETAINED_EXTERNAL_REVIEW_ACCEPTANCE` și `HOLD_RUNTIME_RESTORE`; nicio promovare prin acest document. Fără client, API de produs, browser/native/live, runtime, DB, model, producer, payment, CI, merge sau main. Doar citire statică de surse la baseline și propunere documentară; teste de produs, măsurători UI, retained external A/B review **NOT_RUN**. Deciziile de layout, copy și confirmarea metadata-only după READ sunt recomandări NZ587, nu capabilități existente ori autorizări. Review arhitectură/securitate/coordonator înaintea oricărei implementări.
