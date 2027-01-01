# NZ831 — receipt privat de prezentare PUMP, fără export

Candidat izolat (NZ831 / NZ834): `project_pump_document_receipt.prepare(capture, scope,
format, template_id, current)` acceptă exclusiv captura existentă
`project_pump_ready_history_http.Capture` pentru rezultat terminal fără
atașament, exact triplet proiect/conversație/misiune, owner/permit/current
existent. Noul cod nu emite permise, nu creează rute, nu scrie fișiere și
nu dispune execuție. PDF și DOCX folosesc cele 8 stiluri neutre fixe. PDF rămâne HOLD în orice
host necalificat; testul pozitiv comun este exclusiv host Linux izolat D1,
cu modulele fixture-ului de încredere încărcate înainte de eliminarea
căilor proiectului, fără modificare a calificării sau rută produs.

Reutilizează `_proof` și validatorul terminal `encoded` înainte și după
randare; valorile exacte din terminal (head_m, hydraulic_w, shaft_w) sunt
prezentate cu unități m/W/W și statut MODEL_ASSUMPTIONS_NOT_MEASURED,
fără concluzii fizice. Reconstituie containerul ZIP canonic din părțile logice ordonate și cere
egalitate integrală de octeți (inclusiv antetele local/central/EOCD).
Verifică pachetul ZIP strict și părțile OOXML exacte
ale generatorului de încredere, textul extras în ordine, metadata/relatii
interne; scanare existentă a secretelor pe câmpuri logice înainte/după,
XML decodat și octeții pachetului. Nu este scanner generic al binarelor.

PDF: o singură pagină A4 fără grafice pentru acest raport fix; înainte de
parser, randarea deterministă originală este repetată și cere egalitate
integrală de octeți. Numai pypdf 6.21.4 din locația fixă a host-ului curat,
fără parser preîncărcat arbitrar; verificare strictă a catalogului/paginii/
metadata, text logic în ordinea desenării (inclusiv valori și unități),
obiecte inactive și fluxuri decodate numai ASCII85/Flate, cu limite de
obiecte/adâncime/4 MiB date scanate. Niciun PDF arbitrar nu este acceptat.
Refuz la parser/host/lipsește ori diferă orice probă. Host-ul cooperează
și serializează schimbările; fără garanție de sandbox împotriva codului
ostil în același proces.

Receipt-ul intern leagă scope, SHA terminal, format, stil, SHA și dimensiune
octeți; operational_authority și export_authority sunt ambele false.
Fără schimbarea export_guard: descărcarea PDF/DOCX rămâne refuzată în
produs. STOP, derivă, secret sau validare incertă => HOLD fără artefact.

Testele trebuie rulate în checkout temporar cu ambele fișiere sursă
pinned PUMP exact read-only (fără biți write): pump_curve.py și
docs/examples/nz533-pump-engineering/pump_curve.py, conform
pump_delivery_fixture._read; nu repin, nu modificare de conținut.
Nu există fișiere sau date private reale.
