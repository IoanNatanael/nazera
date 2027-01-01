# NZ810 / D2 — raport Word editabil offline (candidat izolat)

`document_docx_report.build_docx(Report(...))` utilizează exact intrarea
tipizată și validarea existentă D1 (`Report`, `Section`, `Metric` din
`document_pdf_report`). Nu apelează rendererul PDF și nu importă ReportLab.
Implicit, fără grafice, nu apelează niciun renderer.
Nu validează în locul operatorului adevărul măsurătorilor sau al surselor.

Rezultatul este `DocxResult(docx: bytes, sha256: str)` sau `Refused` cu un
cod fix. Limitele textului rămân cele D1 (16.000 caractere, max. 12 secțiuni,
64 mărimi cu valori și unități explicite, 12 limitări); paginarea este
realizată de editor, nu este o valoare declarată de generator. Pachetul
DOCX are cel mult 512 KiB. Șapte părți XML fixe în ZIP necomprimat, ordine,
timp și metadate deterministe.

- Pagina A4, portret, margini 20 mm, stiluri native pentru titlu, subtitlu,
  Heading 1, text și tabel; font Times New Roman declarat (nu încorporat).
- Tabel editabil cu antet contrastant repetat, coloane de mărime/valoare/
  unitate, rânduri nedespicate și aliniere la început; capitole de ipoteze,
  limitări și sursă. Antet și subsol cu unicul câmp fix PAGE (valoare
  recalculată la paginare de editor).
- Textul utilizatorului este exclusiv conținut XML escapat, niciodată XML
  arbitrar, atribut, nume de fișier, relație sau instrucțiune de câmp.
  Fără macro-uri, linkuri, relații externe, obiecte, șabloane, resurse,
  atașamente sau fișiere externe. Nu scrie/citește fișiere de date, nu
  lansează procese și nu are dependențe opționale de documente.

Verificare sintetică independentă: ZIP/XML și lista exactă de relații,
diacritice românești, editarea titlului și a celulei prin python-docx 1.2.0
(instalat deja, numai pentru test), refuzuri înainte de împachetare și
limite. Nu este necesar python-docx pentru generator. Redare vizuală
sintetică în LibreOffice bundled, profil temporar privat: raport scurt de
o pagină și raport lung de cinci pagini, inclusiv antet de tabel repetat și
numere de pagină. Nu califică Microsoft Word / Windows, nici nu promite
aceeași paginare în alte editoare.

**Nu este activat în produs.** Graficele DOCX native/editabile rămân amânate; graficele raster statice sunt disponibile opțional în candidatul de mai jos. Nu presupune export sau partajare autorizată,
director de proiect, client, model ori execuție. Următorul pas distinct:
integrarea autorizată la date tipizate verificate și controlul livrării.

## NZ928 — grafice științifice raster opționale

`build_docx(report, charts=(chart,), template_id="technical")` acceptă exclusiv
1–3 obiecte `document_pdf_report.LineChart` într-un tuplu tipizat. Tuplul gol
păstrează exact octeții istorici pentru toate cele opt stiluri și implicit.
Validarea întregii intrări are loc înainte de randare. Singurul producător
este `document_png_chart.build_png`, pe host-ul managed local calificat NZ868;
se reutilizează verificarea strictă a PNG din D3 PPTX (dimensiune/hash,
IHDR/IDAT/IEND, CRC, flux zlib RGB canonic cu plafon). Nicio imagine aleasă
de apelant, cale, relație externă sau fallback. În afara host-ului calificat,
cererea cu grafic este refuzată (fără document parțial). Fără grafice, nu se
apelează rendererul și pachetul rămâne independent de bibliotecile de randare.

Graficele apar între tabelul valorilor și ipoteze într-o secțiune Grafice,
ca imagini interne 14:9 centrate, cu legendă/axe/titlu din raster. Textul și
tabelele Word rămân editabile; datele imaginii nu sunt editabile. Limita totală
este 512 KiB + 3 MiB doar când există grafice; maxim 3 PNG de câte 1 MiB.
Numele și ID-urile relațiilor sunt fixe, unic determinate de indexul imaginii.
Nu se creează/scriu fișiere sau pornesc procese în generator. Verificarea
sintetică independentă include deschidere/editare/salvare/redeschidere cu
python-docx, PNG-uri efective pe host-ul calificat, relații interne exacte,
compatibilitate și refuzuri. Nicio calificare Windows/Word, activare în aplicație
sau autorizare de export.
