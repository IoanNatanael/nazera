# NICE 0.2 — Cognitive Reasoning (candidat NEXUS v0.10.1)

## Bază și instalare

- Bază de dezvoltare: `NEXUS-v0.10.1-local-chat-HIGH-full.zip`, actualizarea precedentă a arhivei utilizatorului `nexus-v0.1(7).zip`.
- PATCH este cumulativ față de `nexus-v0.1(7).zip`: include fișierele schimbate de actualizarea HIGH și de NICE 0.2. Poate fi aplicat și peste actualizarea HIGH, dacă nu există alte schimbări locale. Nu este necesar să aplici două patch-uri.
- Închide NEXUS, fă backup codului și datelor, copiază conținutul folderului `nexus-v0.1` din PATCH peste instalarea existentă. Pornește `START_NEXUS_10.bat`. Nu înlocui datele sau profilul browserului. Pentru o instalare modificată între timp, compară fișierele înainte de înlocuire.
- FULL este o copie de cod, fără baze de date, profile de browser, cache sau jurnale personale. Nu este backup pentru conversații. Versiunea afișată a aplicației rămâne v0.10.1.
- Manifestele/rapoartele vechi din proiect documentează actualizări istorice; manifestul `MANIFEST_NICE_02.json` este cel aplicabil candidatului curent.

## Ce este implementat

1. Aritmetică deterministă în `nexus_cognitive.py`: expresii numerice complete, + - × * ÷ /, paranteze, puteri întregi limitate, procente de forma `15% din 240`, `15% of 240`. Fracții exacte, virgulă sau punct zecimal fără separator de mii. Exemplu: `Calculează 2+2; mă aștept la 5, verifică independent.` -> 4 și nepotrivire explicită. Pentru calculele recunoscute nu se apelează modelul. Nu se folosește eval/exec. Limite de expresie, adâncime, număr de noduri, mărimea fracției și exponent (-12..12). Împărțirea la zero și alte erori recunoscute sunt explicate, nu înlocuite cu presupuneri.
2. Rutare conservatoare: saluturi exacte și calcule explicite în Chat, inclusiv Read-only fără atașamente/continuare. Saluturile folosesc o inferență fără reasoning suplimentar. Cererile de imagini au prioritate față de aritmetică. Cererile cu fișiere, comenzi, unități sau formule simbolice neacoperite nu sunt convertite automat în aritmetică. Nu se introduc noi instrumente sau permisiuni.
3. HIGH adaptiv în chat: cererea originală este păstrată; pentru cereri structurate se extrag până la 12 criterii explicite din liste, se numerotează și se cere raportarea stării fiecăruia. Codul verifică exact ID-urile, unicitatea și valorile admise. Un verdict pass incompatibil cu criterii missing/uncertain este marcat incert; schema incompletă rămâne neverificată. Pentru cereri cu două sau mai multe criterii explicite sau text de cel puțin 700 caractere, o revizie poate fi reverificată încă o dată. Maximum 3 inferențe de conținut (candidat, review, reverificare); transportul Ollama păstrează fallback-ul existent pentru parametrii think. Nu există reluare nelimitată. În caz de eșec sau dezacord, se conservă candidatul cu avertisment. Pentru chat local cu review incert/eșuat se salvează UNCERTAIN, nu RESULT_READY.
4. Context conversațional: până la 120 de intrări ale conversației curente sunt disponibile UI-ului; ultimele 16 mesaje eligibile și maximum 2 perechi mai vechi, selectate lexical dacă sunt relevante și există buget. Mesajele tehnice nu devin context conversațional. Cererea actuală este păstrată. Imaginile continuă să fie analizate izolat, fără istoric nerelevant. Nu este memorie semantică globală sau învățare persistentă.
5. Observabilitate: rezultat intern cu quality_route, review_calls, review_tokens, review_duration_s; indicator existent de progres pentru ruta aritmetică și analiza HIGH. Context raportat prea aproape de 8192 este tratat drept posibil incomplet. Nu se schimbă designul general al UI.
6. Se păstrează patch-ul anterior: mesaj terminal unic, vision capability check, analiză vizuală fără workspace, separare atașamente, review HIGH pentru rapoarte fără noi operații. Nu s-au modificat Autopilot, browser bridge, autoritatea AML sau execuția instrumentelor. Nu se schimbă modelul instalat și nu se descarcă modele.

## Verificare efectuată

- 66 fișiere Python compilate sintactic.
- 19 teste NICE noi offline, inclusiv 250 cazuri pseudoaleatoare reproductibile verificate față de Fraction. În plus 2 teste Qt noi, neexecutate aici.
- Suită extinsă selectată: `test_v09 test_acceptance_20 test_nice_cognitive test_local_chat_quality test_chat_continuity test_interactive_budget_update test_local_chat_quality_ui` — 90 teste: 85 PASS, 5 SKIP. PySide6 lipsește. Pentru singurul test Codex preexistent cu runner fals, detecția executabilului a fost simulată; nu s-a rulat Codex CLI. Raportul exact: `TEST_RESULTS_NICE_02.txt`.
- Un test existent privind compararea rezultatului așteptat a primit o cerere în limbaj natural, pentru a continua să testeze revizorul AI. Cazul aritmetic original este acoperit separat de `test_expected_answer_does_not_override_truth`, care verifică faptul că nu se face nicio inferență.
- Nu s-au executat modele reale, testele Qt/Windows ori alte suite care importă direct PySide6. Nu este demonstrație de îmbunătățire a inteligenței unui model real; demonstrează funcțiile algoritmice și contractele de integrare simulate.

## Teste locale recomandate

```bat
py -3 -m unittest -v test_nice_cognitive test_local_chat_quality test_chat_continuity test_interactive_budget_update
set QT_QPA_PLATFORM=offscreen
py -3 -m unittest -v test_local_chat_quality_ui
```

Teste manuale într-o conversație nouă cu HIGH:
- `12 × 15` -> 180, fără generare Ollama.
- `0,1+0,2` -> 0,3 exact.
- `Calculează 2+2; mă aștept la 5, verifică independent.` -> 4, explicit diferit de 5.
- `1/0` -> explicație de eroare, fără rezultat inventat.
- `Salut` -> un singur răspuns, fără căutare în workspace în Read-only.
- `Descrie un sistem simplu.\n- Include avantajele.\n- Include limitele.` (introdu două linii reale) -> verificare HIGH a celor două criterii, maximum o reverificare dacă se propune o corectură.
- Atașează screenshot sintetic cu text și întreabă ce se vede; modelul trebuie să suporte vision. Repetă cu model text-only pentru mesajul de limitare. Un singur mesaj terminal pentru fiecare turn.
- Testează schimbarea conversației și anularea în timpul review-ului. Anularea cererii HTTP active rămâne cooperativă, nu instantanee.

## Limitări și stadiu

NICE 0.2 este o etapă incrementală. Nu este fine-tuning, nu dovedește că un 4B egalează un model mai mare. Revizorul folosește același model: poate valida greșit un răspuns, iar criteriile sunt extrase euristic și limitate. Calculele exacte acoperă numai sintaxa numerică documentată, nu probleme simbolice, unități, ecuații diferențiale sau toate calculele inginerești. Recuperarea contextului este lexicală și limitată la conversația curentă, fără vector DB. Vision depinde de modelul real. Modurile cu instrumente păstrează verificarea report-only din actualizarea HIGH; nu sunt extinse în această etapă. NICE 0.3–1.0, calificarea live și benchmarkurile pe modele reale rămân deschise.
