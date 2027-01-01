# NZ785 • Analiză offline a telemetriei unei descărcări

`battery_telemetry.analyze_csv_bytes(raw)` acceptă exclusiv bytes deja obținuți
prin o sursă independent autorizată. Modulul nu citește fișiere, nu scrie, nu
exportă, nu controlează hardware și nu admite nicio misiune. Importul de CSV
în produs rămâne HOLD conform protecției R2 existente; nu se schimbă extensii
și nu se ocolește această protecție.

Schema exactă este `Timp_sec,Tensiune_V,Curent_A,Putere_W,Ah,Wh,Status`.
UTF-8 strict fără BOM, LF sau CRLF uniform, terminator final opțional, minimum
2 rânduri, maximum 4.096 rânduri / 64 KiB / 256 caractere per rând (limita versiunii 1 este
aliniată citirii scoped existente). Numere
zecimale nenegative (punct, până la 12 cifre întregi și 9 fracționare), fără
spații, citate, formule, exponenți, valori infinite. Timp strict crescător,
contoare Ah/Wh nedescrescătoare. Etichetele Status acceptate sunt exact
DESCARCARE, DESCĂRCARE, DISCHARGE, DISCHARGING, RUNNING, STOPPED, OPRIT, OK,
TEST, AVERTIZARE. TEST și AVERTIZARE reprezintă etichete generice de observație
normală/de avertizare în jurnal; nu sunt instrucțiuni sau stări fizice.
Acestea sunt etichete de format, nu dovadă a regimului fizic. Un alt format,
status sau reset de contor produce refuz complet; fără adaptare automată.

Rezultatul tipizat `Report` folosește fracții exacte în unitățile indicate:
interval observat, număr de probe, intervale de eșantionare min/max/medie,
min/max V/A/W, integrală trapezoidală a curentului (Ah) și a **puterii raportate**
(Wh), contoare inițiale/finale și diferențele pe același domeniu. Integrarea
nu presupune pornirea la secunda zero, extrapolare între date lipsă în afara
domeniului sau calcul automat al V×I. În intervalele dintre probe, trapezele
reprezintă interpolare liniară; golurile mari scad valoarea empirică.
Contoarele pot diferi de integrale; nicio egalitate nu se presupune. Invalid
returnează numai cod și eventual număr de rând, fără conținut sursă.

Verificare sintetică independentă: trei probe cu intervale 60s/120s, aria
calculată separat dreptunghi + triunghi. Testele verifică și fracții exacte,
zero, domenii, reset, ordinea temporală, limite, injecții și refuz complet.
Niciun rezultat pe un jurnal real nu este revendicat. Autonomia, capacitatea
sau sănătatea bateriei nu sunt inferate. Următorul pas: după confirmarea
metadatelor de măsură și alegerea unei căi private aprobate, analiza bytes
reali numai local, cu raportul numeric și validarea independentă pe intervale
selectate; fără date personale în Git.

## Raport și grafic inert (NZ789)

`battery_telemetry_report.build_analysis_report(raw)` reutilizează o singură
parcurgere strictă a parserului NZ785. Pentru date invalide întoarce doar
`Invalid`, fără hash sau artefacte. Pentru date valide oferă `AnalysisReport`:
SHA-256 al octeților, aceleași valori tipizate exacte, raport Markdown în
română (≤8 KiB UTF-8) și SVG autonom (≤128 KiB UTF-8). Nu persistă date.

Cele trei panouri arată tensiune V, curent A și energie Wh: integrala cumulată
a puterii raportate și diferența cumulată a contorului, ambele de la prima
probă observată. Poziția X folosește timpul real al probelor (inclusiv start
nenul, intervale neregulate); coordonatele sunt rotunjite la pixeli. Raportul
numeric păstrează fracțiile exacte. Etichetele axelor marcate ~ sunt
aproximative. La peste 512 probe se reprezintă cel mult 512 probe, alese
determinist după indice, păstrând capetele și extremele globale V/A; aceasta
nu reprezintă fiecare variație dintre probe.

SVG conține numai elemente grafice statice și coordonate/valori validate;
namespace-ul XML standard nu e o resursă externă. Fără scripturi, linkuri,
HTML, evenimente, text brut sursă, rețea ori I/O. Nicio activare de produs.

Dacă este prezentă eticheta fixă AVERTIZARE, raportul tipizat păstrează timpul
primei observații; textul și cele trei panouri îl arată prin marcaj dedicat.
Aceasta nu reprezintă un prag, o protecție sau o stare fizică demonstrată.
Fracțiile nefinite zecimal au și aproximarea explicită la 6 zecimale.
