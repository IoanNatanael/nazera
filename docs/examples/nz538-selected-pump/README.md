# Rezultate hidraulice selectate, captură istorică sintetică

Cele opt fișiere sunt octeții efectiv returnați de citirea istorică protejată după două execuții noi, distincte, ale rețetei locale deterministe. Nu sunt copii preluate din exemplul precedent și nu au fost regenerate în timpul citirii.

| Caz | Diametru | Debit maxim | Puncte | H la debit maxim | Putere hidraulică | Putere la arbore |
|---|---:|---:|---:|---:|---:|---:|
| [A](a/report.md) | 25 mm | 2 m³/h | 5 | 10.2849896312 m | 55.9410871032 W | 86.063210928 W |
| [B](b/report.md) | 32 mm | 2 m³/h | 5 | 8.69162028856 m | 47.2745919115 W | 72.7301414023 W |

Ipoteze comune: înălțime statică 8 m, lungime 30 m, factor Darcy 0.025, suma K 5, randament 0.65, densitate 998 kg/m³, g=9.81 m/s². Fiecare dosar conține CSV, SVG, raport Markdown și verificare JSON cu parametri, toleranțe și hashuri. Istoricul verifică toate cele șase fișiere sigilate, inclusiv cele două neexportate. Total returnat: 10358 B (A), 10378 B (B).

SVG este demonstrat exclusiv ca octeți istorici privați, verificați structural; nu autorizează export SVG generic, afișare inline, HTTP sau UI. **MODEL_ASSUMPTIONS_NOT_MEASURED**: fără curbă reală de pompă, selecție de echipament, putere electrică, măsurători sau autoritate operațională. Nu reprezintă validare pentru instalații reale.
