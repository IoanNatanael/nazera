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
