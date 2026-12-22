# Audit defensiv NAZERA — jurnal de remediere

Bază fixată: `8c3ff4aa1ddfb8f73ca6b10015670cd930f0924b`. Branch de lucru separat. Fără promovare, schimbare de politică, M130, probe native sau credențiale reale.

| ID | Constatare și sursă | Prag de acceptare |
|---|---|---|
| NAZIR-H01 | Frontiera operatorului HTTP depinde de faptul că accesul local este de încredere. `app.py:51–63,145–157,199–230`. Accesul efectiv al unui agent Restricted nu este demonstrat. | Sesiune privilegiată inițiată explicit de operator; separarea acțiunilor privilegiate de clientul local neautorizat. Deschis. |
| NAZIR-H02 | STOP prin UI împarte sloturile serverului; watcherul local este independent. `app.py:66–108,199–222`, `execution_authority.py:319–325`. | Termen total de citire și canal de control independent, cu limite măsurate. Deschis. |
| NAZIR-H03 | Citirea sursei în publicarea rezultatelor de simulare nu reutiliza fixarea directoarelor părinte. `engineering_execution.py:89–141`, `safe_artifacts.py:34–118`. Ieșirea din director pe Windows nu este demonstrată. | Cititor comun cu directoare verificate și ținute deschise; aceiași octeți în artefact și manifest; nicio publicare la refuz din cititor. Prima corecție focalizată. |

## Dovadă pentru prima corecție

Pe copia cloud Linux, 4/4 teste focalizate au trecut: manifest și octeți, snapshot cu digest, lipsa publicării la refuz și respectarea plafonului. Au fost rulate funcțiile de fișiere ale celor două module modificate în directoare temporare; dependențele de runtime și verificarea credențialelor au fost simulate. Nu a fost rulat serverul, nu au fost lansate simulatoare și nu s-a făcut o probă Windows. Verificarea nativă Windows rămâne `NOT_RUN`. Nu se atribuie PASS domeniului H01 sau H02.

Ordinea de lucru: H03, ca refactor mic fără schimbarea politicii; apoi proiectarea separării operatorului (H01), urmată de disponibilitatea STOP din UI (H02). Nu este un verdict de acceptare pentru producție.

## Completare: cinci constatări din revizia statică

Revizie: `3203e23dbbe00adc5bb83e91c4a69f3691fa70a1`. Tabelul descrie controale lipsă sau insuficiente observate în cod, nu incidente, acces neautorizat demonstrat ori rezultate ale unor probe live. Criteriile de mai jos sunt propuneri de remediere, nu schimbări de politică aprobate. Niciuna dintre cele cinci constatări nu este închisă de H03.

| ID | Control de întărit | Criteriu propus de acceptare |
|---|---|---|
| NAZIR-H04 | Cercetare Crossref: permisiunea de cercetare publică nu separă suficient datele publice de conținutul clasificat local. | Autorizația de rețea și cea de divulgare sunt separate; conținutul local nu poate fi transmis fără acord explicit pentru misiune și destinație. |
| NAZIR-H05 | Consilier Gemini: în interfața clasică, planificarea în cloud este selectată implicit când devine disponibilă; avertismentul din interfață nu substituie acordul pentru misiune. Constatarea nu se aplică implicit tuturor fluxurilor. | Planificare locală implicită; serverul cere acord explicit înainte de trimiterea obiectivului. |
| NAZIR-H06 | Integritatea răspunsurilor HTTP: cititorul comun nu confirmă în toate cazurile lungimea integrală declarată. Verificarea strictă a inventarului local nu dovedește același contract pentru cititorul comun. | Răspunsurile incomplete sunt respinse; limitele de dimensiune și timp rămân aplicate. |
| NAZIR-H07 | Proveniența dovezilor: verificarea față de manifest nu confirmă independent că fișierul aparține execuției finalizate din registru. Distinct de H03, care privește citirea sursei. | Publicarea și descărcarea verifică legătura dintre artefact, amprentă și execuția finalizată; o proveniență neconfirmată nu este marcată ca validă. |
| NAZIR-H08 | Acoperirea review-ului: când este cerută revizuirea, criteriul de finalizare verifică referințele, dar nu stabilește dacă materialul efectiv văzut de reviewer acoperă afirmația. | O afirmație fără suport suficient în materialul examinat rămâne nevalidată; jurnalul păstrează ce a primit reviewerul. |

**Ordine propusă pentru constatările deschise:** consimțământul pentru egress (H04/H05), frontiera operatorului și disponibilitatea STOP (H01/H02), apoi integritatea transportului și a dovezilor (H06–H08). H03 rămâne o corecție de branch verificată focalizat pe Linux, nu o calificare Windows. Ipotezele istorice neconfirmate pe revizia de mai sus nu sunt incluse ca defecte actuale. Nu au fost rulate probe noi pentru această completare.
