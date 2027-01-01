# NZ815 / D3 — registru Excel editabil offline (candidat izolat)

`document_xlsx_report.build_xlsx(WorkbookReport(summary, columns, rows))`
utilizează același `Report` tipizat și validator D1 pentru foaia **Rezumat**.
Nu importă și nu invocă ReportLab, nu presupune date verificate. Foaia
**Date** conține valori explicit tipizate prin `Column(label, unit, kind)`
cu kind exact NUMBER sau TEXT; rânduri tuple, fără deducere numerică din
șiruri. Etichetele și unitățile sunt explicite, antetele și coloanele sunt
formatate, primele două rânduri sunt înghețate în Date. Antetele afișate
expandate trebuie să fie unice (fără diferențe doar de caz/spații exterioare),
iar prefixul Sursă exactă: este rezervat generatorului.

NUMBER acceptă numai întregi și fracții exacte `fractions.Fraction` (nu
float, bool, NaN, Inf, șiruri). Magnitudine ≤10^12, numărător/numitor ≤128
biți. Pentru fiecare astfel de coloană sunt create două celule: număr nativ
Excel (proiecție zecimală la 15 cifre semnificative, half-even, apoi
posibilă aproximare binară de editor; contextul zecimal are toate câmpurile,
flagurile și trapurile fixate, independent de DefaultContext), și text complet exact al sursei
(întreg/fracție). Coloana exactă este statică, nu o formulă; dacă se
editează valoarea numerică, sursa exactă trebuie reconciliată separat.
Nicio inferență sau conversie de unități.

TEXT este literal `inlineStr`: inclusiv prefixele =, +, -, @ și fragmentele
asemănătoare formulelor/markup-ului. Nu există construcție de formule,
linkuri, relații externe sau evaluare. Textul este escapat în XML, nu
selectează atribute, părți, formule ori relații. Atenție: dacă un utilizator
reintroduce manual acel text ca formulă după export, comportamentul
editorului nu este controlat de acest generator. Formulele tipizate
calificate rămân o etapă separată.

Limite: max. 8 coloane de intrare / 512 rânduri / 256 caractere per celulă,
64 Ki caractere date (inclusiv perechea numerică/exactă), rezumat conform
limitelor D1 (16.000 caractere), Unicode NFC fără controale/separatori
speciali, 1 MiB pachet. Șapte părți XML fixe în ZIP stocat, relații interne
fixe, ordine/timp/metadate deterministe. Rezultat `XlsxResult(xlsx, sha256)`
sau `Refused` cod fix. Nu există fișiere externe, macro-uri, linkuri,
atașamente, imagini, diagrame, formule sau template-uri. Nu se deschid ori
scriu fișiere, nu se pornesc procese, niciun provider; numai stdlib.

Validare sintetică independentă: openpyxl 3.1.5 (numai test, deja instalat)
deschide, verifică celule numerice/text și editare/salvare/redeschidere.
XML/ZIP și relațiile fixe sunt verificate, precizia și limitele sunt
testate, inclusiv șiruri ostile care rămân text. Previzualizare sintetică
LibreOffice bundled cu profil temporar privat, A4 pentru Rezumat și
landscape pentru Date; documentul editabil poate fi rearanjat de aplicația
de calcul tabelar, nu calificăm printul pentru orice volum sau Excel/Windows.

**Nu este activat în produs.** Nicio telemetrie reală/client, export
autorizat, director de proiect, provider ori execuție nu este implicită.
Graficele și formulele calificate sunt amânate.
