# NZ795 / D1 — export PDF tehnic offline (candidat izolat)

`document_pdf_report.build_pdf(Report(...))` produce numai octeți PDF A4,
număr de pagini și SHA-256, sau `Refused` cu un cod fix. Nu este rută de
produs și nu creează, deschide sau partajează fișiere. Nu presupune că datele
au fost verificate; apelantul autorizat furnizează text, valori, unități,
notă de sursă și ipoteze/limitări. Nu există șabloane HTML, imagini,
atașamente, linkuri, comenzi, furnizori, permisiuni de export sau acces
implicit la jurnalul proiectului. Textul este desenat literal, fără parser
markup; URL-urile uzuale sunt refuzate. Niciun path nu poate fi transmis ca
resursă. Eventualele șiruri tehnice asemănătoare unei căi rămân text literal.

Structură: titlu/subtitlu, 1–12 secțiuni de paragrafe, 1–64 mărimi cu valori
și unități explicite (text), 1–12 limitări, nota sursei. NFC Unicode fără
caractere de control/separatori speciali, glyph-uri verificate în ambele
fonturi, ≤16.000 caractere, ≤20 pagini, PDF ≤1 MiB. Rânduri și paragrafe
împachetate după lățimea reală a glyph-urilor, titluri ierarhizate, antet,
subsol și numerotare; antetul tabelului se repetă. Nu se inventează grafice,
valori, rezultate sau surse. Nu se interpretează valori ori unități ca
formule; textul pretinde numai ce furnizează apelantul.

Dependență opțională verificată: ReportLab **4.4.10**. Fonturile locale Noto
Sans Regular și Bold existente, identificate în metadatele locale de font
și nota de licență `/usr/share/doc/fonts-noto-core/copyright` (Google Inc.,
Google LLC., SIL OFL-1.1; licența nu se extinde la documente create cu
fontul). Nu redistribuim sursele fontului și nu instalăm nimic. Sunt
acceptați exclusiv octeții cu hashurile:
- Regular: `89c3c497f618fdaa0b2d1e98fef93582f28c71debd2c4a8cdf41f190ced2909d`
- Bold: `e83493c945848ecd4a9ad0f6d19164541a0d3e23a9c952304a00a46e00272ac5`

**Host D1 explicit calificat (NZ803):** exclusiv runtime Python 3.12
gestionat pe Linux, pornit cu `-I -S -B`, fără inițializare site sau căi de
import arbitrare. Apelantul independent încarcă modulul de produs verificat,
apoi elimină calea proiectului și adaugă numai directorul site-packages
fix al runtime-ului. HOME trebuie să fie director temporar privat (mod 0700,
proprietar curent, cale canonică sub /tmp); fără variabile RL_ sau module
ReportLab deja încărcate la prima utilizare. Codul verifică exact aceste
condiții înainte de primul import ReportLab. Nu este suportat procesul
obișnuit LocalServer, un interpreter Windows sau o instanță cu pluginuri.

ReportLab 4.4.10 caută și poate executa configurări din
`reportlab.local_rl_settings`, `reportlab_settings`, `~/.reportlab_settings`
și extensii din `reportlab.local_rl_mods`, `reportlab_mods`,
`~/.reportlab_mods`. D1 refuză prezența lor prin verificarea metadatelor
lstat/spec înainte de import; nu citește conținutul lor, nu modifică HOME,
nu schimbă importatorii globali și nu lansează procese. Verifică și
identitatea modulelor deja încărcate de această invocare calificată la
apelurile ulterioare. Host-ul trebuie să serializeze schimbările de mediu și
să păstreze runtime-ul de încredere nemodificat: nu pretindem izolare față de
cod ostil din același proces sau mutații concurente de filesystem.

Randarea utilizează bibliotecile locale de Python/ReportLab și fonturi:
importurile și inițializarea ReportLab implică propriile citiri/verificări
de dependențe și de locații standard; nu sunt literalmente doar două
citiri de font. Cele două fișiere de font acceptate sunt citite limitat,
cu verificare SHA înaintea înregistrării. Registrul intern este protejat
pentru apelurile acestui modul. Absența, versiunea diferită, configurația
ambientală, host necalificat, fontul nepotrivit, glyph lipsă sau limitele
produc refuz, fără fallback. Niciun input nu selectează un fișier sau un
modul. Nu instalați sau activați implicit această dependență.

Validarea controlată în acest host folosește un HOME temporar privat și
interpreterul fix, cu importul fișierelor de test verificate înainte de
restaurarea exactă a căii standard + site-packages. Exemplele nu sunt un
runner generic de fișiere sau comenzi. Testele injectează numai config-uri și
module sintetice cu sentinelă, demonstrând refuzul fără executare.

Validare sintetică: pypdf verifică textul românesc, paginile A4, numerotarea,
obiectele PDF inactive, reproducibilitatea octeților și refuzurile; Poppler
extrage textul cu diacritice și redă paginile pentru control vizual. Nicio
probă reală de client nu a fost utilizată. Următorul pas separat este
integrarea autorizată la o sursă tipizată verificată + control independent
al livrării/exportului; acest candidat nu schimbă niciun grant.

## NZ806 — grafice vectoriale opționale (D1)

`build_pdf(report, charts=(LineChart(...),))` adaugă între tabel și limitări
cel mult trei grafice liniare, cu maximum două serii fiecare și **512 puncte
în total pe grafic**. Tipuri exacte: `LineChart(title, x_label, x_unit,
y_label, y_unit, series)`, `ChartSeries(label, points)`,
`ChartPoint(x, y)`. Numere întregi sau `fractions.Fraction` (nu float,
bool, NaN/Inf), magnitudine ≤10^12, numărător/numitor ≤128 biți, timp/axa X
strict crescătoare în fiecare serie, minimum două puncte. Unitățile sunt
text explicit al apelantului; nu se fac conversii sau comparații fizice.
Validarea textului și a limitelor este înainte de renderer.

Axe comune pentru seriile aceluiași grafic, scalare exactă rațională înainte
de conversia coordonatelor normalizate în puncte PDF; domeniul plat Y este
centrat și etichetat o dată. Etichetele axelor marcate ~ sunt aproximative,
sub grafic sunt limitele raționale exacte. Legături liniare între probe,
nu interpolare fizică demonstrată. Legendele folosesc culori și linie
continuă/punctată. Graficul nu conține SVG, imagini, fișiere externe,
activitate sau comenzi. Nu acceptă markup executabil sau căi de resurse.

Opțiunea absentă sau `charts=()` păstrează octeții PDF anteriori. Aceleași
limite de pagini/octet, același host strict NZ803 și aceleași refuzuri.
Validarea sintetică verifică geometria efectivă din stream-ul PDF,
distanța neregulată X, axe comune, zero/flat, fracții și domenii înguste,
limite și obiecte PDF inactive. Niciun jurnal sau grafic real de client.
