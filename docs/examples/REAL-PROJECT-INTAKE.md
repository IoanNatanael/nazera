# NAZERA — Fișa pentru cele 3 proiecte reale (NZ736)

**INTAKE ONLY / START HOLD.** Această fișă este un pas practic înainte de
execuție, nu o cerere de a porni NAZERA, de a importa date reale sau de a
trimite ceva către un model. Completeaz-o local, în dosarul propriu al fiecărui
proiect; trei proiecte = trei fișe separate. Nu include secrete, date personale,
fișiere client sau căi private în Git/chat. Sursa verificată în această analiză:
`c91403fbf8fcc9bda327f522d558eaa1916357cb`, tree
`8da36387080d14f53cd5aa20b1575ef69dc6563a`.

## Ce putem demonstra acum și ce ar schimba verdictul

| Domeniu | Livrare efectivă existentă (nu promisiune) | Dovada reală încă necesară |
|---|---|---|
| Software | [Validatorul](nz521-selected-software/validator.py), [testele](nz521-selected-software/test_validator.py) și [CLI portabil](nz530-portable-software-cli/README.md): 23 invocări + 20 unit tests istorice PASS; contract ASCII `item_id,quantity` mic, fix. [Rezultat software selectat](nz521-selected-software/verification.json) verificat sintetic. | Un obiectiv de aplicație real ales de operator, exemple proprii autorizate și oracle independent, output utilizabil (nu doar copia validatorului); integrare P și test pe host real, nu tratăm CSV client ca text importat. |
| Inginerie | [Calculator parametrizat](nz533-pump-engineering/README.md), [CSV](nz533-pump-engineering/curve.csv), [grafic](nz533-pump-engineering/curve.svg), [raport](nz533-pump-engineering/report.md): calcule efective și verificare independentă; [A/B selectat](nz538-selected-pump/README.md) două seturi de parametri și artefacte istorice reale din fixture. | O întrebare tehnică reală, date de intrare și unități din proiectul proprietarului, ipoteze documentate, calcul independent și domeniu de validitate. Date A/B existente sunt artificiale; nu sunt măsurători ale pompei/instalației. |
| Cercetare | [Referințe publice G3-PLC](nz532-g3-plc-reference/report.md) + [registru](nz532-g3-plc-reference/sources.json), [validator](nz532-g3-plc-reference/verify_evidence.py) și [experiment diagnostic](nz532-g3-plc-reference/diagnostic_results.md): 18 elemente sursă, verificarea fixată raportează 17/18 etichete explicite, deși URL-ul E18 este deja în raport (clarificare NZ765 mai jos); A/B sintetic, concluzie NECONFIRMATĂ. [Bibliografia selectată](nz527-selected-research/report.md) este UNVERIFIED_METADATA, răspuns inert. | Întrebarea reală și criteriile de căutare; acces autorizat la sursele primare, data/versiunea și localizatorul exact, legare claim–evidence, verificare independentă și contradicții. Un rezultat empiric necesită date/experiment validat separat; nicio concluzie de performanță fizică din diagnostic sintetic. |

**Stare demonstrată în checkout:** trei familii de exemple livrate, zero
trasee complete dovedite aici pe proiect operator real. Nu am reexecutat
benchmark-urile sintetice și nu am citit materiale ale vreunui client.

## Fișa comună — copie pentru fiecare proiect

Păstrează titlul și câmpurile, înlocuiește doar `[de completat]`. Un identificator
ales pentru fișă este o etichetă privată, **nu** ID de infrastructură, claim,
consimțământ sau grant. Nu e nevoie să trimiți conținutul fișierelor acum.

```md
# Proiect real — FIȘĂ INTAKE (nu START)
- Domeniu: [software / inginerie / cercetare]
- Alias proiect, fără nume client: [de completat]
- Proprietar / drept de utilizare și sursa datelor: [confirmare fără ID-uri private]
- Clasificare: [PRIVATE implicit / PUBLIC verificat explicit]
- Problema reală, o propoziție: [de completat]
- Rezultat util verificabil, 1–3 livrabile: [de completat]
- Date necesare, format, unități, sursă, data/versiunea: [inventar de metadate]
- Date lipsă / presupuneri / incertitudine: [de completat]
- Criterii de acceptare înainte de execuție (număr, prag sau test): [de completat]
- Oracle independent și cine verifică: [de completat]
- Restricții: LOCAL, Free-only, niciun cost, fără fallback; export separat neaprobat
- În afara scopului: [de completat]
- Stare: INTAKE_ONLY / NOT_AUTHORITY / START_HOLD
```

Dosarul real trebuie să rămână distinct de instalarea NAZERA și de profil, de
alte proiecte și de orice director partajat ori de livrare. Owner-ul viitor
va verifica root-ul canonic, excluderile și asocierea proiect/conversație,
nu textul din fișă. Nu redenumi extensii pentru a ocoli importul: actualele
`project_file_import_fixture.py:186` și `project_file_text_preview_fixture.py:96`
acceptă strict `.txt/.md` în fixture sintetic; fișierele CSV/JSON/PDF/program
ale unui proiect real nu sunt încă admise prin acest port. Nu adăuga date reale
în [parcursul sintetic P](PROJECT-FIRST-USE-JOURNEY.md) sau în dashboard.

### Software — completează lângă fișa comună

- Ce operațiuni va face aplicația și cine o va folosi? [maximum 3 funcții]
- Intrare minimă reprezentativă, autorizată, fără valori sensibile: [schemă,
  număr de rânduri, encoding, limite, exemplu anonim]. Datele reale rămân local.
- Exemple de acceptare: [1 caz normal, 1 limită, 1 invalid, 1 eroare I/O] cu
  **ieșire așteptată scrisă înainte de implementare**, nu de programul testat.
- Livrabile: aplicația/executabil rulabil pe hostul țintă, README, testele și
  jurnalul efectiv; control erori, determinism unde este cerut; fără mutație
  în original sau date ale altui proiect.
- Dacă problema reală chiar este validator de inventar, reutilizează contractul
  fix din NZ521/NZ530 drept bază. Dacă este altă schemă/aplicație, nu prezenta
  succesul NZ530 ca validare și nu adapta automat fixture-ul. Comanda existentă
  din [README CLI](nz530-portable-software-cli/README.md) califică exemplele
  sintetice; rularea pe date reale cere scope separat.

### Inginerie — completează lângă fișa comună

- Sistemul real, scopul calculului/simulării, configurația, limitele modelului.
- Pentru necesar hidraulic exact în modelul NZ533 (două rezervoare mari,
  deschise, apă, factori constanți), completează *toate* aceste valori reale;
  dacă modelul nu descrie sistemul, alege alt contract, nu forța compatibilitatea.

| Parametru din sursa NZ533 | Unitate | Valoare reală | Proveniență şi statut (măsurat / fișă / ipoteză) |
|---|---|---|---|
| `--hstatic` diferență nivel | m | [ ] | [ ] |
| `--diameter` interior, nu exterior | m | [ ] | [ ] |
| `--length` conductă | m | [ ] | [ ] |
| `--friction` Darcy, nu Fanning | adimensional | [ ] | [ ] |
| `--sum-k` pierderi locale | adimensional | [ ] | [ ] |
| `--efficiency` randament presupus | fracție, nu % | [ ] | [ ] |
| `--density` apă/condiții | kg/m³ | [ ] | [ ] |
| `--qmax` debit maxim | m³/h | [ ] | [ ] |
| `--points` număr puncte | întreg | [ ] | [ ] |

- Oracle independent: calcule manuale/verificate la Q=0 și un Q>0,
  dimensionalitate, toleranță absolută/relativă, sensibilitate la f/D/ΣK;
  dacă afirmația este fizică, adaugă măsurători comparabile și incertitudine.
- Livrabile: input/versiune, CSV, grafic și raport cu ipoteze, eroare și
  recomandări limitate. Curba este **necesarul sistemului**, nu curba pompei,
  selecția echipamentului, puterea electrică sau instrucțiune de operare.
- [Sursa NZ533](nz533-pump-engineering/pump_curve.py) acceptă parametri
  expliciți, iar [A/B selected](nz538-selected-pump/README.md) demonstrează
  schimbarea diametrului sintetic. Acesta e cel mai scurt prim candidat real
  dacă operatorul are date proprii compatibile, fără a solicita model/API.
  Nu se rulează încă și nu se schimbă `START_HOLD`.

### Cercetare — completează lângă fișa comună

- Întrebarea, limitele de an/tehnologie și ce răspuns ar fi util practic.
- Criterii predeclarate de includere/excludere (surse primare, normativ,
  studii, acces, perioadă); distinge metadata, text integral, afirmație de
  producător și rezultat experimental independent.
- Pentru fiecare claim important: `claim_id | source_id | titlu/autor/editor |
  DOI/URL | data/versiunea | accessed_utc | locator/pagină | susține/contrazice |
  verificat parțial/integral/nu | limită`. Nu inventa citate sau concluzii.
- Livrabile: raport cu afirmații legate de surse, registru, contradicții și
  lacune, verificare independentă; separă ipoteza de măsurătoare și eventualul
  protocol empiric de rezultatele existente. Nu adăuga referințe doar pentru
  un PASS cosmetic.

**NZ765 — clarificarea exactă E18, fără rescrierea exemplului istoric.** În
[raportul NZ532, §1](nz532-g3-plc-reference/report.md), link-ul descriptiv
`Pagina e-publicației Amd.2` are deja exact URL-ul E18 din
[registru](nz532-g3-plc-reference/sources.json), o singură dată. E18 este
`STANDARD_STATUS`: înregistrarea consemnează că HTML-ul nu a furnizat text
lizibil la consultarea din 29.12.2026. **Nu** suportă clauzele tehnice;
acestea sunt atribuite PDF-ului oficial prin E05/E08/E12/E13. Nu este o
sursă tehnică lipsă și nici un record fără rol: discrepanța este lipsa
etichetei explicite `[E18]`, pe care o cere validatorul fix.

Am verificat pe baza exactă `410798c5d7554450726e0f1c5baa5b84b84b4e01`, tree
`511869283ce08420326b6f752bb72998907444c5`: raportul original returnează
`INCOMPLETE / MISSING_CITATIONS`, 18 înregistrări / 17 referite / 17 citări,
missing E18. O probă **exclusiv în memorie** a înlocuit eticheta descriptivă
cu `[E18]` la același URL, fără a adăuga link, text, sursă sau afirmație.
Validatorul real returnează astfel `PASS`, 18/18/18; revenirea la eticheta
veche reproduce exact bytes originali. În ambele cazuri rămâne
`source_authenticity=NOT_VERIFIED`, `factual_support=NOT_VERIFIED`,
`experiment_status=PLANNED NOT_RUN`. [Verificatorul de exemple](../../tools/operator_rehearsal/verify_demo_examples.py)
folosește o citare adăugată în memorie doar ca oracle de parser; nu este o
confirmare factuală. Raportul, registrul și validatorul sunt pinned și au
rămas neschimbate: **verdictul de integritate al raportului publicat rămâne
INCOMPLETE**. Numai într-o ediție nouă, aprobată și calificată separat, se
poate relabela link-ul existent; nu trebuie inventată nicio sursă.

[Rezultatul NZ674](nz532-g3-plc-reference/diagnostic_results.md) este etapă
ulterioară separată, efectiv rulată pe loguri sintetice (nu schimbă câmpul
istoric PLANNED NOT_RUN): +5,0 pp cauză exactă, IC95% [-1,5; +10,5] pp,
ecran predeclarat **NECONFIRMAT**, congestie mai slabă (recall 60% față de
95% baseline). Nu confirmă PDR, latență, semnal, stack sau hardware. În
NZ765, 47/47 teste originale (NZ597, NZ600, patru oracole NZ674), zero skip,
și CLI NZ674 executat separat sub guard (3091 B, SHA256
`c1c988e96cf2a40747990327dda440febd894614704646769b08101e90801e9b`,
identic cu raportul publicat); a cincea metodă NZ674 lansează subprocess,
aici nu se numără ca metodă executată. Toate cele 5 hashuri istorice
neschimbate. Linux nonroot, umask077, env privat, audit child deny
socket/urllib/process/fork/exec; fără accesare URL, rețea sau inferență.
Log brut local SHA256 `924dbf9dfda98eaf7368c7e5e0ff6e6c922ca8f3ff7e0e7f0c6c18c6e2068c2e`.

**Următorul input real:** o singură întrebare de cercetare aleasă de operator
și o primă sursă publică primară autorizată pentru acea întrebare, cu
ediție/data/locația exactă a pasajului și statutul accesului (text integral,
rezumat sau indisponibil). Aceasta permite criterii de căutare/claim-evidence
înainte de o nouă analiză. Dacă se dorește o afirmație empirică, trebuie
separat date etichetate autorizate și oracle independent, nu rezultatul
sintetic NZ674. Fișa rămâne INTAKE_ONLY/START_HOLD.

## Ordinea următoare, fără activare implicită

1. Operatorul completează fișa locală și alege un proiect propriu. Recomand
   **inginerie** întâi numai dacă datele reale se potrivesc modelului NZ533;
   altfel software cu problemă bine delimitată. Nu este necesar un API cloud
   pentru pregătirea niciunuia dintre cele trei.
2. Coordonatorul verifică compatibilitatea intrării, ownership, clasificarea,
   oracle-ul și livrabilele; orice dată lipsă rămâne LIPSĂ/ASSUMPTION, nu default.
3. Se califică separat hostul/selected project și citirea inputului autorizat,
   exact source/entrypoint și consent per operațiune. [Readiness view](CURRENT-READINESS-VIEW.md)
   și [staging portabil](PORTABLE-SOURCE-STAGING.md) nu admit execuția. `app.py:7`
   continuă să refuze pornirea normală; proiectele reale/Windows/START rămân HOLD.
4. Doar după executare efectivă pe datele aprobate: compară rezultatele cu
   oracle-ul predeclarat, păstrează source/input/output hashes și versiune,
   rezultate brute, erori/excluderi, STOP, cost 0 confirmat și limite. Fără un
   astfel de receipt/raport independent, verdictul rămâne `REAL_DEMO_NOT_RUN`.

## Evidență exactă a reutilizării

Hashuri SHA-256 recalculate pe fișierele curente din baza de sus, înaintea
oricărei noi execuții (nu măsurători noi de performanță):

- NZ521 `validator.py`: `4b2b5798be45b379679009491395737a2803233b0422a630f181155fed3400ae`
- NZ533 `pump_curve.py`: `cca14c9f0e9d1ff2329eca117478fdb4958adacd6cc5a5f9119a73861c0de742`
- NZ532 `report.md`: `fb786e9931c353c03677592bfe53e770bd1db53087f9819881fb227e83bb6f99`
- NZ532 `sources.json`: `ac29df7683f88abef766bd3bcb2409149f68ca470943e55fa0a6fdc4520edefa`
- NZ674 `diagnostic_results.md`: `c1c988e96cf2a40747990327dda440febd894614704646769b08101e90801e9b`

Fișa este pregătire operator și nu produce un dosar de lucru, import, grant,
model, jurnal de execuție ori validare reală. Nicio plată, provider sau rețea.
