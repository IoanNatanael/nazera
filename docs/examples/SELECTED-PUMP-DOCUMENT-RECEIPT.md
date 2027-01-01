# NZ831 — receipt privat de prezentare PUMP, fără export

Candidat izolat: `project_pump_document_receipt.prepare(capture, scope,
format, template_id, current)` acceptă exclusiv captura existentă
`project_pump_ready_history_http.Capture` pentru rezultat terminal fără
atașament, exact triplet proiect/conversație/misiune, owner/permit/current
existent. Noul cod nu emite permise, nu creează rute, nu scrie fișiere și
nu dispune execuție. PDF este explicit HOLD în această etapă: calificarea
comună a rendererului PDF și a verificatorului compound pentru acest host
nu este demonstrată. DOCX folosește cele 8 stiluri neutre fixe.

Reutilizează `_proof` și validatorul terminal `encoded` înainte și după
randare; valorile exacte din terminal (head_m, hydraulic_w, shaft_w) sunt
prezentate cu unități m/W/W și statut MODEL_ASSUMPTIONS_NOT_MEASURED,
fără concluzii fizice. Reconstituie containerul ZIP canonic din părțile logice ordonate și cere
egalitate integrală de octeți (inclusiv antetele local/central/EOCD).
Verifică pachetul ZIP strict și părțile OOXML exacte
ale generatorului de încredere, textul extras în ordine, metadata/relatii
interne; scanare existentă a secretelor pe câmpuri logice înainte/după,
XML decodat și octeții pachetului. Nu este scanner generic al binarelor.

Receipt-ul intern leagă scope, SHA terminal, format, stil, SHA și dimensiune
octeți; operational_authority și export_authority sunt ambele false.
Fără schimbarea export_guard: descărcarea PDF/DOCX rămâne refuzată în
produs. STOP, derivă, secret sau validare incertă => HOLD fără artefact.

Testele trebuie rulate în checkout temporar cu ambele fișiere sursă
pinned PUMP exact read-only (fără biți write): pump_curve.py și
docs/examples/nz533-pump-engineering/pump_curve.py, conform
pump_delivery_fixture._read; nu repin, nu modificare de conținut.
Nu există fișiere sau date private reale.
