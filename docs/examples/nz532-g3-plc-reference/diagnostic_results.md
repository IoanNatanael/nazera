# G3-PLC — experiment diagnostic pe loguri sintetice (nu stack PLC)
Subset diagnostic din [planul de referință](report.md), secțiunea 4; fără reverificarea surselor.
Reproducere: `python -I -S -B docs/examples/nz532-g3-plc-reference/diagnostic_experiment.py`.
Protocol: 20 run-uri/calibrare + 40 run-uri/holdout per regim; 6 regimuri; 12 observații/run.
Seed-uri: calibrare 11000–11019; holdout 21000–21039; seed efectiv = seed×10 + index regim.
SHA256 calibrare: 7c0c471e1fc18d3c78ab416ab310af1329490590f24c1b3104a1447fff7ef9f9
SHA256 holdout comun A/B (include etichete): bc4d7a20c18a7f09104a183243497aec6e213b9bc81c49a5469367e4a871a8da
Praguri fixe; calibrarea este raportată descriptiv, fără ajustare după holdout.
Calibrare, cauză exactă: A 72.0%, B 84.0%.

| Holdout (200 run-uri etichetate; 40 ambigue separat) | A: medii | B: temporal |
|---|---:|---:|
| Precizie anomalie | 100.0% (114/114) | 100.0% (123/123) |
| Recall anomalie | 71.2% (114/160) | 76.9% (123/160) |
| Alarme false pe curat | 0.0% (0/40) | 0.0% (0/40) |
| Cauză exactă | 74.5% (149/200) | 79.5% (159/200) |
| Acoperire | 87.5% (175/200) | 80.5% (161/200) |
| Abțineri pe cunoscute | 25/200 | 39/200 |
| Abțineri pe ambigue | 29/40 | 39/40 |
| Abțineri pe date insuficiente (<6 observații calitate) | 4/4 | 4/4 |

| Clasă | A precizie / recall | B precizie / recall |
|---|---:|---:|
| curat | 63.9% / 97.5% | 94.7% / 90.0% |
| selectiv-persistent | 90.7% / 97.5% | 100.0% / 72.5% |
| degradare-temporară | 100.0% / 37.5% | 100.0% / 85.0% |
| congestie | 100.0% / 95.0% | 100.0% / 60.0% |
| schimbare-rută | 100.0% / 45.0% | 100.0% / 90.0% |

Confuzie A: medii: curat / persistent / temporar / congestie / rută / abținere
- curat: [39, 0, 0, 0, 0, 1]
- selectiv-persistent: [0, 39, 0, 0, 0, 1]
- degradare-temporară: [16, 4, 15, 0, 0, 5]
- congestie: [0, 0, 0, 38, 0, 2]
- schimbare-rută: [6, 0, 0, 0, 18, 16]
- ambiguu: [0, 8, 0, 2, 1, 29]

Confuzie B: temporal: curat / persistent / temporar / congestie / rută / abținere
- curat: [36, 0, 0, 0, 0, 4]
- selectiv-persistent: [0, 29, 0, 0, 0, 11]
- degradare-temporară: [0, 0, 34, 0, 0, 6]
- congestie: [0, 0, 0, 24, 0, 16]
- schimbare-rută: [2, 0, 0, 0, 36, 2]
- ambiguu: [0, 0, 1, 0, 0, 39]

Δ cauză exactă B−A: +5.0 pp; IC95% bootstrap pereche stratificat (1000 replici): [-1.5, +10.5] pp.
Ecran predeclarat: Δ≥5 pp, IC inferior>0, FPR≤10%, acoperire≥70%, recall≥A: NECONFIRMAT
Cel mai slab recall de cauză B: congestie (60.0%). Mai multe abțineri și mai puține diagnostice greșite nu implică un câștig universal.
Anomalie = orice clasă de degradare cunoscută; abținerea nu este detecție. Ambiguele nu intră în precizie/recall, ci au numitor separat.
Datele sunt abstracte, generate cu etichete prestabilite; pot favoriza regulile proiectate. Nu există măsurători, simulare de semnal, stack G3-PLC, PDR, latență sau transmisie. Clasificarea este pe run complet; timpul de avertizare nu a fost evaluat. Efectul asupra comunicației și generalizarea la hardware rămân NOT_RUN / NECONFIRMATE.
