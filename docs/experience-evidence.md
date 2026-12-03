# Dovezi și proveniență în v0.12.3

Implementarea Worker 2 pornește din `b6a8c89` pe ramura `feature/evidence-integrity`. Acoperă clasificarea, integritatea și proiecția metadatelor de dovezi din Shared Experience Contract 1.0. Worker 1 integrează persistența și interfața `ExperienceReader` în jurnalul comun.

## Ce înregistrează adaptorul

`autonomous_tools.execute` întoarce `evidence_metadata` cu ID-ul acțiunii, tipul dovezii, originile semantice cunoscute, dependențele, verificările efectuate, digestul SHA-256 al rezultatului și clasa de acces. Câmpul `producer` păstrează furnizorul și, când au o formă publică recunoscută, modelul și versiunea raportată. Pentru simulări păstrează versiunea șablonului, iar pentru Python Lab ID-ul complet al imaginii Docker, când adaptorul îl raportează.

- Afirmațiile și review-urile generate de modele au tipul `ai_claim` și statutul epistemic `uncertain`. Verdictul reviewerului și finalizarea operațională își păstrează rolurile existente.
- Calculele, simulările, datele publice, extrasele de artefact și metadatele bibliografice au tipuri și verificări distincte. Un test propus de agent este `agent_authored_test`. Verificarea analitică a unui șablon are scopul acoperit de referințele lui.
- Vocabularul include test independent, demonstrație matematică, măsurătoare și observație umană. Încadrarea în aceste tipuri cere o sursă care le poate atesta. Textul unui model rămâne afirmație AI.
- Identificatorul NASA POWER grupează conservator originea la nivelul produsului orar și păstrează fereastra temporală. Celula exactă și versiunea produsului rămân necunoscute. Pentru Crossref, DOI-ul normalizat identifică lucrarea căreia îi aparțin metadatele. Citările și digesturile de conținut au roluri distincte.

Pentru review, `context_audit` înregistrează ID-urile, caracterele disponibile și trimise, trunchierea, numărul de fișiere verificate și prezența obiectivului și afirmației în prompt. Artefactele brute rămân în spațiul local. O origine comună, o dependență tranzitivă ori un rezultat identic dau un semnal de dependență. În celelalte cazuri, independența rămâne `unknown`.

Reutilizarea verbatim a unui fragment suficient de lung dintr-o dovadă anterioară se înregistrează în `observed_reuse_evidence_ids`. Jurnalul și selecția reviewerului pot parcurge graful de dependențe prin `evidence_integrity.evidence_dependencies(item)`. Recunoașterea este limitată la fragmente textuale observabile. Parafrazele și sursele comune ascunse rămân posibile.

## Frontiera de acces

`export_evidence(item)` primește o dovadă operațională cu `id` și metadate opționale sub `evidence_metadata`. Întoarce câmpurile Contractului 1.0 printr-o listă de valori și tipuri permise. Clasa este `metadata_only`, iar `artifact_ref` rămâne `null`. Prompturile, conținutul sursă, căile locale, antetele și mesajele brute de furnizor rămân în afara exportului. Fluxul păstrează artefactele locale existente și verifică digestul înainte de folosirea lor ca evidență.

O dovadă veche păstrează ID-ul și referințele cunoscute și este marcată `legacy` și `incomplete`. Versiunile majore incompatibile sunt respinse. Digestul ajută la verificarea integrității și la semnalarea duplicatelor. Proveniența depinde de datele observabile, iar validarea științifică cere verificări proprii domeniului.

## Verificări Worker 2

Proba P2 din arhiva de audit a confirmat pe `b6a8c89`, cu furnizori simulați, o dependență reutilizată și omisă din lanțul de dovezi. Testele noi acoperă înregistrarea acelei dependențe, fragmentarea review-ului, originea comună NASA, DOI-urile, dependențele tranzitive, rezultatele duplicate, limitele testelor propuse de agent, integritatea copiilor, bibliografia și filtrarea pentru export.

- Windows Python 3.13 și profil temporar, 210 trecute, 1 skip de privilegiu pentru symlink și selftest autonom 8/8.
- Ubuntu WSL Python 3.14 și profil temporar, 207 trecute, 4 skip-uri pentru teste Windows și selftest autonom 8/8.

Acceptarea integrării cere ca jurnalul Worker 1 să recitească metadatele persistate și să excludă familia producătorului din alegerea reviewerului atunci când dependența este observată. Testele folosesc răspunsuri simulate și date sintetice.
