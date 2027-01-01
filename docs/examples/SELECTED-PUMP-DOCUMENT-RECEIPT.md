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

NZ873: XLSX și PPTX acceptă numai `template_id="classic"` (stilul neutru
implicit propriu generatorului, nu celelalte presetări PDF/DOCX), fără
grafice. XLSX păstrează rezumatul exact și o linie de date cu trei celule
numerice native, unități m/W/W și coloane pereche cu fracția reprezentării
zecimale terminale originale; proiecția Excel este rotunjită determinist la
15 cifre semnificative, nu măsurătoare fizică. PPTX are cinci slide-uri
editabile, inclusiv tabelul nativ cu exact valorile terminale, unități,
sursă și limitări. Verificarea reconstruiește bytes canonice din părți XML
fixe, înainte de orice parser ZIP, verifică explicit semantica și relațiile
interne fără media/active/externe, și scanează câmpurile logice (inclusiv
textul reunit după wrap), XML și bytes brute. Nu este scanner generic.
Nicio schimbare de export, permise, rute, START sau autoritate; orice
format/stil/valoare/STOP/derivă/secret incompatibil => HOLD.

NZ881: `revalidate(c, prior, current)` accepts only an exact, bounded `PresentationReceipt` as untrusted comparison data (both authority flags false). It re-prepares the exact selected protected Capture, canonical format and decoded/logical secret scan, compares every primitive field and byte, then makes the final external current check and repeats the protected preparation with only the exact live pin predicate, without another caller callback after final readback. Any scope, terminal, artifact, format/style, hash, byte, STOP or secret drift yields HOLD. The returned receipt is freshly generated and non-authoritative; no release, export, route, file or storage operation is added.

NZ881-R1: after the final protected proof and external current observation, re-scan the exact validated terminal, logical fields and compound bytes with only a live local pin predicate. This catches a newly registered secret during the independent owner observation; no external current/owner callback follows that scan.
