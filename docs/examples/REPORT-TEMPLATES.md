# NZ825 — stiluri profesionale neutre PDF și Word

Apel explicit: `document_pdf_report.build_pdf(report, template_id="classic")`
sau `document_docx_report.build_docx(report, template_id="classic")`.
Pentru PDF, opțiunea existentă `charts=(...)` este independentă de stil.
Word păstrează textul și tabelele editabile; în host-ul local calificat
`charts=(...)` permite opțional grafice raster statice (NZ928), nu grafice
Word native/editabile.

| ID fix | Prezentare |
|---|---|
| classic | academic serif, alb/gri, reguli subțiri și corp mai generos |
| minimal_print | monocrom, fără bare umplute, reguli pentru tipar |
| technical | titluri ruginii, tabel contrastant |
| sidebar | accent teal lateral PDF; bordură nativă pe antet și titluri Word |
| executive | bleumarin, ierarhie și spațiere generoase |
| audit | violet/gri discret, tabel deschis, prezentare sobră |
| modern_editorial | slate cald, tonuri crem, titlu mai amplu |
| compact_engineering | spațiere densă, etichete și tabel lizibile |

Toate presetările explicite sunt neutre: antet generic RAPORT TEHNIC,
număr de pagină, fără etichetă vizibilă NAZERA/AI furnizată de renderer.
Titlul metadata provine din titlul efectiv, autorul este gol; nu se
atribuie un autor. Conținutul furnizat de apelant nu este cenzurat sau
modificat: dacă include o denumire comercială, aceasta rămâne textul său.
Opțiunea absentă sau `None` păstrează **exact** octeții/formatul istoric,
inclusiv brandingul istoric; pentru raport neutru selectați explicit un ID.

Registru fix immutable, fără șabloane externe, încărcare de fișiere,
markup/CSS arbitrar, font ales de apelant, relații externe sau noi granturi.
ID necunoscut este refuzat înainte de renderer/ZIP. Aceleași limite și
validări ale raportului, diagramei PDF și DOCX; stilul nu schimbă valorile,
ipotezele sau sursele. A4 și marginile existente păstrate. Word folosește
stiluri native, font declarat (Times New Roman/Calibri; nu încorporat).

PDF rămâne în host-ul Linux izolat calificat NZ803. Numai pentru classic
există fontul serif Noto Serif, licență
SIL OFL-1.1 conform notei locale Noto, verificat exact:
- NotoSerif Regular: `9d7583b7dc9e812afd32a14280c5cac3160012efe50c8d08938f4fea266ff67f`
- NotoSerif Bold: `0af0ff2be8f84910fb21ec5fe1b6b7395e3073250502a334baf6ca2f860c88fe`

Fonturile fixe din D1 rămân neschimbate; pentru classic se citește și
perechea serif din locațiile locale fixe, verificată înainte de
înregistrare. Absența/diferența refuză explicit classic, fără fallback.
Nu instalăm fonturi și nu calificăm alte host-uri/Windows sau Word.

Validare sintetică: toate 8 ID-uri PDF și DOCX, diacritice, metadata,
valori, tabele, relații interne, diagrame PDF, refuzuri, octeți legacy
identici, cazuri multipagină. Previzualizare Poppler/LibreOffice locală
pentru toate presetările și cazurile classic/sidebar lungi. Nu există
date reale de client. **Nicio activare în produs**, nici formular de
selectare vizuală atașat încă; acesta este selectorul codului izolat.
