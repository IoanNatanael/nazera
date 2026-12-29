# Necesarul hidraulic al unei instalații ipotetice

**MODEL_ASSUMPTIONS_NOT_MEASURED.** Transfer de apă între două rezervoare mari, deschise.
Presiunile la suprafețele libere sunt egale, vitezele acolo neglijabile; regim staționar, fluid incompresibil, diametru interior unic. Factorul Darcy f (nu Fanning), suma K raportată la viteza din aceeași conductă și randamentul pompei sunt ipoteze constante.

## Parametri și ecuații

Hstatic=8 m; D=0.032 m; L=30 m; f=0.025; ΣK=5; η=0.65; ρ=998 kg/m³; g=9.81 m/s²; Qmax=2 m³/h; 5 puncte.

- Qs = Q/3600 (m³/s); v = 4 Qs/(π D²).
- hf = f L/D × v²/(2g); hm = ΣK × v²/(2g).
- H = Hstatic + hf + hm = Hstatic + (f L/D + ΣK) × 8 Qs²/(π² g D⁴).
- Ph = ρ g Qs H (W); Pshaft = Ph/η (W la arbore, nu putere electrică).

## Rezultate calculate

| Q (m³/h) | v (m/s) | hf (m) | hm (m) | H (m) | Ph (W) | Pshaft (W) |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 8 | 0 | 0 |
| 0.5 | 0.172694165681 | 0.0356260450836 | 0.00760022295116 | 8.04322626803 | 10.9369779986 | 16.8261199979 |
| 1 | 0.345388331363 | 0.142504180334 | 0.0304008918047 | 8.17290507214 | 22.2266239889 | 34.1948061368 |
| 1.5 | 0.518082497044 | 0.320634405752 | 0.0684020065605 | 8.38903641231 | 34.2216059627 | 52.6486245579 |
| 2 | 0.690776662725 | 0.570016721337 | 0.121603567219 | 8.69162028856 | 47.2745919115 | 72.7301414023 |

## Sensibilitate la debitul maxim

Q=2 m³/h; ceilalți parametri rămân identici. Se variază D și f independent.

| D (m) | f Darcy | H (m) | Ph (W) | Pshaft (W) |
|---:|---:|---:|---:|---:|
| 0.025 | 0.02 | 9.89327712302 | 53.8105235998 | 82.7854209228 |
| 0.025 | 0.025 | 10.2849896312 | 55.9410871032 | 86.063210928 |
| 0.025 | 0.03 | 10.6767021394 | 58.0716506066 | 89.3410009333 |
| 0.032 | 0.02 | 8.57761694429 | 46.6545163217 | 71.7761789564 |
| 0.032 | 0.025 | 8.69162028856 | 47.2745919115 | 72.7301414023 |
| 0.032 | 0.03 | 8.80562363282 | 47.8946675013 | 73.6841038481 |

## Interpretare și limite

La aceleași ipoteze, pierderile cresc cu pătratul debitului; pentru D mai mare sau f mai mic scade necesarul de înălțime și de putere la același debit pozitiv. K este menținut constant în comparație, nu recalibrat pentru accesorii reale. La Q=0 modelul dă puteri zero, nu consumul real al unei pompe la debit închis. Valorile sunt curba cerută de instalație, nu caracteristica unei pompe și nu indică un punct de funcționare.
Factorul f depinde în realitate de Reynolds, rugozitate și viscozitate; η depinde de debit și pompă. Domeniul numeric nu este un domeniu validat fizic. Nu se calculează NPSH/cavitația, lovitura de berbec, variații de temperatură/nivel, controlul, presiunile locale, motorul sau dimensionarea electrică. Sunt necesare curbele H-Q, η-Q și NPSHr ale producătorului, datele reale de conductă și accesorii, NPSHa, proprietățile fluidului, controlul și măsurătorile înaintea oricărei decizii. Nicio recomandare de pompă sau achiziție.

## Surse tehnice primare

- USBR, *Final Feasibility-Level Engineering Report, Odessa Subarea Special Study*, §2.2.12.3, pagina tipărită 2-40 ([PDF](https://www.usbr.gov/pn/programs/eis/odessa/finaleis/engine.pdf#page=80)): relația Darcy-Weisbach pentru pierderi liniare și dependența factorului de rugozitate.
- DOE/Hydraulic Institute, *Improving Pumping System Performance*, ediția a doua (mai 2006), paginile tipărite 7, 9 și 48, Appendix C Tip Sheet 4 p.109 ([PDF](https://www.energy.gov/sites/prod/files/2014/05/f16/pump.pdf#page=113)): componentele înălțimii, puterea fluidului și raportul dintre puterea fluidului și cea la arbore, pierderile cuadratice și distincția față de eficiența întregului sistem electric.
Sursele susțin relațiile fizice, nu parametrii ipotetici sau rezultate măsurate ale acestui exemplu. Consultate 2026-12-29.
