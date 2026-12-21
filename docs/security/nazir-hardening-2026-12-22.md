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
