# NAZERA — Lessons Learned from NEXUS
## LL-002 — Operational Lessons

Revizia 0.2 | 12 decembrie 2026 | Draft în acumulare

### LL-002-A — End-to-End Artifact Delivery Integrity

**Statut:** consolidare operațională a LL-001-L și P14 (LL-001 Rev. 1.1), nu principiu nou. Dovezile individuale ale incidentelor de transfer urmează să fie reconciliate în INCIDENT_REGISTER.md. Nu se declară rezolvarea niciunui incident.

Un artefact nu este livrat doar pentru că agentul declară că l-a generat, pentru că browserul l-a descărcat sau pentru că există o înregistrare în baza de date. Livrarea este completă atunci când destinatarul dispune efectiv de artefactul corect, cu identitatea și integritatea verificate și recepția confirmată.

```text
Artefact generat
       ↓
Artefact descărcat
       ↓
Artefact salvat
       ↓
Integritate verificată
       ↓
Artefact disponibil destinatarului
       ↓
Livrare confirmată
```

Fiecare etapă necesită dovadă proprie. Pentru generarea locală, descărcarea poate fi neaplicabilă, explicit. Un link vizibil nu demonstrează accesul; un SHA-256 calculat la destinație fără o referință adecvată nu demonstrează identitatea la sursă. Livrarea nu echivalează cu acceptarea tehnică.

### Fișă minimă pentru consemnarea unui transfer (doar când este relevantă)

| Etapă | Dovadă posibilă |
|---|---|
| Generare | Identitate, misiune, versiune și proveniență a artefactului |
| Descărcare | Confirmarea transferului sau N/A justificat |
| Salvare | Existență și persistență la locația autorizată |
| Integritate | Dimensiune și digest verificat față de referință adecvată |
| Disponibilitate | Acces efectiv pentru destinatarul autorizat |
| Livrare | Recepție confirmată a artefactului cu aceeași identitate |

Se consemnează ultima etapă confirmată, etapa necunoscută sau eșuată și acțiunea minimă de recuperare. Preferă recuperarea artefactului existent; nu repeta misiunea fără justificare și nu extinde permisiunile. Verifică efectul la destinatar și păstrează starea de incertitudine dacă nu există confirmare.

Acesta este un model documentar de dovezi, nu o cerință pentru un motor, servicii sau mecanisme noi. Reutilizează mecanismele existente acolo unde sunt suficiente.

### Legături și dovezi

- Referință de bază: LL-001 Rev. 1.1, LL-001-L și P14; legături suplimentare P4, P5, P6, P10, P12 și P13.
- Mandatul operatorului din 12 decembrie 2026 cere conservarea acestei lecții în LL-002.
- Dosare INC și dovezi concrete: în așteptarea reconcilierii. Nu sunt atribuite aici rezultate sau cauze individuale.

### LL-002-M — Real External API Behavior

**Lecție transmisă de operator:** API-urile externe trebuie validate folosind comportamentul lor real, nu proprietăți presupuse.

**Relație cu LL-001:** A, D, G; P5, P10. Extindere practică a principiilor existente la contractele externe.

Documentația și simularea sunt puncte de plecare, nu dovezi suficiente despre comportamentul efectiv al integrării. Verificarea trebuie să acopere, în limitele autorizate, răspunsurile reale, informațiile absente sau incomplete, erorile și schimbările de comportament relevante pentru obiectiv. Nu presupune că o stare, un câmp sau o confirmare există ori are o anumită semnificație fără dovadă adecvată. Respectă cotele și permisiunile; dacă verificarea reală nu este disponibilă, consemnează incertitudinea.

**Dovadă necesară:** rezultat reproductibil al unei verificări autorizate, cu versiune, context și răspuns observat; fără secrete în raport.

### LL-002-N — Artifact Recovery without Mission Reexecution

**Lecție transmisă de operator:** recuperarea unui artefact nu trebuie să necesite repetarea misiunii producătoare.

**Relație cu LL-001:** C, L; P4, P14; LL-002-A. Nu este un principiu fundamental nou: LL-001-L cere deja recuperarea transferului fără regenerare inutilă.

În cazul unui transfer întrerupt, preferă recuperarea artefactului original, cu identitate și proveniență conservate, din ultima etapă confirmată. Verifică disponibilitatea și integritatea la destinatar. Dacă originalul nu mai poate fi recuperat, consemnează acest fapt și escaladează necesitatea unei eventuale regenerări; o nouă execuție nu trebuie prezentată ca recuperare a originalului.

**Dovadă necesară:** artefactul original disponibil destinatarului, identitate verificată față de o referință adecvată și dovada că misiunea producătoare nu a fost repetată.

### LL-002-O — Comparable Operational Regression Evaluation

**Lecție transmisă de operator:** regresiile trebuie evaluate comparativ cu versiunea precedentă, în același mediu.

**Relație cu LL-001:** A, J și secțiunea 5; P1, P5, P10. Extindere metodologică, nu principiu fundamental nou.

Compară versiunile pe aceleași scenarii, configurații și condiții de execuție relevante, inclusiv modelul/furnizorul și resursele disponibile atunci când acestea influențează rezultatul. Conservă identitatea versiunilor și rezultatele brute. Repetă probele proporțional cu variabilitatea lor; dacă mediul extern s-a schimbat, documentează diferența și limitele comparației. Un număr mai mare de teste PASS nu demonstrează singur superioritate operațională.

**Indicatori:** succesul misiunilor, intervenții umane, recuperare, rezultate pierdute, latență și resurse per rezultat corect.

### LL-002-P — Resource-Aware Intelligence Efficiency

**Lecție transmisă de operator:** eficiența inteligenței trebuie raportată inclusiv la consumul energetic, termic și computațional.

**Relație cu LL-001:** E, secțiunea 5; P1, P7, P9. Extindere a evaluării costului resurselor.

Compară costul pentru același rezultat operațional corect: tokeni și apeluri AI, cost monetar unde este cunoscut, latență, utilizarea CPU/GPU, RAM/VRAM, energie (Wh măsurați sau estimări etichetate) și temperatură/limitare termică (indicatori separați de energie). Raportează și resursele mecanismelor deterministe, reîncercările și misiunile eșuate, fără a le ascunde din bilanț. Pentru furnizorii externi, energia efectivă din infrastructura lor rămâne necunoscută în lipsa unor date verificabile; nu se deduce direct din tokeni.

**Dovadă necesară:** comparație în condiții echivalente, cu metodă de măsurare, calitatea rezultatului, limitele și costurile totale disponibile.

### LL-002-Q — Separation of Perception and Reasoning (ID provizoriu)

**Lecție transmisă de operator:** inteligența și percepția nu trebuie să fie obligatoriu furnizate de același model AI. Dacă un mecanism determinist poate observa mediul și furniza informații structurate, modelul AI nu trebuie să consume resurse pentru a observa din nou același lucru.

**Relație cu LL-001:** E, D, G; P2, P5, P7, P9, P10. Aplicare arhitecturală distinctă a P7, fără propunerea unui nou principiu P15.

Separă conceptual observarea mediului, interpretarea și decizia. Pentru informațiile observabile fiabil prin mecanisme convenționale autorizate (de exemplu starea unui proces, metadate de fișier sau telemetrie existentă), reutilizează observația structurată. Rezervă modelul AI pentru ambiguitate, interpretare, raționament și adaptare unde contribuția sa este demonstrabilă. Păstrează proveniența, actualitatea și limitele observației; o valoare lipsă nu înseamnă o stare negativă. Când datele structurate nu sunt suficiente, percepția AI poate fi justificată, fără extinderea permisiunilor.

**Avantaj potențial:** reducerea tokenilor, latenței, costurilor operaționale, consumului energetic local și dependenței de furnizorii AI. Aceste beneficii sunt ipoteze de verificat, nu economii măsurate sau defecte demonstrate în NAZERA.

**Validare propusă:** pentru aceeași sarcină legitimă, compară observația AI directă cu observația deterministă structurată urmată de raționament AI, păstrând calitatea rezultatului, autorizarea, acoperirea și capacitatea de tratare a incertitudinii. Folosește indicatorii LL-002-O/P, inclusiv costul observatorului convențional. Reutilizează componentele existente înainte de a propune altele.

### Proveniență și statut pentru completările M–Q

- Sursă primară a formulărilor: mesajul operatorului din 12 decembrie 2026; referință de reconciliere: LL-001 Rev. 1.1, furnizat în aceeași conversație.
- M–P păstrează identificatorii operatorului. Q este o alocare documentară provizorie pentru lecția nenumerotată. B–L nu sunt prezente în copia LL-002 Rev. 0.1 disponibilă; nu sunt inventate, rezervate definitiv sau declarate inexistente în alte documente.
- Completările sunt lecții consemnate și recomandări de evaluare. Nu s-au primit în acest mesaj loguri, măsurători comparative sau dosare individuale suficiente pentru a confirma cauze, economii ori rezolvări. Registrul incidentelor rămâne neschimbat.
- Nicio implementare, schimbare de roadmap sau relaxare a protecțiilor nu este autorizată.

### Istoric

- 0.1 — 2026-12-12: conservarea lecției LL-002-A, cu legătură explicită la P14; fără modificare LL-001.

- 0.2 — 2026-12-12: completările M–P și separarea percepției de raționament (Q provizoriu); reconciliere cu LL-001 Rev. 1.1.

Learning OFF. Restricted. Free-only.
