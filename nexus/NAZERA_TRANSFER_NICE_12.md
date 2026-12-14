# NAZERA — Dosar final de transfer din NEXUS / NICE 1.2

## Decizie de proiect

Acest document actualizează decizia inițială din `NAZERA_TRANSFER_NICE_10.md`: după cele două actualizări suplimentare, dezvoltarea funcțională NICE se încheie la 1.2. NEXUS este prototipul practic; NAZERA este proiectul principal. Nu există un mandat de modificare a repository-ului NAZERA. NEXUS intră în utilizare supravegheată și mentenanță după calificarea locală.

## Ce transferăm și la ce nivel de dovadă

| Domeniu | Mecanism NEXUS | Dovadă și limită |
|---|---|---|
| Calcule și verificare | Aritmetică deterministă, criterii HIGH, limite de revizuire | Regresii sintetice; aceeași inferență poate repeta o eroare |
| Memorie | Fapte explicite per conversație | Persistență și separare verificate; nu memorie semantică globală |
| Experiență | Evaluare pozitivă/negativă, notă, mesaj exact și hash | 1.2: persistență, izolare, refuz al hashului greșit, separare de context; feedbackul nu certifică adevărul |
| Selecție model | Metadate declarate, recomandare de cost/latency | Nu substituie benchmarkul real; inventarul nu garantează suport vision sau VRAM |
| Fișiere | Propuneri, aprobare, backup, compensare/restore, verificare statică | Teste sintetice; nu atomicitate multi-fișier sau sandbox OS |
| Documente și desktop | Extracție selectivă, analiză capturi, comparare vizuală, captură explicită | Nu OCR universal; nu control automat al desktopului |
| Planificare | Pași și criterii, dependențe, progres declarat | Nu executor automat; verificarea structurală nu dovedește soluția tehnică |
| Calificare | Benchmark comparativ și suită de regresie selectată | NICE 1.2: 288 PASS, 28 SKIP, 0 FAIL/ERROR din 316; modelul real și Windows nevalidate |

## Lecții de aplicat în NAZERA (propuneri, nu decizii de arhitectură aprobate)

1. Separă competența de autoritatea de execuție. Un verdict AI pozitiv nu acordă drepturi și nu certifică rezultatul.
2. Verifică prin algoritmi deterministici unde este posibil și păstrează o distincție între testarea logicii software și calitatea modelului.
3. Leagă aprobarea și feedbackul de identitatea și conținutul exact al obiectului. Păstrează stările incerte și dovezile de recuperare.
4. Memoria/experiența trebuie să păstreze sursa, contradicțiile și nivelul de încredere. O evaluare subiectivă nu este ground truth; nu o transforma automat într-o regulă sau într-o autorizare.
5. Măsoară scorul, timpul și costul pe același model și aceleași cazuri. Nu deduce inteligența din dimensiune sau numărul de inferențe. Seturile publice NICE sunt regresii, nu benchmarkuri blind.
6. Optimizează UI-ul pentru controlul efectiv al operatorului: un răspuns final, stări oneste, aprobări contextuale, feedback compact.
7. Transferă doar mecanismele care își demonstrează valoarea; nu importa automat codul experimental sau configurațiile cu permisiuni largi.

## Calificare locală înainte de utilizare pe proiecte reale

| Probă | Acceptare minimă |
|---|---|
| Q1. Conversații și HIGH | Un singur răspuns; cerință conservată; incertitudine vizibilă; exemple corecte/greșite deliberate |
| Q2. Feedback | Evaluare, editare, anulare, restart, izolare între conversații; notele nu apar automat în prompt |
| Q3. Modele | Inventar real, recomandare fără schimbarea modelului, capabilități declarate; smoke și standard pe fiecare model, secvențial |
| Q4. Documente și imagini | Fișiere sintetice selectate, pagini, capturi înainte/după, no-vision, anulare, monitor corect |
| Q5. Workspace | Numai pe copii: propunere, aprobare, țintă corectă, hash, backup, refuz la schimbare, restore; niciun fișier din afara setului afectat |
| Q6. Utilizare supravegheată | Jurnal pentru rezultate, blocaje, consum și intervenții; nu se declară calificare a Codex/Autopilot pe baza testelor NICE |

Comenzi de pornire (din directorul proiectului):

```bat
py -3 nexus_nice_qualification.py --offline
py -3 nexus_nice_qualification.py --model NUME_MODEL_INSTALAT --run --preset smoke --resources
py -3 nexus_nice_qualification.py --model NUME_MODEL_INSTALAT --run --preset standard --vision --resources > rezultate_model.json
```

Nu s-a realizat nicio inferență live în acest build. Campania de comparație se efectuează pe laptopul operatorului, cu modele deja instalate și date sintetice. Un test Codex al suitei offline a simulat detectarea executabilului; 28 teste Qt au fost omise. Suita selectată nu acoperă toate modulele legacy. Autonomia PC, executarea arbitrară de cod și controlul automat al aplicațiilor nu sunt calificate sau adăugate în NICE 1.2.

## Jurnal practic (de completat după fiecare incident)

```text
ID / dată / versiune:
Model / digest / nivel reasoning:
Scenariu / cerință exactă (fără date sensibile):
Criterii și rezultat așteptat:
Rezultat observat:
Dovezi / hashuri / raport:
Timp / tokeni / resurse (sau necunoscut):
Intervenție utilizator (de ce):
Fișiere afectate / backup / restore (dacă se aplică):
Feedback: UTIL | DE CORECTAT | NECUNOSCUT
Verdict: SUCCES | EROARE | INCERT | NEVALIDAT
Cauză confirmată sau ipoteză:
Concluzie transferabilă spre NAZERA și limitele ei:
```

Pentru transfer: păstrează identificatorul cazului, dovada, reproductibilitatea și costul. Nu exporta automat date personale, conversații sau profiluri de browser. Niciun rezultat real al modelelor nu este inventat în acest dosar.
